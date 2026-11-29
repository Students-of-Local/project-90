"""Local LLM backends (Ollama and OpenAI-compatible servers) using Python stdlib only."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

THINK_BLOCK_RE = re.compile(r"<think>(.*?)</think>", re.S)


@dataclass(frozen=True)
class ModelInfo:
    model: str
    backend: str
    base_url: str
    parameter_count_b: float | None
    quantization: str | None
    disk_size_gb: float | None


@dataclass(frozen=True)
class ChatResponse:
    content: str
    thinking: str
    tokens_out: int
    tokens_in: int
    latency_ms: float
    tok_per_sec: float
    raw_response: dict[str, Any] | None = None


def _http_json(url: str, payload: dict[str, Any] | None = None, timeout: int = 180) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {exc.code} from {url}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach {url}: {exc.reason}") from exc


def _parse_params_b(raw: str | int | float | None) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return round(float(raw) / 1e9, 3) if raw > 1e6 else round(float(raw), 3)
    text = str(raw).strip().upper()
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([BM])", text)
    if not m:
        return None
    val = float(m.group(1))
    return round(val / 1000.0, 3) if m.group(2) == "M" else round(val, 3)


def strip_think_tags(text: str) -> tuple[str, str]:
    thoughts: list[str] = []

    def _collect(match: re.Match[str]) -> str:
        thoughts.append(match.group(1).strip())
        return ""

    cleaned = THINK_BLOCK_RE.sub(_collect, text).strip()
    return cleaned, "\n".join(t for t in thoughts if t)


class LocalBackend:
    """Thin client for Ollama (/api/chat) or OpenAI-compatible (/v1/chat/completions)."""

    def __init__(self, backend: str = "ollama", base_url: str | None = None, timeout: int = 180) -> None:
        if backend not in {"ollama", "openai"}:
            raise ValueError(f"Unsupported backend: {backend}")
        self.backend = backend
        if base_url:
            self.base_url = base_url.rstrip("/")
        else:
            self.base_url = "http://127.0.0.1:11434" if backend == "ollama" else "http://127.0.0.1:8080"
        self.timeout = timeout

    def inspect_model(self, model: str) -> ModelInfo:
        if self.backend == "ollama":
            disk_gb: float | None = None
            params_b: float | None = None
            quant: str | None = None
            try:
                tags = _http_json(f"{self.base_url}/api/tags", timeout=15)
                for item in tags.get("models", []):
                    if item.get("name") == model or item.get("model") == model:
                        size_bytes = item.get("size")
                        if isinstance(size_bytes, (int, float)):
                            disk_gb = round(size_bytes / 1e9, 2)
                        details = item.get("details") or {}
                        params_b = _parse_params_b(details.get("parameter_size"))
                        quant = details.get("quantization_level")
                        break
            except RuntimeError:
                pass
            if params_b is None:
                try:
                    show = _http_json(f"{self.base_url}/api/show", {"model": model}, timeout=15)
                    mi = show.get("model_info") or {}
                    params_b = _parse_params_b(mi.get("general.parameter_count"))
                    details = show.get("details") or {}
                    if params_b is None:
                        params_b = _parse_params_b(details.get("parameter_size"))
                    if quant is None:
                        quant = details.get("quantization_level")
                except RuntimeError:
                    pass
            if params_b is None:
                params_b = _parse_params_b(model)
            return ModelInfo(
                model=model,
                backend=self.backend,
                base_url=self.base_url,
                parameter_count_b=params_b,
                quantization=quant,
                disk_size_gb=disk_gb,
            )

        quant_m = re.search(r"(Q[2-8]_[A-Z0-9_]+|F16|BF16)", model, re.I)
        return ModelInfo(
            model=model,
            backend=self.backend,
            base_url=self.base_url,
            parameter_count_b=_parse_params_b(model),
            quantization=quant_m.group(1).upper() if quant_m else None,
            disk_size_gb=None,
        )

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        seed: int = 1,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        think: bool | None = None,
    ) -> ChatResponse:
        t0 = time.perf_counter()
        if self.backend == "ollama":
            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {
                    "seed": seed,
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }
            if think is not None:
                payload["think"] = think
            raw = _http_json(f"{self.base_url}/api/chat", payload, timeout=self.timeout)
            wall_ms = (time.perf_counter() - t0) * 1000.0
            msg = raw.get("message") or {}
            content_raw = str(msg.get("content") or "")
            thinking_field = str(msg.get("thinking") or "")
            content, inline_thought = strip_think_tags(content_raw)
            thinking = "\n".join(x for x in (thinking_field.strip(), inline_thought) if x)
            tokens_out = int(raw.get("eval_count") or 0)
            tokens_in = int(raw.get("prompt_eval_count") or 0)
            eval_ns = float(raw.get("eval_duration") or 0.0)
            tps = round(tokens_out / (eval_ns / 1e9), 1) if eval_ns > 0 and tokens_out > 0 else 0.0
            return ChatResponse(
                content=content,
                thinking=thinking,
                tokens_out=tokens_out,
                tokens_in=tokens_in,
                latency_ms=round(wall_ms, 1),
                tok_per_sec=tps,
                raw_response=raw,
            )

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "seed": seed,
            "max_tokens": max_tokens,
        }
        if think is not None:
            payload["chat_template_kwargs"] = {"enable_thinking": think}
        raw = _http_json(f"{self.base_url}/v1/chat/completions", payload, timeout=self.timeout)
        wall_ms = (time.perf_counter() - t0) * 1000.0
        choices = raw.get("choices") or []
        if not choices:
            raise RuntimeError(f"Empty choices returned from {self.base_url}/v1/chat/completions")
        msg = choices[0].get("message") or {}
        content_raw = str(msg.get("content") or "")
        reasoning = str(msg.get("reasoning_content") or "")
        content, inline_thought = strip_think_tags(content_raw)
        thinking = "\n".join(x for x in (reasoning.strip(), inline_thought) if x)
        usage = raw.get("usage") or {}
        timings = raw.get("timings") or {}
        tokens_out = int(usage.get("completion_tokens") or timings.get("predicted_n") or 0)
        tokens_in = int(usage.get("prompt_tokens") or timings.get("prompt_n") or 0)
        if timings.get("predicted_per_second"):
            tps = round(float(timings["predicted_per_second"]), 1)
        else:
            tps = round(tokens_out / (wall_ms / 1000.0), 1) if wall_ms > 0 and tokens_out > 0 else 0.0
        return ChatResponse(
            content=content,
            thinking=thinking,
            tokens_out=tokens_out,
            tokens_in=tokens_in,
            latency_ms=round(wall_ms, 1),
            tok_per_sec=tps,
            raw_response=raw,
        )
