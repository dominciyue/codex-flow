"""Codex Flow console entry points."""

from __future__ import annotations
import argparse
import json
from pathlib import Path
import secrets
import sys
import subprocess
from .messages import diagnostic
from . import (
    core,
    planner,
    state,
    usage,
    experiments,
    changes,
    contextpack,
    dispatch,
    bootstrap,
    doctor,
    nextstep,
    catalog,
    cli_hints,
    htmlreport,
    graph,
    findings,
    recheck,
    receipts,
    bundle,
    capacity,
    schedule_report,
    __version__,
)


def _project_root(value):
    """Expand leading parent steps relative to the process working directory."""
    path = Path(value)
    if path.parts[:1] != ("..",):
        return path
    base = Path.cwd()
    for index, part in enumerate(path.parts):
        if part != "..":
            # Leave the named components intact for the normal link checks.
            # In particular, never simplify a user-supplied "link/.." pair.
            return base.joinpath(*path.parts[index:])
        base = base.parent
    return base


def parser():
    p = argparse.ArgumentParser(
        prog="codex-flow",
        description="Run codex-flow without arguments to open your local board. Plan parallel work, dispatch read-only reviews and verify results locally.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    from . import skill

    native = sub.add_parser("skill", help="Install or check the bundled review skill offline")
    native.add_argument("operation", choices=("install", "check"))
    native.add_argument("--target", choices=tuple(skill.TARGETS), default="codex")
    native.add_argument(
        "--project", type=_project_root, help="Use this folder instead of your home directory"
    )
    native.add_argument("--json", action="store_true")
    plans = sub.add_parser(
        "plans", help="Find the main plan and dashboard copies in this project"
    )
    plans.add_argument("--root", type=_project_root, default=Path.cwd())
    plans.add_argument("--language", "--lang", choices=("en", "zh"))
    plans.add_argument("--json", action="store_true")
    diag = sub.add_parser("doctor", help="Check local setup and project readiness offline")
    diag.add_argument("--root", type=_project_root, default=Path.cwd())
    diag.add_argument("--json", action="store_true", help="Print machine-readable diagnostics")
    diag.add_argument(
        "--require-dispatch",
        action="store_true",
        help="Require a project, Git, Codex executable and eligible read-only tasks",
    )
    init = sub.add_parser("init", help="Create a read-only review plan from project filenames")
    init.add_argument(
        "--root",
        type=_project_root,
        default=Path.cwd(),
        help="Project directory (default: current directory)",
    )
    init.add_argument(
        "--output",
        type=Path,
        default=Path(".workbench/plan.json"),
        help="New file relative to the project root",
    )
    init.add_argument("--language", "--lang", choices=("en", "zh"), default="en")
    init.add_argument("--max-parallel", type=int, default=3)
    init.add_argument(
        "--preview", action="store_true", help="Show the generated plan without writing files"
    )

    def project(name, help_text, *, with_state=True):
        command = sub.add_parser(name, help=help_text)
        command.add_argument(
            "--root",
            type=_project_root,
            default=Path.cwd(),
            help="Project folder (default: current directory). Relative file arguments resolve from the working directory.",
        )
        command.add_argument(
            "--plan",
            type=Path,
            help="Plan JSON (default: .workbench/plan.json)"
            if name == "record"
            else "Plan JSON (default: .workbench/plan.json or the bundled demo)",
        )
        if with_state:
            command.add_argument(
                "--state", type=Path, help="Override the local state JSON path"
            )
        return command

    server = project("serve", "Launch the local dashboard")
    server.add_argument("--port", type=int, default=8765, help="Use 0 for a free port")
    server.add_argument("--open", action="store_true", help="Open the dashboard in a browser")
    server.add_argument(
        "--log", type=Path, action="append", help="Selected local JSONL log (repeatable)"
    )
    server.add_argument("--pairs", type=Path, help="Paired experiment JSON")
    project("check", "Validate dependencies and show schedule and conflicts")
    limits = project(
        "capacity", "Compare static schedules for 1–6 parallel tasks", with_state=False
    )
    limits.add_argument("--language", "--lang", choices=("en", "zh"), default="en")
    fmt = limits.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="Include all six wave schedules")
    fmt.add_argument("--format", choices=("text", "json", "html"), help="Output format")
    limits.add_argument("--out", type=Path, help="New file (defaults to HTML with --out)")
    status = project("status", "Show ready tasks, waits and state revision")
    status.add_argument("--language", "--lang", choices=("en", "zh"))
    recommendation = project("next", "Show what to do next without changing any tasks")
    recommendation.add_argument("--language", "--lang", choices=["en", "zh"])
    recommendation.add_argument("--json", action="store_true")
    b = project("brief", "Print one task brief or the next batch")
    b.add_argument(
        "--json",
        action="store_true",
        help="With --changed, print read-only scopes, prompts and path counts",
    )
    b.add_argument("id", nargs="?", help="Task ID (default: first task in the next batch)")
    mode = b.add_mutually_exclusive_group()
    mode.add_argument(
        "--batch", action="store_true", help="Print separate briefs for all suggested tasks"
    )
    mode.add_argument(
        "--pack", action="store_true", help="Include excerpts from declared read paths"
    )
    init.add_argument(
        "--changed",
        action="store_true",
        help="Scope the review to current changes in a trusted Git repository",
    )
    b.add_argument(
        "--changed",
        action="store_true",
        help="Print all read-only briefs for local Git changes without loading or saving a plan",
    )
    for verb, desc in [
        ("start", "Mark a task in progress"),
        ("finish", "Record completion with evidence"),
        ("block", "Record a blocker"),
        ("retry", "Queue a blocked task again"),
        ("reopen", "Reopen a task and invalidate downstream results"),
    ]:
        c = project(verb, desc)
        c.add_argument("id")
        c.add_argument("--language", "--lang", choices=("en", "zh"))
        c.add_argument("--note", required=verb in ("finish", "block", "reopen"), default="")
        if verb == "finish":
            c.add_argument(
                "--evidence",
                action="append",
                required=True,
                help="Verifiable evidence (repeatable)",
            )
    add = project("finding", "Assess one issue against evidence from a completed task")
    add.add_argument("id", help="Completed task ID")
    target = add.add_mutually_exclusive_group()
    target.add_argument(
        "--title", help="Use the same issue title to group sources (default: task note)"
    )
    target.add_argument("--issue", help="Use an existing finding ID, e.g. F3")
    add.add_argument("--impact", choices=findings.IMPACTS, required=True)
    add.add_argument("--signal", choices=findings.SIGNALS, required=True)
    add.add_argument("--citation", type=int, default=1, help="Evidence number, starting at 1")
    decide = project("decide", "Record or revise a human decision for a finding")
    decide.add_argument("finding", help="Finding ID from findings, e.g. F3")
    decide.add_argument("verdict", choices=findings.VERDICTS)
    decide.add_argument("--reason", required=True, help="Why you made this decision")
    for edit in (add, decide):
        edit.add_argument(
            "--revision", type=int, help="Refuse if progress has changed since this revision"
        )
    queue = project(
        "findings",
        "Show the prioritized fix list and findings needing verification or no change",
    )
    queue.add_argument("ids", metavar="ID", nargs="*", help="Show only these current findings")
    queue.add_argument(
        "--brief",
        action="store_true",
        help="Prepare a read-only verification brief for one ‘Verify first’ ID",
    )
    queue.add_argument("--revision", type=int, help="Require this progress revision")
    queue.add_argument(
        "--example",
        action="store_true",
        help="Replay a decision before and after a reopen without loading a project",
    )
    for cmd in (add, decide, queue):
        cmd.add_argument("--language", "--lang", choices=("en", "zh"))
        cmd.add_argument("--json", action="store_true")
    report = project("report", "Export a Markdown or standalone HTML handoff")
    report.add_argument(
        "--revision", type=int, help="Export only if this revision is still current"
    )
    report.add_argument("--out", type=Path, help="New file (default: stdout)")
    report.add_argument("--format", choices=("markdown", "html"), default="markdown")
    report.add_argument("--language", "--lang", choices=("en", "zh"))
    diagram = project("graph", "Export a dependency diagram with current task statuses")
    diagram.add_argument("--format", choices=("mermaid", "markdown", "dot"), default="mermaid")
    diagram.add_argument("--out", type=Path, help="New file for the diagram (default: stdout)")
    packet = project("bundle", "Export current task briefs as a ZIP for manual handoff")
    packet.add_argument("--out", required=True, type=Path, help="New ZIP file")
    packet.add_argument(
        "--task", action="append", help="Include this scheduled task (repeatable)"
    )
    packet.add_argument("--language", "--lang", choices=("en", "zh"))
    review = project("review", "Read a local dispatch receipt without running Codex")
    review.add_argument("file", type=Path, help="Receipt created by dispatch --execute --save")
    review.add_argument("--json", action="store_true")
    review.add_argument("--task", action="append", help="Only show this result (repeatable)")
    review.add_argument(
        "--summary", action="store_true", help="Omit answers, errors and plan fingerprint"
    )
    review.add_argument("--language", "--lang", choices=("en", "zh"), default="en")
    record = project(
        "record", "Review a read-only batch in the terminal and confirm findings together"
    )
    record.description = (
        "Record checked findings for the current read-only batch. When citations appear, "
        "type ?1 to inspect local lines under --root and @1 to cite them. Enter skips a task. "
        "At the preview, enter a number to revise, type save to confirm or press Enter to cancel. "
        "No model is called."
    )
    record.add_argument(
        "file", type=Path, nargs="?", help="Optional dispatch receipt. Omit for manual reviews."
    )
    record.add_argument("--language", "--lang", choices=("en", "zh"))
    record.add_argument(
        "--triage",
        action="store_true",
        help="Assess one issue per review. At preview, type an issue ID to add a decision and reason before saving",
    )
    record.add_argument(
        "--handoff",
        type=Path,
        metavar="NEW.html",
        help="After saving, export the same revision with its full evidence history to a new HTML file",
    )
    run = project("dispatch", "Preview a read-only batch, or launch Codex with --execute")
    for command in (b, run):
        command.add_argument(
            "--language",
            "--lang",
            choices=("en", "zh"),
            help="Brief language. Project task text stays as written.",
        )
    git = project("changes", "Check Git changes against declared write paths")
    for c in (run, git):
        c.add_argument("--task", action="append", help="Limit to a task ID (repeatable)")
    run.add_argument(
        "--execute",
        action="store_true",
        help="Start actual Codex sessions. Can consume account usage.",
    )
    run.add_argument("--timeout", type=int, default=480)
    run.add_argument(
        "--save",
        type=Path,
        metavar="FILE",
        help="Save executed results to a new local file for review",
    )
    run.add_argument("--model", help="Request a model supported by your Codex CLI")
    run.add_argument("--speed", choices=["fast"], help="Request Fast for this batch only")
    run.add_argument(
        "--effort", choices=dispatch.EFFORTS, help="Reasoning effort for this batch only"
    )
    git.add_argument(
        "--trust-root",
        action="store_true",
        help="Trust the selected Git root for this inspection only",
    )
    git.add_argument(
        "--base", metavar="REF", help="Compare committed trees instead of working tree changes"
    )
    git.add_argument("--head", metavar="REF", help="Target commit for --base (default: HEAD)")
    git.add_argument(
        "--strict", action="store_true", help="Exit 1 for unowned or ambiguous paths"
    )
    pack = sub.add_parser("pack", help="Prepare a bounded context pack with line numbers")
    pack.add_argument("paths", nargs="+")
    pack.add_argument("--json", action="store_true")
    pack.add_argument("--root", type=_project_root, default=Path.cwd())
    for c in (b, pack):
        c.add_argument("--keyword", action="append")
        c.add_argument("--budget", type=int, default=12000 if c is pack else None)
    sub.add_parser("usage", help="Summarize selected local logs").add_argument(
        "files", type=Path, nargs="+"
    )
    sub.add_parser("compare", help="Compare paired workflow experiments").add_argument(
        "pairs", type=Path
    )
    q = sub.add_parser("quota", help="Estimate a rate from two remaining-quota readings")
    for key in ("before", "after", "minutes", "target"):
        q.add_argument("--" + key, type=float, required=True)
    search = sub.add_parser("search", help="Search the local field guide")
    search.add_argument("query")
    search.add_argument("--language", "--lang", choices=["en", "zh"])
    sub.add_parser("lab", help="Run a bundled offline experiment").add_argument(
        "topic", choices=["coding", "memory", "planning", "retrieval"]
    )
    return p


def output(value):
    print(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2))


def _dispatch_tasks(plan, snapshot, requested, *, language=None, display=None):
    """Keep the JSON stream read-only and explain what still needs a manual handoff."""
    suggestion = nextstep.suggest(plan, snapshot, language=language, display=display)
    batch = suggestion["batch"]
    if not batch:
        raise ValueError(nextstep.render(suggestion))
    zh = suggestion["language"] == "zh"
    available = [tid for tid in batch if not core.get_task(plan, tid)["writes"]]
    manual = [tid for tid in batch if tid not in available]
    if manual and (not requested or not available or set(manual).intersection(requested)):
        ids = ", ".join(manual)
        notice = (
            f"{ids} 需要写入文件，无法只读派发。请沿用原计划和进度参数，运行 codex-flow brief --batch 查看简报并人工分发。"
            if zh
            else f"Assign manually (write access required) — {ids}. "
            "Run codex-flow brief --batch with the same plan and state."
        )
        if not available or requested:
            raise ValueError(notice)
        print(notice, file=sys.stderr)
    if requested and not set(requested).issubset(available):
        ids = ", ".join(available)
        raise ValueError(
            f"请从本批只读任务中选择。可选任务为 {ids}。"
            if zh
            else f"Choose a read-only task in the current batch. Available IDs are {ids}."
        )
    return requested or available


def _init_conflict(args, exc):
    """Give a non-destructive route to a new, board-discoverable review."""
    zh = args.language == "zh"
    name = Path(exc.filename or str(exc)).name
    if name == args.output.with_suffix(".state.json.lock").name:
        return (
            "进度文件已锁定。请检查是否另有写入操作，结束后重试。"
            if zh
            else "Progress is locked. Check for an active writer and retry when it finishes."
        )
    text = (
        "计划或进度文件已存在，原文件未改动。"
        if zh
        else "A plan or saved progress already exists. Existing files were left intact."
    )
    resume = cli_hints.command("plans", root=args.root, language=args.language)
    action = "init --changed" if args.changed else "init"
    if args.max_parallel != 3:
        action += f" --max-parallel {args.max_parallel}"
    action += f" --output .workbench/plans/{secrets.token_hex(8)}.json"
    fresh = cli_hints.command(action, root=args.root, language=args.language)
    if not fresh:
        return text + (
            " 请沿用原来的 --root，用 --output 指定新计划文件。"
            if zh
            else " Keep the same --root and choose a new filename with --output."
        )
    return "\n".join(
        [
            text,
            ("查看已有计划" if zh else "List project plans") + f"\n  {resume}",
            ("另开一次审查" if zh else "Start a separate review") + f"\n  {fresh}",
        ]
    )


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    a = parser().parse_args(args or ["serve", "--port", "0", "--open"])
    if a.cmd == "skill":
        from . import skill

        result = skill.manage(a.target, a.project, install=a.operation == "install")
        output(result if a.json else f"{result['status']} · {result['directory']}")
        return 0 if result["status"] == "installed" else 1
    if a.cmd == "brief" and a.json and not a.changed:
        raise ValueError("Use brief --json with --changed.")
    if hasattr(a, "plan") and not a.root.is_dir():
        raise ValueError("Choose an existing project directory with --root.")
    if a.cmd == "serve":
        a.setup_root = a.root if a.plan is None and a.state is None else None
    if a.cmd == "plans":
        result = catalog.list_plans(a.root, language=a.language or "en")
        output(result if a.json else catalog.render(result, language=a.language, root=a.root))
        return 0
    if a.cmd == "doctor":
        result = doctor.diagnose(a.root, require_dispatch=a.require_dispatch)
        output(result if a.json else doctor.render(result))
        return 0 if result["ok"] else 1
    if a.cmd == "dispatch" and a.save and not a.execute:
        raise ValueError("--save requires --execute. Preview never writes a receipt.")
    if a.cmd == "findings" and a.brief and (a.example or a.json or len(a.ids) != 1):
        raise ValueError(
            "Use findings ID --brief without --json or --example. 复核简报仅支持一个当前问题编号。"
        )
    if a.cmd == "findings" and a.example:
        from .walkthrough import example

        if a.ids:
            raise ValueError("Use --example without finding IDs.")
        if a.revision is not None:
            raise ValueError("Use --example without --revision.")
        if a.plan or a.state:
            raise ValueError("Use --example without --plan or --state.")
        demo = example(a.language or "en")
        stages = {key: demo[key]["finding"] for key in ("accepted", "reopened")}
        if a.json:
            output(dict(example=True, **stages))
        else:
            en = a.language != "zh"
            output("Practice review · 7e95c03" if en else "模拟复核 · 7e95c03")
            output(findings.markdown([stages["accepted"]], en))
            output("After reopening the implementation" if en else "重开实现审查后")
            output(findings.markdown([stages["reopened"]], en))
        return 0
    if a.cmd == "brief" and a.changed:
        if a.id is not None or a.plan or a.state or a.pack or a.keyword or a.budget is not None:
            raise ValueError("Use brief --changed by itself with optional --root and --lang.")
        plan, coverage = bootstrap.changed_preview(a.root, a.language or "en")
        snapshot = state.initial(plan)
        batch = nextstep.suggest(plan, snapshot)["batch"]
        briefs = [
            dict(
                id=tid,
                reads=core.get_task(plan, tid)["reads"],
                prompt=core.task_prompt(plan, snapshot, tid),
            )
            for tid in batch
        ]
        if a.json:
            output(dict(version=1, language=plan["language"], coverage=coverage, briefs=briefs))
        else:
            output("\n\n---\n\n".join(b["prompt"] for b in briefs))
        return 0
    if hasattr(a, "plan") and a.plan is None:
        a.plan = core.project_plan(a.root)
        if a.plan == core.DEFAULT and (
            a.cmd in ("record", "finding", "decide", "findings")
            or (a.cmd == "dispatch" and a.execute)
            or (a.cmd == "changes" and a.strict)
        ):
            raise ValueError(
                "No project plan. Run codex-flow init first or provide --plan explicitly."
            )
    if a.cmd == "init":
        opts = dict(language=a.language, max_parallel=a.max_parallel, changed=a.changed)
        if a.preview:
            output(bootstrap.generate(a.root, **opts))
        else:
            try:
                plan = bootstrap.init_plan(a.root, a.output, **opts)
            except FileExistsError as exc:
                raise FileExistsError(_init_conflict(a, exc)) from exc
            summary = dict(
                plan=str(a.root / a.output),
                tasks=len(plan["tasks"]),
                waves=planner.waves(plan),
            )
            if a.changed:
                summary["goal"] = plan["goal"]
            if a.root.absolute() != Path.cwd() or a.output != Path(".workbench/plan.json"):
                path = a.root / a.output if a.root.absolute() != Path.cwd() else a.output
                command = cli_hints.command("next", root=a.root, plan=path)
                if command:
                    summary["next_command"] = command
            output(summary)
    elif a.cmd == "serve":
        from .server import serve

        serve(a)
    elif a.cmd == "lab":
        import runpy

        path = core.BASE / "experiments" / "labs" / f"{a.topic}.py"
        runpy.run_path(str(path))["main"]()
    elif a.cmd == "pack":
        result = contextpack.build_pack(a.root, a.paths, a.budget, a.keyword)
        output(result if a.json else result["markdown"])
        if not a.json:
            print("\n".join(result["warnings"]), file=sys.stderr)
    elif a.cmd == "search":
        output(
            [
                n
                for n in core.handbook(
                    a.language
                    or ("zh" if any("\u4e00" <= c <= "\u9fff" for c in a.query) else "en")
                )
                if a.query.casefold() in json.dumps(n, ensure_ascii=False).casefold()
            ]
        )
    elif a.cmd == "compare":
        output(experiments.compare(core.read_json(a.pairs)))
    elif a.cmd == "usage":
        output(usage.localize(usage.summarize(a.files), "en"))
    elif a.cmd == "quota":
        rate = usage.estimate_hourly_consumption(a.before, a.after, a.minutes / 60)
        if not 0 <= a.target <= 100:
            raise ValueError("目标剩余应在 0 至 100 之间")
        eta = (
            usage.estimate_remaining_hours(a.after, a.target, rate)
            if rate
            else (0 if a.after <= a.target else None)
        )
        output(
            {
                "points_per_hour": rate,
                "hours_to_target": eta,
                "note": "Linear estimate from account-wide readings. It cannot attribute usage to one task.",
            }
        )
    else:
        try:
            plan = core.read_plan(a.plan)
        except FileNotFoundError as exc:
            if a.plan.is_absolute() or a.root.absolute() == Path.cwd():
                raise
            raise FileNotFoundError(
                "未找到计划。--plan 和 --state 的相对路径从当前工作目录解析。"
                "请使用完整路径，或省略 --plan 以选择 --root 下的默认计划。"
                if getattr(a, "language", None) == "zh"
                else "Plan not found. Relative --plan and --state paths start in the current "
                "working directory. Use absolute paths or omit --plan for the default plan in --root."
            ) from exc
        if a.cmd == "check":
            output(planner.analyze(plan))
            return 0
        if a.cmd == "capacity":
            fmt = "json" if a.json else a.format or ("html" if a.out else "text")
            demo = a.plan.resolve() in (core.DEFAULT, core.DEMO_EN)
            if fmt == "html":
                if a.plan.resolve() == core.DEFAULT and a.language == "en":
                    plan = core.read_plan(core.DEMO_EN)
                text = schedule_report.render(plan, a.language)
            else:
                report = capacity.analyze(plan)
                if fmt == "json":
                    text = json.dumps(dict(report, demo=demo), ensure_ascii=False, indent=2)
                else:
                    header = "示例计划\n" if a.language == "zh" else "Demo plan\n"
                    text = (header if demo else "") + capacity.render(report, a.language)
            if a.out:
                if a.out.resolve() == core.default_state(a.plan, a.root).resolve():
                    raise ValueError("Choose an output separate from the state file.")
                with a.out.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(text.rstrip("\n") + "\n")
            else:
                output(text.rstrip("\n"))
            return 0
        if a.cmd == "changes":
            result = changes.inspect_changes(
                a.root, plan, a.task, trust_root=a.trust_root, base=a.base, head=a.head
            )
            output(result)
            if a.strict and (result["outside"] or result["ambiguous"]):
                return 1
            return 0
        path = a.state or core.default_state(a.plan, a.root)
        s = state.load(path, plan)
        if (
            a.cmd in ("finding", "decide", "findings", "report")
            and a.revision is not None
            and a.revision != s["revision"]
        ):
            raise ValueError("状态版本冲突")
        display = plan
        if (
            a.cmd
            in (
                "next",
                "brief",
                "dispatch",
                "bundle",
                "report",
                "record",
                "status",
                "start",
                "finish",
                "block",
                "retry",
                "reopen",
            )
            and a.language == "en"
            and a.plan.resolve() == core.DEFAULT
        ):
            display = core.brief_source(plan, core.read_plan(core.DEMO_EN))
        if a.cmd == "next":
            demo = a.plan.resolve() in (core.DEFAULT, core.DEMO_EN)
            result = nextstep.suggest(plan, s, language=a.language, display=display)
            if a.json:
                output(dict(result, demo=demo))
            else:
                if demo:
                    output(
                        "示例计划 · 运行 codex-flow 打开项目看板。"
                        if result["language"] == "zh"
                        else "Demo plan · Run codex-flow to open your project board."
                    )
                output(nextstep.render(result))
        elif a.cmd == "brief":
            if a.batch and a.id is not None:
                raise ValueError("Choose a task ID or --batch, not both.")
            if a.id is None:
                result = nextstep.suggest(plan, s, language=a.language, display=display)
                if not result["batch"]:
                    output(nextstep.render(result))
                    return 0
                if a.batch:
                    output(
                        "\n\n---\n\n".join(
                            core.task_prompt(display, s, k, a.language) for k in result["batch"]
                        )
                    )
                    return 0
                a.id = result["batch"][0]
            text = core.task_prompt(display, s, a.id, a.language)
            if a.pack:
                data = contextpack.build_pack(
                    a.root,
                    core.get_task(plan, a.id)["reads"],
                    12000 if a.budget is None else a.budget,
                    a.keyword,
                )
                text += "\n\n" + data["markdown"]
                print("\n".join(data["warnings"]), file=sys.stderr)
            output(text)
        elif a.cmd == "bundle":
            if a.out.resolve() == path.resolve():
                raise ValueError("Choose an output separate from the state file.")
            archive = bundle.build(plan, s, language=a.language, display=display, tasks=a.task)
            with a.out.open("xb") as output_file:
                output_file.write(archive)
            output(str(a.out))
        elif a.cmd in ("finding", "decide", "findings"):
            if a.cmd == "findings" and a.brief:
                output(recheck.brief(s, a.ids[0], core.locale_for(plan, a.language)))
                return 0
            if a.cmd != "findings":
                if a.cmd == "finding":
                    if a.id not in s["tasks"]:
                        raise ValueError("任务不存在")
                    title = a.title
                    if a.issue is not None:
                        (issue,) = findings.select(findings.current(s), [a.issue])
                        title = issue["title"]
                    elif title is None:
                        title = " ".join(s["tasks"][a.id]["note"].split())
                    fields = dict(
                        task=a.id,
                        title=title,
                        impact=a.impact,
                        signal=a.signal,
                        citation=a.citation,
                    )
                else:
                    fields = dict(finding=a.finding, verdict=a.verdict, reason=a.reason)
                updated = findings.append(s, a.cmd, fields)
                state.save(path, plan, updated, s["revision"])
                s = updated
            rows = findings.current(s)
            if a.cmd == "findings" and a.ids:
                rows = findings.select(rows, a.ids)
            if a.json:
                output(dict(revision=s["revision"], findings=rows))
            else:
                en = core.locale_for(plan, a.language) == "en"
                output(
                    ("Revision " if en else "状态版本 ")
                    + str(s["revision"])
                    + "\n\n"
                    + findings.markdown(rows, en)
                )
        elif a.cmd == "review":
            receipt = receipts.load(a.file, plan, s)
            view = receipts.select(receipt, a.task, summary=a.summary)
            output(view if a.json else receipts.render(view, language=a.language))
        elif a.cmd == "record":
            from .record import collect

            return collect(
                a.plan,
                path,
                plan,
                s,
                display,
                a.file,
                a.language,
                a.handoff,
                root=a.root,
                triage=a.triage,
            )
        elif a.cmd in ("graph", "report"):
            if a.cmd == "graph":
                text = graph.render(plan, s, format=a.format)
            else:
                if a.format == "html":
                    text = htmlreport.render(plan, s, a.language, display=display)
                else:
                    info = planner.analyze(plan)
                    current = core.schedule(plan, s, info, language=a.language, display=display)
                    text = core.report(display, s, a.language, info=info, current=current)
            if a.out:
                if a.out.resolve() == path.resolve():
                    raise ValueError("Choose an output separate from the state file.")
                with a.out.open("x", encoding="utf-8", newline="\n") as out:
                    out.write(text)
            else:
                output(text)
        elif a.cmd == "dispatch":
            selected = _dispatch_tasks(plan, s, a.task, language=a.language, display=display)
            briefs = {k: core.task_prompt(display, s, k, a.language) for k in selected}
            if a.execute and not doctor.has_git_marker(a.root):
                raise ValueError("Use --root to specify a trusted Git repository root.")
            if a.save:
                if a.save.resolve() == path.resolve():
                    raise ValueError("Choose a receipt separate from the state file.")
                receipts.check_destination(a.save)
            result = dispatch.run_batch(
                a.root,
                briefs,
                execute=a.execute,
                timeout=a.timeout,
                effort=a.effort,
                model=a.model,
                speed=a.speed,
            )
            if not a.execute:
                for item in result:
                    item["prompt"] = briefs[item["id"]]
            # Keep a finished run if a pipe closes. If the destination became
            # unavailable during execution, still return the answers on stdout.
            try:
                if a.save:
                    receipts.save(a.save, plan, s, result)
            finally:
                output(result)
            if any(item["status"] in {"timeout", "error"} for item in result):
                return 1
        else:
            if a.cmd != "status":
                updated = state.transition(
                    plan, s, a.id, a.cmd, a.note, getattr(a, "evidence", None)
                )
                state.save(path, plan, updated, s["revision"])
                s = updated
            schedule = core.schedule(plan, s, language=a.language, display=display)
            output(dict(revision=s["revision"], **schedule))
    return 0


def entrypoint():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError, OverflowError) as exc:
        print(f"Error: {diagnostic(exc, 'en')}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    entrypoint()
