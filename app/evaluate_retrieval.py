"""Run a small reproducible retrieval and refusal evaluation against the index."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.build_index import search
from app.main import _relevant_results

RETRIEVAL_CASES = [
    {"question": "How does cross-validation work?", "expected_pages": [25]},
    {
        "question": "What is the difference between regression and classification?",
        "expected_pages": [16, 21],
    },
    {"question": "How does gradient descent work?", "expected_pages": [13]},
    {"question": "What is overfitting?", "expected_pages": [17]},
    {"question": "How does a decision tree split examples?", "expected_pages": [33]},
    {"question": "How are classifiers evaluated with ROC curves?", "expected_pages": [27]},
]
UNSUPPORTED_CASES = [
    "What is the capital of France?",
    "Who wrote Hamlet?",
]


def evaluate(index: dict[str, Any], limit: int = 5) -> dict[str, Any]:
    rows = []
    for case in RETRIEVAL_CASES:
        results = search(index, case["question"], limit)
        pages = list(dict.fromkeys(result["page"] for result in results))
        hits = sorted(set(pages) & set(case["expected_pages"]))
        rows.append({**case, "retrieved_pages": pages, "hits": hits, "passed": bool(hits)})

    refusal_rows = []
    for question in UNSUPPORTED_CASES:
        results = search(index, question, limit)
        should_refuse = not _relevant_results(question, results)
        refusal_rows.append({"question": question, "refused": should_refuse})

    return {
        "chunk_count": len(index["chunks"]),
        "retrieval": rows,
        "retrieval_passed": sum(row["passed"] for row in rows),
        "refusals": refusal_rows,
        "refusals_passed": sum(row["refused"] for row in refusal_rows),
    }


def render_report(results: dict[str, Any], limit: int) -> str:
    total = len(results["retrieval"])
    refusal_total = len(results["refusals"])
    all_passed = (
        results["retrieval_passed"] == total
        and results["refusals_passed"] == refusal_total
    )
    lines = [
        "# Retrieval evaluation report",
        "",
        f"Generated: {datetime.now(timezone.utc).date().isoformat()}",
        "",
        "## Summary",
        "",
        f"- Indexed chunks: {results['chunk_count']}",
        f"- Retrieval hit@{limit}: {results['retrieval_passed']}/{total}",
        f"- Unsupported-query refusal checks: {results['refusals_passed']}/{refusal_total}",
        f"- Overall: {'PASS' if all_passed else 'NEEDS REVIEW'}",
        "",
        "## Retrieval cases",
        "",
        "| Question | Expected page(s) | Retrieved page(s) | Result |",
        "| --- | --- | --- | --- |",
    ]
    for row in results["retrieval"]:
        lines.append(
            f"| {row['question']} | {', '.join(map(str, row['expected_pages']))} "
            f"| {', '.join(map(str, row['retrieved_pages'])) or 'none'} "
            f"| {'PASS' if row['passed'] else 'MISS'} |"
        )
    lines.extend([
        "",
        "## Refusal checks",
        "",
        "| Unsupported question | Refused |",
        "| --- | --- |",
    ])
    for row in results["refusals"]:
        lines.append(f"| {row['question']} | {'PASS' if row['refused'] else 'FAIL'} |")
    lines.extend([
        "",
        "## Scope and limitations",
        "",
        "This is a small curated BM25 retrieval spot-check against expected PDF pages. "
        "It checks whether at least one expected page appears in the top results and "
        "whether two unrelated questions are rejected by the topical-evidence gate. "
        "It does not evaluate Gemini answer accuracy, citation correctness inside generated prose, "
        "calculation reasoning based on book formulas, or broad question coverage.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=Path("data/index/index.json"))
    parser.add_argument("--output", type=Path, default=Path("docs/evaluation-report.md"))
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    index = json.loads(args.index.read_text(encoding="utf-8"))
    results = evaluate(index, args.limit)
    report = render_report(results, args.limit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(report)
    all_passed = (
        results["retrieval_passed"] == len(results["retrieval"])
        and results["refusals_passed"] == len(results["refusals"])
    )
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
