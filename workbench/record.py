"""One terminal session for recording the findings a reviewer has checked."""

from __future__ import annotations

from pathlib import Path

from . import core, nextstep, receipts, state


def _literal(text: str) -> str:
    # Never let project text or a model answer control the terminal or imitate
    # the input prompt on another line. Keep printable Unicode readable.
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in text)


def _prompt(task, answer, upstream, tr):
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
    note = input(tr("Your finding (Enter to skip) > ", "你的结论（回车跳过）> ")).strip()
    if not note:
        return None
    evidence = input(
        tr("Evidence (file:line or test result) > ", "证据（文件行号或测试结果）> ")
    ).strip()
    if not evidence:
        print(tr("Skipped · missing evidence.", "缺少证据，已跳过本项。"))
        return None
    if not note.isprintable() or not evidence.isprintable():
        raise ValueError(
            tr("Use plain text without control characters.", "请使用不含控制字符的纯文本。")
        )
    return {"id": task["id"], "note": note, "evidence": [evidence]}


def _decide(tasks, answers, upstream, tr):
    def ask(i):
        task = tasks[i]
        return _prompt(task, answers.get(task["id"]), upstream, tr)

    choices = [ask(i) for i in range(len(tasks))]
    while any(choices):
        print("\n" + tr("Mark complete after confirmation", "确认后将标为完成"))
        for index, (task, row) in enumerate(zip(tasks, choices), 1):
            label = row["note"] if row else tr("Skipped", "跳过")
            print(f"{index}. {task['id']} · {label}")
            if row:
                print("   ", row["evidence"][0])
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
            return [row for row in choices if row]
        if not reply:
            break
        if reply in {str(n) for n in range(1, len(tasks) + 1)}:
            i = int(reply) - 1
            choices[i] = ask(i)
    return []


def collect(
    plan_path: Path,
    path: Path,
    plan: dict,
    snapshot: dict,
    display: dict,
    file: Path | None,
    language: str | None,
) -> int:
    """Prompt only for this batch. Recheck the inputs before the single state write."""
    zh = core.locale_for(plan, language) == "zh"

    def tr(en, cn):
        return cn if zh else en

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
    print(
        tr(
            "Check each finding against the current files. Source changes are not detected.",
            "请对照当前文件核实每条结论。工具不会检测源码是否已变化。",
        )
    )
    tasks = [core.get_task(display, tid) for tid in ids]
    try:
        records = _decide(tasks, answers, snapshot["tasks"], tr)
    except EOFError:
        records = []
    if not records:
        print(tr("Nothing saved.", "未保存任何记录。"))
        return 1
    if core.read_plan(plan_path) != plan:
        raise ValueError("该计划已更新，请刷新后检查最新状态")
    if file is not None:
        fresh = receipts.load(file, plan, snapshot)
        if fresh != receipt:
            raise ValueError(
                tr("Receipt changed. Review it again.", "回执已更改，请重新复核。")
            )
        receipts.check_records(fresh, records)
    saved = state.save_reviews(path, plan, snapshot, records)
    print(tr("Saved", "已保存"), "·", ", ".join(row["id"] for row in records))
    # Never turn a successful write into a failure on an undisplayable task title.
    progress = core.schedule(plan, saved)
    if progress["batch"]:
        print(tr("Next batch", "下一批"), "·", ", ".join(progress["batch"]))
    elif all(status == "done" for status in progress["statuses"].values()):
        print(
            tr(
                "All tasks complete. Run codex-flow report.",
                "全部任务已完成。运行 codex-flow report 查看交接。",
            )
        )
    else:
        print(
            tr(
                "Check remaining work with codex-flow next.",
                "运行 codex-flow next 查看剩余任务。",
            )
        )
    return 0
