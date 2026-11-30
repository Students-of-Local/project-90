"""Claude and Gemini through their official SDKs, with SDK retries off.

Both SDKs are optional (`pip install 'project-90[factory]'`) and imported on first use.
"""
from __future__ import annotations

import importlib
import re
from collections.abc import Mapping

from p90.factory.lanes import Lane
from p90.factory.providers import TIMEOUT_SECONDS, ProviderError, Reply, classify, parse_retry_after


def call_anthropic(lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int, env: Mapping[str, str]) -> Reply:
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
    )


def submit_anthropic_batch(lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int, custom_id: str, env: Mapping[str, str]) -> str:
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


def _gemini_config(output_cap: int, thinking: int):
    types = _gemini()[2]
    return types.GenerateContentConfig(
        max_output_tokens=output_cap,
        thinking_config=types.ThinkingConfig(thinking_level="low" if thinking else "minimal"),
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


def _gemini_reply(response) -> Reply:
    usage = response.usage_metadata
    return Reply(
        text=response.text or "",
        tokens_in=usage.prompt_token_count or 0,
        tokens_out=usage.candidates_token_count or 0,
        tokens_thinking=usage.thoughts_token_count or 0,
        request_id=response.response_id or "",
    )


def call_gemini(lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int, env: Mapping[str, str]) -> Reply:
    client = _gemini_client(lane, env)
    config = _gemini_config(output_cap, thinking)
    return _gemini_reply(_gemini_guard(lane, lambda: client.models.generate_content(model=model, contents=prompt, config=config)))


def submit_gemini_batch(lane: Lane, model: str, prompt: str, *, output_cap: int, thinking: int, custom_id: str, env: Mapping[str, str]) -> str:
    client, types = _gemini_client(lane, env), _gemini()[2]
    request = types.InlinedRequest(contents=prompt, config=_gemini_config(output_cap, thinking), metadata={"key": custom_id})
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
    submit = submit_gemini_batch if lane.provider == "gemini" else submit_anthropic_batch
    return submit(lane, model, prompt, **kwargs)


def poll_batch(lane: Lane, batch_id: str, custom_id: str, *, env: Mapping[str, str]) -> Reply | None:
    poll = poll_gemini_batch if lane.provider == "gemini" else poll_anthropic_batch
    return poll(lane, batch_id, custom_id, env=env)
