from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_EVIDENCE_TYPES = {
    "full_abstract",
    "preliminary_title_report",
    "owners_policy",
    "mortgagee_policy",
    "limited_search_report",
    "foreclosure_guarantee",
}

VALID_ROLES = {
    "buyer",
    "seller",
    "borrower",
    "lender",
    "current_owner",
    "trustee",
    "investor",
}


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]

    try:
        data = json.loads(output)
    except Exception as e:
        return [f"FIX: Invalid JSON: {e}"]

    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]

    for key in ["request_id", "evidence_type", "search_period_years", "property", "parties"]:
        if key not in data:
            fixes.append(f"FIX: Missing required field '{key}'.")

    if fixes:
        return fixes

    if not isinstance(data["request_id"], str) or not data["request_id"].strip():
        fixes.append("FIX: 'request_id' must be a non-empty string.")

    if data["evidence_type"] not in VALID_EVIDENCE_TYPES:
        fixes.append(f"FIX: 'evidence_type' must be one of {sorted(VALID_EVIDENCE_TYPES)}.")

    if not isinstance(data["search_period_years"], int) or isinstance(data["search_period_years"], bool):
        fixes.append("FIX: 'search_period_years' must be an integer.")

    prop = data.get("property")
    if not isinstance(prop, dict):
        fixes.append("FIX: 'property' must be an object.")
    else:
        for pkey in ["parcel_id", "legal_description", "county", "state"]:
            if pkey not in prop:
                fixes.append(f"FIX: 'property' is missing '{pkey}'.")
            elif not isinstance(prop[pkey], str):
                fixes.append(f"FIX: property.{pkey} must be a string.")

    parties = data.get("parties")
    if not isinstance(parties, list):
        fixes.append("FIX: 'parties' must be an array.")
    else:
        for idx, party in enumerate(parties):
            if not isinstance(party, dict):
                fixes.append(f"FIX: parties[{idx}] must be an object.")
                continue
            if "party_name" not in party or not isinstance(party["party_name"], str):
                fixes.append(f"FIX: parties[{idx}].party_name must be a string.")
            if "role" not in party or party["role"] not in VALID_ROLES:
                fixes.append(f"FIX: parties[{idx}].role must be one of {sorted(VALID_ROLES)}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors

    expected = case.get("expected")
    if not expected:
        return errors

    data = json.loads(output)

    # Strict type checks
    if type(data["request_id"]) is not str or data["request_id"] != expected["request_id"]:
        errors.append(f"FAIL: request_id mismatch: expected {expected['request_id']!r}, got {data.get('request_id')!r}")

    if data["evidence_type"] != expected["evidence_type"]:
        errors.append(f"FAIL: evidence_type mismatch: expected {expected['evidence_type']!r}, got {data.get('evidence_type')!r}")

    if type(data["search_period_years"]) is not int or data["search_period_years"] != expected["search_period_years"]:
        errors.append(f"FAIL: search_period_years mismatch: expected {expected['search_period_years']!r}, got {data.get('search_period_years')!r}")

    prop = data.get("property", {})
    exp_prop = expected.get("property", {})
    for pk in ["parcel_id", "legal_description", "county", "state"]:
        if type(prop.get(pk)) is not str or prop.get(pk) != exp_prop.get(pk):
            errors.append(f"FAIL: property.{pk} mismatch: expected {exp_prop.get(pk)!r}, got {prop.get(pk)!r}")

    parties = data.get("parties", [])
    exp_parties = expected.get("parties", [])
    if len(parties) != len(exp_parties):
        errors.append(f"FAIL: parties count mismatch: expected {len(exp_parties)}, got {len(parties)}")
    else:
        for idx, (p, ep) in enumerate(zip(parties, exp_parties)):
            if type(p.get("party_name")) is not str or p.get("party_name") != ep.get("party_name"):
                errors.append(f"FAIL: parties[{idx}].party_name mismatch: expected {ep.get('party_name')!r}, got {p.get('party_name')!r}")
            if p.get("role") != ep.get("role"):
                errors.append(f"FAIL: parties[{idx}].role mismatch: expected {ep.get('role')!r}, got {p.get('role')!r}")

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
