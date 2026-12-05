#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FIELDS = ["employee_name", "start_date", "department", "pay_method", "pay_rate",
          "pay_frequency", "filing_status", "direct_deposit"]


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input, output: str) -> list[str]:
    fixes: list[str] = []
    if output.strip().startswith("```"):
        fixes.append("FIX: Remove markdown fences; output raw JSON only.")
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be a single JSON object.")
        return fixes
    extra = set(obj) - set(FIELDS)
    missing = set(FIELDS) - set(obj)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    if isinstance(obj.get("start_date"), str) and not DATE_RE.match(obj["start_date"]):
        fixes.append("FIX: start_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict, output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in FIELDS:
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: {k} has wrong type.")
        elif isinstance(ev, float) or isinstance(ev, int):
            if abs(float(ev) - float(ov)) > 1e-6:
                errors.append(f"FAIL: {k} expected {ev}, got {ov}.")
        elif ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r}, got {ov!r}.")
    return errors


def main() -> int:
    import argparse
    from pathlib import Path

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
