"""One call to one provider, with errors sorted into what the router should do next.

`ProviderError` never carries provider text: an error body can echo a request or a key.
The router owns every retry. Claude and Gemini live in `sdk_providers`. Free providers speak the OpenAI shape over plain HTTP, and
the Cursor CLI subscription lane runs cursor-agent. The Claude CLI is never run.
"""
from __future__ import annotations

import http.client
import json
import math
import os
import re
import socket
import subprocess
import tempfile
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from p90.factory.lanes import CLI_PROVIDERS, CREDIT_ONLY_PROVIDERS, Lane

TIMEOUT_SECONDS = 180
# cursor-agent runs multi-file prompts without per-call billing. Grok's finished validation sets ran 46k to 86k output
# tokens at about 85 tokens a second (measured 2026-12-03), up to about 1,000s, so 900s cut off the larger ones.
CLI_TIMEOUT_SECONDS = TIMEOUT_SECONDS * 10  # 1,800s
MAX_RETRY_AFTER = 3600.0
USER_AGENT = "project-90-factory"
# Gemini adds this to ordinary rate limits, so it is not a sign of a billing stop.
GEMINI_BOILERPLATE = "please check your plan and billing details"
# A subscription tool's usage-limit reply. Its reset time, when given, is parsed below.
# Narrow on purpose: "context limit reached" is about one prompt, not the subscription.
USAGE_LIMIT = re.compile(r"usage limit|hit your limit|\b(?:\d+-hour|daily|weekly) limit reached", re.I)
DEFAULT_RESET_SECONDS = 3600.0
SECRETISH_ENV = ("ANTHROPIC_", "CLAUDE_CODE_USE_", "CURSOR_API", "OPENAI_", "GEMINI_", "GOOGLE_")


@dataclass(frozen=True)
class Reply:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_thinking: int = 0
    request_id: str = ""
    refused: bool = False  # the provider marked the reply a refusal
    truncated: bool = False  # the provider stopped at max_tokens / length


class ProviderError(Exception):
    """kind: exhausted | usage_limit | rate_limit | server | network | timeout | client.

    `maybe_billed` is True when the request may have reached the provider and the reply was
    lost, so the call must be neither retried nor released. `status` is the HTTP status, if any.
    """

    def __init__(
        self, kind: str, reason: str, *, retry_after: float | None = None, maybe_billed: bool = False,
        status: int | None = None,
    ):
        super().__init__(f"{kind}: {reason}")
        self.kind, self.reason, self.retry_after, self.maybe_billed = kind, reason, retry_after, maybe_billed
        self.status = status


def classify(lane: Lane, status: int, text: str, *, code: str = "", retry_after: float | None = None) -> ProviderError:
    low = text.lower()
    exhausted = None
    if status == 402:
        exhausted = "payment required (402)"
    elif lane.provider == "anthropic":
        if status in (400, 403) and "credit balance is too low" in low:
            exhausted = "credit balance too low"
        elif code == "enforced_spend_limit_reached":
            exhausted = "spend limit reached"
    elif lane.provider == "gemini" and status in (403, 429):
        if re.search(r"spend(ing)?[ -](cap|limit)|billing", low.replace(GEMINI_BOILERPLATE, "")):
            exhausted = f"spend cap or billing stop ({status})"
    elif lane.kind == "free" and not lane.free_models_only and status in (403, 429):
        if re.search(r"quota|per[ -]day|daily|monthly|neurons|credits", low) and not re.search(
            r"per[ -](minute|second)", low
        ):
            exhausted = f"free quota used up ({status})"
    if exhausted:
        return ProviderError("exhausted", exhausted, retry_after=retry_after, status=status)
    if status == 429:
        return ProviderError("rate_limit", "rate limited (429)", retry_after=retry_after, status=status)
    if status >= 500 or status in (408, 409):
        return ProviderError("server", f"server error ({status})", retry_after=retry_after, status=status)
    return ProviderError("client", f"request refused ({status})", status=status)


def parse_retry_after(value) -> float | None:
    """Seconds from a `retry-after` header or a Google `retryDelay` such as '30s', at most an hour."""
    try:
        seconds = float(str(value).strip().removesuffix("s"))
    except ValueError:
        return None
    return min(seconds, MAX_RETRY_AFTER) if math.isfinite(seconds) and seconds >= 0 else None


def usage_limit_wait(text: str, now: datetime | None = None) -> float | None:
    """Seconds until a usage limit named in `text` resets, an hour when it gives no time, else None."""
    if not USAGE_LIMIT.search(text):
        return None
    now = now or datetime.now(timezone.utc)
    epoch = re.search(r"\|(\d{10})\b", text)
    if epoch:
        return min(max(float(epoch.group(1)) - now.timestamp(), 0.0), 86400.0)
    clock = re.search(r"resets?(?: at)? (\d{1,2})(?::(\d{2}))?\s*([ap]m)(?:\s*\(([\w/+-]+)\))?", text, re.I)
    if not clock:
        return DEFAULT_RESET_SECONDS
    try:
        zone = ZoneInfo(clock.group(4)) if clock.group(4) else None
    except (ZoneInfoNotFoundError, ValueError):
        zone = None
    local = now.astimezone(zone)  # None: this machine's zone, which is the tool's too
    hour = int(clock.group(1)) % 12 + (12 if clock.group(3).lower() == "pm" else 0)
    reset = local.replace(hour=hour, minute=int(clock.group(2) or 0), second=0, microsecond=0)
    return ((reset if reset > local else reset + timedelta(days=1)) - local).total_seconds()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib would resend the Authorization header to wherever a redirect points."""

    def redirect_request(self, *args, **kwargs):
        return None


# Statuses an OpenAI-compatible endpoint uses to refuse a request it cannot serve as sent. A refusal is not billed,
# so a request that asked for structured output is sent once more without it.
FORMAT_REFUSED = (400, 404, 422)


def json_schema(schema: object) -> tuple[object, bool]:
    """The Gemini-style OpenAPI schema from `files_response_schema` as JSON Schema, and whether it meets OpenAI's
    strict-mode rules (every object closed and listing all its properties as required)."""
    if isinstance(schema, list):
        parts = [json_schema(item) for item in schema]
        return [part for part, _ in parts], all(ok for _, ok in parts)
    if not isinstance(schema, dict):
        return schema, True
    out: dict = {}
    strict = True
    for key, value in schema.items():
        if key == "type" and isinstance(value, str):
            out[key] = value.lower()
        elif key == "properties" and isinstance(value, dict):
            converted = {name: json_schema(sub) for name, sub in value.items()}
            out[key] = {name: part for name, (part, _) in converted.items()}
            strict = strict and all(ok for _, ok in converted.values())
        elif key == "items":
            out[key], ok = json_schema(value)
            strict = strict and ok
        else:
            out[key] = value
    if out.get("type") == "object":
        out.setdefault("additionalProperties", False)
        strict = strict and set(out.get("required") or ()) == set(out.get("properties") or ())
    return out, strict


def openai_response_format(json_output: bool, response_schema: dict | None) -> dict | None:
    """The `response_format` for an OpenAI-compatible request: the schema when one is given, else JSON mode."""
    if response_schema is not None:
        schema, strict = json_schema(response_schema)
        return {"type": "json_schema", "json_schema": {"name": "reply", "strict": strict, "schema": schema}}
    return {"type": "json_object"} if json_output else None


def openai_reasoning(model: str, *, output_cap: int, thinking: int) -> dict[str, object] | None:
    """Per-model OpenRouter `reasoning` bound so hidden thinking does not starve visible output."""
    if model.startswith("baidu/ernie"):
        # ERNIE 5.5 Flash ignores reasoning.max_tokens and defaults to effort="high" (~80% of max_tokens).
        return {"effort": "low"}
    if model.startswith("nvidia/nemotron") and (thinking or output_cap >= 4096):
        # Nemotron supports reasoning.max_tokens and has no "low" effort; cap large or explicit-thinking calls.
        return {"max_tokens": thinking or 2048}
    return None


def call_openai(
    lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int, env: Mapping[str, str],
    json_output: bool = False, response_schema: dict | None = None,
) -> Reply:
    url = lane.base_url.format(account_id=env.get(lane.account_env, "")) + "/chat/completions"
    body: dict[str, object] = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": output_cap}
    reasoning = openai_reasoning(model, output_cap=output_cap, thinking=thinking)
    if reasoning is not None:
        body["reasoning"] = reasoning
    # OpenRouter's provider.require_parameters stays unset: an endpoint without structured output still serves the call.
    response_format = openai_response_format(json_output, response_schema)
    if response_format is not None:
        body["response_format"] = response_format
    headers = {"Authorization": f"Bearer {env[lane.key_env]}", "Content-Type": "application/json", "User-Agent": USER_AGENT}
    try:
        data = _post_openai(lane, url, body, headers)
    except ProviderError as error:
        if "response_format" not in body or error.kind != "client" or error.status not in FORMAT_REFUSED:
            raise
        # Some endpoints refuse response_format outright: ask again in plain form, which worked before it was sent.
        data = _post_openai(lane, url, {k: v for k, v in body.items() if k != "response_format"}, headers)
    try:
        usage = data.get("usage") or {}
        reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        return Reply(
            text=data["choices"][0]["message"].get("content") or "",
            tokens_in=usage.get("prompt_tokens") or 0,
            tokens_out=max((usage.get("completion_tokens") or 0) - reasoning, 0),
            tokens_thinking=reasoning,
            request_id=str(data.get("id") or ""),
            truncated=data["choices"][0].get("finish_reason") == "length",
        )
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ProviderError("client", "reply had no choices") from None


def _post_openai(lane: Lane, url: str, body: dict, headers: dict) -> dict:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        with exc:
            detail = exc.read(8192).decode("utf-8", "replace")
        raise classify(lane, exc.code, detail, retry_after=parse_retry_after(exc.headers.get("retry-after"))) from None
    except (TimeoutError, socket.timeout):
        raise ProviderError("timeout", "no reply in time", maybe_billed=True) from None
    except urllib.error.URLError:
        # urllib wraps only what fails while connecting or sending, so the request never landed whole.
        raise ProviderError("network", "connection failed") from None
    except (ConnectionError, http.client.HTTPException):
        raise ProviderError("network", "reply lost after the request was sent", maybe_billed=True) from None
    except ValueError:
        raise ProviderError("client", "reply was not JSON") from None


def cli_env(env: Mapping[str, str], secrets: tuple[str, ...]) -> dict[str, str]:
    """Strip API credentials so a command-line tool uses its subscription, never a paid key."""
    return {
        name: value for name, value in env.items()
        if not name.startswith((*SECRETISH_ENV, "P90_")) and not any(s in value for s in secrets)
    }



def cli_usage_tokens(usage) -> tuple[int, int]:
    """Input and output token counts from a cursor-agent JSON usage object. The tool has used `input_tokens` /
    `output_tokens` and also `prompt_tokens` / `completion_tokens` (and camelCase forms); a missing or unknown
    shape counts as zero, and must not hide a successful reply."""
    if not isinstance(usage, dict):
        return 0, 0

    def _count(*names: str) -> int:
        for name in names:
            value = usage.get(name)
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)) and value > 0:
                return int(value)
        return 0

    return (
        _count("input_tokens", "prompt_tokens", "inputTokens", "promptTokenCount"),
        _count("output_tokens", "completion_tokens", "outputTokens", "completionTokenCount", "candidatesTokenCount"),
    )


def call_cli(lane: Lane, model: str, prompt: str, *, env: Mapping[str, str], secrets: tuple[str, ...]) -> Reply:
    # The Cursor CLI is the only command-line tool; the Claude CLI may not be used (owner, 2026-12-01).
    if lane.provider != "cursor-cli":
        raise ProviderError("client", f"no command-line tool for provider {lane.provider!r}; nothing was run")
    # "ask" mode is read-only; the empty working directory has nothing to read. After "--" the
    # prompt is never a flag, but a one-word prompt could still name a subcommand such as "update".
    if len(prompt.split()) < 2:
        raise ProviderError("client", "cursor-agent refuses a one-word prompt; nothing was run")
    argv = ["cursor-agent", "-p", "--output-format", "json", "--mode", "ask", "--trust", "--model", model, "--", prompt]
    stdin = ""
    with tempfile.TemporaryDirectory(prefix="p90-cli-") as workdir:
        try:
            done = subprocess.run(
                argv, input=stdin, capture_output=True, text=True, cwd=workdir,
                env=cli_env(env, secrets), timeout=CLI_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            # Subscription CLI has $0 per-call cost: not per-call billed, so the router falls through without parking.
            raise ProviderError("timeout", "command timed out", maybe_billed=False) from None
        except OSError:
            raise ProviderError("client", f"{argv[0]} could not be run") from None
    try:
        data = json.loads(done.stdout)
        if done.returncode or data.get("is_error"):
            raise ValueError
        usage = data.get("usage") or data.get("token_usage") or {}
        tokens_in, tokens_out = cli_usage_tokens(usage)
        if tokens_in == 0 and tokens_out == 0:
            tokens_in, tokens_out = cli_usage_tokens(data)
        return Reply(
            text=str(data["result"]),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            request_id=str(data.get("request_id") or data.get("session_id") or ""),
        )
    except (ValueError, KeyError, AttributeError):
        wait = usage_limit_wait(f"{done.stdout}\n{done.stderr}")
        if wait is not None:
            raise ProviderError("usage_limit", f"{argv[0]} usage limit reached", retry_after=wait) from None
        raise ProviderError("client", f"{argv[0]} failed (exit {done.returncode})") from None


def call(
    lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int,
    env: Mapping[str, str] = os.environ, secrets: tuple[str, ...] = (), json_output: bool = False,
    response_schema: dict | None = None,
) -> Reply:
    """`output_cap` is the whole output limit; the `thinking` budget is already inside it."""
    if lane.provider in CREDIT_ONLY_PROVIDERS and lane.kind != "credit":
        raise ProviderError("client", f"provider {lane.provider!r} is restricted to prepaid credit lanes; nothing was sent")
    if lane.free_models_only and not model.endswith(":free"):
        raise ProviderError("client", "free-only lane: a model without ':free' was refused; nothing was sent")
    if model not in lane.models:
        raise ProviderError("client", "model is not allowed on this lane; nothing was sent")
    if lane.provider in CLI_PROVIDERS:
        return call_cli(lane, model, prompt, env=env, secrets=secrets)
    if lane.provider == "openai":
        return call_openai(
            lane, model, prompt, output_cap=output_cap, thinking=thinking, env=env, json_output=json_output,
            response_schema=response_schema,
        )
    if lane.provider not in ("anthropic", "gemini"):
        raise ProviderError("client", f"no adapter for provider {lane.provider!r}; nothing was sent")
    from p90.factory import sdk_providers

    if lane.provider == "gemini":
        return sdk_providers.call_gemini(
            lane, model, prompt, output_cap=output_cap, thinking=thinking, env=env, json_output=json_output,
            response_schema=response_schema,
        )
    return sdk_providers.call_anthropic(lane, model, prompt, output_cap=output_cap, thinking=thinking, env=env)
