#!/usr/bin/env python3
"""Deterministic two-layer checker for the unit-currency-calc Project 90 skill.

Layer 1 (`runtime`): reads the case input (for the requested rounding rule and the
number of actions) plus the rendered output. It enforces one raw JSON object, the
exact key set {value, unit, steps}, numeric values, a table unit symbol or currency
code, a non-empty step list whose last step matches the answer, and the requested
rounding rule.

Layer 2 (`grade`): runs Layer 1, then compares value (1e-6) and unit exactly against
the hidden expected record. stdlib only; no network, no subprocess.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KNOWN_UNITS = {
    "mi",
    "km",
    "m",
    "cm",
    "mm",
    "ft",
    "in",
    "yd",
    "nmi",
    "kg",
    "g",
    "mg",
    "lb",
    "oz",
    "t",
    "st",
    "L",
    "mL",
    "gal",
    "qt",
    "pt",
    "cup",
    "floz",
    "tbsp",
    "tsp",
    "m3",
    "C",
    "F",
    "K",
    "mph",
    "km/h",
    "m/s",
    "knot",
    "acre",
    "m2",
    "ft2",
    "km2",
    "ha",
    "sqmi",
    "GB",
    "GiB",
    "MB",
    "MiB",
    "TB",
    "TiB",
    "KB",
    "KiB",
    "byte",
    "bit",
    "h",
    "min",
    "s",
    "ms",
    "day",
    "week",
    "%",
}
CODE_RE = re.compile(r"^[A-Z]{3}$")
MAX_STEPS = 8
TOL = 1e-6


def _is_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def _unit_ok(unit: Any) -> bool:
    if unit is None:
        return True
    if not isinstance(unit, str):
        return False
    text = unit.strip()
    if text in KNOWN_UNITS:
        return True
    return bool(CODE_RE.fullmatch(text))


def _split_input(input_value: Any) -> tuple[str, Any]:
    """Return (expr text, round token or None) from a JSON line, a JSON object, or plain text."""
    if isinstance(input_value, dict):
        expr = input_value.get("expr", "")
        return str(expr), input_value.get("round")
    text = str(input_value)
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            return str(obj.get("expr", "")), obj.get("round")
    return text, None


def _rounding_rule(input_value: Any) -> tuple[str, int] | None:
    _expr, raw = _split_input(input_value)
    text = str(raw).strip().lower() if raw is not None else ""
    if text:
        flat = text.replace(" ", "")
        if flat in {"int", "integer", "whole", "nearest", "0dp"}:
            return ("dp", 0)
        if flat in {"none", "exact", "unrounded", "no"}:
            return ("none", 0)
        if flat.endswith("dp") and flat[:-2].isdigit():
            return ("dp", int(flat[:-2]))
        if flat.isdigit():
            return ("dp", int(flat))
    plain = _expr.lower()
    if re.search(r"\b(no rounding|do not round|unrounded|exact(ly)?)\b", plain):
        return ("none", 0)
    if re.search(
        r"\b(nearest (whole|integer)|round (to|the)?\s*(the )?(nearest )?(whole|integer)|whole number|round to (an? )?int(eger)?)\b",
        plain,
    ):
        return ("dp", 0)
    match = re.search(r"(\d+)\s*(dp|d\.p\.|decimal places?|decimals?)", plain)
    if match:
        return ("dp", int(match.group(1)))
    return ("dp", 2)


def _decimal_places_ok(number: float, digits: int) -> bool:
    scale = 10**digits
    scaled = number * scale
    if not math.isfinite(scaled):
        return False
    return abs(scaled - round(scaled)) <= TOL * max(1.0, abs(scaled))


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys value, unit, steps: "
            '{"value": <number>, "unit": <symbol or null>, "steps": [{"op": <label>, "value": <number>, "unit": <symbol or null>}]}.'
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove the code fence. Output ONLY the raw JSON object, starting with { and ending with }."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one JSON object starting with { and ending with }, with no prose around it."
        ]
    try:
        data = json.loads(raw)
    except ValueError as exc:
        return None, [
            "FIX: Invalid JSON (" + str(exc) + "). Output one strict JSON object."
        ]
    if not isinstance(data, dict):
        return None, ["FIX: The top-level JSON value must be an object {...}."]
    return data, []


def check_runtime(input_value: Any, output: str) -> list[str]:
    data, fixes = _parse_output(output)
    if data is None:
        return fixes

    expected_keys = {"value", "unit", "steps"}
    missing = sorted(expected_keys - set(data))
    extra = sorted(set(data) - expected_keys)
    if missing:
        fixes.append(
            "FIX: Missing required keys: "
            + ", ".join(missing)
            + ". Emit exactly value, unit, steps."
        )
    if extra:
        fixes.append(
            "FIX: Remove unexpected keys: "
            + ", ".join(extra)
            + ". Emit exactly value, unit, steps."
        )
    if missing or extra:
        return fixes

    value = data["value"]
    if not _is_number(value):
        return ['FIX: "value" must be a JSON number, not a string or boolean.']
    if not _unit_ok(data["unit"]):
        return [
            'FIX: "unit" must be null, "%", a unit symbol from the skill table (km, kg, C, GB, GiB, h, ...), '
            "or a 3-letter currency code such as EUR. No symbols like $, no words."
        ]

    steps = data["steps"]
    if not isinstance(steps, list) or not steps:
        return ['FIX: "steps" must be a non-empty list with one entry per operation.']
    if len(steps) > MAX_STEPS:
        return ["FIX: Use at most " + str(MAX_STEPS) + " steps."]
    for index, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            return [
                "FIX: Step "
                + str(index)
                + " must be a JSON object with op, value, unit."
            ]
        step_keys = set(step)
        if step_keys != {"op", "value", "unit"}:
            return [
                "FIX: Step "
                + str(index)
                + " must have exactly the keys op, value, unit (it has "
                + ", ".join(sorted(step_keys))
                + ")."
            ]
        if not isinstance(step["op"], str) or not step["op"].strip():
            return ["FIX: Step " + str(index) + ' needs a short non-empty "op" label.']
        if len(step["op"]) > 80:
            return [
                "FIX: Step " + str(index) + ' "op" is too long; keep it a short label.'
            ]
        if not _is_number(step["value"]):
            return ["FIX: Step " + str(index) + ' "value" must be a JSON number.']
        if not _unit_ok(step["unit"]):
            return [
                "FIX: Step "
                + str(index)
                + ' "unit" must be null or a symbol from the table.'
            ]

    last = steps[-1]
    if abs(float(last["value"]) - float(value)) > TOL * max(1.0, abs(float(value))):
        return ['FIX: The last step\'s value must equal the final "value".']
    if (last["unit"] or None) != (data["unit"] or None):
        return ['FIX: The last step\'s unit must equal the final "unit".']

    expr, _raw_round = _split_input(input_value)
    rule = _rounding_rule(input_value)
    if (
        rule is not None
        and rule[0] == "dp"
        and not _decimal_places_ok(float(value), rule[1])
    ):
        if rule[1] == 0:
            return [
                'FIX: Round the final value to a whole number; "value" still has decimals.'
            ]
        return [
            "FIX: Round the final value to "
            + str(rule[1])
            + ' decimal places; "value" still has extra digits.'
        ]
    if re.search(r"\bthen\b", expr, re.IGNORECASE) and len(steps) < 2:
        return [
            'FIX: The request has more than one action ("then"); "steps" needs one entry per action.'
        ]
    return []


def _normalize_unit(unit: Any) -> Any:
    if unit is None:
        return None
    text = str(unit).strip()
    for prefix in ("°", "degrees "):
        if text.lower().startswith(prefix):
            text = text[len(prefix) :].strip()
    return text


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", ""), output)
    if errors:
        return errors
    data, _fixes = _parse_output(output)
    if data is None:
        return ["FAIL: Output is not a JSON object."]
    expected = case.get("expected")
    if (
        not isinstance(expected, dict)
        or "value" not in expected
        or "unit" not in expected
    ):
        return ["FAIL: The case expected value must be an object with value and unit."]

    exp_value = float(expected["value"])
    got_value = float(data["value"])
    if abs(got_value - exp_value) > TOL * max(1.0, abs(exp_value)):
        errors.append(
            "FAIL: value = "
            + repr(data["value"])
            + ", expected "
            + repr(expected["value"])
            + "."
        )
    exp_unit = _normalize_unit(expected["unit"])
    got_unit = _normalize_unit(data["unit"])
    if exp_unit != got_unit:
        errors.append(
            "FAIL: unit = "
            + repr(data["unit"])
            + ", expected "
            + repr(expected["unit"])
            + "."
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
        check_runtime(case.get("input", ""), output)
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
