"""Plan-free briefs against real local repositories. No model or network required."""

import json
import shutil
import subprocess
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from workbench.__main__ import main


@unittest.skipUnless(shutil.which("git"), "requires Git")
class ChangedReviewTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.flow = self.root / ".workbench"
        self.git("init", "-q")
        self.git("config", "user.name", "Local reviewer")
        self.git("config", "user.email", "review@example.invalid")
        for name in ["README.md", "src/main.py", "src/keep.py", "src/old.py", "src/gone.py"]:
            self.put(name, f"original {name}")
        self.git("add", ".")
        self.git("-c", "commit.gpgsign=false", "commit", "-qm", "initial")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def put(self, name, text="DO_NOT_INCLUDE_FILE_CONTENT"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def cli(self, *args):
        with redirect_stdout(StringIO()) as stream:
            self.assertEqual(main([*args, "--root", str(self.root)]), 0)
        return stream.getvalue()

    def test_first_briefs_are_read_only_and_match_the_saved_batch(self):
        self.put("src/main.py", "staged value")
        self.git("add", "src/main.py")
        self.put("src/main.py")
        self.put("README.md")
        self.put("docs/开发 指南.md")
        self.put("tests/test_main.py")
        index = self.root / ".git/index"
        before = index.read_bytes()
        with (
            patch("workbench.core.read_plan") as read,
            patch("workbench.state.load") as load,
            patch("workbench.dispatch.run_batch") as dispatch,
        ):
            briefs = self.cli("brief", "--changed")
            opts = ["init", "--changed", "--max-parallel", "6"]
            preview = json.loads(self.cli(*opts, "--preview"))
            read.assert_not_called()
            load.assert_not_called()
            dispatch.assert_not_called()
        self.assertFalse(self.flow.exists())
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(briefs.count("# Task brief"), 3)
        self.assertEqual(briefs.count("Write: Read only"), 3)
        self.assertIn("Staged versions may differ", briefs)
        for name in ["README.md", "src/main.py", "tests/test_main.py", "docs/开发 指南.md"]:
            self.assertIn(name, briefs)
        for text in [
            "DO_NOT_INCLUDE_FILE_CONTENT",
            "staged value",
            "keep.py",
            "Review summary",
        ]:
            self.assertNotIn(text, briefs)
        *tasks, synthesis = preview["tasks"]
        self.assertEqual(synthesis["depends_on"], [t["id"] for t in tasks])
        self.assertTrue(all(t["writes"] == [] for t in preview["tasks"]))
        saved = json.loads(self.cli(*opts))
        self.assertEqual(saved["goal"], preview["goal"])
        self.assertEqual(json.loads(Path(saved["plan"]).read_text("utf-8")), preview)
        self.assertEqual(briefs, self.cli("brief", "--batch"))
        self.assertEqual(briefs, self.cli("brief", "--changed"))
        self.assertFalse((self.flow / "plan.state.json").exists())
        with self.assertRaises(FileExistsError):
            self.cli(*opts)

    def test_rename_deletion_and_excluded_names_report_incomplete_scope(self):
        self.git("mv", "src/old.py", "src/new.py")
        (self.root / "src/gone.py").unlink()
        self.put(".env")
        self.put("access_token.py")
        self.put("photo.png")
        # Stage excluded files too, regardless of the user's global Git ignores.
        self.git("add", "-f", ".env", "access_token.py", "photo.png")
        briefs = self.cli("brief", "--changed")
        self.assertIn("src/new.py", briefs)
        self.assertIn("1 of 6 changed paths", briefs)
        for name in ["old.py", "gone.py", ".env", "access_token.py", "photo.png"]:
            self.assertNotIn(name, briefs)
        zh = self.cli("brief", "--changed", "--lang", "zh")
        self.assertIn("6 条改动路径中的 1 条", zh)
        self.assertIn("写入：无", zh)

    def test_clean_or_unsupported_tree_never_falls_back_to_saved_or_demo_plan(self):
        self.put(".workbench/plan.json", "invalid plan")
        self.put(".workbench/plan.state.json", "invalid progress")
        with self.assertRaisesRegex(ValueError, "No local Git changes"):
            self.cli("brief", "--changed")
        (self.root / "src/gone.py").unlink()
        with self.assertRaisesRegex(ValueError, "No eligible"):
            self.cli("init", "--changed", "--preview")
        self.put("src/keep.py")
        self.assertIn("src/keep.py", self.cli("brief", "--changed"))
        self.assertEqual((self.flow / "plan.json").read_text("utf-8"), "invalid plan")

    def test_scope_cap_is_visible_and_orphaned_progress_is_preserved(self):
        for n in range(25):
            self.put(f"src/module{n}.py")
        self.put(".workbench/plan.state.json", "previous work")
        self.assertIn("24 of 25 changed paths", self.cli("brief", "--changed"))
        with self.assertRaises(FileExistsError):
            self.cli("init", "--changed")
        self.assertFalse((self.flow / "plan.json").exists())
        self.assertFalse((self.flow / "plan.state.json.lock").exists())
        self.assertEqual((self.flow / "plan.state.json").read_text("utf-8"), "previous work")

    def test_rejects_ambiguous_inputs_and_non_root(self):
        for other in [
            ["source-1"],
            ["--pack"],
            ["--keyword", "a"],
            ["--budget", "12000"],
            ["--plan", "plan.json"],
            ["--state", "progress.json"],
        ]:
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "by itself"):
                self.cli("brief", "--changed", *other)
        with self.assertRaisesRegex(ValueError, "仓库根目录"):
            main(["brief", "--changed", "--root", str(self.root / "src")])
        self.assertFalse(self.flow.exists())
