import io
import json
import unittest
from unittest.mock import patch

from ai_desktop_hub.services.gemini_client import (
    DEFAULT_LIVE_MODEL, DEFAULT_TEXT_MODEL, GeminiClient, GeminiError, _gemini_contents,
)


class _Response:
    def __init__(self, body=b""):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body

    def __iter__(self):
        return iter(self.body.splitlines(keepends=True))


class GeminiClientTests(unittest.TestCase):
    def test_current_default_model_ids(self):
        self.assertEqual(DEFAULT_TEXT_MODEL, "gemini-3.5-flash-lite")
        self.assertEqual(DEFAULT_LIVE_MODEL, "gemini-3.8-live")

    def test_converts_system_and_assistant_roles(self):
        system, contents = _gemini_contents([
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"},
        ])
        self.assertEqual(system["parts"][0]["text"], "Be concise.")
        self.assertEqual(contents[1]["role"], "model")

    def test_requires_an_api_key(self):
        with self.assertRaises(GeminiError):
            GeminiClient(api_key="").chat("gemini-3.5-flash-lite", [{"role": "user", "content": "Hi"}])

    @patch("urllib.request.urlopen")
    def test_regular_chat_uses_key_header_and_parses_text(self, open_url):
        payload = {"candidates": [{"content": {"parts": [{"text": "Hello from Gemini."}]}}]}
        open_url.return_value = _Response(json.dumps(payload).encode("utf-8"))
        answer = GeminiClient(api_key="unit-test-key").chat(
            "gemini-3.5-flash-lite", [{"role": "user", "content": "Hello"}]
        )
        request = open_url.call_args.args[0]
        self.assertEqual(answer, "Hello from Gemini.")
        self.assertEqual(request.get_header("X-goog-api-key"), "unit-test-key")
        self.assertIn(":generateContent", request.full_url)

    @patch("urllib.request.urlopen")
    def test_streaming_chat_emits_only_new_text(self, open_url):
        frames = (
            b'data: {"candidates":[{"content":{"parts":[{"text":"Hello "}]}}]}\n\n'
            b'data: {"candidates":[{"content":{"parts":[{"text":"world"}]}}]}\n\n'
        )
        open_url.return_value = _Response(frames)
        tokens = []
        answer = GeminiClient(api_key="unit-test-key").chat(
            "gemini-3.5-flash-lite", [{"role": "user", "content": "Hello"}], on_token=tokens.append
        )
        self.assertEqual(answer, "Hello world")
        self.assertEqual(tokens, ["Hello ", "world"])
        self.assertIn("streamGenerateContent", open_url.call_args.args[0].full_url)


if __name__ == "__main__":
    unittest.main()
