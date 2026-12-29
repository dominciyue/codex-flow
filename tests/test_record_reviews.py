"""Human review decisions must apply to the original, unmodified batch together."""

import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workbench import core, state
from workbench.server import Project


def encoded(receipt):
    return base64.b64encode(json.dumps(receipt).encode()).decode("ascii")


class RecordReviewsTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        plan_path = folder / "plan.json"
        plan_path.write_bytes(core.DEFAULT.read_bytes())
        self.plan = core.read_plan(plan_path)
        self.path = folder / "progress.json"
        self.project = Project(plan_path, self.path, folder / "plans")
        self.receipt = core.read_json(core.BASE / "examples/receipt.en.json")
        self.options = dict(
            key="main",
            language="en",
            content=encoded(self.receipt),
            **self.project.handle("revision", {}),
        )
        self.first = dict(id="map", note="Verified dependencies", evidence=["planner.py:15"])
        self.second = dict(id="sample", note="Verified totals", evidence=["log:3", "log:4"])

    def record(self, *items, **changes):
        return self.project.handle(
            "record-reviews", {**self.options, "records": list(items), **changes}
        )

    def test_two_records_one_write_no_answers_or_dispatch(self):
        self.options["draft_session"] = self.project.draft_session
        with (
            patch("workbench.dispatch.run_batch", side_effect=AssertionError),
            patch("workbench.state._write_snapshot", wraps=state._write_snapshot) as publish,
        ):
            self.project.handle("review", self.options)
            publish.assert_not_called()
            data = self.record(self.first, self.second)
            publish.assert_called_once()
        saved = state.load(self.path, self.plan)
        self.assertEqual(data["state"], saved)
        self.assertEqual(saved["revision"], 4)
        self.assertEqual(
            [(row["task"], row["action"]) for row in saved["history"]],
            [("map", "start"), ("map", "finish"), ("sample", "start"), ("sample", "finish")],
        )
        self.assertEqual(data["statuses"]["sources"], "ready")
        self.assertEqual(data["statuses"]["plan-test"], "ready")
        self.assertEqual(saved["tasks"]["sample"]["evidence"], ["log:3", "log:4"])
        self.assertIn("Verified dependencies", data["report"])
        html = self.project.handle("html-report", dict(self.options, revision=4))["html"]
        self.assertIn("Verified totals", html)
        for row in self.receipt["results"]:
            for text in (row["answer"] or row["error"],):
                self.assertNotIn(text, self.path.read_text(encoding="utf-8"))
                self.assertNotIn(text, html)
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.record(self.first)
        with self.assertRaises(ValueError):
            self.record(self.first, revision=4)
        self.assertEqual(before, self.path.read_bytes())

    def test_subset_only_marks_the_selected_task(self):
        result = self.record(self.second, language="zh")
        self.assertEqual(result["state"]["revision"], 2)
        self.assertEqual(result["statuses"]["sample"], "done")
        self.assertEqual(result["statuses"]["map"], "ready")
        self.assertEqual(result["statuses"]["sources"], "ready")
        self.assertTrue(self.project.handle("review", dict(self.options, revision=2))["stale"])

    def test_invalid_second_record_never_commits_the_first(self):
        for invalid in (
            dict(self.second, note=" "),
            dict(self.second, note=None),
            dict(self.second, evidence=[]),
            dict(self.second, evidence=["ok", " "]),
            dict(self.second, evidence="not a list"),
            dict(self.second, evidence=["\ud800"]),
            dict(self.second, answer="unexpected"),
            dict(self.second, id=[]),
            self.first,
            None,
        ):
            with self.subTest(record=invalid), self.assertRaises(ValueError):
                self.record(self.first, invalid)
            self.assertFalse(self.path.exists())

    def test_original_receipt_and_fresh_snapshot_required(self):
        for changes in (
            dict(draft_session="replaced-workspace"),
            dict(revision=False),
            dict(revision=1),
            dict(fingerprint="0" * 64),
            dict(content=encoded(dict(self.receipt, revision=1))),
            dict(content=encoded(dict(self.receipt, plan_fingerprint="0" * 64))),
            dict(content=encoded(dict(self.receipt, results=self.receipt["results"][1:]))),
            dict(content=None),
            dict(content="!"),
            dict(path="ignored.json"),
            dict(records=[]),
            dict(records=None),
            dict(records=[self.first] * 7),
        ):
            with self.subTest(fields=list(changes)), self.assertRaises(ValueError):
                self.record(self.first, **changes)
            self.assertFalse(self.path.exists())

    def test_no_timeout_error_write_or_unavailable_task(self):
        for tid, status in (
            ("sources", "timeout"),
            ("sources", "error"),
            ("plan-test", "ok"),
            ("release", "ok"),
            ("unknown", "ok"),
        ):
            row = dict(
                self.receipt["results"][0],
                id=tid,
                status=status,
                answer="answer" if status == "ok" else "",
                error="" if status == "ok" else "failure",
            )
            with self.subTest(tid=tid, status=status), self.assertRaises(ValueError):
                self.record(
                    dict(self.first, id=tid), content=encoded(dict(self.receipt, results=[row]))
                )
            self.assertFalse(self.path.exists())

    def test_competing_writer_keeps_its_progress(self):
        original = state.initial(self.plan)
        started = state.transition(self.plan, original, "sources", "start")
        state.save(self.path, self.plan, started, 0)
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "状态版本冲突"):
            state.save_reviews(self.path, self.plan, original, [self.first, self.second])
        self.assertEqual(before, self.path.read_bytes())
        with self.assertRaises(ValueError):
            state.save(
                self.path, self.plan, state.transition(self.plan, started, "map", "start"), 0
            )
        self.assertEqual(before, self.path.read_bytes())

    def test_storage_checks_all_reviews_against_the_dispatch_snapshot(self):
        for other, limit in (
            ({"id": "sample", "depends_on": ["map"]}, 2),
            ({"id": "sample"}, 1),
        ):
            plan = {"tasks": [{"id": "map"}, other], "max_parallel": limit}
            initial = state.initial(plan)
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                state.save_reviews(self.path, plan, initial, [self.first, self.second])
            self.assertEqual(state.initial(plan), initial)
            self.assertFalse(self.path.exists())

    def test_six_reviews_validate_the_history_once_per_snapshot(self):
        records = [dict(self.first, id=f"task-{i}") for i in range(6)]
        plan = {"tasks": [{"id": row["id"]} for row in records], "max_parallel": 6}
        initial = state.initial(plan)
        self.path.write_text(json.dumps(initial), encoding="utf-8")
        with patch.object(state, "_check_history", wraps=state._check_history) as check:
            saved = state.save_reviews(self.path, plan, initial, records)
        self.assertEqual(check.call_count, 2)  # Input and the locked on-disk snapshot.
        self.assertEqual(saved["revision"], 12)
        self.assertEqual(state.load(self.path, plan), saved)
        self.assertEqual(initial, state.initial(plan))

    def test_failed_publish_preserves_existing_state_and_cleans_lock(self):
        initial = state.initial(self.plan)
        self.path.write_text(json.dumps(initial), encoding="utf-8")
        before = self.path.read_bytes()
        with (
            patch("workbench.state.os.replace", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            self.record(self.first, self.second)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(
            sorted(p.name for p in self.path.parent.iterdir()), ["plan.json", "progress.json"]
        )
        self.assertEqual(self.record(self.first)["state"]["revision"], 2)
