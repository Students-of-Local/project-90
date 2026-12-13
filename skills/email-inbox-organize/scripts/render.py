#!/usr/bin/env python3
"""Deterministic normalizer for the email-inbox-organize card.

The <=3B student only has to copy the ask sentence and copy the due date. This script applies
the mechanical edits a small model fumbles: it drops a leading Please or Kindly and the final
period from action_item, and it rewrites a written or slashed date inside deadline as
YYYY-MM-DD. Every other field is passed through untouched for check.py to grade.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LEADING_ASK_WORD_RE = re.compile(r"^(?:please|kindly)\s+", re.I)
ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
MONTH_DATE_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(\d{1,2}),?\s+(\d{4})\b",
    re.I,
)
DAY_MONTH_RE = re.compile(
    r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|"
    r"November|December)\s+(\d{4})\b",
    re.I,
)
SLASH_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


def normalize_action(value: str) -> str:
    """The ask sentence as an action item: no leading Please or Kindly, no final period."""
    text = LEADING_ASK_WORD_RE.sub("", value.strip())
    text = text.rstrip()
    if text.endswith("."):
        text = text[:-1].rstrip()
    return text


def normalize_date(value: str) -> str:
    """The first date inside the value as YYYY-MM-DD, or the stripped value when none parses."""
    text = value.strip()
    if not text:
        return ""
    match = ISO_DATE_RE.search(text)
    if match:
        return f"{int(match.group(1)):04d}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"
    match = MONTH_DATE_RE.search(text)
    if match:
        month = MONTHS[match.group(1).lower()]
        return f"{int(match.group(3)):04d}-{month:02d}-{int(match.group(2)):02d}"
    match = DAY_MONTH_RE.search(text)
    if match:
        month = MONTHS[match.group(2).lower()]
        return f"{int(match.group(3)):04d}-{month:02d}-{int(match.group(1)):02d}"
    match = SLASH_DATE_RE.search(text)
    if match:
        return f"{int(match.group(3)):04d}-{int(match.group(1)):02d}-{int(match.group(2)):02d}"
    return text


def render_card(raw_text: str) -> tuple[str | None, list[str]]:
    """The normalized JSON card, or (None, FIX lines) when the reply is not a JSON object."""
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the 11 required keys."
        ]
    if "```" in raw:
        return None, ["FIX: Remove markdown fences. Output ONLY the raw JSON object."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, [
            "FIX: Output is not valid JSON. Output one raw JSON object with 11 keys."
        ]
    if not isinstance(data, dict):
        return None, ["FIX: Top level must be a JSON object."]
    if not data:
        return None, [
            "FIX: Output is an empty JSON object. Output one raw JSON object with the 11 "
            "required keys."
        ]
    action = data.get("action_item")
    if isinstance(action, str):
        data["action_item"] = normalize_action(action)
    deadline = data.get("deadline")
    if isinstance(deadline, str):
        data["deadline"] = normalize_date(deadline)
    return json.dumps(data, ensure_ascii=False), []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_card(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
