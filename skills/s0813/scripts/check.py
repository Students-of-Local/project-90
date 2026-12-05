#!/usr/bin/env python3
"""Two-layer checker for s0813 (orthoptic test interpretation).

Layer 1 (runtime): sees only the input and the answer; internal consistency.
Layer 2 (grade): runtime + exact comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TESTS = [
    "npc_break_cm",
    "distance_deviation_pd",
    "near_deviation_pd",
    "stereoacuity_arcsec",
    "va_worse_eye_logmar",
    "accommodation_amplitude_d",
]
INTERP = ["normal", "borderline", "abnormal"]
OVERALL = ["no_further_action", "recheck_3_months", "refer_ophthalmologist"]
KEYS = ["patient_id", "results", "abnormal_count", "borderline_count", "overall"]


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and nothing else."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing:
        return fixes
    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input)
    pid = obj["patient_id"]
    if not isinstance(pid, str) or not pid:
        fixes.append("FIX: patient_id must be the id string copied from the record.")
    elif pid not in text_in:
        fixes.append("FIX: patient_id must be copied character for character from the record.")
    res = obj["results"]
    abn = bor = 0
    if not isinstance(res, list) or not res:
        fixes.append("FIX: results must be a non-empty list with one entry per test line.")
    else:
        for i, r in enumerate(res):
            if not isinstance(r, dict) or set(r.keys()) != {"test", "interpretation"}:
                fixes.append(f"FIX: results[{i}] must have exactly the keys test and interpretation.")
                continue
            if r["test"] not in TESTS:
                fixes.append(f"FIX: results[{i}].test must be one of: " + ", ".join(TESTS) + ".")
            if r["interpretation"] not in INTERP:
                fixes.append(f"FIX: results[{i}].interpretation must be normal, borderline or abnormal.")
            elif r["interpretation"] == "abnormal":
                abn += 1
            elif r["interpretation"] == "borderline":
                bor += 1
    for key, val in (("abnormal_count", abn), ("borderline_count", bor)):
        got = obj[key]
        if not _is_int(got):
            fixes.append(f"FIX: {key} must be a whole number.")
        elif isinstance(res, list) and got != val:
            fixes.append(f"FIX: {key} should be {val} to match the results list.")
    if obj["overall"] not in OVERALL:
        fixes.append("FIX: overall must be one of: " + ", ".join(OVERALL) + ".")
    elif isinstance(res, list) and res:
        want = "refer_ophthalmologist" if abn else ("recheck_3_months" if bor else "no_further_action")
        if obj["overall"] != want:
            fixes.append(f"FIX: overall should be {want} for {abn} abnormal and {bor} borderline results.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 8:
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append(f"FAIL: {path} has wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append(f"FAIL: {path} should be a list.")
            return
        if len(exp) != len(got):
            errs.append(f"FAIL: {path} has {len(got)} items, expected {len(exp)}.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, int):
        if not (_is_int(got) and int(got) == exp):
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            errs.append(f"FAIL: {path} differs from expected.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    if isinstance(exp, dict) and "results" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    obj, err = _parse(output)
    if err:
        return errors or [err]
    _cmp(exp, obj, "answer", errors)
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
