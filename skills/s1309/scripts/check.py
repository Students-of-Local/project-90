#!/usr/bin/env python3
"""Deterministic checker for s1309 (sign overhaul documents)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEYS = ["equipment", "work_performed", "work_date", "signed_by", "sign_off_status"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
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
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Keys must be exactly {KEYS}.")
    if obj.get("work_performed") not in ("replaced", "repaired"):
        fixes.append("FIX: work_performed must be 'replaced' or 'repaired'.")
    if obj.get("sign_off_status") not in ("signed", "unsigned"):
        fixes.append("FIX: sign_off_status must be 'signed' or 'unsigned'.")
    wd = obj.get("work_date")
    if not isinstance(wd, str) or not DATE_RE.match(wd):
        fixes.append("FIX: work_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    for key in KEYS:
        ev = exp[key]
        ov = obj[key]
        if type(ov) is not type(ev):
            errors.append(f"FAIL: {key} has wrong type.")
        elif ov != ev:
            errors.append(f"FAIL: {key} expected {ev!r} got {ov!r}.")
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
