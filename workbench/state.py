"""Pure local workflow state machine with optimistic, atomic persistence."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

from .planner import conflict

_STATUSES = {"pending", "running", "blocked", "done"}


def _fingerprint(plan):
    try:
        raw = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except TypeError as exc:
        raise ValueError("计划结构无效") from exc
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _plan_tasks(plan):
    # State-only callers can omit planner metadata and unused file scopes.
    if (
        not isinstance(plan, dict)
        or not isinstance(plan.get("tasks"), list)
        or type(plan.get("max_parallel")) is not int
        or plan["max_parallel"] < 1
    ):
        raise ValueError("计划结构无效")
    by_id = {}
    for item in plan["tasks"]:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("id"), str)
            or not item["id"].strip()
            or item["id"] in by_id
        ):
            raise ValueError("计划任务无效")
        by_id[item["id"]] = item
    for tid, item in by_id.items():
        deps = item.get("depends_on", [])
        if not isinstance(deps, list) or any(
            not isinstance(dep, str) or dep == tid or dep not in by_id for dep in deps
        ):
            raise ValueError("计划依赖无效")
        for field in ("reads", "writes"):
            paths = item.get(field, [])
            if not isinstance(paths, list) or any(
                not isinstance(p, str) or not p.strip() for p in paths
            ):
                raise ValueError("计划读写范围无效")
    return by_id


def initial(plan):
    by_id = _plan_tasks(plan)
    return {
        "revision": 0,
        "plan_fingerprint": _fingerprint(plan),
        "tasks": {tid: {"status": "pending", "note": "", "evidence": []} for tid in by_id},
        "history": [],
    }


def _deps_done(task, state):
    return all(state["tasks"][dep]["status"] == "done" for dep in task.get("depends_on", ()))


def _check(plan, state):
    by_id = _plan_tasks(plan)
    if (
        not isinstance(state, dict)
        or type(state.get("revision")) is not int
        or state["revision"] < 0
        or not isinstance(state.get("history"), list)
        or len(state["history"]) != state["revision"]
    ):
        raise ValueError("状态版本或事件记录无效")
    if not isinstance(state.get("tasks"), dict):
        raise ValueError("任务状态无效")
    for event in state["history"]:
        if not isinstance(event, dict) or not all(
            isinstance(event.get(k), str) for k in ("task", "action", "at", "note")
        ):
            raise ValueError("事件记录无效")
    for task in state["tasks"].values():
        if (
            not isinstance(task, dict)
            or not isinstance(task.get("status"), str)
            or task["status"] not in _STATUSES
            or not isinstance(task.get("note"), str)
            or not isinstance(task.get("evidence"), list)
            or any(not isinstance(x, str) or not x.strip() for x in task["evidence"])
            or (task["status"] == "done" and not (task["note"].strip() and task["evidence"]))
        ):
            raise ValueError("任务状态或证据无效")
    if state.get("plan_fingerprint") != _fingerprint(plan):
        raise ValueError("计划指纹不匹配")
    if state["tasks"].keys() != by_id.keys():
        raise ValueError("状态任务与计划不匹配")
    running = []
    for tid, item in by_id.items():
        status = state["tasks"][tid]["status"]
        if status != "pending" and not _deps_done(item, state):
            raise ValueError("任务依赖未完成")
        if status == "running":
            running.append(item)
    if len(running) > plan["max_parallel"]:
        raise ValueError("已达到最大并行数")
    if any(t.get("writes") for t in running) and any(
        conflict(a, b) for a, b in combinations(running, 2)
    ):
        raise ValueError("任务读写范围冲突")
    return by_id, running


def statuses(plan, state):
    by_id, _ = _check(plan, state)
    out = {}
    for tid, item in by_id.items():
        current = state["tasks"][tid]["status"]
        if current == "pending" and _deps_done(item, state):
            current = "ready"
        out[tid] = current
    return out


def transition(plan, state, task_id, action, note="", evidence=None):
    by_id, running = _check(plan, state)
    if not all(isinstance(x, str) for x in (task_id, action, note)):
        raise ValueError("任务、动作和说明应为文字")
    if task_id not in state["tasks"]:
        raise ValueError("任务不存在")
    if action not in {"start", "finish", "block", "retry", "reopen"}:
        raise ValueError("不支持的动作")
    task = by_id[task_id]
    old = state["tasks"][task_id]["status"]
    if action == "start":
        if old != "pending" or not _deps_done(task, state):
            raise ValueError("任务未就绪")
        if len(running) >= plan["max_parallel"]:
            raise ValueError("已达到最大并行数")
        if any(conflict(task, r) for r in running):
            raise ValueError("任务读写范围冲突")
        newstatus = "running"
    elif action == "finish":
        if old != "running":
            raise ValueError("只有运行中任务才能完成")
        if not isinstance(note, str) or not note.strip():
            raise ValueError("完成必须提供总结")
        if (
            not isinstance(evidence, list)
            or not evidence
            or any(not isinstance(x, str) or not x.strip() for x in evidence)
        ):
            raise ValueError("完成必须提供非空证据字符串列表")
        newstatus = "done"
    elif action == "block":
        if old != "running":
            raise ValueError("只有运行中任务才能阻塞")
        if not isinstance(note, str) or not note.strip():
            raise ValueError("阻塞必须提供原因")
        newstatus = "blocked"
    elif action == "retry":
        if old != "blocked":
            raise ValueError("只有阻塞任务才能重试")
        newstatus = "pending"
    else:
        if old != "done":
            raise ValueError("只有已完成任务才能重开")
        if not isinstance(note, str) or not note.strip():
            raise ValueError("重开必须提供原因")
        children = defaultdict(list)
        for tid, item in by_id.items():
            for dep in item.get("depends_on", ()):
                children[dep].append(tid)
        descendants = set()
        stack = [task_id]
        while stack:
            for child in children[stack.pop()]:
                if child not in descendants:
                    descendants.add(child)
                    stack.append(child)
        if any(state["tasks"][x]["status"] == "running" for x in descendants):
            raise ValueError("存在运行中的下游任务，不能重开")
        newstatus = "pending"
    out = json.loads(json.dumps(state, ensure_ascii=False))
    out["revision"] = state["revision"] + 1
    out["tasks"][task_id]["status"] = newstatus
    if action in {"finish", "block", "reopen"}:
        out["tasks"][task_id]["note"] = note
    if action == "finish":
        out["tasks"][task_id]["evidence"] = list(evidence)
    if action == "reopen":
        out["tasks"][task_id]["evidence"] = []
        for x in descendants:
            out["tasks"][x] = {"status": "pending", "note": "", "evidence": []}
    out["history"].append(
        {
            "at": datetime.now(timezone.utc).isoformat(),
            "task": task_id,
            "action": action,
            "note": note,
            "evidence": list(evidence) if action == "finish" else [],
            "reset": sorted(descendants) if action == "reopen" else [],
        }
    )
    return out


def load(path: Path, plan):
    if not path.exists():
        return initial(plan)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError("状态文件无效") from e
    _check(plan, state)
    return state


def save(path: Path, plan, state: dict, expected_revision: int) -> None:
    _check(plan, state)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Serialize the complete compare-and-swap, including across CLI processes.
    lock = path.with_name(path.name + ".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise ValueError(
            "状态正被写入，请刷新后重试。若进程已异常退出，请检查 .lock 文件"
        ) from exc
    try:
        os.close(fd)
        _save_locked(path, plan, state, expected_revision)
    finally:
        lock.unlink(missing_ok=True)


def _save_locked(path, plan, state, expected_revision):
    current = load(path, plan)["revision"]
    if current != expected_revision:
        raise ValueError("状态版本冲突")
    if state.get("revision") != expected_revision + 1:
        raise ValueError("新状态版本不正确")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
