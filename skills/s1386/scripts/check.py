from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    trimmed = output.strip()
    if not trimmed:
        fixes.append("FIX: Output is empty.")
        return fixes

    try:
        parsed = json.loads(trimmed)
    except json.JSONDecodeError as exc:
        fixes.append(f"FIX: Output is not valid JSON ({exc}).")
        return fixes

    if not isinstance(parsed, dict):
        fixes.append("FIX: Output must be a JSON object.")
        return fixes

    required_keys = [
        "program_id",
        "part_number",
        "overall_status",
        "block_verifications",
        "discrepancy_count",
    ]
    for rk in required_keys:
        if rk not in parsed:
            fixes.append(f"FIX: Missing required field '{rk}'.")

    if "overall_status" in parsed and parsed["overall_status"] not in [
        "VERIFIED_PASS",
        "VERIFIED_FAIL",
    ]:
        fixes.append(
            f"FIX: 'overall_status' must be 'VERIFIED_PASS' or 'VERIFIED_FAIL', got '{parsed.get('overall_status')}'."
        )

    if "discrepancy_count" in parsed and not (
        isinstance(parsed["discrepancy_count"], int)
        and not isinstance(parsed["discrepancy_count"], bool)
    ):
        fixes.append("FIX: 'discrepancy_count' must be an integer.")

    if "block_verifications" in parsed:
        if not isinstance(parsed["block_verifications"], list):
            fixes.append("FIX: 'block_verifications' must be a list.")
        else:
            valid_statuses = {"MATCH", "MISMATCH"}
            valid_discrepancies = {
                "NONE",
                "FEED_RATE_MISMATCH",
                "SPINDLE_SPEED_MISMATCH",
                "COORDINATE_DIMENSION_MISMATCH",
                "TOOL_CALL_MISMATCH",
                "COOLANT_MODE_MISMATCH",
                "OPERATION_SEQUENCE_MISMATCH",
            }
            for idx, item in enumerate(parsed["block_verifications"]):
                if not isinstance(item, dict):
                    fixes.append(f"FIX: block_verifications[{idx}] must be an object.")
                    continue
                for subkey in [
                    "block_number",
                    "instruction_type",
                    "status",
                    "discrepancy_type",
                ]:
                    if subkey not in item:
                        fixes.append(
                            f"FIX: block_verifications[{idx}] missing '{subkey}'."
                        )
                if "status" in item and item["status"] not in valid_statuses:
                    fixes.append(
                        f"FIX: block_verifications[{idx}].status invalid: {item['status']}"
                    )
                if (
                    "discrepancy_type" in item
                    and item["discrepancy_type"] not in valid_discrepancies
                ):
                    fixes.append(
                        f"FIX: block_verifications[{idx}].discrepancy_type invalid: {item['discrepancy_type']}"
                    )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return errors

    parsed = json.loads(output.strip())

    if parsed.get("program_id") != expected.get("program_id"):
        errors.append(
            f"FAIL: program_id mismatch: expected {expected.get('program_id')}, got {parsed.get('program_id')}"
        )

    if parsed.get("part_number") != expected.get("part_number"):
        errors.append(
            f"FAIL: part_number mismatch: expected {expected.get('part_number')}, got {parsed.get('part_number')}"
        )

    if parsed.get("overall_status") != expected.get("overall_status"):
        errors.append(
            f"FAIL: overall_status mismatch: expected {expected.get('overall_status')}, got {parsed.get('overall_status')}"
        )

    if parsed.get("discrepancy_count") != expected.get("discrepancy_count"):
        errors.append(
            f"FAIL: discrepancy_count mismatch: expected {expected.get('discrepancy_count')}, got {parsed.get('discrepancy_count')}"
        )

    exp_blocks = expected.get("block_verifications", [])
    act_blocks = parsed.get("block_verifications", [])

    if len(exp_blocks) != len(act_blocks):
        errors.append(
            f"FAIL: block_verifications length mismatch: expected {len(exp_blocks)}, got {len(act_blocks)}"
        )
    else:
        for idx, (exp_b, act_b) in enumerate(zip(exp_blocks, act_blocks)):
            if not isinstance(act_b, dict):
                errors.append(f"FAIL: block_verifications[{idx}] not a dict.")
                continue
            for field in [
                "block_number",
                "instruction_type",
                "status",
                "discrepancy_type",
            ]:
                if act_b.get(field) != exp_b.get(field):
                    errors.append(
                        f"FAIL: block_verifications[{idx}].{field} mismatch: expected {exp_b.get(field)}, got {act_b.get(field)}"
                    )

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(case["input"], output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
