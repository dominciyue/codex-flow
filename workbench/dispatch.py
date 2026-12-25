"""Small, read-only batch runner for independent local ``codex exec`` prompts."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_MAX_ANSWER = 12_000
EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
_MODEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]*")


def _codex_executable(root: Path | None = None) -> str:
    """Search absolute PATH entries without Windows cwd or PATHEXT expansion."""
    name = {"nt": "codex.exe", "posix": "codex"}.get(os.name)
    if name is None:
        raise NotImplementedError("unsupported platform")
    excluded = {Path.cwd().resolve(), root}
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if os.name == "nt" and entry.startswith('"') and entry.endswith('"'):
            entry = entry[1:-1]
        directory = Path(entry)
        if not directory.is_absolute():
            continue
        try:
            directory = directory.resolve()
            if directory in excluded:
                continue
            candidate = (directory / name).resolve()
            if candidate.parent in excluded or not candidate.is_file():
                continue
            # A batch file can invoke cmd.exe even with shell=False.
            if os.name == "nt" and candidate.suffix.lower() != ".exe":
                continue
            if os.access(candidate, os.X_OK):
                return str(candidate)
        except (OSError, RuntimeError):
            continue  # Unreadable directory or symlink loop.
    raise FileNotFoundError("codex executable not found")


def _command(root: Path, output: Path, options: list[str], executable="codex") -> list[str]:
    return [
        executable,
        "exec",
        "-C",
        str(root),
        "--sandbox",
        "read-only",
        "--no-subagents",
        "--ephemeral",
        "--no-read-memories",
        *options,
        "--color",
        "never",
        "-o",
        str(output),
        "-",
    ]


def _result(task_id, status, command, *, answer="", error="", started=None):
    return {
        "id": task_id,
        "status": status,
        "command": command,
        "answer": answer,
        "error": error,
        "seconds": round(time.monotonic() - started, 3) if started is not None else 0.0,
    }


def _one(
    root: Path, task_id: str, prompt: str, timeout: int, executable: str, options: list[str]
) -> dict:
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="codex-dispatch-") as temp:
        output = Path(temp) / "answer.txt"
        command = _command(root, output, options, executable)

        def failure(message, status="error"):
            return _result(task_id, status, command, error=message, started=started)

        try:
            data = prompt.encode("utf-8")
            proc = subprocess.Popen(
                command,
                cwd=str(root),
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
            )
        except (OSError, ValueError):
            return failure("unable to start codex exec")
        try:
            proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            return failure("codex exec timed out", "timeout")
        if proc.returncode != 0:
            return failure("codex exec failed")
        try:
            with output.open(encoding="utf-8", errors="replace") as fh:
                answer = fh.read(_MAX_ANSWER + 1)
        except OSError:
            return failure("未收到最终回答")
        if not answer.strip():
            return failure("未收到最终回答")
        if len(answer) > _MAX_ANSWER:
            answer = answer[:_MAX_ANSWER] + "\n[回答过长，已截断]"
        return _result(task_id, "ok", command, answer=answer, started=started)


def run_batch(
    root: Path,
    briefs: dict[str, str],
    *,
    execute: bool = False,
    timeout: int = 480,
    effort: str | None = None,
    model: str | None = None,
    speed: str | None = None,
) -> list[dict]:
    """Preview or run 1--6 independent, read-only Codex tasks in input order."""
    root = Path(root).resolve()
    if not isinstance(execute, bool):
        raise ValueError("execute must be a boolean")
    if effort is not None and effort not in EFFORTS:
        raise ValueError("不支持的推理强度")
    if model is not None and (not isinstance(model, str) or not _MODEL_RE.fullmatch(model)):
        raise ValueError("model must be a safe model name")
    if speed not in (None, "fast"):
        raise ValueError("speed must be 'fast' or None")
    if not root.is_dir():
        raise ValueError("root must be an existing directory")
    if not 1 <= len(briefs) <= 6:
        raise ValueError("briefs must contain 1 to 6 tasks")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 600:
        raise ValueError("timeout must be an integer from 1 to 600 seconds")
    if any(
        not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
        for k, v in briefs.items()
    ):
        raise ValueError("task ids and prompts must be non-empty strings")
    options = []
    if effort is not None:
        options.extend(["--effort", effort])
    if model is not None:
        options.extend(["--model", model])
    if speed is not None:
        options.extend(["--service-tier", speed])

    items = list(briefs.items())
    if not execute:
        return [
            _result(task_id, "preview", _command(root, Path("answer.txt"), options))
            for task_id, _ in items
        ]
    try:
        executable = _codex_executable(root)
    except NotImplementedError:
        return [_result(k, "error", [], error="unsupported platform") for k, _ in items]
    except OSError:
        return [_result(k, "error", [], error="codex executable not found") for k, _ in items]

    results = {}
    with ThreadPoolExecutor(
        max_workers=len(items), thread_name_prefix="codex-dispatch"
    ) as pool:
        futures = {
            pool.submit(_one, root, task_id, prompt, timeout, executable, options): task_id
            for task_id, prompt in items
        }
        for future in as_completed(futures):
            task_id = futures[future]
            try:
                results[task_id] = future.result()
            except Exception:
                results[task_id] = _result(task_id, "error", [], error="task runner failed")
    return [results[task_id] for task_id, _ in items]
