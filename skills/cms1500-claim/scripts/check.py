#!/usr/bin/env python3
"""Two-layer checker for the cms1500-claim skill."""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

MONEY = re.compile(r"^\d+\.\d{2}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED = ["patient", "payer", "date_of_service", "lines", "total_charge", "patient_copay"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; reply with a bare JSON object."]
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return data, []


def _money(value: Any) -> Decimal | None:
    if isinstance(value, str) and MONEY.match(value):
        return Decimal(value)
    return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if data is None:
        return fixes
    for key in REQUIRED:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")
    extra = set(data) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove fields not in the schema: {sorted(extra)}.")
    if fixes:
        return fixes
    if not DATE.match(str(data["date_of_service"])):
        fixes.append("FIX: date_of_service must be YYYY-MM-DD.")
    lines = data["lines"]
    if not isinstance(lines, list) or not lines:
        fixes.append("FIX: lines must be a non-empty array.")
        return fixes
    total = Decimal("0.00")
    for i, line in enumerate(lines):
        if not isinstance(line, dict) or set(line) != {"cpt", "charge"}:
            fixes.append(f"FIX: lines[{i}] must have exactly cpt and charge.")
            continue
        amt = _money(line["charge"])
        if amt is None:
            fixes.append(f"FIX: lines[{i}].charge must be a plain decimal with two places, no symbols.")
        else:
            total += amt
    total_v = _money(data["total_charge"])
    copay_v = _money(data["patient_copay"])
    if total_v is None:
        fixes.append("FIX: total_charge must be a plain decimal with two places.")
    elif total_v != total:
        fixes.append(f"FIX: total_charge must equal the sum of line charges ({total:.2f}).")
    if copay_v is None:
        fixes.append("FIX: patient_copay must be a plain decimal with two places.")
    elif total_v is not None and copay_v > total_v:
        fixes.append("FIX: patient_copay cannot exceed total_charge.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case.get("expected", {})
    data = json.loads(output.strip())
    for key in ("patient", "payer", "date_of_service"):
        if key in exp and data.get(key) != exp[key]:
            errors.append(f"FAIL: {key} expected {exp[key]!r}, got {data.get(key)!r}.")
    if "lines" in exp and data["lines"] != exp["lines"]:
        errors.append("FAIL: lines do not match expected procedure lines.")
    if "total_charge" in exp and data["total_charge"] != exp["total_charge"]:
        errors.append("FAIL: total_charge does not match expected.")
    if "patient_copay" in exp:
        want = Decimal(exp["patient_copay"])
        if Decimal(data["patient_copay"]) != want:
            errors.append(f"FAIL: patient_copay expected {want}, got {data['patient_copay']}.")
    rate = exp.get("copay_rate")
    if rate is not None and "patient_copay" not in exp:
        want = (Decimal(data["total_charge"]) * Decimal(str(rate))).quantize(Decimal("0.01"), ROUND_HALF_UP)
        if Decimal(data["patient_copay"]) != want:
            errors.append(f"FAIL: copay should be {want} at rate {rate}.")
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
