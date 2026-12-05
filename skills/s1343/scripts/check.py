#!/usr/bin/env python3
"""Two-layer checker for s1343: watch and clock repair records."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

WORK_TYPES = ["wristwatch", "pocket watch", "mantel clock", "wall clock", "grandfather clock"]
WORK_DONE = ["movement overhaul", "crystal replacement", "battery replacement", "mainspring replacement", "cleaning and oiling"]
TOP_KEYS = ["shop", "counts_by_type", "repairs"]
ITEM_KEYS = ["ticket_no", "timepiece_type", "model_no", "serial_no", "work_performed", "charge_dollars"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return only the JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if sorted(obj.keys()) != sorted(TOP_KEYS):
        fixes.append(f"FIX: Top-level keys must be exactly {TOP_KEYS}.")
    if not isinstance(obj.get("shop"), str):
        fixes.append("FIX: `shop` must be a string.")
    counts = obj.get("counts_by_type")
    if not isinstance(counts, dict) or sorted(counts.keys()) != sorted(WORK_TYPES):
        fixes.append(f"FIX: `counts_by_type` must have exactly the keys {WORK_TYPES}.")
    elif not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in counts.values()):
        fixes.append("FIX: Every count in `counts_by_type` must be a non-negative integer.")
    repairs = obj.get("repairs")
    if not isinstance(repairs, list):
        fixes.append("FIX: `repairs` must be an array.")
        return fixes
    for i, r in enumerate(repairs):
        if not isinstance(r, dict) or sorted(r.keys()) != sorted(ITEM_KEYS):
            fixes.append(f"FIX: repairs[{i}] must have exactly the keys {ITEM_KEYS}.")
            continue
        for k in ("ticket_no", "model_no", "serial_no"):
            if not isinstance(r[k], str):
                fixes.append(f"FIX: repairs[{i}].{k} must be a string.")
        if r["timepiece_type"] not in WORK_TYPES:
            fixes.append(f"FIX: repairs[{i}].timepiece_type must be one of {WORK_TYPES}.")
        if r["work_performed"] not in WORK_DONE:
            fixes.append(f"FIX: repairs[{i}].work_performed must be one of {WORK_DONE}.")
        if not _is_num(r["charge_dollars"]) or r["charge_dollars"] < 0:
            fixes.append(f"FIX: repairs[{i}].charge_dollars must be a non-negative number with no $ or commas.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    if obj["shop"] != exp["shop"]:
        errors.append(f"FAIL: shop should be {exp['shop']!r}.")
    if obj["counts_by_type"] != exp["counts_by_type"]:
        errors.append("FAIL: counts_by_type does not match the repairs.")
    if len(obj["repairs"]) != len(exp["repairs"]):
        errors.append("FAIL: wrong number of repair entries.")
        return errors
    for i, (got, want) in enumerate(zip(obj["repairs"], exp["repairs"])):
        for k in ITEM_KEYS:
            if k == "charge_dollars":
                if not _is_num(got[k]) or abs(float(got[k]) - float(want[k])) > 1e-9:
                    errors.append(f"FAIL: repairs[{i}].charge_dollars should be {want[k]}.")
            elif got[k] != want[k]:
                errors.append(f"FAIL: repairs[{i}].{k} should be {want[k]!r}.")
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
