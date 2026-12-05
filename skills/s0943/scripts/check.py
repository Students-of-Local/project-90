#!/usr/bin/env python3
"""Two-layer checker for s0943 (recreation facility scheduling).

Layer 1 (check_runtime): sees only the input and the answer text.
Layer 2 (check_grade): runtime checks plus exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TYPES = ["golf_course", "tennis_court", "bowling_alley", "softball_diamond"]
DECISIONS = ["confirmed", "rejected_outside_hours", "rejected_over_limit", "rejected_conflict"]
TOP_KEYS = ["schedule_date", "facility_name", "facility_type", "decisions", "free_hours_left"]
DEC_KEYS = ["request_id", "decision", "end_hour"]


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be a JSON text."
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Answer with one JSON object."
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        text = text[3:-3].strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Answer with exactly one JSON object and no other words."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys " + ", ".join(TOP_KEYS) + "."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input)
    d = obj.get("schedule_date")
    if "schedule_date" in obj:
        if not isinstance(d, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            fixes.append("FIX: schedule_date must be text like 2026-07-18 (YYYY-MM-DD).")
        elif d not in text_in:
            fixes.append("FIX: schedule_date must be the date written on the sheet.")
    fn = obj.get("facility_name")
    if "facility_name" in obj:
        if not isinstance(fn, str) or not fn:
            fixes.append("FIX: facility_name must be the facility name copied exactly.")
        elif fn not in text_in:
            fixes.append("FIX: facility_name must be copied character for character from the sheet.")
    if "facility_type" in obj and obj["facility_type"] not in TYPES:
        fixes.append("FIX: facility_type must be one of " + ", ".join(TYPES) + ".")
    decs = obj.get("decisions")
    if "decisions" in obj:
        if not isinstance(decs, list) or not decs:
            fixes.append("FIX: decisions must be a non-empty list with one entry per request.")
        else:
            for i, e in enumerate(decs):
                tag = f"decisions[{i}]"
                if not isinstance(e, dict):
                    fixes.append(f"FIX: {tag} must be an object with request_id, decision, end_hour.")
                    continue
                for k in DEC_KEYS:
                    if k not in e:
                        fixes.append(f"FIX: {tag} is missing '{k}'.")
                for k in e:
                    if k not in DEC_KEYS:
                        fixes.append(f"FIX: {tag} has unknown key '{k}'.")
                rid = e.get("request_id")
                if "request_id" in e:
                    if not isinstance(rid, str) or rid not in text_in:
                        fixes.append(f"FIX: {tag}.request_id must be an id copied exactly from the sheet.")
                if "decision" in e and e["decision"] not in DECISIONS:
                    fixes.append(f"FIX: {tag}.decision must be one of " + ", ".join(DECISIONS) + ".")
                if "end_hour" in e and not _is_int(e["end_hour"]):
                    fixes.append(f"FIX: {tag}.end_hour must be a whole number (start + hours), no quotes or units.")
    if "free_hours_left" in obj:
        v = obj["free_hours_left"]
        if not _is_int(v):
            fixes.append("FIX: free_hours_left must be a whole number, no quotes or units.")
        elif v < 0:
            fixes.append("FIX: free_hours_left cannot be below 0; write 0.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} has the wrong value.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} has the wrong value.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} has the wrong value.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} has the wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    else:
        if got != exp:
            errs.append(f"FAIL: {path} has the wrong value.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    if isinstance(expected, dict) and "decisions" not in expected and isinstance(expected.get("answer"), dict):
        expected = expected["answer"]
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
