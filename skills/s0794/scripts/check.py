#!/usr/bin/env python3
"""Two-layer checker for s0794."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUS = ("completed", "aborted", "cancelled")
INTERP = ("normal", "benign", "suspicious", "indeterminate", "not_applicable")
DOSE = ("above_alert", "at_or_below_alert")
OUTCOME = ("no_complication", "minor_complication", "major_complication")
FOLLOW = ("reschedule", "urgent_review", "tumor_board", "repeat_imaging", "observation", "routine")
TOP = {"report_id", "procedures", "performed_count", "contrast_total_ml"}
ITEM = {"procedure", "status", "interpretation", "dose_flag", "outcome", "follow_up"}


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _follow(status: str, interp: str, outcome: str) -> str:
    if status == "cancelled":
        return "reschedule"
    if outcome == "major_complication":
        return "urgent_review"
    if interp == "suspicious":
        return "tumor_board"
    if interp == "indeterminate":
        return "repeat_imaging"
    if outcome == "minor_complication":
        return "observation"
    return "routine"


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output must be one valid JSON object with no fences or extra text."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(data) != TOP:
        fixes.append("FIX: Top-level keys must be exactly report_id, procedures, performed_count, contrast_total_ml.")
        return fixes
    if not isinstance(data["report_id"], str) or data["report_id"] not in text:
        fixes.append("FIX: report_id must be copied exactly from the accession number in the log.")
    procs = data["procedures"]
    if not isinstance(procs, list) or not procs:
        fixes.append("FIX: procedures must be a non-empty list with one entry per procedure line.")
        return fixes
    notcan = 0
    for i, p in enumerate(procs, 1):
        if not isinstance(p, dict) or set(p) != ITEM:
            fixes.append(f"FIX: procedures entry {i} must have exactly the keys procedure, status, interpretation, dose_flag, outcome, follow_up.")
            continue
        if not isinstance(p["procedure"], str) or p["procedure"] not in text:
            fixes.append(f"FIX: entry {i} procedure name must be copied exactly from the log.")
        for key, allowed in (("status", STATUS), ("interpretation", INTERP), ("dose_flag", DOSE),
                             ("outcome", OUTCOME), ("follow_up", FOLLOW)):
            if p[key] not in allowed or not isinstance(p[key], str):
                fixes.append(f"FIX: entry {i} {key} must be one of {', '.join(allowed)}.")
        if p["status"] != "cancelled":
            notcan += 1
        if p["status"] == "cancelled" and p["interpretation"] != "not_applicable":
            fixes.append(f"FIX: entry {i} is cancelled so interpretation must be not_applicable.")
        if all(isinstance(p[k], str) for k in ("status", "interpretation", "outcome")):
            if p["follow_up"] != _follow(p["status"], p["interpretation"], p["outcome"]):
                fixes.append(f"FIX: entry {i} follow_up does not match the first-fit follow-up rule.")
    if not _is_int(data["performed_count"]) or data["performed_count"] != notcan:
        fixes.append("FIX: performed_count must equal the number of procedures whose status is not cancelled.")
    if not _is_int(data["contrast_total_ml"]) or data["contrast_total_ml"] < 0:
        fixes.append("FIX: contrast_total_ml must be a whole number 0 or more, without quotes.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} list length differs from expected.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif _is_num(exp):
        if not _is_num(got):
            errs.append(f"FAIL: {path} must be a number.")
        elif isinstance(exp, int) and not _is_int(got):
            errs.append(f"FAIL: {path} must be a whole number.")
        elif abs(float(got) - float(exp)) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    _cmp(exp, json.loads(output), "answer", errors)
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
