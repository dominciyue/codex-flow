import unittest
from workbench.experiments import compare


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {
                "case": "a",
                "variant": "baseline",
                "seconds": 2,
                "tokens": 10,
                "passed": True,
                "retries": 0,
            },
            {
                "case": "a",
                "variant": "candidate",
                "seconds": 1,
                "tokens": 12,
                "passed": True,
                "retries": 1,
            },
        ]

    def test_aggregate_and_delta(self):
        result = compare(self.rows)
        self.assertEqual(result["cases"], 1)
        self.assertEqual(
            result["delta"], {"seconds": -1, "tokens": 2, "passed": 0, "retries": 1}
        )
        self.assertIn("seconds", result["improvements"])

    def test_rejects_duplicate_and_missing_pair(self):
        with self.assertRaises(ValueError):
            compare(self.rows + [dict(self.rows[1])])
        with self.assertRaises(ValueError):
            compare(self.rows[:1])

    def test_rejects_bad_values(self):
        bad = dict(self.rows[0])
        bad["tokens"] = -1
        with self.assertRaises(ValueError):
            compare([bad, self.rows[1]])
        bad = dict(self.rows[0])
        bad["passed"] = 1
        with self.assertRaises(ValueError):
            compare([bad, self.rows[1]])
