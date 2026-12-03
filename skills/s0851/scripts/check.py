#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["facility", "records_reviewed", "unauthorized_access_events", "encryption_status", "confidentiality_maintained", "remediation_required"]
ENC = {"encrypted", "partially_encrypted", "unencrypted"}
YN = {"yes", "no"}
REM = {"none", "access_review", "encryption_upgrade", "both"}


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Unexpected key {k}.")
    if fixes:
        return fixes
    for k in ("records_reviewed", "unauthorized_access_events"):
        v = obj[k]
        if type(v) is not int:
            fixes.append(f"FIX: {k} must be an integer.")
    if obj["encryption_status"] not in ENC:
        fixes.append("FIX: encryption_status must be encrypted, partially_encrypted, or unencrypted.")
    if obj["confidentiality_maintained"] not in YN:
        fixes.append("FIX: confidentiality_maintained must be yes or no.")
    if obj["remediation_required"] not in REM:
        fixes.append("FIX: remediation_required must be none, access_review, encryption_upgrade, or both.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        ov = obj[k]
        if type(ov) is not type(ev):
            errors.append(f"FAIL: {k} wrong type.")
        elif isinstance(ev, float):
            if abs(ov - ev) > 1e-9:
                errors.append(f"FAIL: {k} differs.")
        elif ov != ev:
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
