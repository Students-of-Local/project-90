from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        parsed = json.loads(output)
    except Exception as e:
        return [f"FIX: Output is not valid JSON: {e}"]

    if not isinstance(parsed, dict):
        return ["FIX: Root JSON value must be an object."]

    for key in ["course_id", "audited_roster", "summary"]:
        if key not in parsed:
            fixes.append(f"FIX: Missing required top-level field '{key}'.")

    if "audited_roster" in parsed:
        if not isinstance(parsed["audited_roster"], list):
            fixes.append("FIX: 'audited_roster' must be a list.")
        else:
            for i, item in enumerate(parsed["audited_roster"]):
                if not isinstance(item, dict):
                    fixes.append(f"FIX: Roster item {i} must be an object.")
                    continue
                for f in ["student_id", "student_name", "attendance_rate_pct", "hours_earned", "attendance_status", "competency_status", "record_compliance"]:
                    if f not in item:
                        fixes.append(f"FIX: Item {i} missing '{f}'.")

    if "summary" in parsed:
        summary = parsed["summary"]
        if not isinstance(summary, dict):
            fixes.append("FIX: 'summary' must be an object.")
        else:
            for f in ["total_enrolled", "fully_compliant_count", "industry_cert_eligible_count", "retention_disposition", "audit_outcome"]:
                if f not in summary:
                    fixes.append(f"FIX: Summary missing '{f}'.")

    return fixes


def _compare_values(exp: Any, act: Any, path: str) -> list[str]:
    errs: list[str] = []
    if isinstance(exp, bool):
        if not isinstance(act, bool) or exp != act:
            errs.append(f"FAIL: {path} expected bool {exp}, got {act} ({type(act).__name__})")
        return errs
    if isinstance(exp, int) and not isinstance(exp, bool):
        if isinstance(act, float):
            if act.is_integer() and int(act) == exp:
                return errs
            errs.append(f"FAIL: {path} expected integer {exp}, got non-integer float {act}")
            return errs
        if not isinstance(act, int) or isinstance(act, bool) or act != exp:
            errs.append(f"FAIL: {path} expected int {exp}, got {act} ({type(act).__name__})")
        return errs
    if isinstance(exp, float):
        if not isinstance(act, (int, float)) or isinstance(act, bool):
            errs.append(f"FAIL: {path} expected float {exp}, got {act} ({type(act).__name__})")
        elif not math.isclose(float(exp), float(act), rel_tol=1e-4, abs_tol=0.01):
            errs.append(f"FAIL: {path} expected float {exp}, got {act}")
        return errs
    if isinstance(exp, str):
        if not isinstance(act, str) or exp != act:
            errs.append(f"FAIL: {path} expected string '{exp}', got '{act}'")
        return errs
    if isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            errs.append(f"FAIL: {path} list length mismatch: expected {len(exp)}, got {len(act) if isinstance(act, list) else type(act).__name__}")
            return errs
        for i, (e_item, a_item) in enumerate(zip(exp, act)):
            errs.extend(_compare_values(e_item, a_item, f"{path}[{i}]"))
        return errs
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append(f"FAIL: {path} expected object, got {type(act).__name__}")
            return errs
        exp_keys = set(exp.keys())
        act_keys = set(act.keys())
        if exp_keys != act_keys:
            errs.append(f"FAIL: {path} keys mismatch: expected {exp_keys}, got {act_keys}")
        for k in exp:
            if k in act:
                errs.extend(_compare_values(exp[k], act[k], f"{path}.{k}"))
        return errs
    return errs


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    try:
        parsed = json.loads(output)
    except Exception:
        return ["FAIL: Could not parse JSON for grading."]

    expected = case.get("expected")
    if expected is not None:
        errors.extend(_compare_values(expected, parsed, "root"))
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
