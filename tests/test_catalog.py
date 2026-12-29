from contextlib import chdir, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from workbench import catalog, core, planner, state
from workbench.__main__ import main


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.main = self.root / ".workbench/plan.json"
        self.saved = self.main.parent / "plans"
        self.plan = core.read_plan(core.BASE / "examples/review.en.json")

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8-sig")

    def test_no_fallback_no_parent_search_and_no_writes(self):
        empty = {"plans": [], "skipped": 0}
        self.assertEqual(catalog.list_plans(self.root), empty)
        self.assertFalse(self.main.parent.exists())
        self.write(self.main, self.plan)
        child = self.root / "child"
        child.mkdir()
        self.assertEqual(catalog.list_plans(child), empty)
        self.assertFalse((child / ".workbench").exists())
        self.assertIn("No local plans", catalog.render(empty))
        self.assertIn("未找到", catalog.render(empty, "zh"))

    def test_exact_names_sorted_keys_and_copyable_commands(self):
        self.write(self.main, self.plan)
        keys = ["0123456789abcdef", "fedcba9876543210"]
        for key in reversed(keys):
            self.write(self.saved / f"{key}.json", dict(self.plan, title=key))
        for name in (
            "example.json",
            "a" * 15 + ".json",
            "A" * 16 + ".json",
            "g" * 16 + ".json",
            "b" * 16 + ".state.json",
            "nested/" + "c" * 16 + ".json",
        ):
            self.write(self.saved / name, self.plan)
        original = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch.object(planner, "analyze", side_effect=AssertionError):
            result = catalog.list_plans(self.root)
        self.assertEqual(result["skipped"], 0)
        self.assertEqual([r["key"] for r in result["plans"]], ["main", *keys])
        self.assertEqual(
            result["plans"][0],
            {
                "key": "main",
                "path": ".workbench/plan.json",
                "title": self.plan["title"],
                "revision": 0,
                "completed": 0,
                "total": 4,
                "running": 0,
                "blocked": 0,
                "batch": ["inspect-planner", "inspect-tests"],
            },
        )
        text = catalog.render(result)
        self.assertTrue(text.startswith("main · "))
        self.assertIn("Completed 0/4", text)
        self.assertIn("codex-flow next --plan .workbench/plan.json", text)
        for key in keys:
            self.assertIn(f"codex-flow next --plan .workbench/plans/{key}.json", text)
        self.assertNotIn(str(self.root), text)
        self.assertEqual(
            original, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        )

    def test_saved_progress_and_private_fields(self):
        path = self.saved / "0123456789abcdef.json"
        plan = dict(self.plan, title="Tasks src/private-file", goal="private-goal")
        plan["tasks"][2]["depends_on"] = []
        self.write(path, plan)
        s = state.transition(plan, state.initial(plan), "inspect-tests", "start")
        s = state.transition(
            plan, s, "inspect-tests", "finish", "private-note", ["private-log"]
        )
        s = state.transition(plan, s, "inspect-planner", "start")
        s = state.transition(plan, s, "inspect-planner", "block", "private-reason")
        s = state.transition(plan, s, "verify-review", "start")
        self.write(path.with_suffix(".state.json"), s)
        result = catalog.list_plans(self.root, "zh")
        row = result["plans"][0]
        self.assertEqual(
            [row[k] for k in ("revision", "completed", "running", "blocked")], [5, 1, 1, 1]
        )
        self.assertEqual(row["batch"], core.schedule(plan, s)["batch"])
        self.assertEqual(row["title"], "Tasks …")
        text = catalog.render(result, "zh")
        self.assertIn("已完成 1/4 · 进行中 1 · 已阻塞 1", text)
        self.assertNotIn("private-", text + json.dumps(result))

    def test_printed_command_selects_the_same_plan_and_snapshot(self):
        path = self.saved / "a123456789abcdef.json"
        self.write(path, self.plan)
        snapshot = state.transition(
            self.plan, state.initial(self.plan), "inspect-tests", "start"
        )
        self.write(path.with_suffix(".state.json"), snapshot)
        result = catalog.list_plans(self.root)
        command = catalog.render(result).splitlines()[1].split()
        self.assertEqual(command[0], "codex-flow")
        with chdir(self.root), redirect_stdout(StringIO()) as output:
            self.assertEqual(main([*command[1:], "--json"]), 0)
        selected = json.loads(output.getvalue())
        self.assertFalse(selected["demo"])
        self.assertEqual(selected["revision"], 1)
        self.assertEqual(selected["batch"], ["inspect-planner"])
        self.assertEqual(selected["batch"], result["plans"][0]["batch"])

    def test_corrupt_plan_or_state_never_looks_like_zero_progress(self):
        self.write(self.main, self.plan)
        for i, value in enumerate((None, {}, state.initial(dict(self.plan, goal="private")))):
            path = self.saved / f"{i:016x}.json"
            self.write(path, dict(self.plan, title="private"))
            self.write(path.with_suffix(".state.json"), value)
        (self.saved / "aaaaaaaaaaaaaaaa.json").write_bytes(b"\xffprivate")
        self.write(self.saved / "bbbbbbbbbbbbbbbb.json", {"title": "private"})
        result = catalog.list_plans(self.root)
        self.assertEqual(result["skipped"], 5)
        self.assertEqual([r["key"] for r in result["plans"]], ["main"])
        self.assertIn("Skipped 5", catalog.render(result))
        self.assertNotIn("private", json.dumps(result) + catalog.render(result))

    def test_malformed_state_extensions_and_duplicate_fields(self):
        self.write(self.main, self.plan)
        snapshot = json.dumps(state.initial(self.plan))
        for extra in ('"revision": 0', '"extra": NaN', '"extra": 1e999'):
            with self.subTest(extra=extra):
                self.main.with_suffix(".state.json").write_text(
                    "{" + extra + "," + snapshot[1:], encoding="utf-8"
                )
                self.assertEqual(catalog.list_plans(self.root), {"plans": [], "skipped": 1})

    def test_bad_titles_and_large_files(self):
        for control in ("\n", "\x1b[2J", "\x9b", "\u202e", "\u2028", "\ud800"):
            with self.subTest(control=control):
                self.write(self.main, dict(self.plan, title="private" + control))
                self.assertEqual(catalog.list_plans(self.root), {"plans": [], "skipped": 1})
        self.write(self.main, dict(self.plan, title="x" * 500))
        result = catalog.list_plans(self.root)
        self.assertEqual(len(result["plans"][0]["title"]), 80)
        with patch.object(catalog, "_MAX_BYTES", 32):
            self.assertEqual(catalog.list_plans(self.root), {"plans": [], "skipped": 1})

    def test_hard_linked_plan_and_state_are_not_opened(self):
        outside = self.root / "private.json"
        self.write(outside, self.plan)
        self.saved.mkdir(parents=True)
        try:
            self.main.hardlink_to(outside)
        except OSError as exc:
            self.skipTest(str(exc))
        path = self.saved / "0123456789abcdef.json"
        self.write(path, self.plan)
        other = self.root / "snapshot.json"
        self.write(other, state.initial(self.plan))
        path.with_suffix(".state.json").hardlink_to(other)
        self.assertEqual(catalog.list_plans(self.root), {"plans": [], "skipped": 2})

    def test_linked_files_and_directories(self):
        other = self.root / "other"
        self.write(other / "aaaaaaaaaaaaaaaa.json", self.plan)
        self.main.parent.mkdir()
        try:
            self.saved.symlink_to(other, target_is_directory=True)
            self.main.symlink_to(other / "aaaaaaaaaaaaaaaa.json")
        except OSError as exc:
            self.skipTest(str(exc))
        self.assertEqual(catalog.list_plans(self.root), {"plans": [], "skipped": 2})
        self.main.unlink()
        self.write(self.main, self.plan)
        self.main.with_suffix(".state.json").symlink_to(other / "missing")
        self.assertEqual(catalog.list_plans(self.root), {"plans": [], "skipped": 2})

    def test_reparse_points_and_special_files_are_rejected(self):
        for mode, attributes in (
            (stat.S_IFREG, stat.FILE_ATTRIBUTE_REPARSE_POINT),
            (stat.S_IFIFO, 0),
            (stat.S_IFDIR, 0),
        ):
            info = SimpleNamespace(st_mode=mode, st_nlink=1, st_file_attributes=attributes)
            self.assertFalse(catalog.is_local_file(info))

    def test_replaced_file_is_rejected_before_reading(self):
        self.write(self.main, self.plan)
        other = self.root / "other.json"
        self.write(other, dict(self.plan, title="private"))
        original_open = os.open

        def swap(name, flags, **kwargs):
            if Path(name).name == self.main.name:
                os.replace(other, self.main)
            return original_open(name, flags, **kwargs)

        with patch.object(os, "open", side_effect=swap), patch.object(json, "loads") as parse:
            self.assertEqual(catalog.list_plans(self.root), {"plans": [], "skipped": 1})
            parse.assert_not_called()

    def test_linked_workspace_and_project_root(self):
        self.write(self.main, self.plan)
        child = self.root / "child"
        child.mkdir()
        try:
            (child / ".workbench").symlink_to(self.main.parent, target_is_directory=True)
            (child / "link").symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        for root in (child, child / "link"):
            with self.subTest(root=root):
                self.assertEqual(catalog.list_plans(root), {"plans": [], "skipped": 1})

    def test_bounded_scan_preserves_main_and_deterministic_order(self):
        self.write(self.main, self.plan)
        for key in ("b" * 16, "a" * 16):
            self.write(self.saved / f"{key}.json", self.plan)
        with patch.object(catalog, "_MAX_PLANS", 1):
            result = catalog.list_plans(self.root)
            self.assertEqual([r["key"] for r in result["plans"]], ["main", "a" * 16])
            self.assertEqual(result["skipped"], 1)
        with patch.object(catalog, "_MAX_ENTRIES", 1):
            result = catalog.list_plans(self.root)
            self.assertEqual([r["key"] for r in result["plans"]], ["main"])
            self.assertEqual(result["skipped"], 1)
