import tempfile
import unittest
from pathlib import Path
from workbench.state import initial, statuses, transition, save, load

PLAN = {
    "title": "x",
    "goal": "g",
    "max_parallel": 2,
    "tasks": [
        {
            "id": "a",
            "title": "A",
            "role": "build",
            "objective": "a",
            "depends_on": [],
            "reads": [],
            "writes": ["src"],
        },
        {
            "id": "b",
            "title": "B",
            "role": "verify",
            "objective": "b",
            "depends_on": ["a"],
            "reads": ["src"],
            "writes": [],
        },
    ],
}


class StateTests(unittest.TestCase):
    def test_flow_and_immutable(self):
        s = initial(PLAN)
        self.assertEqual(statuses(PLAN, s)["a"], "ready")
        r = transition(PLAN, s, "a", "start")
        self.assertEqual(s["revision"], 0)
        r = transition(PLAN, r, "a", "finish", "ok", ["tests passed"])
        self.assertEqual(statuses(PLAN, r)["b"], "ready")

    def test_conflict_and_save_revision(self):
        s = transition(PLAN, initial(PLAN), "a", "start")
        with self.assertRaises(ValueError):
            transition(PLAN, s, "b", "start")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "state.json"
            save(p, PLAN, s, 0)
            self.assertEqual(load(p, PLAN), s)
            with self.assertRaises(ValueError):
                save(p, PLAN, s, 0)

    def test_finish_requires_evidence(self):
        s = transition(PLAN, initial(PLAN), "a", "start")
        with self.assertRaises(ValueError):
            transition(PLAN, s, "a", "finish", "summary", [])


if __name__ == "__main__":
    unittest.main()
