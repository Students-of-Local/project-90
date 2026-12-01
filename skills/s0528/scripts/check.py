#!/usr/bin/env python3
"""Two-layer checker for s0528."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_GROUPS = {"control", "treatment"}
ALLOWED_MEASURES = {"mean", "count"}
ALLOWED_FINDINGS = {"treatment_higher", "control_higher", "no_difference"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("title", "table", "finding", "fact_sheet"):
        if key not in data:
            fixes.append(f"FIX: Missing key '{key}'.")
    if fixes:
        return fixes
    if not isinstance(data["title"], str):
        fixes.append("FIX: 'title' must be a string.")
    if not isinstance(data["fact_sheet"], str):
        fixes.append("FIX: 'fact_sheet' must be a string.")
    if data["finding"] not in ALLOWED_FINDINGS:
        fixes.append("FIX: 'finding' must be treatment_higher, control_higher or no_difference.")
    table = data["table"]
    if not isinstance(table, list) or len(table) != 4:
        fixes.append("FIX: 'table' must be a list of exactly four rows.")
        return fixes
    for row in table:
        if not isinstance(row, dict) or set(row) != {"group", "measure", "value"}:
            fixes.append("FIX: Each table row needs exactly group, measure, value.")
            continue
        if row["group"] not in ALLOWED_GROUPS or row["measure"] not in ALLOWED_MEASURES:
            fixes.append("FIX: Use group control/treatment and measure mean/count.")
        if not _is_num(row["value"]):
            fixes.append("FIX: Table values must be JSON numbers, not strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = json.loads(output)
    if data["title"] != exp["title"]:
        errors.append("FAIL: title differs from expected.")
    if data["fact_sheet"] != exp["fact_sheet"]:
        errors.append("FAIL: fact_sheet differs from expected.")
    if data["finding"] != exp["finding"]:
        errors.append("FAIL: finding differs from expected.")
    got = {(r["group"], r["measure"]): r["value"] for r in data["table"]}
    want = {(r["group"], r["measure"]): r["value"] for r in exp["table"]}
    if set(got) != set(want):
        errors.append("FAIL: table rows differ from expected.")
    else:
        for k, v in want.items():
            tol = 0.0005 if isinstance(v, float) else 0.0
            if not _is_num(got[k]) or abs(got[k] - v) > tol or type(got[k]) is bool:
                errors.append(f"FAIL: table value for {k} differs from expected.")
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
