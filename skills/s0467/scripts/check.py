#!/usr/bin/env python3
"""Two-layer checker for s0467 (electrical drawing package review).

Layer 1 (runtime): sees only the input text and the answer. Prints FIX: lines.
Layer 2 (grade): structure checks plus an exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

TOL = 0.001
TOP = ["project", "revision_status", "estimate_lines", "corrected_total", "total_status",
       "circuit_checks", "issue_count", "decision"]
LINE_KEYS = ["item", "correct_amount", "line_status"]
CIRC_KEYS = ["circuit", "finding"]
REV = ("match", "mismatch")
STATUS = ("correct", "wrong")
FINDINGS = ("conforms", "breaker_exceeds_wire", "load_over_80_percent")
DECISIONS = ("approve", "return_for_correction")


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be text containing one JSON object."
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    def bad(c):
        raise ValueError(c)

    try:
        return json.loads(text, parse_constant=bad), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Give exactly one JSON object and nothing else."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    return _is_num(v) and float(v).is_integer()


def _keys(obj: Any, keys: list[str], label: str) -> list[str]:
    if not isinstance(obj, dict):
        return [f"FIX: {label} must be a JSON object."]
    f = []
    for k in keys:
        if k not in obj:
            f.append(f'FIX: {label} is missing key "{k}".')
    for k in obj:
        if k not in keys:
            f.append(f'FIX: {label} has unknown key "{k}"; remove it.')
    return f


def _structure(out: Any) -> list[str]:
    f = _keys(out, TOP, "Answer")
    if f:
        return f
    if not isinstance(out["project"], str):
        f.append("FIX: project must be a string.")
    if out["revision_status"] not in REV:
        f.append("FIX: revision_status must be match or mismatch.")
    if out["total_status"] not in STATUS:
        f.append("FIX: total_status must be correct or wrong.")
    if out["decision"] not in DECISIONS:
        f.append("FIX: decision must be approve or return_for_correction.")
    if not _is_num(out["corrected_total"]):
        f.append("FIX: corrected_total must be a plain number (no $, no commas, no quotes).")
    if not _is_int(out["issue_count"]) or isinstance(out["issue_count"], str):
        f.append("FIX: issue_count must be a whole number.")
    lines = out["estimate_lines"]
    circs = out["circuit_checks"]
    if not isinstance(lines, list) or not lines:
        f.append("FIX: estimate_lines must be a non-empty list.")
    else:
        for i, ln in enumerate(lines):
            lab = f"estimate_lines[{i}]"
            kf = _keys(ln, LINE_KEYS, lab)
            f += kf
            if kf:
                continue
            if not isinstance(ln["item"], str):
                f.append(f"FIX: {lab}.item must be a string.")
            if not _is_num(ln["correct_amount"]):
                f.append(f"FIX: {lab}.correct_amount must be a plain number.")
            if ln["line_status"] not in STATUS:
                f.append(f"FIX: {lab}.line_status must be correct or wrong.")
    if not isinstance(circs, list) or not circs:
        f.append("FIX: circuit_checks must be a non-empty list.")
    else:
        for i, c in enumerate(circs):
            lab = f"circuit_checks[{i}]"
            kf = _keys(c, CIRC_KEYS, lab)
            f += kf
            if kf:
                continue
            if not isinstance(c["circuit"], str):
                f.append(f"FIX: {lab}.circuit must be a string.")
            if c["finding"] not in FINDINGS:
                f.append(f"FIX: {lab}.finding must be conforms, breaker_exceeds_wire or load_over_80_percent.")
    if f:
        return f

    # Internal consistency.
    total = Decimal("0")
    for i, ln in enumerate(lines):
        amt = Decimal(str(ln["correct_amount"]))
        if amt != amt.quantize(Decimal("0.01")):
            f.append(f"FIX: estimate_lines[{i}].correct_amount must have at most 2 decimals.")
        total += amt
    if abs(float(total) - float(out["corrected_total"])) > 0.005:
        f.append(f"FIX: corrected_total must be the sum of the correct_amount values, which is {total}.")
    wrong = sum(1 for ln in lines if ln["line_status"] == "wrong")
    bad = sum(1 for c in circs if c["finding"] != "conforms")
    issues = wrong + (1 if out["total_status"] == "wrong" else 0) + bad + (1 if out["revision_status"] == "mismatch" else 0)
    if float(out["issue_count"]) != issues:
        f.append(f"FIX: issue_count should be {issues}: wrong lines + wrong total + nonconforming circuits + revision mismatch.")
    want = "approve" if issues == 0 else "return_for_correction"
    if out["decision"] != want:
        f.append(f"FIX: decision must be {want} when issue_count is {issues}.")
    return f


def _norm(s: str) -> str:
    return " ".join(s.split())


def check_runtime(case_input: Any, output: str) -> list[str]:
    out, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(out)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    text = _norm(text)
    if _norm(out["project"]) not in text:
        fixes.append("FIX: project is not found in the input; copy it character for character.")
    for ln in out["estimate_lines"]:
        if _norm(ln["item"]) not in text:
            fixes.append(f'FIX: item "{ln["item"]}" is not found in the input; copy the description exactly.')
    for c in out["circuit_checks"]:
        if _norm(c["circuit"]) not in text:
            fixes.append(f'FIX: circuit "{c["circuit"]}" is not found in the input; copy the label exactly.')
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, (int, float)):
        if not _is_num(got):
            errs.append(f"FAIL: {path} must be a number.")
        elif isinstance(exp, int) or float(exp).is_integer() and path == "issue_count":
            if not float(got).is_integer() or float(got) != float(exp):
                errs.append(f"FAIL: {path} should be {exp}.")
        elif abs(float(got) - float(exp)) > TOL:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} entries in input order.")
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} must be an object with keys {sorted(exp.keys())}.")
        else:
            for k in exp:
                _cmp(exp[k], got[k], f"{path}.{k}" if path else k, errs)
    elif exp is None:
        if got is not None:
            errs.append(f"FAIL: {path} should be null.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    out, err = _parse(output)
    if err:
        return [err]
    errors = _structure(out)
    if errors:
        return errors
    expected = case.get("expected")
    if expected is None:
        return ["FAIL: case has no expected answer."]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is not valid JSON."]
    _cmp(expected, out, "", errors)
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
