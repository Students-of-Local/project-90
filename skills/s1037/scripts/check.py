#!/usr/bin/env python3
"""Two-layer checker for s1037 (merge, sort, compile, retrieve account records).

runtime: sees only the input text and the answer; checks shape and internal consistency.
grade:   runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

DEPTS = ["Accounts", "Billing", "Facilities", "Records"]
DISPS = ["kept", "superseded", "updated", "added"]
TOP = ["records", "department_totals", "merged_count", "grand_total", "retrieved_count", "retrieved_total"]
REC = ["record_id", "name", "disposition", "current_department", "current_amount", "sort_rank", "retrieved"]
TOT = ["department", "count", "total"]
MAXFIX = 12


def _isint(v: Any) -> bool:
    return type(v) is int


def _load(output: str):
    t = output.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    try:
        return json.loads(t), None
    except ValueError as e:
        return None, "FIX: Output is not valid JSON (%s). Reply with one JSON object only." % e


def _shape(o: Any) -> list[str]:
    f: list[str] = []
    if not isinstance(o, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(o) != set(TOP):
        f.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP) + ".")
        return f
    for k in TOP[2:]:
        if not _isint(o[k]) or o[k] < 0:
            f.append("FIX: '%s' must be a whole number, 0 or more." % k)
    recs = o["records"]
    if not isinstance(recs, list) or not recs:
        f.append("FIX: 'records' must be a non-empty list with one object per input row.")
    else:
        for i, r in enumerate(recs, 1):
            if not isinstance(r, dict) or set(r) != set(REC):
                f.append("FIX: records item %d must have exactly the keys: %s." % (i, ", ".join(REC)))
                continue
            if not isinstance(r["record_id"], str) or not isinstance(r["name"], str):
                f.append("FIX: records item %d: record_id and name must be text." % i)
            if r["disposition"] not in DISPS:
                f.append("FIX: records item %d: disposition must be one of %s." % (i, ", ".join(DISPS)))
            if r["current_department"] not in DEPTS + ["none"]:
                f.append("FIX: records item %d: current_department must be Accounts, Billing, Facilities, Records or none." % i)
            for k in ("current_amount", "sort_rank"):
                if not _isint(r[k]) or r[k] < 0:
                    f.append("FIX: records item %d: %s must be a whole number, 0 or more (no commas, no $)." % (i, k))
            if r["retrieved"] not in ("yes", "no"):
                f.append("FIX: records item %d: retrieved must be yes or no." % i)
    tots = o["department_totals"]
    if not isinstance(tots, list) or len(tots) != 4:
        f.append("FIX: 'department_totals' must list 4 objects: Accounts, Billing, Facilities, Records.")
    else:
        for i, t in enumerate(tots):
            if not isinstance(t, dict) or set(t) != set(TOT):
                f.append("FIX: department_totals item %d must have exactly: department, count, total." % (i + 1))
            elif t["department"] != DEPTS[i]:
                f.append("FIX: department_totals item %d must be %s." % (i + 1, DEPTS[i]))
            elif not _isint(t["count"]) or not _isint(t["total"]) or t["count"] < 0 or t["total"] < 0:
                f.append("FIX: department_totals %s: count and total must be whole numbers." % DEPTS[i])
    return f


def _consistency(o: dict, text: str) -> list[str]:
    f: list[str] = []
    recs = o["records"]
    ids = Counter(r["record_id"] for r in recs)
    for r in recs:
        if r["record_id"] not in text:
            f.append("FIX: record_id '%s' is not in the input; copy ids exactly." % r["record_id"])
        if r["name"] not in text:
            f.append("FIX: name '%s' is not in the input; copy names exactly." % r["name"])
        d = r["disposition"]
        n = ids[r["record_id"]]
        if d in ("kept", "added") and n != 1:
            f.append("FIX: id %s appears twice, so its rows are superseded (master) and updated (incoming)." % r["record_id"])
        if d in ("superseded", "updated") and n != 2:
            f.append("FIX: id %s is %s but appears only once in records." % (r["record_id"], d))
        if d == "superseded":
            if r["current_department"] != "none" or r["current_amount"] != 0 or r["sort_rank"] != 0 or r["retrieved"] != "no":
                f.append("FIX: superseded row %s must have current_department none, current_amount 0, sort_rank 0, retrieved no." % r["record_id"])
        else:
            if r["current_department"] == "none" or r["sort_rank"] < 1:
                f.append("FIX: row %s (%s) needs a real department and a sort_rank of 1 or more." % (r["record_id"], d))
    for rid, n in ids.items():
        if n == 2:
            ds = sorted(r["disposition"] for r in recs if r["record_id"] == rid)
            if ds != ["superseded", "updated"]:
                f.append("FIX: id %s appears twice: the master row is superseded and the incoming row is updated." % rid)
        elif n > 2:
            f.append("FIX: id %s appears %d times; check the rows." % (rid, n))
    if f:
        return f
    active = [r for r in recs if r["disposition"] != "superseded"]
    ordered = sorted(active, key=lambda r: (DEPTS.index(r["current_department"]), r["name"].casefold(), r["record_id"]))
    for n, r in enumerate(ordered, 1):
        if r["sort_rank"] != n:
            f.append("FIX: sort_rank of %s (%s) should be %d: order by department, then name A-Z, number 1.. across the list." % (r["record_id"], r["name"], n))
    t_by = {t["department"]: t for t in o["department_totals"]}
    for d in DEPTS:
        rows = [r for r in active if r["current_department"] == d]
        if t_by[d]["count"] != len(rows):
            f.append("FIX: department_totals %s count should be %d." % (d, len(rows)))
        s = sum(r["current_amount"] for r in rows)
        if t_by[d]["total"] != s:
            f.append("FIX: department_totals %s total should be %d." % (d, s))
    if o["merged_count"] != len(active):
        f.append("FIX: merged_count should be %d (rows that are not superseded)." % len(active))
    if o["grand_total"] != sum(r["current_amount"] for r in active):
        f.append("FIX: grand_total should be the sum of the four department totals.")
    yes = [r for r in recs if r["retrieved"] == "yes"]
    if o["retrieved_count"] != len(yes):
        f.append("FIX: retrieved_count should be %d." % len(yes))
    if o["retrieved_total"] != sum(r["current_amount"] for r in yes):
        f.append("FIX: retrieved_total should be the sum of current_amount of the yes rows.")
    if yes:
        if any(r["disposition"] == "superseded" for r in yes):
            f.append("FIX: a superseded row cannot be retrieved.")
        depts = {r["current_department"] for r in yes}
        if len(depts) > 1:
            f.append("FIX: all retrieved rows must be in the one department named in the request.")
        else:
            d = next(iter(depts))
            mn = min(r["current_amount"] for r in yes)
            for r in active:
                if r["current_department"] == d and r["retrieved"] == "no" and r["current_amount"] >= mn:
                    f.append("FIX: row %s is in %s with amount %d, so it should be retrieved yes." % (r["record_id"], d, r["current_amount"]))
    return f


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    o, err = _load(output)
    if err:
        return [err]
    fixes = _shape(o)
    if not fixes:
        text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
        fixes = _consistency(o, text)
    return fixes[:MAXFIX]


def _eq(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= MAXFIX:
        return
    if isinstance(b, dict):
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
        if type(a) is not type(b) or a != b:
            errs.append("FAIL: %s is %r, expected %r." % (path, a, b))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    o, err = _load(output) if isinstance(output, str) else (None, "FAIL: not text")
    if err:
        return errors or ["FAIL: output is not valid JSON."]
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    errs: list[str] = []
    _eq(o, expected, "answer", errs)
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
