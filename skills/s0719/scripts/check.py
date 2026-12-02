#!/usr/bin/env python3
"""Two-layer checker for s0719 (supervisor notification of major AV repairs).

Layer 1 (runtime): sees only input and answer; prints FIX: lines.
Layer 2 (grade): runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

PRIORITIES = ("immediate", "standard", "none")
TOP_KEYS = {"supervisor", "notify_supervisor", "major_count", "major_cost_total", "items"}
ITEM_KEYS = {"equipment", "asset_tag", "major_repair", "priority"}
TOL = 0.001


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _bad_constant(c: str):
    raise ValueError(c)


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    try:
        obj = json.loads(output, parse_constant=_bad_constant)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Reply with only one JSON object, no ``` fences, no extra text."]
    return obj, []


def _structure(obj: Any, text: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    keys = set(obj.keys())
    for k in sorted(TOP_KEYS - keys):
        fixes.append(f"FIX: Missing key '{k}'.")
    for k in sorted(keys - TOP_KEYS):
        fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    if not isinstance(obj["supervisor"], str):
        fixes.append("FIX: 'supervisor' must be a string.")
    elif obj["supervisor"] not in text:
        fixes.append("FIX: 'supervisor' must be copied exactly from the input.")
    if not isinstance(obj["notify_supervisor"], bool):
        fixes.append("FIX: 'notify_supervisor' must be true or false (no quotes).")
    if not _is_int(obj["major_count"]) or obj["major_count"] < 0:
        fixes.append("FIX: 'major_count' must be a whole number 0 or more.")
    total = obj["major_cost_total"]
    if not _is_num(total) or not math.isfinite(total) or total < 0:
        fixes.append("FIX: 'major_cost_total' must be a plain number 0 or more (no $, no commas, not a string).")
    items = obj["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: 'items' must be a non-empty list with one entry per log line.")
        return fixes
    majors = 0
    for i, it in enumerate(items):
        tag = f"items[{i}]"
        if not isinstance(it, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        ik = set(it.keys())
        for k in sorted(ITEM_KEYS - ik):
            fixes.append(f"FIX: {tag} is missing key '{k}'.")
        for k in sorted(ik - ITEM_KEYS):
            fixes.append(f"FIX: {tag} has unknown key '{k}'; remove it.")
        if ITEM_KEYS != ik:
            continue
        for k in ("equipment", "asset_tag"):
            if not isinstance(it[k], str):
                fixes.append(f"FIX: {tag}.{k} must be a string.")
            elif it[k] not in text:
                fixes.append(f"FIX: {tag}.{k} must be copied exactly from the log.")
        if not isinstance(it["major_repair"], bool):
            fixes.append(f"FIX: {tag}.major_repair must be true or false (no quotes).")
            continue
        if not isinstance(it["priority"], str) or it["priority"] not in PRIORITIES:
            fixes.append(f"FIX: {tag}.priority must be one of immediate, standard, none.")
            continue
        if it["major_repair"] != (it["priority"] != "none"):
            fixes.append(f"FIX: {tag}.major_repair must be true exactly when priority is immediate or standard.")
        if it["major_repair"]:
            majors += 1
    if not fixes:
        if obj["major_count"] != majors:
            fixes.append(f"FIX: 'major_count' must equal the number of items with major_repair true ({majors}).")
        if obj["notify_supervisor"] != (majors > 0):
            fixes.append("FIX: 'notify_supervisor' must be true exactly when major_count is 1 or more.")
        if majors == 0 and obj["major_cost_total"] != 0:
            fixes.append("FIX: 'major_cost_total' must be 0 when no item is major.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    return _structure(obj, text)


def _diff(a: Any, b: Any, path: str, out: list[str]) -> None:
    if isinstance(b, bool):
        if not isinstance(a, bool) or a != b:
            out.append(f"FAIL: {path} should be {json.dumps(b)}.")
    elif isinstance(b, int):
        if not _is_int(a) or a != b:
            out.append(f"FAIL: {path} should be {b}.")
    elif isinstance(b, float):
        if not _is_num(a) or not math.isfinite(a) or abs(a - b) > TOL:
            out.append(f"FAIL: {path} should be {b}.")
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            out.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            out.append(f"FAIL: {path} has the wrong keys.")
            return
        for k in b:
            _diff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            out.append(f"FAIL: {path} should have {len(b)} entries.")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out)
    else:
        if a != b:
            out.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, perr = _parse(output)
    if perr:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    diffs: list[str] = []
    _diff(obj, expected, "answer", diffs)
    return errors + diffs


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
