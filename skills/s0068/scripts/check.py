#!/usr/bin/env python3
"""Two-layer checker for s0068 (loss prevention exception and cash review)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

OVERALL = ["adherent", "follow_up_needed"]
DECISIONS = ["compliant", "over_count", "missing_approval", "both"]
STATUSES = ["within_tolerance", "investigate", "escalate"]
TOP_KEYS = ["overall", "exception_reviews", "drawer_reviews", "flagged_exceptions", "flagged_drawers"]
TOL = 0.0005


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse(output: str) -> Any:
    text = output.strip()
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        inner = text[3:-3]
        if inner.startswith("json"):
            inner = inner[4:]
        text = inner.strip()
    return json.loads(text)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with only one JSON object, no extra words."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    keys = set(obj.keys())
    for k in TOP_KEYS:
        if k not in keys:
            fixes.append("FIX: Missing key '%s'." % k)
    for k in sorted(keys - set(TOP_KEYS)):
        fixes.append("FIX: Remove unknown key '%s'." % k)
    if fixes:
        return fixes
    if obj["overall"] not in OVERALL:
        fixes.append("FIX: overall must be adherent or follow_up_needed.")
    for k in ("flagged_exceptions", "flagged_drawers"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: %s must be a whole number 0 or more." % k)
    text_in = case_input if isinstance(case_input, str) else None

    exc = obj["exception_reviews"]
    if not isinstance(exc, list):
        fixes.append("FIX: exception_reviews must be a list.")
        exc = []
    n_exc_flag = 0
    for i, e in enumerate(exc):
        if not isinstance(e, dict) or set(e.keys()) != {"associate", "decision"}:
            fixes.append("FIX: exception_reviews[%d] must have exactly associate and decision." % i)
            continue
        if not isinstance(e["associate"], str):
            fixes.append("FIX: exception_reviews[%d].associate must be text." % i)
        elif text_in is not None and e["associate"] not in text_in:
            fixes.append("FIX: associate '%s' is not in the input; copy the name exactly." % e["associate"])
        if e["decision"] not in DECISIONS:
            fixes.append("FIX: exception_reviews[%d].decision must be one of %s." % (i, ", ".join(DECISIONS)))
        elif e["decision"] != "compliant":
            n_exc_flag += 1

    dr = obj["drawer_reviews"]
    if not isinstance(dr, list):
        fixes.append("FIX: drawer_reviews must be a list.")
        dr = []
    n_dr_flag = 0
    within_sizes: list[float] = []
    flagged_sizes: list[float] = []
    inv_sizes: list[float] = []
    esc_sizes: list[float] = []
    for i, d in enumerate(dr):
        if not isinstance(d, dict) or set(d.keys()) != {"register", "variance", "status"}:
            fixes.append("FIX: drawer_reviews[%d] must have exactly register, variance and status." % i)
            continue
        if not isinstance(d["register"], str):
            fixes.append("FIX: drawer_reviews[%d].register must be text." % i)
        elif text_in is not None and d["register"] not in text_in:
            fixes.append("FIX: register '%s' is not in the input; copy the label exactly." % d["register"])
        if not _is_num(d["variance"]):
            fixes.append("FIX: drawer_reviews[%d].variance must be a number (counted minus expected)." % i)
            continue
        if d["status"] not in STATUSES:
            fixes.append("FIX: drawer_reviews[%d].status must be one of %s." % (i, ", ".join(STATUSES)))
            continue
        size = abs(float(d["variance"]))
        if d["status"] == "within_tolerance":
            within_sizes.append(size)
        else:
            n_dr_flag += 1
            flagged_sizes.append(size)
            (inv_sizes if d["status"] == "investigate" else esc_sizes).append(size)
    if within_sizes and flagged_sizes and max(within_sizes) > min(flagged_sizes) + 1e-9:
        fixes.append("FIX: a drawer with a bigger variance is marked within_tolerance while a smaller one is flagged; recheck status.")
    if inv_sizes and esc_sizes and max(inv_sizes) > min(esc_sizes) + 1e-9:
        fixes.append("FIX: an investigate drawer has a bigger variance than an escalate drawer; recheck status.")

    if not fixes:
        if obj["flagged_exceptions"] != n_exc_flag:
            fixes.append("FIX: flagged_exceptions must equal the number of decisions that are not compliant (%d)." % n_exc_flag)
        if obj["flagged_drawers"] != n_dr_flag:
            fixes.append("FIX: flagged_drawers must equal the number of statuses that are not within_tolerance (%d)." % n_dr_flag)
        want = "adherent" if n_exc_flag == 0 and n_dr_flag == 0 else "follow_up_needed"
        if obj["overall"] != want:
            fixes.append("FIX: overall should be %s given the flagged counts." % want)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, (int, float)):
        if not _is_num(got):
            errs.append("FAIL: %s must be a number." % path)
        elif isinstance(exp, int) and not _is_int(got):
            errs.append("FAIL: %s must be a whole number." % path)
        elif abs(float(got) - float(exp)) > TOL:
            errs.append("FAIL: %s has the wrong value (expected %r)." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s must be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
        for k in exp:
            if k in got:
                _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append("FAIL: %s must be a list." % path)
            return
        if len(exp) != len(got):
            errs.append("FAIL: %s should have %d entries, got %d." % (path, len(exp), len(got)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    else:
        if exp != got:
            errs.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = _parse(output)
    _cmp(expected, got, "answer", errors)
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
