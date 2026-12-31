"""Pure local workflow state machine with optimistic, atomic persistence."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tempfile
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

from . import findings
from .planner import conflict

_STATUSES = {"pending", "running", "blocked", "done"}
_ACTIONS = {
    "start": ("pending", "running"),
    "finish": ("running", "done"),
    "block": ("running", "blocked"),
    "retry": ("blocked", "pending"),
    "reopen": ("done", "pending"),
}
_SURROGATE = re.compile(r"[\ud800-\udfff]")
_RECEIPT_ID = re.compile(r"[0-9a-f]{64}")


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


def _children(by_id):
    children = defaultdict(list)
    for tid, item in by_id.items():
        for dep in item.get("depends_on", ()):
            children[dep].append(tid)
    return children


def _descendants(children, task_id):
    descendants = set()
    stack = [task_id]
    while stack:
        for child in children.get(stack.pop(), ()):
            if child != task_id and child not in descendants:
                descendants.add(child)
                stack.append(child)
    return descendants


def _text(value):
    # JSON escapes can decode to lone surrogates that cannot be sent as UTF-8.
    return isinstance(value, str) and not _SURROGATE.search(value)


def _strings(values):
    return isinstance(values, list) and all(_text(x) and x.strip() for x in values)


def _check_history(history, by_id, tasks):
    # Track only what the log establishes. Some snapshots have an existing baseline,
    # and older events may omit evidence and reset.
    children = None
    downstream = {}
    recorded = {}
    ledger = findings.Ledger()
    for rev, event in enumerate(history, 1):
        if not isinstance(event, dict) or not all(
            _text(event.get(k)) for k in ("task", "action", "at", "note")
        ):
            raise ValueError("事件记录无效")
        tid, action = event["task"], event["action"]
        if action in findings.ACTIONS:
            if tid not in by_id or not event["at"].strip():
                raise ValueError("事件记录无效")
            ledger.apply(rev, event)
            continue
        if "receipt_fingerprint" in event and (
            action != "finish"
            or not isinstance(event["receipt_fingerprint"], str)
            or not _RECEIPT_ID.fullmatch(event["receipt_fingerprint"])
        ):
            raise ValueError("事件记录无效")
        if (
            tid not in by_id
            or action not in _ACTIONS
            or not event["at"].strip()
            or (action in {"finish", "block", "reopen"} and not event["note"].strip())
        ):
            raise ValueError("事件记录无效")
        if "evidence" in event:
            evidence = event["evidence"]
            if not _strings(evidence) or bool(evidence) != (action == "finish"):
                raise ValueError("事件记录无效")
        reset = event.get("reset", [])
        if not _strings(reset) or (reset and action != "reopen"):
            raise ValueError("事件记录无效")
        if action == "reopen":
            if children is None:
                children = _children(by_id)
            if tid not in downstream:
                downstream[tid] = _descendants(children, tid)
            expected = downstream[tid]
            if "reset" not in event and any(child in ledger.by_task for child in expected):
                raise ValueError("事件记录无效")
            if "reset" in event and (len(reset) != len(expected) or set(reset) != expected):
                raise ValueError("事件记录无效")
            for child in expected:
                recorded[child] = ("pending", "", [])
                ledger.reset(child)
        ledger.apply(rev, event)
        old, new = _ACTIONS[action]
        previous = recorded.get(tid)
        if previous and previous[0] != old:
            raise ValueError("事件记录无效")
        note = event["note"]
        if action in ("start", "retry"):
            note = previous[1] if previous else None
        recorded[tid] = (new, note, event.get("evidence") if action == "finish" else [])

    for tid, (status, note, evidence) in recorded.items():
        current = tasks[tid]
        if (
            current["status"] != status
            or (note is not None and current["note"] != note)
            or (evidence is not None and current["evidence"] != evidence)
        ):
            raise ValueError("事件记录无效：当前任务与历史记录不一致")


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
    for task in state["tasks"].values():
        if (
            not isinstance(task, dict)
            or not isinstance(task.get("status"), str)
            or task["status"] not in _STATUSES
            or not _text(task.get("note"))
            or not _strings(task.get("evidence"))
            or (task["status"] == "done" and not (task["note"].strip() and task["evidence"]))
        ):
            raise ValueError("任务状态或证据无效")
    if state.get("plan_fingerprint") != _fingerprint(plan):
        raise ValueError("计划指纹不匹配")
    if state["tasks"].keys() != by_id.keys():
        raise ValueError("状态任务与计划不匹配")
    _check_history(state["history"], by_id, state["tasks"])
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


def _check_start(task, snapshot, running, limit):
    if snapshot["tasks"][task["id"]]["status"] != "pending" or not _deps_done(task, snapshot):
        raise ValueError("任务未就绪")
    if len(running) >= limit:
        raise ValueError("已达到最大并行数")
    if any(conflict(task, r) for r in running):
        raise ValueError("任务读写范围冲突")


def _check_findings(note, evidence):
    if not _text(note) or not note.strip():
        raise ValueError("完成必须提供总结")
    if not evidence or not _strings(evidence):
        raise ValueError("完成必须提供非空证据字符串列表")


def transition(plan, state, task_id, action, note="", evidence=None):
    by_id, running = _check(plan, state)
    if not all(_text(x) for x in (task_id, action, note)):
        raise ValueError("任务、动作和说明应为文字")
    if task_id not in state["tasks"]:
        raise ValueError("任务不存在")
    if action not in _ACTIONS:
        raise ValueError("不支持的动作")
    task = by_id[task_id]
    old = state["tasks"][task_id]["status"]
    descendants = ()
    if action == "start":
        _check_start(task, state, running, plan["max_parallel"])
    elif action == "finish":
        if old != "running":
            raise ValueError("只有运行中任务才能完成")
        _check_findings(note, evidence)
    elif action == "block":
        if old != "running":
            raise ValueError("只有运行中任务才能阻塞")
        if not isinstance(note, str) or not note.strip():
            raise ValueError("阻塞必须提供原因")
    elif action == "retry":
        if old != "blocked":
            raise ValueError("只有阻塞任务才能重试")
    else:
        if old != "done":
            raise ValueError("只有已完成任务才能重开")
        if not isinstance(note, str) or not note.strip():
            raise ValueError("重开必须提供原因")
        descendants = _descendants(_children(by_id), task_id)
        if any(state["tasks"][x]["status"] == "running" for x in descendants):
            raise ValueError("存在运行中的下游任务，不能重开")
    out = json.loads(json.dumps(state, ensure_ascii=False))
    _record(out, task_id, action, note, evidence, descendants)
    return out


def _record(out, task_id, action, note="", evidence=None, descendants=()):
    """Apply one validated event to a private copy."""
    out["revision"] += 1
    out["tasks"][task_id]["status"] = _ACTIONS[action][1]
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


def _unique_object(pairs):
    # A hand-merged file can otherwise silently lose one history or task entry.
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("状态文件无效")
    return result


def _finite_number(raw):
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError("状态文件无效")
    return value


def load(path: Path, plan):
    try:
        state = json.loads(
            path.read_text(encoding="utf-8-sig"),
            object_pairs_hook=_unique_object,
            parse_constant=_finite_number,
            parse_float=_finite_number,
        )
    except FileNotFoundError as e:
        # A dangling link or a file that appeared after the failed read must
        # not be treated as an empty workflow and replaced on the next save.
        try:
            path.lstat()
        except FileNotFoundError:
            return initial(plan)
        raise ValueError("状态文件无效") from e
    except (OSError, ValueError, RecursionError) as e:
        raise ValueError("状态文件无效") from e
    _check(plan, state)
    return state


def save(path: Path, plan, state: dict, expected_revision: int) -> None:
    if type(expected_revision) is not int or expected_revision < 0:
        raise ValueError("状态版本或事件记录无效")
    _check(plan, state)
    with _write_lock(path):
        current = load(path, plan)
        if current["revision"] != expected_revision:
            raise ValueError("状态版本冲突")
        if state.get("revision") != expected_revision + 1:
            raise ValueError("新状态版本不正确")
        if state["history"][:-1] != current["history"]:
            raise ValueError("状态版本冲突")
        _write_snapshot(path, state)


def propose_reviews(
    plan,
    snapshot: dict,
    records: list[dict],
    *,
    receipt_fingerprint: str | None = None,
    decisions: list[dict] | None = None,
) -> dict:
    """Build the exact event sequence for preview or save, without writing anything."""
    if not isinstance(records, list) or not 1 <= len(records) <= 6:
        raise ValueError("复核记录无效")
    if receipt_fingerprint is not None and (
        not isinstance(receipt_fingerprint, str)
        or not _RECEIPT_ID.fullmatch(receipt_fingerprint)
    ):
        raise ValueError("复核记录无效")
    tasks, running = _check(plan, snapshot)
    seen = set()
    # A completed review must not free a slot or unlock a dependency for this batch.
    for item in records:
        if (
            not isinstance(item, dict)
            or item.keys() - {"finding"} != {"id", "note", "evidence"}
            or not _text(item["id"])
            or item["id"] not in tasks
            or item["id"] in seen
            or tasks[item["id"]].get("writes")
        ):
            raise ValueError("复核记录无效")
        tid = item["id"]
        _check_start(tasks[tid], snapshot, running, plan["max_parallel"])
        _check_findings(item["note"], item["evidence"])
        seen.add(tid)
        running.append(tasks[tid])

    updated = json.loads(json.dumps(snapshot, ensure_ascii=False))
    for item in records:
        _record(updated, item["id"], "start")
        _record(updated, item["id"], "finish", item["note"], item["evidence"])
        if receipt_fingerprint is not None:
            updated["history"][-1]["receipt_fingerprint"] = receipt_fingerprint
    # Bind each optional assessment to its own new completion. Keep the start /
    # finish pairs together so partial receipts resume exactly as before.
    for item in records:
        if "finding" not in item:
            continue
        assessment = item["finding"]
        if not isinstance(assessment, dict) or assessment.keys() != {
            "title",
            "impact",
            "signal",
            "citation",
        }:
            raise ValueError("复核记录无效")
        updated = findings.append(updated, "finding", dict(assessment, task=item["id"]))
    if any("finding" in item for item in records):
        _check(plan, updated)
    if decisions is not None and (
        not isinstance(decisions, list) or len(decisions) > len(records)
    ):
        raise ValueError("请为本次复核涉及的每个问题至多提交一个决定")
    if decisions:
        # Only the merged issue has a stable ID. A new source retires a prior
        # decision, so append explicit replacements after ALL assessments.
        available = {row["id"] for row in findings.changes(snapshot, updated)}
        for decision in decisions:
            fid = decision.get("finding") if isinstance(decision, dict) else None
            if not isinstance(fid, str) or fid not in available:
                raise ValueError("请为本次复核涉及的每个问题至多提交一个决定")
            available.remove(fid)
            updated = findings.append(updated, "decide", decision)
        _check(plan, updated)
    return updated


def save_reviews(
    path: Path,
    plan,
    snapshot: dict,
    records: list[dict],
    *,
    receipt_fingerprint: str | None = None,
    decisions: list[dict] | None = None,
) -> dict:
    """Publish reviews, assessments and explicit human decisions in one write."""
    updated = propose_reviews(
        plan, snapshot, records, receipt_fingerprint=receipt_fingerprint, decisions=decisions
    )
    # No intermediate revision can escape, even if another process updated a
    # different task while the reviewer was checking the last entry.
    with _write_lock(path):
        if load(path, plan) != snapshot:
            raise ValueError("状态版本冲突")
        _write_snapshot(path, updated)
    return updated


@contextmanager
def _write_lock(path):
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
        yield
    finally:
        lock.unlink(missing_ok=True)


def _write_snapshot(path, state):
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, allow_nan=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
