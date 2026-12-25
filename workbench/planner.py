"""Validation and deterministic scheduling for Codex work plans."""

from __future__ import annotations

import re
from collections import defaultdict, deque
from heapq import heapify, heappop, heappush
from itertools import chain

_ID = re.compile(r"^[a-z][a-z0-9-]{0,47}$")
_ROLES = {"explore", "build", "verify", "research"}


def _bad(field: str, task: str | None = None) -> None:
    suffix = f"（任务 {task}）" if task else ""
    raise ValueError(f"字段 {field} 非法{suffix}")


def _path(p: object, field: str, task: str) -> str:
    if not isinstance(p, str) or not p or any(ord(c) < 32 for c in p):
        _bad(field, task)
    if p.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", p) or "\\" in p or ":" in p:
        _bad(field, task)
    parts = p.split("/")
    if any(
        not x.strip()
        or x.endswith((".", " "))
        or re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", x, re.I)
        for x in parts
    ) or any(c in p for c in '*?"<>|'):
        _bad(field, task)
    return p


def _overlap(a: str, b: str) -> bool:
    a, b = a.casefold(), b.casefold()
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
        _bad("language")
    for f in ("title", "goal"):
        if not isinstance(plan.get(f), str) or not plan[f].strip():
            _bad(f)
    mp = plan.get("max_parallel")
    if not isinstance(mp, int) or isinstance(mp, bool) or not 1 <= mp <= 6:
        _bad("max_parallel")
    ts = plan.get("tasks")
    if not isinstance(ts, list) or not ts:
        _bad("tasks")
    ids, names = set(), set()
    for t in ts:
        if not isinstance(t, dict):
            _bad("tasks")
        tid = t.get("id")
        if not isinstance(tid, str) or not _ID.fullmatch(tid) or tid in ids:
            _bad("id", str(tid))
        ids.add(tid)
        for f in ("title", "objective"):
            if not isinstance(t.get(f), str) or not t[f].strip():
                _bad(f, tid)
        if t["title"] in names:
            _bad("title", tid)
        names.add(t["title"])
        if not isinstance(t.get("role"), str) or t["role"] not in _ROLES:
            _bad("role", tid)
        for f in ("depends_on", "reads", "writes", "acceptance"):
            if not isinstance(t.get(f), list):
                _bad(f, tid)
        if not t["acceptance"] or not all(
            isinstance(x, str) and x.strip() for x in t["acceptance"]
        ):
            _bad("acceptance", tid)
        if t["role"] == "build" and not t["writes"]:
            _bad("writes", tid)
        if t["role"] != "build" and t["writes"]:
            _bad("writes", tid)
        for dep in t["depends_on"]:
            if not isinstance(dep, str) or dep == tid:
                _bad("depends_on", tid)
        if len(set(t["depends_on"])) != len(t["depends_on"]):
            _bad("depends_on", tid)
        for f in ("reads", "writes"):
            for p in t[f]:
                _path(p, f, tid)
            if len(set(x.casefold() for x in t[f])) != len(t[f]):
                _bad(f, tid)
    for t in ts:
        if not set(t["depends_on"]).issubset(ids):
            _bad("depends_on", t["id"])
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
        raise ValueError("字段 depends_on 非法（存在依赖环）")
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
        raise ValueError(f"字段 task_id 非法（任务 {task_id}）")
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
