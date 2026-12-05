#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 0.005


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc.__class__.__name__})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("document_no", "period", "lines", "total"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if isinstance(obj.get("lines"), list):
        for i, ln in enumerate(obj["lines"]):
            if not isinstance(ln, dict) or "account_code" not in ln:
                fixes.append(f"FIX: Line {i} needs an account_code.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj.get("document_no")) is not str or obj["document_no"] != exp["document_no"]:
        errors.append("FAIL: document_no differs.")
    if type(obj.get("period")) is not str or obj["period"] != exp["period"]:
        errors.append("FAIL: period differs.")
    if type(obj.get("total")) not in (int, float) or abs(obj["total"] - exp["total"]) > TOL:
        errors.append("FAIL: total differs.")
    got_lines = obj.get("lines")
    exp_lines = exp["lines"]
    if type(got_lines) is not list or len(got_lines) != len(exp_lines):
        errors.append("FAIL: line count differs.")
        return errors
    for i, (g, e) in enumerate(zip(got_lines, exp_lines)):
        if type(g.get("description")) is not str or g["description"] != e["description"]:
            errors.append(f"FAIL: line {i} description differs.")
        if type(g.get("account_code")) is not str or g["account_code"] != e["account_code"]:
            errors.append(f"FAIL: line {i} account_code differs.")
        if type(g.get("amount")) not in (int, float) or abs(g["amount"] - e["amount"]) > TOL:
            errors.append(f"FAIL: line {i} amount differs.")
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
