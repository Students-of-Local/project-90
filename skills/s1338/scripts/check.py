#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["customer", "equipment", "repairs", "total_hours", "parts_used"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if list(data.keys()) != KEYS:
        fixes.append(f"FIX: Keys must be exactly {KEYS} in that order.")
    if not isinstance(data.get("repairs"), list):
        fixes.append("FIX: repairs must be a list.")
    if not isinstance(data.get("parts_used"), list):
        fixes.append("FIX: parts_used must be a list.")
    th = data.get("total_hours")
    if not isinstance(th, (int, float)) or isinstance(th, bool):
        fixes.append("FIX: total_hours must be a number.")
    for p in data.get("parts_used", []) if isinstance(data.get("parts_used"), list) else []:
        q = p.get("quantity") if isinstance(p, dict) else None
        if not isinstance(q, int) or isinstance(q, bool):
            fixes.append("FIX: each parts quantity must be an integer.")
            break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output.strip())
    exp = case["expected"]
    if data.get("customer") != exp["customer"]:
        errors.append("FAIL: customer mismatch.")
    if data.get("equipment") != exp["equipment"]:
        errors.append("FAIL: equipment mismatch.")
    if data.get("repairs") != exp["repairs"]:
        errors.append("FAIL: repairs mismatch.")
    tol = 1e-3
    if abs(float(data["total_hours"]) - float(exp["total_hours"])) > tol:
        errors.append("FAIL: total_hours mismatch.")
    if data.get("parts_used") != exp["parts_used"]:
        errors.append("FAIL: parts_used mismatch.")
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
