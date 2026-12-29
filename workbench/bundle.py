"""Reproducible, in-memory ZIPs of the current batch for manual handoff."""

from __future__ import annotations

from io import BytesIO
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from . import __version__, core, planner

_MAX_BRIEF = 1024 * 1024
_MAX_ZIP = 4 * 1024 * 1024


def _select(batch, tasks, zh):
    if not batch:
        raise ValueError(
            "当前没有可开始的任务。" if zh else "No tasks can start in this batch."
        )
    if tasks is None:
        return batch
    if not isinstance(tasks, list) or not tasks:
        raise ValueError(
            "请选择至少一项任务。" if zh else "Expected a nonempty list of task IDs."
        )
    selected = set()
    for tid in tasks:
        if not isinstance(tid, str) or tid not in batch:
            raise ValueError(
                "只能选择当前批次中的任务。" if zh else "Task ID is outside the current batch."
            )
        if tid in selected:
            raise ValueError("任务编号重复。" if zh else "Duplicate task ID.")
        selected.add(tid)
    return [tid for tid in batch if tid in selected]


def _index(revision, entries, zh):
    if zh:
        lines = [
            "# 本批任务简报",
            "",
            f"Codex Flow {__version__} · 状态版本 {revision} · 共 {len(entries)} 项",
            "",
            "仅供人工分发。任务包不会自动运行任务或更改进度，也不含项目源文件。",
            "简报可能包含私密路径、上游记录和证据。分享前请逐份检查。",
            "",
            "## 任务编号、角色与文件",
        ]
        steps = [
            "## 交接步骤",
            "",
            "1. 核对当前版本和可开始的任务。进度有变化时请重新导出。",
            "2. 每人只分发所需的文本简报。开发任务须另获授权，并遵守写入范围。",
            "3. 对照验收条件复核返回的证据，再手动更新进度。",
        ]
    else:
        lines = [
            "# Batch briefs",
            "",
            f"Codex Flow {__version__} · Revision {revision} · Tasks {len(entries)}",
            "",
            "For manual distribution only. Nothing runs automatically or changes progress.",
            "No project source files are included. Briefs may contain private paths, upstream "
            "notes and evidence. Review each one before sharing.",
            "",
            "## Task IDs, roles and files",
        ]
        steps = [
            "## Handoff",
            "",
            "1. Check the revision and current batch. Export again if progress has changed.",
            "2. Share only the relevant text brief with each recipient. Build tasks require "
            "separate authorization and must stay within their write scope.",
            "3. Verify the returned evidence against the acceptance criteria, then update "
            "progress manually.",
        ]
    lines.append("")
    for tid, role, name in entries:
        label = core.ROLES[role] if zh else role
        lines.append(f"- `{tid}` · {label} · `{name}`")
    return "\n".join([*lines, "", *steps, ""]).encode("utf-8")


def _brief(plan, snapshot, task, language, zh):
    error = "单份简报超过 1 MiB。" if zh else "A task brief exceeds 1 MiB."
    # Bound the variable text before task_prompt joins it, especially upstream evidence.
    size = len(plan["goal"]) + len(task["title"]) + len(task["objective"])
    for field in ("reads", "writes", "acceptance"):
        values = task[field]
        # Each separator occupies at least two UTF-8 bytes in either language.
        size += sum(map(len, values)) + 2 * max(0, len(values) - 1)
    if size > _MAX_BRIEF:
        raise ValueError(error)
    for dep in task["depends_on"]:
        row = snapshot["tasks"][dep]
        size += len(dep) + len(row["note"]) + sum(len(item) + 4 for item in row["evidence"])
        if size > _MAX_BRIEF:
            raise ValueError(error)
    data = core.task_prompt(plan, snapshot, task["id"], language).encode("utf-8")
    if len(data) > _MAX_BRIEF:
        raise ValueError(error)
    return data


def _write(archive, name, data):
    # Explicit metadata keeps bytes stable across hosts, clocks and compressor versions.
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100600 << 16
    archive.writestr(info, data, compress_type=ZIP_STORED)


def _scheduled(plan, snapshot, language, display, tasks):
    if language not in (None, "en", "zh"):
        raise ValueError("Expected language en or zh.")
    source = display or plan
    if display is not None:
        planner.validate(display)
        # A translation must not change who can write, what conflicts or which evidence
        # is copied into a brief. Keep the original plan for snapshot validation.
        fields = ("role", "depends_on", "reads", "writes")
        original = {task["id"]: task for task in plan["tasks"]}
        if len(display["tasks"]) != len(original) or any(
            task["id"] not in original
            or any(task[key] != original[task["id"]][key] for key in fields)
            for task in display["tasks"]
        ):
            raise ValueError("Display tasks must match the original workflow.")
    batch = core.schedule(plan, snapshot, language=language, display=display)["batch"]
    zh = core.locale_for(source, language) == "zh"
    selected = _select(batch, tasks, zh)
    by_id = {task["id"]: task for task in source["tasks"]}
    return source, zh, {tid: by_id[tid] for tid in selected}


def preview(plan, snapshot, *, language=None, display=None) -> list[dict[str, str]]:
    """Render every brief from one checked snapshot, in the same order as the ZIP."""
    source, zh, selected = _scheduled(plan, snapshot, language, display, None)
    return [
        {"id": tid, "text": _brief(source, snapshot, task, language, zh).decode("utf-8")}
        for tid, task in selected.items()
    ]


def build(
    plan: dict,
    snapshot: dict,
    *,
    language: str | None = None,
    display: dict | None = None,
    tasks: list[str] | None = None,
) -> bytes:
    """Return the scheduled briefs in scheduler order without reading or writing files."""
    source, zh, selected = _scheduled(plan, snapshot, language, display, tasks)
    entries = [
        (tid, task["role"], f"{number:02d}-{tid}.txt")
        for number, (tid, task) in enumerate(selected.items(), 1)
    ]
    too_large = "任务包超过 4 MiB。" if zh else "Bundle exceeds 4 MiB."
    with BytesIO() as output:
        with ZipFile(output, "w", allowZip64=False) as archive:
            _write(archive, "README.md", _index(snapshot["revision"], entries, zh))
            for tid, _, name in entries:
                data = _brief(source, snapshot, selected[tid], language, zh)
                if output.tell() + len(data) > _MAX_ZIP:
                    raise ValueError(too_large)
                _write(archive, name, data)
        # Closing writes the central directory, which also counts toward the limit.
        if output.tell() > _MAX_ZIP:
            raise ValueError(too_large)
        return output.getvalue()
