#!/usr/bin/env python3
"""Two-layer checker for rate-metrics."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

METRICS = {
    "on_time_rate": ("on-time deliveries / total deliveries x 100", "percent", 100),
    "fill_rate": ("units shipped / units ordered x 100", "percent", 100),
    "inventory_turns": ("cost of goods sold / average inventory", "turns", 1),
    "defect_percent": ("defective units / units inspected x 100", "percent", 100),
    "average_defects_per_lot": ("defective units / lots inspected", "defects_per_lot", 1),
}
TEXT = ["company", "metric", "formula", "unit"]
NUMS = ["numerator", "denominator", "result"]
KEYS = TEXT + NUMS
TOL = 0.0005


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _load(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        return None, ["FIX: Remove the ``` fences; reply with the JSON object only."]
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ["FIX: Output is not valid JSON; reply with exactly one JSON object and no other text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _load(output)
    if fixes:
        return fixes
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove extra key '{k}'.")
    for k in TEXT:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    for k in NUMS:
        if k in obj and not _isnum(obj[k]):
            fixes.append(f"FIX: '{k}' must be a plain number (no quotes, no % sign).")
    if fixes:
        return fixes
    if obj["company"] not in str(case_input):
        fixes.append("FIX: 'company' must be copied exactly from the input header.")
    m = obj["metric"]
    if m not in METRICS:
        fixes.append("FIX: 'metric' must be one of " + ", ".join(METRICS) + ".")
        return fixes
    formula, unit, mult = METRICS[m]
    if obj["formula"] != formula:
        fixes.append(f"FIX: 'formula' must be exactly '{formula}'.")
    if obj["unit"] != unit:
        fixes.append(f"FIX: 'unit' must be '{unit}'.")
    num, den, res = obj["numerator"], obj["denominator"], obj["result"]
    if num < 0 or den < 0:
        fixes.append("FIX: numerator and denominator cannot be negative.")
    elif den == 0:
        if res != 0:
            fixes.append("FIX: denominator is 0, so result must be 0.")
    elif abs(mult * num / den - res) > 0.011:
        fixes.append(f"FIX: result must equal {mult} x numerator / denominator rounded to 2 decimals.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    obj = json.loads(output.strip())
    for k in obj:
        if k not in exp:
            errors.append(f"FAIL: unexpected key '{k}'.")
    for k, ev in exp.items():
        if k not in obj:
            errors.append(f"FAIL: missing key '{k}'.")
            continue
        ov = obj[k]
        if isinstance(ev, str):
            if not isinstance(ov, str) or ov != ev:
                errors.append(f"FAIL: '{k}' is {ov!r}, expected {ev!r}.")
        elif _isnum(ev):
            if not _isnum(ov) or abs(ov - ev) > TOL:
                errors.append(f"FAIL: '{k}' is {ov!r}, expected {ev!r}.")
        elif ov != ev:
            errors.append(f"FAIL: '{k}' differs from expected.")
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
