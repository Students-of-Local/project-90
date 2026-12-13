#!/usr/bin/env python3
"""media-triage adapter: turn a raw file request into grounded evidence for the card.

For each file it produces:
  caption    the .txt sidecar text (or an audio transcript from P90_OMNI_AUDIO_URL)
  label      a choice from the request's allowed labels
  confidence the chosen choice's probability, rounded to 2 decimals

Image labels come from Liquid d1-2B at P90_OMNI_BASE_URL + /v1/systemone, which
accepts the image as a data URL and answers a bounded `choice` question. When no
base URL is set the adapter falls back to a deterministic sidecar-cue classifier so
tests and offline runs are hermetic. Audio never gets an invented label without a
transcript: a sidecar or an audio endpoint is required.

This helper lives outside skills/<id>/scripts on purpose: P90 skill scripts may use
only the pure-stdlib allowlist, while this adapter is the one place that needs
Pillow and HTTP. The skill checker never imports it.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".opus", ".aac"}
TEXT_EXTS = {".txt", ".md"}

LABEL_CRITERIA = {
    "receipt": "a store receipt showing items, a total and payment",
    "invoice": "a bill requesting payment with an amount due",
    "screenshot": "a screen capture of a user interface, window or menu",
    "chart": "a graph, plot or chart with axes, bars or a trend line",
    "photo": "a photograph or picture of a real scene",
}
CUES = {
    "receipt": (
        "receipt",
        "sales slip",
        "store bill",
        "till slip",
        "subtotal",
        "paid by card",
    ),
    "invoice": ("invoice", "amount due", "bill to", "payment terms", "balance due"),
    "screenshot": (
        "screenshot",
        "screen capture",
        "screen grab",
        "screen shot",
        "menu bar",
        "status bar",
    ),
    "chart": ("chart", "graph", "plot", "bar chart", "line graph", "axis", "bars"),
    "photo": (
        "photo",
        "photograph",
        "picture",
        "snapshot",
        "landscape",
        "portrait",
        "sky",
    ),
}


class AdapterError(Exception):
    """The adapter cannot produce grounded evidence for a file."""


def _sidecar(file_path: str) -> str | None:
    path = Path(file_path + ".txt")
    try:
        text = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    return text or None


def verify_image(path: Path) -> str:
    """Open `path` with Pillow, check size/mode/non-blank, and return its MIME type."""
    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError as exc:  # pragma: no cover - Pillow is a declared runtime dep
        raise AdapterError("Pillow is required to verify an image") from exc
    try:
        with Image.open(path) as image:
            image.load()
            width, height = image.size
            if width <= 0 or height <= 0:
                raise AdapterError(f"image has zero size: {path}")
            if not image.mode:
                raise AdapterError(f"image has no mode: {path}")
            gray = image.convert("L")
            low, high = gray.getextrema()
            if low == high:
                raise AdapterError(f"image is blank: {path}")
            mime = Image.MIME.get(image.format or "", None)
    except AdapterError:
        raise
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise AdapterError(f"not a readable image: {path} ({exc})") from exc
    guess = mimetypes.guess_type(str(path))[0]
    return mime or guess or "image/png"


def _data_url(path: Path, mime: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _criteria(labels: list[str]) -> dict[str, str]:
    return {label: LABEL_CRITERIA.get(label, f"a {label}") for label in labels}


def ask_choice(
    base_url: str,
    state: str,
    labels: list[str],
    image: Path | None = None,
    timeout: float = 120.0,
) -> tuple[str, float, dict[str, float]]:
    """POST one bounded choice question to /v1/systemone and return (choice, confidence, probabilities)."""
    payload: dict[str, Any] = {
        "state": state,
        "questions": {
            "label": {
                "type": "choice",
                "instructions": "What kind of file is this?",
                "criteria": _criteria(labels),
            }
        },
    }
    if image is not None:
        mime = verify_image(image)
        payload["images"] = [_data_url(image, mime)]
    data = json.dumps(payload).encode("utf-8")
    url = base_url.rstrip("/") + "/v1/systemone"
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except (urllib.error.URLError, OSError) as exc:
        raise AdapterError(
            f"could not reach {url}: {getattr(exc, 'reason', exc)}"
        ) from exc
    try:
        parsed = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise AdapterError(f"bad JSON from {url}") from exc
    answer = (
        parsed.get("answers", {}).get("label") if isinstance(parsed, dict) else None
    )
    if not isinstance(answer, dict):
        raise AdapterError(f"no label answer from {url}")
    probabilities = answer.get("probabilities")
    probabilities = probabilities if isinstance(probabilities, dict) else {}
    choice = answer.get("choice")
    if not isinstance(choice, str) or choice not in labels:
        numeric = {
            k: float(v) for k, v in probabilities.items() if isinstance(v, (int, float))
        }
        choice = (
            max(labels, key=lambda label: numeric.get(label, 0.0)) if numeric else None
        )
        if choice is None:
            raise AdapterError(f"server gave no usable label choice for {labels}")
    confidence = answer.get("confidence")
    if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
        confidence = probabilities.get(choice, 0.0)
    return (
        choice,
        round(float(confidence), 2),
        {
            str(k): round(float(v), 4)
            for k, v in probabilities.items()
            if isinstance(v, (int, float))
        },
    )


def classify_sidecar(
    caption: str, labels: list[str]
) -> tuple[str, float, dict[str, float]]:
    """Deterministic offline classifier: cue strength decides the label and confidence."""
    low = caption.casefold()
    best_label = labels[0]
    best_score = 0
    best_exact = False
    for label in labels:
        score = 0
        exact = False
        for cue in CUES.get(label, (label,)):
            if cue in low:
                score += 5 if cue == label.casefold() else 3
                exact = exact or cue == label.casefold()
        if score > best_score:
            best_label, best_score, best_exact = label, score, exact
    if best_score == 0:
        confidence = 0.40
    elif best_exact:
        confidence = 0.90
    else:
        confidence = 0.70
    probabilities = {label: 0.05 for label in labels}
    probabilities[best_label] = confidence
    return best_label, confidence, probabilities


def transcribe(audio_url: str, path: Path, timeout: float = 120.0) -> str:
    """POST the audio to an OpenAI-compatible /v1/audio/transcriptions endpoint."""
    boundary = "----p90" + uuid.uuid4().hex
    mime = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    body = io.BytesIO()
    body.write(f"--{boundary}\r\n".encode())
    body.write(b'Content-Disposition: form-data; name="file"; filename="audio"\r\n')
    body.write(f"Content-Type: {mime}\r\n\r\n".encode())
    body.write(path.read_bytes())
    body.write(f"\r\n--{boundary}\r\n".encode())
    body.write(b'Content-Disposition: form-data; name="model"\r\n\r\nwhisper-1')
    body.write(f"\r\n--{boundary}--\r\n".encode())
    url = audio_url.rstrip("/") + "/v1/audio/transcriptions"
    request = urllib.request.Request(
        url,
        data=body.getvalue(),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            parsed = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, UnicodeDecodeError, ValueError) as exc:
        raise AdapterError(f"audio transcription failed at {url}: {exc}") from exc
    text = parsed.get("text") if isinstance(parsed, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise AdapterError(f"audio transcription returned no text from {url}")
    return text.strip()


def enrich(
    request: dict[str, Any], base_url: str | None = None, audio_url: str | None = None
) -> dict[str, Any]:
    """Return a copy of `request` with an `evidence` object for every file."""
    if not isinstance(request, dict):
        raise AdapterError("request must be a JSON object")
    files = request.get("files")
    labels = request.get("labels")
    if (
        not isinstance(files, list)
        or not files
        or not all(isinstance(f, str) and f for f in files)
    ):
        raise AdapterError("request.files must be a non-empty list of paths")
    if (
        not isinstance(labels, list)
        or not labels
        or not all(isinstance(v, str) and v for v in labels)
    ):
        raise AdapterError("request.labels must be a non-empty list of strings")

    evidence: dict[str, Any] = {}
    for file_path in files:
        path = Path(file_path)
        if not path.is_file():
            raise AdapterError(f"file not found: {file_path}")
        suffix = path.suffix.lower()
        caption = _sidecar(file_path)

        if suffix in IMAGE_EXTS:
            mime = verify_image(path)
            if caption is None:
                raise AdapterError(f"image needs a caption sidecar: {file_path}.txt")
            state = f"Classify this image. Caption: {caption}"
            if base_url:
                label, confidence, probabilities = ask_choice(
                    base_url, state, labels, image=path
                )
            else:
                label, confidence, probabilities = classify_sidecar(caption, labels)
        elif suffix in AUDIO_EXTS:
            if caption is None:
                if audio_url:
                    caption = transcribe(audio_url, path)
                else:
                    raise AdapterError(
                        f"audio needs a transcript sidecar ({file_path}.txt) or P90_OMNI_AUDIO_URL"
                    )
            state = f"Classify this transcript. Transcript: {caption}"
            if base_url:
                label, confidence, probabilities = ask_choice(base_url, state, labels)
            else:
                label, confidence, probabilities = classify_sidecar(caption, labels)
        elif suffix in TEXT_EXTS:
            caption = caption or path.read_text(encoding="utf-8").strip()
            if not caption:
                raise AdapterError(f"text file is empty: {file_path}")
            if base_url:
                label, confidence, probabilities = ask_choice(
                    base_url, f"Classify this text. Text: {caption}", labels
                )
            else:
                label, confidence, probabilities = classify_sidecar(caption, labels)
        else:
            raise AdapterError(f"unsupported file type: {file_path}")

        evidence[file_path] = {
            "caption": caption,
            "label": label,
            "confidence": round(float(confidence), 2),
            "probabilities": probabilities,
        }

    enriched = dict(request)
    enriched["evidence"] = evidence
    return enriched


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Enrich a media-triage request with grounded evidence"
    )
    parser.add_argument("--request", help="request JSON file; default is stdin")
    parser.add_argument("--out", help="write the enriched JSON here; default is stdout")
    parser.add_argument(
        "--base-url", default=os.environ.get("P90_OMNI_BASE_URL") or None
    )
    parser.add_argument(
        "--audio-url", default=os.environ.get("P90_OMNI_AUDIO_URL") or None
    )
    args = parser.parse_args()

    raw = (
        Path(args.request).read_text(encoding="utf-8")
        if args.request
        else sys.stdin.read()
    )
    request = json.loads(raw)
    enriched = enrich(request, base_url=args.base_url, audio_url=args.audio_url)
    text = json.dumps(enriched, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
