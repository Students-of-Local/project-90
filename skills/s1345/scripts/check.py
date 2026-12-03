#!/usr/bin/env python3
"""Two-layer checker for s1345 project status report."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PHASES = ["planning", "site_survey", "installation", "testing", "closeout"]
KEYS = ["project_name", "site_id", "phase", "percent_complete", "open_items", "next_milestone_date"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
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
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Keys must be exactly {KEYS}.")
    if obj.get("phase") not in PHASES:
        fixes.append("FIX: phase must be one of " + ", ".join(PHASES) + ".")
    pc = obj.get("percent_complete")
    if not (isinstance(pc, (int, float)) and not isinstance(pc, bool) and 0 <= pc <= 100):
        fixes.append("FIX: percent_complete must be a number from 0 to 100 without a percent sign.")
    oi = obj.get("open_items")
    if not (isinstance(oi, int) and not isinstance(oi, bool) and oi >= 0):
        fixes.append("FIX: open_items must be a non-negative integer.")
    d = obj.get("next_milestone_date")
    if not (isinstance(d, str) and len(d) == 10 and d[4] == "-" and d[7] == "-"):
        fixes.append("FIX: next_milestone_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(exp[k], float):
            if abs(obj[k] - exp[k]) > 1e-9:
                errors.append(f"FAIL: {k} differs from expected.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs from expected.")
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
