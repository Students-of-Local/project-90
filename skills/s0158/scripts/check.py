#!/usr/bin/env python3
"""Two-layer checker for s0158 (logistics record maintenance).

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds hidden checks against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ["record_id", "shipment_date", "quantity", "origin", "destination", "policy_compliant", "violations"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        return None, ["FIX: Remove the markdown fences; output raw JSON only."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    fixes = []
    keys = set(obj.keys())
    missing = [k for k in REQUIRED_KEYS if k not in keys]
    extra = sorted(keys - set(REQUIRED_KEYS))
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {', '.join(extra)}.")
    if fixes:
        return fixes
    if not isinstance(obj["record_id"], str):
        fixes.append("FIX: record_id must be a string.")
    if not isinstance(obj["shipment_date"], str) or not DATE_RE.match(obj["shipment_date"]):
        fixes.append("FIX: shipment_date must be YYYY-MM-DD.")
    q = obj["quantity"]
    if not isinstance(q, int) or isinstance(q, bool):
        fixes.append("FIX: quantity must be an integer, not a string or float.")
    if not isinstance(obj["origin"], str):
        fixes.append("FIX: origin must be a string.")
    if not isinstance(obj["destination"], str):
        fixes.append("FIX: destination must be a string.")
    if not isinstance(obj["policy_compliant"], bool):
        fixes.append("FIX: policy_compliant must be the JSON boolean true or false.")
    v = obj["violations"]
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        fixes.append("FIX: violations must be an array of strings.")
    elif isinstance(obj["policy_compliant"], bool) and obj["policy_compliant"] != (len(v) == 0):
        fixes.append("FIX: policy_compliant must be true exactly when violations is empty.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in REQUIRED_KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong JSON type.")
            continue
        if isinstance(ev, float):
            tol = 0.5 * 10 ** (-len(repr(ev).split(".")[-1])) if "." in repr(ev) else 0.0
            if abs(ev - ov) > tol:
                errors.append(f"FAIL: {k} differs beyond tolerance.")
        elif isinstance(ev, str):
            if ev.strip() != ov.strip():
                errors.append(f"FAIL: {k} does not match expected text.")
        elif isinstance(ev, list):
            if sorted(ev) != sorted(ov):
                errors.append(f"FAIL: {k} does not match expected list.")
        else:
            if ev != ov:
                errors.append(f"FAIL: {k} does not match expected value.")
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
