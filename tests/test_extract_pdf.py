import json
import tempfile
import unittest
from pathlib import Path

from app.extract_pdf import clean_cell, load_figure_descriptions


class ExtractionHelperTests(unittest.TestCase):
    def test_clean_cell_normalizes_whitespace_and_empty_cells(self):
        self.assertEqual(clean_cell("  two\n words "), "two words")
        self.assertEqual(clean_cell(None), "")

    def test_figure_descriptions_are_grouped_by_pdf_page(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "figures.json"
            path.write_text(json.dumps({
                "figures": [
                    {"page": 8, "label": "Figure A"},
                    {"page": 8, "label": "Figure B"},
                    {"page": 12, "label": "Figure C"},
                ]
            }), encoding="utf-8")

            figures = load_figure_descriptions(path)

        self.assertEqual([item["label"] for item in figures[8]], ["Figure A", "Figure B"])
        self.assertEqual(figures[12][0]["label"], "Figure C")

    def test_missing_figure_file_returns_empty_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.json"
            self.assertEqual(load_figure_descriptions(missing), {})


if __name__ == "__main__":
    unittest.main()
