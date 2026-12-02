#!/usr/bin/env python3
"""Two-layer checker for s0819 (patient recall system)."""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ("remove_from_recall", "no_action", "not_yet_due", "send_reminder", "call_patient", "final_notice")
CONTACT = ("send_reminder", "call_patient", "final_notice")


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return False
    if not (s[:4].isdigit() and s[5:7].isdigit() and s[8:].isdigit()):
        return False
    try:
        datetime.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception:
        return None, "FIX: Output must be one JSON object only (no ``` fences, no extra text)."


def _shape(obj: Any, input_text: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object with keys patients and contact_count."]
    if set(obj.keys()) != {"patients", "contact_count"}:
        fixes.append("FIX: Top-level keys must be exactly patients and contact_count.")
    pats = obj.get("patients")
    if not isinstance(pats, list):
        fixes.append("FIX: patients must be a list.")
        pats = []
    contacts = 0
    for i, p in enumerate(pats):
        tag = "patients[%d]" % i
        if not isinstance(p, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(p.keys()) != {"chart_no", "next_due", "action"}:
            fixes.append("FIX: %s keys must be exactly chart_no, next_due, action." % tag)
        chart = p.get("chart_no")
        if not isinstance(chart, str):
            fixes.append("FIX: %s chart_no must be a string." % tag)
        elif chart not in input_text:
            fixes.append("FIX: %s chart_no '%s' is not in the register; copy it exactly." % (tag, chart))
        if not _valid_date(p.get("next_due")):
            fixes.append("FIX: %s next_due must be a real date written YYYY-MM-DD." % tag)
        act = p.get("action")
        if not isinstance(act, str) or act not in ACTIONS:
            fixes.append("FIX: %s action must be one of %s." % (tag, ", ".join(ACTIONS)))
        elif act in CONTACT:
            contacts += 1
    cc = obj.get("contact_count")
    if isinstance(cc, bool) or not isinstance(cc, int):
        fixes.append("FIX: contact_count must be a whole number.")
    elif cc != contacts:
        fixes.append("FIX: contact_count is %d but %d rows have send_reminder, call_patient or final_notice." % (cc, contacts))
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    return _shape(obj, text)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    if obj.get("contact_count") != exp["contact_count"] or isinstance(obj.get("contact_count"), bool):
        errors.append("FAIL: contact_count differs from expected.")
    got = obj["patients"]
    want = exp["patients"]
    if len(got) != len(want):
        errors.append("FAIL: expected %d patient rows, got %d." % (len(want), len(got)))
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        for key in ("chart_no", "next_due", "action"):
            if type(g.get(key)) is not type(w[key]) or g.get(key) != w[key]:
                errors.append("FAIL: patients[%d].%s differs from expected." % (i, key))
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
