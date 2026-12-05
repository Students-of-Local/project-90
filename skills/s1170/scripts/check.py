#!/usr/bin/env python3
"""Two-layer checker for family s1170 (weekly schedule, deadlines, duty assignments).

Layer 1 (runtime): sees only the input text and the candidate output; prints FIX: lines.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

TOP_KEYS = {"issue_date", "assignments", "staff_load"}
A_KEYS = {"task_name", "staff_no", "start_date", "finish_date", "internal_deadline", "status"}
L_KEYS = {"name", "work_days", "week_hours", "assigned_hours", "status"}
A_STATUS = {"on_track", "at_risk", "late"}
L_STATUS = {"fits_week", "spills_over"}
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def _parse(output: Any):
    t = output.strip() if isinstance(output, str) else ""
    if not t:
        return None, "output is empty"
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    try:
        return json.loads(t), None
    except ValueError as e:
        return None, "output is not valid JSON (%s)" % e


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _date(v: Any):
    if not isinstance(v, str) or not DATE_RE.match(v):
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return ["FIX: " + err + ". Reply with one JSON object only."]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(data) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly issue_date, assignments, staff_load.")
        return fixes
    idt = _date(data["issue_date"])
    if idt is None:
        fixes.append("FIX: issue_date must be a real date written YYYY-MM-DD.")
    elif idt.weekday() != 4:
        fixes.append("FIX: issue_date must be the Friday before the week start.")
    asg = data["assignments"]
    load = data["staff_load"]
    if not isinstance(asg, list) or not asg:
        fixes.append("FIX: assignments must be a non-empty list, one entry per task.")
        asg = []
    if not isinstance(load, list) or not load:
        fixes.append("FIX: staff_load must be a non-empty list, one entry per staff member.")
        load = []
    nstaff = len(load)
    used_staff = set()
    for i, a in enumerate(asg):
        tag = "assignments[%d]" % i
        if not isinstance(a, dict) or set(a) != A_KEYS:
            fixes.append("FIX: %s must have exactly the keys task_name, staff_no, start_date, finish_date, internal_deadline, status." % tag)
            continue
        if not isinstance(a["task_name"], str) or (text and a["task_name"] not in text):
            fixes.append("FIX: %s task_name must be copied exactly from the work queue." % tag)
        sn = a["staff_no"]
        if not _is_int(sn) or int(sn) < 1 or (nstaff and int(sn) > nstaff):
            fixes.append("FIX: %s staff_no must be a roster number from 1 to %d." % (tag, nstaff))
        else:
            used_staff.add(int(sn))
        ds = {}
        for k in ("start_date", "finish_date", "internal_deadline"):
            ds[k] = _date(a[k])
            if ds[k] is None:
                fixes.append("FIX: %s %s must be a real date written YYYY-MM-DD." % (tag, k))
            elif ds[k].weekday() >= 5:
                fixes.append("FIX: %s %s falls on a weekend; use an open weekday." % (tag, k))
        if ds["start_date"] and ds["finish_date"] and ds["start_date"] > ds["finish_date"]:
            fixes.append("FIX: %s start_date is after finish_date." % tag)
        st = a["status"]
        if st not in A_STATUS or not isinstance(st, str):
            fixes.append("FIX: %s status must be on_track, at_risk or late." % tag)
        elif ds["finish_date"] and ds["internal_deadline"]:
            if (ds["finish_date"] <= ds["internal_deadline"]) != (st == "on_track"):
                fixes.append("FIX: %s status does not match finish_date versus internal_deadline." % tag)
    for i, s in enumerate(load):
        tag = "staff_load[%d]" % i
        if not isinstance(s, dict) or set(s) != L_KEYS:
            fixes.append("FIX: %s must have exactly the keys name, work_days, week_hours, assigned_hours, status." % tag)
            continue
        if not isinstance(s["name"], str) or (text and s["name"] not in text):
            fixes.append("FIX: %s name must be copied exactly from the roster." % tag)
        ok = True
        for k in ("work_days", "week_hours", "assigned_hours"):
            if not _is_int(s[k]) or int(s[k]) < 0:
                fixes.append("FIX: %s %s must be a whole number, 0 or more." % (tag, k))
                ok = False
        if ok and not 0 <= int(s["work_days"]) <= 5:
            fixes.append("FIX: %s work_days must be between 0 and 5." % tag)
        if not isinstance(s["status"], str) or s["status"] not in L_STATUS:
            fixes.append("FIX: %s status must be fits_week or spills_over." % tag)
        elif ok:
            want = "fits_week" if int(s["assigned_hours"]) <= int(s["week_hours"]) else "spills_over"
            if s["status"] != want:
                fixes.append("FIX: %s status must be %s (fits_week when assigned_hours <= week_hours)." % (tag, want))
            if (int(s["assigned_hours"]) > 0) != ((i + 1) in used_staff):
                fixes.append("FIX: %s assigned_hours disagrees with the staff_no values in assignments." % tag)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s should be %r" % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s should be %r" % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s should be %r" % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s should be %r" % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items" % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append("FAIL: %s keys should be %s" % (path, sorted(exp)))
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    else:
        if got != exp:
            errs.append("FAIL: %s should be %r" % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    data, err = _parse(output)
    if err:
        return errors or ["FAIL: " + err]
    _cmp(expected, data, "answer", errors)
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
