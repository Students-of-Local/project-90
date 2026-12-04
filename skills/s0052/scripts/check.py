#!/usr/bin/env python3
"""Two-layer checker for s0052: budget reconciliation."""
from __future__ import annotations

import json
import math
from typing import Any

KEYS = ["study", "currency", "appropriation", "total_planned", "total_disbursed", "remaining", "lines"]
LINE_KEYS = ["category", "planned", "disbursed", "variance", "status"]
STATUSES = {"under", "on_budget", "over"}


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict) or list(obj.keys()) != KEYS:
        return ["FIX: Top-level keys must be exactly study, currency, appropriation, total_planned, total_disbursed, remaining, lines in that order."]
    for k in ("appropriation", "total_planned", "total_disbursed", "remaining"):
        if not _is_num(obj[k]):
            fixes.append(f"FIX: `{k}` must be a number.")
    if not isinstance(obj["lines"], list):
        fixes.append("FIX: `lines` must be an array.")
        return fixes
    for i, ln in enumerate(obj["lines"]):
        if not isinstance(ln, dict) or list(ln.keys()) != LINE_KEYS:
            fixes.append(f"FIX: Line {i} must have keys category, planned, disbursed, variance, status in that order.")
            continue
        if ln["status"] not in STATUSES:
            fixes.append(f"FIX: Line {i} status must be under, on_budget or over.")
        if not all(_is_num(ln[k]) for k in ("planned", "disbursed", "variance")):
            fixes.append(f"FIX: Line {i} amounts must be numbers.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    tol = 0.005

    def near(a, b):
        return abs(float(a) - float(b)) <= tol

    if obj["study"] != exp["study"]:
        errors.append("FAIL: study differs.")
    if obj["currency"] != exp["currency"]:
        errors.append("FAIL: currency differs.")
    for k in ("appropriation", "total_planned", "total_disbursed", "remaining"):
        if not near(obj[k], exp[k]):
            errors.append(f"FAIL: {k} differs.")
    if len(obj["lines"]) != len(exp["lines"]):
        errors.append("FAIL: number of lines differs.")
        return errors
    for i, (g, e) in enumerate(zip(obj["lines"], exp["lines"])):
        if g["category"] != e["category"]:
            errors.append(f"FAIL: line {i} category differs.")
        for k in ("planned", "disbursed", "variance"):
            if not near(g[k], e[k]):
                errors.append(f"FAIL: line {i} {k} differs.")
        if g["status"] != e["status"]:
            errors.append(f"FAIL: line {i} status differs.")
    return errors
