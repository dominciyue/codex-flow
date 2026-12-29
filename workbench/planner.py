"""Validation and deterministic scheduling for Codex work plans."""

from __future__ import annotations

import re
from collections import defaultdict, deque
from heapq import heapify, heappop, heappush
from itertools import chain
from unicodedata import normalize

from .messages import PlanError

_ID = re.compile(r"^[a-z][a-z0-9-]{0,47}$")
_ROLES = {"explore", "build", "verify", "research"}


def _path(p: object, field: str, task: str, index: int | None = None) -> str:
    if not isinstance(p, str) or not p or any(ord(c) < 32 for c in p):
        raise PlanError(field, task, "path", index=index)
    if p.startswith("/") or any(c in p for c in '\\:*?"<>|'):
        raise PlanError(field, task, "path", index=index)
    parts = p.split("/")
    if any(
        not x.strip()
        or x.endswith((".", " "))
        or re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", x, re.I)
        for x in parts
    ):
        raise PlanError(field, task, "path_segment", index=index)
    return p


def _overlap(a: str, b: str) -> bool:
    # Treat canonically equivalent spellings as a possible collision across hosts.
    a, b = normalize("NFC", a).casefold(), normalize("NFC", b).casefold()
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def conflict(a: dict, b: dict) -> bool:
    return any(
        _overlap(x, y)
        for left, right in ((a, b), (b, a))
        for x in left.get("writes", ())
        for y in chain(right.get("reads", ()), right.get("writes", ()))
    )


def validate(plan: dict) -> None:
    _validated_topology(plan)


def _validated_topology(plan):
    if not isinstance(plan, dict):
        raise ValueError("计划必须是对象")
    if "language" in plan and plan["language"] not in ("en", "zh"):
        raise PlanError("language")
    for f in ("title", "goal"):
        if not isinstance(plan.get(f), str) or not plan[f].strip():
            raise PlanError(f, code="text")
    mp = plan.get("max_parallel")
    if not isinstance(mp, int) or isinstance(mp, bool) or not 1 <= mp <= 6:
        raise PlanError("max_parallel")
    ts = plan.get("tasks")
    if not isinstance(ts, list) or not ts:
        raise PlanError("tasks")
    ids, names = set(), {}
    for i, t in enumerate(ts):
        if not isinstance(t, dict):
            raise PlanError("tasks", index=i)
        tid = t.get("id")
        if not isinstance(tid, str) or not _ID.fullmatch(tid):
            raise PlanError("id", index=i)
        if tid in ids:
            raise PlanError("id", tid, "duplicate_id", index=i)
        ids.add(tid)
        for f in ("title", "objective"):
            if not isinstance(t.get(f), str) or not t[f].strip():
                raise PlanError(f, tid, "text")
        if t["title"] in names:
            raise PlanError("title", tid, "duplicate_title", ref=names[t["title"]])
        names[t["title"]] = tid
        if not isinstance(t.get("role"), str) or t["role"] not in _ROLES:
            raise PlanError("role", tid)
        for f in ("depends_on", "reads"):
            if not isinstance(t.get(f), list):
                raise PlanError(f, tid, "list")
        if (
            not isinstance(t.get("acceptance"), list)
            or not t["acceptance"]
            or not all(isinstance(x, str) and x.strip() for x in t["acceptance"])
        ):
            raise PlanError("acceptance", tid)
        if t["role"] == "build":
            if not isinstance(t.get("writes"), list) or not t["writes"]:
                raise PlanError("writes", tid, "build_writes")
        elif t.get("writes") != []:
            raise PlanError("writes", tid, "readonly_writes")
        deps = set()
        for j, dep in enumerate(t["depends_on"]):
            if not isinstance(dep, str) or not _ID.fullmatch(dep):
                raise PlanError("depends_on", tid, "dependency", index=j)
            if dep == tid:
                raise PlanError("depends_on", tid, "self_dependency")
            if dep in deps:
                raise PlanError("depends_on", tid, "duplicate_dependency", ref=dep)
            deps.add(dep)
        for f in ("reads", "writes"):
            paths = set()
            for j, p in enumerate(t[f]):
                key = _path(p, f, tid, j).casefold()
                if key in paths:
                    raise PlanError(f, tid, "duplicate_path", index=j)
                paths.add(key)
    for t in ts:
        for dep in t["depends_on"]:
            if dep not in ids:
                raise PlanError("depends_on", t["id"], "unknown_dependency", ref=dep)
    return _topology(ts)


def _topology(ts):
    graph = {t["id"]: t["depends_on"] for t in ts}
    indeg = {k: len(v) for k, v in graph.items()}
    out = defaultdict(list)
    for k, ds in graph.items():
        for d in ds:
            out[d].append(k)
    q = deque(k for k in graph if indeg[k] == 0)
    seen = []
    while q:
        k = q.popleft()
        seen.append(k)
        for n in out[k]:
            indeg[n] -= 1
            if indeg[n] == 0:
                q.append(n)
    if len(seen) != len(graph):
        # Each remaining task has an unresolved dependency. Following one per
        # task reaches a cycle, possibly after a chain of blocked dependents.
        node = next(k for k in graph if indeg[k])
        positions = {}
        trail = []
        while node not in positions:
            positions[node] = len(trail)
            trail.append(node)
            node = next(d for d in graph[node] if indeg[d])
        cycle = (*trail[positions[node] :], node)
        raise PlanError("depends_on", node, "cycle", cycle=cycle)
    return seen, out


def waves(plan: dict) -> list[list[str]]:
    result, _, _ = _waves_data(plan)
    return result


def _waves_data(plan):
    topo, children = _validated_topology(plan)
    ts = plan["tasks"]
    by = {t["id"]: t for t in ts}
    order = {tid: i for i, tid in enumerate(by)}
    depth = {}
    for k in reversed(topo):
        depth[k] = 1 + max((depth[n] for n in children[k]), default=0)
    counts = {k: len(by[k]["depends_on"]) for k in by}
    has_writes = any(t["writes"] for t in ts)
    available = [(-depth[k], order[k], k) for k in counts if not counts[k]]
    heapify(available)
    result = []
    while available:
        wave = []
        deferred = []
        while available and len(wave) < plan["max_parallel"]:
            entry = heappop(available)
            k = entry[2]
            if has_writes and any(conflict(by[k], by[j]) for j in wave):
                deferred.append(entry)
                continue
            wave.append(k)
        result.append(wave)
        for entry in deferred:
            heappush(available, entry)
        for k in wave:
            for n in children[k]:
                counts[n] -= 1
                if not counts[n]:
                    heappush(available, (-depth[n], order[n], n))
    return result, by, order


def brief(plan: dict, task_id: str) -> str:
    validate(plan)
    t = next((task for task in plan["tasks"] if task["id"] == task_id), None)
    if t is None:
        safe_id = task_id if isinstance(task_id, str) and _ID.fullmatch(task_id) else None
        raise PlanError("task_id", safe_id)
    lines = [
        f"# 任务简报：{t['title']}",
        "",
        f"- 目标：{t['objective']}",
        f"- 文件边界：读取 `{', '.join(t['reads']) or '无'}`；写入 `{', '.join(t['writes']) or '无'}`",
        f"- 依赖：{', '.join(t['depends_on']) or '无'}",
        "- 交付：完成目标并保留可核验的变更/报告",
        f"- 验收：{'；'.join(t['acceptance'])}",
        "- 避免重做：先检查依赖产物与现有改动，不重复已完成工作。",
        "- 证据回报：说明事实、`file:line`/符号名、测试命令与结果；不确定处明确标注。",
    ]
    return "\n".join(lines)


def _conflicts(ts, by, ws):
    writers = [i for i, task in enumerate(ts) if task["writes"]]
    if not writers:
        return []
    # A bit mask represents transitive dependencies without allocating one
    # Python set per edge on long chains.
    bit = {task["id"]: 1 << i for i, task in enumerate(ts)}
    reachable = {}
    for k in chain.from_iterable(ws):
        reachable[k] = 0
        for d in by[k]["depends_on"]:
            reachable[k] |= reachable[d] | bit[d]
    conflicts = []
    for i, a in enumerate(ts):
        # Keep input order, considering only pairs with at least one writer.
        candidates = range(i + 1, len(ts)) if a["writes"] else writers
        for j in candidates:
            if j <= i:
                continue
            b = ts[j]
            if (
                not (reachable[b["id"]] & bit[a["id"]])
                and not (reachable[a["id"]] & bit[b["id"]])
                and conflict(a, b)
            ):
                conflicts.append([a["id"], b["id"]])
    return conflicts


def analyze(plan: dict) -> dict:
    ws, by, order = _waves_data(plan)
    ts = plan["tasks"]
    longest = {}
    prev = {}
    for k in chain.from_iterable(ws):
        ds = by[k]["depends_on"]
        prev[k] = max(ds, key=lambda d: (longest[d], -order[d]), default=None)
        longest[k] = longest.get(prev[k], 0) + 1
    k = max(by, key=longest.get)
    cp = []
    while k:
        cp.append(k)
        k = prev[k]
    cp.reverse()
    # A path through every task leaves no independent pair to report.
    conflicts = [] if len(cp) == len(ts) else _conflicts(ts, by, ws)
    return {
        "waves": ws,
        "critical_path": cp,
        "conflicts": conflicts,
        "task_count": len(ts),
    }
