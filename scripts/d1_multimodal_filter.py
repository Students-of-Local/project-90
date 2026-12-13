#!/usr/bin/env python3
"""Live probe and filter CLI for Liquid <= 2B multimodal models.

Two jobs:

1. `probe` proves what a running llama-server actually does with media, instead of trusting
   the model card. It sends a tiny synthetic PNG built in memory to POST /v1/systemone and
   checks that the answer follows the pixels (a red image and a green image must not give the
   same answer), then records what /v1/chat/completions and an audio payload do.

2. `filter` walks a directory of images and audio manifests, asks the local d1-2B decision
   model one typed question set per item, and prints one routing card per item as JSONL.

Endpoints used (all verified against llama.cpp b12977 with d1-2B + mmproj-d1-2B-Q8_0):
  GET  /props              modalities, model path, media marker
  GET  /v1/models          model id, n_params, input modalities
  POST /v1/systemone       {"state", "questions", "images": ["data:image/png;base64,..."]}
  POST /v1/chat/completions (a pure decision model answers 501 here)

Standard library only.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import mimetypes
import os
import struct
import sys
import urllib.error
import urllib.request
import wave
import zlib
from pathlib import Path
from typing import Any, Iterable

DEFAULT_BASE_URL = "http://127.0.0.1:8095"
FALLBACK_BASE_URL = "http://127.0.0.1:8080"
SYSTEMONE_PATH = "/v1/systemone"
CHAT_PATH = "/v1/chat/completions"

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".bmp",
    ".heic",
    ".heif",
    ".tif",
    ".tiff",
    ".avif",
}
AUDIO_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".m4a",
    ".ogg",
    ".flac",
    ".aac",
    ".amr",
    ".opus",
    ".wma",
}
DOCUMENT_EXTENSIONS = {
    ".pdf",
    ".eml",
    ".msg",
    ".csv",
    ".tsv",
    ".xlsx",
    ".xls",
    ".md",
    ".txt",
    ".docx",
    ".json",
}
READABLE_DOCUMENTS = {".txt", ".md", ".csv", ".tsv", ".eml", ".json", ".yaml", ".yml"}

# The 12 routing doc types, matching the d1-audio-image-router skill's output enum.
DOC_TYPES = (
    "voicemail",
    "voice_memo",
    "call_recording",
    "meeting_snippet",
    "receipt_photo",
    "scanned_invoice",
    "chart_screenshot",
    "shipping_label",
    "whiteboard_photo",
    "email",
    "spreadsheet",
    "text_document",
)
DOC_TYPE_HINTS = {
    "voicemail": "a phone voicemail message",
    "voice_memo": "a voice memo or voice note",
    "call_recording": "a recorded phone or sales call",
    "meeting_snippet": "a clip from a meeting or standup",
    "receipt_photo": "a photo of a paper receipt",
    "scanned_invoice": "a scanned or photographed invoice",
    "chart_screenshot": "a screenshot of a chart, graph, or dashboard",
    "shipping_label": "a shipping, packing, or mailing label",
    "whiteboard_photo": "a photo of a whiteboard",
    "email": "an email message",
    "spreadsheet": "a spreadsheet or CSV export",
    "text_document": "a text note, memo, or letter",
}
HEAD_BY_TYPE = {
    "voicemail": "LFM3-Omni-2B",
    "voice_memo": "LFM3-Omni-2B",
    "call_recording": "LFM3-Omni-2B",
    "meeting_snippet": "LFM3-Omni-2B",
    "receipt_photo": "LFM3-VL-2B",
    "scanned_invoice": "LFM3-VL-2B",
    "chart_screenshot": "LFM3-VL-2B",
    "shipping_label": "LFM3-VL-2B",
    "whiteboard_photo": "LFM3-VL-2B",
}
PRIORITY_CRITERIA = {
    "urgent": "urgent, asap, overdue, past due, final notice, escalate, due today, expires today, "
    "immediately, emergency, or p1",
    "normal": "ordinary work that is not urgent and not low priority",
    "low": "low priority, fyi, newsletter, digest, promo, marketing, telemetry, or no rush",
}
COLOR_CRITERIA = {"red": "red", "green": "green", "blue": "blue", "white": "white"}


# ---------------------------------------------------------------------------
# In-memory media
# ---------------------------------------------------------------------------


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def png_bytes(rgb: tuple[int, int, int], width: int = 64, height: int = 64) -> bytes:
    """A valid solid-colour 24-bit PNG, built in memory with zlib and struct only."""
    if not (0 <= rgb[0] <= 255 and 0 <= rgb[1] <= 255 and 0 <= rgb[2] <= 255):
        raise ValueError("rgb components must be 0..255")
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    row = b"\x00" + bytes(rgb) * width
    raw = row * height
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw, 9))
        + _png_chunk(b"IEND", b"")
    )


def wav_bytes(
    frequency: float = 440.0, seconds: float = 0.25, rate: int = 8000
) -> bytes:
    """A small mono 16-bit PCM WAV tone, built in memory."""
    frames = int(rate * seconds)
    amplitude = 12000
    buf = io.BytesIO()
    with wave.open(buf, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        samples = bytearray()
        for index in range(frames):
            phase = (index * frequency / rate) % 1.0
            value = int(amplitude if phase < 0.5 else -amplitude)
            samples += struct.pack("<h", value)
        handle.writeframes(bytes(samples))
    return buf.getvalue()


def data_uri(media_type: str, payload: bytes) -> str:
    """A data URL, which is the only image/audio form /v1/systemone accepts."""
    return f"data:{media_type};base64," + base64.b64encode(payload).decode("ascii")


def media_type_for(path: Path) -> str | None:
    suffix = path.suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        if suffix in {".jpg", ".jpeg"}:
            return "image/jpeg"
        if suffix == ".heic" or suffix == ".heif":
            return "image/heic"
        return f"image/{suffix.lstrip('.')}"
    if suffix in AUDIO_EXTENSIONS:
        if suffix in {".m4a", ".aac"}:
            return "audio/mp4" if suffix == ".m4a" else "audio/aac"
        return f"audio/{suffix.lstrip('.')}"
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed


# ---------------------------------------------------------------------------
# HTTP client
# ---------------------------------------------------------------------------


class D1Error(Exception):
    """The local model server could not be reached or returned an unusable reply."""


class HttpJsonClient:
    """Minimal JSON client; tests inject a fake with the same two methods."""

    def __init__(
        self, base_url: str = DEFAULT_BASE_URL, timeout: float = 120.0
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(
        self, method: str, path: str, payload: dict | None = None
    ) -> tuple[int, Any]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                status, body = response.status, response.read()
        except urllib.error.HTTPError as exc:
            status, body = exc.code, exc.read()
        except (urllib.error.URLError, OSError) as exc:
            raise D1Error(f"could not reach {self.base_url}{path}: {exc}") from exc
        try:
            return status, json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return status, {"_raw": body.decode("utf-8", "replace")[:800]}

    def get(self, path: str) -> tuple[int, Any]:
        return self._request("GET", path)

    def post(self, path: str, payload: dict) -> tuple[int, Any]:
        return self._request("POST", path, payload)


def http_error_message(body: Any) -> str:
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error)
        if isinstance(error, str):
            return error
        if "_raw" in body:
            return str(body["_raw"])[:300]
    return str(body)[:300]


# ---------------------------------------------------------------------------
# Answer reading
# ---------------------------------------------------------------------------


def choice_answer(response: Any, name: str) -> tuple[str, float] | None:
    """The (choice, confidence) of one answer in a systemone response body."""
    answers = response.get("answers") if isinstance(response, dict) else None
    answer = answers.get(name) if isinstance(answers, dict) else None
    if not isinstance(answer, dict) or not isinstance(answer.get("choice"), str):
        return None
    confidence = answer.get("confidence")
    if not isinstance(confidence, (int, float)):
        probabilities = answer.get("probabilities")
        value = (
            probabilities.get(answer["choice"])
            if isinstance(probabilities, dict)
            else None
        )
        confidence = value if isinstance(value, (int, float)) else 0.0
    return answer["choice"], round(float(confidence), 6)


def noul_answer(response: Any, name: str) -> float | None:
    """The noul probability of one answer in a systemone response body."""
    answers = response.get("answers") if isinstance(response, dict) else None
    answer = answers.get(name) if isinstance(answers, dict) else None
    if not isinstance(answer, dict):
        return None
    value = answer.get("noul")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(float(value), 6)
    return None


def input_tokens(response: Any) -> int | None:
    usage = response.get("usage") if isinstance(response, dict) else None
    value = usage.get("input_tokens") if isinstance(usage, dict) else None
    return value if isinstance(value, int) else None


# ---------------------------------------------------------------------------
# Model identity and gate
# ---------------------------------------------------------------------------


def model_info(client: HttpJsonClient | Any) -> dict[str, Any]:
    """Read model id, parameter count, and declared input modalities from /v1/models and /props."""
    info: dict[str, Any] = {
        "model": None,
        "model_path": None,
        "params_b": None,
        "input_modalities": [],
        "declared_vision": None,
        "declared_audio": None,
        "liquid": None,
        "build_info": None,
    }
    try:
        status, body = client.get("/v1/models")
    except D1Error:
        status, body = 0, None
    if status == 200 and isinstance(body, dict):
        entries = body.get("data") or body.get("models") or []
        if isinstance(entries, list) and entries and isinstance(entries[0], dict):
            entry = entries[0]
            info["model"] = entry.get("id")
            meta = entry.get("meta")
            if isinstance(meta, dict) and isinstance(meta.get("n_params"), int):
                info["params_b"] = round(meta["n_params"] / 1e9, 2)
            architecture = entry.get("architecture")
            if isinstance(architecture, dict):
                info["input_modalities"] = architecture.get("input_modalities") or []
    try:
        status, props = client.get("/props")
    except D1Error:
        status, props = 0, None
    if status == 200 and isinstance(props, dict):
        info["model_path"] = props.get("model_path")
        info["build_info"] = props.get("build_info")
        modalities = props.get("modalities")
        if isinstance(modalities, dict):
            info["declared_vision"] = modalities.get("vision")
            info["declared_audio"] = modalities.get("audio")
    identity = ((info["model"] or "") + " " + (info["model_path"] or "")).casefold()
    info["liquid"] = any(
        name in identity for name in ("liquid", "d1-2b", "lfm3", "lfm2")
    )
    return info


def toaster_gate(
    info: dict[str, Any], max_params_b: float = 2.0, require_liquid: bool = True
) -> tuple[bool, list[str]]:
    """Whether the served model meets the <= N B and Liquid-family contract."""
    problems: list[str] = []
    params = info.get("params_b")
    if params is None:
        problems.append("parameter count unknown (no n_params in /v1/models)")
    elif params > max_params_b:
        problems.append(f"{params}B exceeds the {max_params_b}B ceiling")
    if require_liquid and info.get("liquid") is False:
        problems.append("served model is not a Liquid d1/LFM family model")
    return (not problems), problems


# ---------------------------------------------------------------------------
# Capability probe
# ---------------------------------------------------------------------------


def _question_set(query: str | None) -> dict[str, Any]:
    questions: dict[str, Any] = {
        "doc_type": {
            "type": "choice",
            "instructions": "What kind of item is this?",
            "criteria": DOC_TYPE_HINTS,
        },
        "priority": {
            "type": "choice",
            "instructions": "How urgent is this item?",
            "criteria": PRIORITY_CRITERIA,
        },
    }
    if query:
        questions["matches_filter"] = {
            "type": "noul",
            "instructions": f"Does this item match the search filter {query!r}?",
        }
    return questions


def probe(client: HttpJsonClient | Any, base_url: str | None = None) -> dict[str, Any]:
    """Measure what the live server does with text, an image, and an audio payload."""
    info = model_info(client)
    result: dict[str, Any] = {
        "base_url": base_url or getattr(client, "base_url", DEFAULT_BASE_URL),
        "reachable": info.get("model") is not None
        or info.get("model_path") is not None,
        "model": info,
        "vision": {
            "declared": info.get("declared_vision"),
            "payload": "unknown",
            "grounded": None,
            "red": None,
            "green": None,
            "text_only_input_tokens": None,
            "image_input_tokens": None,
            "raw_base64_status": None,
            "raw_base64_message": None,
        },
        "audio": {
            "declared": info.get("declared_audio"),
            "systemone_audios_status": None,
            "systemone_audios_ignored": None,
            "chat_input_audio_status": None,
            "chat_input_audio_message": None,
            "supported": None,
        },
        "chat_completions": {
            "text_status": None,
            "image_status": None,
            "generation_supported": None,
            "message": None,
        },
        "verdict": "unreachable",
    }
    if not result["reachable"]:
        return result

    color_question = {
        "dominant_color": {
            "type": "choice",
            "instructions": "What is the dominant color of the image?",
            "criteria": COLOR_CRITERIA,
        }
    }
    text_status, text_body = client.post(
        SYSTEMONE_PATH,
        {"state": "The loading dock door is open.", "questions": color_question},
    )
    if text_status == 200:
        result["vision"]["text_only_input_tokens"] = input_tokens(text_body)

    outcomes: dict[str, tuple[str, float] | None] = {}
    for name, rgb in (("red", (220, 20, 20)), ("green", (20, 200, 40))):
        uri = data_uri("image/png", png_bytes(rgb))
        status, body = client.post(
            SYSTEMONE_PATH,
            {
                "state": "Look at the image.",
                "images": [uri],
                "questions": color_question,
            },
        )
        if status != 200:
            result["vision"][name] = {
                "status": status,
                "message": http_error_message(body),
            }
            outcomes[name] = None
            continue
        answer = choice_answer(body, "dominant_color")
        outcomes[name] = answer
        result["vision"][name] = {
            "status": status,
            "answer": answer[0] if answer else None,
            "confidence": answer[1] if answer else None,
            "input_tokens": input_tokens(body),
        }
        tokens = input_tokens(body)
        if tokens is not None:
            result["vision"]["image_input_tokens"] = tokens

    answered = [value for value in outcomes.values() if value is not None]
    if len(answered) == 2:
        result["vision"]["payload"] = "accepted"
        correct = (
            outcomes["red"][0] == "red"
            and outcomes["green"][0] == "green"
            and outcomes["red"][1] >= 0.5
            and outcomes["green"][1] >= 0.5
        )
        result["vision"]["grounded"] = bool(correct)
    elif outcomes["red"] is None or outcomes["green"] is None:
        result["vision"]["payload"] = "rejected"

    raw_uri = png_bytes((220, 20, 20))
    status, body = client.post(
        SYSTEMONE_PATH,
        {
            "state": "Look at the image.",
            "images": [base64.b64encode(raw_uri).decode("ascii")],
            "questions": color_question,
        },
    )
    result["vision"]["raw_base64_status"] = status
    if status != 200:
        result["vision"]["raw_base64_message"] = http_error_message(body)

    audio_uri = data_uri("audio/wav", wav_bytes())
    audio_question = {
        "has_speech": {"type": "noul", "instructions": "Does this contain speech?"}
    }
    audio_state = "Listen to the recording."
    base_status, base_body = client.post(
        SYSTEMONE_PATH, {"state": audio_state, "questions": audio_question}
    )
    base_tokens = input_tokens(base_body) if base_status == 200 else None
    status, body = client.post(
        SYSTEMONE_PATH,
        {
            "state": audio_state,
            "audios": [audio_uri],
            "questions": audio_question,
        },
    )
    result["audio"]["systemone_audios_status"] = status
    if status == 200:
        tokens = input_tokens(body)
        result["audio"]["systemone_audios_ignored"] = (
            tokens is not None and base_tokens is not None and tokens == base_tokens
        )
    result["audio"]["supported"] = bool(
        info.get("declared_audio")
        and status == 200
        and not result["audio"]["systemone_audios_ignored"]
    )

    status, body = client.post(
        CHAT_PATH,
        {
            "model": "local",
            "max_tokens": 16,
            "temperature": 0,
            "messages": [{"role": "user", "content": "Reply with one word."}],
        },
    )
    result["chat_completions"]["text_status"] = status
    if status == 200:
        result["chat_completions"]["generation_supported"] = True
    elif status in {400, 404, 405, 422, 501}:
        result["chat_completions"]["generation_supported"] = False
        result["chat_completions"]["message"] = http_error_message(body)

    status, body = client.post(
        CHAT_PATH,
        {
            "model": "local",
            "max_tokens": 16,
            "temperature": 0,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "What color is this image?"},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": data_uri("image/png", png_bytes((220, 20, 20)))
                            },
                        },
                    ],
                }
            ],
        },
    )
    result["chat_completions"]["image_status"] = status

    status, body = client.post(
        CHAT_PATH,
        {
            "model": "local",
            "max_tokens": 16,
            "temperature": 0,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Does this recording contain speech?"},
                        {
                            "type": "input_audio",
                            "input_audio": {
                                "data": base64.b64encode(wav_bytes()).decode("ascii"),
                                "format": "wav",
                            },
                        },
                    ],
                }
            ],
        },
    )
    result["audio"]["chat_input_audio_status"] = status
    if status != 200:
        result["audio"]["chat_input_audio_message"] = http_error_message(body)

    if result["vision"]["grounded"]:
        result["verdict"] = "vision-live"
    elif result["vision"]["payload"] == "accepted":
        result["verdict"] = "vision-unverified"
    else:
        result["verdict"] = "no-vision"
    return result


def format_probe(report: dict[str, Any]) -> str:
    vision = report["vision"]
    audio = report["audio"]
    chat = report["chat_completions"]
    model = report["model"]
    lines = [
        f"endpoint: {report['base_url']}  reachable: {report['reachable']}",
        f"model: {model.get('model')}  params_b: {model.get('params_b')}  liquid: {model.get('liquid')}",
        f"declared modalities: vision={vision['declared']} audio={audio['declared']}",
        f"systemone image payload: {vision['payload']}  grounded: {vision['grounded']}",
    ]
    for name in ("red", "green"):
        item = vision.get(name)
        if isinstance(item, dict):
            lines.append(
                f"  {name} image -> {item.get('answer')} (confidence {item.get('confidence')}) "
                f"status {item.get('status')}"
            )
    lines.append(
        f"  input tokens: text {vision['text_only_input_tokens']} vs image {vision['image_input_tokens']}"
    )
    lines.append(
        f"  raw base64 (no data URL) status: {vision['raw_base64_status']} "
        f"{vision['raw_base64_message'] or ''}".rstrip()
    )
    lines.append(
        f"systemone audio (audios key): status {audio['systemone_audios_status']} "
        f"ignored: {audio['systemone_audios_ignored']}  supported: {audio['supported']}"
    )
    lines.append(
        f"chat completions: text {chat['text_status']} image {chat['image_status']} "
        f"generation_supported {chat['generation_supported']}"
    )
    if chat.get("message"):
        lines.append(f"  chat message: {chat['message']}")
    if audio.get("chat_input_audio_message"):
        lines.append(f"  chat audio message: {audio['chat_input_audio_message']}")
    lines.append(f"verdict: {report['verdict']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Directory filtering
# ---------------------------------------------------------------------------


def modality_for(path: Path) -> str | None:
    suffix = path.suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        return "image"
    if suffix in AUDIO_EXTENSIONS:
        return "audio"
    if suffix in DOCUMENT_EXTENSIONS:
        return "document"
    return None


def load_manifest(path: Path | None) -> dict[str, dict[str, str]]:
    """Read a JSON or JSONL manifest keyed by path, basename, or id."""
    if path is None:
        return {}
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".jsonl":
        entries = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and "items" in parsed:
            entries = parsed["items"]
        elif isinstance(parsed, dict):
            entries = []
            for key, value in parsed.items():
                if isinstance(value, dict):
                    entries.append({"path": key, **value})
        else:
            entries = parsed
    manifest: dict[str, dict[str, str]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        keys = [entry.get("id"), entry.get("path"), entry.get("file")]
        record = {
            name: str(entry[name])
            for name in ("source", "tags", "text")
            if entry.get(name)
        }
        for key in keys:
            if key:
                manifest[str(key)] = record
                manifest[Path(str(key)).name] = record
    return manifest


def collect_items(
    directory: Path,
    manifest: dict[str, dict[str, str]],
    limit: int | None = None,
    exclude: Iterable[Path] = (),
) -> list[dict[str, Any]]:
    """Every supported file under `directory`, with its manifest evidence attached."""
    items: list[dict[str, Any]] = []
    skipped = {path.resolve() for path in exclude}
    for root, dirs, files in os.walk(directory):
        dirs[:] = sorted(name for name in dirs if not name.startswith("."))
        for name in sorted(files):
            if name.startswith("."):
                continue
            path = Path(root) / name
            if path.resolve() in skipped:
                continue
            modality = modality_for(path)
            if modality is None:
                continue
            relative = str(path.relative_to(directory))
            record = manifest.get(relative) or manifest.get(name) or {}
            items.append(
                {
                    "path": str(path),
                    "relative": relative,
                    "name": name,
                    "modality": modality,
                    "source": record.get("source", ""),
                    "tags": record.get("tags", ""),
                    "text": record.get("text", ""),
                }
            )
            if limit is not None and len(items) >= limit:
                return items
    return items


def route_item(
    client: HttpJsonClient | Any,
    item: dict[str, Any],
    query: str | None,
    timeout: float = 120.0,
) -> dict[str, Any]:
    """One routing card for one item, decided by the local model."""
    card: dict[str, Any] = {
        "path": item["path"],
        "relative": item.get("relative"),
        "modality": item["modality"],
        "head": None,
        "doc_type": None,
        "matches_filter": None,
        "priority": None,
        "confidence": None,
        "reason": "",
        "decision_source": None,
        "error": None,
    }
    state = (item.get("text") or "").strip()
    images: list[str] = []
    if item["modality"] == "image":
        media_type = media_type_for(Path(item["path"]))
        if media_type and media_type in {
            "image/png",
            "image/jpeg",
            "image/webp",
            "image/gif",
        }:
            images = [data_uri(media_type, Path(item["path"]).read_bytes())]
            card["decision_source"] = "image"
        else:
            card["decision_source"] = "manifest"
    elif item["modality"] == "audio":
        if not state:
            card["error"] = (
                "audio item needs a transcript in the manifest; d1-2B has no audio encoder"
            )
            return card
        card["decision_source"] = "transcript"
    else:
        if not state and Path(item["path"]).suffix.lower() in READABLE_DOCUMENTS:
            state = (
                Path(item["path"])
                .read_bytes()[:4000]
                .decode("utf-8", "replace")
                .strip()
            )
        card["decision_source"] = "text"

    evidence = state or item.get("source") or item["name"]
    prompt = (
        f"Item file: {item['name']}. Source: {item.get('source') or 'unknown'}."
        + (f" Transcript or text: {state}" if state else "")
    )
    questions = _question_set(query)
    payload: dict[str, Any] = {"state": prompt, "questions": questions}
    if images:
        payload["images"] = images
    status, body = client.post(SYSTEMONE_PATH, payload)
    if status != 200:
        card["error"] = f"HTTP {status}: {http_error_message(body)}"
        return card

    doc_type = choice_answer(body, "doc_type")
    priority = choice_answer(body, "priority")
    if doc_type:
        card["doc_type"] = doc_type[0]
    if priority:
        card["priority"] = priority[0]
        card["confidence"] = priority[1]
    if query and "matches_filter" in questions:
        probability = noul_answer(body, "matches_filter")
        if probability is not None:
            card["matches_filter"] = probability >= 0.5
            card["confidence"] = round(max(probability, 1.0 - probability), 6)
    if card["matches_filter"]:
        card["reason"] = query
    else:
        card["reason"] = evidence[:120]
    if card["doc_type"]:
        card["head"] = HEAD_BY_TYPE.get(
            card["doc_type"],
            "d1-2B" if not state else "LFM3-1.7B",
        )
    return card


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _cmd_probe(args: argparse.Namespace) -> int:
    client = HttpJsonClient(args.base_url, timeout=args.timeout)
    try:
        report = probe(client, args.base_url)
    except D1Error as exc:
        print(f"probe failed: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_probe(report))
    return 0 if report["reachable"] else 2


def _cmd_filter(args: argparse.Namespace) -> int:
    directory = Path(args.directory)
    if not directory.is_dir():
        print(f"not a directory: {directory}", file=sys.stderr)
        return 2
    client = HttpJsonClient(args.base_url, timeout=args.timeout)
    try:
        info = model_info(client)
    except D1Error as exc:
        print(f"filter failed: {exc}", file=sys.stderr)
        return 2
    ok, problems = toaster_gate(
        info, args.max_params_b, require_liquid=not args.allow_other_model
    )
    if not ok and not args.allow_other_model:
        print("REFUSING TO FILTER: " + "; ".join(problems), file=sys.stderr)
        return 3
    manifest_path = Path(args.manifest) if args.manifest else None
    manifest = load_manifest(manifest_path)
    items = collect_items(
        directory, manifest, limit=args.limit, exclude=([manifest_path] if manifest_path else [])
    )
    if not items:
        print(
            f"no supported images, audio, or documents under {directory}",
            file=sys.stderr,
        )
        return 2

    cards: list[dict[str, Any]] = []
    for item in items:
        card = route_item(client, item, args.query, timeout=args.timeout)
        card["model"] = info.get("model")
        card["params_b"] = info.get("params_b")
        cards.append(card)
        if not args.quiet:
            status = (
                "ERR"
                if card["error"]
                else ("match" if card["matches_filter"] else "skip")
            )
            print(
                f"[{status}] {card['relative'] if 'relative' in card else card['path']} "
                f"{card['doc_type'] or '-'} {card['priority'] or '-'}",
                file=sys.stderr,
            )

    payload = (
        json.dumps(cards, indent=2)
        if args.json
        else "\n".join(json.dumps(card, ensure_ascii=False) for card in cards)
    )
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
        print(f"wrote {len(cards)} cards to {args.out}", file=sys.stderr)
    else:
        print(payload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Probe and use a live Liquid <=2B multimodal decision model."
    )
    parser.add_argument(
        "--base-url", default=os.environ.get("D1_BASE_URL", DEFAULT_BASE_URL)
    )
    parser.add_argument("--timeout", type=float, default=120.0)
    sub = parser.add_subparsers(dest="command", required=True)

    probe_parser = sub.add_parser(
        "probe", help="Prove image/audio payload support on the live server"
    )
    probe_parser.add_argument(
        "--json", action="store_true", help="Print the full report as JSON"
    )
    probe_parser.set_defaults(func=_cmd_probe)

    filter_parser = sub.add_parser(
        "filter", help="Route a directory of items against a filter"
    )
    filter_parser.add_argument("directory")
    filter_parser.add_argument(
        "--query", default=None, help="Search filter, such as invoice or tag:ap"
    )
    filter_parser.add_argument(
        "--manifest", default=None, help="JSON/JSONL with source, tags, text per item"
    )
    filter_parser.add_argument("--limit", type=int, default=None)
    filter_parser.add_argument(
        "--out", default=None, help="Write JSONL cards here instead of stdout"
    )
    filter_parser.add_argument(
        "--json", action="store_true", help="Print one JSON array"
    )
    filter_parser.add_argument(
        "--quiet", action="store_true", help="Suppress the per-item progress line"
    )
    filter_parser.add_argument("--max-params-b", type=float, default=2.0)
    filter_parser.add_argument(
        "--allow-other-model",
        action="store_true",
        help="Skip the Liquid <=2B gate (testing only)",
    )
    filter_parser.set_defaults(func=_cmd_filter)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
