#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["patient_name", "drug_name", "strength_mg", "quantity", "refills",
        "prescriber_name", "written_date", "route"]
ROUTES = {"oral", "topical", "injection", "other"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly these keys in order: " + ", ".join(KEYS) + ".")
    if not isinstance(obj.get("strength_mg"), (int, float)) or isinstance(obj.get("strength_mg"), bool):
        fixes.append("FIX: strength_mg must be a number.")
    for k in ("quantity", "refills"):
        v = obj.get(k)
        if not isinstance(v, int) or isinstance(v, bool):
            fixes.append(f"FIX: {k} must be an integer.")
    d = obj.get("written_date")
    if not isinstance(d, str) or not DATE_RE.match(d):
        fixes.append("FIX: written_date must be YYYY-MM-DD.")
    if obj.get("route") not in ROUTES:
        fixes.append("FIX: route must be one of oral, topical, injection, other.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif isinstance(ev, float):
            if abs(ev - ov) > 1e-9:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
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
