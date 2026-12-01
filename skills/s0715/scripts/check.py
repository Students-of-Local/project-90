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
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(data.keys()) != {"event", "results"}:
        fixes.append("FIX: Object must have exactly the keys event and results.")
    if not isinstance(data.get("event"), str):
        fixes.append("FIX: event must be a string.")
    results = data.get("results")
    if not isinstance(results, list):
        fixes.append("FIX: results must be an array.")
        return fixes
    for i, r in enumerate(results):
        if not isinstance(r, dict) or set(r.keys()) != {"rank", "competitor", "score"}:
            fixes.append(f"FIX: results[{i}] must have exactly rank, competitor, score.")
            continue
        if type(r["rank"]) is not int or r["rank"] < 1:
            fixes.append(f"FIX: results[{i}].rank must be an integer >= 1.")
        if not isinstance(r["competitor"], str):
            fixes.append(f"FIX: results[{i}].competitor must be a string.")
        if type(r["score"]) not in (int, float) or not math.isfinite(r["score"]):
            fixes.append(f"FIX: results[{i}].score must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if type(data["event"]) is not str or data["event"] != exp["event"]:
        errors.append("FAIL: event differs from expected.")
    if len(data["results"]) != len(exp["results"]):
        errors.append("FAIL: wrong number of results.")
        return errors
    for i, (got, want) in enumerate(zip(data["results"], exp["results"])):
        if type(got["rank"]) is not int or got["rank"] != want["rank"]:
            errors.append(f"FAIL: results[{i}].rank differs.")
        if type(got["competitor"]) is not str or got["competitor"] != want["competitor"]:
            errors.append(f"FAIL: results[{i}].competitor differs.")
        if type(got["score"]) not in (int, float) or not math.isclose(got["score"], want["score"], rel_tol=0, abs_tol=1e-9):
            errors.append(f"FAIL: results[{i}].score differs.")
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
