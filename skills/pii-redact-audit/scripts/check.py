#!/usr/bin/env python3
"""Deterministic two-layer checker for the pii-redact-audit Project 90 skill.

Layer 1 (`runtime`): accepts only the canonical envelope
`{"redacted_text": str, "counts": {cc, ssn, email, phone, ip, ein}, "total_findings": int,
"findings": [{"type", "token", "line", "luhn_valid"}]}`. It rejects fences, prose, wrong
keys or types, non-contiguous token numbers, totals that disagree, and a text that keeps
raw PII while also carrying tokens. An audited text (raw PII, no token) is accepted.
Layer 2 (`grade`): runs Layer 1, then compares the envelope with case["expected"] exactly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TYPE_ORDER = ("cc", "ssn", "email", "phone", "ip", "ein")
TOP_KEYS = {"redacted_text", "counts", "total_findings", "findings"}
FINDING_KEYS = {"type", "token", "line", "luhn_valid"}
TOKEN_RE = re.compile(r"\[PII_(CC|SSN|EMAIL|PHONE|IP|EIN)_([1-9][0-9]*)\]")

# The same detector precision as render.py, so the raw-PII rule sees the same classes.
CC_RE = re.compile(r"(?<![\w])(\d(?:[ \-]?\d){12,18})(?![\w])")
SSN_RE = re.compile(r"(?<!\w)(\d{3}-\d{2}-\d{4})(?!\w)")
EMAIL_RE = re.compile(
    r"(?<![\w.%+\-'])([A-Za-z0-9._%+\-']+@(?:[A-Za-z0-9\-]+\.)+[A-Za-z]{2,})(?![\w\-])"
)
PHONE_NANP_RE = re.compile(
    r"(?<![\w\-])(?:\(\d{3}\)[\s.\-]?\d{3}[\s.\-]?\d{4}|\d{3}[\s.\-]\d{3}[\s.\-]\d{4})(?![\w\-])"
)
PHONE_INTL_RE = re.compile(
    r"(?<![\w\-])\+\d{1,3}(?:[\s.\-]?(?:\(\d{1,4}\)|\d{1,4})){2,5}(?![\w\-])"
)
IP_RE = re.compile(r"(?<![\w.])(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?![\w.])")
EIN_RE = re.compile(
    r"(?<!\w)(?:EIN|FEIN|TAX[\s\-]*ID|EMPLOYER\s+IDENTIFICATION(?:\s+NUMBER)?|TIN)\b"
    r"[^\n]{0,24}?(\d{2}-\d{7})(?!\d)",
    re.IGNORECASE,
)


class _StrictJSONError(ValueError):
    pass


def _no_constant(name: str) -> Any:
    raise _StrictJSONError(f"{name} is not valid JSON")


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict:
    obj: dict = {}
    for key, value in pairs:
        if key in obj:
            raise _StrictJSONError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def _loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_no_constant)


def parse_output(output: str) -> tuple[Any, list[str]]:
    raw = (output or "").strip("\ufeff").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output the one JSON envelope, with no fences."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output only the JSON envelope."]
    try:
        return _loads(raw), []
    except ValueError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Output one JSON object only."]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def luhn_valid(digits: str) -> bool:
    if not digits.isdigit() or not 13 <= len(digits) <= 19:
        return False
    if digits[0] == "0" or len(set(digits)) == 1:
        return False
    total = 0
    for index, ch in enumerate(reversed(digits)):
        value = int(ch)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _valid_ssn(text: str) -> bool:
    area, group, serial = text.split("-")
    if area in {"000", "666"} or area.startswith("9"):
        return False
    return group != "00" and serial != "0000"


def _valid_ip(text: str) -> bool:
    for octet in text.split("."):
        if len(octet) > 1 and octet.startswith("0"):
            return False
        if not 0 <= int(octet) <= 255:
            return False
    return True


def raw_pii(text: str) -> list[tuple[str, str]]:
    """(kind, identity) for every raw PII value still present in a text."""
    found: list[tuple[str, str]] = []
    for match in EMAIL_RE.finditer(text):
        found.append(("email", match.group(1).casefold()))
    for match in CC_RE.finditer(text):
        digits = "".join(ch for ch in match.group(1) if ch.isdigit())
        if luhn_valid(digits):
            found.append(("cc", digits))
    for match in SSN_RE.finditer(text):
        if _valid_ssn(match.group(1)):
            found.append(("ssn", match.group(1)))
    for match in EIN_RE.finditer(text):
        found.append(("ein", match.group(1)))
    for match in IP_RE.finditer(text):
        if _valid_ip(match.group(1)):
            found.append(("ip", ".".join(str(int(octet)) for octet in match.group(1).split("."))))
    for pattern in (PHONE_INTL_RE, PHONE_NANP_RE):
        for match in pattern.finditer(text):
            digits = "".join(ch for ch in match.group(0) if ch.isdigit())
            if 7 <= len(digits) <= 15:
                found.append(("phone", digits))
    return found


def _token_kind(token: str) -> str | None:
    match = TOKEN_RE.fullmatch(token)
    return match.group(1).lower() if match else None


def check_runtime(input_text: str, output: str) -> list[str]:
    value, fixes = parse_output(output)
    if value is None:
        return fixes
    if not isinstance(value, dict):
        return fixes + [
            "FIX: Output must be one JSON object starting with { and ending with }."
        ]
    extra = set(value) - TOP_KEYS
    missing = TOP_KEYS - set(value)
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level field(s): {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing top-level field(s): {sorted(missing)}.")
    if missing or extra:
        return fixes

    text = value["redacted_text"]
    if not isinstance(text, str):
        return fixes + ["FIX: redacted_text must be one string."]

    counts = value["counts"]
    if not isinstance(counts, dict):
        return fixes + ["FIX: counts must be one object with the six per-type totals."]
    if set(counts) != set(TYPE_ORDER):
        fixes.append(
            "FIX: counts must carry exactly cc, ssn, email, phone, ip and ein, and nothing else."
        )
        return fixes
    for kind in TYPE_ORDER:
        if not _is_int(counts[kind]) or counts[kind] < 0:
            fixes.append(f"FIX: counts[{kind!r}] must be a whole number of zero or more.")
    if fixes:
        return fixes

    findings = value["findings"]
    if not isinstance(findings, list):
        return fixes + ["FIX: findings must be one array, [] when nothing was found."]

    seen_tokens: set[str] = set()
    numbers: dict[str, list[int]] = {kind: [] for kind in TYPE_ORDER}
    order: list[tuple[int, int]] = []
    for index, item in enumerate(findings):
        if not isinstance(item, dict) or set(item) != FINDING_KEYS:
            fixes.append(
                f"FIX: findings[{index}] must carry exactly type, token, line and luhn_valid."
            )
            continue
        kind = item["type"]
        token = item["token"]
        line = item["line"]
        luhn = item["luhn_valid"]
        if not isinstance(kind, str) or kind not in TYPE_ORDER:
            fixes.append(f"FIX: findings[{index}].type must be one of the six PII types.")
            continue
        if not isinstance(token, str) or _token_kind(token) != kind:
            fixes.append(
                f"FIX: findings[{index}].token must be the bracket token for its own type."
            )
            continue
        if token in seen_tokens:
            fixes.append(f"FIX: findings[{index}].token repeats a token already listed.")
            continue
        if not _is_int(line) or line < 1:
            fixes.append(f"FIX: findings[{index}].line must be a whole line number of one or more.")
            continue
        if kind == "cc":
            if luhn is not True:
                fixes.append(f"FIX: findings[{index}].luhn_valid must be true for a card finding.")
                continue
        elif luhn is not None:
            fixes.append(f"FIX: findings[{index}].luhn_valid must be null for a non-card finding.")
            continue
        seen_tokens.add(token)
        number = int(TOKEN_RE.fullmatch(token).group(2))
        numbers[kind].append(number)
        order.append((TYPE_ORDER.index(kind), number))

    if fixes:
        return fixes

    for kind in TYPE_ORDER:
        if sorted(numbers[kind]) != list(range(1, counts[kind] + 1)):
            fixes.append(
                f"FIX: the {kind} tokens must run once each from that type's first token up to "
                "the count of that type; a repeated value keeps its one token."
            )
    if fixes:
        return fixes

    if order != sorted(order):
        fixes.append(
            "FIX: findings must be ordered by type (cc, ssn, email, phone, ip, ein), then by "
            "token number."
        )

    total = value["total_findings"]
    if not _is_int(total) or total < 0:
        fixes.append("FIX: total_findings must be a whole number of zero or more.")
    elif total != len(findings) or total != sum(counts[kind] for kind in TYPE_ORDER):
        fixes.append(
            "FIX: total_findings must equal both the number of findings and the sum of counts."
        )

    present_tokens = [match.group(0) for match in TOKEN_RE.finditer(text)]
    raw = raw_pii(text)
    if raw and present_tokens:
        fixes.append(
            "FIX: redacted_text mixes raw private values with tokens. A redacted text carries "
            "tokens only; an audited text stays unchanged."
        )
    elif not raw:
        if set(present_tokens) != seen_tokens:
            fixes.append(
                "FIX: every finding token must appear in redacted_text, and no token may appear "
                "that findings do not list."
            )
    return fixes


def _diff(expected: Any, actual: Any, path: str) -> list[str]:
    label = path or "output"
    if isinstance(expected, bool) or isinstance(actual, bool):
        if not (isinstance(expected, bool) and isinstance(actual, bool) and expected == actual):
            return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
        return []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"FAIL: {label} = {actual!r}, expected an object."]
        problems: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            child = f"{path}.{key}" if path else str(key)
            if key not in actual:
                problems.append(f"FAIL: Missing key {child!r}.")
            elif key not in expected:
                problems.append(f"FAIL: Unexpected key {child!r}.")
            else:
                problems.extend(_diff(expected[key], actual[key], child))
        return problems
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [f"FAIL: {label} = {actual!r}, expected an array."]
        if len(expected) != len(actual):
            return [f"FAIL: {label} has {len(actual)} items, expected {len(expected)}."]
        problems = []
        for index, (want, got) in enumerate(zip(expected, actual)):
            problems.extend(_diff(want, got, f"{path}[{index}]"))
        return problems
    if _is_int(expected):
        if not _is_int(actual) or actual != expected:
            return [f"FAIL: {label} = {actual!r}, expected whole number {expected!r}."]
        return []
    if expected is None:
        if actual is not None:
            return [f"FAIL: {label} = {actual!r}, expected null."]
        return []
    if not isinstance(expected, str) or not isinstance(actual, str) or expected != actual:
        return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors
    try:
        actual = _loads((output or "").strip())
    except ValueError as exc:
        return [f"FAIL: Output is not valid JSON ({exc})."]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = _loads(expected)
        except ValueError:
            return ["FAIL: Expected value is not JSON."]
    if not isinstance(expected, dict):
        return ["FAIL: Expected value is not an object."]
    return _diff(expected, actual, "")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(str(case.get("input", "")), output)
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
