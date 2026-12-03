#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s0794."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FIELDS = [
    "procedure_name", "modality", "performed_date", "indication", "technique_note",
    "contrast_given", "interpretation_category", "key_finding", "outcome_status",
    "followup_recommended",
]
MODALITIES = {"CT", "MRI", "X-ray", "Ultrasound", "Mammography", "Fluoroscopy", "Nuclear Medicine"}
YESNO = {"yes", "no"}
INTERP = {"normal", "abnormal_benign", "abnormal_indeterminate", "abnormal_suspicious"}
OUTCOME = {"completed", "cancelled", "incomplete"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in FIELDS:
            fixes.append(f"FIX: Remove extra key {k}.")
    if fixes:
        return fixes
    if obj["modality"] not in MODALITIES:
        fixes.append("FIX: modality must be one of the allowed modalities.")
    if not isinstance(obj["performed_date"], str) or not DATE_RE.match(obj["performed_date"]):
        fixes.append("FIX: performed_date must be YYYY-MM-DD.")
    if obj["contrast_given"] not in YESNO:
        fixes.append("FIX: contrast_given must be yes or no.")
    if obj["interpretation_category"] not in INTERP:
        fixes.append("FIX: interpretation_category is not an allowed value.")
    if obj["outcome_status"] not in OUTCOME:
        fixes.append("FIX: outcome_status is not an allowed value.")
    if obj["followup_recommended"] not in YESNO:
        fixes.append("FIX: followup_recommended must be yes or no.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in FIELDS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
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
