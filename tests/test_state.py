import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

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

    def test_save_rejects_invalid_expected_revision_and_divergent_history(self):
        started = transition(PLAN, initial(PLAN), "a", "start", "first writer")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            for revision in (False, 0.0, -1, None, "0"):
                with self.subTest(revision=revision), self.assertRaises(ValueError):
                    save(path, PLAN, started, revision)
                self.assertFalse(path.exists())
            save(path, PLAN, started, 0)
            original = path.read_bytes()
            finished = transition(PLAN, started, "a", "finish", "ok", ["log"])
            for revision in (True, 1.0):
                with self.subTest(revision=revision), self.assertRaises(ValueError):
                    save(path, PLAN, finished, revision)
            other = deepcopy(finished)
            other["history"][0]["note"] = "other writer"
            with self.assertRaisesRegex(ValueError, "状态版本冲突"):
                save(path, PLAN, other, 1)
            self.assertEqual(path.read_bytes(), original)
            save(path, PLAN, finished, 1)
            self.assertEqual(load(path, PLAN), finished)

    def test_failed_write_preserves_state_and_releases_lock(self):
        started = transition(PLAN, initial(PLAN), "a", "start")
        finished = transition(PLAN, started, "a", "finish", "ok", ["log"])
        before = deepcopy(finished)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            save(path, PLAN, started, 0)
            original = path.read_bytes()
            with self.assertRaises(ValueError):
                save(path, PLAN, {**finished, "extra": float("nan")}, 1)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(path.parent.iterdir()), [path])
            for operation in ("os.fsync", "os.replace"):
                with self.subTest(operation=operation):
                    with patch("workbench.state." + operation, side_effect=OSError):
                        with self.assertRaises(OSError):
                            save(path, PLAN, finished, 1)
                    self.assertEqual(path.read_bytes(), original)
                    self.assertEqual(list(path.parent.iterdir()), [path])
                    self.assertEqual(finished, before)
            save(path, PLAN, finished, 1)
            self.assertEqual(load(path, PLAN), finished)

    def test_another_writers_lock_is_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            lock = path.with_name("state.json.lock")
            lock.write_bytes(b"owner")
            started = transition(PLAN, initial(PLAN), "a", "start")
            with self.assertRaisesRegex(ValueError, "状态正被写入"):
                save(path, PLAN, started, 0)
            self.assertFalse(path.exists())
            self.assertEqual(lock.read_bytes(), b"owner")


if __name__ == "__main__":
    unittest.main()
