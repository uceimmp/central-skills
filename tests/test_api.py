import json
import unittest
from unittest.mock import patch

from central_skills.api import APIError, chat_completion


class _FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class APITests(unittest.TestCase):
    @patch("central_skills.api.request.urlopen")
    def test_chat_completion_returns_message(self, urlopen):
        urlopen.return_value = _FakeResponse({
            "choices": [{"message": {"content": "  Hello customer  "}}]
        })

        result = chat_completion(
            "https://example.test/v1",
            "test-key",
            "test-model",
            [{"role": "user", "content": "Hello"}],
        )

        self.assertEqual(result, "Hello customer")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.test/v1/chat/completions")
        self.assertIn("Bearer test-key", request.headers["Authorization"])

    @patch("central_skills.api.request.urlopen")
    def test_unexpected_response_raises_api_error(self, urlopen):
        urlopen.return_value = _FakeResponse({"unexpected": True})
        with self.assertRaises(APIError):
            chat_completion("https://example.test/v1", "key", "model", [])


if __name__ == "__main__":
    unittest.main()
