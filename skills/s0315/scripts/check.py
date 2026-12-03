#!/usr/bin/env python3
"""Two-layer checker for s0315 (deliverable submission against quality standards)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["project_name", "recipient", "deliverables", "submitted_count", "held_count", "package_status"]
ROW_KEYS = ["name", "decision", "reason"]
DECISIONS = ["submit", "hold"]
REASONS = [
    "meets_standards",
    "critical_defects_open",
    "signoff_not_approved",
    "pass_rate_below_minimum",
    "major_defects_over_limit",
    "documentation_incomplete",
]
STATUSES = ["submit_all", "submit_partial", "hold_all"]


def _parse(output: str):
    text = output.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object only, no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _keys_fix(obj: dict, keys: list[str], where: str) -> list[str]:
    fixes = []
    for k in keys:
        if k not in obj:
            fixes.append(f"FIX: {where} is missing key '{k}'.")
    for k in obj:
        if k not in keys:
            fixes.append(f"FIX: {where} has unexpected key '{k}'; remove it.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes += _keys_fix(obj, TOP_KEYS, "Output")
    if fixes:
        return fixes
    text_in = case_input if isinstance(case_input, str) else None
    for k in ("project_name", "recipient"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append(f"FIX: '{k}' must be a non-empty string copied from the input.")
        elif text_in is not None and v not in text_in:
            fixes.append(f"FIX: '{k}' must be copied exactly from the input (same characters and capitals).")
    rows = obj["deliverables"]
    if not isinstance(rows, list) or not rows:
        fixes.append("FIX: 'deliverables' must be a non-empty list, one entry per deliverable in input order.")
        return fixes
    submits = 0
    holds = 0
    for i, r in enumerate(rows):
        where = f"deliverables[{i}]"
        if not isinstance(r, dict):
            fixes.append(f"FIX: {where} must be an object.")
            continue
        kf = _keys_fix(r, ROW_KEYS, where)
        fixes += kf
        if kf:
            continue
        if not isinstance(r["name"], str) or not r["name"]:
            fixes.append(f"FIX: {where}.name must be a string copied from the input.")
        elif text_in is not None and r["name"] not in text_in:
            fixes.append(f"FIX: {where}.name must be copied exactly from the input.")
        if r["decision"] not in DECISIONS or not isinstance(r["decision"], str):
            fixes.append(f"FIX: {where}.decision must be 'submit' or 'hold'.")
            continue
        if not isinstance(r["reason"], str) or r["reason"] not in REASONS:
            fixes.append(f"FIX: {where}.reason must be one of {REASONS}.")
            continue
        if (r["decision"] == "submit") != (r["reason"] == "meets_standards"):
            fixes.append(f"FIX: {where}: decision is 'submit' only when reason is 'meets_standards'; otherwise 'hold'.")
        if r["decision"] == "submit":
            submits += 1
        else:
            holds += 1
    for k in ("submitted_count", "held_count"):
        if not _is_int(obj[k]):
            fixes.append(f"FIX: '{k}' must be an integer.")
    if _is_int(obj["submitted_count"]) and obj["submitted_count"] != submits:
        fixes.append(f"FIX: submitted_count must equal the number of 'submit' decisions ({submits}).")
    if _is_int(obj["held_count"]) and obj["held_count"] != holds:
        fixes.append(f"FIX: held_count must equal the number of 'hold' decisions ({holds}).")
    status = obj["package_status"]
    if not isinstance(status, str) or status not in STATUSES:
        fixes.append(f"FIX: package_status must be one of {STATUSES}.")
    else:
        want = "submit_all" if holds == 0 else ("hold_all" if submits == 0 else "submit_partial")
        if status != want:
            fixes.append(f"FIX: package_status should be '{want}' given {submits} submitted and {holds} held.")
    return fixes


def _eq(got: Any, exp: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
        else:
            for i, (g, e) in enumerate(zip(got, exp)):
                _eq(g, e, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append(f"FAIL: {path} should have keys {sorted(exp)}.")
        else:
            for k in exp:
                _eq(got[k], exp[k], f"{path}.{k}", errs)
    elif exp is None:
        if got is not None:
            errs.append(f"FAIL: {path} should be null.")
    else:
        errs.append(f"FAIL: {path} has an unsupported expected type.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    obj, err = _parse(output)
    if err:
        return [err]
    errs: list[str] = []
    _eq(obj, expected, "answer", errs)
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
