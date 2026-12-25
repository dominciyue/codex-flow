"""Offline, reproducible retrieval and evaluation lab (Python 3.11 stdlib only)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from workbench.experiments import compare  # noqa: E402


QUERIES = [
    ("如何评估RAG的检索和生成", {"retrieval-eval", "rag-grounding"}),
    ("上下文压缩时应该保留什么", {"context-compaction"}),
    ("火星殖民火箭燃料配方", set()),  # 合成不可回答样本
]


def chars(text: str) -> set[str]:
    return {c for c in text if not c.isspace() and c.isalnum()}


def retrieve(notes: list[dict], query: str, rerank: bool) -> list[tuple[int, str]]:
    q = chars(query)
    scored = []
    for note in notes:
        title, body = note["title"], note["body"]
        score = len(q & chars(title + body))
        if rerank:
            score = score * 10 + 3 * len(q & chars(title)) + len(q & chars(note["summary"]))
        scored.append((score, note["id"]))
    if not any(len(q & chars(note["title"])) >= 2 for note in notes):
        return []
    return [(score, ident) for score, ident in sorted(scored, reverse=True)[:2]]


def main() -> None:
    path = ROOT / "library" / "notes.json"
    notes = json.loads(path.read_text(encoding="utf-8"))
    assert len(notes) == 11, f"expected 11 notes, got {len(notes)}"
    rows = []
    observations = []
    for query, gold in QUERIES:
        for variant, rerank in (("baseline", False), ("candidate", True)):
            hits = retrieve(notes, query, rerank)
            ids = {ident for _, ident in hits}
            passed = bool(gold & ids) if gold else not ids
            rows.append(
                {
                    "case": query,
                    "variant": variant,
                    "seconds": 0,
                    "tokens": 0,  # no model invocation
                    "passed": passed,
                    "retries": 0,
                }
            )
            observations.append((query, variant, hits, passed))
    result = compare(rows)
    assert result["cases"] == 3
    assert result["baseline"]["tokens"] == result["candidate"]["tokens"]
    print("读取笔记: 11 条；离线词项检索，无模型调用、无文件写入")
    for query, variant, hits, passed in observations:
        print(f"{variant} | {query} | top2={[x[1] for x in hits]} | passed={passed}")
    print("配对比较:", json.dumps(result, ensure_ascii=False, sort_keys=True))
    print("限制：3 个小样本（含1个合成不可回答问题），结果不代表真实模型效果。")


if __name__ == "__main__":
    main()
