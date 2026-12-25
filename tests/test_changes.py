import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from workbench.changes import inspect_changes


def git(root, *args):
    return subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ).stdout.strip()


class InspectChangesTests(unittest.TestCase):
    def repo(self):
        td = tempfile.TemporaryDirectory()
        root = Path(td.name)
        git(root, "init", "-q")
        git(root, "config", "user.email", "test@example.com")
        git(root, "config", "user.name", "Test")
        return td, root

    @staticmethod
    def plan(*rules):
        return {"tasks": [{"id": task, "writes": paths} for task, paths in rules]}

    def test_ownership_literal_prefixes_and_selected_unknown(self):
        td, root = self.repo()
        with td:
            for name in (
                "src/a.txt",
                "src/sub/b.txt",
                "src2/c.txt",
                ".hidden",
                "dir/有 空.txt",
            ):
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("x", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-qm", "base")
            (root / "src/a.txt").write_text("changed", encoding="utf-8")
            (root / "src/sub/b.txt").write_text("changed", encoding="utf-8")
            (root / "src2/c.txt").write_text("changed", encoding="utf-8")
            (root / ".hidden").write_text("changed", encoding="utf-8")
            (root / "dir/有 空.txt").write_text("changed", encoding="utf-8")
            result = inspect_changes(
                root, self.plan(("one", ["src"]), ("two", ["src/sub", ".hidden"]))
            )
            by_path = {x["path"]: x for x in result["files"]}
            self.assertEqual(by_path["src/a.txt"]["owners"], ["one"])
            self.assertEqual(by_path["src/sub/b.txt"]["owners"], ["one", "two"])
            self.assertEqual(by_path["src2/c.txt"]["owners"], [])
            self.assertEqual(by_path[".hidden"]["owners"], ["two"])
            self.assertIn("dir/有 空.txt", result["outside"])
            self.assertIn("src/sub/b.txt", result["ambiguous"])
            with self.assertRaises(ValueError):
                inspect_changes(root, self.plan(("one", ["src"])), ["missing"])

    def test_statuses_staged_unstaged_rename_delete_add_and_untracked(self):
        td, root = self.repo()
        with td:
            for name, content in (
                ("staged.txt", "one"),
                ("unstaged.txt", "one"),
                ("old name.txt", "rename me"),
                ("delete.txt", "gone"),
            ):
                (root / name).write_text(content, encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-qm", "base")
            (root / "staged.txt").write_text("two", encoding="utf-8")
            git(root, "add", "staged.txt")
            (root / "unstaged.txt").write_text("two", encoding="utf-8")
            git(root, "mv", "old name.txt", "new 名.txt")
            git(root, "rm", "delete.txt")
            (root / "added.txt").write_text("new", encoding="utf-8")
            result = inspect_changes(
                root,
                self.plan(
                    (
                        "all",
                        [
                            "staged.txt",
                            "unstaged.txt",
                            "old name.txt",
                            "new 名.txt",
                            "delete.txt",
                            "added.txt",
                        ],
                    )
                ),
            )
            by_path = {x["path"]: x for x in result["files"]}
            self.assertEqual(by_path["staged.txt"]["status"], "modified")
            self.assertEqual(by_path["unstaged.txt"]["status"], "modified")
            self.assertEqual(by_path["delete.txt"]["status"], "deleted")
            self.assertEqual(by_path["added.txt"]["status"], "untracked")
            self.assertEqual(by_path["old name.txt"]["status"], "renamed")
            self.assertEqual(by_path["new 名.txt"]["status"], "renamed")
            self.assertEqual(by_path["new 名.txt"]["owners"], ["all"])

    def test_non_repository_and_existing_changes_are_not_mutated(self):
        td, root = self.repo()
        with td:
            (root / "keep.txt").write_text("base", encoding="utf-8")
            git(root, "add", "keep.txt")
            git(root, "commit", "-qm", "base")
            (root / "keep.txt").write_text("user edit", encoding="utf-8")
            before = (root / "keep.txt").read_bytes()
            inspect_changes(root, self.plan(("t", ["keep.txt"])))
            self.assertEqual((root / "keep.txt").read_bytes(), before)
            with tempfile.TemporaryDirectory() as other:
                with self.assertRaises(ValueError):
                    inspect_changes(Path(other), self.plan(("t", ["x"])))


if __name__ == "__main__":
    unittest.main()
