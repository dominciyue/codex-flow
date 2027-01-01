"""Offline, read-only handoff. Only generated fragment IDs are link targets."""

from __future__ import annotations

import re
from html import escape

from . import core, findings

_CONTROLS = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200b-\u200f\u202a-\u202e\u2066-\u2069\ud800-\udfff]"
)
# A path can contain spaces. Suppress the rest of that line rather than guessing
# its last component. Keep ordinary relative file:line evidence intact.
_ABSOLUTE = re.compile(
    r"(?i)(?:https?://|file:[/\\]|[a-z]:[/\\]|[/\\]{2}|(?<![a-z0-9_.<\-])[/\\](?=[^\s>])).*"
)


def redacted_text(value):
    clean = _CONTROLS.sub("", value.replace("\r\n", "\n").replace("\r", "\n"))
    return _ABSOLUTE.sub("[…]", clean)


def _text(value):
    return escape(redacted_text(value))


def _presentation(plan, display):
    if display is None:
        return plan
    translations = {t["id"]: t for t in display["tasks"]}
    tasks = []
    for task in plan["tasks"]:
        copy = translations.get(task["id"], task)
        words = {key: copy[key] for key in ("title", "objective", "acceptance")}
        tasks.append({**task, **words})
    return {**plan, "title": display["title"], "goal": display["goal"], "tasks": tasks}


_STYLE = """
*{box-sizing:border-box}
:root{--ink:#192e2a;--muted:#536b63;--line:#dce6e0;--green:#136651;--mint:#e6f5ed;
  font:15px/1.6 "Segoe UI","Microsoft YaHei UI","PingFang SC",sans-serif;
  background:#f5f7f5;color:var(--ink);overflow-wrap:anywhere}
body,h1,h2,h3,p,ul,ol{margin:0}
main,.bar,footer{max-width:1040px;padding-inline:clamp(16px,4vw,44px);margin:auto}
header{background:#122f2b;color:white}
.bar,footer,.row,nav,.brand{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.bar,footer,.row{justify-content:space-between}
.bar{padding-block:17px;font-size:13px;color:#c3d8cf}
.brand{font-weight:650;font-size:18px;color:white;letter-spacing:-.5px}
.brand small{font-size:14px;letter-spacing:0;font-weight:400;color:#cae2d8;
  border-left:1px solid #55726b;padding-left:12px;margin-left:3px}
.intro{display:grid;grid-template-columns:minmax(0,1fr) 210px;gap:36px;
  align-items:center;margin:36px 0 22px}
h1{font-size:clamp(25px,3.3vw,35px);letter-spacing:-.035em;line-height:1.25}
.intro p{color:var(--muted);margin-top:10px;max-width:68ch}
.score{font-size:13px;color:var(--muted);font-variant-numeric:tabular-nums}
.score strong{font-size:28px;letter-spacing:-1px;color:var(--green);line-height:1.2}
progress{display:block;width:100%;height:9px;margin:10px 0;border:0;
  border-radius:9px;overflow:hidden;accent-color:var(--green);background:#dfe9e3}
progress::-webkit-progress-bar{background:#dfe9e3}
progress::-webkit-progress-value{background:var(--green)}
progress::-moz-progress-bar{background:var(--green)}
a{color:var(--green);text-underline-offset:3px;text-decoration:none}
a:hover{text-decoration:underline}
a:focus-visible,summary:focus-visible,article:target{outline:3px solid #469d7b;outline-offset:3px}
[id]{scroll-margin-top:16px}
nav{font-size:14px;gap:4px 22px;border-top:1px solid var(--line);padding-block:11px}
nav a{padding:4px 0;font-weight:600}
section,details{margin-bottom:26px}
h2,summary{font-size:19px;font-weight:650;letter-spacing:-.02em}
h2{margin-bottom:11px}
.count,code,.stamp,.index{font:13px/1.5 Consolas,monospace}
.count{padding:3px 7px;border-radius:5px;background:#e6ede9;color:#405e53;margin-left:9px}
#next{background:var(--mint);border:1px solid #bbdecb;border-radius:14px;
  padding:18px 22px;color:#114d3e}
#next .count{background:#cfe9da}
.batch{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));
  gap:10px;list-style:none;padding:0}
.batch a{display:flex;gap:10px;align-items:baseline;padding:10px 12px;border-radius:9px;
  background:white;border:1px solid #cce3d6;font-weight:600;height:100%;color:#114d3e}
.index{color:#427563}
.batch a:after{content:"↓";margin-left:auto}
.panel,details{background:white;border:1px solid var(--line);border-radius:14px}
article{padding:20px 22px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);
  gap:25px;align-items:start}
article+article,.events>li{border-top:1px solid var(--line)}
.meta{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin-bottom:8px}
code,.stamp,.empty,footer{color:var(--muted)}
.badge{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600;
  line-height:1.5;padding:3px 9px;border-radius:14px;background:#eef2f1;color:#465953}
.badge:before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.running{background:#e3f1ff;color:#205b90}
.blocked{background:#fdf0e7;color:#973f20}
.ready{background:#e0f3e6;color:#116349}
.done{background:#d6efe9;color:#105c52}
h3{font-size:17px;line-height:1.4}
p,ul li{white-space:pre-wrap}
.body,.empty,.events{font-size:14px}
.body b,.events b{display:block;margin-top:10px;font-size:13px}
.wait{color:#805223;margin-top:6px}
ul{padding-left:1.2em;color:#435d54}
li::marker{color:#60917d}
.evidence{background:#f1f7f4;border-radius:8px;padding:9px 12px 9px 29px;
  margin-top:5px;font:13px/1.7 Consolas,"Microsoft YaHei UI",monospace}
.panel>.empty,details>.empty,summary,.events>li{padding:15px 22px}
summary{cursor:pointer}
.events{list-style:none;padding:0}
.stamp{font-size:12px}
.events p{margin-top:5px}
.superseded{margin-left:8px;color:#824819;background:#fff0dc}
footer{font-size:13px;padding-bottom:34px}
@media(max-width:680px){
  .intro,article{grid-template-columns:1fr;gap:14px}
  .intro{margin:23px 0 16px}
  .score strong{font-size:23px}
  nav{gap:3px 16px}
  #next,article,summary,.events>li{padding:15px}
  .bar{gap:6px 14px}
}
@media print{
  @page{margin:13mm}
  :root,.panel,header,#next,details{background:white;color:black}
  .bar,.brand,.brand small,a{color:black}
  .bar,main,footer{max-width:none;padding:0}
  nav,footer,svg,.batch a:after{display:none}
  .intro{margin:12px 0}
  h1{font-size:21pt}
  h2,summary{break-after:avoid}
  h2{margin-bottom:6px}
  .body,.empty,.events{font-size:10pt;line-height:1.4}
  .body b,.events b{margin-top:5px}
  summary{list-style:none}
  .intro,article,.events>li,#next{break-inside:avoid}
  article,#next,summary,.events>li{padding:7px 10px}
  section,details{margin-bottom:12px}
  details::details-content{display:block;content-visibility:visible}
}
"""

_BRAND = """<svg aria-hidden="true" width="30" height="30" viewBox="0 0 40 40">
<rect width="40" height="40" rx="12" fill="#aff2b4"/>
<path d="M10 12h7l6 8h7M10 28h7l6-8M23 12h7M23 28h7" stroke="#143c34"
 stroke-width="3.4" stroke-linejoin="round" stroke-linecap="round" fill="none"/></svg>"""


def _items(label, values, kind):
    if not values:
        return ""
    items = "".join(f"<li>{_text(value)}</li>" for value in values)
    return f'<b>{label}</b><ul class="{kind}">{items}</ul>'


def render(plan, snapshot, language=None, *, display=None) -> str:
    """Validate against the original plan, with optional translated copy by task ID."""
    view = _presentation(plan, display)
    en = core.locale_for(plan, language) == "en"
    current = core.schedule(plan, snapshot, language=language, display=view)
    statuses = current["statuses"]
    by = {task["id"]: task for task in view["tasks"]}
    anchors = {tid: f"task-{i}" for i, tid in enumerate(by, 1)}
    total = len(by)
    done = sum(st == "done" for st in statuses.values())
    batch = current["batch"]
    events = snapshot["history"]

    def tr(english, chinese):
        return english if en else chinese

    handoff = tr("Handoff", "交接记录")
    title = _text(view["title"])
    next_batch = tr("Suggested next batch", "建议下一批")
    history = tr("History", "事件记录")
    progress = tr("Overall progress", "总进度")
    evidence = tr("Evidence", "证据")
    groups = (
        ("active", tr("Blocked and in progress", "阻塞与进行中"), ("blocked", "running")),
        ("todo", tr("To do", "待办"), ("ready", "pending")),
        ("done", tr("Completed work and evidence", "已完成与证据"), ("done",)),
    )
    labels = (
        {
            "blocked": "Blocked",
            "running": "In progress",
            "pending": "Waiting",
            "ready": "Ready",
            "done": "Done",
        }
        if en
        else core.LABELS
    )
    actions = {
        "start": tr("Started", "开始"),
        "finish": tr("Completed", "完成"),
        "block": tr("Blocked", "阻塞"),
        "retry": tr("Retried", "重试"),
        "reopen": tr("Reopened", "重开"),
        "finding": tr("Finding", "发现"),
        "decide": tr("Decision", "决定"),
    }

    def heading(name, count):
        return f'{name}<span class="count">{count}</span>'

    def task_row(tid):
        task = by[tid]
        row = snapshot["tasks"][tid]
        st = statuses[tid]
        parts = [
            f'<article id="{anchors[tid]}"><div><div class="meta">',
            f'<span class="badge {st}">{labels[st]}</span><code>{_text(tid)}</code></div>',
            f'<h3>{_text(task["title"])}</h3></div><div class="body">',
            f"<p>{_text(row['note'] if st == 'done' else task['objective'])}</p>",
        ]
        if st != "done" and row["note"]:
            label = (
                tr("Blocker", "阻塞原因")
                if st == "blocked"
                else tr("Previous note", "此前记录")
            )
            parts.append(f"<b>{label}</b><p>{_text(row['note'])}</p>")
        if tid in current["wait"]:
            parts.append(f'<p class="wait">{_text(current["wait"][tid])}</p>')
        parts.append(
            _items(tr("Acceptance criteria", "验收条件"), task["acceptance"], "criteria")
        )
        parts.append(_items(evidence, row["evidence"], "evidence"))
        return "".join(parts) + "</div></article>"

    parts = [
        f"""<!doctype html>
<html lang="{tr("en", "zh-CN")}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="format-detection" content="telephone=no,email=no,address=no">
<title>{title} · {handoff} · Codex Flow</title>
<style>{_STYLE}</style>
</head>
<body id="top">
<header><div class="bar"><div class="brand">{_BRAND}Codex Flow<small>{handoff}</small></div>
<span>{tr("Revision", "状态版本")} {snapshot["revision"]}</span></div></header>
<main>
<div class="intro"><div><h1>{title}</h1><p>{_text(view["goal"])}</p></div>
<div class="score"><div class="row"><strong>{done}/{total}</strong>
<span>{tr("Complete", "已完成")} · {done * 1000 // total / 10:g}%</span></div>
<progress aria-label="{progress}" value="{done}" max="{total}">{done}/{total}</progress>
{tr("Parallel limit", "最大并行")} · {plan["max_parallel"]}</div></div>
<nav aria-label="{tr("Jump to section", "跳转到章节")}"><a href="#next">{next_batch}</a>"""
    ]
    sections = list(findings.sections(findings.current(snapshot)))
    parts.extend(f'<a href="#{key}">{findings.label(key, en)}</a>' for key, _ in sections)
    parts.extend(f'<a href="#{key}">{name}</a>' for key, name, _ in groups)
    parts.append(f'<a href="#history">{history}</a></nav>')
    parts.append(f'<section id="next"><h2>{heading(next_batch, len(batch))}</h2>')
    if batch:
        parts.append('<ol class="batch">')
        for i, tid in enumerate(batch, 1):
            parts.append(
                f'<li><a href="#{anchors[tid]}"><span class="index">{i:02}</span>'
                f"<span>{_text(by[tid]['title'])}</span></a></li>"
            )
        parts.append("</ol>")
    else:
        message = (
            tr("All tasks are complete.", "全部任务已完成。")
            if done == total
            else tr("No tasks can start right now.", "当前没有可启动的任务。")
        )
        parts.append(f'<p class="empty">{message}</p>')
    parts.append("</section>")
    for key, rows in sections:
        parts.append(
            f'<section id="{key}"><h2>{heading(findings.label(key, en), len(rows))}</h2><div class="panel">'
        )
        for row in rows:
            parts.append(
                f'<article><div><div class="meta"><strong>{findings.label(row["verdict"], en)}</strong>'
                f"<code>{row['id']} · {findings.label(row['impact'], en)}</code></div>"
                f'<h3>{_text(row["title"])}</h3></div><div class="body">'
            )
            parts.extend(f"<p>{_text(line)}</p>" for line in findings.details(row, en))
            parts.append("</div></article>")
        parts.append("</div></section>")
    empty = tr("No tasks in this section.", "本组暂无任务。")
    for key, name, keys in groups:
        ids = [tid for status in keys for tid in by if statuses[tid] == status]
        parts.append(
            f'<section id="{key}"><h2>{heading(name, len(ids))}</h2><div class="panel">'
        )
        parts.extend(task_row(tid) for tid in ids)
        if not ids:
            parts.append(f'<p class="empty">{empty}</p>')
        parts.append("</div></section>")
    parts.append(f'<details id="history"><summary>{heading(history, len(events))}</summary>')
    if events:
        parts.append('<ol class="events">')
        for rev, (event, superseded) in enumerate(core.handoff_history(snapshot), 1):
            tid = event["task"]
            marker = (
                f'<span class="badge superseded">{tr("Superseded", "已失效")}</span>'
                if superseded
                else ""
            )
            parts.append(
                f'<li><div class="row"><strong>{actions[event["action"]]} · '
                f'<a href="#{anchors[tid]}">{_text(tid)}</a>{marker}</strong>'
                f'<span class="stamp">{_text(event["at"])}</span></div>'
            )
            if event["action"] in findings.ACTIONS:
                parts.append(f"<p>{_text(findings.history_label(event, en, rev))}</p>")
            if event["note"]:
                parts.append(f"<p>{_text(event['note'])}</p>")
            parts.append(_items(evidence, event.get("evidence"), "evidence"))
            if event.get("reset"):
                reset = tr(", ", "、").join(_text(k) for k in event["reset"])
                parts.append(f"<p>{tr('Downstream reset', '已重置下游')} · {reset}</p>")
            parts.append("</li>")
        parts.append("</ol>")
    else:
        parts.append(f'<p class="empty">{tr("No events yet.", "暂无事件记录。")}</p>')
    parts.append(
        f"</details></main><footer><span>Codex Flow · {tr('Offline snapshot', '离线快照')}</span>"
        f'<a href="#top">{tr("Back to top", "返回顶部")} ↑</a></footer></body></html>\n'
    )
    return "\n".join(parts)
