"""Extract page text, tables, and rendered page images from the reference PDF."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pdfplumber
import pypdfium2 as pdfium


def clean_cell(value: Any) -> str:
    """Convert a table cell to stable, readable text."""
    if value is None:
        return ""
    return " ".join(str(value).split())


def extract_pdf(pdf_path: Path, output_dir: Path, render_dpi: int = 150) -> Path:
    """Extract searchable content and page previews into a JSON manifest."""
    output_dir.mkdir(parents=True, exist_ok=True)
    image_dir = output_dir / "pages"
    image_dir.mkdir(parents=True, exist_ok=True)

    pages: list[dict[str, Any]] = []
    document = pdfium.PdfDocument(str(pdf_path))
    try:
        with pdfplumber.open(pdf_path) as plumber:
            if len(document) != len(plumber.pages):
                raise ValueError("Text and table PDF readers returned different page counts")

            scale = render_dpi / 72
            for index, plumber_page in enumerate(plumber.pages):
                page_number = index + 1
                image_path = image_dir / f"page-{page_number:03d}.png"
                rendered_page = document[index]
                bitmap = rendered_page.render(scale=scale, optimize_mode="print")
                bitmap.to_pil().save(image_path)
                bitmap.close()
                rendered_page.close()

                tables: list[dict[str, Any]] = []
                for table_index, rows in enumerate(plumber_page.extract_tables(), start=1):
                    normalized_rows = [
                        [clean_cell(cell) for cell in row]
                        for row in rows
                        if any(clean_cell(cell) for cell in row)
                    ]
                    if normalized_rows:
                        tables.append(
                            {
                                "label": f"table-page-{page_number}-{table_index}",
                                "rows": normalized_rows,
                            }
                        )

                pages.append(
                    {
                        "page": page_number,
                        "text": (plumber_page.extract_text() or "").strip(),
                        "tables": tables,
                        "rendered_image": str(image_path.as_posix()),
                        "figures": [],
                    }
                )
    finally:
        document.close()

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "source_file": str(pdf_path.as_posix()),
                "page_count": len(pages),
                "pages": pages,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Path to the reference PDF")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/processed"),
        help="Directory for the manifest and rendered page images",
    )
    parser.add_argument("--dpi", type=int, default=150, help="Rendered page resolution")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    print(extract_pdf(arguments.pdf, arguments.output_dir, arguments.dpi))
