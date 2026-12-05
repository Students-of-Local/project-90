#!/usr/bin/env python3
"""Two-layer checker for s0467 (drawing and estimate review)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 0.004
INT_KEYS = {"lines_needing_action"}
ENUMS = {
    "qty_status": ["match", "mismatch"],
    "extension_status": ["correct", "incorrect"],
    "code_status": ["conforms", "violates"],
    "action": ["approve", "correct_estimate", "revise_drawing", "correct_both"],
    "stated_total_status": ["correct", "incorrect"],
    "decision": ["approved", "returned"],
}
TOP = ["project", "lines", "stated_total_status", "corrected_total", "lines_needing_action", "decision"]
LINE = ["item", "qty_status", "extension_status", "code_status", "action", "corrected_extended"]


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        s = s.strip("`")
        if s.lower().startswith("json"):
            s = s[4:]
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output must be one valid JSON object, nothing else."


def _isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _isint(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in TOP:
        if k not in obj:
            fixes.append("FIX: Missing key '%s'." % k)
    for k in obj:
        if k not in TOP:
            fixes.append("FIX: Remove unknown key '%s'." % k)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["project"], str):
        fixes.append("FIX: project must be a string.")
    elif obj["project"] not in text:
        fixes.append("FIX: project must be copied exactly from the packet.")
    for k in ("stated_total_status", "decision"):
        if obj[k] not in ENUMS[k]:
            fixes.append("FIX: %s must be one of %s." % (k, ENUMS[k]))
    if not _isnum(obj["corrected_total"]):
        fixes.append("FIX: corrected_total must be a number.")
    if not _isint(obj["lines_needing_action"]):
        fixes.append("FIX: lines_needing_action must be an integer.")
    if not isinstance(obj["lines"], list) or not obj["lines"]:
        fixes.append("FIX: lines must be a non-empty array.")
        return fixes
    need = 0
    csum = 0.0
    for i, ln in enumerate(obj["lines"]):
        tag = "lines[%d]" % i
        if not isinstance(ln, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        miss = [k for k in LINE if k not in ln]
        extra = [k for k in ln if k not in LINE]
        if miss or extra:
            fixes.append("FIX: %s keys must be exactly %s." % (tag, LINE))
            continue
        if not isinstance(ln["item"], str) or ln["item"] not in text:
            fixes.append("FIX: %s item must be copied exactly from the estimate." % tag)
        bad = False
        for k in ENUMS:
            if k in ln and ln[k] not in ENUMS[k]:
                fixes.append("FIX: %s %s must be one of %s." % (tag, k, ENUMS[k]))
                bad = True
        if not _isnum(ln["corrected_extended"]):
            fixes.append("FIX: %s corrected_extended must be a number." % tag)
            continue
        csum += ln["corrected_extended"]
        if bad:
            continue
        est_ok = ln["qty_status"] == "match" and ln["extension_status"] == "correct"
        code_ok = ln["code_status"] == "conforms"
        want = "approve" if est_ok and code_ok else "correct_estimate" if code_ok else "revise_drawing" if est_ok else "correct_both"
        if ln["action"] != want:
            fixes.append("FIX: %s action should be %s for its statuses." % (tag, want))
        if ln["action"] != "approve":
            need += 1
    if not fixes:
        if _isnum(obj["corrected_total"]) and abs(csum - obj["corrected_total"]) > 0.0051 * len(obj["lines"]):
            fixes.append("FIX: corrected_total must equal the sum of corrected_extended values.")
        if _isint(obj["lines_needing_action"]) and obj["lines_needing_action"] != need:
            fixes.append("FIX: lines_needing_action must count lines whose action is not approve (%d)." % need)
        want_d = "approved" if need == 0 and obj["stated_total_status"] == "correct" else "returned"
        if obj["decision"] != want_d:
            fixes.append("FIX: decision should be %s." % want_d)
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    key = path.split(".")[-1].split("[")[0]
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp) != set(act):
            errs.append("FAIL: %s keys differ." % path)
            return
        for k in exp:
            _cmp(exp[k], act[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append("FAIL: %s list length or type differs." % path)
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, bool):
        if act is not exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif key in INT_KEYS:
        if not _isint(act) or int(act) != exp:
            errs.append("FAIL: %s expected integer %s." % (path, exp))
    elif _isnum(exp):
        if not _isnum(act) or abs(act - exp) > TOL:
            errs.append("FAIL: %s expected %s." % (path, exp))
    elif exp != act:
        errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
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
