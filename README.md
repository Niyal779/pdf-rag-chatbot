# PDF RAG Chatbot

An evidence-based PDF chatbot for the NidusLab AI Software Engineer Intern task.

## Current status

The reference book is available at the repository root for local processing.
Generated page renders and indexes stay under the ignored `data/` directory.

## Planned milestones

1. Extract PDF text, tables, page images, and figure descriptions. (Complete)
2. Build searchable chunks with page metadata and a local BM25 index. (Complete)
3. Add the FastAPI `/ask` endpoint with source citations. (Complete)
4. Add calculation handling and evidence-based refusal behavior. (Complete)
5. Add automated tests and evaluation reports. (Complete)

## Project layout

```text
app/       Application code
data/      Local PDF and generated indexes (not committed)
docs/      Architecture and implementation notes
tests/     Automated and evaluation tests
```

## Important

Do not commit API keys or the reference PDF unless the company explicitly asks
for them. Use `.env.example` as the configuration template.

## Build and search the local index

Install dependencies, then run:

```powershell
python -m app.extract_pdf Machine_Learning_Essentials.pdf
python -m app.build_index build
python -m app.build_index search "how does cross-validation work"
```

The index includes text, extracted tables, and figure descriptions. Search
results include the source PDF page number for citation. This initial retriever
uses BM25 lexical ranking and requires no embedding service.

## Run the API

Create `.env` from `.env.example`, add a Gemini API key, and build the index as
shown above. Then start the server:

```powershell
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` to try `POST /ask`. The request body is
`{"question":"How does five-fold cross-validation work?","top_k":5}`.
Responses include an answer and source entries with PDF page numbers. The API
returns a clear not-ready response if the index or LLM key is unavailable.
Questions with no matching topic evidence are refused. Plain arithmetic such as
`calculate 12 times 15` is evaluated locally; questions that require a formula
from the book use retrieved excerpts and retain their page citations.

## Run checks and retrieval evaluation

Run the standard-library test suite and the curated top-five retrieval check:

```powershell
python -m unittest discover -s tests -v
python -m app.evaluate_retrieval
```

The evaluation writes `docs/evaluation-report.md`. It checks six supported
questions against expected PDF pages and two unrelated questions against the
refusal gate. It does not measure Gemini answer quality; see the report for
scope and limitations.
