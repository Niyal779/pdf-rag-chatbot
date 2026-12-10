import json
import unittest

from app.build_index import build_index, make_chunks, search


class BuildIndexTests(unittest.TestCase):
    def test_chunks_keep_page_table_and_figure_metadata(self):
        manifest = {
            "pages": [{
                "page": 7,
                "text": (
                    "Cross-validation estimates performance on unseen data. "
                    "It rotates validation folds."
                ),
                "tables": [{
                    "label": "Table 1",
                    "rows": [["Method", "Purpose"], ["Validation", "Estimate error"]],
                }],
                "figures": [{
                    "label": "Figure 1",
                    "section": "5.2 Validation",
                    "caption": "Five folds",
                    "description": "Each fold is held out once.",
                }],
            }]
        }

        chunks = make_chunks(manifest)

        self.assertEqual({chunk["kind"] for chunk in chunks}, {"text", "table", "figure"})
        self.assertTrue(all(chunk["page"] == 7 for chunk in chunks))
        table = next(chunk for chunk in chunks if chunk["kind"] == "table")
        figure = next(chunk for chunk in chunks if chunk["kind"] == "figure")
        self.assertEqual(table["label"], "Table 1")
        self.assertEqual(figure["label"], "Figure 1")

    def test_chunk_size_is_respected_for_long_sentences(self):
        long_text = "alpha " * 299 + "alpha."
        chunks = make_chunks({"pages": [{"page": 1, "text": long_text}]}, max_chars=200, overlap=40)

        self.assertTrue(chunks)
        self.assertTrue(all(len(chunk["content"]) <= 200 for chunk in chunks))
        self.assertTrue(all(
            word.strip(".") == "alpha"
            for chunk in chunks
            for word in chunk["content"].split()
        ))

    def test_search_survives_json_round_trip_and_ranks_matching_page(self):
        chunks = [
            {
                "id": "p3",
                "page": 3,
                "kind": "text",
                "content": "Gradient descent follows the loss gradient toward a minimum.",
            },
            {
                "id": "p9",
                "page": 9,
                "kind": "text",
                "content": "A gradient can also update parameters in a decision tree model.",
            },
        ]
        persisted = json.loads(json.dumps(build_index(chunks)))

        results = search(persisted, "gradient descent", limit=2)

        self.assertEqual(results[0]["page"], 3)
        self.assertGreater(results[0]["score"], results[1]["score"])

    def test_invalid_chunk_configuration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "max_chars"):
            make_chunks({"pages": []}, max_chars=100, overlap=10)


if __name__ == "__main__":
    unittest.main()
