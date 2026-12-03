#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FORM_TYPES = {"address_change", "theft_or_loss", "special_service"}
SERVICE_LEVELS = {"registered", "priority", "none"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED = ["form_type", "customer_name", "effective_date", "service_level", "tracking_number"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if obj.get("form_type") not in FORM_TYPES:
        fixes.append("FIX: form_type must be address_change, theft_or_loss, or special_service.")
    if obj.get("service_level") not in SERVICE_LEVELS:
        fixes.append("FIX: service_level must be registered, priority, or none.")
    d = obj.get("effective_date")
    if not isinstance(d, str) or not DATE_RE.match(d):
        fixes.append("FIX: effective_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    exp = case.get("expected")
    if obj is None or not isinstance(exp, dict):
        return errors
    for k in REQUIRED:
        if k not in exp:
            continue
        ev, ov = exp[k], obj.get(k)
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} type mismatch.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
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
