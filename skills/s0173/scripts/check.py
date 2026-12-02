#!/usr/bin/env python3
"""Deterministic two-layer checker for s0173."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOC_TYPES = {"invoice", "bank statement", "ledger entry", "contract", "receipt", "payroll record"}
YESNO = {"yes", "no"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != {"subject", "gathered"}:
        fixes.append("FIX: Top level must have exactly the keys subject and gathered.")
    if not isinstance(obj.get("gathered"), list):
        fixes.append("FIX: gathered must be an array.")
    for item in obj.get("gathered") or []:
        if not isinstance(item, dict) or set(item.keys()) != {"doc_id", "doc_type", "included"}:
            fixes.append("FIX: Each gathered entry needs exactly doc_id, doc_type, included.")
            break
        if item.get("doc_type") not in DOC_TYPES:
            fixes.append("FIX: doc_type must be one of the allowed document types.")
            break
        if item.get("included") not in YESNO:
            fixes.append("FIX: included must be yes or no.")
            break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    obj = json.loads(output)
    if type(obj["subject"]) is not str or obj["subject"] != expected["subject"]:
        errors.append("FAIL: subject does not match expected.")
    if type(obj["gathered"]) is not list or obj["gathered"] != expected["gathered"]:
        errors.append("FAIL: gathered does not match expected.")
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
