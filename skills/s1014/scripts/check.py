#!/usr/bin/env python3
"""Two-layer checker for s1014."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return one JSON object only, no fences."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict) or set(obj.keys()) != {"positions"}:
        return ["FIX: Top-level object must have exactly the key 'positions'."]
    if not isinstance(obj["positions"], list):
        return ["FIX: 'positions' must be an array."]
    for i, p in enumerate(obj["positions"]):
        if not isinstance(p, dict) or set(p.keys()) != {"instrument", "side", "quantity", "realized_pnl", "unrealized_pnl"}:
            fixes.append(f"FIX: Position {i} must have exactly the five required keys.")
            continue
        if p["side"] not in ("long", "short"):
            fixes.append(f"FIX: Position {i} side must be 'long' or 'short'.")
        if type(p["quantity"]) is not int:
            fixes.append(f"FIX: Position {i} quantity must be an integer.")
        for k in ("realized_pnl", "unrealized_pnl"):
            if type(p[k]) not in (int, float):
                fixes.append(f"FIX: Position {i} {k} must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if len(got["positions"]) != len(exp["positions"]):
        return ["FAIL: wrong number of positions."]
    for i, (g, e) in enumerate(zip(got["positions"], exp["positions"])):
        if g["instrument"] != e["instrument"]:
            errors.append(f"FAIL: position {i} instrument differs.")
        if g["side"] != e["side"]:
            errors.append(f"FAIL: position {i} side differs.")
        if type(g["quantity"]) is not int or g["quantity"] != e["quantity"]:
            errors.append(f"FAIL: position {i} quantity differs.")
        for k in ("realized_pnl", "unrealized_pnl"):
            if abs(float(g[k]) - float(e[k])) > 1e-6:
                errors.append(f"FAIL: position {i} {k} differs.")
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
