import io
import json
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from workbench.__main__ import main


class ReviewCliTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(chdir(self.root))
        (self.root / "README.md").write_text("Review me", encoding="utf-8")
        (self.root / ".git").write_text("gitdir: ../linked-worktree\n", encoding="utf-8")
        self.run_cli("init")

    def run_cli(self, *args, code=0):
        with redirect_stdout(io.StringIO()) as capture:
            self.assertEqual(main(list(args)), code)
        return capture.getvalue()

    def test_preview_and_bad_paths_never_consume_a_batch(self):
        with patch("workbench.dispatch.run_batch") as launch:
            with self.assertRaisesRegex(ValueError, "--execute"):
                main(["dispatch", "--save", "saved.json"])
            for name in (
                "README.md",
                ".workbench/plan.state.json",
                "absent/receipt.json",
                "../result.json",
            ):
                with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                    main(["dispatch", "--execute", "--save", name])
            launch.assert_not_called()
        self.assertFalse((self.root / "saved.json").exists())

    def test_real_state_and_receipt_lifecycle_with_fake_model(self):
        result = dict(
            id="config",
            status="ok",
            answer="Review ``` report",
            seconds=2.1,
            error="",
            command=["private"],
            prompt="secret",
        )
        with patch("workbench.dispatch.run_batch", return_value=[result]) as launch:
            self.run_cli("dispatch", "--execute", "--save", "saved.json")
            self.assertTrue(launch.call_args.kwargs["execute"])
            self.assertIn("Review ``` report", self.run_cli("review", "saved.json"))
            self.assertNotIn("secret", Path("saved.json").read_text(encoding="utf8"))
            self.assertNotIn("private", Path("saved.json").read_text(encoding="utf8"))
            self.assertFalse(
                json.loads(self.run_cli("review", "saved.json", "--json"))["stale"]
            )
            self.assertFalse(Path(".workbench/plan.state.json").exists())
            self.run_cli("start", "config")
            self.assertTrue(json.loads(self.run_cli("review", "saved.json", "--json"))["stale"])
            launch.assert_called_once()

    def test_unsuccessful_dispatch_is_reviewable(self):
        row = dict(id="config", status="timeout", error="timed out", seconds=12, answer="")
        with patch("workbench.dispatch.run_batch", return_value=[row]):
            self.run_cli("dispatch", "--execute", "--save", "saved.json", code=1)
        self.assertIn("timed out", self.run_cli("review", "saved.json"))

    def test_receipt_survives_a_closed_stdout_pipe(self):
        row = dict(id="config", status="ok", error="", seconds=1, answer="Checked README")
        with (
            patch("workbench.dispatch.run_batch", return_value=[row]) as launch,
            patch("workbench.__main__.output", side_effect=BrokenPipeError),
            self.assertRaises(BrokenPipeError),
        ):
            main(["dispatch", "--execute", "--save", "saved.json"])
        launch.assert_called_once()
        self.assertIn("Checked README", self.run_cli("review", "saved.json"))

    def test_receipt_name_claimed_during_dispatch_still_emits_the_answer(self):
        row = dict(id="config", status="ok", error="", seconds=1, answer="Checked README")

        def finish(*args, **kwargs):
            Path("saved.json").write_text("existing receipt", encoding="utf-8")
            return [row]

        with (
            patch("workbench.dispatch.run_batch", side_effect=finish),
            redirect_stdout(io.StringIO()) as out,
            self.assertRaises(FileExistsError),
        ):
            main(["dispatch", "--execute", "--save", "saved.json"])
        self.assertEqual(json.loads(out.getvalue()), [row])
        self.assertEqual(Path("saved.json").read_text(encoding="utf-8"), "existing receipt")

    def test_dispatch_and_review_keep_the_same_root_from_another_folder(self):
        results = self.root / "receipts"
        results.mkdir()
        flags = ["--root", str(self.root)]
        row = dict(id="config", status="ok", error="", seconds=1, answer="Checked README")
        with (
            chdir(results),
            patch("workbench.dispatch.run_batch", return_value=[row]) as launch,
        ):
            self.run_cli("dispatch", *flags, "--execute", "--save", "result.json")
            self.assertEqual(launch.call_args.args[0], self.root)
            self.assertTrue(Path("result.json").exists())
            self.assertIn("Checked README", self.run_cli("review", "result.json", *flags))
            self.run_cli("start", "config", *flags)
            view = self.run_cli("review", "result.json", "--json", *flags)
            self.assertTrue(json.loads(view)["stale"])
            self.assertFalse(Path(".workbench").exists())
        self.assertTrue((self.root / ".workbench/plan.state.json").exists())

    def test_doctor_and_graph_outputs(self):
        with patch("workbench.dispatch._codex_executable", side_effect=FileNotFoundError):
            self.assertTrue(json.loads(self.run_cli("doctor", "--json"))["ok"])
            self.assertFalse(
                json.loads(self.run_cli("doctor", "--json", "--require-dispatch", code=1))["ok"]
            )
        self.assertIn("flowchart TD", self.run_cli("graph"))
        self.run_cli("graph", "--format", "markdown", "--out", "plan.md")
        self.assertIn("```mermaid", Path("plan.md").read_text(encoding="utf8"))
        with self.assertRaises(FileExistsError):
            main(["graph", "--out", "plan.md"])
        with self.assertRaises(ValueError):
            main(["report", "--out", ".workbench/plan.state.json"])
        self.assertIn("digraph tasks", self.run_cli("graph", "--format", "dot"))

    def test_strict_scope_exit_and_ref_forwarding(self):
        for outside, ambiguous, code in (
            ([], [], 0),
            (["outside"], [], 1),
            ([], ["shared"], 1),
        ):
            data = dict(outside=outside, ambiguous=ambiguous, files=[], warnings=[])
            with patch("workbench.changes.inspect_changes", return_value=data) as inspect:
                result = self.run_cli(
                    "changes", "--base", "base", "--head", "topic", "--strict", code=code
                )
                self.assertEqual(json.loads(result), data)
                self.assertEqual(inspect.call_args.kwargs["base"], "base")
                self.assertEqual(inspect.call_args.kwargs["head"], "topic")
                self.run_cli("changes")
