#!/usr/bin/env python3
"""Two-layer checker for s0927 (janitorial requisition).

Layer 1 (runtime): sees only the input and the answer; returns FIX: lines.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP = ["site", "items", "total_cost", "approval"]
LINE = ["item", "decision", "priority", "packs", "units", "line_cost"]
DECISIONS = ("order", "hold")
PRIORITIES = ("urgent", "routine", "none")
APPROVALS = ("needs_approval", "no_approval")
TOL = 0.001


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _load(output: Any) -> Any:
    if not isinstance(output, str):
        return None
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    data = _load(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be exactly one JSON object, with no code fences and no extra text."]
    if set(data.keys()) != set(TOP):
        return ["FIX: Top-level keys must be exactly site, items, total_cost, approval."]
    if not isinstance(data["site"], str):
        fixes.append("FIX: site must be a string copied from the sheet.")
    if not _num(data["total_cost"]):
        fixes.append("FIX: total_cost must be a number.")
    if data["approval"] not in APPROVALS:
        fixes.append("FIX: approval must be needs_approval or no_approval.")
    items = data["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty array, one entry per sheet line.")
        return fixes
    text = case_input if isinstance(case_input, str) else None
    if text is not None and isinstance(data["site"], str) and data["site"] not in text:
        fixes.append("FIX: site must be copied exactly from the sheet.")
    pos = 0
    line_sum = 0.0
    sum_ok = True
    for i, ln in enumerate(items, 1):
        tag = "items[%d]" % i
        if not isinstance(ln, dict) or set(ln.keys()) != set(LINE):
            fixes.append("FIX: %s must have exactly the keys item, decision, priority, packs, units, line_cost." % tag)
            sum_ok = False
            continue
        if not isinstance(ln["item"], str):
            fixes.append("FIX: %s item must be a string." % tag)
        elif text is not None:
            found = text.find(ln["item"], pos)
            if found < 0:
                fixes.append("FIX: %s item name must be copied exactly and kept in sheet order." % tag)
            else:
                pos = found + len(ln["item"])
        if ln["decision"] not in DECISIONS:
            fixes.append("FIX: %s decision must be order or hold." % tag)
        if ln["priority"] not in PRIORITIES:
            fixes.append("FIX: %s priority must be urgent, routine or none." % tag)
        if not _int(ln["packs"]) or ln["packs"] < 0:
            fixes.append("FIX: %s packs must be a whole number >= 0." % tag)
        if not _int(ln["units"]) or ln["units"] < 0:
            fixes.append("FIX: %s units must be a whole number >= 0." % tag)
        if not _num(ln["line_cost"]) or ln["line_cost"] < 0:
            fixes.append("FIX: %s line_cost must be a number >= 0." % tag)
            sum_ok = False
            continue
        line_sum += ln["line_cost"]
        if ln["decision"] == "hold":
            if ln["priority"] != "none" or ln["packs"] != 0 or ln["units"] != 0 or abs(ln["line_cost"]) > TOL:
                fixes.append("FIX: %s is hold, so priority none, packs 0, units 0, line_cost 0.0." % tag)
        elif ln["decision"] == "order":
            if ln["priority"] not in ("urgent", "routine") or not _int(ln["packs"]) or ln["packs"] < 1:
                fixes.append("FIX: %s is order, so priority urgent or routine and packs at least 1." % tag)
    if sum_ok and _num(data["total_cost"]) and abs(line_sum - data["total_cost"]) > 0.005:
        fixes.append("FIX: total_cost must equal the sum of all line_cost values.")
    return fixes


def _same(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _same(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d entries." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _same(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s wrong boolean." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, int):
        if not _int(got) or got != exp:
            errs.append("FAIL: %s expected whole number %r." % (path, exp))
    elif isinstance(exp, float):
        if not _num(got) or abs(got - exp) > TOL:
            errs.append("FAIL: %s expected %r." % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s mismatch." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    data = _load(output)
    if data is None:
        if not errors:
            errors.append("FAIL: output is not valid JSON.")
        return errors
    _same(expected, data, "answer", errors)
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
