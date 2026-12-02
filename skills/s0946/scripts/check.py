#!/usr/bin/env python3
"""Two-layer checker for the s0946 animal record-keeping skill."""
from __future__ import annotations

import json
import re
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEALTH = {"healthy", "monitor", "concern"}
BEHAVIOR = {"calm", "active", "agitated"}
KEYS = ["animal_name", "species", "date", "health_status", "diet_item", "diet_amount_g", "behavior_note", "behavior_category"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the eight required keys.")
    if not isinstance(obj.get("diet_amount_g"), int) or isinstance(obj.get("diet_amount_g"), bool):
        fixes.append("FIX: diet_amount_g must be an integer.")
    if not isinstance(obj.get("date"), str) or not DATE_RE.match(obj.get("date", "")):
        fixes.append("FIX: date must be YYYY-MM-DD.")
    if obj.get("health_status") not in HEALTH:
        fixes.append("FIX: health_status must be healthy, monitor or concern.")
    if obj.get("behavior_category") not in BEHAVIOR:
        fixes.append("FIX: behavior_category must be calm, active or agitated.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs.")
    return errors
