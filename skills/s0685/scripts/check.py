#!/usr/bin/env python3
"""Two-layer checker for s0685 (student records audit)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ATT = ("matches", "mismatch")
ACT = ("no_action", "request_documents", "correct_attendance", "correct_and_request")


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        if len(lines) >= 3 and lines[-1].strip() == "```":
            s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s)
    except Exception:
        return None


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _decide(att: str, n: int) -> str:
    if att == "mismatch" and n > 0:
        return "correct_and_request"
    if att == "mismatch":
        return "correct_attendance"
    if n > 0:
        return "request_documents"
    return "no_action"


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty. Reply with the JSON object only."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object with no extra text before or after it."]
    want = {"school", "records", "flagged_count"}
    if set(obj.keys()) != want:
        fixes.append("FIX: Top-level keys must be exactly school, records, flagged_count.")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["school"], str) or obj["school"] not in text:
        fixes.append("FIX: school must be the school name copied exactly from the register heading.")
    recs = obj["records"]
    if not isinstance(recs, list) or not recs:
        fixes.append("FIX: records must be a non-empty list with one entry per student, in register order.")
        return fixes
    flagged = 0
    for i, r in enumerate(recs):
        tag = f"records[{i}]"
        if not isinstance(r, dict) or set(r.keys()) != {"student", "attendance_check", "problem_count", "action"}:
            fixes.append(f"FIX: {tag} must have exactly the keys student, attendance_check, problem_count, action.")
            continue
        if not isinstance(r["student"], str) or r["student"] not in text:
            fixes.append(f"FIX: {tag}.student must be a student name copied exactly from the register.")
        if r["attendance_check"] not in ATT:
            fixes.append(f"FIX: {tag}.attendance_check must be matches or mismatch.")
            continue
        if not _is_int(r["problem_count"]) or not 0 <= r["problem_count"] <= 3:
            fixes.append(f"FIX: {tag}.problem_count must be a whole number 0 to 3 (documents missing or expired).")
            continue
        if r["action"] not in ACT:
            fixes.append(f"FIX: {tag}.action must be one of {', '.join(ACT)}.")
            continue
        if r["action"] != _decide(r["attendance_check"], int(r["problem_count"])):
            fixes.append(f"FIX: {tag}.action does not follow from attendance_check and problem_count. Use the four-row action table.")
        if r["action"] != "no_action":
            flagged += 1
    if not _is_int(obj["flagged_count"]):
        fixes.append("FIX: flagged_count must be a whole number.")
    elif not fixes and int(obj["flagged_count"]) != flagged:
        fixes.append(f"FIX: flagged_count must equal the number of students whose action is not no_action ({flagged}).")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} list length differs from expected.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj = _parse(output)
    if obj is None:
        if not errors:
            errors.append("FAIL: output is not valid JSON.")
        return errors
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
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
