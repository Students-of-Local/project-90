#!/usr/bin/env python3
"""Deterministic two-layer checker for the omni-filter-triage Project 90 skill.

Layer 1 (`runtime`): checks ONLY case["input"] and the candidate output. It re-derives every
field from the raw QUERY and ITEM record, then reports a FIX line per mismatch.
Layer 2 (`grade`):   runs Layer 1 plus an exact comparison against the hidden expected card.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ENUM_FIELDS = {
    "modality_route": ("audio", "image", "document", "table", "skip"),
    "priority": ("urgent", "normal", "low"),
    "action": ("keep", "archive", "escalate", "extract"),
}
BOOL_FIELDS = ("needs_ocr", "contains_pii", "matches_query")
STRING_FIELDS = ("match_reason",)
ALL_FIELDS = (*ENUM_FIELDS, *BOOL_FIELDS, *STRING_FIELDS)

RECORD_KEYS = {
    "id",
    "type",
    "from",
    "to",
    "tags",
    "title",
    "body",
    "transcript",
    "description",
    "filename",
    "source",
    "subject",
    "duration",
    "flags",
}

SKIP_TYPES = {"spam", "duplicate", "telemetry", "corrupt", "malware", "system"}
AUDIO_TYPES = {
    "audio",
    "mp3",
    "wav",
    "m4a",
    "voicemail",
    "call",
    "podcast",
    "transcript",
}
IMAGE_TYPES = {"image", "jpg", "jpeg", "png", "heic", "photo", "scan", "screenshot"}
TABLE_TYPES = {"csv", "xlsx", "tsv", "sheet", "spreadsheet"}

URGENT_MARKERS = (
    "urgent",
    "asap",
    "overdue",
    "past due",
    "final notice",
    "escalate",
    "deadline today",
    "due today",
    "expires today",
)
LOW_MARKERS = (
    "low priority",
    "low-priority",
    "fyi",
    "newsletter",
    "digest",
    "promo",
    "marketing",
    "telemetry",
)
OCR_MARKERS = (
    "scanned",
    "scan",
    "handwritten",
    "no text layer",
    "image-only",
    "photo of",
    "fax",
)
PII_MARKERS = ("ssn", "passport", "date of birth", "dob", "card ending")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}\b"
)
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
ADDRESS_RE = re.compile(
    r"\b\d{1,6}\s+[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3}\s+"
    r"(?:street|st|avenue|ave|road|rd|lane|ln|drive|dr|boulevard|blvd|court|ct|way|place|pl)\b",
    re.IGNORECASE,
)


def _word(text: str, token: str) -> bool:
    return (
        re.search(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", text)
        is not None
    )


def _has_any(text: str, markers: tuple[str, ...]) -> bool:
    return any(marker in text for marker in markers)


def parse_record(input_text: str) -> tuple[str, dict[str, str]]:
    """Split the raw case input into its QUERY string and its ITEM key/value lines."""
    query = ""
    fields: dict[str, str] = {}
    for raw in input_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if not query and upper.startswith("QUERY:"):
            query = line.split(":", 1)[1].strip()
            continue
        if upper in {"ITEM:", "ITEM"}:
            continue
        match = re.match(r"^([A-Za-z_]+):\s?(.*)$", line)
        if not match:
            continue
        key = match.group(1).lower()
        if key in RECORD_KEYS:
            fields[key] = match.group(2).strip()
    return query, fields


def parse_query(query: str) -> tuple[str, str]:
    """Return (kind, term): kind is 'tag' or 'phrase'; term is the literal search term."""
    text = query.strip()
    if text.lower().startswith("tag:"):
        return "tag", text[4:].strip()
    if (
        len(text) >= 2
        and text[0] in "\"'\u201c\u2018"
        and text[-1] in "\"'\u201d\u2019"
    ):
        return "phrase", text[1:-1]
    return "phrase", text


def _route(fields: dict[str, str]) -> str:
    item_type = fields.get("type", "").strip().lower()
    if not item_type:
        name = fields.get("filename", "").strip().lower()
        item_type = name.rsplit(".", 1)[-1] if "." in name else ""
    if item_type in SKIP_TYPES:
        return "skip"
    if item_type in AUDIO_TYPES:
        return "audio"
    if item_type in IMAGE_TYPES:
        return "image"
    if item_type in TABLE_TYPES:
        return "table"
    return "document"


def _search_text(fields: dict[str, str]) -> str:
    keys = ("title", "body", "transcript", "description", "tags", "filename", "subject")
    return " ".join(fields.get(key, "") for key in keys).casefold()


def _matches(query: str, fields: dict[str, str]) -> tuple[bool, str]:
    kind, term = parse_query(query)
    if not term:
        return False, ""
    if kind == "tag":
        tags = [
            tag.strip().lower()
            for tag in fields.get("tags", "").split(",")
            if tag.strip()
        ]
        return (term.lower() in tags), term
    return (term.casefold() in _search_text(fields)), term


def _priority(fields: dict[str, str], route: str) -> str:
    text = " ".join(fields.values()).casefold()
    if _has_any(text, URGENT_MARKERS):
        return "urgent"
    if route == "skip" or _has_any(text, LOW_MARKERS):
        return "low"
    return "normal"


def _needs_ocr(fields: dict[str, str], route: str) -> bool:
    if route == "skip":
        return False
    if route == "image":
        return True
    return _has_any(" ".join(fields.values()).casefold(), OCR_MARKERS)


def _contains_pii(fields: dict[str, str]) -> bool:
    text = " ".join(fields.values())
    if (
        EMAIL_RE.search(text)
        or PHONE_RE.search(text)
        or SSN_RE.search(text)
        or ADDRESS_RE.search(text)
    ):
        return True
    lowered = text.casefold()
    if _word(lowered, "ssn") or _word(lowered, "dob"):
        return True
    return _has_any(lowered, ("passport", "date of birth", "card ending"))


def _action(matches: bool, route: str, priority: str, needs_ocr: bool) -> str:
    if route == "skip":
        return "archive"
    if not matches:
        return "archive"
    if priority == "urgent":
        return "escalate"
    if needs_ocr or route in {"audio", "table"}:
        return "extract"
    return "keep"


def derive(input_text: str) -> dict[str, Any]:
    """The full triage card the raw input lines determine, field by field."""
    query, fields = parse_record(input_text)
    route = _route(fields)
    matches, reason = _matches(query, fields)
    priority = _priority(fields, route)
    needs_ocr = _needs_ocr(fields, route)
    return {
        "modality_route": route,
        "priority": priority,
        "action": _action(matches, route, priority, needs_ocr),
        "needs_ocr": needs_ocr,
        "contains_pii": _contains_pii(fields),
        "matches_query": matches,
        "match_reason": reason if matches else "",
    }


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the 7 required keys."
        ]
    if "```" in raw:
        return None, ["FIX: Remove markdown fences. Output ONLY the raw JSON object."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must start with { and end with } with no prose before or after."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, [
            "FIX: Output is not valid JSON. Output one raw JSON object with the 7 required keys."
        ]
    if not isinstance(data, dict):
        return None, ["FIX: Top level must be a JSON object."]

    missing = [name for name in ALL_FIELDS if name not in data]
    extra = [name for name in data if name not in ALL_FIELDS]
    if missing:
        fixes.append("FIX: Missing required keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unexpected keys: " + ", ".join(sorted(extra)) + ".")
    if missing or extra:
        return None, fixes

    for name, allowed in ENUM_FIELDS.items():
        value = data[name]
        if not isinstance(value, str) or value not in allowed:
            fixes.append(
                f"FIX: {name} is {value!r}, which is not an exact enum value. "
                "Use the lowercase enum value SKILL.md writes for this field."
            )
    for name in BOOL_FIELDS:
        if type(data[name]) is not bool:
            fixes.append(f"FIX: {name} must be true or false. Got {data[name]!r}.")
    for name in STRING_FIELDS:
        if not isinstance(data[name], str):
            fixes.append(f"FIX: {name} must be a string. Got {data[name]!r}.")
    if fixes:
        return None, fixes
    return data, fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_output(output)
    if data is None:
        return fixes

    expected = derive(input_text)
    route = data["modality_route"]
    if route != expected["modality_route"]:
        fixes.append(
            f"FIX: modality_route is {route!r}, which the type line does not support. "
            "Re-apply Rule 1 to the type line."
        )
    if data["matches_query"] != expected["matches_query"]:
        fixes.append(
            f"FIX: matches_query is {data['matches_query']!r}, which does not follow Rule 2. "
            "Re-apply Rule 2 to the QUERY line and the record."
        )
    if data["match_reason"] != expected["match_reason"]:
        fixes.append(
            f"FIX: match_reason is {data['match_reason']!r}, which is not the QUERY term copied "
            'unchanged. Copy the search term from the QUERY line exactly, or use "" when '
            "matches_query is false."
        )
    if data["priority"] != expected["priority"]:
        fixes.append(
            f"FIX: priority is {data['priority']!r}, which the record text and flags do not support. "
            "Re-apply Rule 4 in order."
        )
    if data["needs_ocr"] != expected["needs_ocr"]:
        fixes.append(
            f"FIX: needs_ocr is {data['needs_ocr']!r}, which the route and record text do not support. "
            "Re-apply Rule 5."
        )
    if data["contains_pii"] != expected["contains_pii"]:
        fixes.append(
            f"FIX: contains_pii is {data['contains_pii']!r}, which the record text does not support. "
            "Re-apply Rule 6."
        )
    if data["action"] != expected["action"]:
        fixes.append(
            f"FIX: action is {data['action']!r}, which does not follow Rule 7 for this card. "
            "Re-apply Rule 7 in order, first hit wins."
        )
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    expected = case["expected"]
    for name in ALL_FIELDS:
        if data[name] != expected[name]:
            errors.append(f"FAIL: {name}={data[name]!r} expected {expected[name]!r}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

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
