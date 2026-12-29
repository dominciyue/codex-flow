"""Read-only, compact recommendations for a validated workflow snapshot."""

from __future__ import annotations

import re

from . import core, planner

_CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]")
_DISPLAY_LIMIT = 6
_HINTS = {
    "ready": (
        "Next batch · Review the first task with codex-flow brief using the same plan and state.",
        "下一批可开始。用相同的计划和状态参数运行 codex-flow brief，查看首项简报。",
    ),
    "running": (
        "In progress · Check the results of these tasks before starting more work.",
        "进行中。先查看这些任务的进展和结果，再安排下一批。",
    ),
    "blocked": (
        "Blocked · Check the local notes and resolve the cause before retrying.",
        "已阻塞。请在本地查看阻塞原因，解决问题后再重试。",
    ),
    "done": ("All tasks complete.", "全部任务已完成。"),
    "waiting": (
        "Waiting · Check unfinished dependencies and file conflicts.",
        "等待中。请检查尚未完成的依赖和文件读写冲突。",
    ),
}


def _single_line(text: str) -> str:
    if _CONTROLS.search(text):
        raise ValueError("Terminal control characters are not allowed in task summaries.")
    return text


def suggest(
    plan: dict, snapshot: dict, *, language: str | None = None, display: dict | None = None
) -> dict:
    """Select the live batch, falling back to active work or blockers in plan order."""
    if language not in (None, "en", "zh"):
        raise ValueError("Expected language en or zh.")
    # The scheduler only needs waves. Skip the full plan-wide conflict report.
    waves = planner.waves(plan)
    language = core.locale_for(plan, language)
    current = core.schedule(plan, snapshot, analysis={"waves": waves}, language=language)
    statuses = current["statuses"]
    batch = current["batch"]
    completed = sum(status == "done" for status in statuses.values())
    if batch:
        mode, selected = "ready", batch
    elif completed == len(statuses):
        mode, selected = "done", []
    else:
        mode = next((s for s in ("running", "blocked") if s in statuses.values()), "waiting")
        selected = [tid for tid, status in statuses.items() if status == mode]

    # Translated demo titles are for display only. Match state against the original plan.
    by_id = {task["id"]: task for task in (display or plan)["tasks"]}
    tasks = []
    for tid in selected:
        task = by_id[tid]
        title = _single_line(task["title"])
        # Also conceal path-like tokens pasted into otherwise public titles.
        title = re.sub(r"(?<!\S)\S*[/\\]\S*", "…", title)
        tasks.append({"id": tid, "title": title, "role": task["role"], "status": statuses[tid]})
    return {
        "mode": mode,
        "language": language,
        "revision": snapshot["revision"],
        "total": len(statuses),
        "completed": completed,
        "tasks": tasks,
        "batch": batch,
    }


def render(result: dict) -> str:
    """Format a recommendation for the terminal without exposing workflow details."""
    zh = result["language"] == "zh"
    progress = f"{result['completed']}/{result['total']}"
    revision = result["revision"]
    lines = [
        f"已完成 {progress} · 状态版本 {revision}"
        if zh
        else f"Completed {progress} · Revision {revision}",
        _HINTS[result["mode"]][zh],
    ]
    tasks = result["tasks"]
    for task in tasks[:_DISPLAY_LIMIT]:
        role = core.ROLES[task["role"]] if zh else task["role"]
        title = _single_line(task["title"])
        if len(title) > 80:
            title = title[:79] + "…"
        lines.append(f"- {task['id']} · {title} · {role}")
    remaining = len(tasks) - _DISPLAY_LIMIT
    if remaining > 0:
        lines.append(f"另有 {remaining} 项。" if zh else f"Plus {remaining} more.")
    return "\n".join(_single_line(line) for line in lines)
