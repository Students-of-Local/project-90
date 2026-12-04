#!/usr/bin/env python3
"""Two-layer checker for s0129 (tax forms needed from financial records).

Layer 1 (runtime): sees only the input and the answer; internal consistency fixes.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ORDER = [
    "Form 1040", "Form 2441", "Form 8863", "Form 8949", "Schedule 1",
    "Schedule 8812", "Schedule A", "Schedule B", "Schedule C",
    "Schedule D", "Schedule E", "Schedule SE",
]
INT_KEYS = ["interest_and_dividends_total", "business_net_profit", "itemized_deductions_total"]
KEYS = INT_KEYS + ["forms_needed"]


def _parse(output: Any) -> tuple[Any, str | None]:
    if not isinstance(output, str):
        return None, "FIX: Output must be a JSON text."
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("```"):
        lines = s.split("\n")
        if len(lines) >= 3 and lines[-1].strip() == "```":
            s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object only, no extra words."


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
    if not isinstance(obj, dict):
        return ["FIX: The answer must be one JSON object."]
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    for k in INT_KEYS:
        if not _is_int(obj[k]):
            fixes.append(f"FIX: '{k}' must be a whole number (no quotes, no decimals).")
    forms = obj["forms_needed"]
    if not isinstance(forms, list) or not all(isinstance(f, str) for f in forms):
        fixes.append("FIX: 'forms_needed' must be a list of form names (strings).")
        return fixes
    for f in forms:
        if f not in ORDER:
            fixes.append(f"FIX: '{f}' is not an allowed form name. Allowed: {', '.join(ORDER)}.")
    if len(set(forms)) != len(forms):
        fixes.append("FIX: Each form may appear only once in forms_needed.")
    known = [f for f in forms if f in ORDER]
    if known != sorted(known, key=ORDER.index):
        fixes.append("FIX: Put forms_needed in the fixed order: " + ", ".join(ORDER) + ".")
    if fixes:
        return fixes
    have = set(forms)
    if "Form 1040" not in have:
        fixes.append("FIX: Form 1040 is always needed.")
    if ("Form 8949" in have) != ("Schedule D" in have):
        fixes.append("FIX: Form 8949 and Schedule D go together: include both or neither.")
    if not all(_is_int(obj[k]) for k in INT_KEYS):
        return fixes
    if (obj["interest_and_dividends_total"] > 1500) != ("Schedule B" in have):
        fixes.append("FIX: Schedule B only when interest_and_dividends_total is more than 1500.")
    if (obj["business_net_profit"] >= 400) != ("Schedule SE" in have):
        fixes.append("FIX: Schedule SE only when business_net_profit is 400 or more.")
    if obj["business_net_profit"] != 0 and "Schedule C" not in have:
        fixes.append("FIX: A nonzero business_net_profit means Schedule C is needed.")
    if (have & {"Schedule C", "Schedule SE", "Schedule E"}) and "Schedule 1" not in have:
        fixes.append("FIX: Schedule C, SE or E means Schedule 1 is needed too.")
    return fixes


def _expected(case: dict[str, Any]) -> Any:
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return None
    if isinstance(exp, dict) and "forms_needed" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    return exp


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    exp = _expected(case)
    obj, err = _parse(output)
    if err or not isinstance(obj, dict):
        return errors or ["FAIL: Output is not a JSON object."]
    if not isinstance(exp, dict):
        errors.append("FAIL: No expected answer available.")
        return errors
    if set(obj.keys()) != set(exp.keys()):
        errors.append("FAIL: Keys differ from the expected answer.")
    for k in INT_KEYS:
        if k not in obj or k not in exp:
            continue
        if not _is_int(obj[k]):
            errors.append(f"FAIL: '{k}' has the wrong type.")
        elif int(obj[k]) != int(exp[k]):
            errors.append(f"FAIL: '{k}' is {obj[k]}, expected {exp[k]}.")
    got = obj.get("forms_needed")
    want = exp.get("forms_needed")
    if not isinstance(got, list) or not all(isinstance(x, str) for x in got):
        errors.append("FAIL: 'forms_needed' has the wrong type.")
    elif got != want:
        errors.append(f"FAIL: forms_needed is {got}, expected {want}.")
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
