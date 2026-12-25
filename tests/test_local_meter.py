import json
import tempfile
import unittest
from pathlib import Path

from workbench.usage import (
    estimate_hourly_consumption,
    estimate_remaining_hours,
    summarize,
)
from workbench.experiments import compare


def event(usage, *, cumulative=True, timestamp=None):
    key = "total_token_usage" if cumulative else "last_token_usage"
    rec = {"event_msg": {"payload": {"type": "token_count", "info": {key: usage}}}}
    if timestamp is not None:
        rec["timestamp"] = timestamp
    return rec


class LocalMeterTests(unittest.TestCase):
    def write(self, directory, name, records, raw=b""):
        path = Path(directory) / name
        with path.open("wb") as fh:
            for record in records:
                fh.write((json.dumps(record) + "\n").encode())
            fh.write(raw)
        return path

    def test_standard_codex_jsonl_and_model_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(
                d,
                "rollout.jsonl",
                [
                    {
                        "type": "session_meta",
                        "payload": {"id": "s1", "model": "gpt-test"},
                    },
                    event(
                        {
                            "input_tokens": 10,
                            "cached_input_tokens": 2,
                            "output_tokens": 4,
                            "reasoning_output_tokens": 1,
                            "total_tokens": 14,
                        }
                    ),
                ],
            )
            result = summarize([p])
        self.assertEqual(result["total_tokens"], 14)
        self.assertEqual(result["sessions"][0]["model"], "gpt-test")
        self.assertEqual(result["events"], 1)

    def test_repeated_cumulative_snapshots_are_not_double_counted(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(
                d,
                "snap.jsonl",
                [
                    event({"input_tokens": 3, "output_tokens": 2, "total_tokens": 5}),
                    event({"input_tokens": 3, "output_tokens": 2, "total_tokens": 5}),
                ],
            )
            result = summarize([p])
        self.assertEqual(result["total_tokens"], 5)

    def test_reset_and_pure_incremental_usage(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(
                d,
                "mixed.jsonl",
                [
                    event({"input_tokens": 5, "output_tokens": 5, "total_tokens": 10}),
                    event({"input_tokens": 2, "output_tokens": 3, "total_tokens": 5}),
                    event(
                        {"input_tokens": 1, "output_tokens": 4},
                        cumulative=False,
                        timestamp="t1",
                    ),
                    event(
                        {"input_tokens": 2, "output_tokens": 1},
                        cumulative=False,
                        timestamp="t2",
                    ),
                ],
            )
            result = summarize([p])
        self.assertEqual(result["total_tokens"], 23)
        self.assertTrue(any("下降 1 次" in w for w in result["warnings"]))

    def test_corrupt_binary_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(
                d,
                "bad.jsonl",
                [event({"input_tokens": 1, "output_tokens": 2})],
                b"\xff\xfe\n",
            )
            result = summarize([p])
        self.assertEqual(result["skipped_lines"], 1)
        self.assertNotIn("\xff", repr(result))

    def test_multiple_logs_duplicate_paths_and_duplicate_sessions(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = self.write(
                d,
                "a.jsonl",
                [
                    {"type": "session_meta", "payload": {"id": "a"}},
                    event({"output_tokens": 1}),
                ],
            )
            p2 = self.write(
                d,
                "b.jsonl",
                [
                    {"type": "session_meta", "payload": {"id": "b"}},
                    event({"output_tokens": 2}),
                ],
            )
            result = summarize([p1, p2, p1])
            self.assertEqual(result["files"], 2)
            self.assertIn("跳过重复路径", result["warnings"])
            p3 = self.write(
                d,
                "c.jsonl",
                [
                    {"type": "session_meta", "payload": {"id": "a"}},
                    event({"output_tokens": 3}),
                ],
            )
            with self.assertRaises(ValueError):
                summarize([p1, p3])

    def test_no_raw_log_or_prompt_exposure(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write(
                d,
                "secret.jsonl",
                [{"prompt": "TOP SECRET", "event_msg": {"payload": {"type": "noise"}}}],
            )
            result = summarize([p])
        self.assertNotIn("TOP SECRET", repr(result))

    def test_manual_rates_and_failure_cases(self):
        self.assertEqual(estimate_hourly_consumption(80, 20, 3), 20)
        self.assertEqual(estimate_remaining_hours(40, 10, 5), 6)
        for args in ((20, 80, 1), (80, 20, 0), (0, 0, float("inf"))):
            with self.assertRaises(ValueError):
                estimate_hourly_consumption(*args)
        with self.assertRaises(ValueError):
            estimate_remaining_hours(10, 20, 0)

    def test_experiment_failure_and_regression(self):
        rows = [
            {
                "case": "x",
                "variant": "baseline",
                "seconds": 1,
                "tokens": 10,
                "passed": True,
                "retries": 0,
            },
            {
                "case": "x",
                "variant": "candidate",
                "seconds": 2,
                "tokens": 11,
                "passed": False,
                "retries": 1,
            },
        ]
        result = compare(rows)
        self.assertEqual(result["regressions"], ["seconds", "tokens", "passed", "retries"])
        with self.assertRaises(ValueError):
            compare(rows[:1])


if __name__ == "__main__":
    unittest.main()
