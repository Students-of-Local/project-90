#!/usr/bin/env python3
"""Two-layer checker for s0071 (wind operations cost estimate)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TOL = 0.005


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc.__class__.__name__}). Return only the JSON object."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != {"items", "total_cost"}:
        fixes.append("FIX: Top level must have exactly the keys items and total_cost.")
    items = obj.get("items")
    if not isinstance(items, list):
        fixes.append("FIX: items must be an array.")
        items = []
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it.keys()) != {"name", "category", "line_cost"}:
            fixes.append(f"FIX: items[{i}] must have exactly name, category, line_cost.")
            continue
        if not isinstance(it["name"], str):
            fixes.append(f"FIX: items[{i}].name must be a string.")
        if it["category"] not in ("repair", "preventive maintenance"):
            fixes.append(f"FIX: items[{i}].category must be 'repair' or 'preventive maintenance'.")
        if not _is_num(it["line_cost"]):
            fixes.append(f"FIX: items[{i}].line_cost must be a number, not a string.")
    if not _is_num(obj.get("total_cost")):
        fixes.append("FIX: total_cost must be a number.")
    elif items and all(isinstance(it, dict) and _is_num(it.get("line_cost")) for it in items):
        s = round(sum(it["line_cost"] for it in items), 2)
        if abs(s - obj["total_cost"]) > TOL:
            fixes.append(f"FIX: total_cost should equal the sum of line_cost values ({s}).")
    return fixes


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if type(obj["total_cost"]) is not type(exp["total_cost"]):
        errors.append("FAIL: total_cost has wrong JSON type.")
    elif abs(obj["total_cost"] - exp["total_cost"]) > TOL:
        errors.append("FAIL: total_cost differs from expected.")
    if type(obj["items"]) is not list or len(obj["items"]) != len(exp["items"]):
        errors.append("FAIL: items length differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(obj["items"], exp["items"])):
        if type(g["name"]) is not str or _norm(g["name"]) != _norm(e["name"]):
            errors.append(f"FAIL: items[{i}].name differs from expected.")
        if g["category"] != e["category"]:
            errors.append(f"FAIL: items[{i}].category differs from expected.")
        if type(g["line_cost"]) is not type(e["line_cost"]):
            errors.append(f"FAIL: items[{i}].line_cost has wrong JSON type.")
        elif abs(g["line_cost"] - e["line_cost"]) > TOL:
            errors.append(f"FAIL: items[{i}].line_cost differs from expected.")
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
