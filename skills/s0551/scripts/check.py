#!/usr/bin/env python3
"""Two-layer checker for the s0551 remote sensing correction skill."""
from __future__ import annotations

import json
import math
import re

KEYS = ["sensor_id", "raw_value", "skew_correction", "atmospheric_correction", "corrected_value"]


def _parse(output: str):
    text = output.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except Exception:
        return None


def check_runtime(case_input, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly the keys sensor_id, raw_value, skew_correction, atmospheric_correction, corrected_value, in that order.")
    for k in KEYS[1:]:
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a JSON number.")
    return fixes


def check_grade(case: dict, output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if not isinstance(obj.get("sensor_id"), str) or obj["sensor_id"] != exp["sensor_id"]:
        errors.append("FAIL: sensor_id mismatch.")
    for k in KEYS[1:]:
        ev = float(exp[k])
        ov = float(obj[k])
        tol = 0.0005
        if not math.isfinite(ov) or abs(ov - ev) > tol:
            errors.append(f"FAIL: {k} expected {ev} got {ov}.")
    return errors
