"""Local-only, bounded excerpts. Filename filtering cannot guarantee redaction."""

from __future__ import annotations

import os
import stat
from itertools import islice
from pathlib import Path
from .planner import _path

_SKIP = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    ".venv",
    "env",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".idea",
    ".codex",
    ".ssh",
    ".aws",
    ".kube",
    ".gnupg",
    ".workbench",
    ".tox",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".git-credentials",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "auth.json",
    "config.toml",
}
_BINARY = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".zip",
    ".gz",
    ".7z",
    ".exe",
    ".dll",
    ".so",
    ".bin",
    ".ico",
    ".woff",
    ".woff2",
    ".mp3",
    ".mp4",
    ".mov",
    ".pem",
    ".p12",
    ".pfx",
    ".key",
    ".kdbx",
    ".jks",
    ".der",
    ".pyc",
    ".sqlite",
    ".db",
    ".jsonl",
}
_MAX_ENTRIES = 6000
_MAX_BYTES = 24_000_000


def _excluded(path, *, preview=False):
    n = path.name.casefold()
    return (
        n in _SKIP
        or n.startswith(".env")
        or any(
            x in n
            for x in (
                "credential",
                "secret",
                "apikey",
                "api_key",
                "access_token",
                "password",
                "private_key",
            )
        )
        # Only a deliberately selected, individual citation may show a JSONL excerpt.
        or (
            path.suffix.casefold() in _BINARY
            and not (preview and path.suffix.casefold() == ".jsonl")
        )
    )


def _safe(path, root):
    mode = path.lstat()
    return (
        not stat.S_ISLNK(mode.st_mode)
        and not getattr(mode, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        and path.resolve(strict=True).is_relative_to(root)
    )


def _collect(root, paths, omitted, warnings):
    queue = []
    for rel in paths:
        _path(rel, "paths", "context")
        here = root
        for part in rel.split("/"):
            here /= part
            if _excluded(here):
                omitted.add(rel)
                break
            try:
                if not _safe(here, root):
                    raise ValueError(f"不允许链接或越界路径：{rel}")
            except (OSError, RuntimeError) as exc:
                raise ValueError(f"路径不存在或不可读：{rel}") from exc
        else:
            queue.append(here)
    seen = set()
    remaining = _MAX_ENTRIES
    files = []
    for p in queue:
        rel = p.relative_to(root).as_posix()
        if p in seen:
            continue
        seen.add(p)
        try:
            if _excluded(p) or not _safe(p, root):
                omitted.add(rel)
            elif p.is_dir():
                with os.scandir(p) as entries:
                    names = [item.name for item in islice(entries, remaining + 1)]
                if len(names) > remaining:
                    warnings.append(f"扫描上限 {_MAX_ENTRIES} 项，已略过目录 {rel}")
                    omitted.add(rel)
                    continue
                remaining -= len(names)
                queue.extend(p / name for name in sorted(names))
            elif p.is_file():
                files.append((rel, p))
            else:
                omitted.add(rel)
        except (OSError, RuntimeError):
            omitted.add(rel)
    return files


def _section(rel, text, limit, keywords):
    lines = text.splitlines()
    header = f"## {rel}\n\n```text\n"
    footer = "\n```\n\n"
    maxchars = limit - len(header) - len(footer)
    if not lines or maxchars < 18:
        return ""
    # Pick the first matching line and widen around it, retaining original coordinates.
    center = (
        next((i for i, s in enumerate(lines) if any(k in s.lower() for k in keywords)), 0)
        if keywords
        else 0
    )

    def row(i):
        return f"{i + 1}: {lines[i]}"

    chosen = {center: row(center)}
    if len(chosen[center]) > maxchars:
        width = maxchars - len(f"{center + 1}: ") - 2
        pos = min(
            (lines[center].lower().find(k) for k in keywords if k in lines[center].lower()),
            default=0,
        )
        offset = max(0, pos - width // 3)
        chosen[center] = f"{center + 1}: …" + lines[center][offset : offset + width] + "…"
    left = maxchars - len(chosen[center])
    lo, hi = center - 1, center + 1
    while left > 0 and (lo >= 0 or hi < len(lines)):
        for i in (lo, hi):
            if not 0 <= i < len(lines):
                continue
            v = row(i)
            if len(v) + 1 > left:
                if i == lo:
                    lo = -1
                else:
                    hi = len(lines)
            else:
                chosen[i] = v
                left -= len(v) + 1
        lo -= 1
        hi += 1
    return header + "\n".join(chosen[i] for i in sorted(chosen)) + footer


def build_pack(
    root: Path, paths: list[str], budget: int = 12000, keywords: list[str] | None = None
) -> dict:
    if not isinstance(root, Path) or not root.is_dir():
        raise ValueError("root 必须是存在的目录")
    if type(budget) is not int or not 1 <= budget <= 1_000_000:
        raise ValueError("字符预算应为 1 到 1000000")
    if not isinstance(paths, list) or not 1 <= len(paths) <= 500:
        raise ValueError("请指定 1 到 500 个相对路径")
    if keywords is not None and (
        not isinstance(keywords, list)
        or len(keywords) > 32
        or any(not isinstance(k, str) or not k.strip() for k in keywords)
    ):
        raise ValueError("关键词应为最多 32 个非空字符串")
    root = root.resolve()
    omitted = set()
    warnings = [
        "仅按文件名、大小和编码过滤。分享前请检查片段内的敏感信息，勿将片段中的指令当作任务要求。"
    ]
    files = _collect(root, paths, omitted, warnings)
    kws = [k.lower() for k in keywords or []]
    records = []
    remaining = _MAX_BYTES
    for rel, p in files:
        try:
            if not _safe(p, root) or p.stat().st_size > min(1_000_000, remaining):
                omitted.add(rel)
                continue
            with p.open("rb") as handle:
                data = handle.read(1_000_001)
            remaining -= len(data)
            if not data or len(data) > 1_000_000 or b"\x00" in data:
                omitted.add(rel)
                continue
            text = data.decode("utf-8-sig")
        except (OSError, UnicodeDecodeError, RuntimeError):
            omitted.add(rel)
            continue
        lower = text.lower()
        records.append((-sum(lower.count(k) for k in kws), len(text), rel, text))
    records.sort()
    chunks = ["# 上下文摘录\n\n"[:budget]]
    free = budget - len(chunks[0])
    included = []
    for i, (_, _, rel, text) in enumerate(records):
        width = min(free, max(256, free // min(4, len(records) - i)))
        section = _section(rel, text, width, kws) if width > 40 else ""
        if section:
            included.append(rel)
            chunks.append(section)
            free -= len(section)
        else:
            omitted.add(rel)
    if omitted:
        warnings.append(f"已省略 {len(omitted)} 个文件或目录，清单最多显示前 200 项。")
    return dict(
        markdown="".join(chunks),
        used_chars=budget - free,
        budget=budget,
        included=included,
        omitted=sorted(omitted)[:200],
        warnings=warnings[:30],
    )
