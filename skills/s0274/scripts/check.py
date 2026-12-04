#!/usr/bin/env python3
"""Two-layer checker for s0274 (survey data preparation).

Layer 1 (runtime): sees only the input text and the candidate answer.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

GROUPS = ["Coastal", "Inland", "Highland"]
STATUSES = ["ok", "duplicate", "missing", "out_of_range"]
INT_KEYS = {"sort_rank", "valid_count"}
TOP_KEYS = ["records", "valid_count", "weighted_mean"]
REC_KEYS = ["id", "group", "sort_rank", "status", "adjusted_value", "weighted_value"]
TOL = 0.005
FENCE = re.compile(r"^```(?:json)?(.*?)```$", re.S)


def _parse(output: Any):
    if not isinstance(output, str):
        return False, None
    text = output.strip()
    m = FENCE.match(text)
    if m:
        text = m.group(1).strip()
    try:
        return True, json.loads(text)
    except ValueError:
        return False, None


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Answer with one JSON object."]
    ok, data = _parse(output)
    if not ok:
        return ["FIX: Output is not valid JSON. Give one JSON object, no extra words, no fences."]
    if not isinstance(data, dict):
        return ["FIX: The answer must be a JSON object with records, valid_count, weighted_mean."]
    fixes: list[str] = []
    for k in TOP_KEYS:
        if k not in data:
            fixes.append("FIX: Missing top-level key '%s'." % k)
    for k in data:
        if k not in TOP_KEYS:
            fixes.append("FIX: Remove unknown top-level key '%s'." % k)
    if fixes:
        return fixes
    recs = data["records"]
    if not isinstance(recs, list) or not recs:
        return ["FIX: 'records' must be a non-empty list with one entry per raw row."]
    if not _is_int(data["valid_count"]):
        fixes.append("FIX: valid_count must be a whole number.")
    if not _is_num(data["weighted_mean"]):
        fixes.append("FIX: weighted_mean must be a number.")
    for n, r in enumerate(recs, 1):
        if not isinstance(r, dict):
            fixes.append("FIX: Record %d must be an object." % n)
            continue
        for k in REC_KEYS:
            if k not in r:
                fixes.append("FIX: Record %d is missing key '%s'." % (n, k))
        for k in r:
            if k not in REC_KEYS:
                fixes.append("FIX: Record %d has unknown key '%s'." % (n, k))
        if any(k not in r for k in REC_KEYS):
            continue
        if not isinstance(r["id"], str):
            fixes.append("FIX: Record %d id must be a string." % n)
        if r["group"] not in GROUPS:
            fixes.append("FIX: Record %d group must be Coastal, Inland or Highland." % n)
        if r["status"] not in STATUSES:
            fixes.append("FIX: Record %d status must be ok, duplicate, missing or out_of_range." % n)
        if not _is_int(r["sort_rank"]):
            fixes.append("FIX: Record %d sort_rank must be a whole number." % n)
        if not _is_num(r["adjusted_value"]):
            fixes.append("FIX: Record %d adjusted_value must be a number." % n)
        if not _is_num(r["weighted_value"]):
            fixes.append("FIX: Record %d weighted_value must be a number." % n)
    if fixes:
        return fixes

    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    seen: set = set()
    for n, r in enumerate(recs, 1):
        if text and r["id"] not in text:
            fixes.append("FIX: Record %d id '%s' is not in the raw file; copy ids exactly." % (n, r["id"]))
        if r["id"] in seen:
            if r["status"] != "duplicate":
                fixes.append("FIX: Record %d repeats an earlier id, so its status must be duplicate." % n)
        else:
            if r["status"] == "duplicate":
                fixes.append("FIX: Record %d is the first row with its id, so it is not a duplicate." % n)
            seen.add(r["id"])
        if r["status"] != "ok" and (abs(r["adjusted_value"]) > 1e-9 or abs(r["weighted_value"]) > 1e-9):
            fixes.append("FIX: Record %d is not ok, so adjusted_value and weighted_value must be 0." % n)

    order = sorted(range(len(recs)), key=lambda i: (GROUPS.index(recs[i]["group"]), i))
    for pos, i in enumerate(order, 1):
        if int(recs[i]["sort_rank"]) != pos:
            fixes.append("FIX: Record %d sort_rank should be %d (Coastal, Inland, Highland; file order inside a group)." % (i + 1, pos))

    n_ok = sum(1 for r in recs if r["status"] == "ok")
    if int(data["valid_count"]) != n_ok:
        fixes.append("FIX: valid_count should be %d, the number of ok rows." % n_ok)
    oks = [r for r in recs if r["status"] == "ok"]
    if not oks:
        if abs(data["weighted_mean"]) > 1e-9:
            fixes.append("FIX: With no ok rows weighted_mean must be 0.")
    elif all(r["adjusted_value"] >= 1 and r["weighted_value"] >= 1 for r in oks):
        wsum = sum(r["weighted_value"] for r in oks)
        wtot = sum(r["weighted_value"] / r["adjusted_value"] for r in oks)
        if wtot > 0:
            mean = wsum / wtot
            if abs(mean - data["weighted_mean"]) > 0.03 * max(1.0, abs(mean)):
                fixes.append("FIX: weighted_mean should be about %.2f: sum of weighted_value of ok rows divided by sum of their group weights." % mean)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp) != set(got):
            errs.append("FAIL: %s keys differ from the expected keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, (int, float)):
        key = path.split(".")[-1]
        if key in INT_KEYS:
            if not _is_int(got) or int(got) != int(exp):
                errs.append("FAIL: %s expected whole number %s." % (path, exp))
        else:
            if not _is_num(got) or abs(got - exp) >= TOL:
                errs.append("FAIL: %s expected %s." % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    ok, data = _parse(output)
    if not ok:
        return errors or ["FAIL: output is not JSON."]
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
