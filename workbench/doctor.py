"""Offline checks for an installation and a project's default workflow."""

from __future__ import annotations

import stat
from pathlib import Path

from . import core, dispatch, experiments, state


def _check(name: str, status: str, message: str, hint: str = "") -> dict:
    # Only fixed descriptions belong here. Paths, exception details and plan
    # fields can contain private data, even when a file fails validation.
    return {"id": name, "status": status, "message": message, "hint": hint}


def _present(path: Path, *, directory: bool = False) -> bool:
    """Distinguish an absent entry from a link, special file or unreadable entry."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Unexpected reparse point")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Expected a directory")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected a regular file without links")
    return True


def _assets() -> dict:
    base = core.BASE
    labs = ("coding", "memory", "planning", "retrieval")
    try:
        for path in (core.DEFAULT, core.DEMO_EN, base / "examples/review.en.json"):
            core.read_plan(path)
        for language in ("", "en"):
            for recipe in ("bugfix", "feature", "research", "review"):
                core.read_plan(base / "recipes" / language / f"{recipe}.json")
            guide = base / "library" / language
            for name in ("notes", *(f"labs/{topic}" for topic in labs)):
                notes = core.read_json(guide / f"{name}.json")
                if (
                    not isinstance(notes, list)
                    or not notes
                    or not all(isinstance(note, dict) and note.get("id") for note in notes)
                ):
                    raise ValueError("Invalid field guide")
        schema = core.read_json(base / "schema/plan.schema.json")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            raise ValueError("Invalid plan schema")
        experiments.compare(core.read_json(base / "experiments/example.json"))
        for name in (
            "web/index.html",
            "web/app.js",
            "web/style.css",
            "web/mobile.css",
            "web/start.css",
            "web/quick.js",
            "web/quick.css",
            "web/resume.js",
            "web/resume.css",
            "web/review.js",
            "web/review.css",
            "web/findings.js",
            "web/findings.css",
            "examples/receipt.json",
            "examples/receipt.en.json",
            "web/drafts.js",
            "web/plan-form.js",
            "web/plan-form.css",
            "web/logo.svg",
            "examples/usage-demo.jsonl",
            *(f"experiments/labs/{topic}.py" for topic in labs),
        ):
            path = base / name
            if not path.is_file() or not path.stat().st_size:
                raise ValueError("Missing resource")
    except (OSError, ValueError, RecursionError, OverflowError):
        return _check(
            "assets",
            "error",
            "Bundled resources are missing, unreadable or invalid.",
            "Reinstall the wheel or restore the complete source checkout.",
        )
    return _check(
        "assets", "ok", "Bundled dashboard, plans, guides and examples are available."
    )


def _project(root: Path, require_dispatch: bool) -> list[dict]:
    folder = root / ".workbench"
    plan_path = folder / "plan.json"
    state_path = plan_path.with_suffix(".state.json")
    try:
        has_folder = _present(folder, directory=True)
        if not has_folder or not _present(plan_path):
            status = "error" if require_dispatch else "warn"
            if has_folder and _present(state_path):
                message = "Saved state has no project plan."
                hint = "Back up the saved state and restore its matching plan."
            else:
                message = "No project plan found."
                hint = (
                    "Run codex-flow init --preview, then codex-flow init in the project root."
                )
            return [_check("plan", status, message, hint)]
        plan = core.read_plan(plan_path)
    except (OSError, ValueError, RecursionError):
        return [
            _check(
                "plan",
                "error",
                "The project plan is unreadable, linked or invalid.",
                "Check .workbench/plan.json and its permissions, then run codex-flow check.",
            )
        ]

    checks = [_check("plan", "ok", "The project plan is valid.")]
    try:
        saved = _present(state_path)
        snapshot = state.load(state_path, plan) if saved else state.initial(plan)
    except (OSError, ValueError, RecursionError):
        checks.append(
            _check(
                "state",
                "error",
                "Saved state is unreadable, invalid or belongs to another plan.",
                "Back up .workbench/plan.state.json and restore a matching plan and state pair.",
            )
        )
        return checks
    checks.append(
        _check(
            "state",
            "ok",
            "Saved state matches the plan."
            if saved
            else "No saved state yet. Tasks start pending.",
        )
    )
    if require_dispatch:
        batch = core.schedule(plan, snapshot)["batch"]
        if any(not core.get_task(plan, task_id)["writes"] for task_id in batch):
            checks.append(_check("batch", "ok", "The next batch includes a read-only task."))
        else:
            checks.append(
                _check(
                    "batch",
                    "error",
                    "No read-only task is eligible in the next batch.",
                    "Run codex-flow brief --batch to review write tasks for manual assignment."
                    if batch
                    else "Run codex-flow next to check progress and blockers.",
                )
            )
    return checks


def has_git_marker(root: Path) -> bool:
    # Inspect the marker locally. Never run a project-supplied executable or
    # follow a worktree's gitdir pointer to an arbitrary external location.
    marker = root / ".git"
    try:
        if stat.S_ISDIR(marker.lstat().st_mode):
            head = marker / "HEAD"
            return (
                _present(marker, directory=True) and _present(head) and head.stat().st_size > 0
            )
        if _present(marker):
            with marker.open("rb") as stream:
                return stream.read(8) == b"gitdir: " and bool(stream.read(1).strip())
    except (OSError, ValueError):
        pass
    return False


def _git(root: Path, missing: str) -> dict:
    if has_git_marker(root):
        return _check("git", "ok", "Found a Git root marker.")
    return _check(
        "git",
        missing,
        "No usable Git root marker found.",
        "For dispatch, set --root to the top of a trusted Git working tree.",
    )


def _codex(root: Path, missing: str) -> dict:
    try:
        dispatch._codex_executable(root)
    except NotImplementedError:
        return _check(
            "codex",
            missing,
            "Dispatch is unavailable on this platform.",
            "Use offline features here or run dispatch on Windows or POSIX.",
        )
    except (OSError, ValueError, RuntimeError):
        return _check(
            "codex",
            missing,
            "No suitable Codex executable found.",
            "For dispatch, add the absolute directory containing codex (POSIX) "
            "or native codex.exe (Windows) to PATH.",
        )
    return _check("codex", "ok", "Found a Codex executable. Sign-in and version are unchecked.")


def diagnose(root: Path, *, require_dispatch: bool = False) -> dict:
    """Check default project files and local dispatch prerequisites without launching tools."""
    checks = [_assets()]
    try:
        root = Path(root).resolve(strict=True)
        if not root.is_dir():
            raise NotADirectoryError
    except (OSError, ValueError, RuntimeError):
        checks.append(
            _check(
                "root",
                "error",
                "The project directory is missing or inaccessible.",
                "Set --root to an existing project directory you can read.",
            )
        )
    else:
        checks.append(_check("root", "ok", "The project directory exists."))
        checks.extend(_project(root, require_dispatch))
        missing = "error" if require_dispatch else "warn"
        checks.extend((_git(root, missing), _codex(root, missing)))
    return {"ok": all(row["status"] != "error" for row in checks), "checks": checks}


def render(result: dict) -> str:
    """Format a diagnostic report without repeating any checks."""
    lines = ["Codex Flow doctor"]
    for row in result["checks"]:
        lines.append(f"[{row['status'].upper()}] {row['id']}  {row['message']}")
        if row["hint"]:
            lines.append(f"    {row['hint']}")
    lines.append("No errors found." if result["ok"] else "Some checks failed.")
    return "\n".join(lines)
