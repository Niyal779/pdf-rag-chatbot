import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app import main
from app.build_index import build_index


class AskEndpointTests(unittest.TestCase):
    def setUp(self):
        self.index = build_index([
            {"id": "p25-text-1", "page": 25, "kind": "text", "section": "5.2 Cross-Validation",
             "content": "Cross-validation divides examples into five folds. Each fold is used once for validation."},
            {"id": "p40-text-1", "page": 40, "kind": "text", "section": "Trees",
             "content": "A decision tree splits examples using feature thresholds."},
        ])

    def test_ask_returns_cited_answer_for_relevant_question(self):
        with patch.object(main.app.state, "search_index", self.index, create=True), \
                patch.object(main, "_generate_answer", return_value="It uses five folds [p. 25]."):
            response = main.ask(main.AskRequest(question="How does cross-validation work?"))

        self.assertTrue(response.sources)
        self.assertEqual(response.sources[0].page, 25)
        self.assertIn("Sources: [p. 25]", response.answer)

    def test_ask_refuses_unrelated_question_without_calling_llm(self):
        with patch.object(main.app.state, "search_index", self.index, create=True), \
                patch.object(main, "_generate_answer", side_effect=AssertionError("unsupported query reached LLM")):
            response = main.ask(main.AskRequest(question="What is the capital of France?"))

        self.assertEqual(response.sources, [])
        self.assertIn("could not find relevant information", response.answer)

    def test_plain_arithmetic_is_calculated_locally_without_index(self):
        cases = [
            ("calculate 12 times 15", "12 * 15 = 180."),
            ("What is (20 plus 4) divided by 3?", "(20 + 4) / 3 = 8."),
            ("compute 2^5", "2**5 = 32."),
        ]
        for question, expected in cases:
            with self.subTest(question=question):
                response = main.ask(main.AskRequest(question=question))
                self.assertEqual(response.answer, expected)
                self.assertEqual(response.sources, [])

    def test_arithmetic_rejects_unsafe_or_invalid_expressions(self):
        self.assertIsNone(main._arithmetic_answer("calculate 1 divided by 0"))
        self.assertIsNone(main._arithmetic_answer("calculate __import__('os')"))

    def test_ask_reports_missing_index(self):
        with patch.object(main.app.state, "search_index", None, create=True):
            with self.assertRaises(HTTPException) as context:
                main.ask(main.AskRequest(question="How does cross-validation work?"))

        self.assertEqual(context.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
