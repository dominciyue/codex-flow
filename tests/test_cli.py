import io
import json
import unittest
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from workbench import core, planner
from workbench.__main__ import main


class CLITest(unittest.TestCase):
    def test_ultra_preview(self):
        with tempfile.TemporaryDirectory() as d:
            result = json.loads(
                self.invoke(
                    "dispatch",
                    "--plan",
                    str(core.DEFAULT),
                    "--state",
                    str(Path(d) / "state.json"),
                    "--effort",
                    "ultra",
                )
            )
            self.assertEqual(len(result), 3)
            for item in result:
                cmd = item["command"]
                self.assertEqual(cmd[cmd.index("--effort") + 1], "ultra")
                self.assertEqual(item["status"], "preview")

    def invoke(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(list(args)), 0)
        return out.getvalue()

    def test_real_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            flags = ["--plan", str(core.DEFAULT), "--state", str(Path(d) / "run.json")]
            for name in ("map", "sample", "sources"):
                self.invoke("start", name, *flags)
                self.invoke(
                    "finish",
                    name,
                    "--note",
                    "只读审查结束",
                    "--evidence",
                    f"{name}.py:1",
                    *flags,
                )
            self.assertIn("map.py:1", self.invoke("brief", "plan-test", *flags))
            self.assertIn("map.py:1", self.invoke("report", *flags))
            with self.assertRaises(ValueError):
                self.invoke("dispatch", "--task", "plan-test", "--execute", *flags)
            self.invoke("start", "meter-test", *flags)
            self.invoke("block", "meter-test", "--note", "等待测试", *flags)
            self.invoke("retry", "meter-test", *flags)
            self.invoke("reopen", "sample", "--note", "样本变化", *flags)
            status = json.loads(self.invoke("status", *flags))
            self.assertEqual(status["statuses"]["meter-test"], "pending")
            self.assertEqual(status["revision"], 10)
            dest = Path(d) / "report.md"
            self.invoke("report", "--out", str(dest), *flags)
            with self.assertRaises(FileExistsError):
                self.invoke("report", "--out", str(dest), *flags)

    def test_cli_samples(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch("workbench.dispatch.subprocess.Popen") as popen,
        ):
            preview = json.loads(
                self.invoke(
                    "dispatch",
                    "--plan",
                    str(core.DEFAULT),
                    "--state",
                    str(Path(d) / "demo.json"),
                )
            )
            popen.assert_not_called()
            self.assertEqual(len(preview), 3)
            val = json.loads(self.invoke("usage", str(core.BASE / "examples/usage-demo.jsonl")))
            self.assertEqual(val["total_tokens"], 190)
            self.assertEqual(
                json.loads(self.invoke("compare", str(core.BASE / "experiments/example.json")))[
                    "delta"
                ]["seconds"],
                -0.7,
            )
            self.assertEqual(
                json.loads(
                    self.invoke(
                        "quota",
                        "--before",
                        "90",
                        "--after",
                        "85",
                        "--minutes",
                        "15",
                        "--target",
                        "40",
                    )
                )["hours_to_target"],
                2.25,
            )

    def test_all_templates_and_guides(self):
        import re

        for path in (core.BASE / "recipes").glob("*.json"):
            with self.subTest(path=path):
                self.assertTrue(planner.analyze(core.read_plan(path))["waves"])
        for path in (core.BASE / "playbooks").rglob("*.md"):
            for snippet in re.findall(
                r"```json\s*(.*?)\s*```", path.read_text(encoding="utf8"), re.S
            ):
                with self.subTest(path=path):
                    planner.validate(json.loads(snippet))
        notes = core.handbook()
        ids = {n["id"] for n in notes}
        self.assertEqual(len(ids), len(notes))
        self.assertTrue(
            all(
                n["steps"]
                and n["sources"]
                and all(s["url"].startswith("https://") for s in n["sources"])
                for n in notes
            )
        )
        self.assertTrue(all(set(refs) <= ids for refs in core.RECOMMEND.values()))
