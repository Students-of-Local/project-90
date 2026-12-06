from __future__ import annotations

import argparse
import datetime
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = [
    "customer_name",
    "account_number",
    "statement_date",
    "issue_type",
    "correspondence_type",
    "mailing_method",
    "statement_balance",
    "unpaid_or_discrepant_amount",
    "adjusted_balance",
    "action_deadline",
]

ALLOWED_ISSUES = {"discrepancy", "outstanding_unpaid"}
ALLOWED_CORR = {"reconciliation_letter", "statement_notice", "formal_demand"}
ALLOWED_MAIL = {"standard_first_class", "certified_mail"}


def _parse_json(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        fixes.append("FIX: Remove markdown code fences around output.")
        lines = text.splitlines()
        start = 1
        end = len(lines)
        if lines[-1].strip().startswith("```"):
            end -= 1
        text = "\n".join(lines[start:end]).strip()
    try:
        parsed = json.loads(text)
    except Exception as exc:
        return None, [f"FIX: Output must be valid JSON: {exc}"]
    if not isinstance(parsed, dict):
        return None, ["FIX: Output JSON must be an object."]
    return parsed, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, parse_fixes = _parse_json(output)
    fixes.extend(parse_fixes)
    if data is None:
        return fixes

    extra = set(data.keys()) - set(REQUIRED_KEYS)
    if extra:
        fixes.append(f"FIX: Extraneous keys present: {sorted(extra)}")
    missing = set(REQUIRED_KEYS) - set(data.keys())
    if missing:
        fixes.append(f"FIX: Missing required keys: {sorted(missing)}")
        return fixes

    for key in ["customer_name", "account_number", "statement_date", "action_deadline"]:
        if not isinstance(data.get(key), str):
            fixes.append(f"FIX: Key '{key}' must be a string.")

    for date_key in ["statement_date", "action_deadline"]:
        val = data.get(date_key)
        if isinstance(val, str):
            try:
                datetime.date.fromisoformat(val)
            except Exception:
                fixes.append(f"FIX: Key '{date_key}' must be a valid ISO date YYYY-MM-DD.")

    if data.get("issue_type") not in ALLOWED_ISSUES:
        fixes.append(f"FIX: issue_type must be one of {sorted(ALLOWED_ISSUES)}")
    if data.get("correspondence_type") not in ALLOWED_CORR:
        fixes.append(f"FIX: correspondence_type must be one of {sorted(ALLOWED_CORR)}")
    if data.get("mailing_method") not in ALLOWED_MAIL:
        fixes.append(f"FIX: mailing_method must be one of {sorted(ALLOWED_MAIL)}")

    for num_key in ["statement_balance", "unpaid_or_discrepant_amount", "adjusted_balance"]:
        val = data.get(num_key)
        if not (isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)):
            fixes.append(f"FIX: Key '{num_key}' must be a finite number.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    data, _ = _parse_json(output)
    if data is None:
        return ["FAIL: Output could not be parsed as JSON."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: Expected answer missing in test case."]

    # Strict type and equality checks
    for key in REQUIRED_KEYS:
        exp_val = expected[key]
        act_val = data[key]
        if type(exp_val) is not type(act_val):
            # Check numeric compatibility (float vs int allowed if exact whole number)
            if isinstance(exp_val, (int, float)) and isinstance(act_val, (int, float)):
                pass
            else:
                errors.append(f"FAIL: Field '{key}' type mismatch. Expected {type(exp_val).__name__}, got {type(act_val).__name__}.")
                continue

        if isinstance(exp_val, (int, float)):
            if abs(float(exp_val) - float(act_val)) > 0.001:
                errors.append(f"FAIL: Field '{key}' value mismatch: expected {exp_val}, got {act_val}.")
        else:
            if exp_val != act_val:
                errors.append(f"FAIL: Field '{key}' mismatch: expected '{exp_val}', got '{act_val}'.")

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
