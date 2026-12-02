#!/usr/bin/env python3
"""Two-layer checker for s0571."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["client_id", "attendance_rate", "consent_form", "intake_status", "paperwork_complete"]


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
    if not isinstance(obj.get("client_id"), str):
        fixes.append("FIX: client_id must be a string.")
    rate = obj.get("attendance_rate")
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not (0 <= rate <= 100):
        fixes.append("FIX: attendance_rate must be a number between 0 and 100.")
    if obj.get("consent_form") not in ("signed", "missing"):
        fixes.append("FIX: consent_form must be \"signed\" or \"missing\".")
    if obj.get("intake_status") not in ("complete", "incomplete"):
        fixes.append("FIX: intake_status must be \"complete\" or \"incomplete\".")
    if not isinstance(obj.get("paperwork_complete"), bool):
        fixes.append("FIX: paperwork_complete must be true or false.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float):
            if abs(ev - ov) >= 0.05:
                errors.append(f"FAIL: {k} differs from expected.")
        elif ev != ov:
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
