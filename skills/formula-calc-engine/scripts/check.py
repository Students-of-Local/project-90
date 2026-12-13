#!/usr/bin/env python3
"""Deterministic two-layer checker for the formula-calc-engine P90 skill.

Layer 1 (`runtime`): validates ONLY the rendered canonical JSON (one object, exact
keys, JSON numbers, finite values, known rounding, result already rounded).
Layer 2 (`grade`):   runs Layer 1 plus exact assertions against case["expected"]
(formula id or expression, extracted inputs, and result within 1e-6).
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"formula", "inputs", "round_digits", "result"}
RESULT_TOLERANCE = Decimal("1e-6")
INPUT_TOLERANCE = Decimal("1e-9")


def _to_decimal(value: Any, label: str, fixes: list[str]) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        fixes.append(
            f"FIX: `{label}` must be a JSON number (not string/null/bool), got {value!r}."
        )
        return None
    try:
        dec = Decimal(str(value))
    except InvalidOperation:
        fixes.append(f"FIX: `{label}` is not a valid decimal number: {value!r}.")
        return None
    if not dec.is_finite():
        fixes.append(f"FIX: `{label}` must be a finite number, got {value!r}.")
        return None
    return dec


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one rendered JSON object."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY the JSON object."]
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


def _check_rounded(dec: Decimal, digits: int, label: str) -> list[str]:
    try:
        quantized = dec.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return [f"FIX: `{label}` cannot be rounded to {digits} decimal places."]
    if quantized != dec:
        return [
            f"FIX: `{label}` has more than {digits} decimal places; round it to {digits}."
        ]
    return []


def check_runtime(_input_text: str, output: str) -> list[str]:
    data, fixes = _parse_output(output)
    if data is None:
        return fixes

    unknown = sorted(set(data) - REQUIRED_KEYS)
    missing = sorted(REQUIRED_KEYS - set(data))
    if unknown:
        fixes.append(
            "FIX: Remove unexpected top-level keys: " + ", ".join(unknown) + "."
        )
    if missing:
        fixes.append(
            "FIX: Missing required top-level keys: " + ", ".join(missing) + "."
        )
    if fixes:
        return fixes

    formula = data["formula"]
    if not isinstance(formula, str) or not formula.strip():
        fixes.append(
            "FIX: `formula` must be a non-empty formula id or expression string."
        )

    inputs = data["inputs"]
    if not isinstance(inputs, dict) or not inputs:
        fixes.append("FIX: `inputs` must be a non-empty JSON object of number values.")
    else:
        for key, value in inputs.items():
            _to_decimal(value, f"inputs.{key}", fixes)

    digits = data["round_digits"]
    if isinstance(digits, bool) or not isinstance(digits, int) or not 0 <= digits <= 6:
        fixes.append("FIX: `round_digits` must be an integer from 0 to 6.")
        digits = None

    result = _to_decimal(data["result"], "result", fixes)

    if digits is not None and result is not None:
        fixes.extend(_check_rounded(result, digits, "result"))

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors
    data, _ = _parse_output(output)
    assert data is not None
    expected = case["expected"]

    expected_formula_id = expected.get("formula_id")
    if expected_formula_id is not None:
        if data["formula"] != expected_formula_id:
            errors.append(
                f"FAIL: formula={data['formula']!r} expected formula_id={expected_formula_id!r}"
            )
    elif "formula" in expected:
        if not str(data["formula"]).strip():
            errors.append("FAIL: expression case rendered an empty formula string.")

    expected_inputs = expected.get("inputs", {})
    actual_inputs = data["inputs"]
    missing = sorted(set(expected_inputs) - set(actual_inputs))
    extra = sorted(set(actual_inputs) - set(expected_inputs))
    if missing:
        errors.append("FAIL: missing input keys: " + ", ".join(missing))
    if extra:
        errors.append("FAIL: unexpected input keys: " + ", ".join(extra))
    for key, expected_value in expected_inputs.items():
        if key not in actual_inputs:
            continue
        expected_dec = Decimal(str(expected_value))
        actual_dec = Decimal(str(actual_inputs[key]))
        if abs(actual_dec - expected_dec) > INPUT_TOLERANCE:
            errors.append(
                f"FAIL: input {key}={actual_inputs[key]!r} expected {expected_value!r}"
            )

    if "round_digits" in expected and data["round_digits"] != expected["round_digits"]:
        errors.append(
            f"FAIL: round_digits={data['round_digits']!r} expected {expected['round_digits']!r}"
        )

    if "result" in expected:
        expected_result = Decimal(str(expected["result"]))
        actual_result = Decimal(str(data["result"]))
        if abs(actual_result - expected_result) > RESULT_TOLERANCE:
            errors.append(
                f"FAIL: result={data['result']!r} expected {expected['result']!r}"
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
