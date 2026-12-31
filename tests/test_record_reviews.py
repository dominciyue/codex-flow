"""Human review decisions must apply to the original, unmodified batch together."""

import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workbench import core, receipts, state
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
        view = self.project.handle("review", dict(self.options, revision=2))
        self.assertTrue(view["stale"])
        self.assertEqual(view["recorded"], ["sample"])
        self.assertEqual(receipts.answered(view), {"map"})
        self.assertIn("Continue with this receipt · map", receipts.render(view))
        filtered = receipts.select(view, ["map"], summary=True)
        self.assertNotIn("sample", json.dumps(filtered))
        self.assertNotIn("plan_fingerprint", filtered)
        self.assertNotIn("receipt_fingerprint", json.dumps(filtered))
        self.assertIn("可用原回执继续复核 · map", receipts.render(filtered, language="zh"))

    def test_preview_and_save_merge_assessments_in_one_write(self):
        first = dict(title="Missing test", citation=1, impact="high", signal="confirmed")
        second = dict(title="Missing  test", citation=2, impact="medium", signal="refuted")
        records = [dict(self.first, finding=first), dict(self.second, finding=second)]
        preview = self.project.handle("preview-reviews", dict(self.options, records=records))
        self.assertFalse(self.path.exists())
        (issue,) = preview["findings"]
        self.assertEqual((issue["verdict"], issue["basis"]), ("verify", "conflict"))
        self.assertIsNone(issue.pop("previous_decision"))
        self.assertIsNone(issue["decision"])
        self.assertEqual([s["evidence"] for s in issue["sources"]], ["planner.py:15", "log:4"])
        with patch("workbench.state._write_snapshot", wraps=state._write_snapshot) as write:
            saved = self.record(*records)
            write.assert_called_once()
        self.assertEqual(saved["findings"], [issue])
        self.assertEqual(saved["recorded"], ["map", "sample"])
        self.assertEqual(saved["state"]["revision"], 6)
        self.assertNotIn("Synthetic example", self.path.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            self.project.handle("preview-reviews", dict(self.options, records=records))

    def test_one_decision_covers_both_sources_in_the_same_write(self):
        claim = dict(title="Retry", citation=1, impact="high", signal="refuted")
        rows = [
            dict(self.first, finding=claim),
            dict(self.second, finding=dict(claim, signal="confirmed", citation=2)),
        ]
        args = dict(self.options, records=rows)
        preview = self.project.handle("preview-reviews", args)
        decision = dict(finding="F5", verdict="now", reason="Second trace reproduced the retry")
        fields = dict(preview_key=preview["preview_key"], decisions=[decision])
        updated = self.project.handle("preview-reviews", {**args, **fields})
        (issue,) = updated["findings"]
        self.assertEqual((issue["suggestion"], issue["verdict"]), ("verify", "now"))
        self.assertEqual(issue["decision"]["revision"], 7)
        self.assertFalse(self.path.exists())
        with patch("workbench.state._write_snapshot", wraps=state._write_snapshot) as write:
            saved = self.record(*rows, **fields)
            write.assert_called_once()
        self.assertEqual(saved["recorded"], ["map", "sample"])
        self.assertIsNone(issue.pop("previous_decision"))
        self.assertEqual(saved["findings"], [issue])
        history = state.load(self.path, self.plan)["history"]
        self.assertEqual([e["action"] for e in history[4:]], ["finding", "finding", "decide"])
        self.assertNotIn(fields["preview_key"], self.path.read_text("utf-8"))
        self.assertIn(decision["reason"], saved["report"])
        html = self.project.handle("html-report", dict(self.options, revision=7))["html"]
        self.assertIn(decision["reason"], html)

    def test_decisions_are_bound_to_exact_records_and_cannot_partially_apply(self):
        claim = dict(title="Retry", citation=1, impact="high", signal="confirmed")
        other = dict(claim, title="Totals", signal="uncertain")
        rows = [dict(self.first, finding=claim), dict(self.second, finding=other)]
        args = dict(self.options, records=rows)
        key = self.project.handle("preview-reviews", args)["preview_key"]
        first = dict(finding="F5", verdict="now", reason="Reproduced")
        second = dict(finding="F6", verdict="verify", reason="Need a second trace")
        for bad in (
            None,
            {},
            [None],
            [first, first],
            [first, dict(second, finding="F9")],
            [first, dict(second, finding=[])],
            [first, dict(second, verdict="later")],
            [first, dict(second, verdict="other")],
            [first, dict(second, task="map")],
            [first, dict(second, reason=" ")],
            [first, dict(second, reason="a\nb")],
            [first, dict(second, reason="x" * 501)],
        ):
            for op in ("preview-reviews", "record-reviews"):
                with self.subTest(op=op, decisions=bad), self.assertRaises(ValueError):
                    self.project.handle(op, dict(args, decisions=bad, preview_key=key))
                self.assertFalse(self.path.exists())
        for changed in (
            list(reversed(rows)),
            [dict(rows[0], evidence=["new:1"]), rows[1]],
            [dict(rows[0], finding=dict(claim, title="Different claim")), rows[1]],
        ):
            with self.assertRaisesRegex(ValueError, "重新预览"):
                self.record(*changed, decisions=[first], preview_key=key)
        with self.assertRaisesRegex(ValueError, "重新预览"):
            self.record(*rows, decisions=[first])
        self.assertFalse(self.path.exists())
        saved = self.record(*rows, decisions=[first, second], preview_key=key)
        self.assertEqual(saved["state"]["revision"], 8)
        self.assertEqual([r["decision"]["revision"] for r in saved["findings"]], [7, 8])

    def test_deciding_on_a_resumed_receipt_replaces_only_the_affected_decision(self):
        claim = dict(title="Retry", citation=1, impact="high", signal="confirmed")
        first = dict(self.first, finding=claim)
        preview = self.project.handle("preview-reviews", dict(self.options, records=[first]))
        old = dict(finding="F3", verdict="now", reason="Two requests")
        self.record(first, preview_key=preview["preview_key"], decisions=[old])
        before = self.path.read_bytes()
        unrelated = dict(self.second, finding=dict(claim, title="Other"))
        opts = dict(self.options, revision=4, records=[unrelated])
        preview = self.project.handle("preview-reviews", opts)
        new = dict(finding="F3", verdict="skip", reason="Only one charge")
        with self.assertRaisesRegex(ValueError, "本次复核"):
            self.record(
                unrelated, revision=4, decisions=[new], preview_key=preview["preview_key"]
            )
        second = dict(self.second, finding=dict(claim, signal="refuted"))
        opts["records"] = [second]
        preview = self.project.handle("preview-reviews", opts)
        self.assertEqual(preview["findings"][0]["previous_decision"]["reason"], old["reason"])
        self.assertEqual(before, self.path.read_bytes())
        result = self.record(
            second, revision=4, decisions=[new], preview_key=preview["preview_key"]
        )
        self.assertEqual(result["recorded"], ["map", "sample"])
        self.assertEqual(result["findings"][0]["decision"]["reason"], new["reason"])
        self.assertEqual(result["state"]["history"][3]["note"], old["reason"])
        self.assertEqual(result["state"]["revision"], 8)

    def test_bad_assessment_cannot_commit_any_completions(self):
        good = dict(title="Missing test", citation=1, impact="high", signal="confirmed")
        for invalid in (
            None,
            [],
            {},
            dict(good, task="map"),
            dict(good, verdict="now"),
            dict(good, citation=True),
            dict(good, citation=3),
            dict(good, title="x\ny"),
            dict(good, signal="now"),
            dict(good, impact="critical"),
        ):
            rows = [dict(self.first, finding=good), dict(self.second, finding=invalid)]
            for op in ("preview-reviews", "record-reviews"):
                with self.subTest(op=op, invalid=invalid), self.assertRaises(ValueError):
                    self.project.handle(op, dict(self.options, records=rows))
                self.assertFalse(self.path.exists())

    def test_new_source_warns_before_retiring_decision_and_resumes_the_same_receipt(self):
        claim = dict(title="Retry", citation=1, impact="high", signal="confirmed")
        self.record(dict(self.first, finding=claim))
        self.project.handle(
            "decide",
            dict(
                self.options,
                revision=3,
                fields=dict(finding="F3", verdict="now", reason="Trace A"),
            ),
        )
        before = self.path.read_bytes()
        record = dict(self.second, finding=dict(claim, signal="refuted"))
        opts = dict(self.options, records=[record], revision=4)
        (row,) = self.project.handle("preview-reviews", opts)["findings"]
        self.assertEqual(row["previous_decision"]["reason"], "Trace A")
        self.assertEqual(row["basis"], "conflict")
        self.assertIsNone(row["decision"])
        self.assertEqual(before, self.path.read_bytes())
        saved = self.record(record, revision=4)
        self.assertEqual(saved["recorded"], ["map", "sample"])
        self.assertIsNone(saved["findings"][0]["decision"])
        self.assertEqual(saved["state"]["history"][3]["note"], "Trace A")

    def test_same_receipt_can_continue_after_restart_without_storing_answers(self):
        view = self.project.handle("review", dict(self.options, details=True))
        first = self.record(self.second, receipt_key=view["receipt_key"])
        self.assertEqual(first["recorded"], ["sample"])
        saved = self.path.read_bytes()
        self.assertIn(view["receipt_key"].encode(), saved)
        self.assertNotIn(b"Synthetic example", saved)
        self.assertNotIn(view["receipt_key"], first["report"])
        self.project = Project(
            self.path.parent / "plan.json", self.path, self.path.parent / "plans"
        )
        for bad in (
            self.second,
            dict(self.first, id="sources"),
            dict(self.first, id="plan-test"),
        ):
            with self.subTest(item=bad), self.assertRaises(ValueError):
                self.record(bad, revision=2)
            self.assertEqual(saved, self.path.read_bytes())
        formatted = base64.b64encode(
            json.dumps(self.receipt, sort_keys=True, indent=2).encode()
        ).decode()
        result = self.record(self.first, revision=2, content=formatted)
        self.assertEqual(result["recorded"], ["sample", "map"])
        self.assertEqual(result["state"]["revision"], 4)
        self.assertEqual(result["statuses"]["sources"], "ready")
        self.assertEqual(result["state"]["history"][:2], first["state"]["history"])
        with self.assertRaises(ValueError):
            self.record(self.first, revision=4)

    def test_swapped_valid_receipt_fails_before_and_after_first_confirmation(self):
        details = self.project.handle("review", dict(self.options, details=True))
        changed = json.loads(json.dumps(self.receipt))
        changed["results"][0]["answer"] = "another plausible answer"
        with self.assertRaisesRegex(ValueError, "Receipt changed"):
            self.record(
                self.first, content=encoded(changed), receipt_key=details["receipt_key"]
            )
        self.assertFalse(self.path.exists())
        self.record(self.first)
        before = self.path.read_bytes()
        for item in (
            changed,
            dict(self.receipt, results=self.receipt["results"][:2]),
            dict(self.receipt, results=self.receipt["results"][::-1]),
            dict(self.receipt, recorded=["map"]),
        ):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.record(self.second, revision=2, content=encoded(item))
            self.assertEqual(self.path.read_bytes(), before)

    def test_same_actions_without_receipt_provenance_are_not_a_continuation(self):
        state.save_reviews(self.path, self.plan, state.initial(self.plan), [self.first])
        with self.assertRaisesRegex(ValueError, "过期"):
            self.record(self.second, revision=2)
        self.assertEqual(state.load(self.path, self.plan)["revision"], 2)

    def test_intervening_work_blocks_an_otherwise_matching_receipt(self):
        self.record(self.first)
        saved = state.load(self.path, self.plan)
        other = dict(id="sources", note="Checked separately", evidence=["notes:3"])
        state.save_reviews(self.path, self.plan, saved, [other])
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "过期"):
            self.record(self.second, revision=4)
        self.assertEqual(self.path.read_bytes(), before)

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
        row = dict(
            self.first,
            finding=dict(title="Retry", citation=1, impact="high", signal="confirmed"),
        )
        with self.assertRaisesRegex(ValueError, "状态版本冲突"):
            state.save_reviews(
                self.path,
                self.plan,
                original,
                [row],
                decisions=[dict(finding="F3", verdict="now", reason="Reproduced")],
            )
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
