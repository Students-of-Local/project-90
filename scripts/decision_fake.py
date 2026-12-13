#!/usr/bin/env python3
"""A deterministic stand-in for the Liquid d1-2B decision server (POST /v1/systemone).

Use it when the real decision model is not running:

    python3 scripts/decision_fake.py --port 8096
    P90_DECISION_BASE_URL=http://127.0.0.1:8096 PYTHONPATH=src python3 -m p90 eval intent-router ...

It answers the decision.py contract: a JSON body {"state": ..., "questions": {...}} in, and
{"answers": {...}} out, one choice or noul answer per asked question. The routing answers are a
plain keyword card over the request, so this exercises the renderer and checker pipeline without
pretending to be the model. It never reads eval files or expected answers.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

CUES: dict[str, tuple[str, ...]] = {
    "chart-builder": ("chart", "plot", "graph", "dashboard"),
    "spreadsheet-builder": ("spreadsheet", "workbook", "xlsx", "excel"),
    "csv-table-normalize": ("csv", "comma-separated", "table"),
    "invoice-extract": ("invoice", "receipt", "bill", "expense"),
    "json-repair-validate": ("json", "malformed", "broken", "config"),
    "datetime-normalize": ("date", "time", "timestamp", "timezone"),
    "shipping-tracking-extract": (
        "tracking",
        "carrier",
        "shipment",
        "shipping",
        "delivery",
    ),
    "branch-name-gen": ("branch", "slug", "ticket"),
    "conventional-commit": ("commit", "diff"),
    "ssh-config-entry": ("ssh", "host block"),
}
STOP_TOKENS = {
    "and",
    "the",
    "for",
    "with",
    "into",
    "from",
    "this",
    "that",
    "clean",
    "when",
    "one",
}
SPLIT_RE = re.compile(r"[/,;()\s]+")


def _fragments(when: str) -> list[str]:
    return [
        part
        for part in SPLIT_RE.split(when.lower())
        if len(part) >= 3 and part not in STOP_TOKENS
    ]


def _request_and_choices(state: str) -> tuple[str, list[dict[str, str]]]:
    """REQUEST text and CHOICES entries when the state is the router's JSON input."""
    try:
        payload = json.loads(state)
    except ValueError:
        return state, []
    if not isinstance(payload, dict):
        return state, []
    request = payload.get("REQUEST")
    choices = payload.get("CHOICES")
    clean: list[dict[str, str]] = []
    if isinstance(choices, list):
        for entry in choices:
            if isinstance(entry, dict) and isinstance(entry.get("skill"), str):
                clean.append(
                    {"skill": entry["skill"], "when": str(entry.get("when", ""))}
                )
    return (request if isinstance(request, str) else state), clean


def _first_hit(text: str, cues: list[str]) -> int | None:
    hits = [text.find(cue) for cue in cues if cue and cue in text]
    return min(hits) if hits else None


def _matched(choices: list[dict[str, str]], text: str) -> list[str]:
    matched: list[str] = []
    for entry in choices:
        skill = entry["skill"]
        cues = list(CUES.get(skill, ())) + _fragments(entry.get("when", "")) + [skill]
        if _first_hit(text, [cue.lower() for cue in cues]) is not None:
            matched.append(skill)
    return matched


def _primary(choices: list[dict[str, str]], text: str) -> str | None:
    """The matched skill whose cue appears earliest in the request; ties keep CHOICES order."""
    best: tuple[int, int, str] | None = None
    for index, entry in enumerate(choices):
        skill = entry["skill"]
        cues = list(CUES.get(skill, ())) + _fragments(entry.get("when", "")) + [skill]
        hit = _first_hit(text, [cue.lower() for cue in cues])
        if hit is None:
            continue
        candidate = (hit, index, skill)
        if best is None or candidate[:2] < best[:2]:
            best = candidate
    if best is not None:
        return best[2]
    return choices[0]["skill"] if choices else None


def answer(state: str, questions: dict[str, Any]) -> dict[str, Any]:
    """One answer per asked question, the same shape decision.py reads back."""
    request, choices = _request_and_choices(state)
    text = request.lower()
    matched = _matched(choices, text)
    primary = _primary(choices, text)
    answers: dict[str, Any] = {}
    for name, question in questions.items():
        kind = question.get("type") if isinstance(question, dict) else None
        if kind == "choice":
            criteria = (
                question.get("criteria")
                if isinstance(question.get("criteria"), dict)
                else {}
            )
            labels = list(criteria)
            choice = None
            if primary is not None:
                if primary in labels:
                    choice = primary
                else:
                    for label in labels:
                        if label.lower().replace("_", "-") == primary.lower().replace(
                            "_", "-"
                        ):
                            choice = label
                            break
            if choice is None:
                offered = [
                    label
                    for label in labels
                    if label in {entry["skill"] for entry in choices}
                ]
                choice = offered[0] if offered else (labels[0] if labels else "")
            probability = 0.92 if choice == primary else 0.6
            answers[name] = {
                "type": "choice",
                "choice": choice,
                "probabilities": {
                    label: (
                        probability
                        if label == choice
                        else (1.0 - probability) / max(1, len(labels) - 1)
                    )
                    for label in labels
                },
                "confidence": probability,
            }
        elif kind == "noul":
            multi = len(matched) >= 2
            answers[name] = {"type": "noul", "noul": 0.93 if multi else 0.07}
        else:
            answers[name] = {"type": "noul", "noul": 0.99}
    return answers


class FakeDecisionServer(ThreadingHTTPServer):
    """A local /v1/systemone server that answers from the keyword card."""

    def __init__(self, port: int = 0, host: str = "127.0.0.1") -> None:
        super().__init__((host, port), Handler)
        self.requests: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class Handler(BaseHTTPRequestHandler):
    server: FakeDecisionServer

    def log_message(self, *_args: Any) -> None:
        pass

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length))
        except ValueError:
            self._send(400, b'{"error": "bad json"}')
            return
        if self.path != "/v1/systemone" or not isinstance(body, dict):
            self._send(404, b'{"error": "not found"}')
            return
        state = body.get("state", "")
        questions = body.get("questions", {})
        if not isinstance(state, str) or not isinstance(questions, dict):
            self._send(400, b'{"error": "bad request"}')
            return
        with self.server._lock:
            self.server.requests.append({"path": self.path, "body": body})
        payload = json.dumps(
            {
                "model": "intent-router-fake",
                "answers": answer(state, questions),
                "usage": {"input_tokens": len(state.split())},
            },
            ensure_ascii=False,
        ).encode()
        self._send(200, payload)

    def _send(self, status: int, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fake Liquid d1-2B /v1/systemone server."
    )
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("P90_DECISION_FAKE", "8096"))
    )
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = FakeDecisionServer(args.port, args.host)
    print(f"fake decision server listening on {server.url}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
