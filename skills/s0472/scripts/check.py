#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("report_title", "summary_statistic", "chart"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    stat = obj.get("summary_statistic")
    if not isinstance(stat, dict) or set(stat) != {"label", "value"}:
        fixes.append("FIX: summary_statistic must have exactly label and value.")
    elif not isinstance(stat["value"], (int, float)) or isinstance(stat["value"], bool):
        fixes.append("FIX: summary_statistic.value must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("report_title") != exp["report_title"]:
        errors.append("FAIL: report_title differs.")
    if obj["summary_statistic"]["label"] != exp["summary_statistic"]["label"]:
        errors.append("FAIL: statistic label differs.")
    ev = exp["summary_statistic"]["value"]
    gv = obj["summary_statistic"]["value"]
    if type(gv) is not type(ev) and not (isinstance(gv, (int, float)) and isinstance(ev, (int, float))):
        errors.append("FAIL: statistic value type differs.")
    elif abs(float(gv) - float(ev)) > 1e-6:
        errors.append("FAIL: statistic value differs.")
    if obj["chart"] != exp["chart"]:
        errors.append("FAIL: chart differs.")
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
