#!/usr/bin/env python3
"""Deterministic two-layer checker for the html-head-audit Project 90 skill.

Layer 1 (`runtime`): case-blind format and shape checks on the candidate output only
(empty, fences, parse, exact 8-key set, value types, and copy/whitespace form).
Layer 2 (`grade`): runs Layer 1, then compares every value against case["expected"] exactly.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEY_ORDER = (
    "title",
    "description",
    "canonical",
    "h1_count",
    "images_missing_alt",
    "has_viewport",
    "og_title",
)
TEXT_KEYS = ("title", "description", "canonical", "og_title")
COUNT_KEYS = ("h1_count", "images_missing_alt")
PLACEHOLDERS = {"null", "none", "n/a", "na", "missing", "absent", "tbd", "unknown"}


def collapse(text: str) -> str:
    return " ".join(text.split())


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output a single raw JSON object."]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY the raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must start with `{` and end with `}` with no prose before or after."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def check_runtime(input_text: str, output: str) -> list[str]:
    """Case-blind: `input_text` is accepted for the runner contract but never inspected."""
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    missing = [key for key in KEY_ORDER if key not in data]
    extra = sorted(set(data.keys()) - set(KEY_ORDER))
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    for key in TEXT_KEYS:
        value = data[key]
        if value is None:
            continue
        if not isinstance(value, str):
            fixes.append(
                f"FIX: `{key}` must be a JSON string or null, got {type(value).__name__}."
            )
            continue
        cleaned = collapse(value)
        if not cleaned:
            fixes.append(
                f"FIX: `{key}` is empty; use JSON null when the value is absent."
            )
            continue
        if cleaned.lower() in PLACEHOLDERS:
            fixes.append(
                f"FIX: `{key}` is a placeholder; copy the real text or use JSON null."
            )
            continue
        if cleaned != value:
            fixes.append(
                f"FIX: `{key}` has leading, trailing, or repeated whitespace; collapse every run "
                "of whitespace to one space and trim the ends."
            )

    for key in COUNT_KEYS:
        value = data[key]
        if type(value) is not int:
            fixes.append(
                f"FIX: `{key}` must be a JSON integer (for example 0, 1, 2), got {value!r}."
            )
        elif value < 0:
            fixes.append(f"FIX: `{key}` cannot be negative.")

    if type(data["has_viewport"]) is not bool:
        fixes.append(
            f"FIX: `has_viewport` must be JSON true or false, got {data['has_viewport']!r}."
        )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    expected = case["expected"]
    for key in KEY_ORDER:
        want = expected[key]
        got = data[key]
        if key in TEXT_KEYS:
            if want is None:
                if got is not None:
                    errors.append(f"FAIL: {key}={got!r} expected null")
            elif not isinstance(got, str) or collapse(got) != want:
                errors.append(f"FAIL: {key}={got!r} expected {want!r}")
        elif type(got) is not type(want) or got != want:
            errors.append(f"FAIL: {key}={got!r} expected {want!r}")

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
