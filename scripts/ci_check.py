"""Read-only GitHub Action entry point. Never evaluate code from the checked-out project."""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workbench import changes, planner  # noqa: E402


def read_plan(root, name):
    relative = Path(name)
    if not name or relative.anchor or ".." in relative.parts:
        raise ValueError("Expected a workspace-relative plan")
    path = root
    for part in relative.parts:
        path /= part
        info = path.lstat()
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("Plan paths must not contain links")
    if not path.is_file() or not path.resolve().is_relative_to(root):
        raise ValueError("Expected a regular file inside the workspace")
    with path.open("rb") as plan_file:
        data = plan_file.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError("Plan exceeds the action's size limit")
    plan = json.loads(data.decode("utf-8-sig"))
    tasks = plan.get("tasks") if isinstance(plan, dict) else None
    if not isinstance(tasks, list) or len(tasks) > 200:
        raise ValueError("Expected up to 200 tasks")
    return plan


def main():
    if sys.version_info < (3, 11):
        print("Codex Flow needs Python 3.11 or later.", file=sys.stderr)
        return 2
    root = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    base = os.environ.get("FLOW_BASE") or None
    head = os.environ.get("FLOW_HEAD") or None
    strict = os.environ.get("FLOW_STRICT", "false").lower()
    if strict not in {"true", "false"} or ((head or strict == "true") and not base):
        print(
            "Set strict to true or false. Both strict mode and head require base.",
            file=sys.stderr,
        )
        return 2
    try:
        plan = read_plan(root, os.environ["FLOW_PLAN"])
        analysis = planner.analyze(plan)
    except (OSError, ValueError, RecursionError, OverflowError):
        # Avoid forwarding task text, paths or workflow command syntax to runner logs.
        print(
            "Could not validate the plan. Check its path and size, then run codex-flow check --plan locally.",
            file=sys.stderr,
        )
        return 2
    counts = {
        "tasks": len(plan["tasks"]),
        "waves": len(analysis["waves"]),
        "conflicts": len(analysis["conflicts"]),
        "outside": 0,
        "ambiguous": 0,
    }
    if base:
        try:
            diff = changes.inspect_changes(root, plan, base=base, head=head)
        except (OSError, ValueError, subprocess.SubprocessError):
            print(
                "Cannot compare commits. Check the selected refs, Git root and checkout depth.",
                file=sys.stderr,
            )
            return 2
        counts.update(outside=len(diff["outside"]), ambiguous=len(diff["ambiguous"]))
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
        for key, value in counts.items():
            print(f"{key}={value}", file=out)
    summary = [
        "## Codex Flow",
        "",
        f"{counts['tasks']} tasks in {counts['waves']} waves. {counts['conflicts']} overlapping task pairs.",
    ]
    if base:
        summary.extend(
            [
                "",
                f"{counts['outside']} changed paths without an owner. {counts['ambiguous']} with multiple owners.",
            ]
        )
    failed = strict == "true" and bool(counts["outside"] or counts["ambiguous"])
    if failed:
        summary.extend(
            ["", "Scope check failed. Inspect the same refs locally with `codex-flow changes`."]
        )
    report = "\n".join(summary)
    print(report)
    if destination := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(destination).open("a", encoding="utf-8") as out:
            print(report, file=out)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
