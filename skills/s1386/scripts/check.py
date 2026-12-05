#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def check_runtime(case_input, output):
    fixes = []
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if set(data.keys()) != {"part_no", "results"}:
        fixes.append("FIX: Output must have exactly the keys part_no and results.")
    if not isinstance(data.get("results"), list):
        fixes.append("FIX: results must be an array.")
    for r in data.get("results", []) if isinstance(data.get("results"), list) else []:
        if not isinstance(r, dict) or set(r.keys()) != {"name", "status"}:
            fixes.append("FIX: each result needs exactly name and status.")
        elif r["status"] not in ("within", "out", "missing"):
            fixes.append("FIX: status must be within, out, or missing.")
    return fixes


def check_grade(case, output):
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if got["part_no"] != exp["part_no"]:
        errors.append("FAIL: part_no differs")
    if len(got["results"]) != len(exp["results"]):
        errors.append("FAIL: wrong number of results")
    for g, e in zip(got["results"], exp["results"]):
        if g["name"] != e["name"]:
            errors.append("FAIL: name differs for " + e["name"])
        if g["status"] != e["status"]:
            errors.append("FAIL: status differs for " + e["name"])
    return errors


def main():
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
