#!/usr/bin/env python3
"""Two-layer checker for s1199 postal form completion.

Layer 1 (check_runtime): sees only the input and the candidate output, and
reports which rule failed without revealing any expected value.
Layer 2 (check_grade): adds comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["form_type", "customer_name", "service_name", "reference_number",
        "event_date", "service_level", "item_count"]
FORM_TYPES = {"address_change", "mail_theft", "mail_loss", "special_service"}
LEVELS = {"standard", "priority", "registered", "none"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no surrounding text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly the seven form fields, in the order given in the output format.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if obj.get("form_type") not in FORM_TYPES:
        fixes.append("FIX: form_type must be one of the four allowed request kinds.")
    if obj.get("service_level") not in LEVELS:
        fixes.append("FIX: service_level must be one of standard, priority, registered, none.")
    d = obj.get("event_date")
    if not (isinstance(d, str) and DATE_RE.match(d)):
        fixes.append("FIX: event_date must be written as YYYY-MM-DD.")
    n = obj.get("item_count")
    if not (isinstance(n, int) and not isinstance(n, bool) and n >= 0):
        fixes.append("FIX: item_count must be a non-negative whole number, not a string.")
    for k in ("customer_name", "service_name", "reference_number"):
        if not isinstance(obj.get(k), str):
            fixes.append(f"FIX: {k} must be a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    if obj is None or errors:
        return errors or ["FAIL: output not parseable."]
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev is not ov:
                errors.append(f"FAIL: {k} wrong.")
        elif isinstance(ev, int) and isinstance(ov, int):
            if ev != ov:
                errors.append(f"FAIL: {k} wrong.")
        elif isinstance(ev, str):
            if not isinstance(ov, str) or ov != ev:
                errors.append(f"FAIL: {k} wrong.")
        elif ev != ov or type(ev) is not type(ov):
            errors.append(f"FAIL: {k} wrong.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
