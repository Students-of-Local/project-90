#!/usr/bin/env python3
"""Two-layer checker for s0315 (deliverable submission gate).

Layer 1 (runtime): sees only the input and the answer; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CHECKS = ["critical_defects", "major_defects", "pass_rate", "signoff"]
TOP = ["project", "results", "submitted_count", "held_count", "batch_status"]
ROW = ["name", "decision", "failed_checks", "pass_rate_percent", "timing", "days_late"]


def _isint(x: Any) -> bool:
    return type(x) is int


def _isnum(x: Any) -> bool:
    return type(x) in (int, float)


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Write the JSON object."]
    try:
        obj = json.loads(output.strip())
    except Exception:
        return ["FIX: Output is not valid JSON. Output only one JSON object, no ``` fences, no extra words."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object, not a list or a value."]
    for k in TOP:
        if k not in obj:
            fixes.append("FIX: Missing top-level key '%s'." % k)
    for k in obj:
        if k not in TOP:
            fixes.append("FIX: Remove unknown top-level key '%s'." % k)
    if fixes:
        return fixes
    text = _input_text(case_input)
    if not isinstance(obj["project"], str) or obj["project"] not in text:
        fixes.append("FIX: 'project' must be the project name copied exactly from the packet.")
    results = obj["results"]
    if not isinstance(results, list) or not results:
        fixes.append("FIX: 'results' must be a non-empty list with one row per deliverable.")
        return fixes
    sub = 0
    held = 0
    for i, row in enumerate(results):
        tag = "results[%d]" % i
        if not isinstance(row, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        bad_keys = False
        for k in ROW:
            if k not in row:
                fixes.append("FIX: %s is missing key '%s'." % (tag, k))
                bad_keys = True
        for k in row:
            if k not in ROW:
                fixes.append("FIX: %s has unknown key '%s'." % (tag, k))
                bad_keys = True
        if bad_keys:
            continue
        if not isinstance(row["name"], str) or row["name"] not in text:
            fixes.append("FIX: %s name must be copied exactly from the register." % tag)
        fc = row["failed_checks"]
        fc_ok = isinstance(fc, list) and all(isinstance(c, str) and c in CHECKS for c in fc)
        if not fc_ok:
            fixes.append("FIX: %s failed_checks must be a list using only %s." % (tag, ", ".join(CHECKS)))
        else:
            idx = [CHECKS.index(c) for c in fc]
            if idx != sorted(set(idx)):
                fixes.append("FIX: %s failed_checks must be in the order %s with no repeats." % (tag, ", ".join(CHECKS)))
        if row["decision"] not in ("submit", "hold") or not isinstance(row["decision"], str):
            fixes.append("FIX: %s decision must be 'submit' or 'hold'." % tag)
        elif fc_ok:
            if row["decision"] == "submit" and fc:
                fixes.append("FIX: %s has failed checks so decision must be 'hold'." % tag)
            if row["decision"] == "hold" and not fc:
                fixes.append("FIX: %s has no failed checks so decision must be 'submit'." % tag)
        if row["decision"] == "submit":
            sub += 1
        elif row["decision"] == "hold":
            held += 1
        pr = row["pass_rate_percent"]
        if not _isnum(pr) or pr < 0 or pr > 100:
            fixes.append("FIX: %s pass_rate_percent must be a number from 0 to 100 (no quotes, no %% sign)." % tag)
        if row["timing"] not in ("on_time", "late") or not isinstance(row["timing"], str):
            fixes.append("FIX: %s timing must be 'on_time' or 'late'." % tag)
        dl = row["days_late"]
        if not _isint(dl) or dl < 0:
            fixes.append("FIX: %s days_late must be a whole number, 0 or more." % tag)
        elif isinstance(row["timing"], str):
            if row["timing"] == "late" and dl == 0:
                fixes.append("FIX: %s is late so days_late must be 1 or more." % tag)
            if row["timing"] == "on_time" and dl != 0:
                fixes.append("FIX: %s is on_time so days_late must be 0." % tag)
    if not _isint(obj["submitted_count"]) or obj["submitted_count"] != sub:
        fixes.append("FIX: submitted_count must be the number of rows with decision 'submit' (%d)." % sub)
    if not _isint(obj["held_count"]) or obj["held_count"] != held:
        fixes.append("FIX: held_count must be the number of rows with decision 'hold' (%d)." % held)
    if held == 0:
        want = "all_submitted"
    elif sub == 0:
        want = "none_submitted"
    else:
        want = "partial"
    if obj["batch_status"] != want:
        fixes.append("FIX: batch_status must be '%s' for these counts." % want)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        for k in exp:
            if k not in got:
                errs.append("FAIL: %s.%s is missing." % (path, k))
        for k in got:
            if k not in exp:
                errs.append("FAIL: %s.%s is not allowed." % (path, k))
        for k in exp:
            if k in got:
                _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append("FAIL: %s should be a list." % path)
            return
        if len(exp) != len(got):
            errs.append("FAIL: %s has %d items, expected %d." % (path, len(got), len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if type(got) is not bool or got != exp:
            errs.append("FAIL: %s is wrong." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s is wrong (expected %r)." % (path, exp))
    elif isinstance(exp, (int, float)):
        if path.endswith("pass_rate_percent") or isinstance(exp, float):
            if not _isnum(got) or abs(float(got) - float(exp)) > 0.005:
                errs.append("FAIL: %s is wrong (expected %s)." % (path, exp))
        else:
            if not _isint(got) or got != exp:
                errs.append("FAIL: %s is wrong (expected %s)." % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s is wrong." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is not valid JSON."]
    got = json.loads(output.strip())
    errs: list[str] = []
    _cmp(expected, got, "answer", errs)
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
