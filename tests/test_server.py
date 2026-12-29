import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock

from workbench.server import Handler, Project, make_server


PLAN = {
    "title": "临时测试计划",
    "goal": "验证本地接口",
    "max_parallel": 2,
    "tasks": [
        {
            "id": "one",
            "title": "第一项",
            "role": "verify",
            "objective": "检查接口",
            "depends_on": [],
            "reads": [],
            "writes": [],
            "acceptance": ["返回证据"],
        }
    ],
}


class DisconnectedClientTests(unittest.TestCase):
    def test_closed_tab_during_headers_or_body(self):
        for failure in (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            with self.subTest(failure=failure):
                handler = Mock(close_connection=False)
                handler.wfile.write.side_effect = failure
                Handler.respond(handler, 200, {"key": "main"})
                self.assertIs(handler.close_connection, True)
        handler = Mock(close_connection=False)
        handler.end_headers.side_effect = BrokenPipeError
        Handler.respond(handler, 200, b"payload")
        self.assertIs(handler.close_connection, True)
        handler.wfile.write.assert_not_called()

    def test_short_body_cannot_apply_an_action_even_if_it_is_valid_json(self):
        handler = Mock(path="/api/action", rfile=BytesIO(b"{}"))
        handler.headers.get.side_effect = {"Content-Length": "10", "X-Flow": "local"}.get
        handler.headers.get_content_type.return_value = "application/json"
        Handler.do_POST(handler)
        handler.server.project.handle.assert_not_called()
        self.assertEqual(handler.respond.call_args.args[0], 400)

    def test_reset_during_upload_stops_before_dispatch(self):
        handler = Mock(close_connection=False)
        handler.headers.get.return_value = "30"
        handler.rfile.read.side_effect = ConnectionResetError
        Handler.do_POST(handler)
        self.assertIs(handler.close_connection, True)
        handler.server.project.handle.assert_not_called()
        handler.respond.assert_not_called()


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.plan_path = root / "plan.json"
        self.state_path = root / "state.json"
        self.plans = root / "plans"
        self.logs = root / "usage.jsonl"
        self.logs.write_text("{}\n", encoding="utf-8")
        self.pairs = root / "pairs.json"
        self.pairs.write_text(
            json.dumps(
                [
                    {
                        "case": "smoke",
                        "variant": "baseline",
                        "seconds": 1,
                        "tokens": 1,
                        "passed": True,
                        "retries": 0,
                    },
                    {
                        "case": "smoke",
                        "variant": "candidate",
                        "seconds": 1,
                        "tokens": 1,
                        "passed": True,
                        "retries": 0,
                    },
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        self.plan_path.write_text(json.dumps(PLAN, ensure_ascii=False), encoding="utf-8")
        self.project = Project(
            self.plan_path,
            self.state_path,
            self.plans,
            logs=[self.logs],
            pairs=self.pairs,
        )
        self.server = make_server(self.project)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def request(self, method, path, body=None, **headers):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        payload = None if body is None else json.dumps(body).encode()
        h = {"Origin": f"http://127.0.0.1:{self.port}"}
        h.update(headers)
        if payload is not None:
            h.setdefault("Content-Type", "application/json")
            h.setdefault("X-Flow", "local")
        conn.request(method, path, payload, h)
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response.status, json.loads(data) if response.getheader(
            "Content-Type", ""
        ).startswith("application/json") else data

    def test_data_brief_action_persists_and_rejects_stale_revision(self):
        status, data = self.request("POST", "/api/data", {})
        self.assertEqual(status, 200)
        self.assertEqual(data["state"]["revision"], 0)
        status, brief = self.request("POST", "/api/brief", {"task": "one"})
        self.assertEqual(status, 200)
        self.assertIn("任务简报", brief["text"])
        action = {
            "task": "one",
            "action": "start",
            "revision": 0,
            "fingerprint": data["state"]["plan_fingerprint"],
        }
        for invalid in (False, 0.0, "0", None):
            status, _ = self.request("POST", "/api/action", dict(action, revision=invalid))
            self.assertEqual(status, 400)
            self.assertFalse(self.state_path.exists())
        status, updated = self.request("POST", "/api/action", action)
        self.assertEqual(status, 200)
        self.assertEqual(updated["state"]["revision"], 1)
        self.assertTrue(self.state_path.exists())
        status, stale = self.request("POST", "/api/action", action)
        self.assertEqual(status, 400)
        self.assertIn("已更新", stale["error"])

    def test_editor_diagnostics_follow_the_selected_language(self):
        for lang, expected in [("en", "Invalid field"), ("zh", "字段")]:
            status, result = self.request(
                "POST", "/api/validate", {"language": lang, "plan": dict(PLAN, max_parallel=7)}
            )
            self.assertEqual(status, 400)
            self.assertIn(expected, result["error"])
            self.assertIn("max_parallel", result["error"])

    def test_create_plan_and_switch_choice(self):
        status, result = self.request("POST", "/api/create", {"plan": PLAN})
        self.assertEqual(status, 200)
        self.assertIn(result["key"], result["choices"])
        self.assertEqual(result["choices"][result["key"]], PLAN["title"])
        self.assertTrue((self.plans / (result["key"] + ".json")).exists())

    def test_rejects_cross_origin_and_non_api_or_unknown_static(self):
        status, _ = self.request("GET", "/", Origin="http://evil.test")
        self.assertEqual(status, 403)
        status, _ = self.request("POST", "/api/data", {}, Origin="http://evil.test")
        self.assertEqual(status, 403)
        status, _ = self.request("GET", "/workbench/server.py")
        self.assertEqual(status, 404)
        status, _ = self.request("GET", "/app.js")
        self.assertEqual(status, 200)

    def test_rejects_missing_flow_and_invalid_json_body(self):
        status, _ = self.request("POST", "/api/data", {}, **{"X-Flow": "wrong"})
        self.assertEqual(status, 403)
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        conn.request(
            "POST",
            "/api/data",
            b"{bad",
            {
                "Origin": f"http://127.0.0.1:{self.port}",
                "X-Flow": "local",
                "Content-Type": "application/json",
            },
        )
        response = conn.getresponse()
        self.assertEqual(response.status, 400)
        response.read()
        conn.close()


if __name__ == "__main__":
    unittest.main()
