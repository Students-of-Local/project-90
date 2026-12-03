#!/usr/bin/env python3
"""Two-layer checker for s1319 repair bills and shop records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["record_id", "customer", "labor_hours", "labor_total", "parts_total",
        "expense_total", "tax_total", "grand_total", "status"]
MONEY = ["labor_total", "parts_total", "expense_total", "tax_total", "grand_total"]
STATUSES = {"billable", "warranty", "disputed"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {', '.join(extra)}.")
    for k in MONEY + ["labor_hours"]:
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be billable, warranty, or disputed.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in KEYS:
        if k not in exp:
            continue
        if k in ("record_id", "customer", "status"):
            if obj[k] != exp[k]:
                errors.append(f"FAIL: {k} expected {exp[k]!r}, got {obj[k]!r}.")
        else:
            tol = 0.005
            if not _is_num(obj[k]) or abs(float(obj[k]) - float(exp[k])) > tol:
                errors.append(f"FAIL: {k} expected {exp[k]}, got {obj[k]}.")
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
