"""Local LLM backends (Ollama and OpenAI-compatible servers) using Python stdlib only."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

THINK_BLOCK_RE = re.compile(r"<think>(.*?)</think>", re.S)
_RETRYABLE_HTTP_CODES = {408, 429, 500, 502, 503, 504}


def _is_openrouter_url(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host == "openrouter.ai" or host.endswith(".openrouter.ai")


def _auth_headers_for_url(url: str) -> dict[str, str]:
    if _is_openrouter_url(url):
        key = os.environ.get("P90_OPENROUTER_KEY") or os.environ.get("OPENROUTER_API_KEY") or ""
        if key.strip():
            return {
                "Authorization": f"Bearer {key.strip()}",
                "HTTP-Referer": "https://github.com/Students-of-Local/project-90",
                "X-Title": "Project 90",
            }
        return {}
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if host not in {"", "127.0.0.1", "localhost", "::1"}:
        key = os.environ.get("P90_OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
        if key.strip():
            return {"Authorization": f"Bearer {key.strip()}"}
    return {}


@dataclass(frozen=True)
class ModelInfo:
    model: str
    backend: str
    base_url: str
    parameter_count_b: float | None
    quantization: str | None
    disk_size_gb: float | None
    server_build_info: str | None = None


@dataclass(frozen=True)
class ChatResponse:
    content: str
    thinking: str
    tokens_out: int
    tokens_in: int
    latency_ms: float
    tok_per_sec: float


def _http_json(
    url: str,
    payload: dict[str, Any] | None = None,
    timeout: int = 180,
    extra_headers: dict[str, str] | None = None,
    retries: int = 0,
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    if extra_headers:
        headers.update(extra_headers)
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:500]
            if exc.code in _RETRYABLE_HTTP_CODES and attempt < retries:
                time.sleep(min(15.0, 1.5 * (2 ** attempt)))
                continue
            raise RuntimeError(f"HTTP {exc.code} from {url}: {body}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < retries:
                time.sleep(min(15.0, 1.5 * (2 ** attempt)))
                continue
            reason = getattr(exc, "reason", exc)
            raise RuntimeError(f"Could not reach {url}: {reason}") from exc
    raise RuntimeError(f"Request to {url} exhausted retries")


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

        params_b: float | None = None
        quant: str | None = None
        disk_gb: float | None = None
        server_build_info: str | None = None
        is_or = _is_openrouter_url(self.base_url)
        auth = _auth_headers_for_url(self.base_url)
        if auth or is_or:
            try:
                models_resp = _http_json(f"{self.base_url}/v1/models", timeout=15, extra_headers=auth, retries=2 if is_or else 0)
            except RuntimeError:
                models_resp = {}
        else:
            try:
                models_resp = _http_json(f"{self.base_url}/v1/models", timeout=15)
            except RuntimeError:
                models_resp = {}
        data = models_resp.get("data") or []
        matched: dict[str, Any] | None = None
        for item in data:
            if item.get("id") == model or model in (item.get("aliases") or []):
                matched = item
                break
        if matched is None and len(data) == 1:
            matched = data[0]
        if matched is not None:
            meta = matched.get("meta") or {}
            if meta.get("n_params") is not None:
                params_b = _parse_params_b(meta.get("n_params"))
            size_bytes = meta.get("size")
            if isinstance(size_bytes, (int, float)) and size_bytes > 0:
                disk_gb = round(float(size_bytes) / 1e9, 2)
            if meta.get("ftype"):
                quant = str(meta["ftype"]).strip() or None

        if not is_or:
            try:
                props = _http_json(f"{self.base_url}/props", timeout=10, extra_headers=auth) if auth else _http_json(f"{self.base_url}/props", timeout=10)
                if props.get("build_info"):
                    server_build_info = str(props["build_info"]).strip() or None
                if quant is None and props.get("model_ftype"):
                    quant = str(props["model_ftype"]).strip() or None
                if params_b is None:
                    params_b = _parse_params_b(props.get("model_alias"))
                if params_b is None:
                    params_b = _parse_params_b(props.get("model_path"))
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
            server_build_info=server_build_info,
        )

    def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        seed: int = 1,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        think: bool | None = None,
        response_schema: dict[str, Any] | None = None,
        schema_name: str = "result",
    ) -> ChatResponse:
        t0 = time.perf_counter()
        if self.backend == "ollama":
            ollama_msgs: list[dict[str, Any]] = []
            for m in messages:
                content = m.get("content")
                if isinstance(content, list):
                    texts: list[str] = []
                    imgs: list[str] = []
                    for part in content:
                        if not isinstance(part, dict):
                            raise ValueError(f"Unsupported multimodal message part: {part!r}")
                        ptype = part.get("type")
                        if ptype == "text":
                            texts.append(str(part.get("text") or ""))
                        elif ptype == "image_url":
                            url = str((part.get("image_url") or {}).get("url") or "")
                            if ";base64," not in url:
                                raise ValueError("Ollama backend requires base64 data URI for image_url parts")
                            imgs.append(url.split(";base64,", 1)[1])
                        elif ptype == "input_audio":
                            raise ValueError(
                                "Ollama /api/chat backend does not support input_audio parts; use --backend openai"
                            )
                        else:
                            raise ValueError(f"Unsupported multimodal content part type for Ollama backend: {ptype!r}")
                    msg_out: dict[str, Any] = {"role": m.get("role", "user"), "content": "\n".join(texts)}
                    if imgs:
                        msg_out["images"] = imgs
                    ollama_msgs.append(msg_out)
                else:
                    ollama_msgs.append(m)
            payload: dict[str, Any] = {
                "model": model,
                "messages": ollama_msgs,
                "stream": False,
                "options": {
                    "seed": seed,
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }
            if think is not None:
                payload["think"] = think
            if response_schema is not None:
                payload["format"] = response_schema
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
            )

        is_or = _is_openrouter_url(self.base_url)
        auth = _auth_headers_for_url(self.base_url)
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "seed": seed,
            "max_tokens": max_tokens,
        }
        if think is not None:
            if is_or:
                if think is False:
                    payload["reasoning"] = {"effort": "minimal"}
            else:
                payload["chat_template_kwargs"] = {"enable_thinking": bool(think)}
                if think is False:
                    payload["reasoning_effort"] = "none"
        if response_schema is not None:
            js_spec: dict[str, Any] = {
                "name": schema_name,
                "schema": response_schema,
            }
            if not is_or:
                js_spec["strict"] = True
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": js_spec,
            }
        if auth or is_or:
            raw = _http_json(
                f"{self.base_url}/v1/chat/completions",
                payload,
                timeout=self.timeout,
                extra_headers=auth,
                retries=4 if is_or else 0,
            )
        else:
            raw = _http_json(f"{self.base_url}/v1/chat/completions", payload, timeout=self.timeout)
        wall_ms = (time.perf_counter() - t0) * 1000.0
        choices = raw.get("choices") or []
        if not choices:
            raise RuntimeError(f"Empty choices returned from {self.base_url}/v1/chat/completions")
        msg = choices[0].get("message") or {}
        content_raw = str(msg.get("content") or "")
        reasoning = str(msg.get("reasoning_content") or msg.get("reasoning") or "")
        content, inline_thought = strip_think_tags(content_raw)
        thinking = "\n".join(x for x in (reasoning.strip(), inline_thought) if x)
        usage = raw.get("usage") or {}
        tokens_out = int(usage.get("completion_tokens") or 0)
        tokens_in = int(usage.get("prompt_tokens") or 0)
        timings = raw.get("timings") or {}
        pred_tps = timings.get("predicted_per_second")
        if isinstance(pred_tps, (int, float)) and pred_tps > 0:
            tps = round(float(pred_tps), 1)
        else:
            tps = round(tokens_out / (wall_ms / 1000.0), 1) if wall_ms > 0 and tokens_out > 0 else 0.0
        return ChatResponse(
            content=content,
            thinking=thinking,
            tokens_out=tokens_out,
            tokens_in=tokens_in,
            latency_ms=round(wall_ms, 1),
            tok_per_sec=tps,
        )
