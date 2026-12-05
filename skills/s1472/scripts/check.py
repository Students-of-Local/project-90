#!/usr/bin/env python3
"""Two-layer checker for s1472 railroad incident report."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["kind", "yard", "train_symbol", "date", "duration_minutes", "delay_minutes", "report_summary"]
KINDS = {"accident", "unscheduled_stop", "delay"}
SUMMARY = {
    "accident": "Accident report prepared.",
    "unscheduled_stop": "Unscheduled stop report prepared.",
    "delay": "Delay report prepared.",
}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys: " + ", ".join(KEYS) + ".")
    if obj.get("kind") not in KINDS:
        fixes.append("FIX: kind must be accident, unscheduled_stop, or delay.")
    elif obj.get("report_summary") != SUMMARY[obj["kind"]]:
        fixes.append("FIX: report_summary must match kind.")
    if not isinstance(obj.get("duration_minutes"), int) or isinstance(obj.get("duration_minutes"), bool):
        fixes.append("FIX: duration_minutes must be an integer.")
    if not isinstance(obj.get("delay_minutes"), int) or isinstance(obj.get("delay_minutes"), bool):
        fixes.append("FIX: delay_minutes must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp.get(k), obj.get(k)
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} wrong type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs.")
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
