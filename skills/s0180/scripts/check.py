#!/usr/bin/env python3
"""Two-layer checker for s0180."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NAMES = ["complaint_rate", "on_time_inspection_percent", "deviation_count"]
STATUSES = {"meets_target", "below_target"}


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict) or set(data.keys()) != {"metrics"}:
        return ["FIX: Output must be a JSON object with only the key metrics."]
    metrics = data["metrics"]
    if not isinstance(metrics, list) or len(metrics) != 3:
        return ["FIX: metrics must be an array of exactly three objects."]
    for i, (m, name) in enumerate(zip(metrics, NAMES)):
        if not isinstance(m, dict) or set(m.keys()) != {"metric_name", "value", "status"}:
            fixes.append(f"FIX: metrics[{i}] must have exactly metric_name, value, status.")
            continue
        if m["metric_name"] != name:
            fixes.append(f"FIX: metrics[{i}].metric_name must be {name}.")
        if type(m["value"]) not in (int, float):
            fixes.append(f"FIX: metrics[{i}].value must be a number.")
        if m["status"] not in STATUSES:
            fixes.append(f"FIX: metrics[{i}].status must be meets_target or below_target.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = _parse(output)
    if got != exp:
        for i, (g, e) in enumerate(zip(got["metrics"], exp["metrics"])):
            if type(g["value"]) is not type(e["value"]) or abs(float(g["value"]) - float(e["value"])) > 0.005:
                errors.append(f"FAIL: metrics[{i}].value expected {e['value']}, got {g['value']}.")
            if g["status"] != e["status"]:
                errors.append(f"FAIL: metrics[{i}].status expected {e['status']}, got {g['status']}.")
        if not errors:
            errors.append("FAIL: output differs from expected.")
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
