#!/usr/bin/env python3
"""Two-layer checker for s1014."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = {"account_id", "positions"}
POS_KEYS = {"symbol", "quantity", "unrealized_gain", "realized_gain", "total_result"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data.keys()) != REQUIRED:
        fixes.append("FIX: Top-level keys must be exactly account_id and positions.")
        return fixes
    if not isinstance(data["positions"], list):
        fixes.append("FIX: positions must be an array.")
        return fixes
    for i, p in enumerate(data["positions"]):
        if not isinstance(p, dict) or set(p.keys()) != POS_KEYS:
            fixes.append(f"FIX: position {i} must have exactly the five required keys.")
            continue
        if not isinstance(p["quantity"], int) or isinstance(p["quantity"], bool):
            fixes.append(f"FIX: position {i} quantity must be an integer.")
    return fixes


def _same_num(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if got["account_id"] != exp["account_id"]:
        errors.append("FAIL: account_id mismatch.")
    if len(got["positions"]) != len(exp["positions"]):
        errors.append("FAIL: wrong number of positions.")
        return errors
    for i, (g, e) in enumerate(zip(got["positions"], exp["positions"])):
        if g["symbol"] != e["symbol"]:
            errors.append(f"FAIL: position {i} symbol mismatch.")
        if g["quantity"] != e["quantity"]:
            errors.append(f"FAIL: position {i} quantity mismatch.")
        for k in ("unrealized_gain", "realized_gain", "total_result"):
            if not _same_num(g[k], e[k]):
                errors.append(f"FAIL: position {i} {k} mismatch.")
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
