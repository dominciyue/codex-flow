"""One task can carry several issues. Decisions follow the evidence, never the text alone."""

import base64
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from workbench import core, findings, htmlreport, receipts, state
from workbench.__main__ import main
from workbench.server import Project


class FindingsTests(unittest.TestCase):
    def test_offline_example_without_workspace_state(self):
        with redirect_stdout(io.StringIO()) as captured:
            self.assertEqual(
                main(
                    [
                        "findings",
                        "--example",
                        "--lang",
                        "zh",
                        "--json",
                        "--root",
                        str(self.root),
                    ]
                ),
                0,
            )
        demo = json.loads(captured.getvalue())
        self.assertTrue(demo["example"])
        self.assertEqual(demo["accepted"]["verdict"], "skip")
        self.assertEqual(demo["reopened"]["verdict"], "verify")
        self.assertIsNone(demo["reopened"]["decision"])
        self.assertFalse(self.path.exists())
        self.assertFalse((self.root / ".workbench").exists())

    def test_identical_reassessment_does_not_drop_human_decision(self):
        self.save()
        self.add()
        before = self.choose("F3")["state"]
        with self.assertRaisesRegex(ValueError, "没有变化"):
            self.add()
        self.assertEqual(before, state.load(self.path, self.plan))

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.root / "review.state.json"
        self.plan_path = self.root / "review.json"
        self.plan_path.write_bytes(core.DEFAULT.read_bytes())
        self.plan = core.read_plan(self.plan_path)
        self.project = Project(self.plan_path, self.path, self.root / "plans")
        self.first = dict(id="map", note="Path rejected", evidence=["main.py:1", "exit 2"])
        self.second = dict(id="sample", note="Independent check", evidence=["tests.py:8"])

    def save(self, *records):
        return state.save_reviews(
            self.path, self.plan, state.initial(self.plan), list(records or (self.first,))
        )

    def post(self, op, fields, **extra):
        options = dict(key="main", language="en", **self.project.handle("revision", {}))
        return self.project.handle(op, dict(options, fields=fields, **extra))

    def add(
        self,
        title="Sibling path fails",
        task="map",
        impact="high",
        signal="confirmed",
        citation=1,
        **extra,
    ):
        return self.post(
            "finding",
            dict(task=task, title=title, impact=impact, signal=signal, citation=citation),
            **extra,
        )

    def choose(self, fid, verdict="skip", reason="Outside scope", **extra):
        return self.post("decide", dict(finding=fid, verdict=verdict, reason=reason), **extra)

    def cli(self, *args):
        with redirect_stdout(io.StringIO()) as captured:
            self.assertEqual(
                main([*args, "--plan", str(self.plan_path), "--state", str(self.path)]), 0
            )
        return captured.getvalue()

    def test_recheck_matches_board_uses_only_active_citations_and_never_writes(self):
        self.save(self.first, self.second)
        self.add()
        self.add(task="sample", signal="refuted")
        saved = self.choose("F5", "verify", 'Check "edge" inputs')["state"]
        original = self.path.read_bytes()
        options = self.project.handle("revision", {})
        for lang in ("en", "zh"):
            text = self.cli(
                "findings", "F5", "--brief", "--lang", lang, "--revision", "7"
            ).strip()
            board = self.project.handle(
                "verification-brief", dict(options, finding="F5", language=lang)
            )
            self.assertEqual(text, board["text"])
            self.assertIn("Conflicting evidence" if lang == "en" else "证据冲突", text)
            self.assertIn("main.py:1", text)
            self.assertIn("tests.py:8", text)
            self.assertIn(r"Check \"edge\" inputs", text)
            self.assertNotIn("exit 2", text)
            self.assertNotIn(self.first["note"], text)
        self.assertEqual(original, self.path.read_bytes())
        updated = state.transition(self.plan, saved, "map", "reopen", "Recheck code")
        state.save(self.path, self.plan, updated, saved["revision"])
        with self.assertRaises(ValueError):
            self.project.handle("verification-brief", dict(options, finding="F5"))
        self.add(task="sample", signal="uncertain")
        brief = self.cli("findings", "F5", "--brief", "--lang", "en")
        self.assertIn("tests.py:8", brief)
        self.assertNotIn("main.py:1", brief)
        self.assertNotIn("edge", brief)

    def test_recheck_rejects_stale_or_ambiguous_requests(self):
        self.save()
        self.add(signal="uncertain")
        original = self.path.read_bytes()
        for args in (
            [],
            ["F3", "F3"],
            ["F3", "--json"],
            ["F3", "--example"],
            ["F9"],
            ["F3", "--revision", "2"],
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.cli("findings", *args, "--brief")
        for changes in (
            {"finding": []},
            {"revision": True},
            {"fingerprint": "other"},
            {"finding": None},
        ):
            fields = dict(self.project.handle("revision", {}), finding="F3")
            fields.update(changes)
            with self.assertRaises(ValueError):
                self.project.handle("verification-brief", fields)
        with self.assertRaises(ValueError):
            self.project.handle("verification-brief", {"finding": "F3"})
        self.assertEqual(original, self.path.read_bytes())
        self.choose("F3")
        with self.assertRaisesRegex(ValueError, "Verify first"):
            self.cli("findings", "F3", "--brief")

    def test_recheck_redacts_local_paths_in_every_quoted_field(self):
        self.save(dict(self.first, evidence=[r"src/a.py:8 C:\private\log"]))
        self.add("Unexpected result /home/private/example")
        self.choose("F3", "verify", "See https://private.example/path")
        brief = self.cli("findings", "F3", "--brief", "--lang", "en")
        self.assertIn("src/a.py:8", brief)
        self.assertNotIn("private", brief)
        self.assertEqual(brief.count("[…]"), 3)

    def test_multiple_issues_ranked_independently_and_evidence_selected(self):
        initial = self.save()
        self.add("Missing coverage", impact="medium")
        self.add("Race", signal="uncertain")
        self.add("Style", impact="low")
        self.add("Obsolete", signal="refuted")
        result = self.add("Cannot preview", citation=2)
        self.assertEqual(result["state"]["tasks"], initial["tasks"])
        rows = result["findings"]
        self.assertEqual(
            [r["verdict"] for r in rows], ["now", "later", "later", "verify", "skip"]
        )
        self.assertEqual([r["id"] for r in rows], ["F7", "F3", "F5", "F4", "F6"])
        self.assertEqual(rows[0]["sources"][0]["evidence"], "exit 2")
        md = findings.markdown(rows, True)
        self.assertEqual(md.count("- [ ]"), 3)
        self.assertNotIn("Race", md.split("## Verification")[0])
        self.assertIn("证据不足", findings.markdown(rows, False))

    def test_conflict_is_not_a_majority_vote_and_requires_human_resolution(self):
        self.save(self.first, self.second)
        self.add("Same   location")
        result = self.add("Same location", "sample", signal="refuted")
        (row,) = result["findings"]
        self.assertEqual((row["basis"], row["verdict"]), ("conflict", "verify"))
        self.assertEqual(len(row["sources"]), 2)
        override = self.choose(row["id"], "now", "Reproduced in CI")["findings"][0]
        self.assertEqual(override["suggestion"], "verify")
        self.assertEqual(override["verdict"], "now")
        revised = self.choose(row["id"])
        self.assertEqual(revised["findings"][0]["decision"]["reason"], "Outside scope")
        self.assertIn("Reproduced in CI", revised["report"].split("## History")[1])
        self.assertEqual(revised["superseded_reviews"], [6])
        updated = self.add("Same location", "sample", signal="uncertain")
        (row,) = updated["findings"]
        self.assertIsNone(row["decision"])
        self.assertEqual((row["basis"], row["verdict"]), ("unresolved", "verify"))
        self.assertEqual(updated["superseded_reviews"], [5, 6, 7])
        self.assertEqual(len(row["sources"]), 2)
        self.assertEqual(len(self.add("Same Location")["findings"]), 2)

    def test_invalid_inputs_never_replace_progress(self):
        self.save()
        self.add(signal="uncertain")
        original = self.path.read_bytes()
        for key, values in [
            ("title", [" ", "x" * 241, "misleading\nnext", None, [], "\ud800"]),
            ("signal", ["", None, {}, True]),
            ("task", ["sources", "unknown", None, ["map"]]),
            ("impact", ["urgent", None, 2]),
            ("citation", [True, 0, 3, 1.2, "1", None]),
            ("revision", [0, True, 1]),
            ("fingerprint", ["other"]),
        ]:
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.add(**{key: value})
        for args in [
            ("F3", "now"),
            ("F3", "later"),
            ("F3", "skip", "  "),
            ("F3", "verify", "x" * 501),
            ("F5", "verify"),
            ("F3", "approve"),
            ("F3", [], "Bad"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.choose(*args)
        with self.assertRaises(ValueError):
            self.post(
                "finding",
                dict(
                    task="map",
                    title="a",
                    impact="high",
                    signal="confirmed",
                    citation=1,
                    evidence=["invented"],
                ),
            )
        self.assertEqual(self.path.read_bytes(), original)

    def test_reopen_resets_only_affected_sources_and_decisions(self):
        self.save(self.first, self.second)
        self.add()
        self.add(task="sample", impact="low")
        self.choose("F5")
        self.add("Separate", "sample")
        saved = self.choose("F8", "later", "Next release")["state"]
        updated = state.transition(self.plan, saved, "map", "reopen", "Recheck code")
        state.save(self.path, self.plan, updated, saved["revision"])
        rows = findings.current(state.load(self.path, self.plan))
        self.assertEqual([r["verdict"] for r in rows], ["later", "later"])
        self.assertEqual(rows[0]["decision"]["reason"], "Next release")
        self.assertIsNone(rows[1]["decision"])
        self.assertEqual(rows[1]["impact"], "low")
        self.assertEqual(len(rows[1]["sources"]), 1)
        self.assertNotIn("Outside scope", findings.markdown(rows, True))
        self.assertIn("Outside scope", htmlreport.render(self.plan, updated))
        again = state.save_reviews(self.path, self.plan, updated, [self.first])
        self.assertEqual(rows, findings.current(again))

    def test_reopening_upstream_clears_downstream_decisions_even_after_refinish(self):
        plan = {
            "max_parallel": 1,
            "tasks": [{"id": "one"}, {"id": "two", "depends_on": ["one"]}],
        }
        snapshot = state.initial(plan)

        def finish(s, tid):
            s = state.transition(plan, s, tid, "start")
            return state.transition(plan, s, tid, "finish", "ok", ["tests:1"])

        snapshot = finish(finish(snapshot, "one"), "two")
        fields = dict(task="two", title="Loss", citation=1, impact="high", signal="confirmed")
        snapshot = findings.append(snapshot, "finding", fields)
        snapshot = findings.append(
            snapshot, "decide", dict(finding="F5", verdict="later", reason="Controlled rollout")
        )
        snapshot = state.transition(plan, snapshot, "one", "reopen", "Changed")
        self.assertFalse(findings.current(snapshot))
        self.assertEqual(
            [i for i, (_, old) in enumerate(core.handoff_history(snapshot)) if old],
            [1, 3, 4, 5],
        )
        snapshot = finish(finish(snapshot, "one"), "two")
        self.assertFalse(findings.current(snapshot))
        self.assertEqual(
            findings.current(findings.append(snapshot, "finding", fields))[0]["id"], "F12"
        )
        with self.assertRaises(ValueError):
            findings.append(snapshot, "decide", dict(finding="F5", verdict="now", reason="Old"))

    def test_partial_receipt_can_continue_through_triage_but_not_reopen(self):
        raw = (core.BASE / "examples/receipt.en.json").read_bytes()

        def record(item):
            fields = dict(
                key="main",
                language="en",
                content=base64.b64encode(raw).decode(),
                records=[item],
                **self.project.handle("revision", {}),
            )
            return self.project.handle("record-reviews", fields)

        record(self.first)
        self.add()
        s = self.choose("F3")["state"]
        self.assertEqual(receipts.answered(receipts.load_bytes(raw, self.plan, s)), {"sample"})
        saved = record(self.second)
        self.assertEqual(saved["recorded"], ["map", "sample"])
        changed = state.transition(self.plan, saved["state"], "map", "reopen", "New")
        with self.assertRaises(ValueError):
            receipts.answered(receipts.load_bytes(raw, self.plan, changed))

    def test_cli_and_board_share_one_revision_and_safe_html(self):
        saved = self.save()
        self.assertEqual(
            json.loads(self.cli("findings", "--json")), {"revision": 2, "findings": []}
        )
        self.assertEqual(state.load(self.path, self.plan), saved)
        text = self.cli(
            "finding", "map", "--impact", "high", "--signal", "confirmed", "--lang", "en"
        )
        self.assertIn("Fix now", text)
        self.assertIn("Path rejected", text)
        with self.assertRaises(ValueError):
            self.cli("decide", "F3", "skip", "--reason", "Scope", "--revision", "2")
        decision = json.loads(
            self.cli(
                "decide",
                "F3",
                "skip",
                "--reason",
                "<script>bad()</script>",
                "--revision",
                "3",
                "--json",
            )
        )
        board = self.project.handle("data", {"language": "en"})
        self.assertEqual(decision["findings"], board["findings"])
        self.assertIn("无需修改", self.cli("findings", "--lang", "zh"))
        html = self.cli("report", "--format", "html", "--lang", "en")
        self.assertNotIn("<script", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn('id="queue"', html)
        self.assertIn('id="other"', html)

    def test_cli_uses_current_id_to_group_and_inspect_sources(self):
        self.save(self.first, self.second)
        self.add("Missing   coverage")
        self.add("Unrelated", impact="low")
        self.cli(
            "finding", "sample", "--issue", "F5", "--impact", "high", "--signal", "refuted"
        )
        text = self.cli("findings", "F5", "--lang", "en")
        self.assertIn("Conflicting evidence", text)
        self.assertIn("Missing coverage", text)
        self.assertNotIn("Unrelated", text)
        rows = json.loads(self.cli("findings", "F5", "F6", "F5", "--json"))["findings"]
        self.assertEqual([r["id"] for r in rows], ["F6", "F5"])
        self.assertEqual(len(rows[1]["sources"]), 2)
        self.assertEqual(json.loads(self.cli("findings", "F5", "--json"))["findings"], rows[1:])

    def test_cli_rejects_an_explicit_title_with_an_issue_id(self):
        with redirect_stderr(io.StringIO()) as errors, self.assertRaises(SystemExit) as exit:
            self.cli(
                "finding",
                "map",
                "--issue",
                "F3",
                "--title",
                "New",
                "--impact",
                "high",
                "--signal",
                "confirmed",
            )
        self.assertEqual(exit.exception.code, 2)
        self.assertIn("--issue", errors.getvalue())
        self.assertIn("--title", errors.getvalue())
        self.assertFalse(self.path.exists())

    def test_cli_rejects_expired_ids_and_partial_selections(self):
        self.save(self.first, self.second)
        self.add("Old")
        saved = self.add("Keep", "sample")["state"]
        updated = state.transition(self.plan, saved, "map", "reopen", "New evidence")
        state.save(self.path, self.plan, updated, saved["revision"])
        for args in (
            ["findings", "F6", "F5", "--json"],
            ["finding", "sample", "--issue", "F5", "--impact", "low", "--signal", "refuted"],
        ):
            with self.assertRaisesRegex(ValueError, "inactive finding"):
                self.cli(*args)
        with self.assertRaisesRegex(ValueError, "without finding IDs"):
            main(["findings", "F5", "--example"])
        self.assertEqual(state.load(self.path, self.plan), updated)

    def test_no_implicit_demo_progress_and_stale_edits(self):
        for args in (
            ["findings"],
            ["finding", "map", "--impact", "low", "--signal", "refuted"],
            ["decide", "F3", "now", "--reason", "Repro"],
        ):
            with self.assertRaisesRegex(ValueError, "No project plan"):
                main([*args, "--root", str(self.root)])
        self.assertFalse((self.root / ".workbench").exists())
        old = self.save()
        proposed = findings.append(
            old,
            "finding",
            dict(task="map", title="Race", impact="high", signal="confirmed", citation=1),
        )
        self.add()
        with self.assertRaises(ValueError):
            state.save(self.path, self.plan, proposed, old["revision"])

    def test_corrupt_history_cannot_rebind_evidence(self):
        self.save()
        self.add()
        snapshot = self.choose("F3")["state"]
        for index, changes in [
            (2, dict(task="sample")),
            (2, dict(citation=5)),
            (3, dict(finding="F4")),
            (2, dict(receipt_fingerprint="0" * 64)),
            (3, dict(note=" ")),
            (3, dict(task="sample")),
        ]:
            with self.subTest(index=index, changes=changes):
                events = list(snapshot["history"])
                events[index] = {**events[index], **changes}
                self.path.write_text(
                    json.dumps(dict(snapshot, history=events)), encoding="utf8"
                )
                with self.assertRaises(ValueError):
                    state.load(self.path, self.plan)
