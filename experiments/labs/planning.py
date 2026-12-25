"""Offline demonstrations for planner waves and state read/write conflicts."""

from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workbench.planner import analyze  # noqa: E402
from workbench.state import initial, transition  # noqa: E402


def task(tid, deps, reads=(), writes=()):
    return {
        "id": tid,
        "title": tid,
        "objective": tid,
        "role": "build" if writes else "explore",
        "depends_on": list(deps),
        "reads": list(reads),
        "writes": list(writes),
        "acceptance": ["ok"],
    }


def main():
    independent = {
        "title": "ind",
        "goal": "g",
        "max_parallel": 3,
        "tasks": [task(x, []) for x in ("a", "b", "c", "d")],
    }
    chain = {
        "title": "chain",
        "goal": "g",
        "max_parallel": 3,
        "tasks": [task("a", []), task("b", ["a"]), task("c", ["b"]), task("d", ["c"])],
    }
    ai, ac = analyze(independent), analyze(chain)
    assert len(ai["waves"]) == 2 and len(ac["waves"]) == 4
    assert len(ai["critical_path"]) == 1 and len(ac["critical_path"]) == 4
    print(f"independent waves={ai['waves']} critical_path={ai['critical_path']}")
    print(f"chain waves={ac['waves']} critical_path={ac['critical_path']}")

    plan = {
        "title": "rw",
        "goal": "g",
        "max_parallel": 3,
        "tasks": [
            task("r1", [], ["data.txt"]),
            task("r2", [], ["data.txt"]),
            task("w", [], [], ["data.txt"]),
        ],
    }
    state = initial(plan)
    state = transition(plan, state, "r1", "start")
    state = transition(plan, state, "r2", "start")
    try:
        transition(plan, state, "w", "start")
    except ValueError as exc:
        assert str(exc) == "任务读写范围冲突"
        print("read-read=allowed write-after-read=blocked")
    else:
        raise AssertionError("write/read conflict was not rejected")


if __name__ == "__main__":
    main()
