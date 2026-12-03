"""A decision model for a skill: a small decision model answers a skill's enum and boolean output fields, and its
answers replace the student's values in the reply before the renderer and checker.

Mode hybrid forces this on any skill as a dev experiment; a skill whose manifest names a `decision_model` from
DECISION_MODELS ships with it, and its distilled runs use it. Decision models answer named questions over a state in
one forward pass at POST <base>/v1/systemone. Standard library only.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from typing import Any

DECISION_PATH = "/v1/systemone"
# The decision models a skill may name in its manifest's `decision_model`. Each runs alone before the student on a
# request, so the toaster cap applies to each model by itself; both stay resident, so their disk sizes add up.
DECISION_MODELS: dict[str, dict[str, Any]] = {
    "d1-2B": {"parameter_count_b": 1.92, "disk_size_gb": 1.1, "gguf": "LiquidAI/d1-2B-GGUF:Q4_K_M"},
}
DECISION_URL_ENV = "P90_DECISION_BASE_URL"
INSTRUCTION_LINES = 3  # SKILL.md lines naming a field, added to its question
INSTRUCTION_CLIP = 300
CRITERION_CLIP = 200


def _kind(node: Any) -> str | None:
    """The question type for a field: choice for a string enum of 2 or more values, noul for a boolean, else None."""
    if not isinstance(node, dict):
        return None
    enum = node.get("enum")
    if enum is not None:
        if (isinstance(enum, list) and len(enum) >= 2 and all(isinstance(v, str) for v in enum)
                and node.get("type", "string") == "string"):
            return "choice"
        return None
    if node.get("type") == "boolean":
        return "noul"
    return None


def decision_fields(output_schema: Any) -> dict[str, dict]:
    """The top-level properties of `output_schema` a decision model can answer, in schema order.

    A string enum with at least 2 string values, or a boolean. A field whose description names render.py is skipped:
    the renderer computes it. Nested fields are out of scope.
    """
    if not isinstance(output_schema, dict):
        return {}
    props = output_schema.get("properties")
    if not isinstance(props, dict):
        return {}
    fields: dict[str, dict] = {}
    for name, node in props.items():
        if _kind(node) is None:
            continue
        desc = node.get("description")
        if isinstance(desc, str) and "render.py" in desc.lower():
            continue
        fields[name] = node
    return fields


def _is_example(line: str) -> bool:
    """A stripped line that is empty or looks like a JSON example or a code fence: such lines bias the model."""
    return not line or line.startswith(("{", "[", "```")) or '":' in line


def _naming_lines(skill_md: str, word: str) -> list[str]:
    """The stripped SKILL.md lines that name `word` as a whole word, case-insensitive, minus example lines."""
    pattern = re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)", re.IGNORECASE)
    stripped = (line.strip() for line in skill_md.splitlines())
    return [line for line in stripped if not _is_example(line) and pattern.search(line)]


def build_questions(fields: dict[str, dict], skill_md: str | None) -> dict:
    """One decision question per field, keyed by the field name."""
    questions: dict[str, dict] = {}
    for name, node in fields.items():
        desc = node.get("description")
        instructions = f"{name}: {desc}" if isinstance(desc, str) and desc.strip() else name
        if skill_md:
            lines = [line[:INSTRUCTION_CLIP] for line in _naming_lines(skill_md, name)[:INSTRUCTION_LINES]]
            if lines:
                instructions = "\n".join([instructions, *lines])
        kind = _kind(node)
        if kind == "choice":
            criteria: dict[str, str] = {}
            for value in node["enum"]:
                text = value.replace("_", " ")
                if skill_md:
                    named = _naming_lines(skill_md, value)
                    if named:
                        text = f"{text}: {named[0][:CRITERION_CLIP]}"
                criteria[value] = text
            questions[name] = {"type": "choice", "instructions": instructions, "criteria": criteria}
        elif kind == "noul":
            questions[name] = {"type": "noul", "instructions": instructions}
    return questions


class DecisionError(Exception):
    """The decision backend could not answer: transport error, bad status, bad body or a missing answer."""


class DecisionUnavailable(DecisionError):
    """The decision server is out of reach: no connection, a timeout, a non-200 status or a body that is not JSON.

    A missing or invalid answer from a server that did reply stays a plain DecisionError."""


def _answer_ok(question: dict, answer: Any) -> bool:
    if not isinstance(answer, dict):
        return False
    if question.get("type") == "choice":
        return isinstance(answer.get("choice"), str) and answer["choice"] in question.get("criteria", {})
    value = answer.get("noul")
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0.0 <= value <= 1.0


class DecisionBackend:
    """Client for a decision model server's POST /v1/systemone."""

    def __init__(self, base_url: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._local = threading.local()  # one eval shares a backend across worker threads

    @property
    def last_latency_ms(self) -> float:
        """Wall time of this thread's last request, in milliseconds."""
        return getattr(self._local, "latency_ms", 0.0)

    def decide(self, state: str, questions: dict) -> dict:
        """POST the questions over `state` and return the answers dict, one answer per asked question."""
        url = f"{self.base_url}{DECISION_PATH}"
        data = json.dumps({"state": state, "questions": questions}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status = resp.status
                body = resp.read()
        except urllib.error.HTTPError as exc:
            exc.close()
            raise DecisionUnavailable(f"HTTP {exc.code} from {url}") from exc
        except (urllib.error.URLError, OSError, http.client.HTTPException) as exc:
            raise DecisionUnavailable(f"could not reach {url}: {getattr(exc, 'reason', exc)}") from exc
        finally:
            self._local.latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        if status != 200:
            raise DecisionUnavailable(f"HTTP {status} from {url}")
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise DecisionUnavailable(f"body from {url} is not JSON") from exc
        answers = parsed.get("answers") if isinstance(parsed, dict) else None
        if not isinstance(answers, dict):
            raise DecisionError(f"no answers object from {url}")
        missing = [name for name, question in questions.items() if not _answer_ok(question, answers.get(name))]
        if missing:
            raise DecisionError(f"no usable answer for {', '.join(missing)}")
        return answers


def decision_url() -> str | None:
    """The decision server named by P90_DECISION_BASE_URL, else None."""
    return os.environ.get(DECISION_URL_ENV) or None


def probe(base_url: str | None, timeout: float = 10.0) -> None:
    """Ask the decision server one trivial question; raise DecisionError when it cannot answer."""
    if not base_url:
        raise DecisionUnavailable(f"no decision server: {DECISION_URL_ENV} is unset")
    question = {"ready": {"type": "noul", "instructions": "Is this text non-empty?"}}
    DecisionBackend(base_url, timeout=timeout).decide("ok", question)


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def read_answer(node: dict, answer: Any, threshold: float = 0.5) -> tuple[Any, float] | None:
    """The (value, confidence) a decision answer gives a field, or None when the answer is unusable.

    A choice's value is its label and its confidence the answer's `confidence`, else the chosen label's probability,
    else 0. A noul's value is noul >= threshold and its confidence max(noul, 1 - noul).
    """
    if not isinstance(answer, dict):
        return None
    kind = _kind(node)
    if kind == "choice" and isinstance(answer.get("choice"), str):
        choice = answer["choice"]
        confidence = _number(answer.get("confidence"))
        if confidence is None:
            probabilities = answer.get("probabilities")
            confidence = _number(probabilities.get(choice)) if isinstance(probabilities, dict) else None
        return choice, confidence if confidence is not None else 0.0
    noul = _number(answer.get("noul"))
    if kind == "noul" and noul is not None:
        return noul >= threshold, max(noul, 1.0 - noul)
    return None


def decision_record(fields: dict, answers: dict, threshold: float = 0.5) -> dict[str, dict]:
    """Per field: the decision's chosen value and its confidence, for the trial record."""
    record: dict[str, dict] = {}
    for name, node in fields.items():
        read = read_answer(node, answers.get(name), threshold)
        if read is not None:
            record[name] = {"value": read[0], "confidence": round(read[1], 6)}
    return record


def apply_decisions(reply: str, fields: dict, answers: dict, threshold: float = 0.5,
                    min_confidence: float = 0.0) -> str:
    """Put the decision answers into `reply`, one JSON object; any other reply comes back unchanged.

    An enum field takes the answer's choice, a boolean takes noul >= threshold, but only when the answer's confidence
    is at least `min_confidence`; below it the student's value stays. A field missing from the reply is inserted when
    its answer passes that gate. When no field changes, `reply` comes back byte for byte.
    """
    try:
        obj = json.loads(reply.strip())
    except (ValueError, RecursionError):
        return reply
    if not isinstance(obj, dict):
        return reply
    changed = False
    for name, node in fields.items():
        read = read_answer(node, answers.get(name), threshold)
        if read is not None and read[1] >= min_confidence and (name not in obj or obj[name] != read[0]
                                                               or type(obj[name]) is not type(read[0])):
            obj[name] = read[0]
            changed = True
    return json.dumps(obj, ensure_ascii=False) if changed else reply
