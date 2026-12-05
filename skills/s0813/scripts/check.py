#!/usr/bin/env python3
"""Two-layer checker for s0813 (orthoptic test interpretation).

Layer 1 (runtime): sees only case input and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUS = ("within_range", "below_range", "above_range")
EYES = ("right_eye", "left_eye", "both_eyes")
IMPRESSION = ("normal_findings", "single_abnormal_finding", "multiple_abnormal_findings")
TOP_KEYS = {"patient_id", "results", "abnormal_count", "impression"}
ITEM_KEYS = {"test", "eye", "status"}


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be text containing one JSON object."
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        obj, end = json.JSONDecoder().raw_decode(text)
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only the JSON object."
    if text[end:].strip():
        return None, "FIX: Extra text after the JSON object. Reply with only the JSON object."
    return obj, None


def _is_int(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and x == x and x not in (float("inf"), float("-inf")) and x.is_integer()


def _impression_for(n: int) -> str:
    if n == 0:
        return "normal_findings"
    if n == 1:
        return "single_abnormal_finding"
    return "multiple_abnormal_findings"


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys patient_id, results, abnormal_count, impression."]
    missing = TOP_KEYS - set(obj)
    extra = set(obj) - TOP_KEYS
    if missing:
        fixes.append("FIX: Missing key(s): " + ", ".join(sorted(missing)) + ".")
    if extra:
        fixes.append("FIX: Remove unknown key(s): " + ", ".join(sorted(extra)) + ".")
    if fixes:
        return fixes

    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)

    pid = obj["patient_id"]
    if not isinstance(pid, str):
        fixes.append("FIX: patient_id must be a string.")
    elif pid not in text_in:
        fixes.append("FIX: patient_id must be copied exactly from the report header.")

    res = obj["results"]
    non_within = 0
    if not isinstance(res, list) or not res:
        fixes.append("FIX: results must be a non-empty array, one object per test in report order.")
    else:
        for i, item in enumerate(res, 1):
            if not isinstance(item, dict):
                fixes.append(f"FIX: results item {i} must be an object.")
                continue
            if set(item) != ITEM_KEYS:
                fixes.append(f"FIX: results item {i} must have exactly the keys test, eye, status.")
                continue
            if not isinstance(item["test"], str):
                fixes.append(f"FIX: results item {i}: test must be a string.")
            elif item["test"] not in text_in:
                fixes.append(f"FIX: results item {i}: test name must be copied exactly from the report.")
            if not isinstance(item["eye"], str) or item["eye"] not in EYES:
                fixes.append(f"FIX: results item {i}: eye must be one of right_eye, left_eye, both_eyes (OD, OS, OU).")
            st = item["status"]
            if not isinstance(st, str) or st not in STATUS:
                fixes.append(f"FIX: results item {i}: status must be within_range, below_range or above_range.")
            elif st != "within_range":
                non_within += 1

    cnt = obj["abnormal_count"]
    if not _is_int(cnt):
        fixes.append("FIX: abnormal_count must be a whole number.")
    elif isinstance(res, list) and cnt != non_within:
        fixes.append(f"FIX: abnormal_count is {cnt} but {non_within} results are not within_range.")

    imp = obj["impression"]
    if not isinstance(imp, str) or imp not in IMPRESSION:
        fixes.append("FIX: impression must be normal_findings, single_abnormal_finding or multiple_abnormal_findings.")
    elif _is_int(cnt) and imp != _impression_for(int(cnt)):
        fixes.append("FIX: impression does not match abnormal_count (0 normal_findings, 1 single_abnormal_finding, 2+ multiple_abnormal_findings).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    if not isinstance(exp, dict):
        return ["FAIL: expected answer is missing."]
    fails: list[str] = []
    if obj["patient_id"] != exp["patient_id"]:
        fails.append(f"FAIL: patient_id {obj['patient_id']!r} != {exp['patient_id']!r}.")
    er = exp["results"]
    if len(obj["results"]) != len(er):
        fails.append(f"FAIL: expected {len(er)} results, got {len(obj['results'])}.")
    else:
        for i, (a, b) in enumerate(zip(obj["results"], er), 1):
            for k in ("test", "eye", "status"):
                if a[k] != b[k]:
                    fails.append(f"FAIL: results item {i} {k} {a[k]!r} != {b[k]!r}.")
    if not _is_int(exp["abnormal_count"]) or int(obj["abnormal_count"]) != int(exp["abnormal_count"]):
        fails.append(f"FAIL: abnormal_count {obj['abnormal_count']!r} != {exp['abnormal_count']!r}.")
    if obj["impression"] != exp["impression"]:
        fails.append(f"FAIL: impression {obj['impression']!r} != {exp['impression']!r}.")
    return fails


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
