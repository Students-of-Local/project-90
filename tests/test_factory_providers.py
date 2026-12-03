"""Provider adapters against a local fake server. Nothing here reaches a real API."""
from __future__ import annotations

import json
import os
import socket
import tempfile
import threading
import time
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from p90.factory.author import files_response_schema
from p90.factory.lanes import Lane
from p90.factory.providers import CLI_TIMEOUT_SECONDS, ProviderError, call, classify, parse_retry_after, usage_limit_wait

KEY = "sk-fake-0123456789abcdef"
ENV = {"K": KEY, "ACCT": "acct-fake-42"}


def lane(provider: str, url: str = "", kind: str = "credit", account_env: str = "") -> Lane:
    models = ("m", "haiku", "auto", "anthropic/claude-opus-4")
    return Lane(id=provider, provider=provider, kind=kind, models=models, base_url=url, key_env="K", account_env=account_env)


class FakeAPI:
    """Serves queued (status, headers, body) replies and remembers each request."""

    def __init__(self, test: unittest.TestCase):
        self.replies: list = []
        self.seen: list = []
        api = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self):
                body = self.rfile.read(int(self.headers.get("content-length") or 0))
                api.seen.append((self.path, dict(self.headers), body.decode()))
                status, headers, reply = api.replies.pop(0)
                raw = reply.encode() if isinstance(reply, str) else json.dumps(reply).encode()
                self.send_response(status)
                for name, value in {"content-type": "application/json", **headers}.items():
                    self.send_header(name, value.replace("$URL", api.url))
                self.send_header("content-length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            do_POST = do_GET = _serve

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        test.addCleanup(server.server_close)
        test.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_address[1]}"


class ProviderCase(unittest.TestCase):
    def failure(self, target: Lane, model="m") -> ProviderError:
        with self.assertRaises(ProviderError) as caught:
            call(target, model, "hi", output_cap=16, thinking=0, env=ENV)
        self.assertNotIn(KEY, f"{caught.exception} {caught.exception.reason}")
        return caught.exception


class AdapterCase(ProviderCase):
    def test_classification(self) -> None:
        free, router = lane("openai", "https://x.test", "free"), lane("openai", "https://openrouter.ai/api/v1", "free")
        claude, gemini = lane("anthropic"), lane("gemini")
        boiler = "You exceeded your current quota, please check your plan and billing details."
        for target, status, text, expected in (
            (claude, 400, "Your credit balance is too low to access the API.", "exhausted"),
            (claude, 403, "Your credit balance is too low", "exhausted"),
            (claude, 400, "max_tokens: required", "client"),
            (claude, 429, "rate limited", "rate_limit"),
            (claude, 529, "overloaded", "server"),
            (gemini, 429, "Your project exceeded its monthly spending cap", "exhausted"),
            (gemini, 403, "This API method requires billing to be enabled", "exhausted"),
            (gemini, 429, boiler, "rate_limit"),
            (gemini, 403, "API key not valid", "client"),
            (router, 402, "insufficient", "exhausted"),
            (router, 429, "free-models-per-day", "rate_limit"),
            (free, 429, "daily free allocation of neurons used up", "exhausted"),
            (free, 429, "Tokens per day quota exceeded", "exhausted"),
            (free, 429, "Requests per minute quota exceeded", "rate_limit"),
            (free, 401, "bad key", "client"),
        ):
            self.assertEqual(classify(target, status, text).kind, expected, f"{target.provider} {status} {text}")

    def test_openai_shape_keeps_the_key_in_one_header(self) -> None:
        api = FakeAPI(self)
        target = lane("openai", api.url + "/accounts/{account_id}/v1", "free", "ACCT")
        usage = {"prompt_tokens": 3, "completion_tokens": 9, "completion_tokens_details": {"reasoning_tokens": 4}}
        api.replies.append((200, {}, {"id": "r1", "usage": usage, "choices": [{"message": {"content": "OK"}}]}))
        reply = call(target, "m", "hi", output_cap=16, thinking=0, env=ENV)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.tokens_thinking, reply.truncated), ("OK", 3, 5, 4, False))
        api.replies.append((200, {}, {"id": "r2", "usage": usage, "choices": [{"message": {"content": '{"files":'}, "finish_reason": "length"}]}))
        cut = call(target, "m", "hi", output_cap=16, thinking=0, env=ENV)
        self.assertTrue(cut.truncated)
        path, headers, body = api.seen[0]
        self.assertEqual(path, "/accounts/acct-fake-42/v1/chat/completions")
        self.assertEqual(headers["Authorization"], f"Bearer {KEY}")
        self.assertNotIn(KEY, path + body)
        self.assertEqual(json.loads(body)["max_tokens"], 16)

        api.replies.append((429, {"retry-after": "30"}, f"slow down {KEY}"))
        error = self.failure(target)
        self.assertEqual((error.kind, error.retry_after), ("rate_limit", 30.0))

    def test_redirects_are_not_followed(self) -> None:
        api = FakeAPI(self)
        api.replies += [(302, {"location": "$URL/elsewhere"}, ""), (200, {}, {})]
        self.assertEqual(self.failure(lane("openai", api.url, "free")).kind, "client")
        self.assertEqual(len(api.seen), 1)
        self.assertEqual(self.failure(lane("openai", "http://127.0.0.1:1", "free")).kind, "network")

    def test_command_line_lane_gets_no_api_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "cursor-agent"
            fake.write_text(
                "#!/usr/bin/env python3\nimport json,os,sys\n"
                "seen = {'argv': sys.argv[1:], 'env': dict(os.environ), 'stdin': sys.stdin.read()}\n"
                "print(json.dumps({'result': json.dumps(seen), 'usage': {'input_tokens': 2}}))\n"
            )
            fake.chmod(0o755)
            env = {"PATH": f"{tmp}:{os.environ['PATH']}", "HOME": tmp, "ANTHROPIC_API_KEY": "sk-other",
                   "CURSOR_API_KEY": "sk-other", "P90_X_KEY": KEY, "COPY": KEY}
            reply = call(lane("cursor-cli", kind="subscription"), "auto", "say hi", output_cap=16, thinking=0, env=env, secrets=(KEY,))
        seen = json.loads(reply.text)
        self.assertEqual((seen["stdin"], seen["argv"][-2:]), ("", ["--", "say hi"]))
        self.assertEqual(seen["argv"][seen["argv"].index("--mode") + 1], "ask")
        self.assertFalse({"ANTHROPIC_API_KEY", "CURSOR_API_KEY", "P90_X_KEY", "COPY"} & set(seen["env"]))
        self.assertEqual(reply.tokens_in, 2)

    def test_cursor_cli_reads_prompt_and_completion_token_aliases(self) -> None:
        """Live 2026-12-01 rows: cursor-agent returned a result and request_id but 0 tokens because only
        input_tokens/output_tokens were read. prompt_tokens/completion_tokens (and camelCase) must count."""
        from p90.factory.providers import cli_usage_tokens

        self.assertEqual(cli_usage_tokens({"prompt_tokens": 11, "completion_tokens": 7}), (11, 7))
        self.assertEqual(cli_usage_tokens({"inputTokens": 4, "outputTokens": 3}), (4, 3))
        self.assertEqual(cli_usage_tokens({"input_tokens": 9, "output_tokens": 2}), (9, 2))
        self.assertEqual(cli_usage_tokens({}), (0, 0))
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "cursor-agent"
            fake.write_text(
                "#!/usr/bin/env python3\nimport json\n"
                "print(json.dumps({'result': 'ok', 'request_id': 'req-1',"
                " 'usage': {'prompt_tokens': 11, 'completion_tokens': 7}}))\n"
            )
            fake.chmod(0o755)
            env = {"PATH": f"{tmp}:{os.environ['PATH']}", "HOME": tmp}
            reply = call(lane("cursor-cli", kind="subscription"), "auto", "say hi", output_cap=16, thinking=0, env=env)
        self.assertEqual((reply.text, reply.tokens_in, reply.tokens_out, reply.request_id), ("ok", 11, 7, "req-1"))

    def test_claude_cli_lane_is_refused_and_runs_nothing(self) -> None:
        """Owner, 2026-12-01: the Claude CLI may not be used, even on a lane built by hand past the loader."""
        with tempfile.TemporaryDirectory() as tmp:
            ran = Path(tmp) / "ran"
            fake = Path(tmp) / "claude"
            fake.write_text(f"#!/usr/bin/env python3\nopen({str(ran)!r}, 'w').write('ran')\nprint('{{}}')\n")
            fake.chmod(0o755)
            env = {"PATH": f"{tmp}:{os.environ['PATH']}"}
            with self.assertRaises(ProviderError) as caught:
                call(lane("claude-cli", kind="subscription"), "haiku", "say hi", output_cap=16, thinking=0, env=env)
            self.assertEqual(caught.exception.kind, "client")
            self.assertFalse(ran.exists())

    def test_call_refuses_a_paid_or_unlisted_model_before_sending(self) -> None:
        """A2-r1 H5: the adapter itself refuses, so no caller can reach the network with it."""
        api = FakeAPI(self)
        api.replies += [(200, {}, {"choices": [{"message": {"content": "OK"}}]})] * 2
        router = lane("openai", api.url, "free")
        router = Lane(**{**router.__dict__, "base_url": "https://openrouter.ai/api/v1"})
        self.assertEqual(self.failure(router, "anthropic/claude-opus-4").kind, "client")
        self.assertEqual(self.failure(lane("openai", api.url, "free"), "not-listed").kind, "client")
        self.assertEqual(api.seen, [])

    def test_ernie_caps_reasoning_tokens_so_visible_output_is_not_starved(self) -> None:
        api = FakeAPI(self)
        api.replies += [(200, {}, {"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]})] * 4
        ernie = "baidu/ernie-5.5-flash-preview:free"
        target = Lane(**{**lane("openai", api.url, "free").__dict__, "models": (ernie, "m")})
        call(target, ernie, "gen", output_cap=16000, thinking=0, env=ENV)
        call(target, ernie, "short", output_cap=512, thinking=0, env=ENV)
        call(target, ernie, "explicit", output_cap=16000, thinking=4096, env=ENV)
        call(target, "m", "plain", output_cap=16000, thinking=0, env=ENV)
        self.assertEqual(json.loads(api.seen[0][2])["reasoning"], {"effort": "low"})
        self.assertEqual(json.loads(api.seen[1][2])["reasoning"], {"effort": "low"})
        self.assertEqual(json.loads(api.seen[2][2])["reasoning"], {"effort": "low"})
        self.assertNotIn("reasoning", json.loads(api.seen[3][2]))

    def test_nemotron_caps_reasoning_tokens_for_large_or_explicit_thinking_calls(self) -> None:
        api = FakeAPI(self)
        api.replies += [(200, {}, {"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]})] * 3
        nemotron = "nvidia/nemotron-3-ultra-550b-a55b:free"
        target = Lane(**{**lane("openai", api.url, "free").__dict__, "models": (nemotron,)})
        call(target, nemotron, "gen", output_cap=16000, thinking=0, env=ENV)
        call(target, nemotron, "short", output_cap=512, thinking=0, env=ENV)
        call(target, nemotron, "explicit", output_cap=512, thinking=1024, env=ENV)
        self.assertEqual(json.loads(api.seen[0][2])["reasoning"], {"max_tokens": 2048})
        self.assertNotIn("reasoning", json.loads(api.seen[1][2]))
        self.assertEqual(json.loads(api.seen[2][2])["reasoning"], {"max_tokens": 1024})

    def test_openai_lane_asks_for_structured_output_only_when_the_caller_does(self) -> None:
        """Without response_format an OpenAI-compatible lane (OpenRouter) returned broken JSON for files replies."""
        api = FakeAPI(self)
        api.replies += [(200, {}, {"choices": [{"message": {"content": "OK"}}]})] * 4
        target = lane("openai", api.url, "free")
        schema = files_response_schema(["skills/a/gen.py", "skills/a/SKILL.md"])
        call(target, "m", "gen", output_cap=16, thinking=0, env=ENV, json_output=True, response_schema=schema)
        call(target, "m", "dev", output_cap=16, thinking=0, env=ENV, json_output=True,
             response_schema=files_response_schema(["skills/a/gen.py"], require_all=False))
        call(target, "m", "json", output_cap=16, thinking=0, env=ENV, json_output=True)
        call(target, "m", "plain", output_cap=16, thinking=0, env=ENV)
        sent = [json.loads(body) for _, _, body in api.seen]
        strict = sent[0]["response_format"]
        self.assertEqual(strict["type"], "json_schema")
        self.assertTrue(strict["json_schema"]["strict"])
        files = strict["json_schema"]["schema"]["properties"]["files"]
        self.assertEqual(files["properties"]["skills/a/gen.py"], {"type": "string"})
        self.assertEqual(set(files["required"]), {"skills/a/gen.py", "skills/a/SKILL.md"})
        self.assertIs(files["additionalProperties"], False)
        # OpenAI strict mode needs every property required, so an optional-files schema is sent non-strict.
        self.assertFalse(sent[1]["response_format"]["json_schema"]["strict"])
        self.assertEqual(sent[2]["response_format"], {"type": "json_object"})
        self.assertNotIn("response_format", sent[3])
        # require_parameters would refuse the call on endpoints without structured output; it is never sent.
        self.assertTrue(all("provider" not in body for body in sent))
        self.assertTrue(all(KEY not in body for _, _, body in api.seen))

    def test_endpoint_that_refuses_response_format_is_asked_once_more_without_it(self) -> None:
        api = FakeAPI(self)
        target = lane("openai", api.url, "free")
        schema = files_response_schema(["a.py"])
        api.replies += [(400, {}, f"response_format json_schema is not supported {KEY}"),
                        (200, {}, {"choices": [{"message": {"content": "OK"}}]})]
        reply = call(target, "m", "gen", output_cap=16, thinking=0, env=ENV, response_schema=schema)
        self.assertEqual(reply.text, "OK")
        self.assertEqual(["response_format" in json.loads(body) for _, _, body in api.seen], [True, False])
        # Rate limits, server errors and a refusal of a plain request are never re-sent here.
        for status in (429, 500):
            api.seen.clear()
            api.replies.append((status, {}, "no"))
            with self.assertRaises(ProviderError):
                call(target, "m", "gen", output_cap=16, thinking=0, env=ENV, response_schema=schema)
            self.assertEqual(len(api.seen), 1, status)
        api.seen.clear()
        api.replies.append((400, {}, "bad request"))
        self.assertEqual(self.failure(target).kind, "client")
        self.assertEqual(len(api.seen), 1)
        # A second refusal is the real answer and surfaces as it did before.
        api.seen.clear()
        api.replies += [(400, {}, "bad"), (400, {}, f"still bad {KEY}")]
        with self.assertRaises(ProviderError) as caught:
            call(target, "m", "gen", output_cap=16, thinking=0, env=ENV, response_schema=schema)
        self.assertEqual((caught.exception.kind, len(api.seen)), ("client", 2))
        self.assertNotIn(KEY, str(caught.exception))

    def test_openai_dispatch_forwards_the_schema_and_keeps_the_free_only_guard(self) -> None:
        router = Lane(**{**lane("openai", kind="free").__dict__, "base_url": "https://openrouter.ai/api/v1",
                         "models": ("x/y:free", "anthropic/claude-opus-4")})
        schema = files_response_schema(["a.py"])
        with mock.patch("p90.factory.providers.call_openai") as send:
            call(router, "x/y:free", "gen", output_cap=16, thinking=0, env=ENV, json_output=True, response_schema=schema)
            self.assertEqual(self.failure(router, "anthropic/claude-opus-4").kind, "client")
        send.assert_called_once()
        self.assertEqual((send.call_args.kwargs["json_output"], send.call_args.kwargs["response_schema"]), (True, schema))

    def test_call_refuses_a_listed_model_without_free_on_a_free_only_host(self) -> None:
        """A2-r2 L2: the model is in lane.models, so only the ':free' guard stops it."""
        router = Lane(**{**lane("openai", kind="free").__dict__, "base_url": "https://openrouter.ai/api/v1"})
        self.assertIn("anthropic/claude-opus-4", router.models)
        with mock.patch("p90.factory.providers.call_openai") as send:
            self.assertEqual(self.failure(router, "anthropic/claude-opus-4").kind, "client")
        send.assert_not_called()

    def test_retry_after_must_be_finite_and_is_capped(self) -> None:
        """A2-r1 H7."""
        self.assertEqual(
            [parse_retry_after(v) for v in ("inf", "nan", "-1", "1e12", "30", "2.5s", "soon")],
            [None, None, None, 3600.0, 30.0, 2.5, None],
        )

    def test_lost_reply_is_marked_maybe_billed(self) -> None:
        """A connection that fails before sending is safe to retry; a reply cut off after it is not."""
        refused = self.failure(lane("openai", "http://127.0.0.1:1", "free"))
        self.assertEqual((refused.kind, refused.maybe_billed), ("network", False))
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        self.addCleanup(server.close)

        def cut_off() -> None:
            conn, _ = server.accept()
            conn.recv(65536)
            conn.sendall(b"HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: 500\r\n\r\n{")
            conn.close()

        threading.Thread(target=cut_off, daemon=True).start()
        lost = self.failure(lane("openai", f"http://127.0.0.1:{server.getsockname()[1]}", "free"))
        self.assertEqual((lost.kind, lost.maybe_billed), ("network", True))

    def test_cursor_prompt_cannot_be_read_as_a_flag(self) -> None:
        """A2-r1 H8: everything after "--" is the prompt."""
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "cursor-agent"
            fake.write_text("#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps({'result': json.dumps(sys.argv[1:])}))\n")
            fake.chmod(0o755)
            env = {"PATH": f"{tmp}:{os.environ['PATH']}"}
            reply = call(lane("cursor-cli", kind="subscription"), "auto", "--force now", output_cap=16, thinking=0, env=env)
            self.assertEqual(json.loads(reply.text)[-2:], ["--", "--force now"])
            self.assertEqual(self.failure(lane("cursor-cli", kind="subscription"), "auto").kind, "client")

    def test_subscription_usage_limit_is_its_own_error_with_the_reset(self) -> None:
        """A2-r1 #40 BLOCK 3: a usage-limit reply is not a generic client error."""
        soon = int(time.time()) + 5400
        cases = (
            (f"Claude AI usage limit reached|{soon}", 5300, 5400),
            ("You've hit your limit \u00b7 resets 3pm (America/New_York)", 1, 86400),
            ("5-hour limit reached", 3600, 3600),
        )
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "cursor-agent"
            env = {"PATH": f"{tmp}:{os.environ['PATH']}"}
            for text, low, high in cases:
                fake.write_text(f"#!/usr/bin/env python3\nimport json\nprint(json.dumps({{'is_error': True, 'result': {text!r}}}))\nraise SystemExit(1)\n")
                fake.chmod(0o755)
                with self.subTest(text=text), self.assertRaises(ProviderError) as caught:
                    call(lane("cursor-cli", kind="subscription"), "auto", "say hi", output_cap=16, thinking=0, env=env)
                self.assertEqual(caught.exception.kind, "usage_limit")
                self.assertTrue(low <= caught.exception.retry_after <= high, caught.exception.retry_after)
                self.assertNotIn("resets", str(caught.exception))

    def test_only_a_subscription_limit_parks_the_lane(self) -> None:
        """A2-r2 L6: a prompt that is too long is not a usage limit."""
        for text in ("context limit reached", "Prompt is too long: token limit reached", "rate limit reached"):
            self.assertIsNone(usage_limit_wait(text), text)
        for text in ("Claude AI usage limit reached|1", "You've hit your limit", "Weekly limit reached"):
            self.assertIsNotNone(usage_limit_wait(text), text)

    def test_cursor_cli_uses_extended_timeout_and_timeout_is_not_maybe_billed(self) -> None:
        """Live 2026-12-01 failure: 540s cursor-agent timeout parked cursor-cli for 3600s."""
        import subprocess

        self.assertGreaterEqual(CLI_TIMEOUT_SECONDS, 1800)
        seen_timeout: list[int] = []

        def fake_run(argv, **kwargs):
            seen_timeout.append(kwargs["timeout"])
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

        with mock.patch("p90.factory.providers.subprocess.run", side_effect=fake_run):
            with self.assertRaises(ProviderError) as caught:
                call(lane("cursor-cli", kind="subscription"), "auto", "say hi", output_cap=16, thinking=0, env={})
        self.assertEqual(seen_timeout, [CLI_TIMEOUT_SECONDS])
        self.assertEqual((caught.exception.kind, caught.exception.reason, caught.exception.maybe_billed),
                         ("timeout", "command timed out", False))


if __name__ == "__main__":
    unittest.main()
