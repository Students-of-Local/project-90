#!/usr/bin/env python3
"""Two-layer checker for s0167 customs duty calculation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 0.005


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return one JSON object only, no fences."]


def _num_ok(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) <= TOL


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for k in ("shipment_ref", "currency", "lines", "total_duty"):
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    if isinstance(obj.get("lines"), list):
        for i, ln in enumerate(obj["lines"]):
            if not isinstance(ln, dict):
                fixes.append(f"FIX: lines[{i}] must be an object.")
                continue
            for k in ("line_no", "base_duty", "additional_duty", "line_total"):
                if k not in ln:
                    fixes.append(f"FIX: lines[{i}] missing '{k}'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj = json.loads(output)
    exp = case["expected"]
    if not isinstance(obj.get("shipment_ref"), str) or obj["shipment_ref"] != exp["shipment_ref"]:
        errs.append("FAIL: shipment_ref mismatch.")
    if not isinstance(obj.get("currency"), str) or obj["currency"] != exp["currency"]:
        errs.append("FAIL: currency mismatch.")
    if not isinstance(obj.get("lines"), list) or len(obj["lines"]) != len(exp["lines"]):
        errs.append("FAIL: wrong number of lines.")
    else:
        for got, want in zip(obj["lines"], exp["lines"]):
            if not isinstance(got.get("line_no"), int) or isinstance(got.get("line_no"), bool) or got["line_no"] != want["line_no"]:
                errs.append(f"FAIL: line_no mismatch at line {want['line_no']}.")
            for k in ("base_duty", "additional_duty", "line_total"):
                if not _num_ok(got.get(k), want[k]):
                    errs.append(f"FAIL: {k} wrong for line {want['line_no']}.")
    if not _num_ok(obj.get("total_duty"), exp["total_duty"]):
        errs.append("FAIL: total_duty wrong.")
    return errs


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
