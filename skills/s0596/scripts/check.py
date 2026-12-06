from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_SEARCH_TYPES = {"full_search", "two_owner_search", "current_owner_search", "update_search"}
VALID_EVIDENCE = {
    "deed_records",
    "open_mortgages_and_liens",
    "property_tax_status",
    "judgment_and_lien_docket",
    "plat_and_easement_records",
    "date_down_endorsement",
}
VALID_ROLES = {"grantor", "grantee", "borrower", "buyer", "seller", "lender"}


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    try:
        data = json.loads(output)
    except Exception as exc:
        return [f"FIX: Output must be valid JSON: {exc}"]

    if not isinstance(data, dict):
        return ["FIX: Root JSON value must be an object."]

    required_keys = {"order_number", "search_type_requested", "evidence_types_required", "property_description", "parties"}
    missing = required_keys - set(data.keys())
    if missing:
        fixes.append(f"FIX: Missing required keys: {sorted(missing)}")

    extra = set(data.keys()) - required_keys
    if extra:
        fixes.append(f"FIX: Unexpected keys: {sorted(extra)}")

    if "search_type_requested" in data and data["search_type_requested"] not in VALID_SEARCH_TYPES:
        fixes.append(f"FIX: Invalid search_type_requested: {data['search_type_requested']}")

    if "evidence_types_required" in data:
        if not isinstance(data["evidence_types_required"], list):
            fixes.append("FIX: evidence_types_required must be a list.")
        else:
            for ev in data["evidence_types_required"]:
                if ev not in VALID_EVIDENCE:
                    fixes.append(f"FIX: Invalid evidence type: {ev}")

    if "property_description" in data:
        prop = data["property_description"]
        if not isinstance(prop, dict):
            fixes.append("FIX: property_description must be an object.")
        else:
            prop_keys = {"parcel_id", "street_address", "legal_description"}
            p_missing = prop_keys - set(prop.keys())
            if p_missing:
                fixes.append(f"FIX: Missing property_description keys: {sorted(p_missing)}")
            p_extra = set(prop.keys()) - prop_keys
            if p_extra:
                fixes.append(f"FIX: Unexpected property_description keys: {sorted(p_extra)}")

    if "parties" in data:
        if not isinstance(data["parties"], list):
            fixes.append("FIX: parties must be an array.")
        else:
            for idx, p in enumerate(data["parties"]):
                if not isinstance(p, dict):
                    fixes.append(f"FIX: party at index {idx} must be an object.")
                    continue
                p_keys = {"name", "role"}
                if set(p.keys()) != p_keys:
                    fixes.append(f"FIX: party at index {idx} must have exactly 'name' and 'role'.")
                if p.get("role") not in VALID_ROLES:
                    fixes.append(f"FIX: party at index {idx} has invalid role: {p.get('role')}")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if expected is None:
        return ["FAIL: case has no expected output"]

    try:
        actual = json.loads(output)
    except Exception:
        return ["FAIL: output is not valid JSON"]

    if actual != expected:
        return [f"FAIL: output does not match expected.\nExpected: {expected}\nActual: {actual}"]

    return []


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
