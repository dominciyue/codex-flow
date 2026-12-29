import random
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1]))
from workbench import core, planner, state


def task(tid, deps=(), reads=(), writes=(), role="research"):
    return {
        "id": tid,
        "title": tid,
        "role": role,
        "objective": tid,
        "depends_on": list(deps),
        "reads": list(reads),
        "writes": list(writes),
        "acceptance": ["ok"],
    }


def make_plan(tasks, mp=3):
    return {"title": "p", "goal": "g", "max_parallel": mp, "tasks": tasks}


class LocalScheduleTests(unittest.TestCase):
    def test_unordered_dependencies_and_batch_transitions(self):
        p = make_plan(
            [
                task("leaf", ["mid"]),
                task("root", role="build", writes=["src/root"]),
                task("mid", ["root"], reads=["src/root"]),
            ]
        )
        waves = planner.waves(p)
        self.assertLess(waves.index(["root"]), waves.index(["mid"]))
        self.assertLess(waves.index(["mid"]), waves.index(["leaf"]))
        s = state.initial(p)
        for tid in waves[0]:
            s = state.transition(p, s, tid, "start")
            s = state.transition(p, s, tid, "finish", "done", ["evidence"])
        self.assertEqual(state.statuses(p, s)["mid"], "ready")

    def test_prefix_siblings_are_not_conflicts_but_casefold_ancestors_are(self):
        a = task("a", role="build", writes=["src/foo"])
        b = task("b", role="build", writes=["src/foobar"])
        self.assertFalse(planner.conflict(a, b))
        c = task("c", role="build", writes=["SRC"])
        d = task("d", reads=["src/x"])
        self.assertTrue(planner.conflict(c, d))

    def test_conflicting_ready_tasks_are_serialized_by_core_schedule(self):
        p = make_plan(
            [
                task("a", role="build", writes=["out"]),
                task("b", role="build", writes=["out/x"]),
            ],
            mp=2,
        )
        s = state.initial(p)
        sch = core.schedule(p, s)
        self.assertEqual(len(sch["batch"]), 1)
        self.assertIn("b", sch["wait"])
        s = state.transition(p, s, sch["batch"][0], "start")
        self.assertEqual(core.schedule(p, s)["batch"], [])

    def test_equivalent_unicode_paths_share_one_write_scope(self):
        writer = task("writer", role="build", writes=["src/CAF\u00c9"])
        reader = task("reader", reads=["src/cafe\u0301/index.py"])
        sibling = task("peer", reads=["src/cafe\u0301s/index.py"])
        self.assertTrue(planner.conflict(writer, reader))
        self.assertTrue(planner.conflict(reader, writer))
        self.assertFalse(planner.conflict(writer, sibling))
        self.assertFalse(planner.conflict(reader, task("other", reads=["src/caf\u00e9"])))
        plan = make_plan([writer, reader, sibling])
        running = state.transition(plan, state.initial(plan), "writer", "start")
        self.assertEqual(core.schedule(plan, running)["batch"], ["peer"])
        with self.assertRaisesRegex(ValueError, "读写范围冲突"):
            state.transition(plan, running, "reader", "start")
        self.assertEqual(reader["reads"], ["src/cafe\u0301/index.py"])

    def test_reopen_cascades_and_running_descendant_rejected(self):
        p = make_plan(
            [
                task("a", role="build", writes=["a"]),
                task("b", ["a"], reads=["a"]),
                task("c", ["b"], reads=["a"]),
            ]
        )
        s = state.initial(p)
        for tid in ("a", "b", "c"):
            s = state.transition(p, s, tid, "start")
            s = state.transition(p, s, tid, "finish", "done", [tid])
        s = state.transition(p, s, "a", "reopen", "correction")
        self.assertEqual(
            [state.statuses(p, s)[x] for x in ("a", "b", "c")],
            ["ready", "pending", "pending"],
        )
        s = state.transition(p, s, "a", "start")
        s = state.transition(p, s, "a", "finish", "done", ["a"])
        s = state.transition(p, s, "b", "start")
        s = state.transition(p, s, "b", "finish", "done", ["b"])
        s = state.transition(p, s, "c", "start")
        with self.assertRaises(ValueError):
            state.transition(p, s, "b", "reopen", "again")

    def test_fingerprint_and_same_revision_competition(self):
        p = make_plan([task("a", role="build", writes=["a"])])
        s0 = state.initial(p)
        s1 = state.transition(p, s0, "a", "start")
        s2 = state.transition(p, s0, "a", "start")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            state.save(path, p, s1, 0)
            with self.assertRaises(ValueError):
                state.save(path, p, s2, 0)
        changed = make_plan([task("a", role="build", writes=["other"])])
        with self.assertRaises(ValueError):
            state.statuses(changed, s0)

    def test_fixed_seed_random_dags_preserve_dependency_order(self):
        rng = random.Random(20261225)
        for _ in range(25):
            ids = [f"t{i}" for i in range(8)]
            ts = []
            for i, tid in enumerate(ids):
                deps = [ids[j] for j in range(i) if rng.random() < 0.25]
                ts.append(task(tid, deps, role="research"))
            p = make_plan(ts, mp=3)
            waves = planner.waves(p)
            pos = {tid: wi for wi, wave in enumerate(waves) for tid in wave}
            for t in ts:
                for dep in t["depends_on"]:
                    self.assertLess(pos[dep], pos[t["id"]])
            s = state.initial(p)
            for wave in waves:
                for tid in wave:
                    self.assertEqual(state.statuses(p, s)[tid], "ready")
                    s = state.transition(p, s, tid, "start")
                for tid in wave:
                    s = state.transition(p, s, tid, "finish", "done", [tid])


if __name__ == "__main__":
    unittest.main()
