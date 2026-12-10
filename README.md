# PDF RAG Chatbot

A small, evidence-focused chatbot for `Machine_Learning_Essentials.pdf`. It extracts PDF text, tables, and annotated figures, retrieves relevant passages with a local BM25 index, and serves cited answers through FastAPI.

## How it works

1. `app.extract_pdf` extracts text and tables with pdfplumber and renders page previews with pypdfium2. Figure descriptions are joined from `data/figure_descriptions.json`.
2. `app.build_index` creates page-aware chunks and a local BM25 index. The index includes text, tables, and figure descriptions.
3. `app.main` retrieves evidence, refuses questions without matching topic terms, and asks Gemini to answer from the selected excerpts. Responses include PDF page sources.
4. Simple arithmetic expressions are evaluated locally with a restricted AST evaluator. Formula questions use book excerpts and ask Gemini to show the calculation steps.

## Quick start

Run these commands from the repository root in PowerShell:

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Add your Gemini API key to .env
python -m app.extract_pdf Machine_Learning_Essentials.pdf
python -m app.build_index build
python -m uvicorn app.main:app --reload
```

The chat app starts at `http://127.0.0.1:8000`; open that address to ask questions. The interactive API page remains available at `/docs`. The first extraction renders all PDF pages and may take a little time; generated files stay in the ignored `data/processed/` and `data/index/` folders.

## Ask a question

Send `POST /ask` with:

```json
{
  "question": "How does five-fold cross-validation work?",
  "top_k": 5
}
```

PowerShell example:

```powershell
$body = @{ question = "How does five-fold cross-validation work?"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8000/ask -Method Post -ContentType "application/json" -Body $body
```

The response contains an `answer` and `sources` with PDF page, content type, and retrieval score. Model generated page references are restricted to pages included in the evidence. If the index is missing, build it first. If the Gemini key is missing or the provider fails, the API returns a clear error.

## Search without the API

```powershell
python -m app.build_index search "how does cross-validation work"
```

This searches the local index and prints matching passages with page numbers. It does not need a Gemini key.

## Checks and evaluation

```powershell
python -m unittest discover -s tests -v
python -m app.evaluate_retrieval
```

The tests use Python's standard library and mock the model call. The curated retrieval evaluation checks six expected-page questions and two out-of-scope questions. Its report is written to [docs/evaluation-report.md](docs/evaluation-report.md). It does not score generated answer quality; a live Gemini key is required for that.

## Configuration and design notes

- Copy `.env.example` to `.env`; never add the real API key to Git.
- `LLM_MODEL` defaults to `gemini-3.8-flash`; change it to a model available to your Gemini API project.
- `INDEX_PATH` defaults to `data/index/index.json`.
- BM25 keeps retrieval local and dependency-light. It is lexical, so paraphrases can be missed.
- Figure descriptions are hand-authored in `data/figure_descriptions.json`; the extraction pipeline does not automatically interpret diagrams.
- The refusal gate is a lightweight topical overlap check, not a semantic entailment model. Review the evaluation limitations before treating answers as authoritative.
- Temporary Gemini `429` and `503` responses are retried twice with a short backoff; persistent provider errors still appear in the chat.

## Project layout

```text
app/       PDF extraction, BM25 index, API, chat interface, and evaluation runner
data/      Figure descriptions plus ignored generated files
docs/      Extraction notes, evaluation report, interview walkthrough
tests/     Unit tests for retrieval and API behavior
```
