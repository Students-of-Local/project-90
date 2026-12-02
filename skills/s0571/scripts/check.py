#!/usr/bin/env python3
"""Two-layer checker for s0571 (client report and paperwork)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DIAG = {"active", "resolved", "under_review"}
TREAT = {"on_track", "needs_revision", "discharge_planned"}
FORM = {"progress_note", "treatment_plan", "referral_letter", "billing_record", "discharge_summary"}
STATUS = {"complete", "pending", "overdue"}
TOP_KEYS = [
    "client_id", "report_period_start", "report_period_end", "sessions_attended",
    "sessions_missed", "diagnosis_status", "treatment_status", "paperwork_entries",
]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    extra = set(obj) - set(TOP_KEYS)
    missing = set(TOP_KEYS) - set(obj)
    if extra:
        fixes.append("FIX: Remove extra keys: " + ", ".join(sorted(extra)))
    if missing:
        fixes.append("FIX: Add missing keys: " + ", ".join(sorted(missing)))
    if fixes:
        return fixes
    if not isinstance(obj["client_id"], str):
        fixes.append("FIX: client_id must be a string.")
    for k in ("report_period_start", "report_period_end"):
        if not (isinstance(obj[k], str) and DATE_RE.match(obj[k])):
            fixes.append(f"FIX: {k} must be YYYY-MM-DD.")
    for k in ("sessions_attended", "sessions_missed"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append(f"FIX: {k} must be a non-negative integer.")
    if obj["diagnosis_status"] not in DIAG:
        fixes.append("FIX: diagnosis_status must be active, resolved or under_review.")
    if obj["treatment_status"] not in TREAT:
        fixes.append("FIX: treatment_status must be on_track, needs_revision or discharge_planned.")
    entries = obj["paperwork_entries"]
    if not isinstance(entries, list):
        fixes.append("FIX: paperwork_entries must be an array.")
    else:
        for i, e in enumerate(entries):
            if not isinstance(e, dict) or set(e) != {"form_type", "status", "due_date"}:
                fixes.append(f"FIX: paperwork_entries[{i}] must have form_type, status, due_date only.")
                continue
            if e["form_type"] not in FORM:
                fixes.append(f"FIX: paperwork_entries[{i}].form_type is not an allowed value.")
            if e["status"] not in STATUS:
                fixes.append(f"FIX: paperwork_entries[{i}].status is not an allowed value.")
            if not (isinstance(e["due_date"], str) and DATE_RE.match(e["due_date"])):
                fixes.append(f"FIX: paperwork_entries[{i}].due_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in TOP_KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong JSON type.")
            continue
        if k == "paperwork_entries":
            if len(ev) != len(ov):
                errors.append("FAIL: paperwork_entries length differs.")
                continue
            for i, (a, b) in enumerate(zip(ev, ov)):
                for f in ("form_type", "status", "due_date"):
                    if a[f] != b[f]:
                        errors.append(f"FAIL: paperwork_entries[{i}].{f} differs.")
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
