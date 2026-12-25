"""Offline demonstrations for coding verification and inference selection."""

from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workbench import state  # noqa: E402


def _plan():
    return {"max_parallel": 1, "tasks": [{"id": "task", "depends_on": []}]}


def coding_demo():
    plan = _plan()
    good = state.initial(plan)
    good = state.transition(plan, good, "task", "start")
    good = state.transition(plan, good, "task", "finish", "完成", ["测试通过"])
    bad = dict(good)
    bad["tasks"] = {"task": {"status": "done", "note": "完成", "evidence": []}}
    narrow = bad["tasks"]["task"]["status"] == "done"
    try:
        state.statuses(plan, bad)
        diverse = False
    except ValueError:
        diverse = True
    assert narrow and diverse and state.statuses(plan, good)["task"] == "done"
    return narrow, diverse


def select_demo():
    candidates = [("A", False, 120), ("B", True, 150), ("C", True, 180)]
    single = candidates[0]
    budget, attempts = 3, 0
    chosen = None
    for candidate in candidates:
        if attempts >= budget:
            break
        attempts += 1
        if candidate[1]:
            chosen = candidate
            break
    assert single[1] is False and chosen[0] == "B" and attempts == 2
    return single[0], chosen[0], attempts, sum(c[2] for c in candidates[:attempts])


def main():
    narrow, diverse = coding_demo()
    single, chosen, attempts, units = select_demo()
    print(f"合成成本单位={units}，不对应真实模型用量")
    print(f"自动化编程：单一路径通过={narrow}，多样化断言识别错误={diverse}")
    print(
        f"推理优化：单次候选={single}，预算筛选候选={chosen}，尝试次数={attempts}（提前停止）"
    )


if __name__ == "__main__":
    main()
