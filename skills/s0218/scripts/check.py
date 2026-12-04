#!/usr/bin/env python3
"""Deterministic two-layer checker for s0218 (milestone and deliverable monitoring).

Layer 1 (runtime): sees only the input text and the answer; checks shape, enums,
copied text and internal consistency. Messages name the rule, never the answer.
Layer 2 (grade): runtime plus an exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = ["done_on_time", "done_late", "overdue", "slipping", "at_risk", "on_track"]
OVERALLS = ["red", "amber", "green"]
TOP_KEYS = ["project", "items", "overdue_count", "slipping_count", "at_risk_count", "overall"]
ITEM_KEYS = ["id", "status"]


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    t = output.strip()
    if t.startswith("```") and t.endswith("```") and len(t) >= 6:
        inner = t[3:-3]
        if inner.startswith("json"):
            inner = inner[4:]
        t = inner.strip()
    return json.loads(t)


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
        return ["FIX: Output is empty. Answer with one JSON object."]
    try:
        data = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Return exactly one JSON object with no extra words."]
    if not isinstance(data, dict):
        return ["FIX: The top level must be a JSON object."]
    text = _input_text(case_input)

    missing = [k for k in TOP_KEYS if k not in data]
    extra = [k for k in data if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing top-level key(s): " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown top-level key(s): " + ", ".join(str(k) for k in extra) + ".")

    if "project" in data:
        p = data["project"]
        if not isinstance(p, str) or not p:
            fixes.append("FIX: project must be a non-empty string.")
        elif p not in text:
            fixes.append("FIX: project must be copied character for character from the tracker.")

    statuses: list[str] = []
    items = data.get("items")
    if "items" in data:
        if not isinstance(items, list) or not items:
            fixes.append("FIX: items must be a non-empty list with one entry per tracker row.")
        else:
            seen = set()
            for i, it in enumerate(items):
                tag = "items[%d]" % i
                if not isinstance(it, dict):
                    fixes.append("FIX: %s must be an object with keys id and status." % tag)
                    continue
                if sorted(it.keys()) != sorted(ITEM_KEYS):
                    fixes.append("FIX: %s must have exactly the keys id and status." % tag)
                iid = it.get("id")
                if not isinstance(iid, str) or not iid:
                    fixes.append("FIX: %s.id must be a non-empty string." % tag)
                else:
                    if iid not in text:
                        fixes.append("FIX: %s.id must be copied exactly from a tracker row id." % tag)
                    if iid in seen:
                        fixes.append("FIX: %s.id repeats an earlier id; list each row once." % tag)
                    seen.add(iid)
                st = it.get("status")
                if not isinstance(st, str) or st not in STATUSES:
                    fixes.append("FIX: %s.status must be one of: %s." % (tag, ", ".join(STATUSES)))
                else:
                    statuses.append(st)

    all_valid = isinstance(items, list) and items and len(statuses) == len(items)
    counts = {}
    for key, st in (("overdue_count", "overdue"), ("slipping_count", "slipping"), ("at_risk_count", "at_risk")):
        if key in data:
            v = data[key]
            if not _isint(v) or v < 0:
                fixes.append("FIX: %s must be a whole number of 0 or more, written as a JSON integer." % key)
            else:
                counts[key] = int(v)
                if all_valid and int(v) != statuses.count(st):
                    fixes.append("FIX: %s must equal how many of your items have status %s." % (key, st))

    if "overall" in data:
        ov = data["overall"]
        if not isinstance(ov, str) or ov not in OVERALLS:
            fixes.append("FIX: overall must be one of: red, amber, green.")
        elif all_valid:
            if statuses.count("overdue") > 0:
                want = "red"
            elif statuses.count("slipping") + statuses.count("at_risk") > 0:
                want = "amber"
            else:
                want = "green"
            if ov != want:
                fixes.append("FIX: overall breaks the rule: red when any item is overdue, else amber when any item is slipping or at_risk, else green. Apply it to your own statuses.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s differs from the reference answer." % path)
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append("FAIL: %s differs from the reference answer." % path)
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s differs from the reference answer." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s differs from the reference answer." % path)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s has the wrong length or type." % path)
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has the wrong keys or type." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: %s differs from the reference answer." % path)
    else:
        if got != exp:
            errs.append("FAIL: %s differs from the reference answer." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    data = _parse(output)
    errs: list[str] = []
    _cmp(expected, data, "answer", errs)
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
