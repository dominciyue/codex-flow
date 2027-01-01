"""One terminal session for recording the findings a reviewer has checked."""

from __future__ import annotations

import hashlib
from itertools import islice
from pathlib import Path
import sys

from . import (
    cli_hints,
    contextpack,
    core,
    findings,
    htmlreport,
    nextstep,
    planner,
    receipts,
    state,
    storage,
)

_SOURCE_LIMIT = 1_000_000


def _literal(text: str) -> str:
    # Never let project text or a model answer control the terminal or imitate
    # the input prompt on another line. Keep printable Unicode readable.
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in text)


def _inspect(root, task, ref, checked, tr):
    """Show exactly the requested lines from a declared file, never a directory."""
    name, location = ref.rsplit(":", 1)
    first, _, last = location.partition("-")
    start, end = int(first), int(last or first)
    if name not in task["reads"] or start < 1 or end < start:
        raise ValueError("Invalid reference")
    planner._path(name, "reads", task["id"])
    parts = name.split("/")
    if any(
        part.startswith(".") or contextpack._excluded(Path(part), preview=True)
        for part in parts
    ):
        raise ValueError("Excluded file")
    path = root.joinpath(*parts)
    raw = storage.read_regular(path, _SOURCE_LIMIT)
    if b"\0" in raw:
        raise ValueError("Binary file")
    # Count only actual file line breaks. Unicode controls must not shift line numbers.
    text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.removesuffix("\n").split("\n") if text else []
    if end > len(lines):
        print(
            tr("Range outside file. Line count", "行号超出文件范围，文件总行数"),
            "·",
            len(lines),
        )
        return False
    if end - start >= 80 or sum(len(line) for line in lines[start - 1 : end]) > 12000:
        print(tr("Long excerpt. Check it in your editor.", "片段过长，请在编辑器中核对。"))
        return False
    excerpt = [_literal(line) for line in lines[start - 1 : end]]
    if sum(map(len, excerpt)) > 12000:
        raise ValueError("Long excerpt")
    print(tr("Local file", "本地文件"), "·", _literal(ref))
    for number, line in enumerate(excerpt, start):
        print(f"  {number:>5} | {line}")
    checked.setdefault(path, hashlib.sha256(raw).digest())
    return True


def _prompt(task, answer, upstream, tr, root, checked):
    print(f"\n{task['id']} · {_literal(task['title'])}")
    print(_literal(task["objective"]))
    if task["reads"]:
        print(tr("Read", "读取"), "·", _literal(", ".join(task["reads"])))
    if task["depends_on"]:
        print(tr("Upstream findings to verify", "需要复核的上游结论"))
        for tid in task["depends_on"]:
            row = upstream[tid]
            print("  -", tid, "·", _literal(row["note"]))
            for ref in row["evidence"]:
                print("    ", _literal(ref))
    print(tr("Acceptance criteria", "验收条件"))
    for item in task["acceptance"]:
        print("  -", _literal(item))
    if answer is not None:
        print(tr("Returned text · verify independently", "原始回答 · 请独立核实"))
        for line in answer.splitlines():
            print("  |", _literal(line))
    refs = receipts.references(task, answer) if answer is not None else []
    if refs:
        print(
            tr(
                "Type ?1 to view local lines before writing. Use @1 as evidence only after checking.",
                "输入 ?1 查看本地原文，核实后可在证据栏输入 @1 选用。",
            )
        )
        for i, ref in enumerate(refs, 1):
            print(f"  ?{i}  @{i}  {ref}")
    keys = {str(i): ref for i, ref in enumerate(refs, 1)}
    unavailable = set()

    def ask(prompt):
        while True:
            value = input(prompt).strip()
            if not (refs and value.startswith("?") and value[1:].isdigit()):
                return value
            ref = keys.get(value[1:])
            if ref is None:
                print(tr("Choose a listed number.", "请选择已列出的编号。"))
                continue
            unavailable.add(ref)
            try:
                if _inspect(root, task, ref, checked, tr):
                    unavailable.discard(ref)
            except (OSError, ValueError):
                print(
                    tr(
                        "Cannot preview this file. Check it in your editor.",
                        "无法预览此文件，请在编辑器中核对。",
                    )
                )

    note = ask(tr("Your finding (Enter to skip) > ", "你的结论（回车跳过）> "))
    if not note:
        return None
    while True:
        prompt = (
            tr(
                "Evidence (type @1 etc. or enter your own) > ",
                "证据（输入 @1 等编号，或自行填写）> ",
            )
            if refs
            else tr("Evidence (file:line or test result) > ", "证据（文件行号或测试结果）> ")
        )
        evidence = ask(prompt)
        if evidence.startswith("@") and evidence[1:].isdigit():
            ref = keys.get(evidence[1:])
            if not ref or ref in unavailable:
                print(
                    tr(
                        "Choose a listed reference or enter your own.",
                        "请选择上面列出的编号或自行填写。",
                    )
                )
                continue
            evidence = ref
        break
    if not evidence:
        print(tr("Skipped · missing evidence.", "缺少证据，已跳过本项。"))
        return None
    if not note.isprintable() or not evidence.isprintable():
        raise ValueError(
            tr("Use plain text without control characters.", "请使用不含控制字符的纯文本。")
        )
    return {"id": task["id"], "note": note, "evidence": [evidence]}


def _issue_title(row, choices, saved, tr):
    # Draft numbers follow the review list, even when a task is skipped or revised.
    titles = {
        f"@{number}": " ".join(other["finding"]["title"].split())
        for number, other in enumerate(choices, 1)
        if other and other["id"] != row["id"] and "finding" in other
    }
    titles.update(saved)

    def show(items):
        for key, title in items:
            print("  ", key, "·", _literal(title))

    if titles:
        print(tr("Reuse a title · drafts then saved issues", "可复用标题 · 本批草稿和已存问题"))
        show(islice(titles.items(), 6))
        if len(titles) > 6:
            print(tr("Type @? to list all titles.", "输入 @? 查看全部标题。"))
    while True:
        value = input(
            tr(
                "Issue title (Enter for summary, @code to reuse) > ",
                "问题标题（回车沿用总结，输入 @编号 复用标题）> ",
            )
        ).strip()
        if value == "@?":
            show(titles.items())
            continue
        if value.startswith("@@"):
            value = value[1:]
        elif value.startswith("@") and value[1:].upper().removeprefix("F").isdigit():
            key = value.upper()
            if key not in titles:
                print(
                    tr(
                        "Unknown code. Use @@ for a literal @.",
                        "编号无效。输入 @@ 可保留字面上的 @。",
                    )
                )
                continue
            print(tr("Using", "已选用"), key, "·", _literal(titles[key]))
            return titles[key]
        title = value or row["note"]
        if title.isprintable() and len(title) <= 240:
            return title
        print(
            tr("Use one line of up to 240 characters.", "请填写不超过 240 个字符的单行标题。")
        )


def _assess(row, tr, choices, saved):
    """One opt-in issue per review. Never turn a note into an assessment by default."""
    while True:
        signal = input(
            tr(
                "Track issue? 1 confirmed / 2 uncertain / 3 refuted / Enter for summary only > ",
                "登记问题？1 已确认 / 2 待证实 / 3 已反驳 / 回车仅保存总结 > ",
            )
        ).strip()
        if not signal:
            return
        if signal in ("1", "2", "3"):
            break
    while True:
        impact = input(
            tr(
                "Impact if true: 1 high / 2 medium / 3 low > ",
                "若属实，影响程度：1 高 / 2 中 / 3 低 > ",
            )
        ).strip()
        if impact in ("1", "2", "3"):
            break
    row["finding"] = dict(
        title=_issue_title(row, choices, saved, tr),
        citation=1,
        impact=findings.IMPACTS[int(impact) - 1],
        signal=findings.SIGNALS[int(signal) - 1],
    )


def _preview(plan, snapshot, rows, decisions, tr):
    if not any("finding" in row for row in rows):
        return {}
    proposed = state.propose_reviews(plan, snapshot, rows, decisions=list(decisions.values()))
    en = tr(True, False)
    print(tr("Review preview · nothing saved yet", "问题预览 · 尚未保存"))
    issues = {issue["id"]: issue for issue in findings.changes(snapshot, proposed)}
    for issue in issues.values():
        print(
            issue["id"],
            "·",
            findings.label(issue["verdict"], en),
            "·",
            _literal(issue["title"]),
        )
        for line in findings.details(issue, en):
            print("  ", _literal(line))
        if prior := issue["previous_decision"]:
            print(
                tr("Will retire decision", "原决定将失效"),
                "·",
                findings.label(prior["verdict"], en),
                "·",
                _literal(prior["reason"]),
            )
    example = next(iter(issues))
    print(
        tr(
            f"Optional · type an issue ID such as {example} to add or edit a decision.",
            f"可选 · 输入问题编号（如 {example}）填写或修改决定。",
        )
    )
    if decisions:
        print(
            tr("Revising a review clears draft decisions.", "重填复核条目将清除本批决定草稿。")
        )
    return issues


def _draft_decision(issue, decisions, tr):
    fid = issue["id"]
    print(fid, "·", _literal(issue["title"]))
    can_fix = any(source["signal"] == "confirmed" for source in issue["sources"])
    options = {
        str(i): code
        for i, code in enumerate(findings.VERDICTS, 1)
        if can_fix or code in ("verify", "skip")
    }
    if not can_fix:
        print(tr("A fix requires a confirmed source.", "至少确认一条来源后才能建议修复。"))
    labels = [f"{n} {findings.label(code, tr(True, False))}" for n, code in options.items()]
    if fid in decisions:
        labels.append(tr("0 remove draft", "0 清除决定草稿"))
    labels.append(tr("Enter to go back", "回车返回"))
    while True:
        value = input(" / ".join(labels) + " > ").strip()
        if not value:
            return
        if value == "0" and fid in decisions:
            del decisions[fid]
            return
        if value in options:
            break
        print(tr("Choose a listed number.", "请选择已列出的编号。"))
    while True:
        reason = input(tr("Reason (Enter to go back) > ", "决定理由（回车返回）> ")).strip()
        if not reason:
            return
        if reason.isprintable() and len(reason) <= 500:
            decisions[fid] = dict(finding=fid, verdict=options[value], reason=reason)
            return
        print(
            tr("Use one line of up to 500 characters.", "请填写不超过 500 个字符的单行理由。")
        )


def _decide(tasks, answers, snapshot, tr, root, checked, plan, triage):
    saved = {"@" + r["id"]: r["title"] for r in findings.current(snapshot)} if triage else {}
    choices = []
    decisions = {}

    def ask(i):
        task = tasks[i]
        checked[task["id"]] = {}
        row = _prompt(
            task, answers.get(task["id"]), snapshot["tasks"], tr, root, checked[task["id"]]
        )
        if row and triage:
            _assess(row, tr, choices, saved)
        return row

    for i in range(len(tasks)):
        choices.append(ask(i))
    while any(choices):
        print("\n" + tr("Mark complete after confirmation", "确认后将标为完成"))
        for index, (task, row) in enumerate(zip(tasks, choices), 1):
            label = row["note"] if row else tr("Skipped", "跳过")
            print(f"{index}. {task['id']} · {label}")
            if row:
                print("   ", row["evidence"][0])
        rows = [row for row in choices if row]
        issues = _preview(plan, snapshot, rows, decisions, tr)
        reply = (
            input(
                tr(
                    "Type save to confirm, a number to revise, or Enter to cancel > ",
                    "输入「保存」确认，输入序号重填，直接回车取消 > ",
                )
            )
            .strip()
            .casefold()
        )
        if reply in ("save", "保存"):
            return rows, list(decisions.values())
        if not reply:
            break
        if reply.upper() in issues:
            _draft_decision(issues[reply.upper()], decisions, tr)
        elif reply in {str(n) for n in range(1, len(tasks) + 1)}:
            i = int(reply) - 1
            decisions.clear()
            choices[i] = ask(i)
        elif issues:
            print(
                tr(
                    "Choose an issue or row shown above.",
                    "请选择上方列出的问题编号或条目序号。",
                )
            )
    return [], []


def collect(
    plan_path: Path,
    path: Path,
    plan: dict,
    snapshot: dict,
    display: dict,
    file: Path | None,
    language: str | None,
    handoff: Path | None = None,
    *,
    root: Path,
    triage: bool = False,
) -> int:
    """Prompt only for this batch. Recheck the inputs before the single state write."""
    zh = core.locale_for(plan, language) == "zh"

    def tr(en, cn):
        return cn if zh else en

    def follow_up(action):
        command = cli_hints.command(
            action, root=root, plan=plan_option, state=state_option, language=language
        )
        return command or tr(
            f"Reuse the original project options for the {action} subcommand.",
            f"请沿用原项目参数执行 {action} 子命令。",
        )

    # Capture the selected scope before writing. Do not re-discover it after a save.
    default_plan = root / ".workbench" / "plan.json"
    plan_option = None if plan_path.absolute() == default_plan.absolute() else plan_path
    state_option = None if path == core.default_state(plan_path, root) else path
    current = core.schedule(plan, snapshot)
    answers = {}
    receipt = None
    print(_literal(display["title"]), "·", tr("Revision", "状态版本"), snapshot["revision"])
    print(tr("Progress file", "进度文件"), "·", _literal(str(path)))
    if file is not None:
        receipt = receipts.load(file, plan, snapshot)
        eligible = receipts.answered(receipt)
        for row in receipt["results"]:
            if row["id"] in eligible:
                answers[row["id"]] = row["answer"]
            elif row["id"] in receipt.get("recorded", []):
                print(tr("Already recorded", "已记录"), "·", row["id"])
            else:
                print(tr("Left open", "保留待办"), "·", row["id"], "·", row["status"])
        ids = list(answers)
    else:
        ids = []
        for tid in current["batch"]:
            if core.get_task(plan, tid)["writes"]:
                print(
                    tr("Use start and finish for write tasks", "写入任务请用 start 和 finish"),
                    "·",
                    tid,
                )
            else:
                ids.append(tid)
    if not ids:
        print(
            tr("No eligible reviews. Progress unchanged.", "没有可登记的只读审查，进度未变。")
        )
        if not current["batch"]:
            print(
                nextstep.render(
                    nextstep.suggest(plan, snapshot, language=language, display=display)
                )
            )
        return 1
    if handoff is not None:
        if handoff.suffix.lower() != ".html" or handoff.resolve() == path.resolve():
            raise ValueError(tr("Choose a separate .html file.", "请指定独立的 .html 文件。"))
        planner._path(handoff.name, "handoff", "record")
        storage.check_new(
            handoff,
            tr(
                "Handoff already exists. Choose a new file.", "交接文件已存在，请换一个文件名。"
            ),
        )
        print(
            tr(
                "HTML includes prior evidence. Check before sharing.",
                "HTML 含历史证据，分享前请检查。",
            ),
            "·",
            _literal(str(handoff)),
        )
    print(
        tr(
            "Check each finding yourself. Only files viewed with ? are rechecked before saving.",
            "请独立核实结论，保存前只会复查用 ? 查看过的文件。",
        )
    )
    tasks = [core.get_task(display, tid) for tid in ids]
    checked = {}
    try:
        records, decisions = _decide(tasks, answers, snapshot, tr, root, checked, plan, triage)
    except EOFError:
        records = []
    if not records:
        print(tr("Nothing saved.", "未保存任何记录。"))
        return 1
    if core.read_plan(plan_path) != plan:
        raise ValueError("该计划已更新，请刷新后检查最新状态")
    if file is not None:
        fresh = receipts.load(file, plan, snapshot)
        if receipts.fingerprint(fresh) != receipts.fingerprint(receipt):
            raise ValueError(
                tr("Receipt changed. Review it again.", "回执已更改，请重新复核。")
            )
        receipts.check_records(fresh, records)
    for record in records:
        for source, digest in checked[record["id"]].items():
            try:
                current_digest = hashlib.sha256(
                    storage.read_regular(source, _SOURCE_LIMIT)
                ).digest()
            except (OSError, ValueError):
                current_digest = None
            if current_digest != digest:
                raise ValueError(
                    tr(
                        "Viewed file changed or unavailable. Nothing saved.",
                        "已查看的文件发生变化或无法读取，本批未保存。",
                    )
                    + " · "
                    + _literal(str(source.relative_to(root)))
                )
    saved = state.save_reviews(
        path,
        plan,
        snapshot,
        records,
        receipt_fingerprint=receipts.fingerprint(receipt) if receipt is not None else None,
        decisions=decisions,
    )
    print(tr("Saved", "已保存"), "·", ", ".join(row["id"] for row in records))
    if decisions:
        print(
            tr("Decisions saved", "已记录决定"), "·", ", ".join(d["finding"] for d in decisions)
        )
    if any("finding" in row for row in records):
        changed = findings.changes(snapshot, saved)
        print(
            tr(
                "Review these issues with the same plan and state",
                "沿用同一计划与进度查看本次问题",
            ),
            "·",
            follow_up("findings " + " ".join(issue["id"] for issue in changed)),
        )
        pending = next((issue for issue in changed if issue["verdict"] == "verify"), None)
        if pending:
            print(
                tr("Prepare a recheck brief", "生成复核简报"),
                "·",
                follow_up(f"findings {pending['id']} --brief --revision {saved['revision']}"),
            )
    elif not triage and handoff is None:
        print(
            tr(
                "Optional example for adding a finding. Check impact and evidence first",
                "可选示例，仅在需要登记问题时核对影响和证据后运行",
            ),
            "·",
            follow_up(
                f"finding {records[0]['id']} --impact medium --signal uncertain"
                f" --revision {saved['revision']}"
            ),
        )
    if handoff is not None:
        try:
            html = htmlreport.render(plan, saved, language, display=display)
            storage.create_new(handoff, html.encode("utf-8"))
        except (OSError, ValueError) as exc:
            rev = saved["revision"]
            print(
                tr(
                    f"Review saved at revision {rev}. HTML export failed.",
                    f"审查已保存到版本 {rev}，HTML 导出失败。",
                ),
                _literal(str(exc)),
                file=sys.stderr,
            )
            print(
                tr("Retry export with a new filename", "请用新文件名重试导出"),
                follow_up(f"report --format html --out NEW.html --revision {rev}"),
                sep="\n",
                file=sys.stderr,
            )
            return 2
        print(tr("Handoff", "交接文件"), "·", _literal(str(handoff)), "·", saved["revision"])
    # Never turn a successful write into a failure on an undisplayable task title.
    progress = core.schedule(plan, saved)
    if receipt is not None:
        recorded = receipts.recorded_tasks(receipt, saved, progress["batch"])
        remaining = [tid for tid in ids if tid not in recorded]
        if recorded and remaining:
            print(
                tr(
                    "Continue with the same receipt and a new output name",
                    "使用原回执和新的导出文件名继续复核",
                )
                if handoff
                else tr(
                    "Run the same record command to continue",
                    "再次运行相同的 record 命令即可继续复核",
                ),
                "·",
                ", ".join(remaining),
            )
    if progress["batch"]:
        print(tr("Next batch", "下一批"), "·", ", ".join(progress["batch"]))
    elif all(status == "done" for status in progress["statuses"].values()):
        print(tr("All tasks complete.", "全部任务已完成。"))
        if not handoff:
            print(tr("View handoff", "查看交接"), "·", follow_up("report"))
    else:
        print(tr("Check remaining work", "查看剩余任务"), "·", follow_up("next"))
    return 0
