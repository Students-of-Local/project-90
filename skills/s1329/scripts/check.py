#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("unit_id", "service_date", "test_results", "material_usage", "total_material_quantity", "repairs_made"):
        if key not in obj:
            fixes.append(f"FIX: Missing key `{key}`.")
    if isinstance(obj.get("service_date"), str) and len(obj["service_date"]) != 10:
        fixes.append("FIX: service_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if type(got) is not dict:
        return ["FAIL: top level must be an object"]
    if set(got.keys()) != set(exp.keys()):
        return ["FAIL: key set differs"]
    for k in exp:
        if type(got[k]) is not type(exp[k]):
            return [f"FAIL: type of {k} differs"]
    if got != exp:
        return ["FAIL: answer differs from expected"]
    return []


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
