#!/usr/bin/env python3
"""Two-layer checker for s0274 (clean records, weighted mean).

Layer 1 (runtime): sees only the input text and the candidate answer.
Layer 2 (grade): runtime checks + exact comparison with case["expected"].

Comparison rules: ids and statuses compare exactly (strings); counts must be
JSON integers (not booleans, not floats); total_weight and weighted_mean must be
JSON numbers within 0.0005 of the expected 2-decimal value.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = ("ok", "out_of_range", "duplicate_id")
KEYS = {"records", "valid_count", "excluded_count", "total_weight", "weighted_mean"}
INT_KEYS = ("valid_count", "excluded_count")
NUM_KEYS = ("total_weight", "weighted_mean")
TOL = 0.0005


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _parse(output: Any):
    if not isinstance(output, str):
        return None, ["FIX: Output must be text containing one JSON object."]
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    try:
        val = json.loads(text)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Answer with only one JSON object, no ``` fences, no extra text."]
    if not isinstance(val, dict):
        return None, ["FIX: Output must be a JSON object with keys records, valid_count, excluded_count, total_weight, weighted_mean."]
    return val, []


def _shape_fixes(val: dict, text: str) -> list[str]:
    fixes: list[str] = []
    keys = set(val.keys())
    if keys != KEYS:
        missing = sorted(KEYS - keys)
        extra = sorted(keys - KEYS)
        if missing:
            fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
        if extra:
            fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
        return fixes
    for k in INT_KEYS:
        if not _is_int(val[k]):
            fixes.append(f"FIX: {k} must be a whole number (JSON integer).")
    for k in NUM_KEYS:
        if not _is_num(val[k]):
            fixes.append(f"FIX: {k} must be a JSON number, not text.")
    recs = val["records"]
    if not isinstance(recs, list):
        fixes.append("FIX: records must be a list.")
        return fixes
    seen = set()
    ok_count = 0
    bad_item = False
    for i, r in enumerate(recs):
        if not isinstance(r, dict) or set(r.keys()) != {"id", "status"}:
            fixes.append(f"FIX: records[{i}] must be an object with exactly id and status.")
            bad_item = True
            continue
        rid, st = r["id"], r["status"]
        if not isinstance(rid, str) or not isinstance(st, str):
            fixes.append(f"FIX: records[{i}] id and status must be text.")
            bad_item = True
            continue
        if st not in STATUSES:
            fixes.append(f"FIX: records[{i}] status '{st}' must be ok, out_of_range or duplicate_id.")
        if rid not in text:
            fixes.append(f"FIX: records[{i}] id '{rid}' does not appear in the input; copy ids exactly.")
        if rid in seen and st != "duplicate_id":
            fixes.append(f"FIX: records[{i}] id '{rid}' appeared earlier, so its status must be duplicate_id.")
        if rid not in seen and st == "duplicate_id":
            fixes.append(f"FIX: records[{i}] id '{rid}' is the first one with that id, so it cannot be duplicate_id.")
        seen.add(rid)
        if st == "ok":
            ok_count += 1
    if not bad_item and all(_is_int(val[k]) for k in INT_KEYS):
        if val["valid_count"] != ok_count:
            fixes.append("FIX: valid_count must equal the number of records with status ok.")
        if val["valid_count"] + val["excluded_count"] != len(recs):
            fixes.append("FIX: valid_count + excluded_count must equal the number of records.")
    if all(_is_num(val[k]) for k in NUM_KEYS):
        if val["total_weight"] < 0:
            fixes.append("FIX: total_weight cannot be negative.")
        if ok_count == 0 and (abs(val["total_weight"]) > TOL or abs(val["weighted_mean"]) > TOL):
            fixes.append("FIX: with no ok records, total_weight and weighted_mean must be 0.")
        if ok_count > 0 and val["total_weight"] <= 0:
            fixes.append("FIX: total_weight must be the sum of the weights of the ok records.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    """Return FIX: lines. Empty list means pass."""
    val, fixes = _parse(output)
    if val is None:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    return _shape_fixes(val, text)


def _diff(exp: dict, got: dict) -> list[str]:
    errs: list[str] = []
    if set(exp.keys()) != set(got.keys()):
        return ["FAIL: keys differ from the expected answer."]
    er, gr = exp["records"], got["records"]
    if not isinstance(gr, list) or len(er) != len(gr):
        errs.append("FAIL: records list has the wrong length.")
    else:
        for i, (e, g) in enumerate(zip(er, gr)):
            if not isinstance(g, dict) or set(g.keys()) != {"id", "status"}:
                errs.append(f"FAIL: records[{i}] has the wrong shape.")
                continue
            for f in ("id", "status"):
                if not isinstance(g[f], str) or g[f] != e[f]:
                    errs.append(f"FAIL: records[{i}].{f} is wrong.")
    for k in INT_KEYS:
        if not _is_int(got[k]) or got[k] != exp[k]:
            errs.append(f"FAIL: {k} is wrong.")
    for k in NUM_KEYS:
        if not _is_num(got[k]) or abs(float(got[k]) - float(exp[k])) > TOL:
            errs.append(f"FAIL: {k} is wrong.")
    return errs


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Return FAIL:/FIX: lines. Empty list means pass."""
    errors = check_runtime(case["input"], output)
    val, _ = _parse(output)
    if val is None:
        return errors or ["FAIL: output is not a JSON object."]
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            exp = None
    if not isinstance(exp, dict) or set(exp.keys()) != KEYS:
        errors.append("FAIL: case has no usable expected answer.")
        return errors
    if set(val.keys()) == KEYS:
        errors.extend(_diff(exp, val))
    elif not errors:
        errors.append("FAIL: keys differ from the expected answer.")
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
