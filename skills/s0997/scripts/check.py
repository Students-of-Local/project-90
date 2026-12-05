#!/usr/bin/env python3
"""Two-layer checker for s0997."""
from __future__ import annotations

import datetime as _dt
import json
import re
from typing import Any

KEYS = ["customer_name", "product_name", "estimated_delivery_date",
        "service_contract_end_date", "warranty_end_date", "warranty_status"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return one JSON object only."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys: " + ", ".join(KEYS) + ".")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in ("estimated_delivery_date", "service_contract_end_date", "warranty_end_date"):
        v = obj.get(k)
        if not isinstance(v, str) or not DATE_RE.match(v):
            fixes.append(f"FIX: {k} must be a string in YYYY-MM-DD form.")
        else:
            try:
                _dt.date.fromisoformat(v)
            except ValueError:
                fixes.append(f"FIX: {k} is not a real calendar date.")
    if obj.get("warranty_status") not in ("active", "expired"):
        fixes.append("FIX: warranty_status must be \"active\" or \"expired\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        gv = obj[k]
        if type(gv) is not type(ev):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif gv != ev:
            errors.append(f"FAIL: {k} expected {ev!r} got {gv!r}.")
    return errors
