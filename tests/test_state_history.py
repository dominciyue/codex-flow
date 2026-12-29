import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from workbench import state

PLAN = {
    "max_parallel": 2,
    "tasks": [
        {"id": "leaf", "depends_on": ["child"]},
        {"id": "child", "depends_on": ["root"]},
        {"id": "root"},
        {"id": "peer"},
    ],
}


def cycle(snapshot):
    snapshot = state.transition(PLAN, snapshot, "root", "start")
    snapshot = state.transition(PLAN, snapshot, "root", "finish", "verified", ["test passed"])
    return state.transition(PLAN, snapshot, "root", "reopen", "changed")


class HistoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "state.json"
        self.snapshot = cycle(state.initial(PLAN))

    def assert_invalid(self, snapshot):
        before = deepcopy(snapshot)
        self.path.write_text(json.dumps(snapshot), encoding="utf-8")
        original = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "事件记录无效"):
            state.load(self.path, PLAN)
        with self.assertRaisesRegex(ValueError, "事件记录无效"):
            state.transition(PLAN, snapshot, "peer", "start")
        self.assertEqual(snapshot, before)
        self.assertEqual(self.path.read_bytes(), original)

    def test_history_and_revision_must_agree(self):
        for revision in (None, -1, 0, 2, 4, 3.0, "3"):
            with self.subTest(revision=revision):
                self.assert_invalid({**self.snapshot, "revision": revision})
        for revision in (True, False):
            with self.subTest(revision=revision):
                history = self.snapshot["history"][: int(revision)]
                self.assert_invalid({**self.snapshot, "revision": revision, "history": history})
        for history in (None, {}, "abc", [None, None, None]):
            with self.subTest(history=history):
                self.assert_invalid({**self.snapshot, "history": history})

    def test_required_fields_and_action_payloads(self):
        for key in ("task", "action", "at", "note"):
            with self.subTest(missing=key):
                snapshot = deepcopy(self.snapshot)
                del snapshot["history"][0][key]
                self.assert_invalid(snapshot)
        for index, field, values in (
            (0, "task", ["missing", "", None, []]),
            (0, "action", ["unknown", "", None, {}]),
            (0, "at", ["  ", None, 1]),
            (0, "note", [None, 42, "\ud800"]),
            (0, "evidence", [["unexpected"]]),
            (0, "reset", [["child"]]),
            (1, "note", [" "]),
            (1, "evidence", [None, [], "log", {}, [" "], ["log", 3], ["\udfff"]]),
            (2, "note", [" "]),
            (2, "reset", [None, "child", {}, [None], [["child"]], ["child", " "]]),
        ):
            for value in values:
                with self.subTest(index=index, field=field, value=value):
                    snapshot = deepcopy(self.snapshot)
                    snapshot["history"][index][field] = value
                    self.assert_invalid(snapshot)

    def test_reopen_references_all_and_only_descendants_once(self):
        for reset in (
            ["child"],
            ["child", "missing"],
            ["child", "root"],
            ["child", "peer"],
            ["child", "child"],
        ):
            with self.subTest(reset=reset):
                snapshot = deepcopy(self.snapshot)
                snapshot["history"][-1]["reset"] = reset
                self.assert_invalid(snapshot)

    def test_current_review_must_match_the_recorded_outcome(self):
        started = state.transition(PLAN, state.initial(PLAN), "root", "start")
        done = state.transition(PLAN, started, "root", "finish", "verified", ["file:42"])
        for base, changes in (
            (started, {"status": "done", "note": "unrecorded", "evidence": ["file:9"]}),
            (done, {"status": "running"}),
            (done, {"note": "different summary"}),
            (done, {"evidence": ["other:1"]}),
        ):
            with self.subTest(changes=changes):
                snapshot = deepcopy(base)
                snapshot["tasks"]["root"].update(changes)
                self.assert_invalid(snapshot)

    def test_history_cannot_complete_a_task_twice_without_reopening(self):
        snapshot = state.transition(PLAN, state.initial(PLAN), "root", "start")
        snapshot = state.transition(PLAN, snapshot, "root", "finish", "checked", ["file:1"])
        snapshot["history"].append(deepcopy(snapshot["history"][-1]))
        snapshot["revision"] += 1
        self.assert_invalid(snapshot)

    def test_reopen_clears_descendant_reviews_even_after_upstream_finishes_again(self):
        snapshot = state.initial(PLAN)
        for tid in ("root", "child", "leaf"):
            snapshot = state.transition(PLAN, snapshot, tid, "start")
            snapshot = state.transition(PLAN, snapshot, tid, "finish", "checked", ["old"])
        old_child = snapshot["tasks"]["child"]
        snapshot = state.transition(PLAN, snapshot, "root", "reopen", "new inputs")
        snapshot = state.transition(PLAN, snapshot, "root", "start")
        snapshot = state.transition(PLAN, snapshot, "root", "finish", "checked", ["new"])
        self.assertEqual(state.statuses(PLAN, snapshot)["child"], "ready")
        snapshot["tasks"]["child"] = old_child
        self.assert_invalid(snapshot)

    def test_legacy_finish_keeps_evidence_and_retry_keeps_the_block_reason(self):
        snapshot = state.transition(PLAN, state.initial(PLAN), "root", "start")
        snapshot = state.transition(PLAN, snapshot, "root", "block", "missing source")
        snapshot = state.transition(PLAN, snapshot, "root", "retry", "try again")
        snapshot = state.transition(PLAN, snapshot, "root", "start", "new run")
        self.assertEqual(snapshot["tasks"]["root"]["note"], "missing source")
        snapshot = state.transition(PLAN, snapshot, "root", "finish", "ok", ["test:1"])
        del snapshot["history"][-1]["evidence"]
        self.path.write_text(json.dumps(snapshot), encoding="utf-8")
        self.assertEqual(state.load(self.path, PLAN), snapshot)

    def test_inconsistent_review_never_replaces_the_saved_state(self):
        running = state.transition(PLAN, state.initial(PLAN), "root", "start")
        state.save(self.path, PLAN, running, 0)
        original = self.path.read_bytes()
        done = state.transition(PLAN, running, "root", "finish", "ok", ["file:1"])
        done["history"][-1]["evidence"] = ["different:5"]
        with self.assertRaisesRegex(ValueError, "事件记录无效"):
            state.save(self.path, PLAN, done, 1)
        self.assertEqual(self.path.read_bytes(), original)

    def test_legacy_history_survives_load_transition_and_save(self):
        snapshot = self.snapshot
        for event in snapshot["history"]:
            del event["evidence"], event["reset"]
        snapshot["history"][0]["note"] = "旧版 📋"
        snapshot["history"][0]["extra"] = {"source": "旧版", "weight": 0.5}
        self.path.write_text(json.dumps(snapshot), encoding="utf-8-sig")
        loaded = state.load(self.path, PLAN)
        self.assertEqual(loaded, snapshot)
        updated = state.transition(PLAN, loaded, "root", "start", evidence=["ignored"])
        state.save(self.path, PLAN, updated, loaded["revision"])
        self.assertEqual(state.load(self.path, PLAN)["history"][:-1], snapshot["history"])
        self.assertEqual(updated["history"][-1]["evidence"], [])
        self.assertEqual(loaded, snapshot)

    def test_validating_repeated_reopens_needs_one_descendant_walk(self):
        snapshot = cycle(cycle(self.snapshot))
        with (
            patch.object(state, "_descendants", wraps=state._descendants) as walk,
            patch.object(state, "transition", side_effect=AssertionError),
        ):
            self.assertEqual(state.statuses(PLAN, snapshot)["root"], "ready")
        walk.assert_called_once()

    def test_invalid_files_cannot_be_overwritten_as_new_state(self):
        new = state.transition(PLAN, state.initial(PLAN), "root", "start")
        empty = json.dumps(state.initial(PLAN))
        duplicate = '{"history": [{"task": "lost"}], ' + empty[1:]
        nonfinite = '{"weight": NaN, ' + empty[1:]
        overflow = '{"weight": 1e999, ' + empty[1:]
        for data in (
            b"",
            b"\xff",
            b'{"revision":',
            duplicate.encode(),
            nonfinite.encode(),
            overflow.encode(),
        ):
            with self.subTest(data=data):
                self.path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "状态文件无效"):
                    state.save(self.path, PLAN, new, 0)
                self.assertEqual(self.path.read_bytes(), data)
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_failed_read_does_not_fall_back_to_a_fresh_snapshot(self):
        new = state.transition(PLAN, state.initial(PLAN), "root", "start")
        original = json.dumps(self.snapshot).encode()
        self.path.write_bytes(original)
        for error in (PermissionError, FileNotFoundError):
            with (
                self.subTest(error=error),
                patch.object(Path, "exists", return_value=False),
                patch.object(Path, "read_text", side_effect=error),
                self.assertRaisesRegex(ValueError, "状态文件无效"),
            ):
                state.save(self.path, PLAN, new, 0)
            self.assertEqual(self.path.read_bytes(), original)
            self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_invalid_input_text_does_not_create_unwritable_history(self):
        initial = state.initial(PLAN)
        with self.assertRaises(ValueError):
            state.transition(PLAN, initial, "root", "start", "\ud800")
        self.assertEqual(initial, state.initial(PLAN))

    def test_invalid_incoming_history_preserves_existing_file(self):
        started = state.transition(PLAN, state.initial(PLAN), "root", "start")
        state.save(self.path, PLAN, started, 0)
        original = self.path.read_bytes()
        blocked = state.transition(PLAN, started, "root", "block", "waiting")
        blocked["history"][-1]["note"] = ""
        with self.assertRaisesRegex(ValueError, "事件记录无效"):
            state.save(self.path, PLAN, blocked, 1)
        self.assertEqual(self.path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
