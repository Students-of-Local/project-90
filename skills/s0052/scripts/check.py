#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ALLOWED_CATS = ["personnel", "supplies", "travel", "overhead"]
KEYS = ["study", "total_budget", "total_disbursed", "remaining", "categories"]


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object with no fences or prose."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys study, total_budget, total_disbursed, remaining, categories.")
    if not isinstance(obj.get("study"), str):
        fixes.append("FIX: study must be a string.")
    for k in ("total_budget", "total_disbursed", "remaining"):
        if not _is_num(obj.get(k)):
            fixes.append(f"FIX: {k} must be a number.")
    cats = obj.get("categories")
    if not isinstance(cats, list):
        fixes.append("FIX: categories must be an array.")
    else:
        for c in cats:
            if not isinstance(c, dict) or set(c.keys()) != {"category", "budgeted", "disbursed", "percent_used"}:
                fixes.append("FIX: each category needs exactly category, budgeted, disbursed, percent_used.")
                break
            if c["category"] not in ALLOWED_CATS:
                fixes.append("FIX: category must be personnel, supplies, travel, or overhead.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = _parse(output)
    if got == exp:
        return []
    # strict type-aware comparison of each field
    if got["study"] != exp["study"] or type(got["study"]) is not str:
        errors.append("FAIL: study differs.")
    for k in ("total_budget", "total_disbursed", "remaining"):
        if not math.isclose(float(got[k]), float(exp[k]), rel_tol=0, abs_tol=0.005):
            errors.append(f"FAIL: {k} differs.")
    if len(got["categories"]) != len(exp["categories"]):
        errors.append("FAIL: category count differs.")
    else:
        for g, e in zip(got["categories"], exp["categories"]):
            if g.get("category") != e["category"]:
                errors.append("FAIL: category name differs.")
            for k in ("budgeted", "disbursed", "percent_used"):
                if not math.isclose(float(g[k]), float(e[k]), rel_tol=0, abs_tol=0.005):
                    errors.append(f"FAIL: {k} differs for {e['category']}.")
    if not errors:
        errors.append("FAIL: output differs from expected.")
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
