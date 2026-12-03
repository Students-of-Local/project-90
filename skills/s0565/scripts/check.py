#!/usr/bin/env python3
"""Two-layer checker for s0565."""
from __future__ import annotations

import json
import re
from typing import Any

KEYS = ["sample_id", "collection_date", "analyte", "result_value", "unit", "status"]
UNITS = {"mg/L", "ug/mL", "cells/uL", "percent"}
STATUSES = {"final", "preliminary", "void"}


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
    fixes = []
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly sample_id, collection_date, analyte, result_value, unit, status in that order.")
    if not isinstance(obj.get("result_value"), (int, float)) or isinstance(obj.get("result_value"), bool):
        fixes.append("FIX: result_value must be a number without commas.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(obj.get("collection_date", ""))):
        fixes.append("FIX: collection_date must be YYYY-MM-DD.")
    if obj.get("unit") not in UNITS:
        fixes.append("FIX: unit must be one of mg/L, ug/mL, cells/uL, percent.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be final, preliminary, or void.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if type(ev) is not type(ov) or ev != ov:
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or abs(ov - ev) > 1e-9:
                errors.append(f"FAIL: {k} mismatch.")
        elif ov != ev or type(ov) is not type(ev):
            errors.append(f"FAIL: {k} mismatch.")
    return errors
