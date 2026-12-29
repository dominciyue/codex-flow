import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tests.test_receipts import result, task
from workbench import receipts, state


class ReceiptViewTests(unittest.TestCase):
    def setUp(self):
        self.plan = {
            "title": "Review",
            "goal": "Review the batch",
            "max_parallel": 4,
            "tasks": [
                task("inspect"),
                task("trace"),
                task("verify"),
                task("edit", writes=["code.py"]),
                task("later", dependencies=["inspect"]),
            ],
        }
        self.snapshot = state.initial(self.plan)
        self.data = {
            "version": 1,
            "revision": 0,
            "plan_fingerprint": self.snapshot["plan_fingerprint"],
            "results": [
                result("trace", status="error", answer="", error="private error"),
                result(answer="private answer 中文"),
                result("verify", status="timeout", answer="", error="private timeout"),
            ],
        }
        self.raw = json.dumps(self.data, ensure_ascii=False).encode()
        self.review = receipts.load_bytes(self.raw, self.plan, self.snapshot)

    def test_bytes_and_file_have_the_same_limits_and_stale_checks(self):
        path = Path(self.enterContext(TemporaryDirectory())).resolve() / "receipt.json"
        padded = self.raw.ljust(512 * 1024)
        path.write_bytes(padded)
        advanced = state.transition(self.plan, self.snapshot, "inspect", "start")
        for snapshot, stale in ((self.snapshot, False), (advanced, True)):
            expected = {**self.data, "stale": stale}
            self.assertEqual(receipts.load(path, self.plan, snapshot), expected)
            self.assertEqual(receipts.load_bytes(padded, self.plan, snapshot), expected)
        with self.assertRaisesRegex(ValueError, "too large"):
            receipts.load_bytes(padded + b" ", self.plan, self.snapshot)

    def test_invalid_uploads_match_file_errors(self):
        path = Path(self.enterContext(TemporaryDirectory())).resolve() / "receipt.json"
        for raw in (
            b"\xff",
            b"[" * 2000,
            b'{"version":1,' + self.raw[1:],
            self.raw.replace(b'"id":', b'"id":"extra","id":', 1),
            json.dumps(self.data | {"plan_fingerprint": "0" * 64}).encode(),
            json.dumps(self.data | {"stale": True}).encode(),
            *(
                json.dumps(self.data | {"results": [row]}).encode()
                for row in (
                    result("later"),
                    result("edit"),
                    result("missing"),
                    result(status="preview"),
                    result(seconds=float("nan")),
                    result(answer="\ud800"),
                )
            ),
        ):
            path.write_bytes(raw)
            with self.assertRaises(ValueError) as file_error:
                receipts.load(path, self.plan, self.snapshot)
            with self.assertRaises(ValueError) as upload_error:
                receipts.load_bytes(raw, self.plan, self.snapshot)
            self.assertEqual(str(file_error.exception), str(upload_error.exception))
        with self.assertRaises(ValueError):
            receipts.load_bytes(self.raw, self.plan | {"goal": "Other"}, self.snapshot)

    def test_upload_never_resolves_paths_or_dispatches(self):
        before = deepcopy((self.plan, self.snapshot))
        with (
            patch("workbench.receipts._read", side_effect=AssertionError),
            patch("pathlib.Path.open", side_effect=AssertionError),
            patch("workbench.dispatch.run_batch", side_effect=AssertionError),
            patch("workbench.state.save", side_effect=AssertionError),
        ):
            for raw in (b"review.json", b'"review.json"', b'{"path":"review.json"}', None):
                with self.assertRaises(ValueError):
                    receipts.load_bytes(raw, self.plan, self.snapshot)
            review = receipts.load_bytes(self.raw, self.plan, self.snapshot)
            receipts.render(receipts.select(review, ["trace"]), summary=True)
        self.assertEqual(before, (self.plan, self.snapshot))

    def test_selection_preserves_dispatch_order_and_copies_rows(self):
        before = deepcopy(self.review)
        selected = receipts.select(self.review, ["verify", "trace"])
        self.assertEqual([row["id"] for row in selected["results"]], ["trace", "verify"])
        markdown = receipts.render(selected)
        self.assertLess(markdown.index("## trace"), markdown.index("## verify"))
        self.assertNotIn("private answer", markdown)
        selected["results"][0]["error"] = "changed"
        self.assertEqual(before, self.review)
        self.assertEqual(receipts.select(self.review), self.review)
        for tasks in (["trace", "trace"], ["trace", "missing"], ["later"], "trace", [None]):
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                receipts.select(self.review, tasks, summary=True)

    def test_summary_uses_only_public_fields_in_both_formats(self):
        review = self.review | {"stale": True}
        summary = receipts.select(review, summary=True)
        self.assertEqual(
            summary,
            {
                "version": 1,
                "revision": 0,
                "stale": True,
                "results": [
                    {"id": "trace", "status": "error", "seconds": 0.25},
                    {"id": "inspect", "status": "ok", "seconds": 0.25},
                    {"id": "verify", "status": "timeout", "seconds": 0.25},
                ],
            },
        )
        for language, warning in (("en", "Stale"), ("zh", "已过期")):
            text = receipts.render(summary, language=language)
            self.assertEqual(text, receipts.render(review, language=language, summary=True))
            self.assertEqual(text, receipts.render(summary, language=language, summary=True))
            self.assertIn(warning, text)
            self.assertIn("## inspect", text)
            self.assertNotIn(review["plan_fingerprint"], text)
            self.assertNotIn("private", text)
            self.assertNotIn("```", text)
        subset = receipts.select(review, ["inspect"], summary=True)
        self.assertEqual(subset["results"], [summary["results"][1]])
        self.assertEqual(receipts.select(summary, ["inspect"]), subset)
        with self.assertRaises(ValueError):
            receipts.load_bytes(json.dumps(summary).encode(), self.plan, self.snapshot)

    def test_malformed_views_cannot_bypass_validation(self):
        with self.assertRaises(ValueError):
            receipts.render(self.review, summary=None)
        summary = receipts.select(self.review, summary=True)
        row = summary["results"][0]
        for view in (
            summary | {"version": True},
            summary | {"stale": 0},
            summary | {"revision": -1},
            summary | {"results": [row, row]},
            summary | {"results": [row | {"id": "a\n# forged"}]},
            summary | {"results": [row | {"seconds": True}]},
            summary | {"results": [row | {"status": "preview"}]},
            summary | {"results": [row | {"error": "private"}]},
            self.review | {"results": [result(), result("trace", answer="")]},
        ):
            with self.assertRaises(ValueError):
                receipts.render(view)
            with self.assertRaises(ValueError):
                receipts.select(view, ["inspect"], summary=True)

    def test_default_markdown_and_chinese_review(self):
        selected = receipts.select(self.review, ["inspect"])
        self.assertEqual(
            receipts.render(selected),
            "# Dispatch review\n\nDispatch revision 0 · 1 task\n\n"
            f"Plan `{self.snapshot['plan_fingerprint']}`\n\n"
            "Verify the findings and evidence before marking any task complete.\n\n"
            "## inspect · ok · 0.250 s\n\n```text\nprivate answer 中文\n```\n",
        )
        text = receipts.render(self.review, language="zh")
        for value in (
            "复核",
            "3 项任务",
            "已回答",
            "错误",
            "超时",
            "0.250 秒",
            "private answer 中文",
        ):
            self.assertIn(value, text)
        with self.assertRaises(ValueError):
            receipts.render(self.review, language="de")
