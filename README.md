# PDF RAG Chatbot

An evidence-based PDF chatbot for the NidusLab AI Software Engineer Intern task.

## Current status

This repository currently contains the project foundation. The reference book
(`Machine_Learning_Essentials.pdf`) must be added locally before the extraction
pipeline can be built.

## Planned milestones

1. Extract and inspect the reference PDF.
2. Preserve tables, figures, formulas, and page metadata.
3. Build searchable chunks and a vector index.
4. Add the FastAPI `/ask` endpoint with source citations.
5. Add calculation handling, refusal behavior, tests, and reports.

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
