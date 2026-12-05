#!/usr/bin/env python3
"""Two-layer checker for s0823: vertex-distance lens power correction."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIELDS = ["patient_name", "eye", "corrected_sphere", "corrected_cylinder", "corrected_axis"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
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
    for key in FIELDS:
        if key not in obj:
            fixes.append(f"FIX: Missing field {key}.")
    extra = set(obj) - set(FIELDS)
    if extra:
        fixes.append(f"FIX: Remove extra fields {sorted(extra)}.")
    if obj.get("eye") not in ("OD", "OS"):
        fixes.append("FIX: eye must be OD or OS.")
    ax = obj.get("corrected_axis")
    if not (type(ax) is int and 0 <= ax <= 180):
        fixes.append("FIX: corrected_axis must be an integer 0-180.")
    for key in ("corrected_sphere", "corrected_cylinder"):
        v = obj.get(key)
        if not (isinstance(v, (int, float)) and not isinstance(v, bool)):
            fixes.append(f"FIX: {key} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["patient_name"] != exp["patient_name"]:
        errors.append("FAIL: patient_name differs from expected.")
    if obj["eye"] != exp["eye"]:
        errors.append("FAIL: eye differs from expected.")
    if abs(float(obj["corrected_sphere"]) - float(exp["corrected_sphere"])) > 0.005:
        errors.append("FAIL: corrected_sphere outside tolerance.")
    if abs(float(obj["corrected_cylinder"]) - float(exp["corrected_cylinder"])) > 0.005:
        errors.append("FAIL: corrected_cylinder outside tolerance.")
    if obj["corrected_axis"] != exp["corrected_axis"]:
        errors.append("FAIL: corrected_axis differs from expected.")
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
