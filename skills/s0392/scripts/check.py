#!/usr/bin/env python3
"""Two-layer checker for s0392 (slab plan and spec takeoff)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

WEIGHT_MILLI = {"#3": 376, "#4": 668, "#5": 1043, "#6": 1502}
KEYS = [
    "project_name", "long_side_ft", "short_side_ft", "area_sqft", "thickness_in",
    "strength_psi", "waste_pct", "concrete_cuyd", "bar_size", "bar_spacing_in",
    "bars_parallel_long", "bars_parallel_short", "rebar_lf", "rebar_lb",
]
KIND = {k: "int" for k in KEYS}
KIND["project_name"] = "str"
KIND["bar_size"] = "str"
KIND["waste_pct"] = "num"


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _is_num(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    return isinstance(v, (int, float)) and math.isfinite(v)


def _type_ok(key: str, v: Any) -> bool:
    kind = KIND[key]
    if kind == "str":
        return isinstance(v, str)
    if kind == "int":
        return _is_int(v)
    return _is_num(v)


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output must be exactly one JSON object: no ``` fences, no extra words."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object with the 14 required keys."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key `{k}`.")
    for k in obj:
        if k not in KIND:
            fixes.append(f"FIX: Remove unknown key `{k}`.")
    if fixes:
        return fixes
    for k in KEYS:
        if not _type_ok(k, obj[k]):
            want = {"str": "text in quotes", "int": "a whole number without quotes", "num": "a number without quotes"}[KIND[k]]
            fixes.append(f"FIX: `{k}` must be {want}.")
    if fixes:
        return fixes

    if obj["bar_size"] not in WEIGHT_MILLI:
        fixes.append("FIX: `bar_size` must be one of #3, #4, #5, #6.")
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if isinstance(case_input, str) and obj["project_name"] not in text:
        fixes.append("FIX: `project_name` must be copied exactly (same capitals and spaces) from the title block.")
    for k in KEYS:
        if KIND[k] == "str":
            continue
        if obj[k] <= 0 and not (k == "waste_pct" and obj[k] == 0):
            fixes.append(f"FIX: `{k}` must be greater than zero.")
    if fixes:
        return fixes

    L = int(obj["long_side_ft"])
    S = int(obj["short_side_ft"])
    if L < S:
        fixes.append("FIX: `long_side_ft` must be the bigger total; swap long_side_ft and short_side_ft.")
        return fixes
    area = L * S
    if int(obj["area_sqft"]) != area:
        fixes.append(f"FIX: `area_sqft` must be long x short = {L} x {S} = {area}.")
    thk = int(obj["thickness_in"])
    try:
        w = Fraction(str(obj["waste_pct"]))
    except Exception:
        w = Fraction(0)
    cu = math.ceil(Fraction(area * thk) * (100 + w) / 32400)
    if int(obj["concrete_cuyd"]) != cu:
        fixes.append(
            f"FIX: `concrete_cuyd` must be {area} x {thk} x (100 + {obj['waste_pct']}) / 32400 rounded UP = {cu}."
        )
    sp = int(obj["bar_spacing_in"])
    n_long = (S * 12) // sp + 1
    n_short = (L * 12) // sp + 1
    if int(obj["bars_parallel_long"]) != n_long:
        fixes.append(f"FIX: `bars_parallel_long` must be ({S} x 12 / {sp} rounded down) + 1 = {n_long}.")
    if int(obj["bars_parallel_short"]) != n_short:
        fixes.append(f"FIX: `bars_parallel_short` must be ({L} x 12 / {sp} rounded down) + 1 = {n_short}.")
    lf = int(obj["bars_parallel_long"]) * L + int(obj["bars_parallel_short"]) * S
    if int(obj["rebar_lf"]) != lf:
        fixes.append(
            f"FIX: `rebar_lf` must be bars_parallel_long x long + bars_parallel_short x short = {lf}."
        )
    if obj["bar_size"] in WEIGHT_MILLI:
        lb = math.ceil(Fraction(int(obj["rebar_lf"]) * WEIGHT_MILLI[obj["bar_size"]], 1000))
        if int(obj["rebar_lb"]) != lb:
            fixes.append(
                f"FIX: `rebar_lb` must be {obj['rebar_lf']} x weight of {obj['bar_size']} rounded UP = {lb}."
            )
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case.get("input"), output))
    obj, perr = _parse(output)
    if obj is None:
        return errors or perr
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            expected = None
    if not isinstance(expected, dict):
        errors.append("FAIL: case has no expected answer object.")
        return errors
    if set(obj.keys()) != set(expected.keys()):
        errors.append("FAIL: keys differ from the expected keys.")
    for k, ev in expected.items():
        if k not in obj:
            continue
        v = obj[k]
        kind = KIND.get(k)
        if kind is None:
            if v != ev:
                errors.append(f"FAIL: `{k}` differs from expected.")
            continue
        if not _type_ok(k, v):
            errors.append(f"FAIL: `{k}` has the wrong type.")
            continue
        if kind == "str":
            if v != ev:
                errors.append(f"FAIL: `{k}` is {v!r}, expected {ev!r}.")
        elif kind == "int":
            if not _is_num(ev) or int(v) != int(ev) or abs(float(ev) - int(ev)) > 1e-9:
                errors.append(f"FAIL: `{k}` is {v}, expected {ev}.")
        else:
            if not _is_num(ev) or abs(float(v) - float(ev)) > 1e-6:
                errors.append(f"FAIL: `{k}` is {v}, expected {ev}.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
