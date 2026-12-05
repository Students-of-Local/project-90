#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return only the JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data.keys()) != {"records"}:
        return ["FIX: Top-level must be an object with exactly the key \"records\"."]
    if not isinstance(data["records"], list):
        return ["FIX: \"records\" must be an array."]
    for i, r in enumerate(data["records"]):
        if not isinstance(r, dict):
            fixes.append(f"FIX: record {i} must be an object.")
            continue
        for key in ("work_order", "equipment", "repair"):
            if not isinstance(r.get(key), str):
                fixes.append(f"FIX: record {i} field \"{key}\" must be a string.")
        lh = r.get("labor_hours")
        if isinstance(lh, bool) or not isinstance(lh, (int, float)):
            fixes.append(f"FIX: record {i} labor_hours must be a number.")
        if not isinstance(r.get("parts"), list):
            fixes.append(f"FIX: record {i} parts must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if not isinstance(got, dict) or set(got) != set(exp):
        return ["FAIL: top-level keys differ."]
    g_recs, e_recs = got["records"], exp["records"]
    if len(g_recs) != len(e_recs):
        return ["FAIL: wrong number of records."]
    for i, (g, e) in enumerate(zip(g_recs, e_recs)):
        for key in ("work_order", "equipment", "repair"):
            if type(g.get(key)) is not str or g.get(key) != e[key]:
                errors.append(f"FAIL: record {i} {key} mismatch.")
        gl, el = g.get("labor_hours"), e["labor_hours"]
        if isinstance(gl, bool) or not isinstance(gl, (int, float)) or not math.isclose(gl, el, rel_tol=0, abs_tol=1e-3):
            errors.append(f"FAIL: record {i} labor_hours mismatch.")
        gp, ep = g.get("parts"), e["parts"]
        if not isinstance(gp, list) or len(gp) != len(ep):
            errors.append(f"FAIL: record {i} parts count mismatch.")
            continue
        for j, (gpi, epi) in enumerate(zip(gp, ep)):
            if type(gpi.get("part_number")) is not str or gpi.get("part_number") != epi["part_number"]:
                errors.append(f"FAIL: record {i} part {j} number mismatch.")
            if type(gpi.get("quantity")) is not int or gpi.get("quantity") != epi["quantity"]:
                errors.append(f"FAIL: record {i} part {j} quantity mismatch.")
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
