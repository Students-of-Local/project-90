"""Deterministic two-layer checker for s0352: Test changes to database applications or systems."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = [
    "change_id",
    "target_system",
    "change_type",
    "latency_delta_ms",
    "latency_status",
    "data_integrity_status",
    "error_status",
    "overall_result",
    "rollback_required",
    "deployment_action",
]

ALLOWED_CHANGE_TYPES = {
    "schema_migration",
    "index_rebuild",
    "query_optimization",
    "engine_upgrade",
}


def _parse_json(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return None, fixes
    if trimmed.startswith("```"):
        fixes.append("FIX: Do not use markdown code fences.")
        lines = trimmed.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        trimmed = "\n".join(lines).strip()
    try:
        parsed = json.loads(trimmed)
    except Exception as exc:
        fixes.append(f"FIX: Output is not valid JSON: {exc}")
        return None, fixes
    if not isinstance(parsed, dict):
        fixes.append("FIX: Top-level JSON must be an object.")
        return None, fixes
    return parsed, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    parsed, parse_fixes = _parse_json(output)
    if parsed is None:
        return parse_fixes

    extra_keys = set(parsed.keys()) - set(REQUIRED_FIELDS)
    if extra_keys:
        fixes.append(f"FIX: Unexpected fields: {sorted(extra_keys)}")

    missing_keys = set(REQUIRED_FIELDS) - set(parsed.keys())
    if missing_keys:
        fixes.append(f"FIX: Missing required fields: {sorted(missing_keys)}")
        return fixes

    if not isinstance(parsed["change_id"], str):
        fixes.append("FIX: change_id must be a string.")
    if not isinstance(parsed["target_system"], str):
        fixes.append("FIX: target_system must be a string.")

    if parsed["change_type"] not in ALLOWED_CHANGE_TYPES:
        fixes.append(f"FIX: change_type must be one of {sorted(ALLOWED_CHANGE_TYPES)}.")

    delta = parsed["latency_delta_ms"]
    if not isinstance(delta, (int, float)) or isinstance(delta, bool) or not math.isfinite(delta):
        fixes.append("FIX: latency_delta_ms must be a finite number.")

    if parsed["latency_status"] not in ("PASS", "FAIL"):
        fixes.append("FIX: latency_status must be 'PASS' or 'FAIL'.")
    if parsed["data_integrity_status"] not in ("PASS", "FAIL"):
        fixes.append("FIX: data_integrity_status must be 'PASS' or 'FAIL'.")
    if parsed["error_status"] not in ("PASS", "FAIL"):
        fixes.append("FIX: error_status must be 'PASS' or 'FAIL'.")

    if parsed["overall_result"] not in ("PASSED", "FAILED"):
        fixes.append("FIX: overall_result must be 'PASSED' or 'FAILED'.")
    if parsed["rollback_required"] not in ("YES", "NO"):
        fixes.append("FIX: rollback_required must be 'YES' or 'NO'.")
    if parsed["deployment_action"] not in ("APPROVE_PROMOTION", "TRIGGER_ROLLBACK"):
        fixes.append("FIX: deployment_action must be 'APPROVE_PROMOTION' or 'TRIGGER_ROLLBACK'.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    parsed, _ = _parse_json(output)
    if parsed is None:
        return ["FAIL: Output could not be parsed."]

    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: Ground-truth expected output missing or malformed."]

    for field in REQUIRED_FIELDS:
        if field not in parsed:
            errors.append(f"FAIL: Missing field {field}")
            continue
        actual_val = parsed[field]
        exp_val = expected[field]

        # Strict type checking
        if type(actual_val) is not type(exp_val):
            if isinstance(exp_val, float) and isinstance(actual_val, (int, float)) and not isinstance(actual_val, bool):
                pass
            else:
                errors.append(
                    f"FAIL: Field '{field}' type mismatch: expected {type(exp_val).__name__}, got {type(actual_val).__name__}"
                )
                continue

        if isinstance(exp_val, (int, float)) and not isinstance(exp_val, bool):
            # Tolerance smaller than last written digit (0.01)
            if abs(float(actual_val) - float(exp_val)) >= 0.005:
                errors.append(f"FAIL: Field '{field}' expected {exp_val}, got {actual_val}")
        else:
            if actual_val != exp_val:
                errors.append(f"FAIL: Field '{field}' expected '{exp_val}', got '{actual_val}'")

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
