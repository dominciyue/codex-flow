import json
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from workbench import bootstrap, core, planner
from workbench.server import PREVIEW_TTL, Project, make_server


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "sample"
        self.root.mkdir()
        (self.root / "main.py").touch()
        self.workspace = self.root / ".workbench"
        self.project = Project(core.DEFAULT, setup_root=self.root)
        self.options = dict(key="main", language="en", max_parallel=2)

    def preview(self):
        return self.project.handle("setup-preview", self.options)

    def test_walkthrough_is_independent_of_workspace_files_and_progress(self):
        with (
            patch.object(self.project, "current", side_effect=AssertionError),
            patch("workbench.bootstrap.generate", side_effect=AssertionError),
            patch("workbench.dispatch.run_batch", side_effect=AssertionError),
        ):
            for language in ("zh", "en"):
                result = self.project.handle("walkthrough", dict(language=language))
                self.assertIn("4/4", result["accepted"]["html"])
                self.assertIn("2/4", result["reopened"]["html"])
                self.assertNotIn(str(self.root), str(result))
        self.assertFalse(self.workspace.exists())

    def create(self, preview, **changes):
        return self.project.handle(
            "setup-create", {**self.options, "token": preview["token"], **changes}
        )

    def test_preview_is_read_only_and_create_switches_main(self):
        data = self.project.handle("data", self.options)
        self.assertEqual(data["setup"], dict(available=True, demo=True, folder="sample"))
        self.assertEqual(self.project.directory, self.workspace / "plans")
        preview = self.preview()
        self.assertEqual(set(preview), {"plan", "analysis", "token"})
        self.assertEqual(preview["analysis"], planner.analyze(preview["plan"]))
        self.assertEqual(preview["plan"], bootstrap.generate(self.root, max_parallel=2))
        self.assertFalse(self.workspace.exists())
        (self.root / "main.py").write_bytes(b"new content")
        created = self.create(preview)
        self.assertEqual(created["setup"], dict(available=False, demo=False, folder="sample"))
        self.assertEqual(created["plan"], preview["plan"])
        self.assertEqual(created["key"], "main")
        self.assertEqual(created, self.project.handle("data", self.options))
        path = core.project_plan(self.root)
        self.assertEqual(path, self.workspace / "plan.json")
        self.assertEqual(core.read_plan(path), preview["plan"])
        self.assertEqual(self.project.state_file, core.default_state(path))
        self.assertEqual(list(self.workspace.iterdir()), [path])
        with self.assertRaises(ValueError):
            self.create(preview)

    def test_requires_explicit_root_default_plan_and_default_state(self):
        for project in (
            Project(core.DEFAULT),
            Project(core.DEFAULT, self.root / "other.json", setup_root=self.root),
            Project(core.DEMO_EN, setup_root=self.root),
        ):
            self.assertFalse(project.handle("data", {})["setup"]["available"])
            with self.assertRaises(ValueError):
                project.handle("setup-preview", self.options)
        custom = self.project.handle("create", {"plan": self.preview()["plan"]})
        self.assertFalse(custom["setup"]["demo"])
        self.assertFalse(custom["setup"]["available"])
        with self.assertRaises(ValueError):
            self.project.handle("setup-preview", dict(self.options, key=custom["key"]))

    def test_rejects_untrusted_fields_bad_options_and_forged_tokens(self):
        for changes in (
            dict(root=".."),
            dict(path="../other"),
            dict(plan={}),
            dict(key="other"),
            dict(language="xx"),
            dict(max_parallel=True),
            dict(max_parallel=7),
            dict(max_parallel=2.0),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.project.handle("setup-preview", dict(self.options, **changes))
        preview = self.preview()
        for changes in (
            dict(plan=preview["plan"]),
            dict(destination="other.json"),
            dict(key="other"),
            dict(token="fake"),
            dict(token="伪造"),
            dict(token=None),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.create(preview, **changes)
        for changes in (dict(max_parallel=3), dict(language="zh")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.create(self.preview(), **changes)
        self.assertFalse(self.workspace.exists())

    def test_only_latest_unexpired_preview_from_this_project_can_be_used(self):
        old = self.preview()
        latest = self.preview()
        with self.assertRaises(ValueError):
            self.create(old)
        other = Project(core.DEFAULT, setup_root=self.root)
        with self.assertRaises(ValueError):
            other.handle("setup-create", dict(self.options, token=latest["token"]))
        with patch("workbench.server.time.monotonic", side_effect=[0, PREVIEW_TTL]):
            with self.assertRaises(ValueError):
                self.create(self.preview())
        self.assertFalse(self.workspace.exists())

    def test_changed_discovery_preserves_demo_and_requires_new_preview(self):
        data = self.project.handle("data", self.options)
        started = self.project.handle(
            "action",
            dict(
                self.options,
                task=data["batch"][0],
                action="start",
                revision=0,
                fingerprint=data["state"]["plan_fingerprint"],
            ),
        )
        self.assertTrue(started["setup"]["demo"])
        demo = self.workspace / "demo.state.json"
        original = demo.read_bytes()
        preview = self.preview()
        (self.root / "README.md").touch()
        with self.assertRaisesRegex(ValueError, "Preview again"):
            self.create(preview)
        self.assertEqual(self.project.handle("data", self.options), started)
        self.assertFalse((self.workspace / "plan.json").exists())
        self.options["language"] = "zh"
        created = self.create(self.preview())
        self.assertEqual(created["state"]["revision"], 0)
        self.assertEqual(created["plan"]["language"], "zh")
        self.assertEqual(demo.read_bytes(), original)

    def test_plan_or_orphan_state_appearing_after_preview_blocks_setup(self):
        self.workspace.mkdir()
        for name in ("plan.json", "plan.state.json", "plan.state.json.lock"):
            preview = self.preview()
            existing = self.workspace / name
            existing.write_bytes(b"keep")
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.create(preview)
            self.assertFalse(self.project.handle("data", {})["setup"]["available"])
            self.assertEqual(existing.read_bytes(), b"keep")
            self.assertEqual(list(self.workspace.iterdir()), [existing])
            existing.unlink()

    def test_orphan_state_checked_again_inside_pinned_directory(self):
        preview = self.preview()
        self.workspace.mkdir()
        (self.workspace / "plan.state.json").touch()
        with patch.object(bootstrap, "setup_available", return_value=True):
            with self.assertRaises(FileExistsError):
                self.create(preview)
        self.assertFalse((self.workspace / "plan.json").exists())
        self.assertFalse((self.workspace / "plan.state.json.lock").exists())

    def test_linked_destination_is_refused(self):
        preview = self.preview()
        outside = self.root.parent / "outside"
        outside.mkdir()
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(str(outside), str(self.workspace))
        else:
            self.workspace.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.create(preview)
        data = self.project.handle("data", self.options)
        self.assertFalse(data["setup"]["available"])
        with self.assertRaises(ValueError):
            self.project.handle("create", {"plan": preview["plan"]})
        with self.assertRaises(ValueError):
            self.project.handle(
                "action",
                dict(
                    self.options,
                    task=data["batch"][0],
                    action="start",
                    revision=0,
                    fingerprint=data["state"]["plan_fingerprint"],
                ),
            )
        self.assertEqual(list(outside.iterdir()), [])

    def test_dangling_links_to_plan_and_state_are_never_followed(self):
        self.workspace.mkdir()
        for name in ("plan.json", "plan.state.json", "plan.state.json.lock"):
            preview = self.preview()
            dest = self.workspace / name
            outside = self.root.parent / "missing"
            try:
                dest.symlink_to(outside)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(str(exc))
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.create(preview)
            self.assertTrue(dest.is_symlink())
            self.assertFalse(outside.exists())
            dest.unlink()

    def test_concurrent_confirmations_have_one_winner(self):
        preview = self.preview()

        def create(_):
            try:
                return self.create(preview)["plan"]
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(create, range(2)))
        self.assertCountEqual(results, [preview["plan"], None])

    def test_http_guards_and_localized_errors(self):
        with make_server(self.project) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:

                def post(op, data, **headers):
                    conn = HTTPConnection(*server.server_address, timeout=3)
                    try:
                        conn.request(
                            "POST",
                            "/api/" + op,
                            json.dumps(data),
                            {
                                "Content-Type": "application/json",
                                "X-Flow": "local",
                                **headers,
                            },
                        )
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    finally:
                        conn.close()

                self.assertEqual(
                    post("setup-preview", self.options, Origin="http://elsewhere")[0], 403
                )
                status, preview = post("setup-preview", self.options)
                self.assertEqual(status, 200)
                data = dict(self.options, token=preview["token"])
                self.assertEqual(post("setup-create", data, **{"X-Flow": ""})[0], 403)
                for lang, expected in (("en", "Invalid"), ("zh", "无效")):
                    status, error = post(
                        "setup-create", dict(data, token="fake", language=lang)
                    )
                    self.assertEqual(status, 400)
                    self.assertIn(expected, error["error"])
                status, dashboard = post("setup-create", data)
                self.assertEqual(status, 200)
                self.assertEqual(dashboard["plan"], preview["plan"])
            finally:
                server.shutdown()
                thread.join(timeout=2)
