# Extraction milestone

The first processing step uses two independent PDF readers:

- **PyMuPDF** extracts page text and renders each page as a PNG preview.
- **pdfplumber** extracts table rows and columns separately from normal text.

The result is `data/processed/manifest.json`. Every page keeps its PDF page
number, text, table rows, and rendered image path. The `figures` list is
intentionally empty at this stage because the task's figures are drawn into the
pages and need a later inspection/description step.

Run locally after installing dependencies:

```powershell
python -m pip install -r requirements.txt
python -m app.extract_pdf Machine_Learning_Essentials.pdf
```

Before the next milestone, inspect the manifest and page previews. This avoids
building a vector index on incorrectly extracted content.
