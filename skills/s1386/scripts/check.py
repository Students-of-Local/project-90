#!/usr/bin/env python3
"""Two-layer checker for s1386: CNC program vs specification verification."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_FIELDS = {"length", "diameter", "units"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    for key in ("part_number", "verdict", "discrepancies"):
        if key not in data:
            fixes.append(f"FIX: Missing key '{key}'.")
    if data.get("verdict") not in ("match", "mismatch"):
        fixes.append("FIX: verdict must be 'match' or 'mismatch'.")
    discs = data.get("discrepancies")
    if not isinstance(discs, list):
        fixes.append("FIX: discrepancies must be an array.")
    else:
        for d in discs:
            if not isinstance(d, dict) or d.get("field") not in ALLOWED_FIELDS:
                fixes.append("FIX: each discrepancy needs field length, diameter or units.")
                break
        if data.get("verdict") == "match" and discs:
            fixes.append("FIX: verdict is match but discrepancies is not empty.")
        if data.get("verdict") == "mismatch" and not discs:
            fixes.append("FIX: verdict is mismatch but no discrepancies are listed.")
    return fixes


def _same_num(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) <= 1e-6


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if not isinstance(data.get("part_number"), str) or data["part_number"] != exp["part_number"]:
        errors.append("FAIL: part_number differs from expected.")
    if data.get("verdict") != exp["verdict"]:
        errors.append("FAIL: verdict differs from expected.")
    got = data.get("discrepancies", [])
    want = exp["discrepancies"]
    if len(got) != len(want):
        errors.append("FAIL: discrepancy count differs from expected.")
    else:
        for g, w in zip(got, want):
            if g.get("field") != w["field"]:
                errors.append("FAIL: discrepancy field differs from expected.")
            if not _same_num(g.get("specified"), w["specified"]):
                errors.append("FAIL: specified value differs from expected.")
            if not _same_num(g.get("programmed"), w["programmed"]):
                errors.append("FAIL: programmed value differs from expected.")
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
