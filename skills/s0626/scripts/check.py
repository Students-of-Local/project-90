from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    try:
        data = json.loads(output)
    except Exception as e:
        return [f"FIX: JSON decode error: {e}"]

    if not isinstance(data, dict):
        return ["FIX: Root output must be a JSON object."]

    required_top = [
        "course_code",
        "assignment_title",
        "total_items",
        "assigned_items_count",
        "total_assigned_pages",
        "estimated_reading_minutes",
        "items",
    ]
    for key in required_top:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")

    if fixes:
        return fixes

    if not isinstance(data["course_code"], str):
        fixes.append("FIX: 'course_code' must be a string.")
    if not isinstance(data["assignment_title"], str):
        fixes.append("FIX: 'assignment_title' must be a string.")

    for int_fld in ["total_items", "assigned_items_count", "total_assigned_pages", "estimated_reading_minutes"]:
        val = data.get(int_fld)
        if isinstance(val, bool) or not isinstance(val, (int, float)) or (isinstance(val, float) and not val.is_integer()):
            fixes.append(f"FIX: '{int_fld}' must be an integer.")

    if not isinstance(data.get("items"), list):
        fixes.append("FIX: 'items' must be a list.")
    else:
        for idx, item in enumerate(data["items"]):
            if not isinstance(item, dict):
                fixes.append(f"FIX: items[{idx}] must be a dict.")
                continue
            for req_sub in ["item_id", "title", "material_type", "page_count", "relevance_status", "assignment_decision"]:
                if req_sub not in item:
                    fixes.append(f"FIX: items[{idx}] missing '{req_sub}'.")
            if "material_type" in item and item["material_type"] not in ["monograph", "journal_article", "archival_spec", "field_report"]:
                fixes.append(f"FIX: items[{idx}].material_type has invalid value.")
            if "relevance_status" in item and item["relevance_status"] not in ["core_required", "supplementary", "excluded"]:
                fixes.append(f"FIX: items[{idx}].relevance_status has invalid value.")
            if "assignment_decision" in item and item["assignment_decision"] not in ["include", "omit"]:
                fixes.append(f"FIX: items[{idx}].assignment_decision has invalid value.")
            pc = item.get("page_count")
            if isinstance(pc, bool) or not isinstance(pc, (int, float)) or (isinstance(pc, float) and not pc.is_integer()):
                fixes.append(f"FIX: items[{idx}].page_count must be an integer.")

    return fixes


def _compare_values(exp: Any, got: Any, path: str) -> list[str]:
    errors: list[str] = []
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errors.append(f"FAIL: {path} expected bool {exp}, got {got!r}")
        return errors

    if isinstance(exp, int) and not isinstance(exp, bool):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            errors.append(f"FAIL: {path} expected integer, got {type(got).__name__}")
            return errors
        if isinstance(got, float) and not got.is_integer():
            errors.append(f"FAIL: {path} expected whole integer, got float {got}")
            return errors
        if int(got) != exp:
            errors.append(f"FAIL: {path} expected {exp}, got {got}")
        return errors

    if isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            errors.append(f"FAIL: {path} expected number, got {type(got).__name__}")
            return errors
        if abs(float(got) - exp) > 1e-4:
            errors.append(f"FAIL: {path} expected {exp}, got {got}")
        return errors

    if isinstance(exp, str):
        if not isinstance(got, str):
            errors.append(f"FAIL: {path} expected string, got {type(got).__name__}")
            return errors
        if got != exp:
            errors.append(f"FAIL: {path} expected {exp!r}, got {got!r}")
        return errors

    if isinstance(exp, list):
        if not isinstance(got, list):
            errors.append(f"FAIL: {path} expected list, got {type(got).__name__}")
            return errors
        if len(got) != len(exp):
            errors.append(f"FAIL: {path} length mismatch: expected {len(exp)}, got {len(got)}")
            return errors
        for i, (e_item, g_item) in enumerate(zip(exp, got)):
            errors.extend(_compare_values(e_item, g_item, f"{path}[{i}]"))
        return errors

    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errors.append(f"FAIL: {path} expected dict, got {type(got).__name__}")
            return errors
        exp_keys = set(exp.keys())
        got_keys = set(got.keys())
        if exp_keys != got_keys:
            missing = exp_keys - got_keys
            extra = got_keys - exp_keys
            if missing:
                errors.append(f"FAIL: {path} missing keys: {missing}")
            if extra:
                errors.append(f"FAIL: {path} extra keys: {extra}")
            return errors
        for k in exp_keys:
            errors.extend(_compare_values(exp[k], got[k], f"{path}.{k}" if path else k))
        return errors

    return errors


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return ["FAIL: Missing expected ground-truth in case."]

    got = json.loads(output)
    errors.extend(_compare_values(expected, got, ""))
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
