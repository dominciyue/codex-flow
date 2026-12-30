"""Non-destructive inspection of git changes and their planned ownership."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any


def _owners(path: str, rules: list[tuple[str, str]]) -> list[str]:
    p = path.casefold()
    out = []
    for task, rule in rules:
        r = rule.rstrip("/").casefold()
        if (p == r or p.startswith(r + "/")) and task not in out:
            out.append(task)
    return out


def _git_root(root: Path, trust_root: bool) -> tuple[Path, list[str]]:
    root = Path(root).resolve()
    git = ["git", "--no-optional-locks"]
    if trust_root:
        git.extend(["-c", f"safe.directory={root.as_posix()}"])
    try:
        probe = subprocess.run(
            git + ["rev-parse", "--show-toplevel"],
            cwd=root,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        if b"dubious ownership" in (getattr(exc, "stderr", b"") or b""):
            raise ValueError(
                "Git 无法核实仓库所有权。请核对目录所有权和 Git 信任设置。"
            ) from exc
        raise ValueError("指定目录不是 Git 仓库") from exc
    if Path(probe.stdout.decode().rstrip("\r\n")).resolve() != root:
        raise ValueError("只允许检查仓库根目录")
    return root, git


def worktree_paths(root: Path) -> set[str]:
    """Get current changed names without consulting a plan or overriding Git trust."""
    root, git = _git_root(root, False)
    try:
        entries = _worktree_entries(root, git + ["-c", "core.fsmonitor=false"])
    except subprocess.CalledProcessError as exc:
        raise ValueError("无法读取 Git 改动。请在项目根目录检查 git status。") from exc
    return {path for path, _ in entries if not path.casefold().startswith(".workbench/")}


def inspect_changes(
    root: Path,
    plan: dict,
    task_ids: list[str] | None = None,
    *,
    trust_root=False,
    base: str | None = None,
    head: str | None = None,
) -> dict:
    """Inspect the worktree or compare two commits against literal plan path prefixes."""
    if head is not None and base is None:
        raise ValueError("--head requires --base")
    root, git = _git_root(root, trust_root)

    tasks = plan.get("tasks") if isinstance(plan, dict) else None
    if not isinstance(tasks, list):
        raise ValueError("plan.tasks 必须是列表")
    by_id: dict[str, dict[str, Any]] = {}
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get("id"), str):
            raise ValueError("任务必须包含字符串 id")
        if task["id"] in by_id or not isinstance(task.get("writes"), list):
            raise ValueError("任务 id 重复或 writes 不是列表")
        by_id[task["id"]] = task
    if task_ids is not None:
        if not task_ids or any(x not in by_id for x in task_ids):
            raise ValueError("task_ids 不能为空且必须全部已知")
        selected = set(task_ids)
    else:
        selected = set(by_id)
    rules = [
        (tid, w)
        for tid, t in by_id.items()
        if tid in selected
        for w in t["writes"]
        if isinstance(w, str)
    ]

    if base is None:
        entries = _worktree_entries(root, git)
        warnings = ["结果是当前工作树快照，不对用户既有改动归责或清理"]
    else:
        entries = _committed_entries(root, git, base, "HEAD" if head is None else head)
        warnings = ["Only committed snapshots were compared. Local edits are excluded."]

    files, outside, ambiguous = [], [], []
    for path, status in entries:
        own = _owners(path, rules)
        files.append({"path": path, "status": status, "owners": own})
        if not own:
            outside.append(path)
        elif len(own) > 1:
            ambiguous.append(path)
    return {
        "files": files,
        "outside": outside,
        "ambiguous": ambiguous,
        "warnings": warnings,
    }


def _worktree_entries(root: Path, git: list[str]) -> list[tuple[str, str]]:
    result = subprocess.run(
        git + ["-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "-uall"],
        cwd=root,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    parts = result.stdout.split(b"\0")
    entries: list[tuple[str, str]] = []
    i = 0
    while i < len(parts) - 1:
        rec = parts[i]
        i += 1
        if len(rec) < 4:
            continue
        xy, raw = rec[:2].decode("ascii", "replace"), rec[3:]
        code = xy
        status = (
            "conflicted"
            if code in {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
            else "untracked"
            if code == "??"
            else "renamed"
            if "R" in code or "C" in code
            else "deleted"
            if "D" in code
            else "added"
            if "A" in code
            else "conflicted"
            if code[0] == code[1] == "U" or "U" in code
            else "modified"
        )
        path = raw.decode("utf-8", "surrogateescape")
        if "R" in code or "C" in code:
            if i < len(parts):
                old = path
                path = parts[i].decode("utf-8", "surrogateescape")
                i += 1
                entries.extend([(old, status), (path, status)])
                continue
        entries.append((path, status))

    return entries


def _committed_entries(
    root: Path, git: list[str], base: str, head: str
) -> list[tuple[str, str]]:
    def run(*args: str) -> bytes:
        return subprocess.run(
            [*git, *args],
            cwd=root,
            # Avoid populating a partial clone as a side effect of inspection.
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
            check=True,
            capture_output=True,
        ).stdout

    def resolve(ref: str, option: str) -> str:
        error = f"Invalid {option}. Use a Git ref or SHA resolving to a local commit."
        if not isinstance(ref, str) or not ref or ref.startswith("-") or "\0" in ref:
            raise ValueError(error)
        try:
            # Reject revision expressions, including ranges, reflogs and tree paths.
            run("check-ref-format", "--allow-onelevel", ref)
            oid = run("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
        except subprocess.CalledProcessError as exc:
            raise ValueError(error) from exc
        return oid.strip().decode("ascii")

    base_oid = resolve(base, "--base")
    head_oid = resolve(head, "--head")
    data = run(
        "diff-tree",
        "-r",
        "--no-commit-id",
        "--name-status",
        "-z",
        "--find-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--ignore-submodules=none",
        base_oid,
        head_oid,
        "--",
    )
    # Unlike porcelain status, each status and each path is a separate NUL field.
    statuses = {b"A": "added", b"D": "deleted", b"R": "renamed", b"C": "renamed"}
    fields = iter(data.split(b"\0")[:-1])
    entries: list[tuple[str, str]] = []
    for change in fields:
        status = statuses.get(change[:1], "modified")
        for _ in range(2 if status == "renamed" else 1):
            path = next(fields).decode("utf-8", "surrogateescape")
            entries.append((path, status))
    return entries
