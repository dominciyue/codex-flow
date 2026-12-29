import copy
import json
import unittest
from unittest.mock import patch

from workbench import core, nextstep, state


def task(tid, *deps, write=False):
    return {
        "id": tid,
        "title": tid.capitalize(),
        "role": "build" if write else "verify",
        "depends_on": list(deps),
        "objective": "private-objective",
        "reads": [] if write else ["private-dir/module.py"],
        "writes": ["private-dir"] if write else [],
        "acceptance": ["private-check"],
        "extra": "private-extension",
    }


def plan_with(*tasks, limit=2):
    return {
        "title": "private-plan",
        "goal": "private-goal",
        "max_parallel": limit,
        "tasks": list(tasks),
    }


class NextStepTests(unittest.TestCase):
    def test_batch_matches_scheduler_order_and_inputs_are_unchanged(self):
        plan = plan_with(task("last"), task("first"), task("child", "first"), task("extra"))
        snapshot = state.initial(plan)
        before = copy.deepcopy((plan, snapshot))
        result = nextstep.suggest(plan, snapshot)
        self.assertEqual(result["batch"], core.schedule(plan, snapshot)["batch"])
        self.assertEqual(result["batch"], ["first", "last"])
        self.assertEqual(result["mode"], "ready")
        self.assertEqual(
            result["tasks"],
            [
                {"id": "first", "title": "First", "role": "verify", "status": "ready"},
                {"id": "last", "title": "Last", "role": "verify", "status": "ready"},
            ],
        )
        self.assertIn("Completed 0/4", nextstep.render(result))
        self.assertIn("Next batch", nextstep.render(result))
        self.assertNotIn("private-", json.dumps(result) + nextstep.render(result))
        self.assertEqual((plan, snapshot), before)

    def test_spare_capacity_and_running_before_blocked(self):
        plan = plan_with(task("a"), task("b"), task("c"), task("d", "a"))
        s = state.transition(plan, state.initial(plan), "a", "start")
        s = state.transition(plan, s, "a", "block", "private-reason")
        s = state.transition(plan, s, "b", "start")
        self.assertEqual(nextstep.suggest(plan, s)["batch"], ["c"])
        s = state.transition(plan, s, "c", "start")
        result = nextstep.suggest(plan, s)
        self.assertEqual(result["batch"], [])
        self.assertEqual(result["mode"], "running")
        self.assertEqual([t["id"] for t in result["tasks"]], ["b", "c"])
        self.assertIn("In progress", nextstep.render(result))
        self.assertNotIn("private-", json.dumps(result))

    def test_capacity_or_file_conflict_can_exclude_a_ready_task(self):
        for limit, write in [(1, False), (2, True)]:
            with self.subTest(limit=limit):
                plan = plan_with(task("active", write=write), task("other"), limit=limit)
                s = state.transition(plan, state.initial(plan), "active", "start")
                self.assertEqual(state.statuses(plan, s)["other"], "ready")
                result = nextstep.suggest(plan, s)
                self.assertEqual(result["mode"], "running")
                self.assertEqual(result["batch"], [])
                self.assertEqual([t["id"] for t in result["tasks"]], ["active"])

    def test_block_retry_and_completion_do_not_disclose_notes_or_evidence(self):
        plan = plan_with(task("one"), task("two", "one"))
        s = state.transition(plan, state.initial(plan), "one", "start")
        s = state.transition(plan, s, "one", "finish", "private-note", ["private-evidence"])
        s = state.transition(plan, s, "two", "start")
        s = state.transition(plan, s, "two", "block", "private-blocker")
        result = nextstep.suggest(plan, s)
        self.assertEqual(result["mode"], "blocked")
        self.assertEqual(result["tasks"][0]["status"], "blocked")
        self.assertEqual(result["batch"], [])
        self.assertEqual((result["revision"], result["completed"], result["total"]), (4, 1, 2))
        self.assertIn("retrying", nextstep.render(result))
        self.assertNotIn("private-", json.dumps(result) + nextstep.render(result))
        s = state.transition(plan, s, "two", "retry")
        self.assertEqual(nextstep.suggest(plan, s)["batch"], ["two"])
        s = state.transition(plan, s, "two", "start")
        s = state.transition(plan, s, "two", "finish", "private-note", ["private-evidence"])
        result = nextstep.suggest(plan, s, language="zh")
        self.assertEqual(result["mode"], "done")
        self.assertEqual(result["tasks"], [])
        self.assertEqual(result["batch"], [])
        self.assertIn("已完成 2/2", nextstep.render(result))
        self.assertIn("全部任务已完成", nextstep.render(result))
        self.assertNotIn("private-", json.dumps(result) + nextstep.render(result))

    def test_waiting_fallback_never_invents_a_batch(self):
        plan = plan_with(task("a"))
        with patch.object(
            core, "schedule", return_value={"batch": [], "statuses": {"a": "pending"}}
        ):
            result = nextstep.suggest(plan, state.initial(plan))
        self.assertEqual(result["mode"], "waiting")
        self.assertEqual(result["tasks"], [])
        self.assertIn("dependencies", nextstep.render(result))

    def test_locale_override_and_no_write_commands(self):
        plan = plan_with(task("inspect"))
        plan["title"] = "核验调度"
        s = state.initial(plan)
        text = nextstep.render(nextstep.suggest(plan, s))
        self.assertIn("下一批", text)
        self.assertIn("验证", text)
        self.assertIn("Next batch", nextstep.render(nextstep.suggest(plan, s, language="en")))
        plan["language"] = "en"
        s = state.initial(plan)
        self.assertEqual(nextstep.suggest(plan, s)["language"], "en")
        for lang in ("en", "zh"):
            text = nextstep.render(nextstep.suggest(plan, s, language=lang))
            self.assertIn("codex-flow brief", text)
            self.assertNotRegex(text, r"codex-flow (start|finish|block|retry|reopen|dispatch)")
        with self.assertRaises(ValueError):
            nextstep.suggest(plan, s, language="fr")

    def test_control_characters_rejected_in_json_and_text(self):
        for control in (
            "\n",
            "\r",
            "\t",
            "\x00",
            "\x1b[2J",
            "\x7f",
            "\x9b",
            "\u202e",
            "\u2028",
        ):
            with self.subTest(control=control):
                plan = plan_with(task("a"))
                result = nextstep.suggest(plan, state.initial(plan))
                title = "unsafe" + control + "private-tail"
                plan["tasks"][0]["title"] = title
                with self.assertRaisesRegex(ValueError, "control"):
                    nextstep.suggest(plan, state.initial(plan))
                result["tasks"][0]["title"] = title
                with self.assertRaisesRegex(ValueError, "control"):
                    nextstep.render(result)

    def test_long_titles_and_many_blockers_keep_text_short(self):
        plan = plan_with(*(task(f"t{i}") for i in range(9)))
        plan["tasks"][0]["title"] = "Review src/private-file C:\\private-file " + "x" * 10000
        s = state.initial(plan)
        for t in plan["tasks"]:
            s = state.transition(plan, s, t["id"], "start")
            s = state.transition(plan, s, t["id"], "block", "private-note")
        result = nextstep.suggest(plan, s)
        self.assertEqual(len(result["tasks"]), 9)
        self.assertNotIn("private-", json.dumps(result))
        text = nextstep.render(result)
        self.assertIn("Plus 3 more", text)
        self.assertNotIn("x" * 80, text)

    def test_mismatched_snapshot_is_rejected(self):
        plan = plan_with(task("one"))
        snapshot = state.initial(plan)
        plan["goal"] = "Changed"
        with self.assertRaises(ValueError):
            nextstep.suggest(plan, snapshot)
