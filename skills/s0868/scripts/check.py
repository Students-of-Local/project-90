#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPORT_TYPES = {"operative", "discharge_summary", "consultation", "progress_note", "radiology"}
CHANNELS = {"printed", "electronic"}
FIELDS = ["patient_name", "record_number", "encounter_date", "physician_name", "report_type", "report_text", "delivery_channel", "status"]


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        return None
    try:
        return json.loads(text)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no code fences."]
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing field '{k}'.")
    extra = set(obj) - set(FIELDS)
    if extra:
        fixes.append(f"FIX: Remove extra fields: {sorted(extra)}.")
    if obj.get("report_type") not in REPORT_TYPES:
        fixes.append("FIX: report_type must be one of the allowed values.")
    if obj.get("delivery_channel") not in CHANNELS:
        fixes.append("FIX: delivery_channel must be 'printed' or 'electronic'.")
    if obj.get("status") != "pending_signature":
        fixes.append("FIX: status must be 'pending_signature'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in FIELDS:
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: field '{k}' differs from expected.")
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
