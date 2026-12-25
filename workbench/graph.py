"""Export a validated plan and its full workflow snapshot as a dependency graph."""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import pairwise

from . import planner, state

_FILLS = {
    "ready": "#ccfbf1",
    "pending": "#f1f5f9",
    "running": "#dbeafe",
    "blocked": "#fee2e2",
    "done": "#dcfce7",
}
_LEGEND = "Thick lines show the critical path"
_TITLE_LIMIT = 72
# Cover both hierarchical and opaque URIs, plus scheme-less hosts and email.
_LINK = re.compile(
    r"(?:[a-z][a-z0-9.+-]{0,31}:(?=[^:\s])|//|www\."
    r"|(?<![\w.+-])(?:[\w.+-]+@)?(?:[\w-]+\.)+[a-z]{2,63}\b)\S*",
    re.IGNORECASE,
)
# Quoted Mermaid labels can still interpret entities, directives and HTML.
_MERMAID_TEXT = str.maketrans('"`\\#%&<>', "＂｀＼＃％＆＜＞")


@dataclass(frozen=True)
class _Node:
    name: str
    tid: str
    title: str
    status: str
    critical: bool


def _title(text: str) -> str:
    # Drop invisible formatting controls before looking for link-like text.
    text = "".join(c for c in text if c.isprintable() or c.isspace())
    text = _LINK.sub("…", " ".join(text.split()))
    if len(text) > _TITLE_LIMIT:
        return text[: _TITLE_LIMIT - 1] + "…"
    return text or "…"


def _mermaid(nodes, edges):
    lines = ["flowchart TD"]
    for node in nodes:
        title = node.title.translate(_MERMAID_TEXT)
        lines.append(f'    {node.name}["{node.tid} · {node.status} · {title}"]')
        lines.append(
            f"    style {node.name} fill:{_FILLS[node.status]},color:#172033,"
            f"stroke:#475569,stroke-width:{3 if node.critical else 1}px"
        )
    for source, target, critical in edges:
        arrow = "==>" if critical else "-->"
        lines.append(f"    {source} {arrow} {target}")
    lines.append(f'    legend["{_LEGEND}"]')
    return "\n".join(lines) + "\n"


def _dot(nodes, edges):
    lines = [
        "digraph tasks {",
        f'    graph [label="{_LEGEND}"];',
        '    node [shape=box, style=filled, color="#475569", fontcolor="#172033"];',
    ]
    for node in nodes:
        title = node.title.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(
            f'    {node.name} [label="{node.tid} · {node.status}\\n{title}", '
            f'fillcolor="{_FILLS[node.status]}", penwidth={3 if node.critical else 1}];'
        )
    for source, target, critical in edges:
        style = " [penwidth=3]" if critical else ""
        lines.append(f"    {source} -> {target}{style};")
    return "\n".join([*lines, "}", ""])


def render(plan: dict, snapshot: dict, *, format: str = "mermaid") -> str:
    """Return newline-terminated source using the same status and path rules as the CLI."""
    if format not in ("mermaid", "markdown", "dot"):
        raise ValueError("Expected graph format mermaid, markdown or dot")

    path = planner.analyze(plan)["critical_path"]
    statuses = state.statuses(plan, snapshot)
    critical_nodes = set(path)
    critical_edges = set(pairwise(path))
    # Keep user text out of identifiers, even for valid task IDs such as "end".
    names = {task["id"]: f"n{i}" for i, task in enumerate(plan["tasks"])}
    nodes, edges = [], []
    for task in plan["tasks"]:
        tid = task["id"]
        nodes.append(
            _Node(names[tid], tid, _title(task["title"]), statuses[tid], tid in critical_nodes)
        )
        for dep in task["depends_on"]:
            edges.append((names[dep], names[tid], (dep, tid) in critical_edges))

    if format == "dot":
        return _dot(nodes, edges)
    diagram = _mermaid(nodes, edges)
    if format == "mermaid":
        return diagram
    lines = [f"```mermaid\n{diagram}```", "", "### Task status", ""]
    for node in nodes:
        title = node.title.replace("`", "｀")
        lines.append(f"- `{node.tid}` **{node.status}** · `{title}`")
    return "\n".join(lines) + "\n"
