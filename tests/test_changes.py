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

    def test_base_compares_commits_only_and_checks_both_rename_paths(self):
        td, root = self.repo()
        with td:
            for name, content in (
                ("旧 名.txt", "unique rename content"),
                ("remove me.txt", "gone"),
                ("edit.txt", "before"),
                ("local.txt", "unchanged in history"),
                (".gitattributes", "*.txt diff=example\n"),
            ):
                (root / name).write_text(content, encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-qm", "base")
            git(root, "tag", "-a", "review-base", "-m", "annotated tag")
            (root / "src").mkdir()
            git(root, "mv", "旧 名.txt", "src/新 名.txt")
            git(root, "rm", "-q", "remove me.txt")
            (root / "edit.txt").write_text("after", encoding="utf-8")
            (root / "src/新增 文件.txt").write_text("brand new", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-qm", "head")

            git(root, "config", "diff.renames", "false")
            git(root, "config", "diff.external", "nonexistent-external-diff")
            git(root, "config", "diff.example.textconv", "nonexistent-textconv")
            (root / "local.txt").write_text("staged", encoding="utf-8")
            git(root, "add", "local.txt")
            (root / "local.txt").write_text("unstaged", encoding="utf-8")
            (root / "untracked.txt").write_text("keep", encoding="utf-8")
            index = root / ".git/index"
            before = index.read_bytes()
            plan = self.plan(
                ("one", ["src", "edit.txt", "remove me.txt"]), ("two", ["src/新 名.txt"])
            )
            result = inspect_changes(root, plan, base="review-base")

            self.assertEqual(set(result), {"files", "outside", "ambiguous", "warnings"})
            self.assertIn("committed", result["warnings"][0])
            self.assertEqual(result["outside"], ["旧 名.txt"])
            self.assertEqual(result["ambiguous"], ["src/新 名.txt"])
            self.assertEqual(
                {f["path"]: (f["status"], f["owners"]) for f in result["files"]},
                {
                    "旧 名.txt": ("renamed", []),
                    "src/新 名.txt": ("renamed", ["one", "two"]),
                    "src/新增 文件.txt": ("added", ["one"]),
                    "edit.txt": ("modified", ["one"]),
                    "remove me.txt": ("deleted", ["one"]),
                },
            )
            self.assertEqual(index.read_bytes(), before)
            self.assertEqual((root / "local.txt").read_bytes(), b"unstaged")
            self.assertEqual((root / "untracked.txt").read_bytes(), b"keep")

    def test_explicit_head_compares_endpoints_even_when_branches_diverge(self):
        td, root = self.repo()
        with td:
            git(root, "commit", "--allow-empty", "-qm", "common ancestor")
            git(root, "branch", "review/topic")
            (root / "base.txt").write_text("base only", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-qm", "base")
            base = git(root, "rev-parse", "HEAD")
            git(root, "checkout", "-q", "review/topic")
            (root / "topic.txt").write_text("topic only", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-qm", "topic")
            git(root, "checkout", "-q", "--detach", base)

            plan = self.plan(("base", ["base.txt"]), ("topic", ["topic.txt"]))
            result = inspect_changes(root, plan, ["topic"], base=base, head="review/topic")
            self.assertEqual(result["outside"], ["base.txt"])
            self.assertEqual(
                result["files"],
                [
                    {"path": "base.txt", "status": "deleted", "owners": []},
                    {"path": "topic.txt", "status": "added", "owners": ["topic"]},
                ],
            )
            self.assertEqual(git(root, "rev-parse", "HEAD"), base)
            self.assertEqual(inspect_changes(root, plan, base=base[:12])["files"], [])

    def test_rejects_head_alone_options_revision_expressions_and_non_commits(self):
        td, root = self.repo()
        with td:
            git(root, "commit", "--allow-empty", "-qm", "base")
            plan = self.plan(("one", ["src"]))
            with self.assertRaisesRegex(ValueError, "--base"):
                inspect_changes(root, plan, head="HEAD")
            tree = git(root, "rev-parse", "HEAD^{tree}")
            for ref in (
                "",
                "--output=unexpected",
                "--help",
                "HEAD~0",
                "HEAD@{0}",
                "HEAD..HEAD",
                "HEAD^{commit}",
                "HEAD:src",
                "HEAD; echo unexpected",
                "unknown-ref",
                tree,
            ):
                with self.subTest(base=ref), self.assertRaisesRegex(ValueError, "--base"):
                    inspect_changes(root, plan, base=ref)
            for ref in ("", "--stat", "unknown-ref", tree):
                with self.subTest(head=ref), self.assertRaisesRegex(ValueError, "--head"):
                    inspect_changes(root, plan, base="HEAD", head=ref)
            self.assertFalse((root / "unexpected").exists())


if __name__ == "__main__":
    unittest.main()
