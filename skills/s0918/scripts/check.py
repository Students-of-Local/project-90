#!/usr/bin/env python3
"""Two-layer checker for s0918 (bar order / requisition list)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NL = chr(10)
DECISIONS = ("order", "requisition", "no_order", "discontinued")
LINE_KEYS = ("item", "need_units", "decision", "cases", "line_cost")
TOL = 0.001


def _strip_fences(output: str) -> str:
    s = output.strip()
    if s.startswith("```"):
        parts = s.split(NL)
        parts = parts[1:]
        if parts and parts[-1].strip() == "```":
            parts = parts[:-1]
        s = NL.join(parts).strip()
    return s


def _parse(output: str):
    s = _strip_fences(output)
    if not s:
        return None, "FIX: Output is empty. Answer with one JSON object."
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Give only one JSON object, no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _is_num(v: Any) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    return v == v and v not in (float("inf"), float("-inf"))


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys lines and total_cost."]
    if set(obj.keys()) != {"lines", "total_cost"}:
        fixes.append("FIX: Top-level keys must be exactly lines and total_cost.")
    lines = obj.get("lines")
    if not isinstance(lines, list):
        fixes.append("FIX: lines must be a list with one entry per item row.")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    running = 0.0
    for i, ln in enumerate(lines):
        tag = "lines[%d]" % i
        if not isinstance(ln, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(ln.keys()) != set(LINE_KEYS):
            fixes.append("FIX: %s keys must be exactly item, need_units, decision, cases, line_cost." % tag)
            continue
        ok = True
        if not isinstance(ln["item"], str):
            fixes.append("FIX: %s item must be text." % tag)
            ok = False
        elif ln["item"] not in text:
            fixes.append("FIX: %s item '%s' is not copied exactly from the sheet." % (tag, ln["item"]))
        if not _is_int(ln["need_units"]) or ln["need_units"] < 0:
            fixes.append("FIX: %s need_units must be a whole number, 0 or more." % tag)
            ok = False
        if not _is_int(ln["cases"]) or ln["cases"] < 0:
            fixes.append("FIX: %s cases must be a whole number, 0 or more." % tag)
            ok = False
        if ln["decision"] not in DECISIONS:
            fixes.append("FIX: %s decision must be order, requisition, no_order or discontinued." % tag)
            ok = False
        if not _is_num(ln["line_cost"]) or ln["line_cost"] < 0:
            fixes.append("FIX: %s line_cost must be a plain number, 0 or more (no $ sign)." % tag)
            ok = False
        if not ok:
            continue
        dec = ln["decision"]
        if dec in ("no_order", "discontinued"):
            if ln["cases"] != 0 or abs(ln["line_cost"]) > TOL:
                fixes.append("FIX: %s decision %s needs cases 0 and line_cost 0." % (tag, dec))
        else:
            if ln["cases"] < 1:
                fixes.append("FIX: %s decision %s needs at least 1 case." % (tag, dec))
        if ln["need_units"] == 0 and dec in ("order", "requisition"):
            fixes.append("FIX: %s need_units is 0, so decision must be no_order (or discontinued)." % tag)
        if ln["need_units"] > 0 and dec == "no_order":
            fixes.append("FIX: %s need_units is above 0, so decision cannot be no_order." % tag)
        if abs(round(ln["line_cost"], 2) - ln["line_cost"]) > 1e-9:
            fixes.append("FIX: %s line_cost must have at most 2 decimals." % tag)
        running += float(ln["line_cost"])
    tc = obj.get("total_cost")
    if not _is_num(tc) or tc < 0:
        fixes.append("FIX: total_cost must be a plain number, 0 or more.")
    elif not fixes and abs(tc - running) > 0.011:
        fixes.append("FIX: total_cost must equal the sum of all line_cost values (%.2f)." % running)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, float):
        if not _is_num(got) or abs(got - exp) > TOL:
            errs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected '%s'." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s must be a list of %d entries." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has the wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    else:
        if got != exp:
            errs.append("FAIL: %s differs from the expected value." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    if isinstance(exp, dict) and "lines" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    _cmp(exp, obj, "answer", errors)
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
