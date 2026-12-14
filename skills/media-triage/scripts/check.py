#!/usr/bin/env python3
"""Deterministic two-layer checker for the media-triage Project 90 skill.

Layer 1 (`runtime`) reads only the request/evidence card in case["input"] and the
candidate output. It enforces one raw JSON object, the exact item shape, one item
per file in order, labels drawn from the allowed list and matching the adapter's
evidence, confidences in 0..1 and matching the evidence, a reason copied from the
caption, and a match flag the deterministic intent/confidence/amount rule agrees
with.

Layer 2 (`grade`) runs Layer 1, then compares the card with the hidden expected
card: files and labels exactly, confidences within 1e-6, reasons after case and
whitespace normalization, booleans by identity, and the count.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

CARD_KEYS = {"items", "count"}
ITEM_KEYS = {"file", "label", "confidence", "reason", "match"}
STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "but",
    "if",
    "then",
    "than",
    "so",
    "of",
    "to",
    "in",
    "on",
    "at",
    "by",
    "for",
    "from",
    "with",
    "without",
    "into",
    "onto",
    "over",
    "under",
    "above",
    "below",
    "up",
    "down",
    "out",
    "off",
    "about",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "am",
    "do",
    "does",
    "did",
    "has",
    "have",
    "had",
    "will",
    "would",
    "can",
    "could",
    "should",
    "may",
    "might",
    "must",
    "this",
    "that",
    "these",
    "those",
    "it",
    "its",
    "as",
    "shows",
    "show",
    "showing",
    "contains",
    "contain",
    "containing",
    "indicates",
    "indicate",
    "indicated",
    "includes",
    "include",
    "included",
    "depicts",
    "depict",
    "depicted",
    "has",
    "here",
    "there",
    "which",
    "who",
    "what",
    "file",
    "image",
    "picture",
    "photo",
    "audio",
    "transcript",
}
SYNONYMS = {
    "receipt": ("receipt", "receipts", "sales slip", "store bill", "till slip"),
    "invoice": ("invoice", "invoices", "bill for payment", "amount due"),
    "screenshot": (
        "screenshot",
        "screenshots",
        "screen capture",
        "screen grab",
        "screen shot",
    ),
    "chart": ("chart", "charts", "graph", "graphs", "plot", "plots"),
    "photo": ("photo", "photos", "photograph", "photographs", "picture", "pictures"),
}
AMOUNT_RE = re.compile(
    r"\b(over|above|more than|greater than|at least|under|below|less than|up to)\s*\$?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
TOTAL_RE = re.compile(
    r"\b(?:total|amount|due|subtotal|paid)\b[^0-9$]{0,24}\$?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
DOLLAR_RE = re.compile(r"\$\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)")
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.$][0-9]+)*")


def _reject_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON constant {token!r} is not allowed")


def _parse_json(text: str) -> tuple[Any | None, str | None]:
    raw = text.strip()
    if not raw:
        return None, "empty"
    if "```" in raw:
        return None, "fence"
    try:
        return json.loads(raw, parse_constant=_reject_constant), None
    except (json.JSONDecodeError, ValueError):
        return None, "invalid"


def _load_request(input_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    obj, err = _parse_json(str(input_text))
    if err is not None or not isinstance(obj, dict):
        return None, [
            "FIX: case input is not a JSON object; the request must be valid JSON."
        ]
    files = obj.get("files")
    labels = obj.get("labels")
    intent = obj.get("intent")
    min_conf = obj.get("min_confidence")
    if not isinstance(files, list) or not all(isinstance(f, str) and f for f in files):
        return None, ["FIX: input.files must be a non-empty list of file path strings."]
    if (
        not isinstance(labels, list)
        or not labels
        or not all(isinstance(v, str) and v for v in labels)
    ):
        return None, ["FIX: input.labels must be a non-empty list of label strings."]
    if not isinstance(intent, str):
        return None, ["FIX: input.intent must be a string."]
    if (
        isinstance(min_conf, bool)
        or not isinstance(min_conf, (int, float))
        or not math.isfinite(float(min_conf))
    ):
        return None, ["FIX: input.min_confidence must be a number between 0 and 1."]
    if not 0.0 <= float(min_conf) <= 1.0:
        return None, ["FIX: input.min_confidence must be between 0 and 1."]
    return obj, []


def _parse_card(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    obj, err = _parse_json(output)
    if err == "fence":
        return None, ["FIX: Remove the code fence. Output ONLY the raw JSON object."]
    if err == "empty":
        return None, [
            "FIX: Output is empty. Output one raw JSON object with items and count."
        ]
    if err == "invalid":
        return None, [
            "FIX: Invalid JSON. Output strictly valid JSON with double-quoted keys and strings."
        ]
    if not isinstance(obj, dict):
        return None, [
            "FIX: Top-level JSON value must be an object with items and count."
        ]
    missing = sorted(CARD_KEYS - set(obj))
    extra = sorted(set(obj) - CARD_KEYS)
    if missing:
        return None, [f"FIX: Missing top-level keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected top-level keys: {', '.join(extra)}."]
    return obj, []


def _norm(text: str) -> str:
    lowered = str(text).casefold()
    cleaned = re.sub(r"[^a-z0-9$.]+", " ", lowered)
    return " ".join(cleaned.split())


def _tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(_norm(text)))


def _requested_labels(intent: str, labels: list[str]) -> set[str]:
    asked: set[str] = set()
    low = intent.casefold()
    for label in labels:
        terms = SYNONYMS.get(label, (label,))
        for term in terms:
            pattern = r"(?<!\w)" + re.escape(term.casefold()) + r"(?!\w)"
            if re.search(pattern, low):
                asked.add(label)
                break
    return asked if asked else set(labels)


def _intent_amount(intent: str) -> tuple[str, float] | None:
    match = AMOUNT_RE.search(intent)
    if match is None:
        return None
    word = match.group(1).lower()
    value = float(match.group(2))
    if word in {"over", "above", "more than", "greater than"}:
        return "over", value
    if word == "at least":
        return "at least", value
    if word == "up to":
        return "up to", value
    return "under", value


def _caption_amount(caption: str) -> float | None:
    for pattern in (TOTAL_RE, DOLLAR_RE):
        match = pattern.search(caption)
        if match is not None:
            try:
                return float(match.group(1).replace(",", ""))
            except ValueError:
                continue
    return None


def _amount_ok(intent: str, label: str, caption: str) -> bool:
    rule = _intent_amount(intent)
    if rule is None:
        return True
    if label not in {"receipt", "invoice"}:
        return True
    amount = _caption_amount(caption)
    if amount is None:
        return False
    op, limit = rule
    if op == "over":
        return amount > limit
    if op == "at least":
        return amount >= limit
    if op == "up to":
        return amount <= limit
    return amount < limit


def _match_for(
    intent: str,
    labels: list[str],
    label: str,
    confidence: float,
    min_confidence: float,
    caption: str,
) -> bool:
    if label not in _requested_labels(intent, labels):
        return False
    if confidence < min_confidence:
        return False
    return _amount_ok(intent, label, caption)


def _evidence_for(
    request: dict[str, Any], file: str
) -> tuple[dict[str, Any] | None, str | None]:
    evidence = request.get("evidence")
    if isinstance(evidence, dict):
        node = evidence.get(file)
        if isinstance(node, dict):
            return node, None
    sidecar = Path(str(file) + ".txt")
    try:
        caption = sidecar.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None, "none"
    if not caption:
        return None, "none"
    return {"caption": caption}, None


def check_runtime(input_text: str, output: str) -> list[str]:
    request, fixes = _load_request(input_text)
    if request is None:
        return fixes
    card, fixes = _parse_card(output)
    if card is None:
        return fixes

    files = request["files"]
    labels = request["labels"]
    intent = request["intent"]
    min_conf = float(request["min_confidence"])
    items = card.get("items")
    count = card.get("count")
    if not isinstance(items, list):
        return ["FIX: `items` must be a JSON array."]
    if isinstance(count, bool) or not isinstance(count, int):
        return ["FIX: `count` must be a JSON integer."]
    if count != len(files):
        fixes.append("FIX: `count` must equal the number of files.")
    if len(items) != len(files):
        fixes.append(
            "FIX: `items` must have exactly one item per file, in request order."
        )
        return fixes

    for index, item in enumerate(items):
        file = files[index]
        prefix = f"items[{index}]"
        if not isinstance(item, dict):
            fixes.append(f"FIX: {prefix} must be a JSON object.")
            continue
        missing = sorted(ITEM_KEYS - set(item))
        extra = sorted(set(item) - ITEM_KEYS)
        if missing:
            fixes.append(f"FIX: {prefix} is missing keys: {', '.join(missing)}.")
        if extra:
            fixes.append(f"FIX: {prefix} has unexpected keys: {', '.join(extra)}.")
        if missing or extra:
            continue

        if not isinstance(item["file"], str) or item["file"] != file:
            fixes.append(
                f"FIX: {prefix} file must copy the matching request file and items must stay in order."
            )
            continue
        evidence, why = _evidence_for(request, file)
        if evidence is None:
            fixes.append(
                f"FIX: {prefix} has no caption/evidence. Run scripts/omni.py to enrich the request."
            )
            continue
        caption = str(evidence.get("caption") or "")
        if not caption.strip():
            fixes.append(f"FIX: {prefix} evidence caption is empty.")
            continue

        label = item["label"]
        if not isinstance(label, str):
            fixes.append(f"FIX: {prefix} label must be a string.")
            continue
        if label not in labels:
            fixes.append(f"FIX: {prefix} label must be one of the allowed labels.")
            continue
        evidence_label = evidence.get("label")
        if isinstance(evidence_label, str) and label != evidence_label:
            fixes.append(f"FIX: {prefix} label must copy the evidence label.")
            continue

        confidence = item["confidence"]
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(float(confidence))
        ):
            fixes.append(f"FIX: {prefix} confidence must be a finite JSON number.")
            continue
        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            fixes.append(f"FIX: {prefix} confidence must be between 0 and 1.")
            continue
        evidence_confidence = evidence.get("confidence")
        if isinstance(evidence_confidence, (int, float)) and not isinstance(
            evidence_confidence, bool
        ):
            if abs(confidence - float(evidence_confidence)) > 1e-6:
                fixes.append(
                    f"FIX: {prefix} confidence must copy the evidence confidence."
                )
                continue

        reason = item["reason"]
        if not isinstance(reason, str) or not reason.strip():
            fixes.append(f"FIX: {prefix} reason must be a non-empty string.")
            continue
        if _norm(reason) != _norm(caption):
            fixes.append(f"FIX: {prefix} reason must copy the caption verbatim.")
            continue
        invented = sorted(_tokens(reason) - _tokens(caption) - STOPWORDS)
        if invented:
            fixes.append(
                f"FIX: {prefix} reason uses words that are not in the caption."
            )
            continue

        match = item["match"]
        if not isinstance(match, bool):
            fixes.append(f"FIX: {prefix} match must be true or false with no quotes.")
            continue
        expected_match = _match_for(
            intent, labels, label, confidence, min_conf, caption
        )
        if match is not expected_match:
            fixes.append(
                f"FIX: {prefix} match is wrong. match is true only when the intent asks for the item label, "
                "confidence is at least min_confidence, and any amount filter passes."
            )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    request, _ = _load_request(str(case["input"]))
    card, _ = _parse_card(output)
    if request is None or card is None:
        return ["FAIL: output or input is not a JSON object."]
    expected = case["expected"]
    if not isinstance(expected, dict):
        return ["FAIL: the case expected value must be a JSON object."]

    exp_items = expected.get("items")
    got_items = card.get("items")
    if not isinstance(exp_items, list) or not isinstance(got_items, list):
        return ["FAIL: expected and output must both contain an items array."]
    if len(got_items) != len(exp_items):
        errors.append(
            f"FAIL: items length {len(got_items)}, expected {len(exp_items)}."
        )
    if card.get("count") != expected.get("count"):
        errors.append(
            f"FAIL: count = {card.get('count')!r}, expected {expected.get('count')!r}."
        )

    for index in range(min(len(got_items), len(exp_items))):
        got = got_items[index]
        exp = exp_items[index]
        if not isinstance(got, dict) or not isinstance(exp, dict):
            errors.append(f"FAIL: items[{index}] is not a JSON object.")
            continue
        if got.get("file") != exp.get("file"):
            errors.append(
                f"FAIL: items[{index}].file = {got.get('file')!r}, expected {exp.get('file')!r}."
            )
        if got.get("label") != exp.get("label"):
            errors.append(
                f"FAIL: items[{index}].label = {got.get('label')!r}, expected {exp.get('label')!r}."
            )
        got_conf = got.get("confidence")
        exp_conf = exp.get("confidence")
        if isinstance(got_conf, bool) or not isinstance(got_conf, (int, float)):
            errors.append(f"FAIL: items[{index}].confidence is not a number.")
        elif abs(float(got_conf) - float(exp_conf)) > 1e-6:
            errors.append(
                f"FAIL: items[{index}].confidence = {got_conf!r}, expected {exp_conf!r}."
            )
        if _norm(str(got.get("reason", ""))) != _norm(str(exp.get("reason", ""))):
            errors.append(
                f"FAIL: items[{index}].reason = {got.get('reason')!r}, expected {exp.get('reason')!r}."
            )
        if got.get("match") is not exp.get("match"):
            errors.append(
                f"FAIL: items[{index}].match = {got.get('match')!r}, expected {exp.get('match')!r}."
            )
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
