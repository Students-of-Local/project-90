#!/usr/bin/env python3
"""Deterministic two-layer checker for s0170 (results summary report).

Layer 1 (check_runtime): sees only input and candidate output.
Layer 2 (check_grade): adds comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUS = {"met", "exceeded", "missed"}
CATEGORY = {"operational", "financial", "accomplishment"}
OVERALL = {"met", "exceeded", "missed", "mixed"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def _num_eq(a, b):
    if type(a) is bool or type(b) is bool:
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 1e-9


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != {"period", "items", "overall"}:
        fixes.append("FIX: Top-level keys must be exactly period, items, overall.")
    if not isinstance(obj.get("period"), str):
        fixes.append("FIX: period must be a string.")
    if not isinstance(obj.get("items"), list):
        fixes.append("FIX: items must be an array.")
    else:
        for i, it in enumerate(obj["items"]):
            if not isinstance(it, dict) or set(it.keys()) != {"name", "category", "target", "actual", "status"}:
                fixes.append(f"FIX: items[{i}] must have exactly name, category, target, actual, status.")
                continue
            if it["category"] not in CATEGORY:
                fixes.append(f"FIX: items[{i}].category must be operational, financial, or accomplishment.")
            if it["status"] not in STATUS:
                fixes.append(f"FIX: items[{i}].status must be met, exceeded, or missed.")
            for k in ("target", "actual"):
                v = it[k]
                if type(v) is bool or not isinstance(v, (int, float)):
                    fixes.append(f"FIX: items[{i}].{k} must be a number.")
    if obj.get("overall") not in OVERALL:
        fixes.append("FIX: overall must be met, exceeded, missed, or mixed.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if type(got["period"]) is not str or got["period"] != exp["period"]:
        errors.append("FAIL: period differs from expected.")
    if type(got["overall"]) is not str or got["overall"] != exp["overall"]:
        errors.append("FAIL: overall differs from expected.")
    if not isinstance(got["items"], list) or len(got["items"]) != len(exp["items"]):
        errors.append("FAIL: items length differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(got["items"], exp["items"])):
        for k in ("name", "category", "status"):
            if type(g[k]) is not str or g[k] != e[k]:
                errors.append(f"FAIL: items[{i}].{k} differs from expected.")
        for k in ("target", "actual"):
            if not _num_eq(g[k], e[k]):
                errors.append(f"FAIL: items[{i}].{k} differs from expected.")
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
