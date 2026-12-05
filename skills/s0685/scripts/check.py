#!/usr/bin/env python3
"""Two-layer checker for s0685 (student records maintenance).

Layer 1 (runtime): sees only the input and the answer; returns FIX: lines.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

ACTIONS = ["no_change", "add_entry", "update_entry", "correct_error",
           "request_missing", "leave_blank", "verify_before_change"]
DECISIONS = ["release", "release_and_log", "notify_parent_then_release", "deny"]
STATUSES = ["no_action_needed", "action_needed"]
TOP_KEYS = {"student_id", "items", "requests", "follow_up_due", "open_follow_ups", "file_status"}


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return False
    try:
        datetime.date(int(s[:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return False
    return True


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Write one JSON object."]
    try:
        data = json.loads(output.strip())
    except Exception:
        return ["FIX: Output is not valid JSON. Write one raw JSON object, no ``` fences, no extra words."]
    if not isinstance(data, dict):
        return ["FIX: The top level must be a JSON object."]
    keys = set(data.keys())
    for k in sorted(TOP_KEYS - keys):
        fixes.append(f"FIX: Missing key '{k}'.")
    for k in sorted(keys - TOP_KEYS):
        fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    text = _input_text(case_input)

    if not isinstance(data["student_id"], str) or data["student_id"] not in text:
        fixes.append("FIX: student_id must be copied exactly from the packet header.")

    items = data["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: 'items' must be a non-empty list, one object per record item.")
        items = []
    actions = []
    for n, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != {"field", "action"}:
            fixes.append(f"FIX: items[{n}] must have exactly the keys field and action.")
            continue
        if not isinstance(it["field"], str) or it["field"] not in text:
            fixes.append(f"FIX: items[{n}].field must be copied exactly from the packet.")
        if it["action"] not in ACTIONS:
            fixes.append(f"FIX: items[{n}].action must be one of {', '.join(ACTIONS)}.")
        else:
            actions.append(it["action"])

    reqs = data["requests"]
    if not isinstance(reqs, list) or not reqs:
        fixes.append("FIX: 'requests' must be a non-empty list, one object per release request.")
        reqs = []
    for n, rq in enumerate(reqs, 1):
        if not isinstance(rq, dict) or set(rq.keys()) != {"request_label", "decision"}:
            fixes.append(f"FIX: requests[{n}] must have exactly the keys request_label and decision.")
            continue
        if not isinstance(rq["request_label"], str) or rq["request_label"] not in text:
            fixes.append(f"FIX: requests[{n}].request_label must be copied exactly from the packet.")
        if rq["decision"] not in DECISIONS:
            fixes.append(f"FIX: requests[{n}].decision must be one of {', '.join(DECISIONS)}.")

    if not _valid_date(data["follow_up_due"]):
        fixes.append("FIX: follow_up_due must be a real date written YYYY-MM-DD.")
    if not _is_int(data["open_follow_ups"]):
        fixes.append("FIX: open_follow_ups must be a whole number, not text.")
    elif len(actions) == len(items):
        want = sum(1 for a in actions if a in ("request_missing", "verify_before_change"))
        if int(data["open_follow_ups"]) != want:
            fixes.append(f"FIX: open_follow_ups must count request_missing + verify_before_change items; that is {want}.")
    if data["file_status"] not in STATUSES:
        fixes.append("FIX: file_status must be no_action_needed or action_needed.")
    elif len(actions) == len(items) and actions:
        ok = all(a in ("no_change", "leave_blank") for a in actions)
        want_s = "no_action_needed" if ok else "action_needed"
        if data["file_status"] != want_s:
            fixes.append(f"FIX: file_status must be {want_s} for these item actions.")
    return fixes


def _cmp(got: Any, exp: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} has wrong keys.")
            return
        for k in exp:
            _cmp(got[k], exp[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)}.")
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            _cmp(g, e, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    else:
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case.get("expected")
    if expected is None:
        return ["FAIL: case has no expected answer."]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    got = json.loads(output.strip())
    errs: list[str] = []
    _cmp(got, expected, "answer", errs)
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
