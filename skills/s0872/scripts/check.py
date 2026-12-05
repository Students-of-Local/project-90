#!/usr/bin/env python3
"""Two-layer checker for s0872 (progress toward treatment objectives).

Layer 1 (runtime): sees only the input text and the answer; prints FIX: lines.
Layer 2 (grade): runtime checks + exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = ["met", "progressing", "no_change", "regressing", "no_data"]
TOP_KEYS = {"client", "objectives", "met_count"}
ITEM_KEYS = {"objective", "latest_percent", "status"}


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float) and math.isfinite(v) and v == int(v):
        return True
    return False


def _parse(output: str):
    if not isinstance(output, str) or not output.strip():
        return None, "FIX: Output is empty. Write the JSON line."
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        obj = json.loads(s)
    except Exception:
        return None, "FIX: Output is not valid JSON. Output only one JSON object, no extra words, no ``` fences."
    if not isinstance(obj, dict):
        return None, "FIX: Output must be a JSON object { ... }."
    return obj, None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    text = _text(case_input)
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing key(s): " + ", ".join(missing) + ".")
        if extra:
            fixes.append("FIX: Remove unknown key(s): " + ", ".join(extra) + ".")
        return fixes
    client = obj["client"]
    if not isinstance(client, str):
        fixes.append("FIX: client must be a string.")
    elif client not in text:
        fixes.append("FIX: client must be copied exactly as written on the sheet.")
    items = obj["objectives"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: objectives must be a non-empty list, one entry per objective.")
        return fixes
    met = 0
    for i, it in enumerate(items):
        tag = "objectives[%d]" % i
        if not isinstance(it, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(it.keys()) != ITEM_KEYS:
            fixes.append("FIX: %s must have exactly the keys objective, latest_percent, status." % tag)
            continue
        lab = it["objective"]
        if not isinstance(lab, str):
            fixes.append("FIX: %s objective must be a string." % tag)
        elif lab not in text:
            fixes.append("FIX: %s objective must be copied exactly from the sheet (wording only, no number, criterion or baseline)." % tag)
        lp = it["latest_percent"]
        if not _is_int(lp):
            fixes.append("FIX: %s latest_percent must be a whole number like 90 (no quotes, no %% sign)." % tag)
        elif not 0 <= lp <= 100:
            fixes.append("FIX: %s latest_percent must be between 0 and 100." % tag)
        st = it["status"]
        if not isinstance(st, str) or st not in STATUSES:
            fixes.append("FIX: %s status must be one of: %s." % (tag, ", ".join(STATUSES)))
        elif st == "met":
            met += 1
    mc = obj["met_count"]
    if not _is_int(mc):
        fixes.append("FIX: met_count must be a whole number.")
    elif not fixes and mc != met:
        fixes.append("FIX: met_count must equal the number of objectives with status met (you have %d)." % met)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or not math.isfinite(got) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s expected a list of %d items." % (path, len(exp)))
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
    obj, err = _parse(output)
    if err or obj is None:
        return errors or ["FAIL: unparseable output."]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    _cmp(expected, obj, "answer", errors)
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
