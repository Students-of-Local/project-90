#!/usr/bin/env python3
"""Two-layer checker for s1080: loan record processing."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = {"current", "delinquent", "paid_off"}
KEYS = ["loan_id", "customer_name", "outstanding_principal", "next_due_date", "status"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    if isinstance(obj.get("next_due_date"), str) and not DATE_RE.match(obj["next_due_date"]):
        fixes.append("FIX: next_due_date must be YYYY-MM-DD.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be one of current, delinquent, paid_off.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, float) or isinstance(ev, int):
            if isinstance(ov, bool) or not isinstance(ov, (int, float)):
                errs.append(f"FAIL: {k} must be a number.")
            elif abs(float(ev) - float(ov)) > 0.005:
                errs.append(f"FAIL: {k} expected {ev}, got {ov}.")
        else:
            if type(ov) is not type(ev) or ov != ev:
                errs.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
    return errs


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
