"""Paired workflow benchmark comparison, using only the standard library."""

from __future__ import annotations
import math
from numbers import Real
from typing import Any

_VARIANTS = {"baseline", "candidate"}
_FIELDS = {"case", "variant", "seconds", "tokens", "passed", "retries"}


def _fail(message: str) -> None:
    raise ValueError(f"格式错误：{message}")


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        _fail(f"{name} 必须是数字")
    value = float(value)
    if not math.isfinite(value) or value < 0:
        _fail(f"{name} 必须是非负有限数字")
    return value


def _integer(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        _fail(f"{name} 必须是非负整数")
    return value


def compare(rows: list[dict]) -> dict:
    """Validate paired rows and return aggregate candidate-minus-baseline deltas."""
    if not isinstance(rows, list) or not rows:
        _fail("rows 必须是非空列表")
    seen: dict[str, set[str]] = {}
    totals = {v: {"seconds": 0.0, "tokens": 0, "passed": 0, "retries": 0} for v in _VARIANTS}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            _fail(f"第 {index + 1} 项必须是对象")
        if set(row) != _FIELDS:
            _fail(f"第 {index + 1} 项字段不符合要求")
        case, variant = row["case"], row["variant"]
        if not isinstance(case, str) or not case:
            _fail("case 必须是非空字符串")
        if not isinstance(variant, str) or variant not in _VARIANTS:
            _fail("variant 必须为 baseline 或 candidate")
        if variant in seen.get(case, set()):
            _fail(f"case {case!r} 存在重复变体")
        seen.setdefault(case, set()).add(variant)
        totals[variant]["seconds"] += _number(row["seconds"], "seconds")
        totals[variant]["tokens"] += _integer(row["tokens"], "tokens")
        if not isinstance(row["passed"], bool):
            _fail("passed 必须是布尔值")
        totals[variant]["passed"] += int(row["passed"])
        totals[variant]["retries"] += _integer(row["retries"], "retries")
    for case, variants in seen.items():
        if variants != _VARIANTS:
            _fail(f"case {case!r} 缺少配对变体")
    for total in totals.values():
        if total["seconds"].is_integer():
            total["seconds"] = int(total["seconds"])
    base, cand = totals["baseline"], totals["candidate"]
    delta = {key: cand[key] - base[key] for key in base}
    delta["seconds"] = round(delta["seconds"], 9)
    regressions, improvements = [], []
    for key in ("seconds", "tokens", "passed", "retries"):
        if (delta[key] > 0 and key != "passed") or (delta[key] < 0 and key == "passed"):
            regressions.append(key)
        if (delta[key] < 0 and key != "passed") or (delta[key] > 0 and key == "passed"):
            improvements.append(key)
    return {
        "cases": len(seen),
        "baseline": base,
        "candidate": cand,
        "delta": delta,
        "regressions": regressions,
        "improvements": improvements,
        "warnings": [],
    }
