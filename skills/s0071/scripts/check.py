#!/usr/bin/env python3
"""Two-layer checker for s0071 (wind farm cost estimate)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CATS = ["preventive_maintenance", "repair", "operations"]
TOP_KEYS = ["site", "items", "preventive_maintenance_total", "repair_total", "operations_total", "grand_total"]
ITEM_KEYS = ["work_order", "category", "estimated_cost"]
TOL = 0.004


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    s = output.strip() if isinstance(output, str) else ""
    if not s:
        return None, ["FIX: Output is empty."]
    if s.startswith("```"):
        return None, ["FIX: Remove the ``` fences; output only the JSON object."]
    try:
        obj = json.loads(s)
    except Exception:
        return None, ["FIX: Output is not valid JSON (one object, nothing before or after it)."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _shape(obj: dict) -> list[str]:
    fixes: list[str] = []
    if set(obj.keys()) != set(TOP_KEYS):
        missing = [k for k in TOP_KEYS if k not in obj]
        extra = [k for k in obj if k not in TOP_KEYS]
        if missing:
            fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
        if extra:
            fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
        return fixes
    if not isinstance(obj["site"], str):
        fixes.append("FIX: site must be a string.")
    for k in TOP_KEYS[2:]:
        if not _isnum(obj[k]):
            fixes.append(f"FIX: {k} must be a number.")
    items = obj["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list.")
        return fixes
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it.keys()) != set(ITEM_KEYS):
            fixes.append(f"FIX: items[{i}] must have exactly the keys work_order, category, estimated_cost.")
            continue
        if not isinstance(it["work_order"], str):
            fixes.append(f"FIX: items[{i}].work_order must be a string.")
        if it["category"] not in CATS:
            fixes.append(f"FIX: items[{i}].category must be one of preventive_maintenance, repair, operations.")
        if not _isnum(it["estimated_cost"]) or it["estimated_cost"] < 0:
            fixes.append(f"FIX: items[{i}].estimated_cost must be a non-negative number.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if obj["site"] not in text:
        fixes.append("FIX: site must be copied exactly from the packet.")
    sums = {c: 0.0 for c in CATS}
    for i, it in enumerate(obj["items"]):
        if it["work_order"] not in text:
            fixes.append(f"FIX: work_order {it['work_order']!r} is not in the packet; copy it exactly.")
        sums[it["category"]] += it["estimated_cost"]
    for c in CATS:
        if abs(sums[c] - obj[c + "_total"]) > 0.005:
            fixes.append(f"FIX: {c}_total must equal the sum of the {c} item costs ({sums[c]:.2f}).")
    grand = obj["preventive_maintenance_total"] + obj["repair_total"] + obj["operations_total"]
    if abs(grand - obj["grand_total"]) > 0.005:
        fixes.append(f"FIX: grand_total must equal the three category totals added ({grand:.2f}).")
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(act.keys()):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _cmp(exp[k], act[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            errs.append(f"FAIL: {path} should be a list of length {len(exp)}.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if act is not exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, (int, float)):
        if not _isnum(act):
            errs.append(f"FAIL: {path} should be a number.")
        elif isinstance(exp, int):
            if float(act) != float(int(act)) or int(act) != exp:
                errs.append(f"FAIL: {path} differs from expected.")
        elif abs(float(act) - float(exp)) > TOL:
            errs.append(f"FAIL: {path} differs from expected.")
    else:
        if act != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    if obj is None:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    _cmp(expected, obj, "answer", errors)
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
