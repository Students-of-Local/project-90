#!/usr/bin/env python3
"""Two-layer checker for s0012 (budget, payroll and transaction review).

Layer 1 (`check_runtime`): sees only the input and the candidate output.
Layer 2 (`check_grade`): runtime checks plus comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CATS = ["food", "beverage", "paper_goods", "cleaning", "repairs", "utilities", "equipment", "marketing"]
DECISIONS = ["ok", "unauthorized", "unbudgeted", "over_budget"]
BSTAT = ["within_budget", "over_budget"]
PSTAT = ["correct", "overpaid", "underpaid"]
TOL = 0.004

SPEC = {
    "transactions": {"ref": "str", "decision": DECISIONS},
    "budget_lines": {"category": CATS, "total_spent": "num", "remaining": "num", "status": BSTAT},
    "payroll": {"employee": "str", "expected_gross": "num", "status": PSTAT},
}
TOP_KEYS = ["transactions", "budget_lines", "payroll", "payroll_total_paid", "payroll_status"]


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str) -> Any:
    text = output.strip()
    if text.startswith("```"):
        lines = text.split(chr(10))
        if len(lines) >= 3 and lines[-1].strip() == "```":
            text = chr(10).join(lines[1:-1])
    return json.loads(text)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def _validate(data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object."]
    for k in TOP_KEYS:
        if k not in data:
            fixes.append("FIX: Missing key " + k + ".")
    for k in data:
        if k not in TOP_KEYS:
            fixes.append("FIX: Remove unknown key " + str(k) + ".")
    if fixes:
        return fixes
    for key, fields in SPEC.items():
        rows = data[key]
        if not isinstance(rows, list):
            fixes.append("FIX: " + key + " must be a list.")
            continue
        for i, row in enumerate(rows):
            where = key + "[" + str(i) + "]"
            if not isinstance(row, dict):
                fixes.append("FIX: " + where + " must be an object.")
                continue
            for f, kind in fields.items():
                if f not in row:
                    fixes.append("FIX: " + where + " is missing " + f + ".")
                    continue
                v = row[f]
                if kind == "str":
                    if not isinstance(v, str):
                        fixes.append("FIX: " + where + "." + f + " must be a string.")
                elif kind == "num":
                    if not _isnum(v):
                        fixes.append("FIX: " + where + "." + f + " must be a plain number, not text.")
                else:
                    if v not in kind:
                        fixes.append("FIX: " + where + "." + f + " must be one of " + ", ".join(kind) + ".")
            for f in row:
                if f not in fields:
                    fixes.append("FIX: " + where + " has unknown key " + str(f) + ".")
    if not _isnum(data["payroll_total_paid"]):
        fixes.append("FIX: payroll_total_paid must be a plain number.")
    if data["payroll_status"] not in BSTAT:
        fixes.append("FIX: payroll_status must be within_budget or over_budget.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = _parse(output)
    except ValueError:
        return ["FIX: Output is not valid JSON. Reply with one JSON object only, no extra words."]
    fixes = _validate(data)
    if fixes:
        return fixes
    src = _text(case_input)
    for i, row in enumerate(data["transactions"]):
        if row["ref"] not in src:
            fixes.append("FIX: transactions[" + str(i) + "].ref is not written like that in the input; copy it exactly.")
    for i, row in enumerate(data["payroll"]):
        if row["employee"] not in src:
            fixes.append("FIX: payroll[" + str(i) + "].employee is not written like that in the input; copy it exactly.")
    seen = set()
    for i, row in enumerate(data["budget_lines"]):
        if row["category"] in seen:
            fixes.append("FIX: budget_lines[" + str(i) + "] repeats a category; list each budget line once.")
        seen.add(row["category"])
        within = row["remaining"] >= -TOL
        if within and row["status"] != "within_budget":
            fixes.append("FIX: budget_lines[" + str(i) + "] remaining is 0 or more, so status is within_budget.")
        if not within and row["status"] != "over_budget":
            fixes.append("FIX: budget_lines[" + str(i) + "] remaining is below 0, so status is over_budget.")
    return fixes


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: " + path + " must be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: " + path + " has wrong keys.")
            return
        for k in exp:
            _compare(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append("FAIL: " + path + " must be a list.")
            return
        if len(exp) != len(got):
            errs.append("FAIL: " + path + " has the wrong number of entries.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _compare(e, g, path + "[" + str(i) + "]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, (int, float)):
        if not _isnum(got) or abs(float(got) - float(exp)) > TOL:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: " + path + " is wrong.")
    else:
        if got != exp:
            errs.append("FAIL: " + path + " is wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    try:
        data = _parse(output)
    except (ValueError, TypeError):
        errors.append("FAIL: output is not valid JSON.")
        return errors
    errs: list[str] = []
    _compare(expected, data, "answer", errs)
    return errors + errs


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
