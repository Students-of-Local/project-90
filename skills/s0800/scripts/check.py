#!/usr/bin/env python3
"""Two-layer checker for s0800 (neurodiagnostic report summary)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = {"report_type", "patient_id", "physician", "delivery", "findings", "abnormal_count", "overall"}
TYPES = {"eeg", "nerve_conduction", "evoked_potential", "sleep_study"}
DELIVERY = {"portal", "fax", "phone"}
STATUS = {"below_range", "within_range", "above_range"}
OVERALL = {"normal", "abnormal"}


def _parse(output: str):
    t = (output or "").strip()
    if t.startswith("```"):
        lines = t.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t), None
    except Exception as e:
        return None, "FIX: Output is not valid JSON (%s). Reply with one JSON object only." % type(e).__name__


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not (output or "").strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    missing = KEYS - set(obj)
    extra = set(obj) - KEYS
    if missing:
        fixes.append("FIX: Missing keys: %s." % ", ".join(sorted(missing)))
    if extra:
        fixes.append("FIX: Remove unknown keys: %s." % ", ".join(sorted(extra)))
    if fixes:
        return fixes
    if obj["report_type"] not in TYPES:
        fixes.append("FIX: report_type must be one of eeg, nerve_conduction, evoked_potential, sleep_study.")
    if obj["delivery"] not in DELIVERY:
        fixes.append("FIX: delivery must be portal, fax or phone.")
    if obj["overall"] not in OVERALL:
        fixes.append("FIX: overall must be normal or abnormal.")
    for k in ("patient_id", "physician"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append("FIX: %s must be a non-empty string." % k)
        elif v not in text:
            fixes.append("FIX: %s must be copied exactly from the worksheet." % k)
    fl = obj["findings"]
    bad = 0
    if not isinstance(fl, list) or not fl:
        fixes.append("FIX: findings must be a non-empty list, one entry per result line, in worksheet order.")
        bad = 1
    else:
        for i, f in enumerate(fl):
            if (not isinstance(f, dict) or set(f) != {"parameter", "status"}
                    or not isinstance(f.get("parameter"), str) or f.get("status") not in STATUS):
                fixes.append("FIX: findings[%d] must be {\"parameter\": text, \"status\": below_range|within_range|above_range}." % i)
                bad = 1
            elif f["parameter"] not in text:
                fixes.append("FIX: findings[%d].parameter must be copied exactly from the worksheet." % i)
    if not _is_int(obj["abnormal_count"]) or obj["abnormal_count"] < 0:
        fixes.append("FIX: abnormal_count must be a whole number.")
    elif not bad:
        n = sum(1 for f in fl if f["status"] != "within_range")
        if n != obj["abnormal_count"]:
            fixes.append("FIX: abnormal_count must equal the number of findings whose status is not within_range (%d)." % n)
        if n > 0 and obj["overall"] != "abnormal":
            fixes.append("FIX: overall must be abnormal when abnormal_count is above 0.")
    return fixes


def _cmp(exp, got, path, errs):
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp) != set(got):
            errs.append("FAIL: %s keys differ." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s list length/type differs." % path)
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(exp, int):
        ok = (_is_int(got) and got == exp) or (isinstance(got, float) and got.is_integer() and got == exp)
        if not ok:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif got != exp:
        errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    got, _ = _parse(output)
    errs: list[str] = []
    _cmp(exp, got, "answer", errs)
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
