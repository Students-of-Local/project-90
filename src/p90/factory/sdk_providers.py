"""Claude and Gemini through their official SDKs, with SDK retries off.

Both SDKs are optional (`pip install 'project-90[factory]'`) and imported on first use.
"""
from __future__ import annotations

import importlib
import io
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from p90.factory.lanes import CREDIT_ONLY_PROVIDERS, Lane
from p90.factory.providers import TIMEOUT_SECONDS, ProviderError, Reply, classify, parse_retry_after


def _require_credit_lane(lane: Lane) -> None:
    if lane.provider in CREDIT_ONLY_PROVIDERS and lane.kind != "credit":
        raise ProviderError("client", f"provider {lane.provider!r} is restricted to prepaid credit lanes; nothing was sent")


def call_anthropic(lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int, env: Mapping[str, str]) -> Reply:
    _require_credit_lane(lane)
    client = _anthropic_client(lane, env)
    params = _anthropic_params(model, prompt, output_cap, thinking)
    return _anthropic_reply(_anthropic_guard(lane, lambda: client.messages.create(**params)))


def _anthropic_params(model: str, prompt: str, output_cap: int, thinking: int) -> dict:
    # Sonnet 5.5 rejects "disabled"; its way to switch thinking off is "between_tools".
    off = "between_tools" if model.startswith("claude-sonnet-5-5") else "disabled"
    return {
        "model": model, "max_tokens": output_cap, "messages": [{"role": "user", "content": prompt}],
        "thinking": {"type": "adaptive" if thinking else off},
    }


def _anthropic_client(lane: Lane, env: Mapping[str, str]):
    try:
        import anthropic
    except ImportError:
        raise ProviderError("client", "install the factory extra: pip install 'project-90[factory]'") from None
    return anthropic.Anthropic(api_key=env[lane.key_env], base_url=lane.base_url, max_retries=0, timeout=TIMEOUT_SECONDS)


def _anthropic_guard(lane: Lane, request):
    import anthropic

    try:
        return request()
    except anthropic.APITimeoutError:
        raise ProviderError("timeout", "no reply in time", maybe_billed=True) from None
    except anthropic.APIConnectionError as exc:
        raise _network_error(exc.__cause__) from None
    except anthropic.APIStatusError as exc:
        raise classify(
            lane, exc.status_code, f"{exc.message} {exc.body}", code=getattr(exc, "error_code", None) or "",
            retry_after=parse_retry_after(exc.response.headers.get("retry-after")),
        ) from None


def _network_error(cause: BaseException | None) -> ProviderError:
    """Only a failed connect proves the request never landed; any later loss may have been billed."""
    if isinstance(cause, _transport_errors("ConnectError")):
        return ProviderError("network", "connection failed")
    return ProviderError("network", "reply lost after the request was sent", maybe_billed=True)


def _anthropic_reply(message) -> Reply:
    usage = message.usage
    thinking = getattr(getattr(usage, "output_tokens_details", None), "thinking_tokens", 0) or 0
    # A cache write bills at up to 2x input and a cache read below 1x; both are counted high, never low.
    cached = 2 * (usage.cache_creation_input_tokens or 0) + (usage.cache_read_input_tokens or 0)
    return Reply(
        text="".join(b.text for b in message.content if b.type == "text"),
        tokens_in=usage.input_tokens + cached,
        tokens_out=usage.output_tokens - thinking,
        tokens_thinking=thinking,
        request_id=message.id,
        refused=getattr(message, "stop_reason", None) == "refusal",
        truncated=getattr(message, "stop_reason", None) == "max_tokens",
    )


def submit_anthropic_batch(lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int, custom_id: str, env: Mapping[str, str]) -> str:
    _require_credit_lane(lane)
    client = _anthropic_client(lane, env)
    request = {"custom_id": custom_id, "params": _anthropic_params(model, prompt, output_cap, thinking)}
    return _anthropic_guard(lane, lambda: client.messages.batches.create(requests=[request])).id


def poll_anthropic_batch(lane: Lane, batch_id: str, custom_id: str, *, env: Mapping[str, str]) -> Reply | None:
    """The reply once the batch has ended, else None. An errored item was not billed."""
    client = _anthropic_client(lane, env)

    def fetch():
        if client.messages.batches.retrieve(batch_id).processing_status != "ended":
            return None
        return next((r.result for r in client.messages.batches.results(batch_id) if r.custom_id == custom_id), False)

    result = _anthropic_guard(lane, fetch)
    if result is None:
        return None
    if result and result.type == "succeeded":
        return _anthropic_reply(result.message)
    detail = str(getattr(result, "error", "")) if result else ""
    if "credit balance is too low" in detail.lower():
        raise ProviderError("exhausted", "credit balance too low")
    raise ProviderError("client", f"batch item {getattr(result, 'type', 'missing')}")


def _transport_errors(name: str) -> tuple[type[BaseException], ...]:
    """google-genai raises from `httpx2` or `httpx`, depending on the installed release."""
    found = []
    for module in ("httpx2", "httpx"):
        try:
            found.append(getattr(importlib.import_module(module), name))
        except ImportError:
            pass
    return tuple(found)


def _gemini():
    try:
        from google import genai
        from google.genai import errors, types
    except ImportError:
        raise ProviderError("client", "install the factory extra: pip install 'project-90[factory]'") from None
    return genai, errors, types


def _gemini_client(lane: Lane, env: Mapping[str, str]):
    genai, _, types = _gemini()
    return genai.Client(
        api_key=env[lane.key_env], vertexai=False,
        http_options=types.HttpOptions(base_url=lane.base_url, timeout=TIMEOUT_SECONDS * 1000),
    )


def thinking_level(model: str, thinking: int = 0) -> str:
    """The lowest thinking level a Gemini model takes: only Flash-Lite accepts "minimal", and gemini-3.8-flash
    answers it with 400 INVALID_ARGUMENT, so every other model asks for "low"."""
    return "minimal" if not thinking and "flash-lite" in model else "low"


def _gemini_config(
    model: str, output_cap: int, thinking: int, *, json_output: bool = False, response_schema: dict | None = None,
):
    types = _gemini()[2]
    extra: dict = {}
    if json_output or response_schema is not None:
        extra["response_mime_type"] = "application/json"
    if response_schema is not None:
        extra["response_schema"] = response_schema
    return types.GenerateContentConfig(
        max_output_tokens=output_cap,
        thinking_config=types.ThinkingConfig(thinking_level=thinking_level(model, thinking)),
        **extra,
    )


def _gemini_guard(lane: Lane, request):
    errors = _gemini()[1]
    try:
        return request()
    except errors.APIError as exc:
        header = getattr(exc.response, "headers", {}).get("retry-after")
        delay = re.search(r"retryDelay['\"]?: ?['\"]([0-9.]+)s", str(exc.details))
        raise classify(
            lane, exc.code, f"{exc.message} {exc.details}",
            retry_after=parse_retry_after(header or (delay and delay.group(1))),
        ) from None
    except _transport_errors("TimeoutException"):
        raise ProviderError("timeout", "no reply in time", maybe_billed=True) from None
    except _transport_errors("TransportError") as exc:
        raise _network_error(exc) from None


# Gemini marks a refusal by a candidate's finish reason, or by a block reason when it refused the prompt.
GEMINI_REFUSED = ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII")


def _gemini_refused(finish_reason, block_reason) -> bool:
    return bool(block_reason) or getattr(finish_reason, "name", finish_reason) in GEMINI_REFUSED


def _gemini_reply(response) -> Reply:
    usage = response.usage_metadata
    first = (response.candidates or [None])[0]
    return Reply(
        text=response.text or "",
        tokens_in=usage.prompt_token_count or 0,
        tokens_out=usage.candidates_token_count or 0,
        tokens_thinking=usage.thoughts_token_count or 0,
        request_id=response.response_id or "",
        refused=_gemini_refused(getattr(first, "finish_reason", None),
                                getattr(response.prompt_feedback, "block_reason", None)),
        truncated=getattr(getattr(first, "finish_reason", None), "name", getattr(first, "finish_reason", None)) == "MAX_TOKENS",
    )


def call_gemini(
    lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int,
    env: Mapping[str, str], json_output: bool = False, response_schema: dict | None = None,
) -> Reply:
    client = _gemini_client(lane, env)
    config = _gemini_config(model, output_cap, thinking, json_output=json_output, response_schema=response_schema)
    return _gemini_reply(_gemini_guard(lane, lambda: client.models.generate_content(model=model, contents=prompt, config=config)))


def submit_gemini_batch(
    lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int,
    custom_id: str, env: Mapping[str, str], json_output: bool = False, response_schema: dict | None = None,
) -> str:
    client, types = _gemini_client(lane, env), _gemini()[2]
    request = types.InlinedRequest(
        contents=prompt,
        config=_gemini_config(model, output_cap, thinking, json_output=json_output, response_schema=response_schema),
        metadata={"key": custom_id},
    )
    return _gemini_guard(lane, lambda: client.batches.create(model=model, src=[request])).name


GEMINI_ENDED = ("JOB_STATE_SUCCEEDED", "JOB_STATE_PARTIALLY_SUCCEEDED")
GEMINI_UNBILLED = ("JOB_STATE_FAILED", "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED")


def poll_gemini_batch(lane: Lane, batch_id: str, custom_id: str, *, env: Mapping[str, str]) -> Reply | None:
    """The reply once the job has ended, else None. A failed, cancelled or expired job is not billed."""
    client = _gemini_client(lane, env)
    job = _gemini_guard(lane, lambda: client.batches.get(name=batch_id))
    state = getattr(job.state, "name", str(job.state or ""))
    if state in GEMINI_UNBILLED:
        raise ProviderError("client", f"batch item {state.removeprefix('JOB_STATE_').lower()}")
    if state not in GEMINI_ENDED:
        return None
    items = (job.dest.inlined_responses if job.dest else None) or []
    item = next((r for r in items if (r.metadata or {}).get("key") == custom_id), None)
    if item is not None and item.response is not None:
        return _gemini_reply(item.response)
    error = getattr(item, "error", None)
    if error is not None:
        failure = classify(lane, int(getattr(error, "code", 0) or 0), str(getattr(error, "message", "")))
        if failure.kind == "exhausted":
            raise failure
        raise ProviderError("client", "batch item errored")
    raise ProviderError("client", "batch item missing")


def submit_batch(lane: Lane, model: str, prompt: str, **kwargs) -> str:
    _require_credit_lane(lane)
    if lane.provider == "gemini":
        return submit_gemini_batch(lane, model, prompt, **kwargs)
    kwargs.pop("json_output", None)
    kwargs.pop("response_schema", None)
    return submit_anthropic_batch(lane, model, prompt, **kwargs)


def poll_batch(lane: Lane, batch_id: str, custom_id: str, *, env: Mapping[str, str]) -> Reply | None:
    poll = poll_gemini_batch if lane.provider == "gemini" else poll_anthropic_batch
    return poll(lane, batch_id, custom_id, env=env)


# Many requests in one batch, for bulk labeling. Each request is a dict with custom_id, system,
# user, max_tokens and temperature; the system text is the same for every request of a batch.
# Gemini gets the temperature. Claude 5.5 models refuse any temperature field (400 "Extra inputs
# are not permitted"), so the Anthropic path leaves it out and runs with thinking off instead.
GEMINI_INLINE_MAX_BYTES = 19_000_000  # the API takes inline batches up to 20 MB; the rest is margin


@dataclass(frozen=True)
class BulkItem:
    custom_id: str
    reply: Reply | None  # None when the request errored, which the provider does not bill
    error: str = ""  # an error kind, never provider text


@dataclass(frozen=True)
class BulkPoll:
    done: bool
    counts: dict = field(default_factory=dict)
    items: tuple[BulkItem, ...] = ()
    billed: bool = True  # False for a Gemini job that failed, was cancelled or expired


def _anthropic_bulk_request(model: str, req: Mapping) -> dict:
    params = _anthropic_params(model, req["user"], req["max_tokens"], 0)
    params["system"] = [{"type": "text", "text": req["system"], "cache_control": {"type": "ephemeral"}}]
    if req.get("schema"):  # the reply must be JSON matching this schema (structured outputs)
        params["output_config"] = {"format": {"type": "json_schema", "schema": req["schema"]}}
    return {"custom_id": req["custom_id"], "params": params}


def _anthropic_item(row) -> BulkItem:
    result = row.result
    if result.type == "succeeded":
        return BulkItem(row.custom_id, _anthropic_reply(result.message))
    low = str(getattr(result, "error", "")).lower()
    return BulkItem(row.custom_id, None, "exhausted" if "credit balance is too low" in low else result.type)


def _gemini_bulk_config(model: str, req: Mapping):
    types = _gemini()[2]
    return types.GenerateContentConfig(
        system_instruction=req["system"], temperature=req["temperature"], max_output_tokens=req["max_tokens"],
        thinking_config=types.ThinkingConfig(thinking_level=thinking_level(model)),
    )


def _gemini_file_line(model: str, req: Mapping) -> str:
    request = {
        "contents": [{"role": "user", "parts": [{"text": req["user"]}]}],
        "systemInstruction": {"parts": [{"text": req["system"]}]},
        "generationConfig": {"maxOutputTokens": req["max_tokens"], "temperature": req["temperature"],
                             "thinkingConfig": {"thinkingLevel": thinking_level(model).upper()}},
    }
    return json.dumps({"key": req["custom_id"], "request": request})


def _gemini_src(client, model: str, requests: list) -> object:
    """Inline requests while they fit the API's size limit, else one uploaded JSONL file."""
    types = _gemini()[2]
    lines = [_gemini_file_line(model, req) for req in requests]
    if sum(len(line.encode()) for line in lines) <= GEMINI_INLINE_MAX_BYTES:
        return [types.InlinedRequest(contents=req["user"], config=_gemini_bulk_config(model, req), metadata={"key": req["custom_id"]})
                for req in requests]
    data = io.BytesIO(("\n".join(lines) + "\n").encode())
    uploaded = client.files.upload(file=data, config=types.UploadFileConfig(mime_type="jsonl", display_name="p90-bulk"))
    return types.BatchJobSource(file_name=uploaded.name)


def _gemini_error(lane: Lane, error) -> str:
    """'exhausted' for a spend cap or billing stop, else 'errored'."""
    code, message = (error.get("code"), error.get("message")) if isinstance(error, dict) else (
        getattr(error, "code", 0), getattr(error, "message", ""))
    return "exhausted" if classify(lane, int(code or 0), str(message or "")).kind == "exhausted" else "errored"


def _gemini_file_item(lane: Lane, row: dict) -> BulkItem:
    response = row.get("response")
    if not response:
        return BulkItem(row.get("key", ""), None, _gemini_error(lane, row.get("error")))
    first = (response.get("candidates") or [{}])[0]
    parts = (first.get("content") or {}).get("parts") or []
    usage = response.get("usageMetadata") or {}
    return BulkItem(row.get("key", ""), Reply(
        text="".join(p.get("text", "") for p in parts if not p.get("thought")),
        tokens_in=usage.get("promptTokenCount", 0), tokens_out=usage.get("candidatesTokenCount", 0),
        tokens_thinking=usage.get("thoughtsTokenCount", 0), request_id=response.get("responseId", ""),
        refused=_gemini_refused(first.get("finishReason"), (response.get("promptFeedback") or {}).get("blockReason")),
        truncated=first.get("finishReason") == "MAX_TOKENS",
    ))


def submit_bulk(lane: Lane, model: str, requests: list, *, env: Mapping[str, str]) -> str:
    """One batch holding every request; the batch id."""
    _require_credit_lane(lane)
    if lane.provider == "gemini":
        client = _gemini_client(lane, env)
        return _gemini_guard(lane, lambda: client.batches.create(model=model, src=_gemini_src(client, model, requests))).name
    client = _anthropic_client(lane, env)
    body = [_anthropic_bulk_request(model, req) for req in requests]
    return _anthropic_guard(lane, lambda: client.messages.batches.create(requests=body)).id


def poll_bulk(lane: Lane, batch_id: str, *, env: Mapping[str, str]) -> BulkPoll:
    """Counts while the batch runs; every item once it has ended. A failed Gemini job ends with no items."""
    if lane.provider == "gemini":
        client = _gemini_client(lane, env)
        job = _gemini_guard(lane, lambda: client.batches.get(name=batch_id))
        state = getattr(job.state, "name", str(job.state or ""))
        stats = job.completion_stats
        counts = {"succeeded": stats.successful_count or 0, "failed": stats.failed_count or 0} if stats else {}
        if state in GEMINI_UNBILLED:  # unbilled only on counts of zero; unknown (the SDK drops them) stays billed
            return BulkPoll(True, counts, billed=stats is None or any(counts.values()))
        if state not in GEMINI_ENDED:
            return BulkPoll(False, counts)
        if job.dest and job.dest.file_name:
            raw = _gemini_guard(lane, lambda: client.files.download(file=job.dest.file_name))
            rows = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
            return BulkPoll(True, counts, tuple(_gemini_file_item(lane, row) for row in rows))
        items = tuple(
            BulkItem((r.metadata or {}).get("key", ""), _gemini_reply(r.response) if r.response else None,
                     "" if r.response else _gemini_error(lane, r.error))
            for r in ((job.dest.inlined_responses if job.dest else None) or [])
        )
        return BulkPoll(True, counts, items)
    client = _anthropic_client(lane, env)
    batch = _anthropic_guard(lane, lambda: client.messages.batches.retrieve(batch_id))
    counts = batch.request_counts.model_dump()
    if batch.processing_status != "ended":
        return BulkPoll(False, counts)
    rows = _anthropic_guard(lane, lambda: list(client.messages.batches.results(batch_id)))
    return BulkPoll(True, counts, tuple(_anthropic_item(row) for row in rows))
