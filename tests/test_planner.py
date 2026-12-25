import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from workbench.planner import validate, waves, brief, analyze


def plan():
    return {
        "title": "x",
        "goal": "g",
        "max_parallel": 2,
        "tasks": [
            {
                "id": "a",
                "title": "A",
                "role": "build",
                "objective": "oa",
                "depends_on": [],
                "reads": [],
                "writes": ["src"],
                "acceptance": ["ok"],
            },
            {
                "id": "b",
                "title": "B",
                "role": "research",
                "objective": "ob",
                "depends_on": [],
                "reads": ["docs"],
                "writes": [],
                "acceptance": ["ok"],
            },
            {
                "id": "c",
                "title": "C",
                "role": "verify",
                "objective": "oc",
                "depends_on": ["a"],
                "reads": ["src"],
                "writes": [],
                "acceptance": ["ok"],
            },
        ],
    }


class PlannerTest(unittest.TestCase):
    def test_all(self):
        p = plan()
        validate(p)
        self.assertEqual(waves(p), [["a", "b"], ["c"]])
        self.assertIn("目标", brief(p, "a"))
        self.assertEqual(analyze(p)["task_count"], 3)

    def test_cycle_and_path(self):
        p = plan()
        p["tasks"][0]["depends_on"] = ["c"]
        with self.assertRaises(ValueError):
            validate(p)
        p = plan()
        p["tasks"][0]["writes"] = ["a/*"]
        with self.assertRaises(ValueError):
            validate(p)


if __name__ == "__main__":
    unittest.main()
