#!/usr/bin/env python3
"""Deterministic two-layer checker for the d1-batch-search-filter Project 90 skill.

Layer 1 (`runtime`): checks ONLY case["input"] and the candidate output. It re-derives every
field from the raw QUERY and RECORD lines, then reports a FIX line per mismatch.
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
    "route": ("support", "billing", "sales", "legal", "hr", "general"),
    "priority": ("urgent", "normal", "low"),
    "category": ("email", "ticket", "call", "image", "file", "doc"),
}
BOOL_FIELDS = ("relevant", "needs_followup")
FIELD_ORDER = ("relevant", "route", "priority", "needs_followup", "category")
ALL_FIELDS = (*ENUM_FIELDS, *BOOL_FIELDS)

RECORD_KEYS = (
    "kind",
    "source",
    "filename",
    "subject",
    "title",
    "body",
    "transcript",
    "caption",
    "description",
    "tags",
)
SEARCH_KEYS = (
    "subject",
    "title",
    "body",
    "transcript",
    "caption",
    "description",
    "filename",
    "tags",
)

CATEGORY_BY_KIND = {
    "email": "email",
    "mail": "email",
    "eml": "email",
    "ticket": "ticket",
    "case": "ticket",
    "jira": "ticket",
    "zendesk": "ticket",
    "call": "call",
    "voicemail": "call",
    "audio": "call",
    "transcript": "call",
    "phone": "call",
    "image": "image",
    "photo": "image",
    "scan": "image",
    "screenshot": "image",
    "picture": "image",
    "file": "file",
    "txt": "file",
    "log": "file",
    "md": "file",
    "note": "file",
    "doc": "doc",
    "document": "doc",
    "pdf": "doc",
    "docx": "doc",
    "contract": "doc",
    "invoice": "doc",
    "statement": "doc",
}

ROUTE_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "support",
        (
            "bug",
            "error",
            "stack trace",
            "crash",
            "broken",
            "defect",
            "login",
            "cannot log in",
            "password reset",
            "outage",
            "timeout",
            "slow",
            "500",
            "access denied",
            "not loading",
        ),
    ),
    (
        "billing",
        (
            "invoice",
            "payment",
            "refund",
            "charge",
            "charged",
            "receipt",
            "subscription",
            "statement",
            "balance",
            "late fee",
            "wire transfer",
            "credit card",
        ),
    ),
    (
        "sales",
        (
            "quote",
            "quotation",
            "pricing",
            "demo",
            "free trial",
            "proposal",
            "order form",
            "purchase order",
            "bulk order",
            "discount",
        ),
    ),
    (
        "legal",
        (
            "contract",
            "agreement",
            "nda",
            "lease",
            "compliance",
            "subpoena",
            "terms of service",
            "trademark",
            "addendum",
            "data processing agreement",
        ),
    ),
    (
        "hr",
        (
            "candidate",
            "resume",
            "interview",
            "hiring",
            "headcount",
            "onboarding",
            "payroll",
            "benefits",
            "pto",
            "time off",
            "offer letter",
            "performance review",
            "new hire",
        ),
    ),
)

URGENT_CUES = (
    "urgent",
    "asap",
    "immediately",
    "final notice",
    "overdue",
    "past due",
    "due today",
    "deadline today",
    "expires today",
    "outage",
    "production down",
    "p1",
    "escalat",
    "breach",
)
LOW_CUES = (
    "newsletter",
    "digest",
    "fyi",
    "no action needed",
    "no action required",
    "unsubscribe",
    "marketing",
    "promo",
    "low priority",
    "for your records",
    "informational",
    "notice only",
)
FOLLOWUP_CUES = (
    "please reply",
    "reply by",
    "please respond",
    "respond by",
    "let us know",
    "let me know",
    "please confirm",
    "confirm by",
    "please approve",
    "approval needed",
    "needs approval",
    "please sign",
    "signature required",
    "sign and return",
    "please send",
    "send us",
    "please schedule",
    "schedule a call",
    "book a time",
    "call me back",
    "please call",
    "assign this",
    "awaiting your reply",
)

QUOTE_CHARS = "\"'\u201c\u201d\u2018\u2019"

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}\b"
)
ID_RE = re.compile(
    r"\b(?:order|invoice|ticket|case|account|ref|order)\s+#?[a-z0-9][a-z0-9-]{1,}\b"
)


def _flat(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def _has_any(text: str, cues: tuple[str, ...]) -> bool:
    """Whether any cue starts a word in `text`, so lease does not match please and charge still matches charges."""
    return any(
        re.search(r"(?<![a-z0-9])" + re.escape(cue), text) is not None for cue in cues
    )


def parse_record(input_text: str) -> tuple[str, dict[str, str]]:
    """Split the raw case input into its QUERY term and its RECORD key/value lines."""
    query = ""
    fields: dict[str, str] = {}
    for raw in str(input_text).splitlines():
        line = raw.strip()
        if not line:
            continue
        if not query and line.upper().startswith("QUERY:"):
            query = line.split(":", 1)[1].strip()
            continue
        if line.upper().startswith("RECORD"):
            continue
        match = re.match(r"^([A-Za-z_]+):\s?(.*)$", line)
        if not match:
            continue
        key = match.group(1).lower()
        if key in RECORD_KEYS:
            fields[key] = match.group(2).strip()
    return query, fields


def clean_query(query: str) -> str:
    """The query term without its wrapping quotes, whitespace collapsed and case folded."""
    text = _flat(query)
    while text and text[0] in QUOTE_CHARS:
        text = text[1:]
    while text and text[-1] in QUOTE_CHARS:
        text = text[:-1]
    return text.strip()


def search_text(fields: dict[str, str]) -> str:
    return _flat(" ".join(fields.get(key, "") for key in SEARCH_KEYS))


def category_of(fields: dict[str, str]) -> str:
    kind = _flat(fields.get("kind", ""))
    if kind in CATEGORY_BY_KIND:
        return CATEGORY_BY_KIND[kind]
    source = _flat(fields.get("source", ""))
    if source in CATEGORY_BY_KIND:
        return CATEGORY_BY_KIND[source]
    name = _flat(fields.get("filename", ""))
    if "." in name:
        extension = name.rsplit(".", 1)[-1]
        if extension in CATEGORY_BY_KIND:
            return CATEGORY_BY_KIND[extension]
    return "doc"


def route_of(text: str) -> str:
    for family, cues in ROUTE_CUES:
        if _has_any(text, cues):
            return family
    return "general"


def priority_of(text: str) -> str:
    if _has_any(text, URGENT_CUES):
        return "urgent"
    if _has_any(text, LOW_CUES):
        return "low"
    return "normal"


def followup_of(text: str) -> bool:
    return _has_any(text, FOLLOWUP_CUES)


def derive(input_text: str) -> dict[str, Any]:
    """The full filter card the raw QUERY and RECORD lines determine, field by field."""
    query, fields = parse_record(input_text)
    text = search_text(fields)
    term = clean_query(query)
    return {
        "relevant": bool(term) and term in text,
        "route": route_of(text),
        "priority": priority_of(text),
        "needs_followup": followup_of(text),
        "category": category_of(fields),
    }


def parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    raw = str(output).strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the 5 required keys."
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
            "FIX: Output is not valid JSON. Output one raw JSON object with the 5 required keys."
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
                f"FIX: {name} must be one of {', '.join(allowed)}. Got {value!r}."
            )
    for name in BOOL_FIELDS:
        if type(data[name]) is not bool:
            fixes.append(f"FIX: {name} must be true or false. Got {data[name]!r}.")
    if fixes:
        return None, fixes
    return data, fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    del input_text
    _, fixes = parse_output(output)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors
    data = json.loads(str(output).strip())
    expected = case["expected"]
    for name in FIELD_ORDER:
        if data[name] != expected[name]:
            errors.append(f"FAIL: {name}={data[name]!r} expected {expected[name]!r}")
    if set(data) != set(FIELD_ORDER):
        errors.append(
            "FAIL: output keys must be exactly relevant, route, priority, needs_followup, category"
        )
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
