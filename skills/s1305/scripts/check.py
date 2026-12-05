#!/usr/bin/env python3
"""Two-layer checker for s1305 carpentry cost estimate."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["client", "materials_subtotal", "labor_subtotal", "markup_amount", "tax_amount", "total"]
MONEY = ["materials_subtotal", "labor_subtotal", "markup_amount", "tax_amount", "total"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {missing}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {extra}.")
    if not isinstance(obj.get("client"), str):
        fixes.append("FIX: client must be a string.")
    for k in MONEY:
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            fixes.append(f"FIX: {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["client"] != exp["client"]:
        errors.append(f"FAIL: client {obj['client']!r} != {exp['client']!r}")
    for k in MONEY:
        if not isinstance(obj[k], (int, float)) or abs(float(obj[k]) - float(exp[k])) > 0.005:
            errors.append(f"FAIL: {k} {obj[k]} != {exp[k]}")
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
