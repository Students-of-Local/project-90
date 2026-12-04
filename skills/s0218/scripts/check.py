#!/usr/bin/env python3
"""Two-layer checker for s0218 (milestone and deliverable monitoring).

Layer 1 (runtime): sees only the input and the answer; self-consistency and schema.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

STATUSES = ["done_on_time", "done_late", "overdue", "at_risk", "due_soon", "upcoming"]
TYPES = ["milestone", "deliverable"]
OVERALL = ["green", "amber", "red"]
TOP_KEYS = ["project", "items", "overdue_count", "at_risk_count", "overall"]
ITEM_KEYS = ["name", "item_type", "status", "days_late"]


def _parse(output: str):
    text = (output or "").strip()
    if not text:
        return None, "FIX: Output is empty. Reply with the JSON object only."
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: The answer must be a JSON object with keys " + ", ".join(TOP_KEYS) + "."]
    missing = [k for k in TOP_KEYS if k not in data]
    extra = [k for k in data if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing key(s): " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown key(s): " + ", ".join(map(str, extra)) + ".")
    if fixes:
        return fixes

    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    ntext = _norm(text)

    if not isinstance(data["project"], str):
        fixes.append("FIX: project must be a string copied from the tracker title.")
    elif _norm(data["project"]) not in ntext:
        fixes.append("FIX: project '%s' does not appear in the input; copy the project name exactly." % data["project"])

    items = data["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list with one object per tracker row.")
        return fixes

    n_over = 0
    n_risk = 0
    for i, it in enumerate(items, 1):
        tag = "items[%d]" % i
        if not isinstance(it, dict):
            fixes.append("FIX: %s must be an object with keys %s." % (tag, ", ".join(ITEM_KEYS)))
            continue
        miss = [k for k in ITEM_KEYS if k not in it]
        ext = [k for k in it if k not in ITEM_KEYS]
        if miss:
            fixes.append("FIX: %s is missing key(s): %s." % (tag, ", ".join(miss)))
        if ext:
            fixes.append("FIX: %s has unknown key(s): %s." % (tag, ", ".join(map(str, ext))))
        if miss or ext:
            continue
        if not isinstance(it["name"], str):
            fixes.append("FIX: %s name must be a string." % tag)
        elif _norm(it["name"]) not in ntext:
            fixes.append("FIX: %s name '%s' does not appear in the input; copy it character for character." % (tag, it["name"]))
        if it["item_type"] not in TYPES:
            fixes.append("FIX: %s item_type must be milestone or deliverable." % tag)
        status = it["status"]
        if status not in STATUSES:
            fixes.append("FIX: %s status must be one of %s." % (tag, ", ".join(STATUSES)))
            continue
        if not _is_int(it["days_late"]) or it["days_late"] < 0:
            fixes.append("FIX: %s days_late must be a whole number 0 or more (not text)." % tag)
            continue
        late = int(it["days_late"])
        if status in ("done_late", "overdue") and late <= 0:
            fixes.append("FIX: %s is %s so days_late must be above 0." % (tag, status))
        if status not in ("done_late", "overdue") and late != 0:
            fixes.append("FIX: %s is %s so days_late must be 0." % (tag, status))
        if status == "overdue":
            n_over += 1
        if status == "at_risk":
            n_risk += 1

    for key, want in (("overdue_count", n_over), ("at_risk_count", n_risk)):
        if not _is_int(data[key]):
            fixes.append("FIX: %s must be a whole number." % key)
        elif int(data[key]) != want:
            fixes.append("FIX: %s must equal the number of items with that status (%d), not %s." % (key, want, data[key]))
    if data["overall"] not in OVERALL:
        fixes.append("FIX: overall must be green, amber or red.")
    else:
        if n_over >= 2:
            want_o = "red"
        elif n_over == 1 or n_risk >= 1:
            want_o = "amber"
        else:
            want_o = "green"
        if data["overall"] != want_o:
            fixes.append("FIX: With %d overdue and %d at_risk items, overall must be %s." % (n_over, n_risk, want_o))
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, (int, float)):
        if isinstance(act, bool) or not isinstance(act, (int, float)):
            errs.append("FAIL: %s has the wrong type (number expected)." % path)
        elif isinstance(exp, int) or float(exp).is_integer():
            if not _is_int(act) or int(act) != int(exp):
                errs.append("FAIL: %s is %s, expected %s." % (path, act, exp))
        elif abs(float(act) - float(exp)) > 1e-9:
            errs.append("FAIL: %s is %s, expected %s." % (path, act, exp))
    elif isinstance(exp, str):
        if not isinstance(act, str):
            errs.append("FAIL: %s has the wrong type (string expected)." % path)
        elif act != exp:
            errs.append("FAIL: %s is %r, expected %r." % (path, act, exp))
    elif isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append("FAIL: %s must be an object." % path)
            return
        for k in exp:
            if k not in act:
                errs.append("FAIL: %s.%s is missing." % (path, k))
            else:
                _cmp(exp[k], act[k], path + "." + k, errs)
        for k in act:
            if k not in exp:
                errs.append("FAIL: %s.%s is not allowed." % (path, k))
    elif isinstance(exp, list):
        if not isinstance(act, list):
            errs.append("FAIL: %s must be a list." % path)
            return
        if len(act) != len(exp):
            errs.append("FAIL: %s has %d entries, expected %d." % (path, len(act), len(exp)))
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, "%s[%d]" % (path, i), errs)
    else:
        if act != exp:
            errs.append("FAIL: %s differs from the expected value." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    data, err = _parse(output)
    if err:
        if not errors:
            errors.append(err)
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
