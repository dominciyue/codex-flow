"""Count rollout events without exposing prompts, identifiers or raw logs."""

from __future__ import annotations

import math
import json
from pathlib import Path

_FIELDS = (
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)
_ZERO = (0,) * 5


def _usage(rec):
    payload = rec.get("event_msg", rec)
    if not isinstance(payload, dict):
        return None
    payload = payload.get("payload", payload)
    if not isinstance(payload, dict) or payload.get("type") not in (
        None,
        "token_count",
    ):
        return None
    info = payload.get("info") or payload
    if not isinstance(info, dict):
        return None
    for key in ("total_token_usage", "last_token_usage", "token_usage"):
        item = info.get(key)
        if not isinstance(item, dict) or not any(f in item for f in _FIELDS):
            continue
        values = [item.get(k, 0) for k in _FIELDS]
        if any(type(x) is not int or x < 0 for x in values):
            raise ValueError
        if not values[4]:
            values[4] = values[0] + values[2]
        return key == "total_token_usage", tuple(values)
    return None


def summarize(paths: list[Path]) -> dict:
    """Prefer cumulative counters; use deltas until a new snapshot supersedes them."""
    if not paths:
        raise ValueError("请选择至少一个日志文件")
    warnings = [
        "按会话累计快照估算，缓存和推理为分项，不另加到总量。模型显示会话中最后记录的型号。"
    ]
    sessions = []
    skipped = events = resets = 0
    seen = set()
    ids = set()
    for raw in paths:
        path = Path(raw).resolve()
        if path in seen:
            warnings.append("跳过重复路径")
            continue
        seen.add(path)
        if not path.is_file():
            raise ValueError(f"无效文件：{path.name}")
        model = sid = ""
        base = last = extra = _ZERO
        count = bad = reset = 0
        prev_delta = None
        try:
            with path.open("rb") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        rec = json.loads(line)
                        if not isinstance(rec, dict):
                            raise ValueError
                        for kind in ("session_meta", "turn_context"):
                            info = (
                                rec.get("payload") if rec.get("type") == kind else rec.get(kind)
                            )
                            if not isinstance(info, dict):
                                continue
                            if kind == "session_meta":
                                sid = str(info.get("id") or sid)
                            if isinstance(info.get("model"), str):
                                model = info["model"][:100]
                        result = _usage(rec)
                    except (ValueError, UnicodeError, RecursionError):
                        bad += 1
                        continue
                    if result is None:
                        continue
                    cumulative, now = result
                    if cumulative:
                        if now[4] < last[4]:
                            base = tuple(a + b + c for a, b, c in zip(base, last, extra))
                            reset += 1
                        last = now
                        extra = _ZERO
                        prev_delta = None
                    else:
                        stamp = rec.get("timestamp")
                        if stamp and prev_delta == (stamp, now):
                            continue
                        prev_delta = (stamp, now)
                        extra = tuple(a + b for a, b in zip(extra, now))
                    count += 1
        except OSError as exc:
            raise ValueError(f"无法读取：{path.name}") from exc
        if sid and sid in ids:
            raise ValueError("多个文件来自同一会话，请只选最完整的一个")
        if sid:
            ids.add(sid)
        events += count
        skipped += bad
        resets += reset
        values = [a + b + c for a, b, c in zip(base, last, extra)]
        sessions.append(
            dict(name=path.name, model=model, events=count, **dict(zip(_FIELDS, values)))
        )
    if resets:
        warnings.append(f"累计总量下降 {resets} 次，按重置处理。日志乱序可能导致高估。")
    if skipped:
        warnings.append(f"跳过 {skipped} 行无效数据")
    if not events:
        warnings.append("未识别到 token_count 事件")
    return dict(
        files=len(sessions),
        events=events,
        skipped_lines=skipped,
        resets=resets,
        duplicate_paths=len(paths) - len(seen),
        sessions=sessions,
        warnings=warnings,
        **{key: sum(s[key] for s in sessions) for key in _FIELDS},
    )


def localize(summary, language):
    """Render warnings without parsing the source logs again on a language switch."""
    if language != "en":
        return summary
    notices = [
        "Totals use session snapshots. Cached and reasoning tokens are already included. The model is the last one recorded."
    ]
    if summary["duplicate_paths"]:
        notices.append("Duplicate paths were skipped.")
    if summary["resets"]:
        notices.append(
            f"Counter resets: {summary['resets']}. Out-of-order records may inflate totals."
        )
    if summary["skipped_lines"]:
        notices.append(f"Skipped {summary['skipped_lines']} invalid lines.")
    if not summary["events"]:
        notices.append("No token_count events found.")
    return dict(summary, warnings=notices)


def estimate_hourly_consumption(before: float, after: float, hours: float) -> float:
    if not (0 <= after <= before <= 100 and math.isfinite(hours) and hours > 0):
        raise ValueError("请使用同一周内递减的剩余百分比和正时间间隔")
    return (before - after) / hours


def estimate_remaining_hours(current: float, target: float, per_hour: float) -> float:
    if not (
        0 <= current <= 100 and 0 <= target <= 100 and math.isfinite(per_hour) and per_hour > 0
    ):
        raise ValueError("百分比或消耗速率无效")
    return max(0.0, current - target) / per_hour
