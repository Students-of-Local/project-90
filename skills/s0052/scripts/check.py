#!/usr/bin/env python3
from __future__ import annotations

import json
import math
from typing import Any

CATEGORIES = {"personnel", "supplies", "travel", "subject_payments", "overhead"}
CURRENCIES = {"USD", "EUR", "GBP"}
STATUSES = {"under_budget", "on_budget", "over_budget"}
KEYS = ["line_item", "category", "currency", "planned", "actual", "variance", "variance_percent", "status"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unexpected key '{k}'.")
    if fixes:
        return fixes
    if type(obj["line_item"]) is not str:
        fixes.append("FIX: line_item must be a string.")
    if obj["category"] not in CATEGORIES:
        fixes.append("FIX: category must be one of personnel, supplies, travel, subject_payments, overhead.")
    if obj["currency"] not in CURRENCIES:
        fixes.append("FIX: currency must be USD, EUR or GBP.")
    for k in ("planned", "actual", "variance", "variance_percent"):
        if not _is_num(obj[k]):
            fixes.append(f"FIX: {k} must be a number, not a string or boolean.")
    if obj["status"] not in STATUSES:
        fixes.append("FIX: status must be under_budget, on_budget or over_budget.")
    if not fixes and _is_num(obj["planned"]) and _is_num(obj["actual"]):
        if abs(obj["variance"] - (obj["actual"] - obj["planned"])) > 0.005:
            fixes.append("FIX: variance must equal actual minus planned.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errs.append(f"FAIL: {k} has wrong JSON type.")
            continue
        if isinstance(exp[k], float) or (type(exp[k]) is int and k in ("planned", "actual", "variance", "variance_percent")):
            if abs(obj[k] - exp[k]) > 0.005:
                errs.append(f"FAIL: {k} differs from expected.")
        elif obj[k] != exp[k]:
            errs.append(f"FAIL: {k} differs from expected.")
    return errs
