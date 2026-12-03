#!/usr/bin/env python3
"""Two-layer checker for family s0215."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"paid_in_full", "partially_paid", "unpaid"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    for key in ("currency", "licenses", "total_collected"):
        if key not in data:
            fixes.append(f"FIX: Missing key '{key}'.")
    if not isinstance(data.get("licenses"), list):
        fixes.append("FIX: 'licenses' must be an array.")
    else:
        for i, lic in enumerate(data["licenses"]):
            if not isinstance(lic, dict):
                fixes.append(f"FIX: licenses[{i}] must be an object.")
                continue
            if lic.get("status") not in STATUSES:
                fixes.append(f"FIX: licenses[{i}].status must be paid_in_full, partially_paid, or unpaid.")
    if not _is_number(data.get("total_collected")):
        fixes.append("FIX: total_collected must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if not isinstance(data.get("currency"), str) or data["currency"] != exp["currency"]:
        errors.append("FAIL: currency mismatch.")
    if not isinstance(data.get("licenses"), list) or len(data["licenses"]) != len(exp["licenses"]):
        errors.append("FAIL: licenses list length mismatch.")
    else:
        for got, want in zip(data["licenses"], exp["licenses"]):
            if not isinstance(got.get("license_id"), str) or got["license_id"] != want["license_id"]:
                errors.append(f"FAIL: license_id mismatch for {want['license_id']}.")
            for field in ("fee_due", "collected"):
                g = got.get(field)
                if not _is_number(g) or abs(float(g) - float(want[field])) > 1e-6:
                    errors.append(f"FAIL: {field} mismatch for {want['license_id']}.")
            if got.get("status") != want["status"]:
                errors.append(f"FAIL: status mismatch for {want['license_id']}.")
    g = data.get("total_collected")
    if not _is_number(g) or abs(float(g) - float(exp["total_collected"])) > 1e-6:
        errors.append("FAIL: total_collected mismatch.")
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
