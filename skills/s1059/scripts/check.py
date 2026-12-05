#!/usr/bin/env python3
"""Two-layer checker for s1059 (check record for a utility, tax or vendor payment)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FIELDS = ["payee", "payment_category", "invoice_number", "base_amount", "discount_amount", "late_fee", "amount_due", "check_date"]
NUM_FIELDS = ["base_amount", "discount_amount", "late_fee", "amount_due"]
CATS = {"utility", "tax", "vendor"}


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be one JSON object with no markdown fences."]
    missing = [k for k in FIELDS if k not in obj]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    extra = [k for k in obj if k not in FIELDS]
    if extra:
        fixes.append(f"FIX: Remove extra keys: {', '.join(extra)}.")
    for k in NUM_FIELDS:
        v = obj.get(k)
        if k in obj and (isinstance(v, bool) or not isinstance(v, (int, float))):
            fixes.append(f"FIX: {k} must be a JSON number, not a string or boolean.")
    if obj.get("payment_category") not in CATS:
        fixes.append("FIX: payment_category must be one of utility, tax, vendor.")
    if not isinstance(obj.get("check_date"), str) or not DATE_RE.match(obj.get("check_date", "")):
        fixes.append("FIX: check_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in FIELDS:
        if k not in exp:
            continue
        ev, gv = exp[k], obj.get(k)
        if isinstance(ev, bool) or isinstance(gv, bool):
            if ev != gv:
                errors.append(f"FAIL: {k} expected {ev!r}, got {gv!r}.")
        elif isinstance(ev, (int, float)):
            if not isinstance(gv, (int, float)) or abs(float(gv) - float(ev)) > 0.004:
                errors.append(f"FAIL: {k} expected {ev}, got {gv}.")
        elif ev != gv:
            errors.append(f"FAIL: {k} expected {ev!r}, got {gv!r}.")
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
