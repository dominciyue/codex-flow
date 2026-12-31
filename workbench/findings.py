"""Replay review judgments against specific completions. No inference from free text."""

from __future__ import annotations

from datetime import datetime, timezone
import re

IMPACTS = ("high", "medium", "low")
SIGNALS = ("confirmed", "uncertain", "refuted")
VERDICTS = ("now", "later", "verify", "skip")
ACTIONS = ("finding", "decide")
_LABELS = {
    "now": ("Fix now", "立即修复"),
    "later": ("Plan a fix", "建议修复"),
    "verify": ("Verify first", "继续验证"),
    "skip": ("No change", "无需修改"),
    "high": ("High", "高影响"),
    "medium": ("Medium", "中影响"),
    "low": ("Low", "低影响"),
    "confirmed": ("Confirmed", "已确认"),
    "uncertain": ("Uncertain", "待证实"),
    "refuted": ("Refuted", "已反驳"),
    "conflict": ("Conflicting evidence", "证据冲突"),
    "unresolved": ("Evidence incomplete", "证据不足"),
    "disproved": ("All sources refute this", "所有来源均反驳"),
    "urgent": ("Confirmed high impact", "已确认且影响高"),
    "supported": ("Confirmed impact", "影响已确认"),
    "suggested": ("Suggested", "建议"),
    "decided": ("Decided", "人工决定"),
    "queue": ("Fix list", "修复清单"),
    "other": ("Verification and no-change decisions", "待验证与无需修改"),
    "empty": ("No findings recorded.", "尚未登记发现。"),
}
_UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")


def label(key, en):
    return _LABELS[key][0 if en else 1]


def _valid(text, limit):
    return (
        isinstance(text, str)
        and 0 < len(text) <= limit
        and text.strip()
        and not _UNSAFE.search(text)
    )


def _suggest(sources):
    signals = {item["signal"] for item in sources}
    if {"confirmed", "refuted"} <= signals:
        return "verify", "conflict"
    if "uncertain" in signals:
        return "verify", "unresolved"
    if signals == {"refuted"}:
        return "skip", "disproved"
    if any(item["impact"] == "high" for item in sources):
        return "now", "urgent"
    return "later", "supported"


class Ledger:
    """The last assessment per (issue, task) wins. Any source change voids overrides."""

    def __init__(self):
        self.finished = {}
        self.groups = {}
        self.titles = {}
        self.by_task = {}
        self.decisions = {}

    def reset(self, task):
        self.finished.pop(task, None)
        for title in self.by_task.pop(task, ()):
            group = self.groups[title]
            del group["sources"][task]
            self.decisions.pop(title, None)
            if not group["sources"]:
                del self.titles[group["id"]]
                del self.groups[title]

    def apply(self, rev, event):
        action, tid = event["action"], event["task"]
        if action == "finish":
            self.finished[tid] = (rev, event.get("evidence", []))
            return
        if action == "reopen":
            self.reset(tid)
            for child in event.get("reset", []):
                self.reset(child)
            return
        if action not in ACTIONS:
            return
        common = {"action", "task", "at", "note"}
        if not isinstance(tid, str) or tid not in self.finished:
            raise ValueError("请选择有验收记录的已完成任务")
        if action == "finding":
            if event.keys() != common | {"citation", "impact", "signal"} or not _valid(
                event["note"], 240
            ):
                raise ValueError("请输入不超过 240 个字符的单行问题标题")
            title = " ".join(event["note"].split())
            number = event["citation"]
            finish, evidence = self.finished[tid]
            if type(number) is not int or not 1 <= number <= len(evidence):
                raise ValueError("请选择本次验收中的一条证据")
            if event["impact"] not in IMPACTS or event["signal"] not in SIGNALS:
                raise ValueError("请选择影响程度与证据判断")
            group = self.groups.setdefault(title, {"id": f"F{rev}", "sources": {}})
            previous = group["sources"].get(tid)
            if previous and all(
                previous[k] == event[k] for k in ("citation", "impact", "signal")
            ):
                raise ValueError("这条来源的判断没有变化")
            self.titles[group["id"]] = title
            self.by_task.setdefault(tid, set()).add(title)
            group["sources"][tid] = dict(
                task=tid,
                finish=finish,
                revision=rev,
                evidence=evidence[number - 1],
                citation=number,
                impact=event["impact"],
                signal=event["signal"],
            )
            self.decisions.pop(title, None)
        else:
            if event.keys() != common | {"finding", "verdict"} or not _valid(
                event["note"], 500
            ):
                raise ValueError("请输入不超过 500 个字符的单行决定理由")
            fid = event["finding"]
            if (
                not isinstance(fid, str)
                or fid not in self.titles
                or event["verdict"] not in VERDICTS
            ):
                raise ValueError("请选择当前问题和处理方式")
            title = self.titles[fid]
            sources = self.groups[title]["sources"]
            if tid not in sources:
                raise ValueError("请选择当前问题和处理方式")
            if event["verdict"] in ("now", "later") and not any(
                src["signal"] == "confirmed" for src in sources.values()
            ):
                raise ValueError("建议修复前至少需要一项已确认的来源")
            self.decisions[title] = dict(
                revision=rev, verdict=event["verdict"], reason=event["note"]
            )

    def rows(self):
        rows = []
        for title, group in self.groups.items():
            sources = list(group["sources"].values())
            suggestion, basis = _suggest(sources)
            decision = self.decisions.get(title)
            verdict = decision["verdict"] if decision else suggestion
            rows.append(
                dict(
                    id=group["id"],
                    title=title,
                    sources=sources,
                    impact=min((s["impact"] for s in sources), key=IMPACTS.index),
                    suggestion=suggestion,
                    basis=basis,
                    decision=decision,
                    verdict=verdict,
                )
            )
        return sorted(
            rows,
            key=lambda r: (
                VERDICTS.index(r["verdict"]),
                IMPACTS.index(r["impact"]),
                int(r["id"][1:]),
            ),
        )


def current(snapshot):
    ledger = Ledger()
    for rev, event in enumerate(snapshot["history"], 1):
        ledger.apply(rev, event)
    return ledger.rows()


def select(rows, ids):
    """Keep priority order and refuse a partial result if an issue has expired."""
    requested = set(ids)
    selected = [r for r in rows if r["id"] in requested]
    if len(selected) != len(requested):
        raise ValueError(
            "Unknown or inactive finding. Run codex-flow findings to list current IDs. "
            "问题编号不存在或已失效，请运行 codex-flow findings 查看当前编号。"
        )
    return selected


def changes(before, proposed):
    """Show only issues touched by this batch, including any displaced decision."""
    previous = {r["id"]: r["decision"] for r in current(before)}
    return [
        dict(row, previous_decision=previous.get(row["id"]))
        for row in current(proposed)
        if any(s["revision"] > before["revision"] for s in row["sources"])
    ]


def superseded(rows, history):
    active = {s["revision"] for r in rows for s in r["sources"]}
    active.update(r["decision"]["revision"] for r in rows if r["decision"])
    return {i for i, e in enumerate(history, 1) if e["action"] in ACTIONS and i not in active}


def append(snapshot, action, fields):
    """Build a proposed event. state.save replays and validates before committing."""
    if not isinstance(fields, dict) or action not in ACTIONS:
        raise ValueError("事件记录无效")
    if action == "finding":
        if fields.keys() != {"task", "title", "impact", "signal", "citation"}:
            raise ValueError("事件记录无效")
        event = dict(fields)
        event["note"] = event.pop("title")
    else:
        if fields.keys() != {"finding", "verdict", "reason"}:
            raise ValueError("事件记录无效")
        row = next((r for r in current(snapshot) if r["id"] == fields["finding"]), None)
        if row is None:
            raise ValueError("请选择当前问题和处理方式")
        event = dict(fields, task=row["sources"][0]["task"])
        event["note"] = event.pop("reason")
    event.update(action=action, at=datetime.now(timezone.utc).isoformat())
    return dict(
        snapshot, revision=snapshot["revision"] + 1, history=[*snapshot["history"], event]
    )


def history_label(event, en, revision):
    if event["action"] == "finding":
        return f"#{revision} · {label(event['impact'], en)} · {label(event['signal'], en)} · @{event['citation']}"
    return f"{event['finding']} · {label(event['verdict'], en)}"


def details(row, en):
    info = (
        f"{label('suggested', en)} · {label(row['suggestion'], en)} · {label(row['basis'], en)}"
    )
    yield info
    if decision := row["decision"]:
        yield f"{label('decided', en)} · {label(decision['verdict'], en)} · {decision['reason']}"
    for source in row["sources"]:
        evidence = " ".join(source["evidence"].split())
        yield (
            f"{source['task']} #{source['finish']} · {label(source['impact'], en)} · "
            f"{label(source['signal'], en)} · {evidence}"
        )


def sections(rows):
    for key, codes in (("queue", ("now", "later")), ("other", ("verify", "skip"))):
        subset = [r for r in rows if r["verdict"] in codes]
        if subset:
            yield key, subset


def markdown(rows, en):
    if not rows:
        return label("empty", en)
    lines = []
    for key, subset in sections(rows):
        lines.append(f"## {label(key, en)}\n")
        for row in subset:
            prefix = "- [ ]" if key == "queue" else "-"
            lines.append(
                f"{prefix} **{label(row['verdict'], en)}** · {row['id']} · {label(row['impact'], en)} · {row['title']}"
            )
            lines.extend("  - " + line for line in details(row, en))
        lines.append("")
    return "\n".join(lines)
