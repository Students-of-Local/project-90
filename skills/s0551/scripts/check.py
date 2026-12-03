#!/usr/bin/env python3
"""Two-layer checker for s0551: remote-sensing raw data correction."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 1e-4


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        fixes.append("FIX: Output is empty.")
        return fixes
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be a single JSON object with keys scene and corrected_bands.")
        return fixes
    if set(obj.keys()) != {"scene", "corrected_bands"}:
        fixes.append("FIX: Output must have exactly the keys scene and corrected_bands.")
    if not isinstance(obj.get("corrected_bands"), list):
        fixes.append("FIX: corrected_bands must be a list.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if not isinstance(obj.get("scene"), str) or obj["scene"] != exp["scene"]:
        errors.append("FAIL: scene does not match.")
    bands = obj.get("corrected_bands", [])
    exp_bands = exp["corrected_bands"]
    if len(bands) != len(exp_bands):
        errors.append("FAIL: wrong number of corrected bands.")
        return errors
    for got, want in zip(bands, exp_bands):
        if not isinstance(got, dict) or set(got.keys()) != {"band_name", "corrected_value"}:
            errors.append("FAIL: each band needs exactly band_name and corrected_value.")
            continue
        if not isinstance(got["band_name"], str) or got["band_name"] != want["band_name"]:
            errors.append(f"FAIL: band_name mismatch for {want['band_name']}.")
        gv = got["corrected_value"]
        if isinstance(gv, bool) or not isinstance(gv, (int, float)):
            errors.append(f"FAIL: corrected_value for {want['band_name']} must be a number.")
        elif abs(gv - want["corrected_value"]) > TOL:
            errors.append(f"FAIL: corrected_value for {want['band_name']} is wrong.")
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
