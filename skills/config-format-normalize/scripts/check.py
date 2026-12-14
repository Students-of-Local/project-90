#!/usr/bin/env python3
"""Deterministic two-layer checker for the config-format-normalize Project 90 skill.

Layer 1 (`runtime`): accepts only an envelope `{"config": <object|null>,
"diagnostics": [{"line": int, "code": str, "message": str}, ...]}`. It rejects fences,
prose, wrong JSON shapes, wrong field names/types, and fatal/non-fatal inconsistencies
that are visible from the contract alone. Object key order is not significant.
Layer 2 (`grade`): runs Layer 1, then compares `config` with case["expected"] exactly
(types included) and diagnostics as sorted (line, code) pairs. Message text is free.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CODES = {"DUP_KEY", "BAD_INDENT", "SYNTAX"}
FATAL_CODES = {"BAD_INDENT", "SYNTAX"}
TOP_KEYS = {"config", "diagnostics"}
DIAG_KEYS = {"line", "code", "message"}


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
    return json.loads(
        text,
        object_pairs_hook=_unique_pairs,
        parse_constant=_no_constant,
    )


def parse_output(output: str) -> tuple[Any, list[str]]:
    raw = (output or "").strip("\ufeff").strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one JSON object with config and diagnostics."
        ]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output only the JSON object."]
    try:
        return _loads(raw), []
    except ValueError as exc:
        return None, [
            f"FIX: Output is not valid JSON ({exc}). Output one JSON object only."
        ]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _format_of(input_text: str) -> str | None:
    try:
        envelope = _loads((input_text or "").strip())
    except ValueError:
        return None
    if isinstance(envelope, dict) and isinstance(envelope.get("FORMAT"), str):
        return envelope["FORMAT"].strip().lower()
    return None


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

    config = value["config"]
    diagnostics = value["diagnostics"]
    if config is not None and not isinstance(config, dict):
        fixes.append("FIX: config must be a JSON object, or null on a fatal error.")

    if not isinstance(diagnostics, list):
        return fixes + [
            "FIX: diagnostics must be a JSON array (use [] when there are none)."
        ]
    parsed: list[tuple[int, str]] = []
    for index, item in enumerate(diagnostics):
        if not isinstance(item, dict):
            fixes.append(
                f"FIX: diagnostics[{index}] must be an object with line, code, message."
            )
            continue
        if set(item) - DIAG_KEYS or DIAG_KEYS - set(item):
            fixes.append(
                f"FIX: diagnostics[{index}] must have exactly line, code, message "
                f"(got {sorted(item)})."
            )
            continue
        line = item["line"]
        code = item["code"]
        message = item["message"]
        if not _is_int(line) or line < 1:
            fixes.append(f"FIX: diagnostics[{index}].line must be an integer >= 1.")
            continue
        if not isinstance(code, str) or code not in CODES:
            fixes.append(
                f"FIX: diagnostics[{index}].code must be one of the documented diagnostic codes."
            )
            continue
        if not isinstance(message, str) or not message.strip():
            fixes.append(
                f"FIX: diagnostics[{index}].message must be a short non-empty string."
            )
            continue
        parsed.append((line, code))

    fmt = _format_of(input_text)
    fatal = [pair for pair in parsed if pair[1] in FATAL_CODES]
    if fatal:
        if len(diagnostics) != 1:
            fixes.append(
                "FIX: A fatal diagnostic takes exactly one entry; "
                "drop the others."
            )
        if config is not None:
            fixes.append(
                "FIX: config must be null when a diagnostic is fatal."
            )
    if config is None:
        if not parsed:
            fixes.append(
                "FIX: config is null, so diagnostics must name the fatal line and code."
            )
        elif not fatal:
            fixes.append(
                "FIX: config may be null only for a fatal diagnostic."
            )
        elif len(parsed) != 1:
            fixes.append(
                "FIX: config is null, so exactly one fatal diagnostic must be listed."
            )
    if fmt and fmt != "yaml" and any(code == "BAD_INDENT" for _, code in parsed):
        fixes.append(
            "FIX: This diagnostic code does not fit the request format."
        )
    return fixes


def _diff(expected: Any, actual: Any, path: str) -> list[str]:
    label = path or "config"
    if isinstance(expected, bool) or isinstance(actual, bool):
        if not (
            isinstance(expected, bool)
            and isinstance(actual, bool)
            and expected == actual
        ):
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
            return [f"FAIL: {label} = {actual!r}, expected integer {expected!r}."]
        return []
    if isinstance(expected, float):
        if (
            isinstance(actual, bool)
            or not isinstance(actual, float)
            or actual != expected
        ):
            return [f"FAIL: {label} = {actual!r}, expected number {expected!r}."]
        return []
    if expected is None:
        if actual is not None:
            return [f"FAIL: {label} = {actual!r}, expected null."]
        return []
    if (
        not isinstance(expected, str)
        or not isinstance(actual, str)
        or expected != actual
    ):
        return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
    return []


def _diag_pairs(items: Any) -> list[tuple[int, str]]:
    pairs: list[tuple[int, str]] = []
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict) and _is_int(item.get("line")):
                pairs.append((int(item["line"]), str(item.get("code"))))
    return sorted(pairs)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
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
            return [f"FAIL: Expected value is not JSON: {expected!r}."]
    if not isinstance(expected, dict):
        return ["FAIL: Expected value is not an object."]

    problems = _diff(expected.get("config"), actual.get("config"), "")
    want = _diag_pairs(expected.get("diagnostics"))
    got = _diag_pairs(actual.get("diagnostics"))
    if want != got:
        problems.append(f"FAIL: diagnostics (line, code) = {got}, expected {want}.")
    return problems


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
