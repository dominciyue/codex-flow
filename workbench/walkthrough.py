"""An in-memory review of the sibling-project fix, shared by the board and website."""

from . import findings as triage
from . import htmlreport, recheck, state

BEFORE = "10ce7663739a2a5758cb56fde5376286488465da"
FIX = "7e95c03f571b9cf2e2ad7e20a6c741f19259a37e"
SIBLING = "../../审查 project"
REJECTED = "../tool/.."


def example(language="en"):
    """Precompute both practice outcomes without opening a user's plan or running Git."""
    if language not in ("en", "zh"):
        raise ValueError("Unsupported language")

    def tr(en, zh):
        return zh if language == "zh" else en

    branches = ["source-1", "tests", "config"]
    tasks = []
    findings = {}
    sources = {}

    def add(tid, title, criterion, finding, file, lines, evidence):
        tasks.append(
            dict(
                id=tid,
                title=title,
                role="verify",
                objective=criterion,
                acceptance=[criterion],
                reads=[file] if file else [],
                writes=[],
                depends_on=branches if tid == "synthesis" else [],
            )
        )
        if file:
            sources[tid] = dict(path=file, lines=lines)
            evidence = f"{file}:{lines} · {evidence}"
        findings[tid] = (finding, [evidence])

    add(
        "source-1",
        tr("Path handling", "路径处理"),
        tr(
            "Preview the sibling project without writing a plan.",
            "预览相邻项目，且不写入计划。",
        ),
        tr(
            f"Previewing {SIBLING} found only main.py and README.md. No plan was written.",
            f"预览 {SIBLING} 只列出 main.py 和 README.md，没有写入计划。",
        ),
        "workbench/__main__.py",
        "33-45",
        "10ce766 → 7e95c03 · exit 2 → 0",
    )
    add(
        "tests",
        tr("Regression tests", "回归测试"),
        tr("Check both directory positions.", "分别检查开头和中途的上级目录。"),
        tr(
            f"The sibling path worked. The path {REJECTED} was still rejected.",
            f"相邻目录可用。{REJECTED} 仍会被拒绝。",
        ),
        "tests/test_first_run.py",
        "183-224",
        tr("2 tests passed", "2 项测试通过"),
    )
    add(
        "config",
        tr("Release note", "更新说明"),
        tr("Check the scope of the documented change.", "核对更新说明中承诺的范围。"),
        tr(
            "The release note specifies leading parent steps.",
            "更新说明限定为路径开头的上级目录。",
        ),
        "CHANGELOG.md",
        "6",
        "7e95c03",
    )
    add(
        "synthesis",
        tr("Review summary", "审查汇总"),
        tr("Use all three findings to describe the fix.", "综合三项证据，说明修复范围。"),
        tr(
            "Only leading .. steps are expanded. A later .. still fails the path check.",
            "只展开路径开头的 ..，中途出现的 .. 仍无法通过路径检查。",
        ),
        None,
        None,
        "7e95c03 · source-1 + tests + config",
    )
    plan = dict(
        title=tr("Sibling project preview · Practice handoff", "相邻项目预览 · 交接演练"),
        goal=tr(
            "Recorded results from Codex Flow 7e95c03. The reviews and event order are illustrative.",
            "基于 Codex Flow 7e95c03 的复现结果。审查记录与事件顺序用于演练。",
        ),
        tasks=tasks,
        max_parallel=3,
    )
    saved = state.initial(plan)
    for task in tasks:
        tid = task["id"]
        saved = state.transition(plan, saved, tid, "start")
        saved = state.transition(plan, saved, tid, "finish", *findings[tid])
    # The observed rejection is real. Whether to broaden the implementation
    # is a separate, illustrative human decision, tied to the reviewed scope.
    issue = tr("Rejecting ../tool/.. is a regression", "拒绝 ../tool/.. 是一次功能回退")
    for tid, signal in (("tests", "uncertain"), ("source-1", "refuted"), ("config", "refuted")):
        saved = triage.append(
            saved,
            "finding",
            dict(
                task=tid,
                title=issue,
                impact="medium",
                signal=signal,
                citation=1,
            ),
        )
    fid = triage.current(saved)[0]["id"]

    def decide(verdict, reason):
        return triage.append(saved, "decide", dict(finding=fid, verdict=verdict, reason=reason))

    accepted = decide(
        "skip",
        tr(
            "Keep the restriction on ../tool/.. because only leading parent steps are in scope.",
            "保留对 ../tool/.. 的限制。此次修复只处理开头的上级目录。",
        ),
    )
    verify = decide(
        "verify",
        tr(
            "Compare ../tool/.. before and after the fix to check whether an existing behavior changed.",
            "对比修复前后 ../tool/.. 的结果，确认已有行为是否改变。",
        ),
    )

    def reopen(snapshot):
        return state.transition(
            plan,
            snapshot,
            "source-1",
            "reopen",
            tr(
                "Recheck path handling before relying on the summary.",
                "请先复核路径处理，再使用汇总结论。",
            ),
        )

    def outcome(snapshot):
        # Use illustrated step numbers instead of inventing review timestamps.
        for index, event in enumerate(snapshot["history"], 1):
            event["at"] = tr(f"Step {index}", f"第 {index} 步")
        finding = triage.current(snapshot)[0]
        result = dict(
            statuses=state.statuses(plan, snapshot),
            finding=finding,
            html=htmlreport.render(plan, snapshot, language),
        )
        if finding["verdict"] == "verify":
            context = tr("Practice only · Codex Flow", "仅供演练 · Codex Flow")
            result["brief"] = f"{context} {BEFORE} → {FIX}\n\n" + recheck.brief(
                snapshot, fid, language
            )
        return result

    return dict(
        commit=FIX,
        sibling=SIBLING,
        rejected=REJECTED,
        sources=sources,
        titles={task["id"]: task["title"] for task in tasks},
        summary=findings["synthesis"][0],
        accepted=outcome(accepted),
        reopened=outcome(reopen(accepted)),
        verify=outcome(verify),
        verifyReopened=outcome(reopen(verify)),
    )
