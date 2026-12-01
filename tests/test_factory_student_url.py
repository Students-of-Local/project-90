"""The factory's student URL reaches the student's chat endpoint (pilot, 2026-12-01).

The eval tests replace LocalBackend, so none of them built the real request URL; a default ending
in /v1 sent every dev eval and held-out grade to /v1/v1/chat/completions, a 404.
"""
from __future__ import annotations

import os
import unittest
from unittest import mock

from p90.backends import LocalBackend
from p90.factory.author import student_url


class StudentUrl(unittest.TestCase):
    def chat_url(self, env: dict[str, str]) -> str:
        seen: list[str] = []

        def fake_http_json(url, payload=None, timeout=None):
            seen.append(url)
            return {"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}

        with mock.patch.dict(os.environ, env, clear=True), mock.patch("p90.backends._http_json", fake_http_json):
            LocalBackend("openai", student_url()).chat("student", [{"role": "user", "content": "x"}], max_tokens=4)
        self.assertEqual(len(seen), 1)
        return seen[0]

    def test_the_default_reaches_chat_completions_once(self) -> None:
        self.assertEqual(self.chat_url({}), "http://127.0.0.1:8090/v1/chat/completions")

    def test_an_override_is_the_server_root_too(self) -> None:
        self.assertEqual(self.chat_url({"P90_STUDENT_BASE_URL": "http://127.0.0.1:8091"}),
                         "http://127.0.0.1:8091/v1/chat/completions")
