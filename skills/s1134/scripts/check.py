#!/usr/bin/env python3
"""Two-layer checker for s1134."""
from __future__ import annotations

import json
import re
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATES = {"awaiting_review", "revisions_requested", "approved"}
KEYS = ["job_name", "review_state", "revision_count", "latest_instruction", "latest_date"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys job_name, review_state, revision_count, latest_instruction, latest_date.")
    if obj.get("review_state") not in STATES:
        fixes.append("FIX: review_state must be awaiting_review, revisions_requested, or approved.")
    rc = obj.get("revision_count")
    if not (isinstance(rc, int) and not isinstance(rc, bool)) or rc < 0:
        fixes.append("FIX: revision_count must be a non-negative integer.")
    d = obj.get("latest_date")
    if not isinstance(d, str) or not DATE_RE.match(d):
        fixes.append("FIX: latest_date must be YYYY-MM-DD.")
    return fixes


def _same_value(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return abs(a - b) <= 1e-9
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k not in obj or not _same_value(obj[k], exp[k]):
            errors.append(f"FAIL: field {k} does not match expected.")
    return errors
