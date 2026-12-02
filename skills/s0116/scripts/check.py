#!/usr/bin/env python3
"""Two-layer checker for s0116 (substandard risk: reduce limit, rate, endorse).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime plus exact comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "policy_no",
    "insured",
    "risk_points",
    "risk_class",
    "revised_limit",
    "revised_premium",
    "endorsements",
]
CLASSES = ["standard", "substandard_moderate", "substandard_severe"]
ENDORSEMENTS = [
    "coinsurance_90",
    "wind_hail_deductible",
    "flood_exclusion",
    "cooking_suppression_warranty",
    "loss_control_plan",
]
PREMIUM_TOL = 0.004


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: Any):
    if not isinstance(output, str):
        return None
    text = output.strip()
    if text.startswith("```"):
        lines = text.split(chr(10))[1:]
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and lines[-1].strip().startswith("```"):
            lines.pop()
        text = chr(10).join(lines).strip()
    try:
        return json.loads(text)
    except ValueError:
        return None


def _class_for(points: int) -> str:
    if points < 30:
        return "standard"
    if points < 60:
        return "substandard_moderate"
    return "substandard_severe"


def check_runtime(case_input: Any, output: str) -> list[str]:
    """Return FIX: lines. Empty list means the runtime check passed."""
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output is not valid JSON. Reply with exactly one JSON object and no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object with the 7 required keys."]
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append("FIX: Missing key " + k + ".")
    for k in obj:
        if k not in KEYS:
            fixes.append("FIX: Remove unknown key " + str(k) + ".")
    if fixes:
        return fixes

    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in ("policy_no", "insured"):
        v = obj[k]
        if not isinstance(v, str):
            fixes.append("FIX: " + k + " must be a string.")
        elif v not in text:
            fixes.append("FIX: " + k + " must be copied character for character from the worksheet.")
    if not _is_int(obj["risk_points"]) or obj["risk_points"] < 0:
        fixes.append("FIX: risk_points must be a whole number of 0 or more.")
    if not isinstance(obj["risk_class"], str) or obj["risk_class"] not in CLASSES:
        fixes.append("FIX: risk_class must be one of standard, substandard_moderate, substandard_severe.")
    if not _is_int(obj["revised_limit"]) or obj["revised_limit"] < 0:
        fixes.append("FIX: revised_limit must be a whole number with no commas and no decimal point.")
    if not _is_num(obj["revised_premium"]) or obj["revised_premium"] < 0:
        fixes.append("FIX: revised_premium must be a plain number such as 2160.00.")
    endt = obj["endorsements"]
    if not isinstance(endt, list):
        fixes.append("FIX: endorsements must be a list (use [] for none).")
    else:
        last = -1
        for item in endt:
            if not isinstance(item, str) or item not in ENDORSEMENTS:
                fixes.append("FIX: endorsements may only hold: " + ", ".join(ENDORSEMENTS) + ".")
                break
            idx = ENDORSEMENTS.index(item)
            if idx <= last:
                fixes.append("FIX: endorsements must be in the fixed order with no repeats.")
                break
            last = idx
    if fixes:
        return fixes

    if obj["risk_class"] != _class_for(obj["risk_points"]):
        fixes.append(
            "FIX: risk_class does not match risk_points (0-29 standard, 30-59 substandard_moderate, 60+ substandard_severe)."
        )
    has_coins = "coinsurance_90" in endt
    if has_coins != (obj["risk_class"] != "standard"):
        fixes.append("FIX: coinsurance_90 is listed if and only if risk_class is not standard.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Return FAIL: lines (runtime checks plus exact comparison with expected)."""
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        e = exp[k]
        v = obj[k]
        if k == "revised_premium":
            if not _is_num(v) or abs(float(v) - float(e)) > PREMIUM_TOL:
                errors.append("FAIL: revised_premium is wrong.")
        elif _is_int(e):
            if not _is_int(v) or v != e:
                errors.append("FAIL: " + k + " is wrong.")
        elif isinstance(e, list):
            if not isinstance(v, list) or v != e:
                errors.append("FAIL: " + k + " is wrong.")
        else:
            if type(v) is not type(e) or v != e:
                errors.append("FAIL: " + k + " is wrong.")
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
