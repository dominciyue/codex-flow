"""Exercise the catalog and handoff from both public entry points."""

from contextlib import chdir, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from workbench import core
from workbench.__main__ import main
from workbench.server import Project


def run_cli(*args):
    output = io.StringIO()
    with redirect_stdout(output):
        main(list(args))
    return output.getvalue()


class ResumeFlowTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory).resolve()
        self.enterContext(chdir(self.root))
        self.demo = Project(core.DEFAULT, setup_root=self.root)
        self.data = self.demo.handle("data", {"language": "en"})
        self.request = {
            "language": "en",
            "key": "main",
            "revision": 0,
            "fingerprint": self.data["state"]["plan_fingerprint"],
        }

    def test_catalog_and_html_do_not_initialize_a_project(self):
        self.assertEqual(json.loads(run_cli("plans", "--json")), {"plans": [], "skipped": 0})
        exported = self.demo.handle("html-report", self.request)["html"]
        self.assertIn(self.data["plan"]["title"], exported)
        self.assertIn("Workflow readiness review", run_cli("report", "--lang", "en"))
        self.assertEqual(
            exported.strip(), run_cli("report", "--lang", "en", "--format", "html").strip()
        )
        self.assertFalse((self.root / ".workbench").exists())

    def test_session_survives_language_and_revision_but_not_restart(self):
        first = self.data["draft_session"]
        run_cli("start", "map")
        after = self.demo.handle("data", {"language": "zh"})
        self.assertEqual(first, after["draft_session"])
        self.assertNotEqual(first, Project(core.DEFAULT).handle("data", {})["draft_session"])
        self.assertEqual(
            self.demo.handle("revision", {}),
            {"revision": 1, "fingerprint": self.request["fingerprint"]},
        )
        self.assertNotIn(
            first, self.demo.handle("html-report", {**self.request, "revision": 1})["html"]
        )

    def test_stale_exports_refuse_to_mix_revisions(self):
        for extra in ({"revision": False}, {"revision": 1}, {"fingerprint": "wrong"}):
            with self.subTest(extra), self.assertRaises(ValueError):
                self.demo.handle("html-report", {**self.request, **extra})
        run_cli("start", "map")
        with self.assertRaises(ValueError):
            self.demo.handle("html-report", self.request)
        run_cli("finish", "map", "--note", "Checked the plan", "--evidence", "planner.py:5")
        html = self.demo.handle("html-report", {**self.request, "revision": 2})["html"]
        self.assertIn("planner.py:5", html)
        self.assertIn("Revision 2", html)

    def test_old_tab_cannot_write_to_a_restarted_board_at_the_same_revision(self):
        restarted = Project(core.DEFAULT, setup_root=self.root)
        stale = {**self.request, "draft_session": self.data["draft_session"]}
        current = restarted.handle("data", stale)
        self.assertEqual(current["state"], self.data["state"])
        self.assertNotEqual(current["draft_session"], stale["draft_session"])
        for op, extra in (
            ("action", {"task": "map", "action": "start"}),
            ("create", {"plan": self.data["plan"]}),
            ("briefs", {}),
            ("bundle", {}),
        ):
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, "工作台"):
                restarted.handle(op, {**stale, **extra})
        self.assertFalse((self.root / ".workbench").exists())
        self.assertEqual(restarted.handle("revision", stale), {"workspace_changed": True})
        fresh = dict(stale, draft_session=current["draft_session"], task="map", action="start")
        self.assertEqual(restarted.handle("action", fresh)["state"]["revision"], 1)

    def test_copy_has_its_own_state_and_cli_export(self):
        copy = self.demo.handle("create", {"plan": self.data["plan"], "language": "en"})
        catalog = json.loads(run_cli("plans", "--json"))
        self.assertEqual(len(catalog["plans"]), 1)
        self.assertEqual(copy["key"], catalog["plans"][0]["key"])
        path = catalog["plans"][0]["path"]
        run_cli("start", "map", "--plan", path)
        self.assertIn("进行中 1", run_cli("plans", "--lang", "zh"))
        self.assertEqual(self.demo.handle("revision", {})["revision"], 0)
        run_cli("report", "--format", "html", "--out", "report.html", "--plan", path)
        report = Path("report.html")
        before = report.read_bytes()
        self.assertIn(b"Revision 1", before)
        with self.assertRaises(FileExistsError):
            run_cli("report", "--out", "report.html")
        self.assertEqual(report.read_bytes(), before)

    def test_poll_and_export_only_open_the_selected_plan(self):
        copy = self.demo.handle("create", {"plan": self.data["plan"]})
        with patch.object(self.demo, "choices", wraps=self.demo.choices) as choices:
            for key in ("main", copy["key"]):
                options = {"key": key, "language": "en"}
                with patch.object(core, "read_plan", wraps=core.read_plan) as read:
                    snapshot = self.demo.handle("revision", options)
                    self.assertEqual(read.call_count, 1)
                request = {**options, **snapshot}
                self.assertTrue(self.demo.handle("briefs", request)["briefs"])
                self.assertIn("<html", self.demo.handle("html-report", request)["html"])
            choices.assert_not_called()
            self.assertIn(copy["key"], self.demo.handle("data", {})["choices"])
            choices.assert_called_once_with()

    def test_copy_failure_never_leaves_a_partial_plan_or_replaces_another_copy(self):
        payload = {"plan": self.data["plan"]}
        directory = self.demo.directory
        with patch("workbench.storage.os.fsync", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.demo.handle("create", payload)
        self.assertEqual(list(directory.iterdir()), [])
        saved = self.demo.handle("create", payload)
        path = directory / (saved["key"] + ".json")
        original = path.read_bytes()
        with patch("workbench.server.secrets.token_hex", return_value=saved["key"]):
            with self.assertRaises(FileExistsError):
                self.demo.handle("create", {"plan": dict(self.data["plan"], title="Other")})
        self.assertEqual(list(directory.iterdir()), [path])
        self.assertEqual(path.read_bytes(), original)

    def test_unencodable_copy_does_not_create_a_plan_directory(self):
        for extension in ("\ud800", float("inf")):
            with self.subTest(extension=extension), self.assertRaises(ValueError):
                self.demo.handle("create", {"plan": dict(self.data["plan"], extra=extension)})
            self.assertFalse(self.demo.directory.exists())

    def test_direct_copy_lookup_rechecks_names_files_and_links(self):
        copy = self.demo.handle("create", {"plan": self.data["plan"]})
        key = copy["key"]
        path = self.demo.directory / f"{key}.json"
        for invalid in (
            "",
            "a" * 15,
            "A" * 16,
            "../plan",
            f"./{key}",
            key + ".json",
            key + "\n",
        ):
            with self.subTest(key=invalid), self.assertRaises(ValueError):
                self.demo.handle("revision", {"key": invalid})
        path.unlink()
        with self.assertRaises(ValueError):
            self.demo.current(key)
        path.mkdir()
        self.assertNotIn(key, self.demo.choices())
        with self.assertRaises(ValueError):
            self.demo.current(key)
        path.rmdir()
        original = self.root / "original.json"
        original.write_bytes(core.DEFAULT.read_bytes())
        try:
            path.hardlink_to(original)
        except OSError:
            self.skipTest("Hard links unavailable")
        self.assertNotIn(key, self.demo.choices())
        with self.assertRaises(ValueError):
            self.demo.current(key)
