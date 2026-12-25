"""Offline handoff and context selection experiment."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workbench import core, state, contextpack  # noqa: E402


def main():
    plan = core.read_plan(core.DEFAULT)
    with TemporaryDirectory() as folder:
        root = Path(folder)
        path = root / "snapshot.json"
        s = state.initial(plan)
        for tid in ("map", "plan-test"):
            for op in ("start", "finish"):
                note = "已核对样例" if op == "finish" else ""
                s = state.transition(plan, s, tid, op, note, [f"{tid}.py:40"])
                state.save(path, plan, s, s["revision"] - 1)
        loaded = state.load(path, plan)
        assert "map.py:40" in core.task_prompt(plan, loaded, "plan-test")
        changed = state.transition(plan, loaded, "map", "reopen", "接口变更")
        assert "map.py:40" not in core.task_prompt(plan, changed, "plan-test")
        assert changed["tasks"]["plan-test"]["status"] == "pending"
        assert "map.py:40" in changed["history"][1]["evidence"]
        print(
            "reloaded revision=4, after reopen: plan-test=pending, old evidence in history only"
        )
        file = root / "example.py"
        file.write_text(
            "# sample line\n" * 300 + "def exact_target(): return True\n",
            encoding="utf-8",
        )
        for keys in ([], ["exact_target"]):
            result = contextpack.build_pack(root, ["example.py"], 400, keys)
            found = "301: def exact_target(" in result["markdown"]
            assert found == bool(keys) and result["used_chars"] <= 400
            print(f"keywords={keys}, hit={found}, characters={result['used_chars']}/400")


if __name__ == "__main__":
    main()
