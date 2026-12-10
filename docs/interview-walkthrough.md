# Interview walkthrough

## 3-minute demo

1. Explain the problem: answer questions from one reference PDF and show where each answer came from.
2. Run `python -m app.build_index search "how does cross-validation work"` to show local retrieval and page metadata without an LLM call.
3. Start the app with `python -m uvicorn app.main:app --reload`, open `http://127.0.0.1:8000`, and ask a suggested question in the chat interface. `/docs` remains available to show the API contract.
4. Point out the answer, page sources, and refusal for an unrelated question. Try `calculate 12 times 15` to show local arithmetic does not need the provider.
5. Run `python -m unittest discover -s tests -v` and `python -m app.evaluate_retrieval` to show the automated checks and their limits.

## Design choices to explain

- **Page-aware chunks:** keep source locations available through retrieval and into the response.
- **BM25:** a small local index avoids an embedding service and is easy to inspect. The trade-off is weaker matching for paraphrases.
- **Figure descriptions:** diagrams are described explicitly because text extraction alone cannot recover their meaning.
- **Evidence-only generation:** Gemini receives selected excerpts and is told to answer from those excerpts. Output citations are restricted to pages sent as evidence.
- **Local arithmetic:** a restricted AST evaluator handles basic expressions without executing arbitrary Python.
- **Refusal behavior:** the current topical-overlap check is intentionally simple. It catches unrelated words, but does not prove that an excerpt entails a generated claim.

## Be clear about what was verified

The unit suite covers chunk metadata and size, JSON index round-tripping, source handling, refusal, local arithmetic, malformed index input, and mocked Gemini request/response handling. The retrieval report checks six curated questions and two out-of-scope questions. It is not a broad benchmark, and no live Gemini response quality test is included because that needs a configured API key.
