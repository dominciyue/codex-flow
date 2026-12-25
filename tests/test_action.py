"""Exercise the composite action interpreter with the same isolation as the runner."""

from contextlib import chdir
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from workbench import core


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(chdir(self.root))
        self.output = self.root / "outputs.txt"
        self.summary = self.root / "summary.md"
        self.plan = core.read_plan(core.BASE / "examples/review.en.json")
        self.plan["title"] = "::error::should never appear"
        self.plan["tasks"][0]["title"] = "PRIVATE-TASK"
        (self.root / "plan.json").write_text(json.dumps(self.plan), encoding="utf-8")

    def invoke(self, status, **inputs):
        env = dict(
            os.environ,
            GITHUB_WORKSPACE=str(self.root),
            GITHUB_OUTPUT=str(self.output),
            GITHUB_STEP_SUMMARY=str(self.summary),
            FLOW_PLAN="plan.json",
            FLOW_BASE="",
            FLOW_HEAD="",
            FLOW_STRICT="false",
        )
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(core.BASE / "scripts/ci_check.py")],
            env={**env, **inputs},
            capture_output=True,
            timeout=20,
        )
        self.assertEqual(proc.returncode, status, proc.stderr.decode("utf8", "replace"))
        self.assertNotIn(b"PRIVATE-TASK", proc.stdout + proc.stderr)
        self.assertNotIn(b"::error::", proc.stdout + proc.stderr)

    def test_numeric_outputs_only_and_no_project_imports(self):
        (self.root / "workbench.py").write_text(
            "raise RuntimeError('Wrong import')", encoding="utf8"
        )
        self.invoke(0)
        values = dict(line.split("=") for line in self.output.read_text().splitlines())
        self.assertEqual(
            values,
            {"tasks": "4", "waves": "3", "conflicts": "0", "outside": "0", "ambiguous": "0"},
        )
        self.assertNotIn("PRIVATE", self.summary.read_text(encoding="utf8"))

    def test_invalid_inputs_fail_without_outputs(self):
        for args in (
            {"FLOW_PLAN": "../outside.json"},
            {"FLOW_PLAN": str(self.root / "plan.json")},
            {"FLOW_HEAD": "HEAD"},
            {"FLOW_STRICT": "true"},
            {"FLOW_STRICT": "yes"},
        ):
            with self.subTest(args=args):
                self.invoke(2, **args)
        (self.root / "plan.json").write_text("{}", encoding="utf8")
        self.invoke(2)
        self.assertFalse(self.output.exists())

    def test_committed_paths_control_strict_result(self):
        def git(*args):
            return subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Tester",
                    "-c",
                    "user.email=test@example.com",
                    "-c",
                    "commit.gpgsign=false",
                    *args,
                ],
                stderr=subprocess.STDOUT,
            )

        git("init", "-q")
        git("add", "plan.json")
        git("commit", "-qm", "base")
        base = git("rev-parse", "HEAD").decode().strip()
        (self.root / "outside.txt").write_text("changed", encoding="utf-8")
        git("add", "outside.txt")
        git("commit", "-qm", "changed")
        self.invoke(1, FLOW_BASE=base, FLOW_HEAD="HEAD", FLOW_STRICT="true")
        self.assertIn("outside=1", self.output.read_text())
        self.assertIn("Scope check failed", self.summary.read_text(encoding="utf8"))
        self.invoke(0, FLOW_BASE=base)
        self.invoke(2, FLOW_BASE="--help")
