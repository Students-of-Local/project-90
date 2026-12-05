#!/usr/bin/env python3
"""Two-layer checker for s0881 (security shift report)."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

SECTIONS = ["daily_activity", "irregularity"]
TYPES = ["none", "equipment_damage", "property_damage", "theft", "unauthorized_person", "unusual_occurrence"]
FOLLOW = ["none", "supervisor_report", "supervisor_and_police_report"]
REPORT = ["daily_log_only", "incident_report"]
TOP = ["site", "officer", "shift_date", "entries", "irregularity_count", "report_type"]
ENTRY = ["time", "location", "section", "incident_type", "follow_up"]


def _parse(output: str):
    lines = output.strip().splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    text = " ".join(lines).strip()
    if not text:
        return None, "FIX: Output is empty. Answer with one JSON object."
    try:
        return json.loads(text), None
    except ValueError:
        return None, "FIX: Output is not valid JSON. Answer with exactly one JSON object and nothing else."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or len(s) != 10 or not s.isascii():
        return False
    if s[4] != "-" or s[7] != "-":
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def _nonempty(v: Any) -> bool:
    return isinstance(v, str) and v.strip() != ""


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object, not a list or a value."]
    fixes: list[str] = []
    if set(data.keys()) != set(TOP):
        fixes.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP) + ".")
    for k in ("site", "officer"):
        if not _nonempty(data.get(k)):
            fixes.append("FIX: '%s' must be the text copied from the log header." % k)
    if not _valid_date(data.get("shift_date")):
        fixes.append("FIX: 'shift_date' must be a real date written YYYY-MM-DD.")
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: 'entries' must be a non-empty list with one item per log line.")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    irregular = 0
    for i, e in enumerate(entries, 1):
        tag = "entries item %d" % i
        if not isinstance(e, dict) or set(e.keys()) != set(ENTRY):
            fixes.append("FIX: %s must have exactly the keys: %s." % (tag, ", ".join(ENTRY)))
            continue
        for k in ("time", "location"):
            if not _nonempty(e.get(k)):
                fixes.append("FIX: %s '%s' must be text copied from the log line." % (tag, k))
        t = e.get("time")
        if _nonempty(t) and t not in text:
            fixes.append("FIX: %s time '%s' does not appear in the log. Copy it exactly." % (tag, t))
        sec, typ, fu = e.get("section"), e.get("incident_type"), e.get("follow_up")
        ok = True
        if sec not in SECTIONS:
            fixes.append("FIX: %s section must be one of %s." % (tag, SECTIONS))
            ok = False
        if typ not in TYPES:
            fixes.append("FIX: %s incident_type must be one of %s." % (tag, TYPES))
            ok = False
        if fu not in FOLLOW:
            fixes.append("FIX: %s follow_up must be one of %s." % (tag, FOLLOW))
            ok = False
        if not ok:
            continue
        if sec == "irregularity":
            irregular += 1
        if sec == "daily_activity" and (typ != "none" or fu != "none"):
            fixes.append("FIX: %s is daily_activity so incident_type and follow_up must be none." % tag)
        if sec == "irregularity":
            if typ == "none" or fu == "none":
                fixes.append("FIX: %s is an irregularity so incident_type and follow_up cannot be none." % tag)
            if typ in ("theft", "unauthorized_person") and fu != "supervisor_and_police_report":
                fixes.append("FIX: %s theft or unauthorized_person always needs supervisor_and_police_report." % tag)
    count = data.get("irregularity_count")
    if not _is_int(count):
        fixes.append("FIX: 'irregularity_count' must be a plain whole number.")
    elif int(count) != irregular:
        fixes.append("FIX: 'irregularity_count' is %s but %d entries are irregularities." % (count, irregular))
    rt = data.get("report_type")
    if rt not in REPORT:
        fixes.append("FIX: 'report_type' must be one of %s." % REPORT)
    elif rt != ("incident_report" if irregular >= 1 else "daily_log_only"):
        fixes.append("FIX: 'report_type' must be incident_report when any irregularity exists, else daily_log_only.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s should be the integer %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has the wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: %s should be null." % path)
    else:
        if got != exp:
            errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data, err = _parse(output)
    if err:
        return errors or [err]
    if "expected" not in case:
        return errors + ["FAIL: case has no expected answer."]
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
