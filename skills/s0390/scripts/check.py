#!/usr/bin/env python3
"""Two-layer checker for s0390 (drawing + inspection report judgement)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP = ["drawing_number", "revision", "unit", "features", "nonconforming_count", "disposition"]
FEAT = ["feature", "measured", "lower_limit", "upper_limit", "status"]
STATUS = ("in_tolerance", "oversize", "undersize")
UNITS = ("mm", "in")
DISP = ("accept", "reject")
TOL = 5e-5
EPS = 1e-9


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except ValueError:
        return None, "FIX: Output is not a single valid JSON object. Reply with only the JSON object, no extra text."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    for k in TOP:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in TOP:
            fixes.append(f"FIX: Unknown key '{k}'. Remove it.")
    if fixes:
        return fixes
    for k in ("drawing_number", "revision"):
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    if obj["unit"] not in UNITS or not isinstance(obj["unit"], str):
        fixes.append("FIX: 'unit' must be exactly 'mm' or 'in'.")
    if obj["disposition"] not in DISP or not isinstance(obj["disposition"], str):
        fixes.append("FIX: 'disposition' must be exactly 'accept' or 'reject'.")
    if not _is_int(obj["nonconforming_count"]) or obj["nonconforming_count"] < 0:
        fixes.append("FIX: 'nonconforming_count' must be a whole number, 0 or more.")
    feats = obj["features"]
    if not isinstance(feats, list) or not feats:
        fixes.append("FIX: 'features' must be a non-empty list.")
        return fixes
    for i, f in enumerate(feats):
        if not isinstance(f, dict):
            fixes.append(f"FIX: features[{i}] must be an object.")
            continue
        for k in FEAT:
            if k not in f:
                fixes.append(f"FIX: features[{i}] is missing '{k}'.")
        for k in f:
            if k not in FEAT:
                fixes.append(f"FIX: features[{i}] has unknown key '{k}'.")
        if any(k not in f for k in FEAT):
            continue
        if not isinstance(f["feature"], str):
            fixes.append(f"FIX: features[{i}].feature must be a string.")
        for k in ("measured", "lower_limit", "upper_limit"):
            if not _is_num(f[k]):
                fixes.append(f"FIX: features[{i}].{k} must be a plain number.")
        if not isinstance(f["status"], str) or f["status"] not in STATUS:
            fixes.append(f"FIX: features[{i}].status must be in_tolerance, oversize or undersize.")
    return fixes


def _consistency(obj: dict) -> list[str]:
    fixes: list[str] = []
    bad = 0
    for i, f in enumerate(obj["features"]):
        lo, hi, m = f["lower_limit"], f["upper_limit"], f["measured"]
        if lo > hi + EPS:
            fixes.append(f"FIX: features[{i}] lower_limit is above upper_limit. Recompute nominal - minus and nominal + plus.")
        if m < lo - EPS:
            want = "undersize"
        elif m > hi + EPS:
            want = "oversize"
        else:
            want = "in_tolerance"
        if f["status"] != want:
            fixes.append(f"FIX: features[{i}] status should be {want} for measured {m} with limits {lo} to {hi} (equal to a limit is in_tolerance).")
        if f["status"] != "in_tolerance":
            bad += 1
    if obj["nonconforming_count"] != bad:
        fixes.append(f"FIX: nonconforming_count should be {bad}, the number of features not in_tolerance.")
    want_d = "accept" if bad == 0 else "reject"
    if obj["disposition"] != want_d:
        fixes.append(f"FIX: disposition should be {want_d}.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if obj["drawing_number"] not in text:
        fixes.append("FIX: drawing_number must be copied exactly from the title block.")
    if obj["revision"] not in text:
        fixes.append("FIX: revision must be copied exactly from the title block.")
    for i, f in enumerate(obj["features"]):
        if f["feature"] not in text:
            fixes.append(f"FIX: features[{i}].feature must be copied exactly from the input.")
    fixes.extend(_consistency(obj))
    return fixes


def _num_eq(a: Any, b: Any) -> bool:
    return _is_num(a) and _is_num(b) and abs(a - b) <= TOL


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    errors = _shape(obj)
    if errors:
        return errors
    errors = _consistency(obj)
    exp = case.get("expected")
    if isinstance(exp, dict) and "features" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    if not isinstance(exp, dict):
        return errors + ["FAIL: case has no expected answer."]
    for k in ("drawing_number", "revision", "unit", "disposition"):
        if obj[k] != exp.get(k):
            errors.append(f"FAIL: {k} is {obj[k]!r}, expected {exp.get(k)!r}.")
    if not _is_int(obj["nonconforming_count"]) or obj["nonconforming_count"] != exp.get("nonconforming_count"):
        errors.append("FAIL: nonconforming_count differs from expected.")
    ef = exp.get("features", [])
    if len(obj["features"]) != len(ef):
        errors.append("FAIL: wrong number of features.")
        return errors
    for i, (g, e) in enumerate(zip(obj["features"], ef)):
        if g["feature"] != e["feature"]:
            errors.append(f"FAIL: features[{i}].feature differs from expected.")
        if g["status"] != e["status"]:
            errors.append(f"FAIL: features[{i}].status differs from expected.")
        for k in ("measured", "lower_limit", "upper_limit"):
            if not _num_eq(g[k], e[k]):
                errors.append(f"FAIL: features[{i}].{k} differs from expected.")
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
