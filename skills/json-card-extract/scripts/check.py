#!/usr/bin/env python3
"""Deterministic two-layer checker for the json-card-extract Project 90 skill.

Layer 1 (`runtime`): reads only the FIELDS/TEXT card in case["input"] and the candidate
output. It enforces one raw JSON object, the exact declared key set, the declared types,
and literal grounding of every string and number in TEXT.
Layer 2 (`grade`): runs Layer 1, then compares each value against the hidden expected
record: strings exactly after whitespace collapse and quote peeling, numbers within
1e-6, booleans by identity, with no missing or extra keys.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

TYPE_ALIASES = {
    "string": "string",
    "str": "string",
    "text": "string",
    "number": "number",
    "num": "number",
    "float": "number",
    "decimal": "number",
    "boolean": "boolean",
    "bool": "boolean",
}
QUOTE_CHARS = "\"'`\u2018\u2019\u201c\u201d"
NUMERAL_RE = re.compile(
    r"(?<![\d.])-?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d.])"
)
FIELDS_RE = re.compile(r"\bFIELDS\s*:", re.IGNORECASE)
TEXT_RE = re.compile(r"\bTEXT\s*:", re.IGNORECASE)


def _collapse(text: str) -> str:
    """Collapse every run of whitespace (including newlines) to one space."""
    return " ".join(str(text).split())


def _normalize_string(value: str) -> str:
    """Collapse internal whitespace and peel quotes wrapping the whole value."""
    text = _collapse(value)
    for _ in range(2):
        if len(text) >= 2 and text[0] in QUOTE_CHARS and text[-1] in QUOTE_CHARS:
            text = text[1:-1].strip()
        else:
            break
    return text


def _split_card(input_text: str) -> tuple[dict[str, str] | None, str]:
    """Return (fields, text) from a `FIELDS: {...}` / `TEXT:` card, or (None, input)."""
    raw = str(input_text)
    marker = FIELDS_RE.search(raw)
    if marker is None:
        return None, raw
    rest = raw[marker.end() :]
    start = rest.find("{")
    if start < 0:
        return None, raw
    try:
        fields, end = json.JSONDecoder().raw_decode(rest, start)
    except (json.JSONDecodeError, ValueError):
        return None, raw
    if not isinstance(fields, dict) or not fields:
        return None, raw
    tail = rest[end:]
    text_marker = TEXT_RE.search(tail)
    if text_marker is None:
        return None, raw
    return fields, tail[text_marker.end() :]


def _reject_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON constant {token!r} is not allowed")


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with every declared field."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove the code fence. Output ONLY the raw JSON object, starting with `{` and ending with `}`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must start with `{` and end with `}` with no prose, label, or note around it."
        ]
    try:
        data = json.loads(raw, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError) as exc:
        return None, [
            f"FIX: Invalid JSON ({exc}). Output strictly valid JSON with double-quoted keys and strings."
        ]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    for key, val in data.items():
        if isinstance(val, float) and not math.isfinite(val):
            return None, [
                f"FIX: `{key}` is not a finite number. Copy the printed numeric value."
            ]
    return data, fixes


def _numeral_values(text: str) -> set[Decimal]:
    values: set[Decimal] = set()
    for match in NUMERAL_RE.finditer(text):
        token = match.group(0).replace(",", "")
        try:
            values.add(Decimal(token))
        except InvalidOperation:
            continue
    return values


def _number_decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def check_runtime(input_text: str, output: str) -> list[str]:
    """Case-blind runtime: format only, so every case sees the same FIX lines for the same bad output."""
    if not output.strip():
        return ["FIX: Output is empty."]
    if "```" in output:
        return ["FIX: Remove markdown code fences; output only the JSON object."]
    data, fixes = _parse_output(output)
    if data is None:
        return fixes
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    if not data:
        return ["FIX: Output has no fields; include every FIELDS key."]
    fields, _text = _split_card(input_text)
    if fields is not None:
        if set(data) - set(fields):
            return ["FIX: Output has keys that FIELDS does not declare."]
        if set(fields) - set(data):
            return ["FIX: Output is missing one or more FIELDS keys."]
        for value in data.values():
            if not isinstance(value, (str, bool, int, float)):
                return ["FIX: Every value must be a string, number, or boolean."]
    return []


def _check_card(input_text: str, output: str) -> list[str]:
    fields, text = _split_card(input_text)
    data, fixes = _parse_output(output)
    if data is None:
        return fixes

    if fields is not None:
        declared = set(fields)
        missing = sorted(declared - set(data))
        extra = sorted(set(data) - declared)
        if missing:
            fixes.append(
                f"FIX: Missing required keys: {', '.join(missing)}. Use exactly the FIELDS keys."
            )
        if extra:
            fixes.append(
                f"FIX: Remove unexpected keys: {', '.join(extra)}. Use exactly the FIELDS keys."
            )
        if missing or extra:
            return fixes

    norm_text = _collapse(text).casefold()
    numerals = _numeral_values(text)

    for key, val in data.items():
        declared_type = None if fields is None else fields.get(key)
        if declared_type is not None:
            declared_type = TYPE_ALIASES.get(str(declared_type).strip().lower())
            if declared_type is None:
                fixes.append(
                    f"FIX: The input declares an unsupported type for `{key}`. "
                    "Only string, number, and boolean fields are supported."
                )
                continue
        else:
            declared_type = (
                "boolean"
                if isinstance(val, bool)
                else "number"
                if isinstance(val, (int, float))
                else "string"
            )

        if declared_type == "string":
            if not isinstance(val, str):
                fixes.append(
                    f"FIX: `{key}` must be a JSON string in double quotes, got {val!r}."
                )
                continue
            normalized = _normalize_string(val)
            if not normalized:
                fixes.append(
                    f"FIX: `{key}` must be a non-empty string copied from TEXT."
                )
                continue
            if normalized.casefold() not in norm_text:
                fixes.append(
                    f"FIX: `{key}` value {normalized!r} does not appear in TEXT. "
                    "Copy the printed value exactly, without adding labels or words."
                )
        elif declared_type == "number":
            number = _number_decimal(val)
            if number is None:
                fixes.append(
                    f"FIX: `{key}` must be a JSON number with no quotes, got {val!r}."
                )
                continue
            if not any(abs(number - seen) <= Decimal("1e-9") for seen in numerals):
                fixes.append(
                    f"FIX: `{key}` value {val!r} does not appear as a numeral in TEXT. "
                    "Copy the printed number and remove any currency symbol or thousands comma."
                )
        else:
            if not isinstance(val, bool):
                fixes.append(
                    f"FIX: `{key}` must be true or false with no quotes, got {val!r}."
                )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = _check_card(str(case["input"]), output)
    if errors:
        return errors

    data, _ = _parse_output(output)
    if data is None:
        return ["FAIL: Output is not a JSON object."]
    expected = case["expected"]
    if not isinstance(expected, dict):
        return ["FAIL: The case expected value must be a JSON object."]

    missing = sorted(set(expected) - set(data))
    extra = sorted(set(data) - set(expected))
    if missing:
        errors.append(f"FAIL: Missing keys: {', '.join(missing)}.")
    if extra:
        errors.append(f"FAIL: Unexpected keys: {', '.join(extra)}.")

    for key, exp in expected.items():
        if key not in data:
            continue
        got = data[key]
        if isinstance(exp, bool):
            if not isinstance(got, bool) or got is not exp:
                errors.append(f"FAIL: `{key}` = {got!r}, expected {exp!r}.")
        elif isinstance(exp, (int, float)) and not isinstance(exp, bool):
            exp_num = _number_decimal(exp)
            got_num = _number_decimal(got)
            if exp_num is None or got_num is None:
                errors.append(f"FAIL: `{key}` = {got!r}, expected the number {exp!r}.")
            elif abs(got_num - exp_num) > Decimal("1e-6"):
                errors.append(f"FAIL: `{key}` = {got!r}, expected {exp!r}.")
        elif isinstance(exp, str):
            if not isinstance(got, str):
                errors.append(f"FAIL: `{key}` = {got!r}, expected the string {exp!r}.")
            elif _normalize_string(got) != _normalize_string(exp):
                errors.append(f"FAIL: `{key}` = {got!r}, expected {exp!r}.")
        else:
            errors.append(f"FAIL: `{key}` has an unsupported expected type.")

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
