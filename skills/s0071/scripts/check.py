#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CATEGORIES = ("repair", "preventive_maintenance")
TOL = 0.005


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        data = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be valid JSON with no fences or prose."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    if set(data.keys()) != {"site", "total_cost", "breakdown"}:
        fixes.append("FIX: Use exactly the keys site, total_cost, breakdown.")
    if not isinstance(data.get("site"), str):
        fixes.append("FIX: site must be a string.")
    if not _is_num(data.get("total_cost")):
        fixes.append("FIX: total_cost must be a plain number.")
    bd = data.get("breakdown")
    if not isinstance(bd, list):
        fixes.append("FIX: breakdown must be an array.")
    else:
        cats = []
        for row in bd:
            if not isinstance(row, dict) or set(row.keys()) != {"category", "cost"}:
                fixes.append("FIX: Each breakdown row needs exactly category and cost.")
                continue
            if row["category"] not in CATEGORIES:
                fixes.append("FIX: category must be repair or preventive_maintenance.")
            if not _is_num(row["cost"]):
                fixes.append("FIX: cost must be a plain number.")
            cats.append(row["category"])
        if sorted(cats) != sorted(CATEGORIES):
            fixes.append("FIX: breakdown must contain each category exactly once.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = json.loads(output)
    if type(data["site"]) is not str or data["site"] != exp["site"]:
        errors.append("FAIL: site mismatch.")
    if not _is_num(data["total_cost"]) or abs(float(data["total_cost"]) - exp["total_cost"]) > TOL:
        errors.append("FAIL: total_cost mismatch.")
    exp_map = {r["category"]: r["cost"] for r in exp["breakdown"]}
    got_map = {r["category"]: r["cost"] for r in data["breakdown"]}
    for cat in CATEGORIES:
        g = got_map.get(cat)
        if not _is_num(g) or abs(float(g) - exp_map[cat]) > TOL:
            errors.append(f"FAIL: {cat} cost mismatch.")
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
