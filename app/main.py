"""FastAPI app for asking evidence-based questions about the reference PDF."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.build_index import search

load_dotenv()


def _load_index() -> dict[str, Any] | None:
    index_path = Path(os.getenv("INDEX_PATH", "data/index/index.json"))
    if not index_path.is_file():
        return None
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
        if index.get("version") != 1 or not all(key in index for key in ("chunks", "lengths", "postings")):
            raise ValueError("unsupported or incomplete index format")
        return index
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise RuntimeError(f"Could not load search index at {index_path}: {exc}") from exc


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.search_index = _load_index()
    except RuntimeError as exc:
        app.state.search_index = None
        app.state.index_error = str(exc)
    else:
        app.state.index_error = None
    yield


app = FastAPI(title="PDF RAG Chatbot", version="0.1.0", lifespan=lifespan)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)


class Source(BaseModel):
    page: int
    kind: str
    label: str | None = None
    section: str | None = None
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.get("/health")
def health() -> dict[str, Any]:
    index = getattr(app.state, "search_index", None)
    return {"status": "ok" if index else "not_ready", "index_chunks": len(index["chunks"]) if index else 0}


def _generate_answer(question: str, results: list[dict[str, Any]]) -> str:
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    if provider != "gemini":
        raise HTTPException(status_code=503, detail=f"Unsupported LLM_PROVIDER: {provider}")
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if not api_key or api_key == "replace-with-your-key":
        raise HTTPException(status_code=503, detail="LLM_API_KEY is not configured")
    model = os.getenv("LLM_MODEL", "gemini-3.8-flash").strip()
    excerpts = "\n\n".join(
        f"[p. {item['page']}] {item.get('section') or item['kind']}: {item['content']}"
        for item in results
    )
    prompt = (
        "Answer the user's question using only the supplied excerpts from a book. "
        "If they do not contain enough evidence, say that the book does not provide enough information. "
        "Cite each factual claim with its page in the form [p. 12]. Do not invent citations. "
        "Keep the answer concise.\n\n"
        f"EXCERPTS:\n{excerpts}\n\nQUESTION:\n{question}"
    )
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            body = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Do not echo provider response bodies, which may contain request metadata.
        raise HTTPException(status_code=502, detail=f"LLM provider returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError) as exc:
        raise HTTPException(status_code=502, detail="Could not reach the LLM provider") from exc
    except (json.JSONDecodeError, UnicodeDecodeError, KeyError, IndexError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="LLM provider returned an invalid response") from exc
    try:
        return body["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="LLM provider returned no answer") from exc


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    index = getattr(app.state, "search_index", None)
    if index is None:
        detail = getattr(app.state, "index_error", None) or "Search index is missing; run python -m app.build_index build"
        raise HTTPException(status_code=503, detail=detail)
    results = search(index, request.question, request.top_k)
    if not results:
        return AskResponse(
            answer="I could not find relevant information about this question in the reference book.",
            sources=[],
        )
    answer = _generate_answer(request.question, results)
    sources = [
        Source(page=item["page"], kind=item["kind"], label=item.get("label"),
               section=item.get("section"), score=item["score"])
        for item in results
    ]
    return AskResponse(answer=answer, sources=sources)
