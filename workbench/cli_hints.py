"""Render follow-up commands for the same working directory and project."""

from __future__ import annotations

import os
from pathlib import Path
import re
import shlex


def _argument(path: Path, *, windows: bool = os.name == "nt") -> str | None:
    value = path.as_posix()
    if not value.isprintable():
        return None
    if value.startswith("-"):
        value = "./" + value
    if not windows:
        return shlex.quote(value)
    # Keep examples usable in both PowerShell and cmd. Omit a command entirely
    # if expansion or quoting could change the argument in either shell.
    if re.fullmatch(r"[\w./:-]+", value):
        return value
    if re.fullmatch(r"[\w./: @+(),='-]+", value):
        return f'"{value}"'
    return None


def command(action: str, *, root: Path, plan=None, state=None, language=None) -> str | None:
    """Only fixed flags and validated IDs belong in action. Quote paths separately."""
    parts = ["codex-flow", action]
    project = root if root.absolute() != Path.cwd() else None
    for flag, path in (("--root", project), ("--plan", plan), ("--state", state)):
        if path is not None:
            argument = _argument(path)
            if argument is None:
                return None
            parts.extend([flag, argument])
    if language:
        parts.extend(["--lang", language])
    return " ".join(parts)
