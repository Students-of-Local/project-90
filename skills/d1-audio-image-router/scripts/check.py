#!/usr/bin/env python3
"""Deterministic two-layer checker for the d1-audio-image-router Project 90 skill.

Layer 1 (`runtime`): checks ONLY the shape of the candidate card. It checks the JSON
envelope, the seven required keys, the enum allowlists, the boolean and string types, and that
`reason` appears verbatim in the input. It never compares against the expected card, so its
FIX lines name the rule that failed, never the answer.
Layer 2 (`grade`):   runs Layer 1 plus an exact comparison against the hidden expected card.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ENUM_FIELDS = {
    "modality": ("audio", "image", "document"),
    "head": ("LFM3-Omni-2B", "LFM3-VL-2B", "d1-2B", "LFM3-1.7B"),
    "doc_type": (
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
    ),
    "extract_skill": (
        "voicemail-triage-json",
        "voice-memo-actions",
        "voice-crm-call-log",
        "meeting-clip-decisions",
        "receipt-photo-extract",
        "invoice-extract",
        "chart-screenshot-csv",
        "shipping-tracking-extract",
        "whiteboard-to-mermaid",
        "text-field-extract",
        "csv-table-normalize",
        "none",
    ),
    "priority": ("urgent", "normal", "low"),
}
BOOL_FIELDS = ("matches_filter",)
STRING_FIELDS = ("reason",)
ALL_FIELDS = (
    "modality",
    "head",
    "doc_type",
    "matches_filter",
    "extract_skill",
    "priority",
    "reason",
)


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
            "FIX: Output must start with an opening brace and end with a closing brace, with no prose."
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
                f"FIX: {name} must be one of {', '.join(allowed)}. Got {value!r}."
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
    """Validate the card's shape and reason grounding only; never name the expected answer."""
    data, fixes = _parse_output(output)
    if data is None:
        return fixes
    if data["reason"] and data["reason"] not in input_text:
        fixes.append(
            "FIX: reason must appear character for character in the input, with no paraphrase or case change."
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
