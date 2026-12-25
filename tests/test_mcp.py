import json
import subprocess
import sys
import unittest
from workbench import core


class BridgeTest(unittest.TestCase):
    def test_real_pipes(self):
        seq = [
            (
                "initialize",
                {
                    "protocolVersion": "2025-11-25",
                    "clientInfo": {"name": "test", "version": "1"},
                    "capabilities": {},
                },
            ),
            ("notifications/initialized", {}),
            ("tools/list", {}),
            ("tools/call", {"name": "flow_status"}),
            ("tools/call", {"name": "flow_search", "arguments": {"query": "RAG"}}),
            ("tools/call", {"name": "flow_brief", "arguments": {"task": "sample"}}),
            ("tools/call", {"name": "flow_handoff"}),
            ("tools/call", {"name": "flow_status", "arguments": {"file": "anything"}}),
            ("tools/call", {"name": "flow_start"}),
        ]
        reqs = []
        for i, (method, params) in enumerate(seq):
            x = dict(jsonrpc="2.0", method=method, params=params)
            if i != 1:
                x["id"] = i
            reqs.append(json.dumps(x))
        proc = subprocess.run(
            [
                sys.executable,
                str(core.BASE / "flow_mcp.py"),
                "--plan",
                str(core.DEFAULT),
                "--state",
                str(core.BASE / "tests" / "absent.state.json"),
            ],
            input="\n".join(reqs).encode(),
            capture_output=True,
            check=True,
            timeout=10,
        )
        rows = {x["id"]: x for x in map(json.loads, proc.stdout.splitlines())}
        self.assertEqual(len(rows), 8)
        self.assertEqual(len(rows[2]["result"]["tools"]), 4)
        self.assertIn("sample", rows[3]["result"]["content"][0]["text"])
        self.assertIn("rag-grounding", rows[4]["result"]["content"][0]["text"])
        self.assertIn("examples/usage-demo.jsonl", rows[5]["result"]["content"][0]["text"])
        self.assertIn("交接记录", rows[6]["result"]["content"][0]["text"])
        self.assertTrue(rows[7]["result"]["isError"])
        self.assertIn("error", rows[8])
