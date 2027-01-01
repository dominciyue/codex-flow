"""Interactive batch review stays reversible until the reviewer confirms."""

import io
import json
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path
import shlex
from unittest.mock import patch

from workbench import core, findings, htmlreport, record, state, storage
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

    def source(self, content):
        path = self.root / "workbench/planner.py"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(content)
        self.receipt["results"][0]["answer"] = (
            "See workbench/planner.py:2-3 and workbench/planner.py:8"
        )
        self.write_receipt()
        return path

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

    def test_review_receipt_edit_skip_timeout_and_resume_only_remaining_answer(self):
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
        self.assertIn("再次运行相同的 record 命令即可继续复核 · sample", out)
        continued = self.run_session(
            ["Checked totals", "@8", "@1", "save"],
            str(self.file),
            "--lang",
            "en",
        )
        self.assertIn("Already recorded · map", continued)
        self.assertNotIn("model", continued)
        self.assertIn("Choose a listed reference", continued)
        self.assertIn("Saved · sample", continued)
        updated = state.load(self.path, self.plan)
        self.assertEqual(updated["revision"], 4)
        self.assertEqual(updated["tasks"]["map"], saved["tasks"]["map"])
        self.assertEqual(
            updated["tasks"]["sample"]["evidence"], ["examples/usage-demo.jsonl:3-4"]
        )
        self.assertEqual(updated["tasks"]["sources"]["status"], "pending")
        self.run_session([], str(self.file), result=1)
        self.assertEqual(state.load(self.path, self.plan), updated)

    def test_chinese_walkthrough_resumes_and_picks_the_reference_after_punctuation(self):
        self.file.write_bytes((core.BASE / "examples/receipt.json").read_bytes())
        args = (str(self.file), "--lang", "zh")
        self.run_session(["路径已核实", "workbench/planner.py:33-49", "", "保存"], *args)
        handoff = self.root / "练习.html"
        out = self.run_session(
            ["累计用量为 190", "@1", "保存"], *args, "--handoff", str(handoff)
        )
        self.assertIn("已记录 · map", out)
        self.assertIn("@1  examples/usage-demo.jsonl:3-4", out)
        html = handoff.read_text(encoding="utf-8")
        for value in ("路径已核实", "累计用量为 190", "examples/usage-demo.jsonl:3-4"):
            self.assertIn(value, html)
        self.assertNotIn("合成示例。", html)
        self.assertEqual(
            state.load(self.path, self.plan)["tasks"]["sources"]["status"], "pending"
        )

    def test_triage_preview_cancel_then_export_merged_conflict(self):
        handoff = self.root / "result.html"
        args = (str(self.file), "--triage", "--handoff", str(handoff), "--lang", "en")
        replies = [
            "Double count",
            "a:1",
            "1",
            "1",
            "",
            "Unique entry",
            "b:2",
            "3",
            "2",
            "Double  count",
        ]
        out = self.run_session([*replies, ""], *args, result=1)
        self.assertIn("Conflicting evidence", out)
        self.assertIn("Verify first", out)
        self.assertFalse(self.path.exists())
        self.assertFalse(handoff.exists())
        with patch("workbench.state._write_snapshot", wraps=state._write_snapshot) as write:
            self.run_session([*replies, "save"], *args)
            write.assert_called_once()
        self.assertIn("Conflicting evidence", handoff.read_text(encoding="utf-8"))
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["revision"], 6)
        self.assertEqual(saved["tasks"]["sample"]["note"], "Unique entry")

    def test_triage_decide_merged_issue_and_export_exactly_once(self):
        handoff = self.root / "review.html"
        args = (str(self.file), "--triage", "--handoff", str(handoff), "--lang", "zh")
        rows = ["两次请求", "a:1", "1", "1", "重复扣款", "只有一笔", "b:2", "3", "2", "@1"]
        reason = "两次请求只产生了一笔扣款"
        with patch("workbench.state._write_snapshot", wraps=state._write_snapshot) as write:
            out = self.run_session(
                [*rows, "F99", "f5", "3", "临时理由", "F5", "4", "x" * 501, reason, "保存"],
                *args,
            )
            write.assert_called_once()
        self.assertIn("请选择上方列出的问题编号", out)
        self.assertIn("不超过 500", out)
        self.assertIn("已记录决定 · F5", out)
        self.assertNotIn("--brief", out)
        self.assertIn("人工决定 · 无需修改 · " + reason, out)
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["revision"], 7)
        (issue,) = findings.current(saved)
        self.assertEqual((issue["basis"], issue["verdict"]), ("conflict", "skip"))
        html = handoff.read_text("utf-8")
        self.assertEqual(html, htmlreport.render(self.plan, saved, "zh"))
        self.assertIn(reason, html)
        self.assertNotIn("临时理由", html)

    def test_triage_decision_cancel_eof_and_removal_leave_no_decision(self):
        args = (str(self.file), "--triage", "--lang", "en")
        rows = ["Retry", "a:1", "2", "1", "", "", "F3"]
        for tail in [["3", "Compare traces", ""], ["3", EOFError()], ["", ""]]:
            with self.subTest(tail=tail):
                self.run_session([*rows, *tail], *args, result=1)
                self.assertFalse(self.path.exists())
        out = self.run_session(
            [*rows, "1", "3", "", "F3", "4", "One charge", "F3", "0", "save"], *args
        )
        self.assertIn("A fix requires a confirmed source", out)
        self.assertIn("Choose a listed number", out)
        self.assertNotIn("Decisions saved", out)
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["revision"], 3)
        self.assertIsNone(findings.current(saved)[0]["decision"])

    def test_revising_a_claim_drops_the_decision_even_if_the_id_is_reused(self):
        out = self.run_session(
            [
                "Retry",
                "a:1",
                "1",
                "1",
                "",
                "",
                "F3",
                "1",
                "Two charges",
                "1",
                "Rounding",
                "b:2",
                "1",
                "2",
                "",
                "save",
            ],
            str(self.file),
            "--triage",
            "--lang",
            "en",
        )
        self.assertIn("Revising a review clears draft decisions", out)
        saved = state.load(self.path, self.plan)
        (issue,) = findings.current(saved)
        self.assertEqual((issue["id"], issue["title"]), ("F3", "Rounding"))
        self.assertIsNone(issue["decision"])
        self.assertNotIn("Two charges", str(saved))

    def test_triage_reuses_draft_title_only_and_prints_the_saved_issue_id(self):
        out = self.run_session(
            [
                "Seen twice",
                "a:1",
                "1",
                "1",
                "Duplicate   payment",
                "Only one",
                "b:2",
                "3",
                "3",
                "@9",
                "@1",
                "save",
            ],
            str(self.file),
            "--triage",
            "--lang",
            "en",
        )
        self.assertIn("Unknown code", out)
        self.assertIn("Using @1 · Duplicate payment", out)
        self.assertIn("codex-flow findings F5", out)
        self.assertIn("codex-flow findings F5 --brief --revision 6", out)
        (issue,) = findings.current(state.load(self.path, self.plan))
        self.assertEqual(issue["basis"], "conflict")
        self.assertEqual(
            [(s["impact"], s["signal"], s["evidence"]) for s in issue["sources"]],
            [("high", "confirmed", "a:1"), ("low", "refuted", "b:2")],
        )

    def test_resume_by_saved_id_previews_retirement_without_changing_the_decision_on_cancel(
        self,
    ):
        args = (str(self.file), "--triage", "--lang", "zh")
        self.run_session(["扣款两次", "a:1", "1", "1", "", "", "保存"], *args)
        before = state.load(self.path, self.plan)
        decided = findings.append(
            before, "decide", dict(finding="F3", verdict="now", reason="已复现")
        )
        state.save(self.path, self.plan, decided, before["revision"])
        replies = ["只有一笔账", "b:2", "3", "2", "@F99", "@f3"]
        out = self.run_session([*replies, ""], *args, result=1)
        self.assertIn("编号无效", out)
        self.assertIn("已选用 @F3 · 扣款两次", out)
        self.assertIn("原决定将失效 · 立即修复 · 已复现", out)
        self.assertEqual(state.load(self.path, self.plan), decided)
        out = self.run_session([*replies, "保存"], *args)
        self.assertIn("codex-flow findings F3", out)
        (issue,) = findings.current(state.load(self.path, self.plan))
        self.assertIsNone(issue["decision"])
        self.assertEqual(issue["basis"], "conflict")

    def test_revising_an_earlier_row_can_use_a_later_title_but_never_its_own(self):
        out = self.run_session(
            [
                "Old",
                "a:1",
                "1",
                "1",
                "",
                "Other",
                "b:2",
                "3",
                "3",
                "@@F9",
                "1",
                "Revised",
                "a:3",
                "2",
                "1",
                "@1",
                "@2",
                "save",
            ],
            str(self.file),
            "--triage",
            "--lang",
            "en",
        )
        self.assertIn("Unknown code", out)
        self.assertIn("Using @2 · @F9", out)
        (issue,) = findings.current(state.load(self.path, self.plan))
        self.assertEqual(issue["title"], "@F9")
        self.assertEqual(issue["sources"][0]["evidence"], "a:3")

    def test_title_menu_can_expand_beyond_the_first_six_saved_issues(self):
        choices = [None, {"id": "sample", "finding": {"title": "Draft"}}]
        saved = {f"@F{i}": f"Title {i}" for i in range(3, 10)}
        with (
            redirect_stdout(io.StringIO()) as out,
            patch("builtins.input", side_effect=["@?", "@F9"]),
        ):
            title = record._issue_title({"id": "map"}, choices, saved, lambda en, zh: en)
        brief, expanded = out.getvalue().split("Type @? to list all titles.")
        self.assertIn("@2 · Draft", brief)
        self.assertNotIn("Title 9", brief)
        self.assertIn("@F9 · Title 9", expanded.split("Using")[0])
        self.assertEqual(title, "Title 9")

    def test_triage_revision_replaces_the_assessment_without_affecting_other_drafts(self):
        args = (str(self.file), "--triage", "--lang", "zh")
        out = self.run_session(
            [
                "误报",
                "old:1",
                "1",
                "1",
                "",
                "普通记录",
                "test:1",
                "",
                "1",
                "待核实",
                "new:2",
                "2",
                "3",
                "待核实",
                "保存",
            ],
            *args,
        )
        self.assertIn("证据不足", out)
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["revision"], 5)
        self.assertNotIn("old:1", str(saved))
        self.assertEqual(saved["history"][-1]["signal"], "uncertain")
        self.assertEqual(saved["history"][-1]["task"], "map")

    def test_view_selected_lines_before_entering_a_finding_without_copying_source(self):
        path = self.source(b"\xef\xbb\xbfomit-this\r\nprivate\x1b[2J\r\nsave\r\nnot-this")
        dest = self.root / "checked.html"
        with patch("workbench.storage.read_regular", wraps=storage.read_regular) as read:
            out = self.run_session(
                ["?7", "?1", "Checked", "?2", "@2", "@1", "", "save"],
                str(self.file),
                "--lang",
                "en",
                "--handoff",
                str(dest),
            )
        self.assertEqual(sum(call.args[0] == path for call in read.call_args_list), 3)
        self.assertIn("Choose a listed number", out)
        self.assertIn("2 | private\\x1b[2J", out)
        self.assertIn("3 | save", out)
        self.assertIn("Line count · 4", out)
        for text in ("omit-this", "not-this", "\x1b"):
            self.assertNotIn(text, out)
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["tasks"]["map"]["evidence"], ["workbench/planner.py:2-3"])
        self.assertNotIn("private", str(saved))
        self.assertNotIn("private", dest.read_text(encoding="utf-8"))

    def test_citations_never_open_sources_by_default_or_confirm_on_preview(self):
        path = self.source(b"before\nprivate\nend")
        with patch("workbench.storage.read_regular", wraps=storage.read_regular) as read:
            self.run_session(["Looked elsewhere", "@1", "", ""], str(self.file), result=1)
        self.assertFalse(any(call.args[0] == path for call in read.call_args_list))
        self.run_session(["?1", "", ""], str(self.file), result=1)
        self.assertFalse(self.path.exists())

    def test_preview_file_change_or_removal_aborts_entire_confirmation(self):
        for remove in (False, True):
            path = self.source(b"first\nline\nanother")

            def change():
                yield from ["?1", "Checked", "@1", "Second", "log:5"]
                if remove:
                    path.unlink()
                else:
                    path.write_bytes(b"changed\nline\nanother")
                yield "save"

            out = self.root / "result.html"
            with (
                self.subTest(remove=remove),
                self.assertRaisesRegex(ValueError, "文件发生变化"),
            ):
                self.run_session(
                    change(), str(self.file), "--lang", "zh", "--handoff", str(out)
                )
            self.assertFalse(self.path.exists())
            self.assertFalse(out.exists())

    def test_skipped_or_revised_task_drops_old_preview(self):
        path = self.source(b"first\nline\nanother")

        def revise():
            yield from ["?1", "Old", "@1", "Second", "log:5", "1"]
            path.unlink()
            yield from ["", "save"]

        self.run_session(revise(), str(self.file))
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["tasks"]["map"]["status"], "pending")
        self.assertEqual(saved["tasks"]["sample"]["status"], "done")

    def test_source_preview_restricts_files_and_ranges(self):
        def show(name, location="1", declared=True):
            return record._inspect(
                self.root,
                {"id": "map", "reads": [name] if declared else []},
                name + ":" + location,
                {},
                lambda en, zh: en,
            )

        with patch("workbench.storage.read_regular", side_effect=AssertionError):
            for name in (
                "../foo",
                "config/.env",
                "secret.json",
                "auth.json",
                "src/pkey.pem",
                ".workbench/plan.json",
                "node_modules/a.txt",
                "/absolute.txt",
            ):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    show(name)
            with self.assertRaises(ValueError):
                show("other.py", declared=False)
        filename = self.root / "example.txt"
        for content in (b"\x00", b"\xff", b"a" * 1_000_001):
            filename.write_bytes(content)
            with self.assertRaises(ValueError):
                show(filename.name)
        with redirect_stdout(io.StringIO()) as out:
            filename.write_bytes(b"private\n" * 85)
            self.assertFalse(show(filename.name, "1-81"))
            self.assertFalse(show(filename.name, "86"))
            filename.write_bytes(b"private" * 2000)
            self.assertFalse(show(filename.name))
            self.assertNotIn("private", out.getvalue())
        alias = self.root / "alias.txt"
        alias.hardlink_to(filename)
        with self.assertRaises(ValueError):
            show(alias.name)

    def test_handoff_matches_saved_snapshot_and_leaves_out_the_raw_receipt(self):
        handoff = self.root / "review 1.html"
        args = (str(self.file), "--lang", "en", "--handoff", str(handoff))
        self.run_session(["First", "@1", "", ""], *args, result=1)
        self.assertFalse(handoff.exists())
        self.assertFalse(self.path.exists())
        out = self.run_session(["First", "@1", "", "save"], *args)
        saved = state.load(self.path, self.plan)
        self.assertIn("new output name", out)
        self.assertIn("Handoff ·", out)
        self.assertNotIn("codex-flow finding ", out)
        self.assertEqual(saved["revision"], 2)
        html = handoff.read_bytes().decode()
        self.assertEqual(html, htmlreport.render(self.plan, saved, "en"))
        self.assertIn("workbench/planner.py:289-304", html)
        self.assertNotIn("Synthetic example.", html)
        self.assertNotIn(saved["history"][-1]["receipt_fingerprint"], html)
        with self.assertRaises(FileExistsError):
            self.run_session([], *args)
        self.assertEqual(handoff.read_bytes().decode(), html)
        self.assertEqual(state.load(self.path, self.plan), saved)

    def test_handoff_collision_during_review_keeps_both_the_review_and_existing_file(self):
        handoff = self.root / "review.html"

        def collide():
            yield from ["First", "@1", ""]
            handoff.write_bytes(b"other")
            yield "save"

        with redirect_stderr(io.StringIO()) as err:
            self.run_session(
                collide(), str(self.file), "--lang", "en", "--handoff", str(handoff), result=2
            )
        self.assertIn("saved at revision 2", err.getvalue())
        self.assertIn("report --format html", err.getvalue())
        self.assertEqual(state.load(self.path, self.plan)["revision"], 2)
        self.assertEqual(handoff.read_bytes(), b"other")

    def test_failed_export_preserves_decision_and_retry_refuses_newer_evidence(self):
        handoff = self.root / "review.html"
        with (
            patch("workbench.storage.create_new", side_effect=OSError("Disk full")),
            redirect_stderr(io.StringIO()) as err,
        ):
            self.run_session(
                ["Retry", "a:1", "1", "1", "", "", "F3", "3", "Compare traces", "save"],
                str(self.file),
                "--triage",
                "--lang",
                "en",
                "--handoff",
                str(handoff),
                result=2,
            )
        self.assertFalse(handoff.exists())
        self.assertIn("saved at revision 4", err.getvalue())
        self.assertIn("Disk full", err.getvalue())
        saved = state.load(self.path, self.plan)
        self.assertEqual(saved["history"][-1]["note"], "Compare traces")
        program, *args = shlex.split(err.getvalue().splitlines()[-1])
        self.assertEqual(program, "codex-flow")
        with (
            tempfile.TemporaryDirectory() as other,
            chdir(other),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(main(args), 0)
            self.assertIn("Compare traces", Path("NEW.html").read_text("utf-8"))
            self.assertEqual(state.load(self.path, self.plan), saved)
            changed = state.transition(self.plan, saved, "map", "reopen", "New trace")
            state.save(self.path, self.plan, changed, 4)
            args[args.index("NEW.html")] = "another.html"
            with self.assertRaisesRegex(ValueError, "版本冲突"):
                main(args)
            self.assertFalse(Path("another.html").exists())

    def test_handoff_preflight_and_manual_evidence(self):
        dest = self.root / "new.html"
        for args in (
            ["--handoff", str(self.path)],
            ["--handoff", str(dest), "--state", str(dest)],
            ["--handoff", str(self.root / "nonexistent" / "file.html")],
        ):
            with self.subTest(args=args), self.assertRaises((OSError, ValueError)):
                self.run_session([], *args)
        self.assertFalse(dest.exists())
        self.assertFalse(self.path.exists())
        out = self.run_session(
            ["Checked", "@1", "3 tests passed", "", "", "save"],
            "--lang",
            "en",
            "--handoff",
            str(dest),
        )
        self.assertIn("Choose a listed reference", out)
        self.assertIn("3 tests passed", dest.read_text(encoding="utf-8"))

    def test_other_work_or_a_changed_answer_ends_the_continuation(self):
        self.run_session(["One", "ref:1", "", "save"], str(self.file))
        original = self.file.read_bytes()
        self.receipt["results"][1]["answer"] += " revised"
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "过期"):
            self.run_session([], str(self.file))
        self.file.write_bytes(original)
        saved = state.load(self.path, self.plan)
        reopened = state.transition(self.plan, saved, "map", "reopen", "Review again")
        state.save(self.path, self.plan, reopened, saved["revision"])
        with self.assertRaisesRegex(ValueError, "过期"):
            self.run_session([], str(self.file))
        self.assertEqual(state.load(self.path, self.plan), reopened)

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
