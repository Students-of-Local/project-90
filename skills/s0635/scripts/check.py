#!/usr/bin/env python3
"""Two-layer checker for s0635 (outside-reading bibliography).

Layer 1 (runtime): sees only the input and the answer; checks shape and internal consistency.
Layer 2 (grade): runtime plus exact comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("include", "skip_not_specialized", "skip_off_topic", "skip_too_old", "skip_duplicate")
TOP_KEYS = {"items", "included_count", "weeks_needed", "semester_fit"}
ITEM_KEYS = {"author", "title", "decision", "rank", "week"}


def _load(output: str):
    text = output.strip()
    m = re.match(r"^```(?:json)?\s*\n(.*)\n```$", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, str(exc)


def _intlike(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj, err = _load(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with only one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with keys items, included_count, weeks_needed, semester_fit."]
    if set(obj.keys()) != TOP_KEYS:
        missing = sorted(TOP_KEYS - set(obj.keys()))
        extra = sorted(set(obj.keys()) - TOP_KEYS)
        return ["FIX: Top-level keys wrong. Missing: %s. Unexpected: %s." % (missing, extra)]
    items = obj["items"]
    if not isinstance(items, list) or not items:
        return ["FIX: items must be a non-empty list with one object per candidate record."]
    ranks = []
    weeks_by_rank = []
    n_include = 0
    max_week = 0
    for idx, it in enumerate(items, start=1):
        tag = "items[%d]" % idx
        if not isinstance(it, dict) or set(it.keys()) != ITEM_KEYS:
            fixes.append("FIX: %s must have exactly the keys author, title, decision, rank, week." % tag)
            continue
        if not isinstance(it["author"], str) or not isinstance(it["title"], str):
            fixes.append("FIX: %s author and title must be strings." % tag)
        if it["decision"] not in DECISIONS:
            fixes.append("FIX: %s decision must be one of %s." % (tag, ", ".join(DECISIONS)))
            continue
        if not _intlike(it["rank"]) or not _intlike(it["week"]):
            fixes.append("FIX: %s rank and week must be whole numbers." % tag)
            continue
        r, w = int(it["rank"]), int(it["week"])
        if it["decision"] == "include":
            n_include += 1
            if r < 1 or w < 1:
                fixes.append("FIX: %s is included, so rank and week must be 1 or more." % tag)
            ranks.append(r)
            weeks_by_rank.append((r, w))
            max_week = max(max_week, w)
        else:
            if r != 0 or w != 0:
                fixes.append("FIX: %s is skipped, so rank and week must both be 0." % tag)
    if fixes:
        return fixes
    if sorted(ranks) != list(range(1, n_include + 1)):
        fixes.append("FIX: Ranks of included records must be exactly 1..%d with no gaps or repeats." % n_include)
    weeks_by_rank.sort()
    prev = 0
    for r, w in weeks_by_rank:
        if w < prev or w > prev + 1 or (prev == 0 and w != 1):
            fixes.append("FIX: Weeks must start at 1 and rise by at most 1 per step in rank order.")
            break
        prev = w
    if not _intlike(obj["included_count"]) or int(obj["included_count"]) != n_include:
        fixes.append("FIX: included_count must equal the number of items with decision include (%d)." % n_include)
    if not _intlike(obj["weeks_needed"]) or int(obj["weeks_needed"]) != max_week:
        fixes.append("FIX: weeks_needed must equal the highest week given (%d; 0 if none)." % max_week)
    if obj["semester_fit"] not in ("fits", "too_long"):
        fixes.append("FIX: semester_fit must be fits or too_long.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
        return
    if isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            errs.append("FAIL: %s should be a number." % path)
            return
        if isinstance(exp, int) or float(exp).is_integer():
            if not float(got).is_integer() or abs(float(got) - float(exp)) > 1e-9:
                errs.append("FAIL: %s has the wrong value." % path)
        elif abs(float(got) - float(exp)) > 1e-6:
            errs.append("FAIL: %s has the wrong value." % path)
        return
    if isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
        return
    if isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d entries." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has the wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
        return
    if got != exp:
        errs.append("FAIL: %s has the wrong value." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj, err = _load(output)
    if err is not None:
        return ["FAIL: output is not valid JSON."]
    errs: list[str] = []
    _cmp(expected, obj, "answer", errs)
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
