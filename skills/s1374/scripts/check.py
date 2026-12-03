#!/usr/bin/env python3
"""Two-layer checker for s1374 prepress text block make-up."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    if set(obj.keys()) != {"job_name", "blocks"}:
        fixes.append("FIX: Output must have exactly the keys job_name and blocks.")
    if not isinstance(obj.get("blocks"), list):
        fixes.append("FIX: blocks must be a list.")
    return fixes


def _num_eq(a: Any, b: Any) -> bool:
    if type(a) not in (int, float) or type(b) not in (int, float):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-6)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if type(obj.get("job_name")) is not str or obj["job_name"] != exp["job_name"]:
        errors.append("FAIL: job_name mismatch.")
    got = obj.get("blocks", [])
    want = exp["blocks"]
    if len(got) != len(want):
        errors.append("FAIL: wrong number of blocks.")
        return errors
    for g, w in zip(got, want):
        if not isinstance(g, dict) or set(g.keys()) != {"block_id", "x_pt", "y_pt", "final_size_pt"}:
            errors.append("FAIL: block keys wrong.")
            continue
        if type(g["block_id"]) is not str or g["block_id"] != w["block_id"]:
            errors.append("FAIL: block_id mismatch.")
        if not _num_eq(g["x_pt"], w["x_pt"]):
            errors.append("FAIL: x_pt mismatch.")
        if not _num_eq(g["y_pt"], w["y_pt"]):
            errors.append("FAIL: y_pt mismatch.")
        if not _num_eq(g["final_size_pt"], w["final_size_pt"]):
            errors.append("FAIL: final_size_pt mismatch.")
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
