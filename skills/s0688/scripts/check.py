#!/usr/bin/env python3
"""Two-layer checker for s0688: student record maintenance."""
from __future__ import annotations

import json


def _parse(output):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input, output):
    fixes = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    keys = {"student_id", "name", "program", "status", "attendance_rate_percent", "record_complete"}
    if set(obj.keys()) != keys:
        fixes.append("FIX: Output must contain exactly the required keys.")
    if obj.get("status") not in ("active", "withdrawn", "completed"):
        fixes.append("FIX: status must be active, withdrawn, or completed.")
    if not isinstance(obj.get("record_complete"), bool):
        fixes.append("FIX: record_complete must be a boolean.")
    return fixes


def check_grade(case, output):
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    for k in ("student_id", "name", "program", "status", "record_complete"):
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
    ev = exp["attendance_rate_percent"]
    ov = obj["attendance_rate_percent"]
    if type(ov) not in (int, float) or abs(float(ov) - float(ev)) > 0.05:
        errors.append("FAIL: attendance_rate_percent mismatch.")
    return errors
