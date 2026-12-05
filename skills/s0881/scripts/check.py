#!/usr/bin/env python3
"""Two-layer checker for s0881 (guard shift report).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

CATS = ["patrol_round", "visitor_log", "system_check", "equipment_damage",
        "property_damage", "theft", "unauthorized_person", "unusual_occurrence"]
ACTIVITY = {"patrol_round", "visitor_log", "system_check"}
ETYPES = ["daily_activity", "irregularity"]
PRIOS = ["routine", "review", "urgent"]
ACTIONS = ["none", "supervisor_notified", "police_called", "facilities_called"]
FOLLOWS = ["none", "supervisor_review", "police_report_copy", "work_order_copy"]
RTYPES = ["activity_only", "activity_with_incidents"]
TOP = ["report_date", "site", "officer", "report_type", "irregularity_count",
       "total_loss_usd", "entries"]
ENTRY = ["logged_at", "location", "narrative", "category", "entry_type", "priority",
         "action_taken", "follow_up", "loss_usd"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
TOL = 0.001


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _load(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    try:
        return json.loads(s), None
    except ValueError:
        return None, "FIX: Output is not a single valid JSON object. Remove extra text and fix syntax."


def _expected_priority(cat: str, loss: float) -> str:
    if cat in ACTIVITY:
        return "routine"
    if cat in ("theft", "unauthorized_person") or loss >= 1000:
        return "urgent"
    return "review"


def _expected_follow(cat: str, action: str) -> str:
    if cat in ACTIVITY:
        return "none"
    if action == "police_called":
        return "police_report_copy"
    if action == "facilities_called":
        return "work_order_copy"
    return "supervisor_review"


def _valid_date(s: str) -> bool:
    try:
        datetime.date.fromisoformat(s)
        return bool(DATE_RE.match(s))
    except ValueError:
        return False


def _valid_dt(s: str) -> bool:
    if not DT_RE.match(s):
        return False
    try:
        datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
        return True
    except ValueError:
        return False


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def _runtime(case_input: Any, output: str):
    fixes: list[str] = []
    data, err = _load(output)
    if err:
        return [err], None
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."], None
    missing = [k for k in TOP if k not in data]
    extra = [k for k in data if k not in TOP]
    if missing:
        fixes.append("FIX: Missing top-level keys: %s." % ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown top-level keys: %s." % ", ".join(extra))
    if missing:
        return fixes, data

    for k in ("report_date", "site", "officer", "report_type"):
        if not isinstance(data[k], str):
            fixes.append("FIX: %s must be a string." % k)
    if not _is_int(data["irregularity_count"]):
        fixes.append("FIX: irregularity_count must be a whole number (not a string).")
    if not _is_num(data["total_loss_usd"]):
        fixes.append("FIX: total_loss_usd must be a number (not a string).")
    if not isinstance(data["entries"], list) or not data["entries"]:
        fixes.append("FIX: entries must be a non-empty list, one object per log row.")
        return fixes, data
    if fixes:
        return fixes, data

    if not _valid_date(data["report_date"]):
        fixes.append("FIX: report_date must be a real date written YYYY-MM-DD.")
    if data["report_type"] not in RTYPES:
        fixes.append("FIX: report_type must be activity_only or activity_with_incidents.")

    irregular = 0
    total = 0.0
    for i, e in enumerate(data["entries"]):
        tag = "entries[%d]" % i
        if not isinstance(e, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        miss = [k for k in ENTRY if k not in e]
        ext = [k for k in e if k not in ENTRY]
        if miss:
            fixes.append("FIX: %s is missing keys: %s." % (tag, ", ".join(miss)))
        if ext:
            fixes.append("FIX: %s has unknown keys: %s." % (tag, ", ".join(ext)))
        if miss:
            continue
        bad_type = False
        for k in ENTRY:
            if k == "loss_usd":
                if not _is_num(e[k]):
                    fixes.append("FIX: %s.loss_usd must be a number." % tag)
                    bad_type = True
            elif not isinstance(e[k], str):
                fixes.append("FIX: %s.%s must be a string." % (tag, k))
                bad_type = True
        if bad_type:
            continue
        if not _valid_dt(e["logged_at"]):
            fixes.append("FIX: %s.logged_at must look like 2025-03-14T21:45:00Z." % tag)
        elif _valid_date(data["report_date"]):
            d0 = datetime.date.fromisoformat(data["report_date"])
            d1 = datetime.date.fromisoformat(e["logged_at"][:10])
            if (d1 - d0).days not in (0, 1):
                fixes.append("FIX: %s.logged_at must be the shift date or the next day." % tag)
        for k, allowed in (("category", CATS), ("entry_type", ETYPES), ("priority", PRIOS),
                           ("action_taken", ACTIONS), ("follow_up", FOLLOWS)):
            if e[k] not in allowed:
                fixes.append("FIX: %s.%s must be one of %s." % (tag, k, ", ".join(allowed)))
        if e["loss_usd"] < 0:
            fixes.append("FIX: %s.loss_usd cannot be negative." % tag)
        if e["category"] in CATS:
            want_t = "daily_activity" if e["category"] in ACTIVITY else "irregularity"
            if e["entry_type"] != want_t:
                fixes.append("FIX: %s entry_type must be %s for category %s." % (tag, want_t, e["category"]))
            if e["priority"] != _expected_priority(e["category"], e["loss_usd"]):
                fixes.append("FIX: %s priority should be %s (routine for activity; urgent for theft, unauthorized_person or loss 1000+; else review)." % (tag, _expected_priority(e["category"], e["loss_usd"])))
            if e["action_taken"] in ACTIONS and e["follow_up"] != _expected_follow(e["category"], e["action_taken"]):
                fixes.append("FIX: %s follow_up should be %s." % (tag, _expected_follow(e["category"], e["action_taken"])))
            if want_t == "irregularity":
                irregular += 1
        total += e["loss_usd"]

    if fixes:
        return fixes, data
    if int(data["irregularity_count"]) != irregular or not _is_int(data["irregularity_count"]):
        fixes.append("FIX: irregularity_count should be %d (entries with entry_type irregularity)." % irregular)
    if abs(data["total_loss_usd"] - total) > 0.005:
        fixes.append("FIX: total_loss_usd should be the sum of all loss_usd = %s." % round(total, 2))
    want_r = "activity_with_incidents" if irregular > 0 else "activity_only"
    if data["report_type"] != want_r:
        fixes.append("FIX: report_type should be %s." % want_r)

    inp = _input_text(case_input)

    def has(s: str) -> bool:
        return s in inp or json.dumps(s, ensure_ascii=False)[1:-1] in inp

    if inp.strip():
        if not has(data["site"]):
            fixes.append("FIX: site must be copied exactly from the log header.")
        if not has(data["officer"]):
            fixes.append("FIX: officer must be copied exactly from the log header.")
        if not has(data["report_date"]):
            fixes.append("FIX: report_date must be the shift date written in the log.")
        for i, e in enumerate(data["entries"]):
            if not has(e["location"]):
                fixes.append("FIX: entries[%d].location must be copied exactly from the log." % i)
            if not has(e["narrative"]):
                fixes.append("FIX: entries[%d].narrative must be copied exactly from the log." % i)
    return fixes, data


def check_runtime(case_input: Any, output: str) -> list[str]:
    return _runtime(case_input, output)[0]


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 12:
        return
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, (int, float)):
        if not _is_num(got) or abs(got - exp) > TOL:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(got) != set(exp):
            errs.append("FAIL: %s has wrong keys." % path)
        for k in exp:
            if k in got:
                _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
            else:
                errs.append("FAIL: %s.%s is missing." % (path, k))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    else:
        if got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes, data = _runtime(case.get("input", ""), output)
    errors = list(fixes)
    if data is None:
        return errors
    expected = case.get("expected")
    if isinstance(expected, dict) and "report_date" not in expected and isinstance(expected.get("answer"), dict):
        expected = expected["answer"]
    if expected is None:
        return errors
    cmp_errs: list[str] = []
    _cmp(expected, data, "answer", cmp_errs)
    return errors + cmp_errs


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
