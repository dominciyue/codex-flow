import json
import tempfile
import unittest
from pathlib import Path

from workbench.usage import summarize


class UsageTest(unittest.TestCase):
    def test_snapshots_duplicates_reset_and_last(self):
        rows = [
            {"session_meta": {"id": "s"}, "turn_context": {"model": "m"}},
            {
                "event_msg": {
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "total_token_usage": {
                                "input_tokens": 10,
                                "cached_input_tokens": 2,
                                "output_tokens": 3,
                                "reasoning_output_tokens": 1,
                                "total_tokens": 16,
                            }
                        },
                    }
                }
            },
            {
                "event_msg": {
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "total_token_usage": {
                                "input_tokens": 10,
                                "cached_input_tokens": 2,
                                "output_tokens": 3,
                                "reasoning_output_tokens": 1,
                                "total_tokens": 16,
                            }
                        },
                    }
                }
            },
            {"last_token_usage": {"input_tokens": 4, "output_tokens": 2}},
            "broken",
        ]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.jsonl"
            p.write_text("\n".join(json.dumps(x) for x in rows) + "\n{bad", encoding="utf-8")
            got = summarize([p])
        self.assertEqual(got["input_tokens"], 14)
        self.assertEqual(got["output_tokens"], 5)
        self.assertEqual(got["total_tokens"], 22)
        self.assertEqual(got["skipped_lines"], 2)
        self.assertEqual(got["sessions"][0]["model"], "m")

    def test_invalid_path(self):
        with self.assertRaises(ValueError):
            summarize([Path("does-not-exist")])


if __name__ == "__main__":
    unittest.main()
