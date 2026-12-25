"""Repeatable static scheduling and source-excerpt checks; no network/model calls."""

from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workbench import core, planner  # noqa: E402
from workbench.contextpack import build_pack  # noqa: E402

QUERIES = [
    ("workbench/planner.py", "def waves("),
    ("workbench/contextpack.py", "def build_pack("),
    ("workbench/state.py", "def transition("),
    ("workbench/usage.py", "def summarize("),
    ("workbench/core.py", "def report("),
    ("workbench/dispatch.py", "def run_batch("),
]


def benchmark():
    out = [
        "# 离线工作流实验",
        "",
        "在项目根目录运行 `python experiments/benchmark.py` 可生成本报告。输入为随附计划和源码，实验无需模型、网络或用户日志。",
        "",
        "## 并行上限与执行批次",
        "",
        "保持依赖、读写边界和任务顺序不变。将并行上限设为 1、2、4、6。表格中每格为批次数 / 最大批宽。最长依赖链按任务数量计算。",
        "",
        "| 计划 | 任务数 | 最长链 | 上限 1 | 上限 2 | 上限 4 | 上限 6 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for path in [core.DEFAULT, *sorted((ROOT / "recipes").glob("*.json"))]:
        plan = core.read_plan(path)
        cells = []
        for cap in (1, 2, 4, 6):
            a = planner.analyze(dict(plan, max_parallel=cap))
            waves = a["waves"]
            cells.append(f"{len(waves)} / {max(map(len, waves))}")
        out.append(
            f"| {plan['title']} | {len(plan['tasks'])} | {len(a['critical_path'])} | "
            + " | ".join(cells)
            + " |"
        )
    out += [
        "",
        "验收示例的依赖最长链为 4，设置上限 4 已达到这一批次数下界。继续提高到 6 无法减少批次。对并发故障修复，建立夹具、修复与压力测试必须按顺序进行，优先并行化前期的两项取证工作。",
        "",
        "调度使用贪心策略。以上是静态排程，未计入单个任务耗时、等待、重试和集成成本，不能推算实际加速比。",
        "",
        "## 上下文摘录能否保留目标定义",
        "",
        "用六个模块作为固定输入，寻找六个函数定义。对每个查询比较三种模式，命中要求保留带原始行号的定义。每次仅传入一条目标关键词。",
        "",
        "| 定义 | 完整输入字符 | 普通摘录字符 | 普通命中 | 定向摘录字符 | 定向命中 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    paths = [p for p, q in QUERIES]
    full = build_pack(ROOT, paths, 1_000_000)
    plain = build_pack(ROOT, paths, 2400)

    def hit(pack, q):
        return any(
            line.partition(": ")[2].startswith(q) for line in pack["markdown"].splitlines()
        )

    hits = [0, 0]
    for path, q in QUERIES:
        keyed = build_pack(ROOT, paths, 2400, [q])
        assert hit(full, q), path
        a, b = hit(plain, q), hit(keyed, q)
        hits[0] += int(a)
        hits[1] += int(b)
        out.append(
            f"| `{q}` | {full['used_chars']} | {plain['used_chars']} | {'是' if a else '否'} | {keyed['used_chars']} | {'是' if b else '否'} |"
        )
    out += [
        "",
        f"同样使用 2,400 字符预算，普通摘录命中 {hits[0]}/{len(QUERIES)}，按关键词定位命中 {hits[1]}/{len(QUERIES)}。这里预先知道函数名，只检验能否找到定义行。完整理解函数仍需查看其实现、调用方和测试。字符数不直接对应 token 数或账户额度。",
    ]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(benchmark(), end="")
