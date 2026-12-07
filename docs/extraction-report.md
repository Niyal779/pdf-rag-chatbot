# Extraction verification report

The extraction command was run against `Machine_Learning_Essentials.pdf` using
the Python 3.12 environment.

## Verified results

| Check | Result |
| --- | ---: |
| PDF pages | 48 |
| Manifest pages | 48 |
| Extracted text | 82,465 characters |
| Pages with text | 48/48 |
| Detected tables | 23 |
| Pages containing tables | 21 |
| Rendered page previews | 48/48 |
| Figure descriptions | Pending |

## Visual checks

- PDF page 33 contains Figure 7.1.1, the loan approval decision tree.
- PDF page 47 contains Table A.1.1, the algorithm selection guide.

Both pages were rendered successfully as PNG previews. The next extraction
step is to record figure numbers, captions, page numbers, and searchable
descriptions so figure-only facts can be retrieved by the chatbot.

## Compatibility note

The first implementation used PyMuPDF, but its native DLL was blocked by the
Windows Application Control policy on the development machine. The renderer
now uses `pypdfium2`, while `pdfplumber` handles text and table extraction.
The extraction command completed successfully with this combination.
