#!/usr/bin/env python3
"""Two-layer checker for s0055 (visit scheduling inside protocol windows)."""
from __future__ import annotations

import argparse
import calendar
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

TOP = {"subject_id", "visits", "unplaced_count"}
VKEYS = {"visit_name", "visit_type", "target_date", "window_open", "window_close",
         "scheduled_date", "end_date", "status"}
TYPES = {"clinic_visit", "procedure", "inpatient_stay"}
STATUSES = {"on_target", "moved_within_window", "no_open_day"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _load(output: str):
    t = output.strip()
    if t.startswith("```"):
        lines = t.split("\n")
        lines = lines[1:]
        while lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:80]


def _date(s: Any):
    if not isinstance(s, str) or not DATE_RE.match(s) or not s.isascii():
        return None
    try:
        return datetime.date(int(s[:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return None


def _is_int(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and x == int(x)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with only the JSON object."]
    data, err = _load(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with only one JSON object, no extra words."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object with keys subject_id, visits, unplaced_count."]
    if set(data) != TOP:
        return ["FIX: Top-level keys must be exactly subject_id, visits, unplaced_count."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    sid = data["subject_id"]
    if not isinstance(sid, str) or sid not in text:
        fixes.append("FIX: subject_id must be copied exactly from the input.")
    visits = data["visits"]
    if not isinstance(visits, list) or not visits:
        fixes.append("FIX: visits must be a non-empty list, one entry per schedule row, in input order.")
        return fixes
    unplaced = 0
    for i, v in enumerate(visits):
        p = "visits[%d]" % i
        if not isinstance(v, dict):
            fixes.append("FIX: %s must be an object." % p)
            continue
        if set(v) != VKEYS:
            fixes.append("FIX: %s keys must be exactly: %s." % (p, ", ".join(sorted(VKEYS))))
            continue
        nm = v["visit_name"]
        if not isinstance(nm, str) or nm not in text:
            fixes.append("FIX: %s visit_name must be copied exactly from the input." % p)
        vt = v["visit_type"]
        if vt not in TYPES or not isinstance(vt, str):
            fixes.append("FIX: %s visit_type must be clinic_visit, procedure or inpatient_stay." % p)
        st = v["status"]
        if not isinstance(st, str) or st not in STATUSES:
            fixes.append("FIX: %s status must be on_target, moved_within_window or no_open_day." % p)
        ds = {}
        bad = False
        for k in ("target_date", "window_open", "window_close", "scheduled_date", "end_date"):
            d = _date(v[k])
            if d is None:
                fixes.append("FIX: %s %s must be a real date written YYYY-MM-DD." % (p, k))
                bad = True
            ds[k] = d
        if bad or not isinstance(st, str) or st not in STATUSES or vt not in TYPES:
            continue
        t, wo, wc = ds["target_date"], ds["window_open"], ds["window_close"]
        s, e = ds["scheduled_date"], ds["end_date"]
        if not (wo <= t <= wc):
            fixes.append("FIX: %s window_open must be <= target_date <= window_close." % p)
        if st == "no_open_day":
            unplaced += 1
        if vt == "inpatient_stay":
            if s != t or st != "on_target":
                fixes.append("FIX: %s inpatient stay is never moved: scheduled_date = target_date and status on_target." % p)
            if e < s:
                fixes.append("FIX: %s end_date (discharge) must not be before scheduled_date." % p)
        else:
            if e != s:
                fixes.append("FIX: %s end_date must equal scheduled_date for a clinic visit or procedure." % p)
            if st in ("on_target", "moved_within_window") and s.weekday() >= 5:
                fixes.append("FIX: %s scheduled_date %s is a %s; clinic and suite are closed on weekends." % (p, v["scheduled_date"], calendar.day_name[s.weekday()]))
            if st == "on_target" and s != t:
                fixes.append("FIX: %s status on_target needs scheduled_date = target_date." % p)
            if st == "moved_within_window":
                if s == t:
                    fixes.append("FIX: %s status moved_within_window needs a scheduled_date different from target_date." % p)
                if not (wo <= s <= wc):
                    fixes.append("FIX: %s scheduled_date is outside the window %s to %s." % (p, v["window_open"], v["window_close"]))
            if st == "no_open_day" and s != t:
                fixes.append("FIX: %s status no_open_day keeps scheduled_date = target_date." % p)
    uc = data["unplaced_count"]
    if not _is_int(uc) or uc != unplaced:
        fixes.append("FIX: unplaced_count must be the whole number of visits with status no_open_day (now %d)." % unplaced)
    return fixes


def _eq(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 6:
        return
    if isinstance(b, bool) or isinstance(a, bool):
        if type(a) is not type(b) or a != b:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(b, (int, float)):
        if not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append("FAIL: %s differs from the expected number." % path)
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append("FAIL: %s differs from the expected text." % path)
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a) != set(b):
            errs.append("FAIL: %s has the wrong keys." % path)
            return
        for k in b:
            _eq(a[k], b[k], path + "." + k, errs)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append("FAIL: %s has the wrong length." % path)
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _eq(x, y, "%s[%d]" % (path, i), errs)
    else:
        if a != b or type(a) is not type(b):
            errs.append("FAIL: %s differs from the expected value." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    exp = case.get("expected")
    if isinstance(exp, dict) and "visits" not in exp and "answer" in exp:
        exp = exp["answer"]
    data, err = _load(output) if isinstance(output, str) and output.strip() else (None, "empty")
    if err is not None:
        return errors or ["FAIL: output is not valid JSON."]
    cmp_errs: list[str] = []
    _eq(data, exp, "answer", cmp_errs)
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
