"""SDK adapters against a local fake server. Skipped where the optional SDKs are absent."""
from __future__ import annotations

import importlib.util
import json
import unittest

from p90.factory.providers import call
from p90.factory.sdk_providers import poll_anthropic_batch, submit_anthropic_batch
from tests.test_factory_providers import ENV, KEY, FakeAPI, ProviderCase, lane


def has(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except ModuleNotFoundError:
        return False


def message(**usage) -> dict:
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
        "content": [{"type": "text", "text": "OK"}], "stop_reason": "end_turn",
        "usage": {"input_tokens": 7, "output_tokens": 5, **usage},
    }


def api_error(kind: str, text: str) -> dict:
    return {"type": "error", "error": {"type": kind, "message": text}}


@unittest.skipUnless(has("anthropic"), "anthropic SDK not installed")
class AnthropicSDKCase(ProviderCase):
    def test_reply_errors_and_no_sdk_retries(self) -> None:
        api = FakeAPI(self)
        target = lane("anthropic", api.url)
        api.replies.append((200, {}, message(output_tokens_details={"thinking_tokens": 2})))
        reply = call(target, "claude-sonnet-5-5", "hi", output_cap=16, thinking=0, env=ENV)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.tokens_thinking), ("OK", 7, 3, 2))
        self.assertEqual(json.loads(api.seen[0][2])["thinking"], {"type": "between_tools"})

        api.replies.append((400, {}, api_error("invalid_request_error", f"Your credit balance is too low {KEY}")))
        self.assertEqual(self.failure(target).kind, "exhausted")
        for status, kind in ((429, "rate_limit"), (500, "server")):
            api.replies.append((status, {"retry-after": "30"}, api_error("api_error", "no")))
            error = self.failure(target)
            self.assertEqual((error.kind, error.retry_after), (kind, 30.0))
        self.assertEqual(len(api.seen), 4, "the SDK must not retry on its own")

    def test_batch_submit_then_collect(self) -> None:
        api = FakeAPI(self)
        target = lane("anthropic", api.url)
        batch = {
            "id": "msgbatch_1", "type": "message_batch", "processing_status": "in_progress",
            "request_counts": {"processing": 1, "succeeded": 0, "errored": 0, "canceled": 0, "expired": 0},
            "created_at": "2026-12-01T00:00:00Z", "expires_at": "2026-12-02T00:00:00Z",
            "ended_at": None, "archived_at": None, "cancel_initiated_at": None, "results_url": None,
        }
        ended = {**batch, "processing_status": "ended", "results_url": api.url + "/v1/messages/batches/msgbatch_1/results"}
        row = {"custom_id": "c1", "result": {"type": "succeeded", "message": message()}}
        api.replies += [(200, {}, batch), (200, {}, batch), (200, {}, ended), (200, {}, ended)]
        api.replies.append((200, {"content-type": "application/x-jsonl"}, json.dumps(row) + "\n"))
        batch_id = submit_anthropic_batch(target, "claude-haiku-5-5", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV)
        self.assertEqual(batch_id, "msgbatch_1")
        self.assertIsNone(poll_anthropic_batch(target, batch_id, "c1", env=ENV))
        self.assertEqual(poll_anthropic_batch(target, batch_id, "c1", env=ENV).text, "OK")


@unittest.skipUnless(has("google.genai"), "google-genai SDK not installed")
class GeminiSDKCase(ProviderCase):
    def test_reply_and_errors(self) -> None:
        api = FakeAPI(self)
        target = lane("gemini", api.url)
        usage = {"promptTokenCount": 4, "candidatesTokenCount": 2, "thoughtsTokenCount": 3}
        candidate = {"content": {"role": "model", "parts": [{"text": "OK"}]}, "finishReason": "STOP"}
        api.replies.append((200, {}, {"candidates": [candidate], "usageMetadata": usage, "responseId": "g1"}))
        reply = call(target, "gemini-3.1-flash-lite", "hi", output_cap=16, thinking=0, env=ENV)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.tokens_thinking, reply.request_id), ("OK", 4, 2, 3, "g1"))
        path, headers, body = api.seen[0]
        self.assertNotIn(KEY, path + body)
        self.assertEqual(headers["x-goog-api-key"], KEY)
        self.assertEqual(json.loads(body)["generationConfig"]["maxOutputTokens"], 16)

        for status, text, kind in ((429, "monthly spending cap reached", "exhausted"), (503, "busy", "server")):
            api.replies.append((status, {}, {"error": {"code": status, "message": text, "status": "X"}}))
            self.assertEqual(self.failure(target).kind, kind)
        details = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "30s"}]
        api.replies.append((429, {}, {"error": {"code": 429, "message": "slow", "details": details}}))
        self.assertEqual(self.failure(target).retry_after, 30.0)
        self.assertEqual(len(api.seen), 4, "the SDK must not retry on its own")
        self.assertEqual(self.failure(lane("gemini", "http://127.0.0.1:1")).kind, "network")


if __name__ == "__main__":
    unittest.main()
