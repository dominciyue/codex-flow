"""Bounded, local dispatch results for human review. Never advance workflow state."""

from __future__ import annotations

import json
import os
import re
import secrets
import stat
from contextlib import ExitStack
from pathlib import Path

from . import bootstrap, core, dispatch, planner

_VERSION = 1
_MAX_BYTES = 512 * 1024
_TRUNCATION = "\n[回答过长，已截断]"
_FIELDS = ("id", "status", "answer", "error", "seconds")
_HEADER = {"version", "plan_fingerprint", "revision", "results"}


def _results(items: list[dict], *, from_dispatch: bool = False) -> list[dict]:
    if not isinstance(items, list) or not 1 <= len(items) <= 6:
        raise ValueError("A receipt must contain 1 to 6 results.")
    seen = set()
    rows = []
    for item in items:
        if not isinstance(item, dict) or (not from_dispatch and item.keys() != set(_FIELDS)):
            raise ValueError("Invalid receipt result fields.")
        tid, status, answer, error, seconds = (item.get(k) for k in _FIELDS)
        if not isinstance(tid, str) or not planner._ID.fullmatch(tid) or tid in seen:
            raise ValueError("Invalid or duplicate receipt task ID.")
        seen.add(tid)
        if not isinstance(status, str) or status not in ("ok", "error", "timeout"):
            raise ValueError("Only executed dispatch results can be saved or reviewed.")
        if (
            not isinstance(answer, str)
            or len(answer) > dispatch._MAX_ANSWER + len(_TRUNCATION)
            or answer[dispatch._MAX_ANSWER :] not in ("", _TRUNCATION)
            or not isinstance(error, str)
            or len(error) > 1024
            or (status == "ok" and (not answer.strip() or error))
            or (status != "ok" and (answer or not error.strip()))
            or type(seconds) not in (int, float)
            or not 0 <= seconds <= 86_400
        ):
            raise ValueError("Invalid receipt answer, error or duration.")
        # JSON escape sequences can decode to unpaired surrogates.
        (answer + error).encode("utf-8")
        rows.append({key: item[key] for key in _FIELDS})
    return rows


def _check_header(data: dict) -> None:
    if (
        not isinstance(data, dict)
        or data.keys() != _HEADER
        or type(data["version"]) is not int
        or data["version"] != _VERSION
        or type(data["revision"]) is not int
        or not 0 <= data["revision"] < 2**63
        or not isinstance(data["plan_fingerprint"], str)
        or not re.fullmatch("[0-9a-f]{64}", data["plan_fingerprint"])
    ):
        raise ValueError("Invalid or unsupported dispatch receipt.")


def _check_tasks(plan: dict, snapshot: dict, rows: list[dict], *, stale: bool) -> None:
    # schedule validates the plan and snapshot, including the snapshot fingerprint.
    batch = core.schedule(plan, snapshot)["batch"]
    eligible = {t["id"] for t in plan["tasks"] if not t["writes"]}
    if not stale:
        eligible.intersection_update(batch)
    if len(rows) > plan["max_parallel"] or any(row["id"] not in eligible for row in rows):
        raise ValueError("Receipt task IDs must refer to eligible read-only tasks.")


def _destination(stack: ExitStack, path: Path) -> tuple[Path | str, int | None]:
    # Pin the parent chain using the same link protections as project initialization.
    path = path.absolute()
    planner._path(path.name, "receipt", "dispatch")
    parent = bootstrap._open_root(stack, path.parent)
    return (path if parent is None else path.name), parent


def check_destination(path: Path) -> None:
    """Catch invalid paths before dispatch. The actual write still uses exclusive creation."""
    with ExitStack() as stack:
        name, parent = _destination(stack, path)
        try:
            os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise FileExistsError("Receipt already exists. Choose a new --save file.")


def _create(path: Path, payload: bytes) -> None:
    """Publish complete bytes without replacing an existing directory entry."""
    with ExitStack() as stack:
        name, parent = _destination(stack, path)
        staging = f".receipt-{secrets.token_hex(16)}.tmp"
        temporary = name.with_name(staging) if isinstance(name, Path) else staging
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(temporary, flags, 0o600, dir_fd=parent)
        try:
            try:
                with os.fdopen(fd, "wb", closefd=False) as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(fd)
            finally:
                os.close(fd)
            if os.name == "nt":
                # Windows rename fails if the destination already exists.
                os.rename(temporary, name)
                temporary = None
            else:
                # POSIX rename can overwrite. Link the finished inode exclusively.
                os.link(
                    temporary, name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False
                )
        finally:
            if temporary is not None:
                os.unlink(temporary, dir_fd=parent)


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
    _create(path, payload)


def _unique_object(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field in dispatch receipt.")
    return obj


def _read(path: Path) -> dict:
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
            raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError("Dispatch receipt is too large.")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Invalid UTF-8 JSON dispatch receipt.") from exc


def load(path: Path, plan: dict, snapshot: dict) -> dict:
    """Verify plan membership and report changes since dispatch without updating state."""
    data = _read(path)
    _check_header(data)
    rows = _results(data["results"])
    if not isinstance(snapshot, dict) or data["plan_fingerprint"] != snapshot.get(
        "plan_fingerprint"
    ):
        raise ValueError("Receipt plan fingerprint mismatch.")
    stale = data["revision"] != snapshot.get("revision")
    _check_tasks(plan, snapshot, rows, stale=stale)
    return {**data, "stale": stale}


def render(receipt: dict) -> str:
    """Format a loaded receipt as Markdown with untrusted text in literal blocks."""
    if not isinstance(receipt, dict) or type(receipt.get("stale")) is not bool:
        raise ValueError("Expected a loaded dispatch receipt.")
    _check_header({k: v for k, v in receipt.items() if k != "stale"})
    rows = _results(receipt["results"])
    count = f"{len(rows)} tasks" if len(rows) > 1 else "1 task"
    lines = [
        "# Dispatch review",
        "",
        f"Dispatch revision {receipt['revision']} · {count}",
        "",
        f"Plan `{receipt['plan_fingerprint']}`",
        "",
    ]
    if receipt["stale"]:
        lines.extend(["**Stale** — workflow progress has changed since dispatch.", ""])
    lines.extend(["Verify the findings and evidence before marking any task complete.", ""])
    for row in rows:
        text = row["answer"] or row["error"]
        text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", lambda m: ascii(m[0])[1:-1], text)
        longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
        fence = "`" * max(3, longest + 1)
        lines.extend(
            [
                f"## {row['id']} · {row['status']} · {row['seconds']:.3f} s",
                "",
                f"{fence}text",
                text,
                fence,
                "",
            ]
        )
    return "\n".join(lines)
