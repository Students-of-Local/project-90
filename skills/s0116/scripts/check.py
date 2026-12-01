#!/usr/bin/env python3
"""Two-layer checker for s0116 (substandard risk adjustment).

Layer 1 (runtime): sees only the input text and the answer.
Layer 2 (grade): runtime + exact comparison with case["expected"].
Numbers are compared within 0.001; text fields exactly.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

KEYS = ["policy_number", "risk_rating", "new_coverage_limit", "endorsement", "rating_applied", "new_premium"]
RATINGS = ["acceptable", "marginal", "poor"]
ENDORSEMENTS = ["none", "protective_safeguards", "flood_exclusion", "theft_deductible"]
RATINGS_APPLIED = ["none", "surcharge_30"]
HAZARD_ENDORSEMENT = {
    "fire": "protective_safeguards",
    "flood": "flood_exclusion",
    "theft": "theft_deductible",
}
HAZARD_WORDS = {"fire": ["fire"], "flood": ["flood"], "theft": ["theft"]}
RATING_PHRASES = {"acceptable": "acceptable risk", "marginal": "marginal risk", "poor": "poor risk"}
LIMIT_FACTOR = {"acceptable": Decimal("1"), "marginal": Decimal("0.90"), "poor": Decimal("0.75")}
PREM_FACTOR = {"acceptable": Decimal("1"), "marginal": Decimal("1"), "poor": Decimal("1.30")}
TOL = 0.001


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "Output is empty."
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if m:
        text = m.group(1)
    try:
        obj = json.loads(text)
    except Exception:
        return None, "Output is not valid JSON. Output only one JSON object."
    if not isinstance(obj, dict):
        return None, "Output must be a JSON object."
    return obj, None


def _rhu(x: Decimal, places: str) -> Decimal:
    return x.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def _numbers(text: str):
    out = []
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text):
        s = m.group(0).replace(",", "")
        try:
            out.append(Decimal(s))
        except Exception:
            pass
    return out


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return ["FIX: " + err]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    low = text.lower()

    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing:
        return fixes

    ok = True
    if not isinstance(obj["policy_number"], str):
        fixes.append("FIX: policy_number must be a string.")
        ok = False
    elif obj["policy_number"] not in text:
        fixes.append("FIX: policy_number must be copied exactly from the input.")
    for key, allowed in (("risk_rating", RATINGS), ("endorsement", ENDORSEMENTS), ("rating_applied", RATINGS_APPLIED)):
        v = obj[key]
        if not isinstance(v, str) or v not in allowed:
            fixes.append("FIX: %s must be one of: %s." % (key, ", ".join(allowed)))
            ok = False
    if not _is_int(obj["new_coverage_limit"]):
        fixes.append("FIX: new_coverage_limit must be a whole number (no quotes, no decimals).")
        ok = False
    if not _is_num(obj["new_premium"]):
        fixes.append("FIX: new_premium must be a number (no quotes, no $).")
        ok = False
    if not ok:
        return fixes

    rating = obj["risk_rating"]
    # rating stated in input
    found = [r for r, ph in RATING_PHRASES.items() if ph in low]
    if len(found) == 1 and found[0] != rating:
        fixes.append("FIX: The input says '%s'; risk_rating must be %s." % (RATING_PHRASES[found[0]], found[0]))

    # table consistency
    if rating == "acceptable":
        if obj["endorsement"] != "none" or obj["rating_applied"] != "none":
            fixes.append("FIX: acceptable risk needs endorsement none and rating_applied none.")
    elif rating == "marginal":
        if obj["endorsement"] == "none":
            fixes.append("FIX: marginal risk needs the endorsement for the hazard (fire/flood/theft).")
        if obj["rating_applied"] != "none":
            fixes.append("FIX: marginal risk needs rating_applied none.")
        hz = [h for h, ws in HAZARD_WORDS.items() if any(w in low for w in ws)]
        if len(hz) == 1 and obj["endorsement"] != HAZARD_ENDORSEMENT[hz[0]]:
            fixes.append("FIX: for a %s hazard the endorsement is %s." % (hz[0], HAZARD_ENDORSEMENT[hz[0]]))
    else:
        if obj["endorsement"] != "none" or obj["rating_applied"] != "surcharge_30":
            fixes.append("FIX: poor risk needs endorsement none and rating_applied surcharge_30.")

    # arithmetic against numbers in the input
    nums = _numbers(text)
    if nums:
        lim_ok = any(int(_rhu(n * LIMIT_FACTOR[rating], "1")) == obj["new_coverage_limit"] for n in nums)
        if not lim_ok:
            fixes.append("FIX: new_coverage_limit is wrong. Multiply the coverage limit by 1 (acceptable), 0.90 (marginal) or 0.75 (poor).")
        prem_ok = any(abs(float(_rhu(n * PREM_FACTOR[rating], "0.01")) - float(obj["new_premium"])) < TOL for n in nums)
        if not prem_ok:
            fixes.append("FIX: new_premium is wrong. Premium stays the same (acceptable, marginal) or is multiplied by 1.30 (poor).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return errors + ["FAIL: expected answer unreadable."]
    obj, err = _parse(output)
    if err:
        return errors + ["FAIL: " + err]
    if set(obj.keys()) != set(expected.keys()):
        errors.append("FAIL: keys differ from expected.")
    for key, exp in expected.items():
        if key not in obj:
            errors.append("FAIL: missing %s." % key)
            continue
        got = obj[key]
        if isinstance(exp, bool):
            if not isinstance(got, bool) or got != exp:
                errors.append("FAIL: %s differs." % key)
        elif isinstance(exp, str):
            if not isinstance(got, str) or got != exp:
                errors.append("FAIL: %s differs from expected." % key)
        elif _is_int(exp) and key == "new_coverage_limit":
            if not _is_int(got) or got != exp:
                errors.append("FAIL: %s differs from expected." % key)
        elif isinstance(exp, (int, float)):
            if not _is_num(got) or abs(float(got) - float(exp)) >= TOL:
                errors.append("FAIL: %s differs from expected." % key)
        else:
            if got != exp:
                errors.append("FAIL: %s differs from expected." % key)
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
