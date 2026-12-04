#!/usr/bin/env python3
"""Two-layer checker for s0055 (subject visit scheduling)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = ("scheduled", "needs_review")
VISIT_KEYS = {"visit_name", "scheduled_date", "end_date", "status"}


def _to_date(s: Any):
    if not isinstance(s, str) or not DATE_RE.match(s):
        return None
    try:
        return date(int(s[:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return None


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except ValueError:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object only: no ``` fences, no extra words."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(obj.keys()) != {"subject_id", "visits"}:
        fixes.append('FIX: Top-level keys must be exactly "subject_id" and "visits".')
        return fixes
    sid = obj["subject_id"]
    if not isinstance(sid, str) or sid not in text:
        fixes.append("FIX: subject_id must be copied exactly from the input.")
    visits = obj["visits"]
    if not isinstance(visits, list) or not visits:
        fixes.append('FIX: "visits" must be a non-empty list, one entry per schedule row, in input order.')
        return fixes
    for i, v in enumerate(visits):
        tag = "visits[%d]" % i
        if not isinstance(v, dict) or set(v.keys()) != VISIT_KEYS:
            fixes.append("FIX: %s must have exactly the keys visit_name, scheduled_date, end_date, status." % tag)
            continue
        if not isinstance(v["visit_name"], str) or v["visit_name"] not in text:
            fixes.append("FIX: %s visit_name must be copied exactly from the input." % tag)
        sd = _to_date(v["scheduled_date"])
        ed = _to_date(v["end_date"])
        if sd is None:
            fixes.append("FIX: %s scheduled_date must be a real date written YYYY-MM-DD." % tag)
        if ed is None:
            fixes.append("FIX: %s end_date must be a real date written YYYY-MM-DD." % tag)
        if v["status"] not in STATUSES or not isinstance(v["status"], str):
            fixes.append('FIX: %s status must be "scheduled" or "needs_review".' % tag)
        if sd and ed:
            if ed < sd:
                fixes.append("FIX: %s end_date is before scheduled_date." % tag)
            elif v["status"] == "scheduled" and ed == sd and sd.weekday() >= 5:
                fixes.append("FIX: %s is booked on a Saturday or Sunday; clinic visits and procedures need a weekday." % tag)
    return fixes


def _cmp(path: str, exp: Any, got: Any, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (type(got) is bool and got == exp):
            errs.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, int):
        ok = (type(got) is int and got == exp) or (type(got) is float and got.is_integer() and int(got) == exp)
        if not ok:
            errs.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, float):
        if type(got) not in (int, float) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            errs.append("FAIL: %s expected %r" % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s expected a list of length %d" % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp("%s[%d]" % (path, i), e, g, errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s expected keys %s" % (path, sorted(exp.keys())))
            return
        for k in exp:
            _cmp(path + "." + k, exp[k], got[k], errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: %s expected null" % path)
    else:
        if got != exp:
            errs.append("FAIL: %s mismatch" % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    got = _parse(output) if isinstance(output, str) else None
    if got is None:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    _cmp("$", expected, got, errors)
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
