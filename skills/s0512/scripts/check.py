#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_ACCESS = {"direct_download", "api_request", "license_application", "not_available"}
KEYS = ["selected_database", "access_method", "coverage_km2", "resolution_m"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys selected_database, access_method, coverage_km2, resolution_m.")
    if obj.get("access_method") not in ALLOWED_ACCESS:
        fixes.append("FIX: access_method must be one of direct_download, api_request, license_application, not_available.")
    cov = obj.get("coverage_km2")
    if not (isinstance(cov, int) and not isinstance(cov, bool)):
        fixes.append("FIX: coverage_km2 must be an integer.")
    res = obj.get("resolution_m")
    if not (isinstance(res, (int, float)) and not isinstance(res, bool)):
        fixes.append("FIX: resolution_m must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if type(obj["selected_database"]) is not str or obj["selected_database"] != exp["selected_database"]:
        errors.append("FAIL: selected_database mismatch.")
    if type(obj["access_method"]) is not str or obj["access_method"] != exp["access_method"]:
        errors.append("FAIL: access_method mismatch.")
    if type(obj["coverage_km2"]) is not int or obj["coverage_km2"] != exp["coverage_km2"]:
        errors.append("FAIL: coverage_km2 mismatch.")
    if type(obj["resolution_m"]) not in (int, float) or abs(float(obj["resolution_m"]) - float(exp["resolution_m"])) > 1e-9:
        errors.append("FAIL: resolution_m mismatch.")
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
