#!/usr/bin/env python3
"""Two-layer checker for s0038 (payroll deductions).

Layer 1 (runtime): sees only the input and the answer; shape, types, enums and
arithmetic consistency. Layer 2 (grade): runtime plus comparison with case["expected"].
The reply may hold scratch work lines, but the JSON object must be the last thing.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

NL = chr(10)
ORDER = [
    "employee_name", "filing_status", "retirement_type", "gross_pay",
    "retirement_deferral", "health_premium", "fica_wages", "taxable_wages",
    "federal_withholding", "state_withholding", "social_security_status",
    "social_security", "medicare", "garnishment", "union_dues",
    "total_deductions", "net_pay", "federal_deposit",
]
ENUMS = {
    "filing_status": ("single", "married"),
    "retirement_type": ("traditional", "roth"),
    "social_security_status": ("full", "partial", "none"),
}
TEXT = ("employee_name",)
TOL = 0.005
SUM_TOL = 0.0105


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _load(output: str):
    text = output.strip()
    if not text:
        return None, "Output is empty. Write the work lines, then one JSON object."
    if text.startswith("```"):
        parts = text.split(NL, 1)
        text = parts[1] if len(parts) > 1 else ""
    text = text.strip()
    if text.endswith("```"):
        text = text[:-3].strip()
    dec = json.JSONDecoder()
    err = "No JSON object found. End your reply with one JSON object."
    for i, ch in enumerate(text):
        if ch != "{":
            continue
        if text[:i].rsplit(NL, 1)[-1].strip() != "":
            continue
        try:
            obj, end = dec.raw_decode(text[i:])
        except ValueError:
            err = "The JSON object is not valid JSON (check quotes, commas, braces)."
            continue
        if not isinstance(obj, dict):
            continue
        if text[i + end:].strip():
            err = "There is text after the JSON object. The JSON object must be the last thing."
            continue
        return obj, None
    return None, err


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= SUM_TOL


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _load(output)
    if err:
        return ["FIX: " + err]
    fixes: list[str] = []
    for k in ORDER:
        if k not in obj:
            fixes.append("FIX: missing key %s." % k)
    for k in obj:
        if k not in ORDER:
            fixes.append("FIX: key %s is not allowed; remove it." % k)
    if fixes:
        return fixes
    for k in ORDER:
        v = obj[k]
        if k in TEXT:
            if not isinstance(v, str):
                fixes.append("FIX: %s must be a string." % k)
        elif k in ENUMS:
            if not isinstance(v, str) or v not in ENUMS[k]:
                fixes.append("FIX: %s must be one of %s." % (k, ", ".join(ENUMS[k])))
        else:
            if not _isnum(v):
                fixes.append("FIX: %s must be a plain JSON number (no quotes, no $, no commas)." % k)
    if fixes:
        return fixes
    if isinstance(case_input, str) and obj["employee_name"] not in case_input:
        fixes.append("FIX: employee_name must be copied exactly as printed in the input.")
    g = obj
    if not _close(g["fica_wages"], g["gross_pay"] - g["health_premium"]):
        fixes.append("FIX: fica_wages must equal gross_pay minus health_premium.")
    if g["retirement_type"] == "traditional":
        want = g["fica_wages"] - g["retirement_deferral"]
    else:
        want = g["fica_wages"]
    if not _close(g["taxable_wages"], want):
        fixes.append("FIX: taxable_wages is fica_wages minus the 401(k) deferral only for traditional; for roth it equals fica_wages.")
    total = (g["retirement_deferral"] + g["health_premium"] + g["federal_withholding"]
             + g["state_withholding"] + g["social_security"] + g["medicare"]
             + g["garnishment"] + g["union_dues"])
    if not _close(g["total_deductions"], total):
        fixes.append("FIX: total_deductions must be the sum of the 8 deductions: retirement_deferral, health_premium, federal_withholding, state_withholding, social_security, medicare, garnishment, union_dues.")
    if not _close(g["net_pay"], g["gross_pay"] - g["total_deductions"]):
        fixes.append("FIX: net_pay must equal gross_pay minus total_deductions.")
    dep = g["federal_withholding"] + 2 * g["social_security"] + 2 * g["medicare"]
    if not _close(g["federal_deposit"], dep):
        fixes.append("FIX: federal_deposit must be federal_withholding + 2 x social_security + 2 x medicare.")
    if not _close(g["medicare"], round(g["fica_wages"] * 0.0145 + 1e-9, 2)):
        fixes.append("FIX: medicare must be fica_wages x 0.0145 rounded to cents.")
    if g["social_security_status"] == "none" and abs(g["social_security"]) > SUM_TOL:
        fixes.append("FIX: social_security must be 0.00 when social_security_status is none.")
    if g["social_security_status"] == "full" and not _close(g["social_security"], round(g["fica_wages"] * 0.062 + 1e-9, 2)):
        fixes.append("FIX: with status full, social_security must be fica_wages x 0.062 rounded to cents.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj, _ = _load(output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FAIL: expected answer is unreadable."]
    if not isinstance(expected, dict):
        return ["FAIL: no expected answer."]
    out: list[str] = []
    for k in expected:
        if k not in obj:
            out.append("FAIL: missing %s." % k)
            continue
        want, got = expected[k], obj[k]
        if isinstance(want, str):
            if not isinstance(got, str) or got != want:
                out.append("FAIL: %s is wrong." % k)
        elif _isnum(want):
            if not _isnum(got) or abs(float(got) - float(want)) >= TOL:
                out.append("FAIL: %s is wrong." % k)
        elif got != want:
            out.append("FAIL: %s is wrong." % k)
    for k in obj:
        if k not in expected:
            out.append("FAIL: unexpected key %s." % k)
    return out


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
