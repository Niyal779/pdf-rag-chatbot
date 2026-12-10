import json
import os
import tempfile
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from fastapi import HTTPException

from app import main
from app.build_index import build_index


class AskEndpointTests(unittest.TestCase):
    def setUp(self):
        self.index = build_index([
            {
                "id": "p25-text-1",
                "page": 25,
                "kind": "text",
                "section": "5.2 Cross-Validation",
                "content": "Cross-validation divides examples into five folds. "
                "Each fold is used once for validation.",
            },
            {
                "id": "p40-text-1",
                "page": 40,
                "kind": "text",
                "section": "Trees",
                "content": "A decision tree splits examples using feature thresholds.",
            },
        ])

    def test_ask_returns_cited_answer_for_relevant_question(self):
        mock_answer = "It uses five folds [p. 25]. Other claim [p. 999]."
        with patch.object(main.app.state, "search_index", self.index, create=True), \
                patch.object(main, "_generate_answer", return_value=mock_answer):
            response = main.ask(main.AskRequest(question="How does cross-validation work?"))

        self.assertTrue(response.sources)
        self.assertEqual(response.sources[0].page, 25)
        self.assertIn("Sources: [p. 25]", response.answer)
        self.assertNotIn("999", response.answer)

    def test_generic_word_matches_are_not_returned_as_sources(self):
        results = [
            {"page": 25, "content": "Cross-validation rotates each fold."},
            {"page": 40, "content": "How does a book work?"},
        ]

        relevant = main._relevant_results("How does cross-validation work?", results)

        self.assertEqual([result["page"] for result in relevant], [25])

    def test_ask_refuses_unrelated_question_without_calling_llm(self):
        with patch.object(main.app.state, "search_index", self.index, create=True), \
                patch.object(
                    main,
                    "_generate_answer",
                    side_effect=AssertionError("unsupported query reached LLM"),
                ):
            response = main.ask(main.AskRequest(question="What is the capital of France?"))

        self.assertEqual(response.sources, [])
        self.assertIn("isn't covered in Machine Learning Essentials", response.answer)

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

    def test_greeting_gets_a_friendly_reply_without_index(self):
        response = main.ask(main.AskRequest(question="hi"))

        self.assertIn("Machine Learning Essentials", response.answer)
        self.assertEqual(response.sources, [])

    def test_personal_question_gets_a_clear_privacy_boundary(self):
        response = main.ask(main.AskRequest(question="Do you know me?"))

        self.assertIn("don't know personal details", response.answer)
        self.assertEqual(response.sources, [])

    def test_arithmetic_rejects_unsafe_or_invalid_expressions(self):
        self.assertIsNone(main._arithmetic_answer("calculate 1 divided by 0"))
        self.assertIsNone(main._arithmetic_answer("calculate __import__('os')"))

    def test_ask_reports_missing_index(self):
        with patch.object(main.app.state, "search_index", None, create=True):
            with self.assertRaises(HTTPException) as context:
                main.ask(main.AskRequest(question="How does cross-validation work?"))

        self.assertEqual(context.exception.status_code, 503)

    def test_health_reports_loaded_index_state(self):
        with patch.object(main.app.state, "search_index", self.index, create=True):
            response = main.health()

        self.assertEqual(response["status"], "ok")
        self.assertEqual(response["index_chunks"], 2)

    def test_home_page_is_available(self):
        response = main.home()

        self.assertTrue(os.path.isfile(response.path))
        with open(response.path, encoding="utf-8") as page:
            self.assertIn("ML Study Companion", page.read())

    def test_request_limits_are_validated(self):
        from pydantic import ValidationError

        with self.assertRaises(ValidationError):
            main.AskRequest(question="")
        with self.assertRaises(ValidationError):
            main.AskRequest(question="valid question", top_k=11)

    def test_gemini_request_uses_system_instruction_and_supplied_evidence(self):
        provider_response = BytesIO(json.dumps({
            "candidates": [{"content": {"parts": [{"text": "Five folds are rotated. [p. 25]"}]}}]
        }).encode("utf-8"))
        evidence = [{
            "page": 25,
            "section": "Validation",
            "kind": "text",
            "content": "Five-fold cross-validation.",
        }]
        settings = {
            "LLM_PROVIDER": "gemini",
            "LLM_API_KEY": "test-key",
            "LLM_MODEL": "test-model",
        }
        with patch.dict(os.environ, settings), \
                patch.object(main, "urlopen", return_value=provider_response) as request_call:
            answer = main._generate_answer("How does cross-validation work?", evidence)

        self.assertIn("Five folds", answer)
        request = request_call.call_args.args[0]
        self.assertIn("test-model", request.full_url)
        body = json.loads(request.data)
        self.assertIn("systemInstruction", body)
        self.assertIn("[p. 25]", body["contents"][0]["parts"][0]["text"])

    def test_gemini_retries_a_temporary_503(self):
        temporary_error = HTTPError(
            "https://example.invalid",
            503,
            "Unavailable",
            {"Retry-After": "1"},
            None,
        )
        success = BytesIO(json.dumps({
            "candidates": [{"content": {"parts": [{"text": "Answer [p. 25]"}]}}]
        }).encode("utf-8"))
        settings = {"LLM_PROVIDER": "gemini", "LLM_API_KEY": "test-key"}
        with patch.dict(os.environ, settings), \
                patch.object(main, "urlopen", side_effect=[temporary_error, success]) as provider_call, \
                patch.object(main.time, "sleep") as wait:
            answer = main._generate_answer("question", [{"page": 25, "kind": "text", "content": "evidence"}])

        self.assertIn("Answer", answer)
        self.assertEqual(provider_call.call_count, 2)
        wait.assert_called_once_with(1.0)

    def test_missing_gemini_key_returns_service_unavailable(self):
        with patch.dict(os.environ, {"LLM_PROVIDER": "gemini", "LLM_API_KEY": ""}):
            with self.assertRaises(HTTPException) as context:
                main._generate_answer("question", [])

        self.assertEqual(context.exception.status_code, 503)

    def test_unsupported_provider_returns_service_unavailable(self):
        with patch.dict(os.environ, {"LLM_PROVIDER": "other", "LLM_API_KEY": "test-key"}):
            with self.assertRaises(HTTPException) as context:
                main._generate_answer("question", [])

        self.assertEqual(context.exception.status_code, 503)

    def test_malformed_gemini_response_returns_bad_gateway(self):
        with patch.dict(os.environ, {"LLM_PROVIDER": "gemini", "LLM_API_KEY": "test-key"}), \
                patch.object(main, "urlopen", return_value=BytesIO(b"{}")):
            with self.assertRaises(HTTPException) as context:
                main._generate_answer("question", [])

        self.assertEqual(context.exception.status_code, 502)

    def test_invalid_index_shape_is_reported_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            index_path = os.path.join(directory, "index.json")
            with open(index_path, "w", encoding="utf-8") as index_file:
                json.dump([], index_file)
            with patch.dict(os.environ, {"INDEX_PATH": index_path}):
                with self.assertRaisesRegex(RuntimeError, "unsupported or incomplete"):
                    main._load_index()


if __name__ == "__main__":
    unittest.main()
