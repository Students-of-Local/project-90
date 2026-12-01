#!/usr/bin/env python3
"""Two-layer checker for s0158."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"on_time", "late", "pending"}
KEYS = ["record_id", "status", "quantity", "policy_compliant"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys record_id, status, quantity, policy_compliant.")
    if not isinstance(obj.get("record_id"), str):
        fixes.append("FIX: record_id must be a string.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be one of on_time, late, pending.")
    q = obj.get("quantity")
    if not (isinstance(q, int) and not isinstance(q, bool)):
        fixes.append("FIX: quantity must be an integer.")
    if not isinstance(obj.get("policy_compliant"), bool):
        fixes.append("FIX: policy_compliant must be a JSON boolean true or false.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs from expected.")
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
