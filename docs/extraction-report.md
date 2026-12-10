# Extraction report

The locally generated manifest and committed figure descriptions were inspected against the 48-page reference PDF.

## Counts

| Check | Result |
| --- | ---: |
| PDF and manifest pages | 48 |
| Extracted text characters | 82,465 |
| Pages with extracted text | 48/48 |
| Detected tables | 23 |
| Pages containing tables | 21 |
| Page preview references | 48/48 |
| Figure descriptions | 18 |

## Visual spot-checks

- Page 33 includes Figure 7.1.1, the loan approval decision tree. Its description records the root split and both approval/rejection paths.
- Page 47 includes Table A.1.1, the algorithm selection guide.
- Figure descriptions are attached to their matching page entries and become searchable chunks during index building.

## Implementation note

The first renderer used PyMuPDF, but its native DLL was blocked by Windows Application Control on the development machine. The current pipeline uses pypdfium2 for rendering and pdfplumber for text and table extraction. The `data/processed/` preview images and manifest are generated locally and ignored by Git.
