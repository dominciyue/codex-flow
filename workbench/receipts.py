"""Bounded, local dispatch results for human review. Never advance workflow state."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from contextlib import ExitStack
from pathlib import Path

from . import bootstrap, core, dispatch, planner, storage

_VERSION = 1
_MAX_BYTES = 512 * 1024
_TRUNCATION = "\n[回答过长，已截断]"
_FIELDS = ("id", "status", "answer", "error", "seconds")
_SUMMARY_FIELDS = ("id", "status", "seconds")
_HEADER = {"version", "plan_fingerprint", "revision", "results"}
_CITATION = re.compile(
    r"""(?:^|[\s(`\[（【"'“‘，。；：、！？])([\w@+./-]{1,240}):([1-9][0-9]{0,7})"""
    r"""(?:-([1-9][0-9]{0,7}))?(?=$|[\s)`\]）】"'”’，。；：、！？,;!?]|\.(?:\s|$))"""
)


def references(task: dict, answer: str) -> list[str]:
    """Offer literal, in-scope citations for a human to check. Never open a path."""
    allowed = set(task["reads"])
    found = []
    for match in _CITATION.finditer(answer):
        name, first, last = match.groups()
        if name not in allowed or (last and int(last) < int(first)):
            continue
        ref = f"{name}:{first}" + (f"-{last}" if last else "")
        if ref not in found:
            found.append(ref)
            if len(found) == 6:
                break
    return found


def _results(
    items: list[dict], *, from_dispatch: bool = False, summary: bool = False
) -> list[dict]:
    if not isinstance(items, list) or not 1 <= len(items) <= 6:
        raise ValueError("A receipt must contain 1 to 6 results.")
    fields = _SUMMARY_FIELDS if summary else _FIELDS
    seen = set()
    rows = []
    for item in items:
        if not isinstance(item, dict) or (not from_dispatch and item.keys() != set(fields)):
            raise ValueError("Invalid receipt result fields.")
        tid, status, answer, error, seconds = (item.get(k) for k in _FIELDS)
        if not isinstance(tid, str) or not planner._ID.fullmatch(tid) or tid in seen:
            raise ValueError("Invalid or duplicate receipt task ID.")
        seen.add(tid)
        if not isinstance(status, str) or status not in ("ok", "error", "timeout"):
            raise ValueError("Only executed dispatch results can be saved or reviewed.")
        if type(seconds) not in (int, float) or not 0 <= seconds <= 86_400:
            raise ValueError("Invalid receipt answer, error or duration.")
        if summary:
            rows.append({key: item[key] for key in fields})
            continue
        if (
            not isinstance(answer, str)
            or len(answer) > dispatch._MAX_ANSWER + len(_TRUNCATION)
            or answer[dispatch._MAX_ANSWER :] not in ("", _TRUNCATION)
            or not isinstance(error, str)
            or len(error) > 1024
            or (status == "ok" and (not answer.strip() or error))
            or (status != "ok" and (answer or not error.strip()))
        ):
            raise ValueError("Invalid receipt answer, error or duration.")
        # JSON escape sequences can decode to unpaired surrogates.
        (answer + error).encode("utf-8")
        rows.append({key: item[key] for key in _FIELDS})
    return rows


def _check_header(data: dict, *, summary: bool = False) -> None:
    expected = _HEADER - {"plan_fingerprint"} if summary else _HEADER
    if (
        not isinstance(data, dict)
        or data.keys() != expected
        or type(data["version"]) is not int
        or data["version"] != _VERSION
        or type(data["revision"]) is not int
        or not 0 <= data["revision"] < 2**63
    ):
        raise ValueError("Invalid or unsupported dispatch receipt.")
    if not summary and (
        not isinstance(data["plan_fingerprint"], str)
        or not re.fullmatch("[0-9a-f]{64}", data["plan_fingerprint"])
    ):
        raise ValueError("Invalid or unsupported dispatch receipt.")


def _check_tasks(plan: dict, snapshot: dict, rows: list[dict], *, stale: bool) -> list[str]:
    # schedule validates the plan and snapshot, including the snapshot fingerprint.
    batch = core.schedule(plan, snapshot)["batch"]
    eligible = {t["id"] for t in plan["tasks"] if not t["writes"]}
    if not stale:
        eligible.intersection_update(batch)
    if len(rows) > plan["max_parallel"] or any(row["id"] not in eligible for row in rows):
        raise ValueError("Receipt task IDs must refer to eligible read-only tasks.")
    return batch


def fingerprint(receipt: dict) -> str:
    """Identify the complete validated receipt, independent of JSON layout and view fields."""
    payload = {k: receipt[k] for k in _HEADER}
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def recorded_tasks(receipt: dict, snapshot: dict, batch: list[str]) -> list[str]:
    """Allow only uninterrupted start/finish pairs produced by this exact set of answers."""
    candidates = {r["id"] for r in receipt["results"] if r["status"] == "ok"}
    count = snapshot["revision"] - receipt["revision"]
    if not 0 < count <= len(candidates) * 2 or count % 2:
        return []
    key = fingerprint(receipt)
    recorded = []
    events = snapshot["history"][-count:]
    for start, finish in zip(events[::2], events[1::2]):
        tid = finish["task"]
        if (
            start["action"] != "start"
            or finish["action"] != "finish"
            or start["task"] != tid
            or finish.get("receipt_fingerprint") != key
            or tid not in candidates
            or snapshot["tasks"][tid]["status"] != "done"
        ):
            return []
        candidates.remove(tid)
        recorded.append(tid)
    # A newly unlocked task can change scheduling priority or file conflicts.
    return recorded if candidates.issubset(batch) else []


def _destination(stack: ExitStack, path: Path) -> tuple[Path | str, int | None]:
    # Pin the parent chain using the same link protections as project initialization.
    path = path.absolute()
    planner._path(path.name, "receipt", "dispatch")
    parent = bootstrap._open_root(stack, path.parent)
    return (path if parent is None else path.name), parent


def check_destination(path: Path) -> None:
    """Catch invalid paths before dispatch. The actual write still uses exclusive creation."""
    planner._path(path.absolute().name, "receipt", "dispatch")
    storage.check_new(path, "Receipt already exists. Choose a new --save file.")


def save(path: Path, plan: dict, snapshot: dict, results: list[dict]) -> None:
    """Create a new receipt for a subset of the dispatch-time read-only batch."""
    rows = _results(results, from_dispatch=True)
    _check_tasks(plan, snapshot, rows, stale=False)
    data = {
        "version": _VERSION,
        "plan_fingerprint": snapshot["plan_fingerprint"],
        "revision": snapshot["revision"],
        "results": rows,
    }
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(payload) > _MAX_BYTES:
        raise ValueError("Dispatch receipt is too large.")
    planner._path(path.absolute().name, "receipt", "dispatch")
    storage.create_new(path, payload)


def _unique_object(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field in dispatch receipt.")
    return obj


def _read(path: Path) -> bytes:
    with ExitStack() as stack:
        name, parent = _destination(stack, path)
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or info.st_size > _MAX_BYTES
        ):
            raise ValueError("Expected a bounded regular receipt file without links.")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(name, flags, dir_fd=parent)
        stack.callback(os.close, fd)
        opened = os.fstat(fd)
        if not os.path.samestat(info, opened) or opened.st_nlink != 1:
            raise ValueError("Receipt file changed while opening.")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            return stream.read(_MAX_BYTES + 1)


def load_bytes(raw: bytes, plan: dict, snapshot: dict) -> dict:
    """Validate an in-memory receipt without resolving any paths from its contents."""
    if not isinstance(raw, bytes):
        raise ValueError("Invalid UTF-8 JSON dispatch receipt.")
    if len(raw) > _MAX_BYTES:
        raise ValueError("Dispatch receipt is too large.")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Invalid UTF-8 JSON dispatch receipt.") from exc
    _check_header(data)
    rows = _results(data["results"])
    if not isinstance(snapshot, dict) or data["plan_fingerprint"] != snapshot.get(
        "plan_fingerprint"
    ):
        raise ValueError("Receipt plan fingerprint mismatch.")
    stale = data["revision"] != snapshot.get("revision")
    batch = _check_tasks(plan, snapshot, rows, stale=stale)
    result = {**data, "stale": stale}
    if stale and (recorded := recorded_tasks(data, snapshot, batch)):
        result["recorded"] = recorded
    return result


def load(path: Path, plan: dict, snapshot: dict) -> dict:
    """Verify plan membership and report changes since dispatch without updating state."""
    return load_bytes(_read(path), plan, snapshot)


def answered(receipt: dict) -> set[str]:
    """Only the original receipt can continue its own uninterrupted review."""
    recorded = receipt.get("recorded", [])
    if receipt["stale"] and not recorded:
        raise ValueError("回执已过期，无法批量验收")
    return {row["id"] for row in receipt["results"] if row["status"] == "ok"} - set(recorded)


def check_records(receipt: dict, records: list[dict]) -> None:
    """Match a human selection against a freshly loaded receipt, before saving."""
    eligible = answered(receipt)
    if not isinstance(records, list) or not 1 <= len(records) <= len(eligible):
        raise ValueError("复核记录无效")
    for entry in records:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("id"), str)
            or entry["id"] not in eligible
        ):
            raise ValueError("复核记录无效")
        eligible.remove(entry["id"])


def select(
    receipt: dict, tasks: list[str] | tuple[str, ...] | None = None, *, summary: bool = False
) -> dict:
    """Filter a validated review in dispatch order, optionally omitting private fields."""
    if type(summary) is not bool:
        raise ValueError("Expected a boolean summary flag.")
    if not isinstance(receipt, dict) or type(receipt.get("stale")) is not bool:
        raise ValueError("Expected a loaded dispatch receipt.")
    abbreviated = "plan_fingerprint" not in receipt
    _check_header(
        {k: v for k, v in receipt.items() if k not in ("stale", "recorded")},
        summary=abbreviated,
    )
    rows = _results(receipt["results"], summary=abbreviated)
    recorded = receipt.get("recorded", [])
    if not isinstance(recorded, list) or not all(isinstance(tid, str) for tid in recorded):
        raise ValueError("Invalid recorded task IDs.")
    if len(set(recorded)) != len(recorded) or not set(recorded).issubset(
        row["id"] for row in rows if row["status"] == "ok"
    ):
        raise ValueError("Invalid recorded task IDs.")
    if tasks is not None:
        if not isinstance(tasks, (list, tuple)) or not all(isinstance(t, str) for t in tasks):
            raise ValueError("Expected a list of receipt task IDs.")
        wanted = set(tasks)
        if len(wanted) != len(tasks):
            raise ValueError("Duplicate task ID in receipt selection.")
        if not wanted.issubset(row["id"] for row in rows):
            raise ValueError("Unknown task ID in receipt selection.")
        if wanted:
            rows = [row for row in rows if row["id"] in wanted]
    view = {**receipt, "results": rows}
    if "recorded" in receipt:
        view["recorded"] = [r["id"] for r in rows if r["id"] in recorded]
    if summary or abbreviated:
        view.pop("plan_fingerprint", None)
        view["results"] = [{key: row[key] for key in _SUMMARY_FIELDS} for row in rows]
    return view


def render(receipt: dict, *, language: str = "en", summary: bool = False) -> str:
    """Format a full or abbreviated review, fencing all untrusted result text."""
    if language not in ("en", "zh"):
        raise ValueError("Expected language en or zh.")
    receipt = select(receipt, summary=summary)
    summary = "plan_fingerprint" not in receipt
    rows = receipt["results"]
    zh = language == "zh"
    title = "派发结果复核" if zh else "Dispatch review"
    if summary:
        title += "摘要" if zh else " summary"
    count = f"{len(rows)} tasks" if len(rows) > 1 else "1 task"
    lines = [
        f"# {title}",
        "",
        f"派发时的状态版本 {receipt['revision']} · {len(rows)} 项任务"
        if zh
        else f"Dispatch revision {receipt['revision']} · {count}",
        "",
    ]
    if not summary:
        label = "计划指纹" if zh else "Plan"
        lines.extend([f"{label} `{receipt['plan_fingerprint']}`", ""])
    if "recorded" in receipt:
        remaining = [
            r["id"] for r in rows if r["status"] == "ok" and r["id"] not in receipt["recorded"]
        ]
        if remaining:
            lines.extend(
                [
                    ("可用原回执继续复核 · " if zh else "Continue with this receipt · ")
                    + ", ".join(remaining),
                    "",
                ]
            )
    elif receipt["stale"]:
        warning = (
            "**已过期** — 派发后工作流进度已发生变化。"
            if zh
            else "**Stale** — workflow progress has changed since dispatch."
        )
        lines.extend([warning, ""])
    reminder = (
        "将任务标为完成前，请核实结论和证据。"
        if zh
        else "Verify the findings and evidence before marking any task complete."
    )
    lines.extend([reminder, ""])
    for row in rows:
        status = row["status"]
        if zh:
            status = {"ok": "已回答", "error": "错误", "timeout": "超时"}[status]
        if row["id"] in receipt.get("recorded", []):
            status = "已记录" if zh else "Recorded"
        unit = "秒" if zh else "s"
        lines.extend([f"## {row['id']} · {status} · {row['seconds']:.3f} {unit}", ""])
        if summary:
            continue
        text = row["answer"] or row["error"]
        text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", lambda m: ascii(m[0])[1:-1], text)
        longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
        fence = "`" * max(3, longest + 1)
        lines.extend([f"{fence}text", text, fence, ""])
    return "\n".join(lines)
