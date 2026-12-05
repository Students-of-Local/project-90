#!/usr/bin/env python3
"""Two-layer checker for s0593 (accept/reject recommendation on a claim or compromise settlement)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "claim_number",
    "item_type",
    "filed_on_time",
    "coverage",
    "documentation",
    "settlement_in_precedent_range",
    "recommendation",
    "basis",
    "recommended_amount",
]
ENUMS = {
    "item_type": ["claim", "compromise_settlement"],
    "filed_on_time": ["yes", "no"],
    "coverage": ["covered", "excluded"],
    "documentation": ["complete", "incomplete"],
    "settlement_in_precedent_range": ["yes", "no", "not_applicable"],
    "recommendation": ["accept", "reject"],
    "basis": ["untimely", "not_covered", "unsupported", "outside_precedent_range", "meets_requirements"],
}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def _load(output: str):
    text = (output or "").strip()
    if not text:
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Reply with only one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object with the 9 required keys."]
    return obj, []


def _structure(obj: dict) -> list[str]:
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    if not isinstance(obj["claim_number"], str) or not obj["claim_number"]:
        fixes.append("FIX: claim_number must be a non-empty string copied from the file.")
    for k, allowed in ENUMS.items():
        v = obj[k]
        if not isinstance(v, str) or v not in allowed:
            fixes.append(f"FIX: '{k}' must be one of {allowed}.")
    amt = obj["recommended_amount"]
    if not _is_int(amt) or int(amt) < 0:
        fixes.append("FIX: recommended_amount must be a whole number of dollars (0 or more), with no quotes, commas or $.")
    if fixes:
        return fixes
    item = obj["item_type"]
    rng = obj["settlement_in_precedent_range"]
    if item == "claim" and rng != "not_applicable":
        fixes.append("FIX: For a claim, settlement_in_precedent_range must be not_applicable.")
    if item == "compromise_settlement" and rng == "not_applicable":
        fixes.append("FIX: For a compromise settlement, settlement_in_precedent_range must be yes or no.")
    if obj["filed_on_time"] == "no":
        basis = "untimely"
    elif obj["coverage"] == "excluded":
        basis = "not_covered"
    elif obj["documentation"] == "incomplete":
        basis = "unsupported"
    elif rng == "no":
        basis = "outside_precedent_range"
    else:
        basis = "meets_requirements"
    if obj["basis"] != basis:
        fixes.append(f"FIX: With your own checks the basis must be '{basis}' (first failing test in order: filed_on_time, coverage, documentation, settlement range).")
    rec = "accept" if basis == "meets_requirements" else "reject"
    if obj["recommendation"] != rec:
        fixes.append(f"FIX: recommendation must be '{rec}' when basis is '{basis}'.")
    amt = int(amt)
    if rec == "reject" and amt != 0:
        fixes.append("FIX: recommended_amount must be 0 when rejecting.")
    if rec == "accept" and amt <= 0:
        fixes.append("FIX: recommended_amount must be above 0 when accepting.")
    return fixes


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def _grounded(case_input: Any, obj: dict) -> list[str]:
    text = _input_text(case_input)
    fixes: list[str] = []
    cn = obj.get("claim_number")
    if isinstance(cn, str) and cn not in text:
        fixes.append("FIX: claim_number must be copied character for character from the file.")
    amt = obj.get("recommended_amount")
    if _is_int(amt) and int(amt) > 0:
        flat = re.sub(r"(?<=\d)[,\s](?=\d)", "", text)
        if str(int(amt)) not in flat:
            fixes.append("FIX: recommended_amount must be a dollar figure from the file (the claimed amount or the cap, whichever is smaller, for a claim; the settlement amount for a settlement). Keep every digit.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _load(output)
    if errs:
        return errs
    fixes = _structure(obj)
    if fixes:
        return fixes
    return _grounded(case_input, obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, errs = _load(output)
    if errs:
        return [e.replace("FIX:", "FAIL:", 1) for e in errs]
    errors = [e.replace("FIX:", "FAIL:", 1) for e in _structure(obj)]
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            exp = None
    if not isinstance(exp, dict):
        errors.append("FAIL: case has no expected answer.")
        return errors
    for k in KEYS:
        if k not in obj:
            continue
        v = obj[k]
        ev = exp.get(k)
        if k == "recommended_amount":
            if not _is_int(v) or not _is_int(ev) or int(v) != int(ev):
                errors.append(f"FAIL: {k} is {v!r}, expected {ev!r}.")
        else:
            if not isinstance(v, str) or v != ev:
                errors.append(f"FAIL: {k} is {v!r}, expected {ev!r}.")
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
