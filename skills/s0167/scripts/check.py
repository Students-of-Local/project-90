#!/usr/bin/env python3
"""Two-layer checker for s0167."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CURRENCIES = {"USD", "EUR", "GBP", "CAD"}
TOL = 0.005


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as e:
        return None, [f"FIX: Output is not valid JSON ({e}). Output only one JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("importer", "currency", "lines", "total_duty_and_tariff"):
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    if obj.get("currency") not in CURRENCIES:
        fixes.append("FIX: currency must be one of USD, EUR, GBP, CAD.")
    lines = obj.get("lines")
    if not isinstance(lines, list):
        fixes.append("FIX: lines must be an array.")
    else:
        for i, ln in enumerate(lines):
            if not isinstance(ln, dict):
                fixes.append(f"FIX: lines[{i}] must be an object.")
                continue
            for k in ("item", "duty_amount", "additional_tariff_amount", "total_amount"):
                if k not in ln:
                    fixes.append(f"FIX: lines[{i}] missing '{k}'.")
            for k in ("duty_amount", "additional_tariff_amount", "total_amount"):
                if k in ln and not _num(ln[k]):
                    fixes.append(f"FIX: lines[{i}].{k} must be a plain number, not a string or percent.")
    if not _num(obj.get("total_duty_and_tariff")):
        fixes.append("FIX: total_duty_and_tariff must be a plain number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    if obj.get("importer") != exp["importer"]:
        errors.append("FAIL: importer differs.")
    if obj.get("currency") != exp["currency"]:
        errors.append("FAIL: currency differs.")
    elines = exp["lines"]
    olines = obj.get("lines", [])
    if len(olines) != len(elines):
        errors.append(f"FAIL: expected {len(elines)} lines, got {len(olines)}.")
    else:
        for i, (o, e) in enumerate(zip(olines, elines)):
            if o.get("item") != e["item"]:
                errors.append(f"FAIL: lines[{i}].item differs.")
            for k in ("duty_amount", "additional_tariff_amount", "total_amount"):
                if not _num(o.get(k)) or abs(float(o[k]) - float(e[k])) > TOL:
                    errors.append(f"FAIL: lines[{i}].{k} differs.")
    if not _num(obj.get("total_duty_and_tariff")) or abs(float(obj["total_duty_and_tariff"]) - float(exp["total_duty_and_tariff"])) > TOL:
        errors.append("FAIL: total_duty_and_tariff differs.")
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
