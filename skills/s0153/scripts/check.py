#!/usr/bin/env python3
"""Two-layer checker for skill s0153."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be one JSON object.")
        return fixes
    for key in ("project", "base_total", "projected_total", "period_costs"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    return fixes


def _same_number(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=0.005)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if not isinstance(obj.get("project"), str) or obj["project"] != exp["project"]:
        errors.append("FAIL: project mismatch.")
    if not _same_number(obj.get("base_total"), exp["base_total"]):
        errors.append("FAIL: base_total mismatch.")
    if not _same_number(obj.get("projected_total"), exp["projected_total"]):
        errors.append("FAIL: projected_total mismatch.")
    pc = obj.get("period_costs")
    epc = exp["period_costs"]
    if not isinstance(pc, list) or len(pc) != len(epc):
        errors.append("FAIL: period_costs length mismatch.")
    else:
        for got, want in zip(pc, epc):
            if not isinstance(got, dict) or got.get("period") != want["period"] or isinstance(got.get("period"), bool) or not _same_number(got.get("cost"), want["cost"]):
                errors.append("FAIL: period_costs entry mismatch.")
                break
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
