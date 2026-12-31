"""Exercise actual discovery layouts and the read-only changed-brief contract."""

import contextlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from workbench import skill, storage
from workbench.__main__ import main


class SkillTests(unittest.TestCase):
    def setUp(self):
        self.root = (
            Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "示例 repo"
        )
        self.root.mkdir()

    def cli(self, *args, code=0):
        with contextlib.redirect_stdout(StringIO()) as out:
            self.assertEqual(main(list(args)), code)
        return out.getvalue()

    def test_check_is_read_only_and_installs_are_idempotent(self):
        for target, folder in (
            ("codex", ".agents"),
            ("claude", ".claude"),
            ("cursor", ".cursor"),
        ):
            options = ("--project", str(self.root), "--target", target, "--json")
            result = json.loads(self.cli("skill", "check", *options, code=1))
            self.assertEqual(result["status"], "missing")
            self.assertFalse((self.root / folder).exists())
            self.cli("skill", "install", *options)
            dest = self.root / folder / "skills" / "codex-flow"
            self.assertTrue((dest / "SKILL.md").is_file())
            self.assertEqual(
                {
                    p.relative_to(dest).as_posix(): p.read_bytes()
                    for p in dest.rglob("*")
                    if p.is_file()
                },
                skill.resources(),
            )
            with patch.object(storage, "create_new", side_effect=AssertionError):
                self.assertEqual(
                    json.loads(self.cli("skill", "install", *options))["status"], "installed"
                )
                self.assertEqual(
                    json.loads(self.cli("skill", "check", *options))["status"], "installed"
                )
            (dest / "SKILL.md").write_bytes(b"custom")
            self.assertEqual(
                json.loads(self.cli("skill", "check", *options, code=1))["status"], "different"
            )
            with self.assertRaises(ValueError):
                self.cli("skill", "install", *options)
            self.assertEqual((dest / "SKILL.md").read_bytes(), b"custom")

    def test_windows_line_endings_survive_checks_and_repeated_install(self):
        dest = Path(skill.manage("codex", self.root, install=True)["directory"])
        entry = dest / "SKILL.md"
        windows = entry.read_bytes().replace(b"\n", b"\r\n")
        entry.write_bytes(windows)
        for install in (False, True):
            status = skill.manage("codex", self.root, install=install)["status"]
            self.assertEqual(status, "installed")
            self.assertEqual(entry.read_bytes(), windows)
        entry.write_bytes(windows.replace(b"Codex Flow", b"Custom"))
        self.assertEqual(skill.manage("codex", self.root, install=False)["status"], "different")

    def test_only_user_scope_when_project_is_omitted(self):
        with patch.object(Path, "home", return_value=self.root):
            result = json.loads(self.cli("skill", "install", "--json"))
            self.assertEqual(result["scope"], "user")
            self.assertEqual(Path(result["directory"]), self.root / ".agents/skills/codex-flow")

    def test_interrupted_copy_does_not_publish_entry(self):
        with (
            patch.object(storage, "create_new", side_effect=OSError("No space")),
            self.assertRaises(OSError),
        ):
            skill.manage("codex", self.root, install=True)
        self.assertFalse((self.root / ".agents/skills/codex-flow/SKILL.md").exists())
        self.assertEqual(skill.manage("codex", self.root, install=False)["status"], "different")

    def test_symlink_parent_cannot_redirect_install(self):
        target = self.root / "other"
        target.mkdir()
        try:
            (self.root / ".agents").symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("No directory symlinks here")
        with self.assertRaises((ValueError, OSError)):
            skill.manage("codex", self.root, install=True)
        self.assertEqual(list(target.iterdir()), [])

    def test_machine_briefs_are_read_only_with_exact_coverage_and_no_private_paths(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.root)

        git("init", "-q")
        (self.root / "gone.py").write_text("removed")
        git("add", "gone.py")
        git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "baseline",
        )
        (self.root / "gone.py").unlink()
        for name in ("main.py", "README.md", "test_demo.py", ".env"):
            (self.root / name).write_text("SENSITIVE-MARKER")
        git("add", "main.py")
        (self.root / ".workbench").mkdir()
        plan = self.root / ".workbench" / "plan.json"
        plan.write_bytes(b"unrelated")
        before = git("status", "--short")
        for lang in ("en", "zh"):
            args = ("brief", "--changed", "--root", str(self.root), "--lang", lang)
            raw = self.cli(*args, "--json")
            self.assertNotIn("SENSITIVE-MARKER", raw)
            self.assertNotIn(".env", raw)
            self.assertNotIn("gone.py", raw)
            self.assertNotIn(str(self.root), raw)
            data = json.loads(raw)
            self.assertEqual(data["version"], 1)
            self.assertEqual(data["language"], lang)
            self.assertEqual(data["coverage"], dict(included=3, total=5))
            self.assertEqual(
                {p for b in data["briefs"] for p in b["reads"]},
                {"main.py", "README.md", "test_demo.py"},
            )
            self.assertEqual(
                self.cli(*args).strip(), "\n\n---\n\n".join(b["prompt"] for b in data["briefs"])
            )
        self.assertEqual(plan.read_bytes(), b"unrelated")
        self.assertEqual(before, git("status", "--short"))
        with self.assertRaises(ValueError):
            self.cli("brief", "--json", "--root", str(self.root))
