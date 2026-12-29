"""Offline integration between saved dispatch files, the CLI and loopback UI."""

import base64
from contextlib import chdir, redirect_stdout
from http.client import HTTPConnection
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from zipfile import ZipFile

from workbench import core
from workbench.__main__ import main
from workbench.server import Project, make_server


def cli(*args):
    stream = io.StringIO()
    with redirect_stdout(stream):
        main(list(args))
    return stream.getvalue()


class CollaborationTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp).resolve()
        self.enterContext(chdir(self.root))
        self.project = Project(core.DEFAULT, setup_root=self.root)
        self.options = dict(key="main", language="en", **self.project.handle("revision", {}))
        self.example = core.BASE / "examples/receipt.en.json"
        self.encoded = base64.b64encode(self.example.read_bytes()).decode("ascii")

    def test_board_and_cli_export_the_same_snapshot(self):
        for lang in ("en", "zh"):
            path = Path(f"{lang}.zip")
            cli("bundle", "--out", str(path), "--lang", lang)
            self.assertEqual(
                path.read_bytes(),
                self.project.handle("bundle", {**self.options, "language": lang}),
            )
            preview = self.project.handle("briefs", {**self.options, "language": lang})
            with ZipFile(path) as archive:
                texts = [
                    archive.read(name).decode("utf-8")
                    for name in archive.namelist()
                    if name.endswith(".txt")
                ]
            self.assertEqual([item["text"] for item in preview["briefs"]], texts)
            self.assertEqual(
                [item["id"] for item in preview["briefs"]],
                self.project.handle("data", {})["batch"],
            )
            with self.assertRaises(FileExistsError):
                cli("bundle", "--out", str(path))
        self.assertFalse(Path(".workbench").exists())

    def test_brief_previews_reject_a_stale_or_partial_snapshot(self):
        legacy = {"task": "map", "language": "en"}
        current = {**legacy, **self.options}
        self.assertEqual(
            self.project.handle("brief", legacy), self.project.handle("brief", current)
        )
        for op in ("brief", "briefs"):
            for change in ({"revision": False}, {"fingerprint": "other"}):
                with self.subTest(op=op, change=change), self.assertRaises(ValueError):
                    self.project.handle(op, {**current, **change})
            for missing in ("revision", "fingerprint"):
                with self.subTest(op=op, missing=missing), self.assertRaises(ValueError):
                    self.project.handle(op, {k: v for k, v in current.items() if k != missing})
        with self.assertRaises(ValueError):
            self.project.handle("briefs", {})
        cli("start", "map")
        for op in ("brief", "briefs"):
            with self.subTest(op=op), self.assertRaises(ValueError):
                self.project.handle(op, current)
        fresh = {**self.options, "revision": 1}
        ids = [item["id"] for item in self.project.handle("briefs", fresh)["briefs"]]
        self.assertNotIn("map", ids)
        self.assertIn("sample", ids)

    def test_subset_nonready_and_state_destination(self):
        cli("bundle", "--out", "one.zip", "--task", "sample")
        with ZipFile("one.zip") as file:
            self.assertEqual(file.namelist(), ["README.md", "01-sample.txt"])
        with self.assertRaises(ValueError):
            cli("bundle", "--out", "blocked.zip", "--task", "release")
        self.assertFalse(Path("blocked.zip").exists())
        with self.assertRaises(ValueError):
            cli("bundle", "--out", "progress.json", "--state", "progress.json")
        self.assertFalse(Path("progress.json").exists())

    def test_review_cli_minimal_json_and_zh(self):
        summary = cli(
            "review",
            str(self.example),
            "--summary",
            "--json",
            "--task",
            "sources",
            "--task",
            "map",
        )
        self.assertNotIn("Synthetic", summary)
        self.assertNotIn("plan_fingerprint", summary)
        self.assertEqual([r["id"] for r in json.loads(summary)["results"]], ["map", "sources"])
        self.assertIn(
            "超时", cli("review", str(self.example), "--lang", "zh", "--task", "sources")
        )
        self.assertFalse(Path(".workbench").exists())

    def test_ingest_never_writes_and_rejects_paths_or_malformed_bytes(self):
        request = {**self.options, "content": self.encoded}
        imported = self.project.handle("review", request)
        self.assertEqual(imported, self.project.handle("review-example", self.options))
        self.assertEqual(imported, json.loads(cli("review", str(self.example), "--json")))
        for raw in (
            b"\xff",
            b'{"version":1,"version":1}',
            b" " * 524289,
            self.example.read_bytes().replace(b'"version": 1', b'"version": 1, "version": 1'),
        ):
            with self.assertRaises(ValueError):
                self.project.handle(
                    "review", {**request, "content": base64.b64encode(raw).decode("ascii")}
                )
        for bad in (
            dict(path=str(self.example)),
            dict(content="not-base64!"),
            dict(content=None),
        ):
            with self.assertRaises(ValueError):
                self.project.handle("review", {**request, **bad})
        self.assertFalse(Path(".workbench").exists())

    def test_stale_page_differs_from_stale_receipt(self):
        cli("start", "map")
        for op in ("review", "bundle", "review-example"):
            with self.subTest(op=op), self.assertRaises(ValueError):
                self.project.handle(op, {**self.options, "content": self.encoded})
        fresh = {**self.options, "revision": 1, "content": self.encoded}
        self.assertTrue(self.project.handle("review", fresh)["stale"])
        self.assertEqual(self.project.handle("revision", {})["revision"], 1)

    def test_wrong_plan_or_demo_cannot_supply_a_receipt(self):
        project = Project(
            core.BASE / "examples/review.en.json", self.root / "project.state.json"
        )
        options = {**self.options, **project.handle("revision", {})}
        self.assertFalse(project.handle("data", {})["review_example"])
        with self.assertRaises(ValueError):
            project.handle("review-example", options)
        with self.assertRaisesRegex(ValueError, "different plan"):
            project.handle("review", {**options, "content": self.encoded})

    def test_http_zip_mime_and_upload(self):
        with make_server(self.project) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for op in ("bundle", "review"):
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        payload = dict(self.options)
                        if op == "review":
                            payload["content"] = self.encoded
                        conn.request(
                            "POST",
                            "/api/" + op,
                            json.dumps(payload),
                            {"X-Flow": "local", "Content-Type": "application/json"},
                        )
                        res = conn.getresponse()
                        self.assertEqual(res.status, 200)
                        if op == "bundle":
                            self.assertEqual(res.getheader("Content-Type"), "application/zip")
                            self.assertEqual(
                                res.read(), self.project.handle("bundle", self.options)
                            )
                        else:
                            self.assertEqual(
                                json.loads(res.read())["results"][2]["status"], "timeout"
                            )
                    finally:
                        conn.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)
        self.assertFalse(Path(".workbench").exists())
