"""Replay a fixed Codex Flow regression and compare two ways of recording it.

Run from a trusted full clone. Uses only local Git objects and temporary project
files. No Codex sessions, network calls, project state or real user answers.
"""

from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from workbench import walkthrough

ROOT = Path(__file__).resolve().parents[1]
BEFORE = walkthrough.BEFORE
FIX = walkthrough.FIX
FILES = ["CHANGELOG.md", "workbench/__main__.py", "tests/test_first_run.py"]


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(cwd, *args, stdin="", expected=0):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PYTHONPATH"))}
    env.update(PYTHONUTF8="1", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    proc = subprocess.run(
        args, cwd=cwd, input=stdin, text=True, capture_output=True, encoding="utf-8", env=env
    )
    check(proc.returncode == expected, f"{args} exited {proc.returncode}\n{proc.stderr}")
    return proc.stdout if not expected else proc.stderr


def extract(rev, folder, *paths):
    archive = subprocess.run(
        ["git", "--no-replace-objects", "archive", "--format=zip", rev, "--", *paths],
        cwd=ROOT,
        capture_output=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    )
    check(archive.returncode == 0, f"Need a full local clone with commit {rev}.")
    with ZipFile(io.BytesIO(archive.stdout)) as zipped:
        zipped.extractall(folder)


def reproduce(folder):
    sample = folder / "审查 project"
    sample.mkdir()
    for name in ("README.md", "main.py"):
        (sample / name).touch()
    for rev, code in ((BEFORE, 2), (FIX, 0)):
        tool = folder / "downloads" / rev
        extract(
            rev,
            tool,
            "workbench",
            "library",
            "examples",
            "experiments/example.json",
            "recipes",
            "tests/__init__.py",
            "tests/test_first_run.py",
            "CHANGELOG.md",
        )
        output = run(
            tool,
            sys.executable,
            "-m",
            "workbench",
            "init",
            "--preview",
            "--root",
            walkthrough.SIBLING,
            expected=code,
        )
        if code:
            check("root must not contain '..'" in output, "Unexpected baseline failure")
        else:
            tasks = json.loads(output)["tasks"]
            check(
                {p for task in tasks for p in task["reads"]} == {"main.py", "README.md"},
                "Preview selected different files",
            )
        check(
            not any((p / ".workbench").exists() for p in (tool, sample)), "Preview wrote a plan"
        )
        print(f"{rev[:7]} · sibling preview exited {code}")
    case = walkthrough.example()
    for source in case["sources"].values():
        start, _, end = source["lines"].partition("-")
        lines = (tool / source["path"]).read_text("utf-8").splitlines()
        check(1 <= int(start) <= int(end or start) <= len(lines), "Invalid case citation")
        if source["path"] == "tests/test_first_run.py":
            cited = "\n".join(lines[int(start) - 1 : int(end)])
            check(
                case["rejected"] in cited and case["sibling"] in cited, "Missing example paths"
            )
    suite = "tests.test_first_run.FirstRunTests.test_"
    run(
        tool,
        sys.executable,
        "-m",
        "unittest",
        suite + "parent_and_sibling_roots_work_from_the_extracted_directory",
        suite + "parent_prefix_does_not_simplify_named_components",
    )
    print("Two regression tests passed at the fixed commit.")


def replay(folder, out=None):
    reproduce(folder)
    project = folder / "review"
    extract(BEFORE, project, *FILES)
    run(project, "git", "init", "-q", "--template=")
    run(project, "git", "add", "--", *FILES)
    run(
        project,
        "git",
        "-c",
        "user.name=Replay",
        "-c",
        "user.email=replay@example.invalid",
        "commit",
        "-qm",
        "Before the sibling directory fix",
    )
    extract(FIX, project, *FILES)
    check(
        "leading" in (project / FILES[0]).read_text("utf-8").splitlines()[5],
        "Unexpected changelog",
    )

    def flow(*args, stdin=""):
        return run(
            ROOT, sys.executable, "-m", "workbench", *args, "--root", project, stdin=stdin
        )

    flow("init", "--changed")
    plan = json.loads((project / ".workbench/plan.json").read_text("utf-8"))
    batch = json.loads(flow("next", "--json"))["batch"]
    findings = {
        "source-1": (
            "Leading parent steps now reach the sibling folder.",
            "workbench/__main__.py:33-45 · preview exit 2 → 0",
        ),
        "tests": (
            "Both sibling paths and the named-component guard passed.",
            "tests/test_first_run.py:183-224 · 2 tests passed",
        ),
        "config": (
            "The release note matches the tested preview and catalog behavior.",
            "CHANGELOG.md:6 · 7e95c03",
        ),
    }
    check(set(batch) == set(findings), "Expected three independent reviewers")
    check({p for t in plan["tasks"] for p in t["reads"]} == set(FILES), "Unexpected scope")

    baseline = folder / "individual.json"
    commands, inputs = [], []
    for tid in batch:
        note, ref = findings[tid]
        commands.extend([["start", tid], ["finish", tid, "--note", note, "--evidence", ref]])
        inputs.extend([note, ref])
    for command in commands:
        flow(*command, "--state", baseline)
    flow("record", stdin="\n".join([*inputs, "save", ""]))
    path = project / ".workbench/plan.state.json"

    def comparable(file):
        snapshot = json.loads(file.read_text("utf-8"))
        for event in snapshot["history"]:
            del event["at"]
        return snapshot

    check(comparable(baseline) == comparable(path), "Different task states or review history")
    check(json.loads(flow("next", "--json"))["batch"] == ["synthesis"], "Summary not ready")
    print(
        f"Record three checked findings · {len(commands)} CLI invocations vs 1 with 7 responses"
    )
    print("Same state and six events, ignoring timestamps. Only synthesis is ready.")
    flow(
        "record",
        stdin="Sibling preview works and retains path checks.\n7e95c03 · preview and two tests passed\nsave\n",
    )
    accepted = json.loads(flow("status"))["statuses"]
    flow("reopen", "source-1", "--note", "Replay drill: recheck the path implementation.")
    reopened = json.loads(flow("status"))["statuses"]
    for lang in ("en", "zh"):
        example = walkthrough.example(lang)
        check(example["accepted"]["statuses"] == accepted, "Accepted example differs from CLI")
        check(example["reopened"]["statuses"] == reopened, "Reopened example differs from CLI")
    after = comparable(path)["tasks"]
    for tid, task in after.items():
        valid = tid in ("config", "tests")
        check(
            task["status"] == ("done" if valid else "pending")
            and bool(task["evidence"]) == valid,
            f"Unexpected retained approval for {tid}",
        )
    html = flow("report", "--format", "html")
    check(html.count('class="badge superseded"') == 2, "Expected two historical approvals")
    print("Reopen drill · implementation and synthesis reset. Docs and tests remain complete.")
    if out:
        with out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(html)
        print(f"Saved the post-reopen handoff to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New offline HTML handoff file")
    options = parser.parse_args()
    try:
        with TemporaryDirectory() as temp:
            replay(Path(temp).resolve(), options.out)
    except (OSError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
