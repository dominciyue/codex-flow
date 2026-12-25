import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from workbench import planner, state


def task(tid, deps=(), reads=(), writes=()):
    return {
        "id": tid,
        "title": tid,
        "role": "build" if writes else "verify",
        "objective": tid,
        "depends_on": list(deps),
        "reads": list(reads),
        "writes": list(writes),
        "acceptance": ["ok"],
    }


def plan(tasks, limit=2):
    return {"title": "p", "goal": "g", "max_parallel": limit, "tasks": tasks}


class CountedTasks(list):
    """Count work directly so regressions do not depend on machine speed."""

    scans = 0
    indexed = 0

    def __iter__(self):
        self.scans += 1
        return super().__iter__()

    def __getitem__(self, key):
        value = super().__getitem__(key)
        self.indexed += len(value) if isinstance(key, slice) else 1
        return value


class StateIntegrityTests(unittest.TestCase):
    def check_load(self, p, snapshot, error):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, error):
                state.load(path, p)

    def test_non_pending_tasks_need_completed_dependencies(self):
        p = plan([{"id": "b", "depends_on": ["a"]}, {"id": "a"}])
        for status in ("running", "blocked", "done"):
            with self.subTest(status=status):
                s = state.initial(p)
                s["tasks"]["b"].update(status=status, note="ok", evidence=["log"])
                self.check_load(p, s, "依赖")

    def test_running_limit_and_overlaps(self):
        for limit, scope, message in (
            (1, {"reads": ["docs"]}, "最大并行数"),
            (2, {"reads": ["SRC/file"]}, "读写范围冲突"),
            (2, {"writes": ["src/sub"]}, "读写范围冲突"),
        ):
            with self.subTest(limit=limit, scope=scope):
                p = plan([{"id": "a", "writes": ["src"]}, {"id": "b", **scope}], limit)
                s = state.transition(p, state.initial(p), "a", "start")
                with self.assertRaisesRegex(ValueError, message):
                    state.transition(p, s, "b", "start")
                s["tasks"]["b"]["status"] = "running"
                self.check_load(p, s, message)

    def test_minimal_plan_and_shared_reads(self):
        p = {
            "max_parallel": 3,
            "tasks": [
                {"id": "a"},
                {"id": "b", "reads": ["src"]},
                {"id": "c", "reads": ["src/x"]},
            ],
        }
        s = state.initial(p)
        for tid in ("a", "b", "c"):
            s = state.transition(p, s, tid, "start")
        with patch.object(state, "conflict", side_effect=AssertionError):
            self.assertEqual(state.statuses(p, s), dict.fromkeys("abc", "running"))

    def test_bad_plan_types_raise_value_error(self):
        snapshot = state.initial(plan([{"id": "a"}]))
        for bad in (
            plan([{"id": "a", "depends_on": ["b"]}, {"id": []}]),
            plan([{"id": "a"}, {"id": "a"}]),
            plan([{"id": "a", "depends_on": [{}]}]),
            plan([{"id": "a", "depends_on": ["missing"]}]),
            plan([{"id": "a", "reads": [None]}]),
            plan([{"id": "a", "writes": "src"}]),
            plan([{"id": "a"}], True),
            plan([{"id": "a"}], 0),
        ):
            with self.subTest(bad=bad):
                error = "计划(任务|依赖|读写范围|结构)无效"
                with self.assertRaisesRegex(ValueError, error):
                    state.statuses(bad, snapshot)
                with self.assertRaisesRegex(ValueError, error):
                    state.initial(bad)

    def test_invalid_snapshot_fields(self):
        p = plan([{"id": "a"}])
        for field, value in (("status", []), ("note", None), ("evidence", [{}])):
            with self.subTest(field=field):
                s = state.initial(p)
                s["tasks"]["a"][field] = value
                self.check_load(p, s, "任务状态或证据无效")

    def test_reverse_chain_validation_and_reopen_use_bounded_scans(self):
        tasks = CountedTasks(
            {"id": str(i), "depends_on": [str(i - 1)] if i else []}
            for i in reversed(range(1200))
        )
        p = plan(tasks)
        s = state.initial(p)
        for record in s["tasks"].values():
            record.update(status="done", note="ok", evidence=["log"])
        tasks.scans = 0
        with patch.object(state, "_fingerprint", wraps=state._fingerprint) as fingerprint:
            reopened = state.transition(p, s, "0", "reopen", "changed")
        fingerprint.assert_called_once_with(p)
        self.assertLessEqual(tasks.scans, 5)
        self.assertEqual(len(reopened["history"][-1]["reset"]), len(tasks) - 1)
        self.assertEqual(reopened["tasks"]["1199"]["status"], "pending")
        self.assertEqual(s["tasks"]["1199"]["status"], "done")


class AnalysisIntegrityTests(unittest.TestCase):
    def test_wide_read_only_plan_skips_pair_enumeration(self):
        tasks = CountedTasks(task(f"t{i}", reads=["src"]) for i in range(2400))
        with patch.object(planner, "conflict", side_effect=AssertionError):
            result = planner.analyze(plan(tasks, 6))
        self.assertLessEqual(tasks.indexed, 2 * len(tasks))
        self.assertEqual(result["conflicts"], [])
        self.assertEqual(result["critical_path"], ["t0"])
        self.assertEqual(len(result["waves"]), 400)
        self.assertEqual(result["waves"][-1], [f"t{i}" for i in range(2394, 2400)])

    def test_serial_writers_need_no_conflict_search(self):
        ids = [f"t{i}" for i in range(2000)]
        tasks = CountedTasks(
            task(ids[i], [ids[i - 1]] if i else [], writes=["src"])
            for i in reversed(range(len(ids)))
        )
        with patch.object(planner, "_topology", wraps=planner._topology) as topology:
            result = planner.analyze(plan(tasks))
        topology.assert_called_once_with(tasks)
        self.assertLessEqual(tasks.indexed, 2 * len(tasks))
        self.assertEqual(result["critical_path"], ids)
        self.assertEqual(result["waves"], [[tid] for tid in ids])
        self.assertEqual(result["conflicts"], [])

    def test_mixed_conflicts_preserve_input_order_and_exclude_ancestors(self):
        tasks = [
            task("leaf", ["mid"], reads=["SRC/a/file"]),
            task("other", writes=["src"]),
            task("base", writes=["src/a"]),
            task("peer", reads=["src/a"]),
            task("mid", ["base"]),
        ]
        result = planner.analyze(plan(tasks))
        self.assertEqual(result["critical_path"], ["base", "mid", "leaf"])
        self.assertEqual(result["waves"], [["base"], ["mid", "other"], ["leaf", "peer"]])
        expected = [
            ["leaf", "other"],
            ["other", "base"],
            ["other", "peer"],
            ["base", "peer"],
        ]
        self.assertEqual(result["conflicts"], expected)
        self.assertEqual(planner.analyze(plan(tasks, 1))["conflicts"], expected)


if __name__ == "__main__":
    unittest.main()
