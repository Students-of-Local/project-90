#!/usr/bin/env python3
"""Two-layer checker for s0126."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["institution", "total_assets_recomputed", "total_liabilities_recomputed",
        "balance_identity", "loan_reconciliation", "net_income_recomputed", "findings"]
ITEMS = ["total_assets", "total_liabilities", "balance_identity", "loan_file_total",
         "documentation", "collateral", "net_income"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e}). Return one JSON object only."


def _num_ok(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or not isinstance(a, (int, float)):
        return False
    return abs(float(a) - float(b)) < 1e-6


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly " + ", ".join(KEYS) + ", in that order.")
    if not isinstance(obj.get("findings"), list):
        fixes.append("FIX: findings must be an array.")
    else:
        names = [f.get("item") for f in obj["findings"] if isinstance(f, dict)]
        if names != ITEMS:
            fixes.append("FIX: findings must list items in the order given in the steps.")
    for k in ("balance_identity",):
        if obj.get(k) not in ("balanced", "unbalanced"):
            fixes.append("FIX: balance_identity must be balanced or unbalanced.")
    if obj.get("loan_reconciliation") not in ("reconciled", "difference"):
        fixes.append("FIX: loan_reconciliation must be reconciled or difference.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if obj.get("institution") != exp["institution"]:
        errors.append("FAIL: institution differs.")
    for k in ("total_assets_recomputed", "total_liabilities_recomputed", "net_income_recomputed"):
        if not _num_ok(obj.get(k), exp[k]):
            errors.append(f"FAIL: {k} differs.")
    for k in ("balance_identity", "loan_reconciliation"):
        if obj.get(k) != exp[k]:
            errors.append(f"FAIL: {k} differs.")
    if obj.get("findings") != exp["findings"]:
        errors.append("FAIL: findings differ.")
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
