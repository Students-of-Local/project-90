#!/usr/bin/env python3
"""Two-layer checker for s0221: audit findings report."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

SEVERITIES = ["high", "medium", "low"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except (json.JSONDecodeError, ValueError) as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Reply with one JSON object only."


def _num_eq(a: Any, b: Any) -> bool:
    if type(a) is bool or type(b) is bool:
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=0.004)


def _int_eq(a: Any, b: Any) -> bool:
    return type(a) is int and type(b) is int and a == b


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("report_title", "total_findings", "total_amount", "by_severity"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    bs = obj.get("by_severity")
    if isinstance(bs, list):
        got = [r.get("severity") for r in bs if isinstance(r, dict)]
        if got != SEVERITIES:
            fixes.append("FIX: by_severity must list high, medium, low in that order.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    if not isinstance(obj.get("report_title"), str) or obj["report_title"] != exp["report_title"]:
        errors.append("FAIL: report_title mismatch.")
    if not _int_eq(obj.get("total_findings"), exp["total_findings"]):
        errors.append("FAIL: total_findings mismatch.")
    if not _num_eq(obj.get("total_amount"), exp["total_amount"]):
        errors.append("FAIL: total_amount mismatch.")
    got_rows = obj.get("by_severity") or []
    exp_rows = exp["by_severity"]
    if len(got_rows) != len(exp_rows):
        errors.append("FAIL: by_severity length mismatch.")
    else:
        for g, e in zip(got_rows, exp_rows):
            if not isinstance(g, dict) or g.get("severity") != e["severity"]:
                errors.append("FAIL: by_severity severity mismatch.")
                break
            if not _int_eq(g.get("count"), e["count"]):
                errors.append(f"FAIL: count mismatch for {e['severity']}.")
            if not _num_eq(g.get("amount"), e["amount"]):
                errors.append(f"FAIL: amount mismatch for {e['severity']}.")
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
