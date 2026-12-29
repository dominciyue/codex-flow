import unittest
from copy import deepcopy
from io import BytesIO
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

from workbench import __version__, bundle, core, state


def task(tid, *deps, writes=(), reads=()):
    return {
        "id": tid,
        "title": "Review " + tid,
        "role": "build" if writes else "verify",
        "objective": "Check the result",
        "depends_on": list(deps),
        "reads": list(reads),
        "writes": list(writes),
        "acceptance": ["Include evidence"],
    }


def plan_with(*tasks, limit=3):
    return {
        "title": "Review",
        "goal": "Check work",
        "max_parallel": limit,
        "tasks": list(tasks),
    }


def unpack(data):
    with ZipFile(BytesIO(data)) as archive:
        return {name: archive.read(name).decode("utf-8") for name in archive.namelist()}


class BundleTests(unittest.TestCase):
    def test_scheduler_order_builds_and_reproducible_metadata(self):
        plan = plan_with(task("z"), task("con", writes=["src"]), task("next", "con"), task("b"))
        snapshot = state.initial(plan)
        before = deepcopy((plan, snapshot))
        with (
            patch("builtins.open", side_effect=AssertionError),
            patch("io.open", side_effect=AssertionError),
        ):
            data = bundle.build(plan, snapshot)
        self.assertIsInstance(data, bytes)
        self.assertEqual(data, bundle.build(plan, snapshot))
        self.assertEqual(data, bundle.build(plan, snapshot, tasks=["b", "z", "con"]))
        self.assertEqual((plan, snapshot), before)
        with ZipFile(BytesIO(data)) as archive:
            self.assertIsNone(archive.testzip())
            for info in archive.infolist():
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(info.compress_type, ZIP_STORED)
                self.assertEqual(info.create_system, 3)
                self.assertEqual(info.external_attr >> 16, 0o100600)
        files = unpack(data)
        self.assertEqual(list(files), ["README.md", "01-con.txt", "02-z.txt", "03-b.txt"])
        self.assertEqual(files["01-con.txt"], core.task_prompt(plan, snapshot, "con"))
        for text in (__version__, "Revision 0", "build", "manual", "source files", "private"):
            self.assertIn(text, files["README.md"])
        subset = unpack(bundle.build(plan, snapshot, tasks=["b", "z"]))
        self.assertEqual(list(subset), ["README.md", "01-z.txt", "02-b.txt"])
        self.assertNotIn("`con`", subset["README.md"])

    def test_selection_cannot_bypass_conflict_capacity_or_dependencies(self):
        plan = plan_with(
            task("writer", writes=["src"]),
            task("reader", reads=["SRC/a"]),
            task("later", "writer"),
            task("peer"),
            task("extra"),
            limit=2,
        )
        s = state.transition(plan, state.initial(plan), "writer", "start")
        self.assertEqual(core.schedule(plan, s)["batch"], ["peer"])
        self.assertEqual(list(unpack(bundle.build(plan, s))), ["README.md", "01-peer.txt"])
        for invalid in (
            [],
            "peer",
            True,
            [{}],
            ["peer", "peer"],
            ["peer", "missing"],
            ["writer"],
            ["reader"],
            ["extra"],
            ["later"],
            ["../unsafe"],
        ):
            with self.subTest(tasks=invalid), self.assertRaises(ValueError):
                bundle.build(plan, s, tasks=invalid)
        with self.assertRaises(ValueError):
            bundle.build(plan, s, language="fr")
        plan["goal"] = "New goal"
        with self.assertRaises(ValueError):
            bundle.build(plan, s)

    def test_no_empty_bundle_when_running_blocked_or_complete(self):
        plan = plan_with(task("only"))
        running = state.transition(plan, state.initial(plan), "only", "start")
        for snapshot in (
            running,
            state.transition(plan, running, "only", "block", "Waiting"),
            state.transition(plan, running, "only", "finish", "OK", ["verified"]),
        ):
            with self.assertRaisesRegex(ValueError, "没有可开始"):
                bundle.build(plan, snapshot, language="zh")

    def test_unsafe_ids_and_roles_never_reach_zip_metadata_or_index(self):
        for field, value in (
            ("id", "../escape"),
            ("id", "drive:dir"),
            ("id", "task\n"),
            ("role", "verify\n<img src=x>"),
        ):
            plan = plan_with(task("safe"))
            plan["tasks"][0][field] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                bundle.build(plan, state.initial(plan))

    def test_private_text_is_confined_to_plain_brief(self):
        payload = "private\n![image](https://example.invalid/x)\n<script>bad()</script>"
        plan = plan_with(task("parent"), task("child", "parent", reads=["internal/code.py"]))
        plan["title"] = plan["goal"] = plan["tasks"][1]["title"] = payload
        s = state.transition(plan, state.initial(plan), "parent", "start", "history-only")
        s = state.transition(plan, s, "parent", "finish", "private note", ["private evidence"])
        files = unpack(bundle.build(plan, s))
        self.assertEqual(list(files), ["README.md", "01-child.txt"])
        index, brief = files.values()
        self.assertEqual(brief, core.task_prompt(plan, s, "child"))
        self.assertIn("Revision 2", index)
        self.assertNotIn("history-only", index + brief)
        self.assertNotIn(s["plan_fingerprint"], index + brief)
        for value in ("<script>", "![image]", "private note", "private evidence", "internal/"):
            self.assertIn(value, brief)
            self.assertNotIn(value, index)

    def test_demo_translation_preserves_original_fingerprint(self):
        plan = core.read_plan(core.DEFAULT)
        en = core.read_plan(core.DEMO_EN)
        s = state.initial(plan)
        zh = unpack(bundle.build(plan, s, tasks=["map"]))
        self.assertIn("人工分发", zh["README.md"])
        self.assertIn("探索", zh["README.md"])
        self.assertEqual(zh["01-map.txt"], core.task_prompt(plan, s, "map", "zh"))
        english = unpack(bundle.build(plan, s, display=en, language="en", tasks=["map"]))
        self.assertIn("manual", english["README.md"])
        self.assertEqual(english["01-map.txt"], core.task_prompt(en, s, "map", "en"))
        self.assertIn("Map task dependencies", english["01-map.txt"])
        custom = unpack(bundle.build(plan, s, language="en", tasks=["map"]))
        self.assertIn("Task brief", custom["01-map.txt"])
        self.assertIn(plan["tasks"][0]["title"], custom["01-map.txt"])
        with self.assertRaises(ValueError):
            bundle.build(en, s)
        en["tasks"][0]["reads"] = []
        with self.assertRaises(ValueError):
            bundle.build(plan, s, display=en)

    def test_batch_preview_keeps_markdown_and_private_evidence_in_its_own_brief(self):
        plan = plan_with(task("parent"), task("child", "parent"), task("peer"))
        s = state.transition(plan, state.initial(plan), "parent", "start")
        proof = "private:12\n\n---\n\n# Task brief · misleading heading"
        s = state.transition(plan, s, "parent", "finish", "Checked", [proof])
        items = bundle.preview(plan, s)
        self.assertEqual(len(items), 2)
        by_id = {row["id"]: row["text"] for row in items}
        self.assertIn(proof, by_id["child"])
        self.assertNotIn("private", by_id["peer"])
        self.assertEqual(by_id["peer"], core.task_prompt(plan, s, "peer"))

    def test_large_plan_schedules_once_and_only_renders_selected_briefs(self):
        plan = plan_with(*(task(f"job-{i}") for i in range(1200)), limit=6)
        s = state.initial(plan)
        with (
            patch.object(core, "schedule", wraps=core.schedule) as schedule,
            patch.object(core, "task_prompt", wraps=core.task_prompt) as prompt,
        ):
            files = unpack(bundle.build(plan, s, tasks=["job-5"]))
        schedule.assert_called_once_with(plan, s, language=None, display=None)
        prompt.assert_called_once_with(plan, s, "job-5", None)
        self.assertEqual(list(files), ["README.md", "01-job-5.txt"])

    def test_limits_cover_utf8_evidence_and_final_directory(self):
        plan = plan_with(task("x"), task("y", "x"))
        s = state.transition(plan, state.initial(plan), "x", "start")
        s = state.transition(plan, s, "x", "finish", "OK", ["x" * (1024 * 1024)])
        with patch.object(core, "task_prompt", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "1 MiB"):
                bundle.build(plan, s)
        plan = plan_with(task("a"), task("b"))
        plan["goal"] = "字" * 400_000
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            bundle.build(plan, state.initial(plan))
        plan["goal"] = "Small"
        s = state.initial(plan)
        length = len(bundle.build(plan, s))
        with patch.object(bundle, "_MAX_ZIP", length):
            self.assertEqual(len(bundle.build(plan, s)), length)
        for limit in (length - 1, 100):
            with (
                patch.object(bundle, "_MAX_ZIP", limit),
                self.assertRaisesRegex(ValueError, "4 MiB"),
            ):
                bundle.build(plan, s)
