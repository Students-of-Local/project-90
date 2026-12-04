#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if output.strip().startswith("```"):
        fixes.append("FIX: Remove markdown fences; output raw JSON only.")
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be one JSON object.")
        return fixes
    for key in ("report_month", "sites", "incidents_by_severity", "peak_link", "peak_utilization_percent"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(obj.get("report_month", ""))):
        fixes.append("FIX: report_month must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: key set differs.")
    if obj.get("report_month") != exp["report_month"]:
        errors.append("FAIL: report_month differs.")
    if obj.get("peak_link") != exp["peak_link"]:
        errors.append("FAIL: peak_link differs.")
    if not isinstance(obj.get("peak_utilization_percent"), (int, float)) or abs(obj["peak_utilization_percent"] - exp["peak_utilization_percent"]) > 1e-6:
        errors.append("FAIL: peak_utilization_percent differs.")
    if obj.get("incidents_by_severity") != exp["incidents_by_severity"]:
        errors.append("FAIL: incidents_by_severity differs.")
    if obj.get("sites") != exp["sites"]:
        errors.append("FAIL: sites differ.")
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
