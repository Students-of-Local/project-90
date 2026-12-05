#!/usr/bin/env python3
"""Two-layer checker for s0872 (progress toward treatment objectives)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["client_id", "objectives_met", "overall_status", "objectives"]
OBJ_KEYS = ["label", "sessions_with_data", "latest_percent",
            "consecutive_at_criterion", "status", "next_step"]
OVERALL = ["all_met", "some_met", "none_met"]
STATUS = ["met", "progressing", "no_change", "regressed", "not_assessed"]
NEXT = ["close_objective", "continue_plan", "flag_for_slp"]
NEXT_FOR = {"met": "close_objective", "progressing": "continue_plan",
            "no_change": "flag_for_slp", "regressed": "flag_for_slp",
            "not_assessed": "flag_for_slp"}


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only one JSON object, no extra text."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != set(TOP_KEYS):
        fixes.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + ".")
        return fixes
    if not isinstance(obj["client_id"], str):
        fixes.append("FIX: client_id must be a string.")
    elif isinstance(case_input, str) and obj["client_id"] not in case_input:
        fixes.append("FIX: client_id must be copied exactly from the sheet.")
    if not _isint(obj["objectives_met"]) or obj["objectives_met"] < 0:
        fixes.append("FIX: objectives_met must be a whole number >= 0.")
    if obj["overall_status"] not in OVERALL:
        fixes.append("FIX: overall_status must be one of all_met, some_met, none_met.")
    objs = obj["objectives"]
    if not isinstance(objs, list):
        fixes.append("FIX: objectives must be a list.")
        return fixes
    met = 0
    for i, o in enumerate(objs):
        tag = "objectives[%d]" % i
        if not isinstance(o, dict) or set(o.keys()) != set(OBJ_KEYS):
            fixes.append("FIX: %s must have exactly the keys: %s." % (tag, ", ".join(OBJ_KEYS)))
            continue
        if not isinstance(o["label"], str):
            fixes.append("FIX: %s.label must be a string." % tag)
        elif isinstance(case_input, str) and o["label"] not in case_input:
            fixes.append("FIX: %s.label must be copied exactly from the sheet." % tag)
        for k in ("sessions_with_data", "latest_percent", "consecutive_at_criterion"):
            if not _isint(o[k]) or o[k] < 0:
                fixes.append("FIX: %s.%s must be a whole number >= 0." % (tag, k))
        if _isint(o["latest_percent"]) and o["latest_percent"] > 100:
            fixes.append("FIX: %s.latest_percent must be at most 100." % tag)
        if (_isint(o["sessions_with_data"]) and _isint(o["consecutive_at_criterion"])
                and o["consecutive_at_criterion"] > o["sessions_with_data"]):
            fixes.append("FIX: %s.consecutive_at_criterion cannot exceed sessions_with_data." % tag)
        if o["status"] not in STATUS:
            fixes.append("FIX: %s.status must be one of %s." % (tag, ", ".join(STATUS)))
            continue
        if o["next_step"] not in NEXT:
            fixes.append("FIX: %s.next_step must be one of %s." % (tag, ", ".join(NEXT)))
        elif NEXT_FOR[o["status"]] != o["next_step"]:
            fixes.append("FIX: %s.next_step must be %s when status is %s." % (tag, NEXT_FOR[o["status"]], o["status"]))
        if o["status"] == "not_assessed" and _isint(o["sessions_with_data"]) and o["sessions_with_data"] != 0:
            fixes.append("FIX: %s is not_assessed only when sessions_with_data is 0." % tag)
        if o["status"] != "not_assessed" and _isint(o["sessions_with_data"]) and o["sessions_with_data"] == 0:
            fixes.append("FIX: %s has no data sessions, so status must be not_assessed." % tag)
        if o["status"] == "met":
            met += 1
    if not fixes:
        if obj["objectives_met"] != met:
            fixes.append("FIX: objectives_met must equal the number of objectives with status met (%d)." % met)
        if objs:
            if met == len(objs):
                want = "all_met"
            elif met == 0:
                want = "none_met"
            else:
                want = "some_met"
        else:
            want = "none_met"
        if obj["overall_status"] != want:
            fixes.append("FIX: overall_status must be %s." % want)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append("FAIL: %s differs." % path)
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s list length/type differs." % path)
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s keys differ." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    else:
        if got != exp:
            errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    _cmp(case["expected"], obj, "answer", errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    if args.phase == "runtime":
        issues = check_runtime(case["input"], output)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
