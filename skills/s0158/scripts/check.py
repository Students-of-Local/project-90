#!/usr/bin/env python3
"""Two-layer checker for s0158: maintain logistics records per corporate policy."""
from __future__ import annotations

import json
import re
from typing import Any

FIELDS = ["policy_name", "total_records", "complete_count", "incomplete_count", "missing_fields_count", "retention_breaches"]
INT_FIELDS = FIELDS[1:]


def _parse(output: str) -> dict[str, Any] | None:
    text = output.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        text = fence.group(1)
    try:
        obj = json.loads(text)
    except (ValueError, json.JSONDecodeError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object with no extra prose."]
    for key in FIELDS:
        if key not in obj:
            fixes.append(f"FIX: Missing required field '{key}'.")
    for key in INT_FIELDS:
        v = obj.get(key)
        if key in obj and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
            fixes.append(f"FIX: '{key}' must be a non-negative integer.")
    extra = set(obj) - set(FIELDS)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if not isinstance(obj.get("policy_name"), str) or obj["policy_name"] != exp["policy_name"]:
        errors.append("FAIL: policy_name mismatch.")
    for key in INT_FIELDS:
        if obj.get(key) != exp[key]:
            errors.append(f"FAIL: {key} expected {exp[key]!r} got {obj.get(key)!r}.")
    return errors
