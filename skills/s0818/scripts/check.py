#!/usr/bin/env python3
"""Two-layer checker for skill s0818."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["clinic", "scheduled_appointments", "payments_total", "budget_remaining", "reconciliation"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    fixes = []
    missing = [k for k in REQUIRED if k not in obj]
    extra = [k for k in obj if k not in REQUIRED]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove extra keys: " + ", ".join(extra) + ".")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj.get("scheduled_appointments"), int) or isinstance(obj.get("scheduled_appointments"), bool):
        fixes.append("FIX: scheduled_appointments must be an integer.")
    for k in ("payments_total", "budget_remaining"):
        v = obj.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            fixes.append(f"FIX: {k} must be a number.")
    if obj.get("reconciliation") not in ("reconciled", "mismatch"):
        fixes.append("FIX: reconciliation must be \"reconciled\" or \"mismatch\".")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["clinic"]) is not str or obj["clinic"] != exp["clinic"]:
        errors.append("FAIL: clinic differs.")
    if type(obj["scheduled_appointments"]) is not int or obj["scheduled_appointments"] != exp["scheduled_appointments"]:
        errors.append("FAIL: scheduled_appointments differs.")
    for k in ("payments_total", "budget_remaining"):
        if type(obj[k]) not in (int, float) or abs(float(obj[k]) - float(exp[k])) > 0.005:
            errors.append(f"FAIL: {k} differs.")
    if type(obj["reconciliation"]) is not str or obj["reconciliation"] != exp["reconciliation"]:
        errors.append("FAIL: reconciliation differs.")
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
