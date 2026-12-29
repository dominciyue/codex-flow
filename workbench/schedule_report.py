"""Self-contained, script-free comparison of full-plan schedules."""

from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
from html import escape
from itertools import groupby

from . import capacity, graph

_CSS = """
*{box-sizing:border-box}
:root{color-scheme:dark;--bg:#0a1012;--panel:#111b1e;--line:#2a3b40;--text:#ecf5f4;
  --muted:#acc0c3;--mint:#9af2d0;--cyan:#a3e2f5}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.55 system-ui,sans-serif;
  font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
main{max-width:1120px;margin:auto;padding:40px clamp(16px,4vw,52px)}
h1,h2,p,ol{margin:0}
h1{font-size:clamp(2rem,5vw,3.4rem);letter-spacing:-.035em;line-height:1.18;margin:20px 0 10px}
h2,legend{font-size:1.18rem;font-weight:650;line-height:1.4;padding:0}
p,small{color:var(--muted)}
.brand,.summary,.top{display:flex;justify-content:space-between;align-items:center;
  flex-wrap:wrap;gap:8px 20px}
.brand{color:var(--muted);font-size:.78rem;letter-spacing:.12em;text-transform:uppercase}
.brand b{color:var(--mint)}
.brand b:before{content:"";display:inline-block;width:5px;height:13px;background:currentColor;
  transform:skew(-20deg);box-shadow:8px 0,16px 0;margin-right:26px;vertical-align:-1px}
.summary{justify-content:flex-start;margin:26px 0 32px;padding:16px 20px;
  border-left:3px solid var(--mint);background:var(--panel);border-radius:0 10px 10px 0}
.summary strong{color:var(--mint);font-size:1.15rem}
fieldset{border:0;padding:0;margin:0;min-width:0}
.switch{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;margin-top:14px}
input{position:absolute;width:1px;height:1px;clip-path:inset(50%);margin:0}
label{cursor:pointer;display:grid;gap:4px;align-content:start;padding:12px 14px;
  border:1px solid var(--line);border-radius:12px;background:var(--panel)}
label:hover{border-color:var(--cyan)}
label b{font-size:1.65rem;line-height:1.3}
label small{font-size:.84rem}
label span{font-size:.87rem;color:var(--cyan)}
input:checked+label{border-color:var(--mint);background:#16332c;box-shadow:inset 0 0 0 1px var(--mint)}
input:checked+label b{color:var(--mint)}
input:checked+label b:after{content:"✓";float:right;font-size:1.1rem}
input:focus-visible+label{outline:3px solid var(--cyan);outline-offset:3px}
.schedule{display:none;grid-column:1/-1}
.top{margin:26px 0 12px}
.top p{font-size:.92rem}
ol{list-style:none;padding:0;border-top:1px solid var(--line)}
li{display:grid;grid-template-columns:7rem 1fr;gap:12px;border-bottom:1px solid var(--line);
  padding:14px 0;break-inside:avoid}
li>span{font-size:.9rem;color:var(--muted);padding-top:8px}
.tasks,.index{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(min(100%,14rem),1fr))}
.tasks div,.index div{background:var(--panel);border-radius:7px;padding:9px 14px;min-width:0}
code{font:600 .9rem/1.6 ui-monospace,Consolas,monospace;color:var(--cyan)}
.tasks code,.index code{display:block;color:var(--mint)}
.compact code{align-self:center}
section{margin-top:30px}
section h2{margin-bottom:10px}
.chain,.pairs{line-height:2;color:var(--muted)}
.pairs div{border-top:1px solid var(--line);padding:6px 0}
footer{color:var(--muted);font-size:.9rem;margin-top:34px;border-top:1px solid var(--line);
  padding-top:18px}
@media(max-width:760px){
  .switch{grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
  main{padding-block:24px}
  label{padding:10px}
  li{grid-template-columns:5rem 1fr;gap:6px}
}
@media(max-width:420px){
  li{grid-template-columns:1fr}
  li>span{padding:0}
  label{padding:8px}
  label small,label span{font-size:.77rem}
}
@media print{
  :root{color-scheme:light;--bg:white;--panel:white;--text:#101519;--muted:#354448;
    --line:#b6c3c5;--mint:#075747;--cyan:#114c64}
  main{padding:0;max-width:none}
  body{font-size:10pt}
  h1{font-size:22pt;margin-block:8px}
  .summary{margin:12px 0;padding:5px 12px}
  .switch{display:block;margin:0}
  input,label,legend,.hint{display:none}
  fieldset{display:block}
  .top,h2{break-after:avoid}
  .top,section,footer{margin-top:12px}
  li{padding:4px 0;grid-template-columns:6rem 1fr}
  .tasks div,.index div{padding:3px 0;break-inside:avoid}
}
""" + "".join(f"#limit-{n}:checked~.s{n}{{display:block}}\n" for n in range(1, 7))

# Only this fixed stylesheet is executable as CSS, even when the file is forwarded.
_STYLE_HASH = b64encode(sha256(_CSS.encode()).digest()).decode()
_CSP = (
    "default-src 'none'; base-uri 'none'; form-action 'none'; script-src 'none'; "
    f"style-src 'sha256-{_STYLE_HASH}'"
)


def _waves(count: int, zh: bool) -> str:
    if zh:
        return f"{count} 批"
    return f"{count} wave" + ("s" if count != 1 else "")


def _rows(waves, cards, zh):
    for i, wave in enumerate(waves, 1):
        label = f"第 {i} 批" if zh else f"Wave {i:02}"
        if cards:
            items = "".join(cards[tid] for tid in wave)
            content = f'<div class="tasks">{items}</div>'
        else:
            content = "<code>" + " · ".join(map(escape, wave)) + "</code>"
        yield f"<li><span>{label}</span>{content}</li>"


def _conflicts(pairs, zh):
    if not pairs:
        return "<p>无文件冲突</p>" if zh else "<p>No file conflicts</p>"
    # The planner emits pairs in task order. Share the left ID for dense conflicts.
    rows = []
    for left, group in groupby(pairs, key=lambda pair: pair[0]):
        others = ", ".join(escape(right) for _, right in group)
        rows.append(f"<div><code>{escape(left)}</code> ↔ <code>{others}</code></div>")
    return '<div class="pairs">' + "".join(rows) + "</div>"


def render(plan: dict, language: str = "en") -> str:
    """Render validated IDs, short titles and aggregate scheduling data only."""
    report = capacity.analyze(plan)
    zh = language == "zh"
    lang = "zh-CN" if zh else "en"
    title = "并行排程报告" if zh else "Parallel schedule"
    current, best = report["current_limit"], report["best_limit"]
    fewest = _waves(report["min_waves"], zh)
    count = report["task_count"]
    total = f"{count} 个任务" if zh else f"{count} task" + ("s" if count != 1 else "")
    compact = count > 120
    cards = {}
    for task in plan["tasks"]:
        tid, name = task["id"], escape(graph._title(task["title"]))
        cards[tid] = f"<div><code>{escape(tid)}</code><bdi>{name}</bdi></div>"
    choices, panels = [], []
    groups = []
    for row in report["scenarios"]:
        n, peak = row["limit"], row["peak"]
        checked = " checked" if n == current else ""
        mark = []
        if n == current:
            mark.append("当前" if zh else "Current")
        if n == best:
            mark.append("推荐" if zh else "Suggested")
        waves = _waves(row["wave_count"], zh)
        choices.append(
            f'<input type="radio" name="limit" id="limit-{n}" value="{n}"{checked}>'
            f'<label for="limit-{n}"><b>{n}</b><small>{waves}</small>'
            f"<span>{' · '.join(mark)}</span></label>"
        )
        # Equal schedules share the full list, including long serial chains.
        for previous, limits in groups:
            if previous == row["waves"]:
                limits.append(n)
                break
        else:
            groups.append((row["waves"], [n]))
        heading = f"并行上限 {n}" if zh else f"Parallel limit {n}"
        detail = f"{waves} · 单批最多 {peak} 个任务" if zh else f"{waves} · Peak size {peak}"
        panels.append(
            f'<div class="schedule s{n}"><div class="top"><h2>{heading}</h2>'
            f"<p>{detail}</p></div></div>"
        )
    for schedule, limits in groups:
        classes = " ".join(f"s{n}" for n in limits)
        rows = "".join(_rows(schedule, None if compact else cards, zh))
        panels.append(f'<ol class="schedule {classes}">{rows}</ol>')

    chain = " → ".join(escape(tid) for tid in report["critical_path"])
    conflicts = report["conflicts"]
    index = ""
    if compact:
        index_title = "任务索引" if zh else "Task index"
        index = (
            f'<section><h2>{index_title}</h2><div class="index">'
            + "".join(cards.values())
            + "</div></section>"
        )
    intro = (
        "按完整计划排程，不计当前进度，不预测耗时。"
        if zh
        else "This full-plan comparison ignores current progress and makes no runtime estimate."
    )
    why = (
        f"达到最少 {fewest} 所需的最低并行上限。"
        if zh
        else f"The lowest limit that completes the plan in {fewest}."
    )
    note = (
        "转发前请检查任务 ID 和短标题是否含有敏感信息。"
        if zh
        else "Check task IDs and short titles for sensitive information before sharing."
    )
    hint = (
        "点击数字或用方向键切换，打印时只保留所选排程。"
        if zh
        else "Select a number or use the arrow keys. Only the selected schedule prints."
    )
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{_CSP}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Codex Flow</title>
<style>{_CSS}</style>
</head>
<body><main>
<header>
<div class="brand"><b>Codex Flow</b><span>{total}</span></div>
<h1>{title}</h1><p>{intro}</p>
<div class="summary"><strong>{"推荐上限" if zh else "Suggested limit"} {best}</strong>
<p>{why}</p></div>
</header>
<fieldset>
<legend>{"选择并行上限" if zh else "Choose a parallel limit"}</legend>
<p class="hint">{hint}</p>
<div class="switch{" compact" if compact else ""}">
{"".join(choices)}
{"".join(panels)}
</div></fieldset>
{index}
<section><h2>{"最长依赖链" if zh else "Longest dependency chain"}</h2>
<p class="chain"><code>{chain}</code></p></section>
<section><h2>{"文件冲突对" if zh else "File conflict pairs"} · {len(conflicts)}</h2>
{_conflicts(conflicts, zh)}</section>
<footer>{note}</footer>
</main></body>
</html>
"""
