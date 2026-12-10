"""Build and query a small local BM25 index from the extracted PDF manifest."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

TOKEN_RE = re.compile(r"[a-z0-9]+(?:['-][a-z0-9]+)?", re.IGNORECASE)
SECTION_RE = re.compile(
    r"^(?:(?:Chapter\s+)?\d+(?:\.\d+)*\s+.{2,100}|Appendix\s+[A-Z].{0,100})$",
    re.I,
)


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_RE.findall(text)]


def _split_text(text: str, max_chars: int, overlap: int) -> list[str]:
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if p.strip()]
    # PDF extraction often joins lines inside paragraphs, so split on sentence boundaries too.
    sentences = [
        sentence.strip()
        for paragraph in paragraphs
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph)
        if sentence.strip()
    ]
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            long_chunks = _split_long_sentence(sentence, max_chars, overlap)
            chunks.extend(long_chunks[:-1])
            current = long_chunks[-1]
            continue
        if current and len(current) + len(sentence) + 1 > max_chars:
            chunks.append(current)
            room_for_overlap = max(0, max_chars - len(sentence) - 1)
            tail_start = max(0, len(current) - min(overlap, room_for_overlap))
            tail = current[tail_start:].lstrip()
            if tail_start and current[tail_start - 1] != " ":
                first_space = tail.find(" ")
                tail = tail[first_space + 1:] if first_space >= 0 else ""
            current = f"{tail} {sentence}".strip()
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


def _split_long_sentence(sentence: str, max_chars: int, overlap: int) -> list[str]:
    """Split long sentences at word boundaries, retaining a small overlap."""
    chunks = []
    current: list[str] = []
    for word in sentence.split():
        if len(word) > max_chars:
            if current:
                chunks.append(" ".join(current))
                current = []
            chunks.extend(word[start:start + max_chars] for start in range(0, len(word), max_chars))
            continue

        if current and len(" ".join([*current, word])) > max_chars:
            chunks.append(" ".join(current))
            overlap_words = []
            overlap_length = 0
            for previous in reversed(current):
                added_length = len(previous) + bool(overlap_words)
                if overlap_length + added_length > overlap:
                    break
                overlap_words.insert(0, previous)
                overlap_length += added_length
            current = overlap_words
            while current and len(" ".join([*current, word])) > max_chars:
                current.pop(0)
        current.append(word)
    if current:
        chunks.append(" ".join(current))
    return chunks


def make_chunks(
    manifest: dict[str, Any],
    max_chars: int = 1200,
    overlap: int = 160,
) -> list[dict[str, Any]]:
    if max_chars < 200 or overlap < 0 or overlap >= max_chars:
        raise ValueError("max_chars must be >= 200 and overlap must be between 0 and max_chars")
    chunks: list[dict[str, Any]] = []
    for page_data in manifest.get("pages", []):
        page = int(page_data["page"])
        section = ""
        page_text = page_data.get("text", "")
        for part in re.split(r"\n+", page_text):
            line = " ".join(part.split())
            if SECTION_RE.match(line):
                section = line
        text_chunks = _split_text(page_text, max_chars, overlap)
        for part_number, content in enumerate(text_chunks, start=1):
            if len(tokenize(content)) >= 3:
                chunks.append({
                    "id": f"p{page}-text-{part_number}",
                    "page": page,
                    "section": section or None,
                    "kind": "text",
                    "content": content,
                })
        for table_number, table in enumerate(page_data.get("tables", []), start=1):
            rows = table.get("rows", [])
            content = "\n".join(
                " | ".join(str(cell).strip() for cell in row if cell is not None)
                for row in rows
            )
            content = content.strip()
            if content:
                chunks.append({
                    "id": f"p{page}-table-{table_number}",
                    "page": page,
                    "section": section or None,
                    "kind": "table",
                    "label": table.get("label"),
                    "content": content,
                })
        for figure_number, figure in enumerate(page_data.get("figures", []), start=1):
            content = " ".join(filter(None, [
                figure.get("section"),
                figure.get("caption"),
                figure.get("description"),
            ]))
            if content.strip():
                chunks.append({
                    "id": f"p{page}-figure-{figure_number}",
                    "page": page,
                    "section": figure.get("section") or section or None,
                    "kind": "figure",
                    "label": figure.get("label"),
                    "content": content.strip(),
                })
    return chunks


def build_index(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    postings: dict[str, dict[int, int]] = {}
    lengths: list[int] = []
    for doc_id, chunk in enumerate(chunks):
        counts = Counter(tokenize(chunk["content"]))
        lengths.append(sum(counts.values()))
        for token, count in counts.items():
            postings.setdefault(token, {})[doc_id] = count
    return {"version": 1, "chunks": chunks, "lengths": lengths, "postings": postings}


def search(index: dict[str, Any], query: str, limit: int = 5) -> list[dict[str, Any]]:
    terms = tokenize(query)
    if not terms or limit <= 0:
        return []
    chunks = index["chunks"]
    postings = index["postings"]
    lengths = index["lengths"]
    n_docs = len(chunks)
    avg_length = sum(lengths) / n_docs if n_docs else 0
    scores: Counter[int] = Counter()
    k1, b = 1.5, 0.75
    for term in terms:
        raw_docs = postings.get(term, {})
        if not raw_docs:
            continue
        # JSON object keys are strings; normalize them after loading the persisted index.
        docs = {int(doc_id): frequency for doc_id, frequency in raw_docs.items()}
        idf = math.log(1 + (n_docs - len(docs) + 0.5) / (len(docs) + 0.5))
        for doc_id, frequency in docs.items():
            norm = frequency + k1 * (
                1 - b + b * lengths[doc_id] / avg_length
            ) if avg_length else frequency
            scores[doc_id] += idf * frequency * (k1 + 1) / norm
    ranked = sorted(
        scores,
        key=lambda doc_id: (-scores[doc_id], chunks[doc_id]["page"], doc_id),
    )[:limit]
    return [{**chunks[doc_id], "score": round(scores[doc_id], 4)} for doc_id in ranked]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    build = subparsers.add_parser("build", help="Build the local search index")
    build.add_argument("--manifest", type=Path, default=Path("data/processed/manifest.json"))
    build.add_argument("--output", type=Path, default=Path("data/index/index.json"))
    build.add_argument("--chunk-size", type=int, default=1200)
    build.add_argument("--overlap", type=int, default=160)
    query = subparsers.add_parser("search", help="Search the local index")
    query.add_argument("query", nargs="+")
    query.add_argument("--index", type=Path, default=Path("data/index/index.json"))
    query.add_argument("--limit", type=int, default=5)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.command == "build":
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        chunks = make_chunks(manifest, args.chunk_size, args.overlap)
        index = build_index(chunks)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        print(f"Indexed {len(chunks)} chunks: {args.output}")
    else:
        index = json.loads(args.index.read_text(encoding="utf-8"))
        for result in search(index, " ".join(args.query), args.limit):
            print(
                f"[p. {result['page']} | {result['kind']} | {result['score']}] "
                f"{result['content']}\n"
            )
