"""Compare full-plan schedules without reading progress or running any tasks."""

from __future__ import annotations

from . import planner


def analyze(plan: dict) -> dict:
    """Try all six supported limits, keeping the plan and its task order intact."""
    info = planner.analyze(plan)
    current = plan["max_parallel"]
    scenarios = []
    for limit in range(1, 7):
        waves = (
            info["waves"]
            if limit == current
            else planner.waves({**plan, "max_parallel": limit})
        )
        scenarios.append(
            dict(limit=limit, wave_count=len(waves), peak=max(map(len, waves)), waves=waves)
        )
    # The scheduler is greedy. Check every limit even after a tie or a regression.
    best = min(scenarios, key=lambda row: (row["wave_count"], row["limit"]))
    return dict(
        current_limit=current,
        best_limit=best["limit"],
        min_waves=best["wave_count"],
        task_count=info["task_count"],
        critical_path=info["critical_path"],
        conflicts=info["conflicts"],
        scenarios=scenarios,
    )


def render(report: dict, language: str = "en") -> str:
    """Show actual peak batch size separately from the configured upper bound."""
    zh = language == "zh"
    best, count = report["best_limit"], report["min_waves"]
    lines = [
        "全计划静态排程 · 不计当前进度，不预测耗时"
        if zh
        else "Full plan · Ignores progress and makes no runtime estimate",
        "",
        "上限    批次    最大批量" if zh else "Limit   Waves   Peak tasks",
    ]
    for row in report["scenarios"]:
        limit = row["limit"]
        markers = []
        if limit == report["current_limit"]:
            markers.append("当前" if zh else "current")
        if limit == best:
            markers.append("建议" if zh else "suggested")
        mark = "   " + " · ".join(markers) if markers else ""
        lines.append(f"{limit:<8}{row['wave_count']:<8}{row['peak']}{mark}")
    lines += [
        "",
        f"最少 {count} 批，达到该批次数的最小并行上限为 {best}。"
        if zh
        else f"Smallest limit with the fewest waves ({count}) is {best}.",
        ("最长依赖链  " if zh else "Longest chain  ") + " → ".join(report["critical_path"]),
        ("文件冲突  " if zh else "File conflicts  ") + str(len(report["conflicts"])),
    ]
    lines.extend(f"  {a} ↔ {b}" for a, b in report["conflicts"])
    return "\n".join(lines)
