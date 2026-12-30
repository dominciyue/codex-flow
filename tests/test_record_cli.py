"""Interactive batch review stays reversible until the reviewer confirms."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from workbench import core, htmlreport, state
from workbench.__main__ import main


class RecordCliTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.plan_file = self.root / ".workbench/plan.json"
        self.plan_file.parent.mkdir()
        self.plan_file.write_bytes(core.DEFAULT.read_bytes())
        self.plan = core.read_plan(self.plan_file)
        self.path = core.default_state(self.plan_file)
        self.file = self.root / "reply.json"
        self.receipt = core.read_json(core.BASE / "examples/receipt.en.json")
        self.write_receipt()
        self.enterContext(patch("workbench.dispatch.run_batch", side_effect=AssertionError))

    def write_receipt(self):
        self.file.write_text(json.dumps(self.receipt), encoding="utf-8")

    def run_session(self, responses, *args, result=0):
        with (
            redirect_stdout(io.StringIO()) as out,
            patch("builtins.input", side_effect=responses),
        ):
            self.assertEqual(main(["record", "--root", str(self.root), *args]), result)
        return out.getvalue()

    def test_manual_batch_matches_individual_events_and_exposes_upstream_evidence(self):
        tids = core.schedule(self.plan, state.initial(self.plan))["batch"]
        inputs = [value for tid in tids for value in [f"Checked {tid}", f"{tid}.py:10"]]
        with patch("workbench.state._write_snapshot", wraps=state._write_snapshot) as write:
            out = self.run_session([*inputs, "save"], "--lang", "en")
            write.assert_called_once()
        saved = state.load(self.path, self.plan)
        self.assertIn("Acceptance criteria", out)
        self.assertIn("Next batch", out)
        self.assertEqual(saved["revision"], 6)
        expected = state.initial(self.plan)
        for tid in tids:
            expected = state.transition(self.plan, expected, tid, "start")
            expected = state.transition(
                self.plan, expected, tid, "finish", f"Checked {tid}", [f"{tid}.py:10"]
            )
        self.assertEqual(saved["tasks"], expected["tasks"])
        for left, right in zip(expected["history"], saved["history"]):
            left.pop("at")
            right.pop("at")
            self.assertEqual(left, right)
        before = self.path.read_bytes()
        out = self.run_session([""] * 6, "--lang", "zh", result=1)
        self.assertIn("需要复核的上游结论", out)
        self.assertIn("sources.py:10", out)
        self.assertNotIn("map.py:10", out)
        self.assertEqual(self.path.read_bytes(), before)

    def test_review_receipt_edit_skip_timeout_and_reject_reuse(self):
        self.receipt["results"][0]["answer"] = "model\nsave\x1b[2J\u202efake"
        self.write_receipt()
        out = self.run_session(
            ["Discard", "old:1", "", "1", "已核对", "planner.py:9", "保存"],
            str(self.file),
            "--lang",
            "zh",
        )
        self.assertIn("sources · timeout", out)
        self.assertIn("sample · 跳过", out)
        self.assertIn("  | save", out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\u202e", out)
        self.assertNotIn("Synthetic example. The simulated", out)
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["revision"], 2)
        self.assertEqual(
            saved["tasks"]["map"], dict(status="done", note="已核对", evidence=["planner.py:9"])
        )
        self.assertNotIn("Discard", str(saved))
        self.assertNotIn("model", str(saved))
        self.assertEqual(saved["tasks"]["sources"]["status"], "pending")
        self.assertEqual(saved["tasks"]["sample"]["status"], "pending")
        for text in (core.report(self.plan, saved), htmlreport.render(self.plan, saved)):
            self.assertIn("验收条件", text)
            self.assertIn("planner.py:9", text)
        with self.assertRaisesRegex(ValueError, "过期"):
            self.run_session([], str(self.file))

    def test_cancellation_blank_evidence_interrupt_and_eof_never_write(self):
        for responses in (
            ["", ""],
            ["Checked", " ", ""],
            ["Checked", "ok", "", ""],
            ["Checked", "ok", "", "1", ""],
            ["Checked", "ok", EOFError()],
            ["Checked", "ok", "", EOFError()],
        ):
            with self.subTest(responses=responses):
                self.run_session(responses, str(self.file), result=1)
                self.assertFalse(self.path.exists())
        with self.assertRaises(KeyboardInterrupt):
            self.run_session(["Checked", "ok", "", KeyboardInterrupt()], str(self.file))
        self.assertFalse(self.path.exists())

    def test_changed_inputs_abort_the_whole_batch(self):
        def replace_on_confirmation(kind):
            yield from ["First", "ref:1", "Second", "ref:2"]
            if kind == "receipt":
                self.receipt["results"][1]["answer"] = "changed"
                self.write_receipt()
            elif kind == "plan":
                self.plan_file.write_text(
                    json.dumps(dict(self.plan, goal="changed")), encoding="utf-8"
                )
            else:
                initial = state.initial(self.plan)
                started = state.transition(self.plan, initial, "sources", "start")
                state.save(self.path, self.plan, started, 0)
            yield "save"

        for kind in ("receipt", "plan", "state"):
            self.plan_file.write_bytes(core.DEFAULT.read_bytes())
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.run_session(replace_on_confirmation(kind), str(self.file))
            if kind != "state":
                self.assertFalse(self.path.exists())
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["revision"], 1)
        self.assertEqual(saved["tasks"]["sources"]["status"], "running")

    def test_no_implicit_demo_or_timeout_only_record(self):
        self.receipt["results"] = self.receipt["results"][-1:]
        self.write_receipt()
        out = self.run_session([], str(self.file), "--lang", "en", result=1)
        self.assertIn("No eligible reviews", out)
        self.plan_file.unlink()
        with self.assertRaisesRegex(ValueError, "No project plan"):
            self.run_session([])
        self.assertEqual(list(self.plan_file.parent.iterdir()), [])

    def test_write_tasks_and_active_reviews_stay_manual(self):
        self.plan["tasks"] = [core.get_task(self.plan, tid) for tid in ("map", "sample")]
        self.plan["tasks"][1].update(role="build", writes=["sample.py"])
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        started = state.transition(self.plan, state.initial(self.plan), "map", "start")
        state.save(self.path, self.plan, started, 0)
        out = self.run_session([], "--lang", "en", result=1)
        self.assertIn("Use start and finish for write tasks", out)
        self.assertEqual(state.load(self.path, self.plan), started)
