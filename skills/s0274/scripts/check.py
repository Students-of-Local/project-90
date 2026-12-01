#!/usr/bin/env python3
"""Two-layer checker for s0274 (range check + weighting + weighted mean).

Layer 1 check_runtime: input + answer only; shape and internal consistency.
Layer 2 check_grade: runtime + exact comparison to case["expected"].
Numbers are compared with tolerance 0.001 (answers have 2 decimals).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOL = 0.001
TOP_KEYS = {"records", "kept_count", "total_weight", "weighted_mean"}
REC_KEYS = {"id", "status", "weighted_value"}


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be text containing one JSON object."
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```"):
        return None, "FIX: Do not use ``` fences; output only the JSON object."
    try:
        obj = json.loads(text)
    except Exception:
        return None, "FIX: Output is not valid JSON (no extra text before or after the object)."
    return obj, None


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing keys: %s." % ", ".join(missing))
        if extra:
            fixes.append("FIX: Remove unknown keys: %s." % ", ".join(extra))
        return fixes
    if not isinstance(obj["records"], list):
        return ["FIX: records must be an array."]
    if not _is_int(obj["kept_count"]) or obj["kept_count"] < 0:
        fixes.append("FIX: kept_count must be a whole number (integer) >= 0.")
    for k in ("total_weight", "weighted_mean"):
        if not _is_num(obj[k]):
            fixes.append("FIX: %s must be a JSON number, not text." % k)
    for i, r in enumerate(obj["records"]):
        if not isinstance(r, dict):
            fixes.append("FIX: records[%d] must be an object." % i)
            continue
        if set(r.keys()) != REC_KEYS:
            fixes.append("FIX: records[%d] must have exactly the keys id, status, weighted_value." % i)
            continue
        if not isinstance(r["id"], str):
            fixes.append("FIX: records[%d].id must be a string." % i)
        if r["status"] not in ("kept", "dropped") or not isinstance(r["status"], str):
            fixes.append('FIX: records[%d].status must be "kept" or "dropped".' % i)
        if not _is_num(r["weighted_value"]):
            fixes.append("FIX: records[%d].weighted_value must be a JSON number." % i)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    recs = obj["records"]
    if not recs:
        return ["FIX: records must list every input record."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    pos = 0
    for i, r in enumerate(recs):
        j = text.find(r["id"], pos) if r["id"] else -1
        if j < 0:
            fixes.append("FIX: records[%d].id '%s' not found in order in the input; copy ids exactly, in input order." % (i, r["id"]))
        else:
            pos = j + len(r["id"])
    kept = sum(1 for r in recs if r["status"] == "kept")
    if kept != obj["kept_count"]:
        fixes.append("FIX: kept_count is %s but %d records have status kept." % (obj["kept_count"], kept))
    for i, r in enumerate(recs):
        if r["status"] == "dropped" and abs(r["weighted_value"]) > TOL:
            fixes.append("FIX: records[%d] is dropped so weighted_value must be 0." % i)
    if obj["total_weight"] < 0:
        fixes.append("FIX: total_weight cannot be negative.")
    if kept == 0 and (abs(obj["total_weight"]) > TOL or abs(obj["weighted_mean"]) > TOL):
        fixes.append("FIX: With no kept records, total_weight and weighted_mean must be 0.")
    if kept > 0 and obj["total_weight"] <= 0:
        fixes.append("FIX: total_weight must be the positive sum of kept weights.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    errs: list[str] = []
    if set(obj.keys()) != set(exp.keys()):
        return ["FAIL: keys differ from expected."]
    if len(obj["records"]) != len(exp["records"]):
        errs.append("FAIL: expected %d records, got %d." % (len(exp["records"]), len(obj["records"])))
    else:
        for i, (a, e) in enumerate(zip(obj["records"], exp["records"])):
            if a["id"] != e["id"]:
                errs.append("FAIL: records[%d].id should be %r." % (i, e["id"]))
            if a["status"] != e["status"]:
                errs.append("FAIL: records[%d].status should be %r." % (i, e["status"]))
            if abs(a["weighted_value"] - e["weighted_value"]) > TOL:
                errs.append("FAIL: records[%d].weighted_value should be %s." % (i, e["weighted_value"]))
    if obj["kept_count"] != exp["kept_count"]:
        errs.append("FAIL: kept_count should be %s." % exp["kept_count"])
    for k in ("total_weight", "weighted_mean"):
        if abs(obj[k] - exp[k]) > TOL:
            errs.append("FAIL: %s should be %s." % (k, exp[k]))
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
