#!/usr/bin/env python3
"""Two-layer checker for s0276: test a system modification before implementation."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEYS = ["change_id", "tests_run", "tests_failed", "open_defects", "ready_for_implementation", "test_date"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove the markdown fences; output only the JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly these keys: " + ", ".join(KEYS) + ".")
        return fixes
    for k in ("tests_run", "tests_failed", "open_defects"):
        v = obj[k]
        if type(v) is not int or v < 0:
            fixes.append(f"FIX: {k} must be a non-negative integer.")
    if type(obj["ready_for_implementation"]) is not bool:
        fixes.append("FIX: ready_for_implementation must be true or false (JSON boolean).")
    if not isinstance(obj["test_date"], str) or not DATE_RE.match(obj["test_date"]):
        fixes.append("FIX: test_date must be YYYY-MM-DD.")
    if not isinstance(obj["change_id"], str) or not obj["change_id"]:
        fixes.append("FIX: change_id must be a non-empty string copied from the input.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj = json.loads(output.strip())
    exp = case["expected"]
    fails: list[str] = []
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            fails.append(f"FAIL: {k} has wrong JSON type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                fails.append(f"FAIL: {k} differs from expected.")
        elif ev != ov:
            fails.append(f"FAIL: {k} differs from expected.")
    return fails
