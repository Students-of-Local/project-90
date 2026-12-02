#!/usr/bin/env python3
"""Two-layer checker for s1084 customer statement correspondence."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KINDS = {"overcharge", "undercharge", "duplicate_payment", "none"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e}). Return one JSON object only, no fences."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    required = {"addressee", "account_number", "statement_date", "discrepancy_kind",
                "discrepancy_amount", "outstanding_total", "outstanding_items"}
    missing = required - set(obj)
    extra = set(obj) - required
    if missing:
        fixes.append(f"FIX: Missing keys: {sorted(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if isinstance(obj.get("statement_date"), str) and not DATE_RE.match(obj["statement_date"]):
        fixes.append("FIX: statement_date must be YYYY-MM-DD.")
    if obj.get("discrepancy_kind") not in KINDS:
        fixes.append("FIX: discrepancy_kind must be overcharge, undercharge, duplicate_payment, or none.")
    for k in ("discrepancy_amount", "outstanding_total"):
        v = obj.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
            fixes.append(f"FIX: {k} must be a finite number.")
    items = obj.get("outstanding_items")
    if not isinstance(items, list):
        fixes.append("FIX: outstanding_items must be an array.")
    else:
        for i, it in enumerate(items):
            if not isinstance(it, dict) or set(it) != {"reference", "amount"}:
                fixes.append(f"FIX: outstanding_items[{i}] must have exactly reference and amount.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    for k in ("addressee", "account_number", "statement_date", "discrepancy_kind"):
        if type(got[k]) is not str or got[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
    for k in ("discrepancy_amount", "outstanding_total"):
        if type(got[k]) not in (int, float) or not math.isclose(got[k], exp[k], rel_tol=0, abs_tol=0.005):
            errors.append(f"FAIL: {k} mismatch.")
    if not isinstance(got["outstanding_items"], list) or len(got["outstanding_items"]) != len(exp["outstanding_items"]):
        errors.append("FAIL: outstanding_items length mismatch.")
    else:
        for g, e in zip(got["outstanding_items"], exp["outstanding_items"]):
            if type(g.get("reference")) is not str or g["reference"] != e["reference"]:
                errors.append("FAIL: item reference mismatch.")
            if type(g.get("amount")) not in (int, float) or not math.isclose(g["amount"], e["amount"], rel_tol=0, abs_tol=0.005):
                errors.append("FAIL: item amount mismatch.")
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
