#!/usr/bin/env python3
"""Two-layer checker for s1312 maintenance record."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KINDS = {"preventive", "corrective", "required_update"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("asset_id", "model", "records", "total_parts_cost"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if isinstance(obj.get("records"), list):
        for i, r in enumerate(obj["records"]):
            if not isinstance(r, dict):
                fixes.append(f"FIX: records[{i}] must be an object.")
                continue
            if r.get("kind") not in KINDS:
                fixes.append(f"FIX: records[{i}].kind must be one of preventive, corrective, required_update.")
            if not isinstance(r.get("parts_cost"), (int, float)) or isinstance(r.get("parts_cost"), bool):
                fixes.append(f"FIX: records[{i}].parts_cost must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj.get("asset_id")) is not str or obj["asset_id"] != exp["asset_id"]:
        errors.append("FAIL: asset_id mismatch.")
    if type(obj.get("model")) is not str or obj["model"] != exp["model"]:
        errors.append("FAIL: model mismatch.")
    if type(obj.get("records")) is not list or len(obj["records"]) != len(exp["records"]):
        errors.append("FAIL: records length mismatch.")
    else:
        for i, (got, want) in enumerate(zip(obj["records"], exp["records"])):
            for f in ("date", "kind", "description"):
                if type(got.get(f)) is not str or got.get(f) != want[f]:
                    errors.append(f"FAIL: records[{i}].{f} mismatch.")
            if type(got.get("parts_cost")) not in (int, float) or abs(float(got["parts_cost"]) - float(want["parts_cost"])) > 0.004:
                errors.append(f"FAIL: records[{i}].parts_cost mismatch.")
    if type(obj.get("total_parts_cost")) not in (int, float) or abs(float(obj["total_parts_cost"]) - float(exp["total_parts_cost"])) > 0.004:
        errors.append("FAIL: total_parts_cost mismatch.")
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
