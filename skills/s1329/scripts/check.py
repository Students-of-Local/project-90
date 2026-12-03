#!/usr/bin/env python3
"""Deterministic two-layer checker for the s1329 maintenance log skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = ["unit_id", "test_results", "materials_used", "total_material_quantity", "repairs_made"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in REQUIRED_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(obj) - set(REQUIRED_KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    return fixes


def _same_number(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) <= 1e-9


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in REQUIRED_KEYS:
        ev = exp[k]
        ov = obj[k]
        if k in ("unit_id",):
            if ov != ev or not isinstance(ov, str):
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        elif k == "total_material_quantity":
            if not (isinstance(ov, int) and not isinstance(ov, bool) and ov == ev):
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        elif k == "test_results":
            if not isinstance(ov, list) or len(ov) != len(ev):
                errors.append("FAIL: test_results length/type mismatch.")
                continue
            for i, (e, o) in enumerate(zip(ev, ov)):
                if not isinstance(o, dict) or set(o) != set(e):
                    errors.append(f"FAIL: test_results[{i}] keys mismatch.")
                    continue
                if o.get("test_name") != e["test_name"] or not isinstance(o.get("test_name"), str):
                    errors.append(f"FAIL: test_results[{i}].test_name mismatch.")
                if not _same_number(o.get("reading"), e["reading"]):
                    errors.append(f"FAIL: test_results[{i}].reading mismatch.")
                if o.get("status") != e["status"]:
                    errors.append(f"FAIL: test_results[{i}].status mismatch.")
        elif k == "materials_used":
            if not isinstance(ov, list) or len(ov) != len(ev):
                errors.append("FAIL: materials_used length/type mismatch.")
                continue
            for i, (e, o) in enumerate(zip(ev, ov)):
                if not isinstance(o, dict) or set(o) != set(e):
                    errors.append(f"FAIL: materials_used[{i}] keys mismatch.")
                    continue
                if o.get("material") != e["material"] or not isinstance(o.get("material"), str):
                    errors.append(f"FAIL: materials_used[{i}].material mismatch.")
                q = o.get("quantity")
                if not (isinstance(q, int) and not isinstance(q, bool) and q == e["quantity"]):
                    errors.append(f"FAIL: materials_used[{i}].quantity mismatch.")
        elif k == "repairs_made":
            if not isinstance(ov, list) or len(ov) != len(ev):
                errors.append("FAIL: repairs_made length/type mismatch.")
                continue
            for i, (e, o) in enumerate(zip(ev, ov)):
                if not isinstance(o, dict) or set(o) != set(e):
                    errors.append(f"FAIL: repairs_made[{i}] keys mismatch.")
                    continue
                if o.get("repair") != e["repair"] or not isinstance(o.get("repair"), str):
                    errors.append(f"FAIL: repairs_made[{i}].repair mismatch.")
                if o.get("completed") != e["completed"]:
                    errors.append(f"FAIL: repairs_made[{i}].completed mismatch.")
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
