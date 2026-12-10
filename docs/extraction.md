# PDF extraction

`app.extract_pdf` uses two readers so text extraction and page rendering do not depend on the same PDF implementation:

- pdfplumber extracts page text and table rows.
- pypdfium2 renders a PNG preview for every page.
- Handwritten figure descriptions from `data/figure_descriptions.json` are attached to their PDF pages.

The output is `data/processed/manifest.json`, with one entry per page containing its page number, text, tables, preview path, and figure descriptions. Generated output is ignored by Git.

Run from the repository root:

```powershell
python -m pip install -r requirements.txt
python -m app.extract_pdf Machine_Learning_Essentials.pdf
```

To use another PDF, pass its path as the first argument. To change the output folder or figure metadata file, use `--output-dir` and `--figures`. See [the extraction report](extraction-report.md) for the current verified counts and visual inspection notes.
