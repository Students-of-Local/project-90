#!/usr/bin/env python3
"""Two-layer checker for s0685 (student record audit)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ["request_missing", "complete_entry", "correct_entry", "keep_as_is"]
PRIORITIES = ["none", "normal", "high"]
RESULTS = ["compliant", "needs_action"]
TOP_KEYS = {"student_name", "records", "items_needing_action", "file_result"}
ROW_KEYS = {"item", "action", "priority"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _parse(output: str):
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    try:
        val = json.loads(output)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Reply with only one JSON object, no ``` fences, no extra words."]
    if not isinstance(val, dict):
        return None, ["FIX: Output must be a JSON object."]
    return val, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    val, fixes = _parse(output)
    if val is None:
        return fixes
    text = _input_text(case_input)
    keys = set(val.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing keys: %s." % ", ".join(missing))
        if extra:
            fixes.append("FIX: Remove unknown keys: %s." % ", ".join(extra))
        return fixes
    name = val["student_name"]
    if not isinstance(name, str):
        fixes.append("FIX: student_name must be a string.")
    elif name not in text:
        fixes.append("FIX: student_name must be copied exactly from the sheet.")
    recs = val["records"]
    if not isinstance(recs, list) or not recs:
        fixes.append("FIX: records must be a non-empty list, one object per record row.")
        return fixes
    needing = 0
    for i, r in enumerate(recs):
        tag = "records[%d]" % i
        if not isinstance(r, dict) or set(r.keys()) != ROW_KEYS:
            fixes.append("FIX: %s must have exactly the keys item, action, priority." % tag)
            continue
        if not isinstance(r["item"], str) or r["item"] not in text:
            fixes.append("FIX: %s item must be copied exactly from the sheet." % tag)
        act = r["action"]
        pri = r["priority"]
        if not isinstance(act, str) or act not in ACTIONS:
            fixes.append("FIX: %s action must be one of %s." % (tag, ", ".join(ACTIONS)))
            continue
        if not isinstance(pri, str) or pri not in PRIORITIES:
            fixes.append("FIX: %s priority must be one of %s." % (tag, ", ".join(PRIORITIES)))
            continue
        if act == "keep_as_is" and pri != "none":
            fixes.append("FIX: %s keep_as_is must have priority none." % tag)
        if act != "keep_as_is":
            needing += 1
            if pri == "none":
                fixes.append("FIX: %s needs priority normal or high because the action is not keep_as_is." % tag)
    n = val["items_needing_action"]
    if not _is_int(n):
        fixes.append("FIX: items_needing_action must be a whole number without quotes.")
    elif not fixes and int(n) != needing:
        fixes.append("FIX: items_needing_action must equal the number of rows whose action is not keep_as_is (%d)." % needing)
    fr = val["file_result"]
    if not isinstance(fr, str) or fr not in RESULTS:
        fixes.append("FIX: file_result must be compliant or needs_action.")
    elif not fixes:
        want = "compliant" if needing == 0 else "needs_action"
        if fr != want:
            fixes.append("FIX: file_result must be %s." % want)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    if isinstance(exp, dict) and "records" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    if not isinstance(exp, dict):
        return ["FAIL: expected answer is missing."]
    val = json.loads(output)
    out: list[str] = []
    if set(val.keys()) != set(exp.keys()):
        return ["FAIL: keys differ from expected."]
    if val["student_name"] != exp["student_name"]:
        out.append("FAIL: student_name differs from expected.")
    if not _is_int(exp["items_needing_action"]) or not _is_int(val["items_needing_action"]) \
            or int(val["items_needing_action"]) != int(exp["items_needing_action"]):
        out.append("FAIL: items_needing_action differs from expected.")
    if val["file_result"] != exp["file_result"]:
        out.append("FAIL: file_result differs from expected.")
    vr, er = val["records"], exp["records"]
    if len(vr) != len(er):
        out.append("FAIL: records count differs from expected.")
    else:
        for i, (a, b) in enumerate(zip(vr, er)):
            if set(a.keys()) != set(b.keys()):
                out.append("FAIL: records[%d] keys differ." % i)
                continue
            for k in b:
                if type(a[k]) is not type(b[k]) or a[k] != b[k]:
                    out.append("FAIL: records[%d].%s differs from expected." % (i, k))
    return out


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
