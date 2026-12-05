#!/usr/bin/env python3
"""Two-layer checker for s0467 (drawing and estimate review)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CIRC = ["conforms", "wire_too_small_for_breaker", "load_over_80_percent"]
QTY = ["matches_drawing", "differs_from_drawing"]
AMT = ["amount_correct", "amount_wrong"]
TOT = ["total_foots", "total_does_not_foot"]
OVR = ["approve", "return_for_correction"]
TOP = ["drawing_number", "circuit_reviews", "estimate_reviews", "stated_total_check", "corrected_total", "overall"]
TOL = 0.0005


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Answer with only the JSON object, no ``` fences and no extra text."


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def _obj_keys(obj: Any, keys: list[str], where: str, fixes: list[str]) -> bool:
    if not isinstance(obj, dict):
        fixes.append(f"FIX: {where} must be a JSON object.")
        return False
    missing = [k for k in keys if k not in obj]
    extra = [k for k in obj if k not in keys]
    if missing:
        fixes.append(f"FIX: {where} is missing key(s): {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: {where} has unknown key(s): {', '.join(extra)}. Remove them.")
    return not missing and not extra


def _enum(obj: dict, key: str, allowed: list[str], where: str, fixes: list[str]) -> None:
    v = obj.get(key)
    if not isinstance(v, str) or v not in allowed:
        fixes.append(f"FIX: {where}.{key} must be exactly one of {allowed}.")


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    text = _text(case_input)
    if not _obj_keys(data, TOP, "answer", fixes):
        return fixes
    dn = data["drawing_number"]
    if not isinstance(dn, str) or not dn or dn not in text:
        fixes.append("FIX: drawing_number must be copied character for character from the title block.")
    cr = data["circuit_reviews"]
    if not isinstance(cr, list) or not cr:
        fixes.append("FIX: circuit_reviews must be a non-empty list, one entry per circuit.")
    else:
        for i, row in enumerate(cr):
            w = f"circuit_reviews[{i}]"
            if _obj_keys(row, ["circuit_id", "finding"], w, fixes):
                cid = row["circuit_id"]
                if not isinstance(cid, str) or not cid or cid not in text:
                    fixes.append(f"FIX: {w}.circuit_id must be copied exactly from the circuit schedule.")
                _enum(row, "finding", CIRC, w, fixes)
    er = data["estimate_reviews"]
    if not isinstance(er, list) or not er:
        fixes.append("FIX: estimate_reviews must be a non-empty list, one entry per estimate row.")
    else:
        for i, row in enumerate(er):
            w = f"estimate_reviews[{i}]"
            if _obj_keys(row, ["item", "quantity_check", "amount_check", "corrected_amount"], w, fixes):
                it = row["item"]
                if not isinstance(it, str) or not it or it not in text:
                    fixes.append(f"FIX: {w}.item must be copied exactly from the estimate.")
                _enum(row, "quantity_check", QTY, w, fixes)
                _enum(row, "amount_check", AMT, w, fixes)
                if not _isnum(row["corrected_amount"]):
                    fixes.append(f"FIX: {w}.corrected_amount must be a plain number (drawing_count x unit_cost).")
    _enum(data, "stated_total_check", TOT, "answer", fixes)
    if not _isnum(data["corrected_total"]):
        fixes.append("FIX: corrected_total must be a plain number (sum of corrected amounts).")
    _enum(data, "overall", OVR, "answer", fixes)
    if not fixes and isinstance(cr, list) and isinstance(er, list):
        flagged = (
            any(r["finding"] != "conforms" for r in cr)
            or any(r["quantity_check"] != "matches_drawing" or r["amount_check"] != "amount_correct" for r in er)
            or data["stated_total_check"] != "total_foots"
        )
        want = "return_for_correction" if flagged else "approve"
        if data["overall"] != want:
            fixes.append(f"FIX: overall must be {want} given your own findings.")
        total = round(sum(r["corrected_amount"] for r in er), 2)
        if abs(total - data["corrected_total"]) > 0.0105:
            fixes.append(f"FIX: corrected_total must equal the sum of corrected_amount values ({total:.2f}).")
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append(f"FAIL: {path} should be an object.")
            return
        if set(exp) != set(got):
            out.append(f"FAIL: {path} has wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append(f"FAIL: {path} should be a list of {len(exp)} entries.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", out)
    elif isinstance(exp, bool):
        if got is not exp:
            out.append(f"FAIL: {path} wrong boolean.")
    elif _isnum(exp):
        if not _isnum(got) or abs(got - exp) > TOL:
            out.append(f"FAIL: {path} expected {exp}, got {got!r}.")
    else:
        if not isinstance(got, str) or got != exp:
            out.append(f"FAIL: {path} expected {exp!r}, got {got!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data, err = _parse(output)
    if err:
        return [err]
    _cmp(case["expected"], data, "answer", errors)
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
