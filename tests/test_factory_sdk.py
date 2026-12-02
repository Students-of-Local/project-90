"""SDK adapters against a local fake server.

Skipped where the optional SDKs are absent, unless P90_REQUIRE_SDK=1 (as in CI), which
turns a missing SDK into a load error so these tests can never be skipped by accident.
"""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import os
import socket
import threading
import unittest

from p90.factory.providers import call
from p90.factory.providers import ProviderError
from p90.factory.sdk_providers import poll_batch, submit_batch
from tests.test_factory_providers import ENV, KEY, FakeAPI, ProviderCase
from tests.test_factory_providers import lane as plain_lane

MODELS = ("claude-haiku-5-5", "claude-sonnet-5-5", "gemini-3.1-flash-lite")


def has(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except ModuleNotFoundError:
        return False


def needs(module: str):
    if has(module):
        return lambda case: case
    if os.environ.get("P90_REQUIRE_SDK") == "1":
        raise ImportError(f"P90_REQUIRE_SDK=1 but {module} is not installed")
    return unittest.skip(f"{module} SDK not installed")


def level(generation_config: dict) -> str:
    """The thinking level a request sent; the SDK spells the key in camel case or snake case by endpoint."""
    thinking = generation_config["thinkingConfig"]
    return thinking.get("thinkingLevel") or thinking["thinking_level"]


def lane(provider: str, url: str):
    return dataclasses.replace(plain_lane(provider, url), models=MODELS)


def cut_off_server(test: unittest.TestCase) -> str:
    """A server that sends a reply header and then drops the connection, once."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    test.addCleanup(server.close)

    def serve() -> None:
        conn, _ = server.accept()
        conn.recv(65536)
        conn.sendall(b"HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: 500\r\n\r\n{")
        conn.close()

    threading.Thread(target=serve, daemon=True).start()
    return f"http://127.0.0.1:{server.getsockname()[1]}"


def message(**usage) -> dict:
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
        "content": [{"type": "text", "text": "OK"}], "stop_reason": "end_turn",
        "usage": {"input_tokens": 7, "output_tokens": 5, **usage},
    }


def api_error(kind: str, text: str) -> dict:
    return {"type": "error", "error": {"type": kind, "message": text}}


@needs("anthropic")
class AnthropicSDKCase(ProviderCase):
    def test_non_credit_anthropic_lanes_are_refused_with_no_network(self) -> None:
        """Paid/subscription Anthropic lanes are refused without touching the network; credit lanes work."""
        from p90.factory import sdk_providers

        api = FakeAPI(self)
        sub = dataclasses.replace(lane("anthropic", api.url), kind="subscription")
        for fn in (
            lambda: call(sub, "claude-sonnet-5-5", "hi", output_cap=16, thinking=0, env=ENV),
            lambda: sdk_providers.call_anthropic(sub, "claude-haiku-5-5", "hi", output_cap=16, thinking=0, env=ENV),
            lambda: submit_batch(sub, "claude-haiku-5-5", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV),
            lambda: sdk_providers.submit_anthropic_batch(
                sub, "claude-haiku-5-5", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV,
            ),
            lambda: sdk_providers.submit_bulk(
                sub, "claude-haiku-5-5",
                [{"custom_id": "c1", "system": "S", "user": "U", "max_tokens": 16, "temperature": 0}],
                env=ENV,
            ),
        ):
            with self.assertRaises(ProviderError) as caught:
                fn()
            self.assertEqual(caught.exception.kind, "client")
            self.assertIn("prepaid credit lanes", caught.exception.reason)
        self.assertEqual(api.seen, [], "non-credit anthropic lane must never touch the network")

    def test_reply_errors_and_no_sdk_retries(self) -> None:
        api = FakeAPI(self)
        target = lane("anthropic", api.url)
        api.replies.append((200, {}, message(output_tokens_details={"thinking_tokens": 2})))
        reply = call(target, "claude-sonnet-5-5", "hi", output_cap=16, thinking=0, env=ENV)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.tokens_thinking, reply.truncated),
                         ("OK", 7, 3, 2, False))
        self.assertEqual(json.loads(api.seen[0][2])["thinking"], {"type": "between_tools"})

        cut_msg = {**message(output_tokens=18048, output_tokens_details={"thinking_tokens": 9875}),
                   "stop_reason": "max_tokens", "content": [{"type": "text", "text": '{"files": {"skills/rate-metrics/'}]}
        api.replies.append((200, {}, cut_msg))
        cut = call(target, "claude-sonnet-5-5", "hi", output_cap=18048, thinking=2048, env=ENV)
        self.assertTrue(cut.truncated)
        self.assertEqual((cut.tokens_out, cut.tokens_thinking), (8173, 9875))

        api.replies.append((400, {}, api_error("invalid_request_error", f"Your credit balance is too low {KEY}")))
        self.assertEqual(self.failure(target, MODELS[0]).kind, "exhausted")
        for status, kind in ((429, "rate_limit"), (500, "server")):
            api.replies.append((status, {"retry-after": "30"}, api_error("api_error", "no")))
            error = self.failure(target, MODELS[0])
            self.assertEqual((error.kind, error.retry_after), (kind, 30.0))
        self.assertEqual(len(api.seen), 5, "the SDK must not retry on its own")
        api.replies.append((400, {}, {**api_error("billing_error", "stop"), "error": {
            "type": "billing_error", "message": "stop", "details": {"error_code": "enforced_spend_limit_reached"}}}))
        self.assertEqual(self.failure(target, MODELS[0]).kind, "exhausted", "error_code must reach classify")

    def test_cache_writes_are_charged_at_twice_the_input_rate(self) -> None:
        api = FakeAPI(self)
        api.replies.append((200, {}, message(cache_creation_input_tokens=10, cache_read_input_tokens=4)))
        reply = call(lane("anthropic", api.url), "claude-haiku-5-5", "hi", output_cap=16, thinking=0, env=ENV)
        self.assertEqual(reply.tokens_in, 7 + 2 * 10 + 4)

    def test_batch_submit_and_poll_collects_and_parses_usage(self) -> None:
        api = FakeAPI(self)
        target = lane("anthropic", api.url)
        batch = {
            "id": "msgbatch_1", "type": "message_batch", "processing_status": "in_progress",
            "request_counts": {"processing": 1, "succeeded": 0, "errored": 0, "canceled": 0, "expired": 0},
            "created_at": "2026-12-01T00:00:00Z", "expires_at": "2026-12-02T00:00:00Z",
            "ended_at": None, "archived_at": None, "cancel_initiated_at": None, "results_url": None,
        }
        ended = {**batch, "processing_status": "ended", "results_url": api.url + "/v1/messages/batches/msgbatch_1/results"}
        ok_msg = message(cache_creation_input_tokens=10, cache_read_input_tokens=4,
                         output_tokens_details={"thinking_tokens": 2})
        cut_msg = {**message(output_tokens=18048, output_tokens_details={"thinking_tokens": 9875}),
                   "stop_reason": "max_tokens", "content": [{"type": "text", "text": '{"files": {"skills/rate-metrics/'}]}
        rows_jsonl = (
            json.dumps({"custom_id": "c1", "result": {"type": "succeeded", "message": ok_msg}}) + "\n"
            + json.dumps({"custom_id": "c2", "result": {"type": "succeeded", "message": cut_msg}}) + "\n"
        )
        api.replies += [
            (200, {}, batch),
            (200, {}, batch),
            (200, {}, ended), (200, {}, ended), (200, {"content-type": "application/x-jsonl"}, rows_jsonl),
            (200, {}, ended), (200, {}, ended), (200, {"content-type": "application/x-jsonl"}, rows_jsonl),
        ]
        self.assertEqual(submit_batch(target, "claude-haiku-5-5", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV),
                         "msgbatch_1")
        self.assertIsNone(poll_batch(target, "msgbatch_1", "c1", env=ENV))
        reply = poll_batch(target, "msgbatch_1", "c1", env=ENV)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.tokens_thinking, reply.truncated),
                         ("OK", 7 + 2 * 10 + 4, 3, 2, False))
        cut = poll_batch(target, "msgbatch_1", "c2", env=ENV)
        self.assertTrue(cut.truncated)
        self.assertEqual((cut.tokens_out, cut.tokens_thinking), (8173, 9875))


@needs("google.genai")
class GeminiSDKCase(ProviderCase):
    def test_reply_and_errors(self) -> None:
        api = FakeAPI(self)
        target = lane("gemini", api.url)
        usage = {"promptTokenCount": 4, "candidatesTokenCount": 2, "thoughtsTokenCount": 3}
        candidate = {"content": {"role": "model", "parts": [{"text": "OK"}]}, "finishReason": "STOP"}
        api.replies.append((200, {}, {"candidates": [candidate], "usageMetadata": usage, "responseId": "g1"}))
        reply = call(target, "gemini-3.1-flash-lite", "hi", output_cap=16, thinking=0, env=ENV)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.tokens_thinking, reply.request_id, reply.truncated), ("OK", 4, 2, 3, "g1", False))
        cut_cand = {"content": {"role": "model", "parts": [{"text": '{"files":'}]}, "finishReason": "MAX_TOKENS"}
        api.replies.append((200, {}, {"candidates": [cut_cand], "usageMetadata": usage, "responseId": "g2"}))
        self.assertTrue(call(target, "gemini-3.1-flash-lite", "hi", output_cap=16, thinking=0, env=ENV).truncated)
        path, headers, body = api.seen[0]
        self.assertNotIn(KEY, path + body)
        self.assertEqual(headers["x-goog-api-key"], KEY)
        self.assertEqual(json.loads(body)["generationConfig"]["maxOutputTokens"], 16)

        for status, text, kind in ((429, "monthly spending cap reached", "exhausted"), (503, "busy", "server")):
            api.replies.append((status, {}, {"error": {"code": status, "message": text, "status": "X"}}))
            self.assertEqual(self.failure(target, MODELS[0] if target.provider == 'anthropic' else MODELS[2]).kind, kind)
        details = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "30s"}]
        api.replies.append((429, {}, {"error": {"code": 429, "message": "slow", "details": details}}))
        self.assertEqual(self.failure(target, MODELS[0] if target.provider == 'anthropic' else MODELS[2]).retry_after, 30.0)
        self.assertEqual(len(api.seen), 5, "the SDK must not retry on its own")
        refused = self.failure(lane("gemini", "http://127.0.0.1:1"), "gemini-3.1-flash-lite")
        self.assertEqual((refused.kind, refused.maybe_billed), ("network", False))
        lost = self.failure(lane("gemini", cut_off_server(self)), "gemini-3.1-flash-lite")
        self.assertTrue(lost.maybe_billed, lost.kind)

    def test_a_model_that_refuses_minimal_thinking_is_asked_for_low(self) -> None:
        """gemini-3.8-flash answers thinkingLevel MINIMAL with 400 INVALID_ARGUMENT, which parked every held-out
        writer and coverage checker routed to it; only Flash-Lite takes MINIMAL."""
        api = FakeAPI(self)
        target = dataclasses.replace(lane("gemini", api.url), models=("gemini-3.8-flash",))
        candidate = {"content": {"role": "model", "parts": [{"text": "OK"}]}, "finishReason": "STOP"}
        api.replies += [(200, {}, {"candidates": [candidate], "usageMetadata": {}, "responseId": "g1"}),
                        (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_PENDING"}})]
        call(target, "gemini-3.8-flash", "hi", output_cap=16, thinking=0, env=ENV)
        submit_batch(target, "gemini-3.8-flash", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV)
        sync = json.loads(api.seen[0][2])["generationConfig"]
        [batch] = json.loads(api.seen[1][2])["batch"]["inputConfig"]["requests"]["requests"]
        self.assertEqual([level(sync), level(batch["request"]["generationConfig"])], ["LOW", "LOW"])

    def test_json_output_sets_application_json_mime_type_on_sync_and_batch(self) -> None:
        """Without response_mime_type, Gemini models emit unescaped newlines and quotes inside SKILL.md values."""
        api = FakeAPI(self)
        target = dataclasses.replace(lane("gemini", api.url), models=("gemini-3.8-flash",))
        candidate = {"content": {"role": "model", "parts": [{"text": '{"files": {}}'}]}, "finishReason": "STOP"}
        api.replies += [
            (200, {}, {"candidates": [candidate], "usageMetadata": {}, "responseId": "g1"}),
            (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_PENDING"}}),
            (200, {}, {"candidates": [candidate], "usageMetadata": {}, "responseId": "g2"}),
        ]
        call(target, "gemini-3.8-flash", "hi", output_cap=16, thinking=0, env=ENV, json_output=True)
        submit_batch(target, "gemini-3.8-flash", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV, json_output=True)
        call(target, "gemini-3.8-flash", "hi", output_cap=16, thinking=0, env=ENV, json_output=False)
        sync_json = json.loads(api.seen[0][2])["generationConfig"]
        [batch_req] = json.loads(api.seen[1][2])["batch"]["inputConfig"]["requests"]["requests"]
        sync_plain = json.loads(api.seen[2][2])["generationConfig"]
        self.assertEqual(sync_json.get("responseMimeType"), "application/json")
        self.assertEqual(batch_req["request"]["generationConfig"].get("responseMimeType"), "application/json")
        self.assertNotIn("responseMimeType", sync_plain)

    def test_response_schema_is_serialized_on_sync_and_batch_for_gemini(self) -> None:
        """response_mime_type alone lets Gemini emit inline manifest objects or omit files; response_schema pins the contract."""
        from p90.factory.author import files_response_schema

        api = FakeAPI(self)
        target = dataclasses.replace(lane("gemini", api.url), models=("gemini-3.8-flash",))
        schema = files_response_schema(("skills/s0285/manifest.json", "skills/s0285/SKILL.md"), require_all=True)
        candidate = {"content": {"role": "model", "parts": [{"text": '{"files": {"skills/s0285/manifest.json": "{}", "skills/s0285/SKILL.md": "#"}}'}]},
                     "finishReason": "STOP"}
        api.replies += [
            (200, {}, {"candidates": [candidate], "usageMetadata": {}, "responseId": "g1"}),
            (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_PENDING"}}),
        ]
        call(target, "gemini-3.8-flash", "hi", output_cap=16, thinking=0, env=ENV, json_output=True, response_schema=schema)
        submit_batch(target, "gemini-3.8-flash", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV,
                     json_output=True, response_schema=schema)
        sync_cfg = json.loads(api.seen[0][2])["generationConfig"]
        [batch_req] = json.loads(api.seen[1][2])["batch"]["inputConfig"]["requests"]["requests"]
        batch_cfg = batch_req["request"]["generationConfig"]
        for cfg in (sync_cfg, batch_cfg):
            self.assertEqual(cfg.get("responseMimeType"), "application/json")
            files_schema = cfg["responseSchema"]["properties"]["files"]
            self.assertEqual(files_schema["type"], "OBJECT")
            self.assertEqual(sorted(files_schema["required"]), ["skills/s0285/SKILL.md", "skills/s0285/manifest.json"])
            self.assertEqual(files_schema["properties"]["skills/s0285/manifest.json"]["type"], "STRING")
            self.assertNotIn("additionalProperties", json.dumps(cfg["responseSchema"]))
            self.assertNotIn("minProperties", json.dumps(cfg["responseSchema"]))

    def test_batch_submit_then_collect(self) -> None:
        """Gemini batch at half price (A2-r1 #42 BLOCK 4, the gemini-1 slot)."""
        api = FakeAPI(self)
        target = lane("gemini", api.url)
        usage = {"promptTokenCount": 4, "candidatesTokenCount": 2}
        candidate = {"content": {"role": "model", "parts": [{"text": "OK"}]}, "finishReason": "STOP"}
        response = {"candidates": [candidate], "usageMetadata": usage, "responseId": "g1"}

        def job(state: str, **output) -> dict:
            return {"name": "batches/b1", "metadata": {"state": f"BATCH_STATE_{state}", **({"output": output} if output else {})}}

        done = {"inlinedResponses": {"inlinedResponses": [
            {"response": {**response, "responseId": "other"}, "metadata": {"key": "c0"}},
            {"response": response, "metadata": {"key": "c1"}},
        ]}}
        api.replies += [(200, {}, job("PENDING")), (200, {}, job("RUNNING")), (200, {}, job("SUCCEEDED", **done))]
        batch_id = submit_batch(target, "gemini-3.1-flash-lite", "hi", output_cap=16, thinking=0, custom_id="c1", env=ENV)
        self.assertEqual(batch_id, "batches/b1")
        path, headers, body = api.seen[0]
        self.assertTrue(path.endswith("models/gemini-3.1-flash-lite:batchGenerateContent"), path)
        self.assertEqual(headers["x-goog-api-key"], KEY)
        [request] = json.loads(body)["batch"]["inputConfig"]["requests"]["requests"]
        self.assertEqual((request["metadata"], request["request"]["generationConfig"]["maxOutputTokens"]), ({"key": "c1"}, 16))
        self.assertEqual(level(request["request"]["generationConfig"]), "MINIMAL")
        self.assertIsNone(poll_batch(target, batch_id, "c1", env=ENV))
        reply = poll_batch(target, batch_id, "c1", env=ENV)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.request_id), ("OK", 4, 2, "g1"))
        self.assertTrue(api.seen[-1][0].endswith("batches/b1"), api.seen[-1][0])

        capped = {"inlinedResponses": {"inlinedResponses": [
            {"error": {"code": 429, "message": "monthly spending cap reached"}, "metadata": {"key": "c1"}},
        ]}}
        errored = {"inlinedResponses": {"inlinedResponses": [{"error": {"code": 400, "message": "bad"}, "metadata": {"key": "c1"}}]}}
        for reply_job, kind, reason in (
            (job("FAILED"), "client", "batch item failed"),
            (job("EXPIRED"), "client", "batch item expired"),
            (job("SUCCEEDED", **capped), "exhausted", None),
            (job("SUCCEEDED", **errored), "client", "batch item errored"),
        ):
            api.replies.append((200, {}, reply_job))
            with self.subTest(reply_job["metadata"]["state"], kind=kind), self.assertRaises(ProviderError) as caught:
                poll_batch(target, batch_id, "c1", env=ENV)
            self.assertEqual(caught.exception.kind, kind)
            if reason:
                self.assertEqual(caught.exception.reason, reason)


if __name__ == "__main__":
    unittest.main()
