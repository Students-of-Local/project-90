#!/usr/bin/env python3
"""Two-layer checker for s0958: keep records of purchases, sales, and requisitions."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TYPES = ("purchase", "sale", "requisition")


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object with keys store, counts, totals."]
    if set(data.keys()) != {"store", "counts", "totals"}:
        fixes.append("FIX: Output must have exactly the keys store, counts, totals.")
    if not isinstance(data.get("store"), str):
        fixes.append("FIX: store must be a string copied from the input.")
    counts = data.get("counts")
    if not isinstance(counts, dict) or set(counts.keys()) != set(TYPES):
        fixes.append("FIX: counts must have keys purchase, sale, requisition.")
    else:
        for t in TYPES:
            if not _is_int(counts[t]) or counts[t] < 0:
                fixes.append(f"FIX: counts.{t} must be a non-negative integer.")
    totals = data.get("totals")
    if not isinstance(totals, dict) or set(totals.keys()) != set(TYPES):
        fixes.append("FIX: totals must have keys purchase, sale, requisition.")
    else:
        for t in TYPES:
            if not _is_num(totals[t]):
                fixes.append(f"FIX: totals.{t} must be a plain number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if data["store"] != exp["store"]:
        errors.append("FAIL: store does not match expected.")
    for t in TYPES:
        if data["counts"][t] != exp["counts"][t]:
            errors.append(f"FAIL: counts.{t} mismatch.")
        tol = max(abs(exp["totals"][t]), 1.0) * 1e-6
        if abs(data["totals"][t] - exp["totals"][t]) > tol:
            errors.append(f"FAIL: totals.{t} mismatch.")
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
