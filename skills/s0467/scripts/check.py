#!/usr/bin/env python3
"""Two-layer checker for s0467 (drawing and estimate review).

Layer 1 (runtime): sees only the input and the answer; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CIRCUIT_F = ["ok", "wire_too_small_for_breaker", "breaker_too_small_for_load", "voltage_drop_too_high"]
LINE_F = ["ok", "extension_wrong", "quantity_differs_from_drawing", "price_differs_from_book"]
PANEL_F = ["panel_total_correct", "panel_total_wrong"]
SUB_F = ["subtotal_correct", "subtotal_wrong"]
TOT_F = ["total_correct", "total_wrong"]
DISP_F = ["approve", "return_for_correction"]
TOP = ["project", "sheet", "circuit_reviews", "panel_total_finding", "estimate_reviews",
       "subtotal_finding", "total_finding", "corrected_total", "failed_circuits", "failed_lines",
       "disposition"]
MONEY_TOL = 0.004


def _isint(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Answer with one JSON object."
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Remove extra words and fences."


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    missing = [k for k in TOP if k not in obj]
    extra = [k for k in obj if k not in TOP]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing:
        return fixes
    for k in ("project", "sheet"):
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    for key, idk, allowed in (("circuit_reviews", "circuit_id", CIRCUIT_F), ("estimate_reviews", "item", LINE_F)):
        arr = obj[key]
        if not isinstance(arr, list) or not arr:
            fixes.append(f"FIX: {key} must be a non-empty list.")
            continue
        for i, r in enumerate(arr):
            if not isinstance(r, dict) or set(r) != {idk, "finding"}:
                fixes.append(f"FIX: {key}[{i}] must have exactly the keys {idk} and finding.")
                continue
            if not isinstance(r[idk], str):
                fixes.append(f"FIX: {key}[{i}].{idk} must be a string.")
            if r["finding"] not in allowed:
                fixes.append(f"FIX: {key}[{i}].finding must be one of: {', '.join(allowed)}.")
    for key, allowed in (("panel_total_finding", PANEL_F), ("subtotal_finding", SUB_F),
                         ("total_finding", TOT_F), ("disposition", DISP_F)):
        if obj[key] not in allowed or not isinstance(obj[key], str):
            fixes.append(f"FIX: {key} must be one of: {', '.join(allowed)}.")
    if not _isnum(obj["corrected_total"]) or obj["corrected_total"] < 0:
        fixes.append("FIX: corrected_total must be a non-negative number (no quotes, no $).")
    for k in ("failed_circuits", "failed_lines"):
        v = obj[k]
        if not (_isint(v) or (isinstance(v, float) and v.is_integer())) or v < 0:
            fixes.append(f"FIX: {k} must be a whole number, no quotes.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    fc = sum(1 for r in obj["circuit_reviews"] if r["finding"] != "ok")
    fl = sum(1 for r in obj["estimate_reviews"] if r["finding"] != "ok")
    if obj["failed_circuits"] != fc:
        fixes.append(f"FIX: failed_circuits must equal the number of circuit findings that are not ok ({fc}).")
    if obj["failed_lines"] != fl:
        fixes.append(f"FIX: failed_lines must equal the number of estimate findings that are not ok ({fl}).")
    clean = (fc == 0 and fl == 0 and obj["panel_total_finding"] == "panel_total_correct"
             and obj["subtotal_finding"] == "subtotal_correct" and obj["total_finding"] == "total_correct")
    want = "approve" if clean else "return_for_correction"
    if obj["disposition"] != want:
        fixes.append(f"FIX: disposition must be {want} given your findings.")
    if isinstance(case_input, str):
        norm = " ".join(case_input.split())
        for k in ("project", "sheet"):
            if " ".join(obj[k].split()) not in norm:
                fixes.append(f"FIX: {k} must be copied exactly from the input.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp) != set(got):
            errs.append(f"FAIL: {path} has wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, int):
        ok = (_isint(got) or (isinstance(got, float) and math.isfinite(got) and got.is_integer())) and got == exp
        if not ok:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, float):
        if not _isnum(got) or abs(got - exp) > MONEY_TOL:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} differs.")
    elif got != exp:
        errs.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    errs: list[str] = []
    _cmp(expected, obj, "answer", errs)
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
