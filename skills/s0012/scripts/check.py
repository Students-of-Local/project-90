#!/usr/bin/env python3
"""Two-layer checker for s0012 (budget / authorization / payroll review)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

BUDGET_STATUS = ("over_budget", "near_limit", "on_track")
DECISIONS = ("ok", "unauthorized", "unbudgeted", "unauthorized_unbudgeted")
PAY_STATUS = ("over_scheduled", "within_schedule")
PAYROLL_STATUS = ("payroll_over", "payroll_within")
TOP_KEYS = {"budget_lines", "transactions", "payroll", "payroll_total", "payroll_status"}
TOL = 1e-6


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        rows = text.split("\n")
        rows = rows[1:]
        if rows and rows[-1].strip().startswith("```"):
            rows = rows[:-1]
        text = "\n".join(rows).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (%s). Reply with one JSON object only." % str(exc)[:60]


def _items(obj, key, keys, fixes):
    arr = obj.get(key)
    if not isinstance(arr, list) or not arr:
        fixes.append("FIX: '%s' must be a non-empty array." % key)
        return []
    good = []
    for i, it in enumerate(arr):
        if not isinstance(it, dict) or set(it.keys()) != set(keys):
            fixes.append("FIX: %s[%d] must be an object with exactly the keys %s." % (key, i, ", ".join(keys)))
        else:
            good.append(it)
    return good


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly: budget_lines, transactions, payroll, payroll_total, payroll_status.")
    src = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)

    def seen(s, where):
        if isinstance(s, str) and s not in src:
            fixes.append("FIX: %s '%s' does not appear in the input; copy it character for character." % (where, s))

    for it in _items(obj, "budget_lines", ("category", "remaining", "status"), fixes):
        if not isinstance(it["category"], str):
            fixes.append("FIX: budget_lines category must be a string.")
        else:
            seen(it["category"], "category")
        if not _isnum(it["remaining"]):
            fixes.append("FIX: remaining must be a plain number (no quotes, no commas, no $).")
        if it["status"] not in BUDGET_STATUS:
            fixes.append("FIX: budget status must be one of %s." % ", ".join(BUDGET_STATUS))
        elif _isnum(it["remaining"]):
            if (it["status"] == "over_budget") != (it["remaining"] < 0):
                fixes.append("FIX: status over_budget holds exactly when remaining is below 0 (%s)." % it["category"])
    for it in _items(obj, "transactions", ("ref", "decision"), fixes):
        if not isinstance(it["ref"], str):
            fixes.append("FIX: transaction ref must be a string.")
        else:
            seen(it["ref"], "ref")
        if it["decision"] not in DECISIONS:
            fixes.append("FIX: decision must be one of %s." % ", ".join(DECISIONS))
    for it in _items(obj, "payroll", ("employee", "status", "excess_hours"), fixes):
        if not isinstance(it["employee"], str):
            fixes.append("FIX: payroll employee must be a string.")
        else:
            seen(it["employee"], "employee")
        if it["status"] not in PAY_STATUS:
            fixes.append("FIX: payroll status must be one of %s." % ", ".join(PAY_STATUS))
        if not _isnum(it["excess_hours"]) or it["excess_hours"] < 0:
            fixes.append("FIX: excess_hours must be a number that is 0 or more.")
        elif it["status"] in PAY_STATUS and (it["status"] == "over_scheduled") != (it["excess_hours"] > 0):
            fixes.append("FIX: over_scheduled holds exactly when excess_hours is above 0 (%s)." % it["employee"])
    if "payroll_total" in obj and (not _isnum(obj["payroll_total"]) or obj["payroll_total"] < 0):
        fixes.append("FIX: payroll_total must be a plain number 0 or more.")
    if obj.get("payroll_status") not in PAYROLL_STATUS:
        fixes.append("FIX: payroll_status must be payroll_over or payroll_within.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, (int, float)):
        if not _isnum(got):
            errs.append("FAIL: %s should be a number." % path)
        elif abs(got - exp) > TOL:
            errs.append("FAIL: %s has the wrong value." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s has the wrong text." % path)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has the wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s has the wrong number of items." % path)
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: %s should be null." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output) if isinstance(output, str) else (None, "FAIL: no output")
    if err:
        return errors or ["FAIL: unparsable output"]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    _cmp(expected, obj, "answer", errors)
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
