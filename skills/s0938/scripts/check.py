#!/usr/bin/env python3
"""Deterministic checker for s0938."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 1e-6


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output must be a single JSON object: {e}"


def _num_ok(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) <= TOL


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("vendor_balances", "client_balance"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if set(obj.keys()) - {"vendor_balances", "client_balance"}:
        fixes.append("FIX: Remove keys not in the schema.")
    if isinstance(obj.get("vendor_balances"), list):
        for item in obj["vendor_balances"]:
            if not isinstance(item, dict):
                fixes.append("FIX: Each vendor_balances entry must be an object.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if not isinstance(obj.get("vendor_balances"), list):
        return ["FAIL: vendor_balances must be a list."]
    if len(obj["vendor_balances"]) != len(exp["vendor_balances"]):
        return ["FAIL: wrong number of vendor entries."]
    for got, want in zip(obj["vendor_balances"], exp["vendor_balances"]):
        if not isinstance(got, dict):
            return ["FAIL: vendor entry must be an object."]
        if set(got.keys()) != set(want.keys()):
            return ["FAIL: vendor entry keys differ."]
        if got["vendor"] != want["vendor"]:
            return ["FAIL: vendor name differs."]
        for k in ("order_total", "invoiced_total", "balance_owed"):
            if not _num_ok(got[k], want[k]):
                return [f"FAIL: {k} differs for {want['vendor']}."]
    cb = obj.get("client_balance")
    wb = exp["client_balance"]
    if not isinstance(cb, dict) or set(cb.keys()) != set(wb.keys()):
        return ["FAIL: client_balance keys differ."]
    if cb["client"] != wb["client"]:
        return ["FAIL: client name differs."]
    for k in ("charges", "payments", "outstanding"):
        if not _num_ok(cb[k], wb[k]):
            return [f"FAIL: client {k} differs."]
    return []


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
