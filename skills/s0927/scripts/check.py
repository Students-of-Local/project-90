#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc.__class__.__name__}). Return only the JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(data, dict) or set(data.keys()) != {"requisition"}:
        return ["FIX: Top level must be an object with only the key 'requisition'."]
    rows = data["requisition"]
    if not isinstance(rows, list):
        return ["FIX: 'requisition' must be an array."]
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row.keys()) != {"item", "quantity", "unit"}:
            fixes.append(f"FIX: Row {i} must have exactly the keys item, quantity, unit.")
            continue
        if not isinstance(row["item"], str) or not isinstance(row["unit"], str):
            fixes.append(f"FIX: Row {i} item and unit must be strings.")
        q = row["quantity"]
        if type(q) is not int or q < 1:
            fixes.append(f"FIX: Row {i} quantity must be an integer of at least 1.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output.strip())
    exp = case["expected"]
    got = data["requisition"]
    want = exp["requisition"]
    if len(got) != len(want):
        return [f"FAIL: expected {len(want)} rows, got {len(got)}."]
    for i, (g, w) in enumerate(zip(got, want)):
        if type(g["quantity"]) is not type(w["quantity"]) or g["quantity"] != w["quantity"]:
            errors.append(f"FAIL: row {i} quantity differs.")
        if type(g["item"]) is not str or g["item"] != w["item"]:
            errors.append(f"FAIL: row {i} item differs.")
        if type(g["unit"]) is not str or g["unit"] != w["unit"]:
            errors.append(f"FAIL: row {i} unit differs.")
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
