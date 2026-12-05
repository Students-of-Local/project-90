#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KINDS = {"statute", "case_law", "policy_clause"}
YN = {"yes", "no"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def _is_int(v):
    return type(v) is int


def _is_num(v):
    return type(v) in (int, float) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj) != {"source", "summaries"}:
        return ["FIX: Top level must be an object with exactly the keys source and summaries."]
    src = obj["source"]
    if not isinstance(src, dict) or set(src) != {"source_title", "edition_year"}:
        fixes.append("FIX: source must have exactly source_title and edition_year.")
    elif not isinstance(src["source_title"], str) or not _is_int(src["edition_year"]):
        fixes.append("FIX: source_title must be a string and edition_year an integer.")
    if not isinstance(obj["summaries"], list):
        return fixes + ["FIX: summaries must be a list."]
    keys = {"citation", "kind", "jurisdiction", "effective_year", "penalty_amount", "notice_days", "applies"}
    for i, row in enumerate(obj["summaries"]):
        if not isinstance(row, dict) or set(row) != keys:
            fixes.append(f"FIX: summaries[{i}] must have exactly the keys {sorted(keys)}.")
            continue
        if row["kind"] not in KINDS:
            fixes.append(f"FIX: summaries[{i}].kind must be statute, case_law or policy_clause.")
        if row["applies"] not in YN:
            fixes.append(f"FIX: summaries[{i}].applies must be yes or no.")
        if not _is_int(row["effective_year"]) or not _is_int(row["notice_days"]):
            fixes.append(f"FIX: summaries[{i}] effective_year and notice_days must be integers.")
        if not _is_num(row["penalty_amount"]):
            fixes.append(f"FIX: summaries[{i}].penalty_amount must be a number with no separators.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output)
    if obj["source"] != exp["source"]:
        errors.append("FAIL: source differs from expected.")
    got, want = obj["summaries"], exp["summaries"]
    if len(got) != len(want):
        errors.append(f"FAIL: expected {len(want)} summaries, got {len(got)}.")
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        for k in w:
            gv, wv = g.get(k), w[k]
            if k == "penalty_amount":
                if not _is_num(gv) or abs(gv - wv) > 1e-9:
                    errors.append(f"FAIL: summaries[{i}].penalty_amount differs.")
            elif type(gv) is not type(wv) or gv != wv:
                errors.append(f"FAIL: summaries[{i}].{k} differs.")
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
