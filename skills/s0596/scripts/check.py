#!/usr/bin/env python3
"""Deterministic two-layer checker for s0596."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

EVIDENCE = {"abstract_of_title", "title_insurance_commitment", "chain_of_title", "tax_certificate", "lien_search", "judgment_search", "survey", "other"}
ROLES = {"grantor", "grantee", "owner", "lender", "borrower", "other"}
KEYS = {"evidence_types", "property_description", "parties"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict) or set(obj) != KEYS:
        return ["FIX: Output must have exactly the keys evidence_types, property_description, parties."]
    if not isinstance(obj["evidence_types"], list) or any(e not in EVIDENCE for e in obj["evidence_types"]):
        fixes.append("FIX: evidence_types must be values from the allowed enum.")
    if not isinstance(obj["property_description"], str):
        fixes.append("FIX: property_description must be a string.")
    if not isinstance(obj["parties"], list):
        fixes.append("FIX: parties must be an array.")
    else:
        for p in obj["parties"]:
            if not isinstance(p, dict) or set(p) != {"name", "role"} or p["role"] not in ROLES:
                fixes.append("FIX: each party needs name and a valid role.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["evidence_types"] != exp["evidence_types"]:
        errors.append("FAIL: evidence_types differs from expected.")
    if obj["property_description"] != exp["property_description"]:
        errors.append("FAIL: property_description differs from expected.")
    if obj["parties"] != exp["parties"]:
        errors.append("FAIL: parties differ from expected.")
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
