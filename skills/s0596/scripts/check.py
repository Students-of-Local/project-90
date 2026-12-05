#!/usr/bin/env python3
"""Two-layer checker for s0596 (title search request extraction)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_EVIDENCE = {
    "abstract_of_title", "title_insurance_commitment", "chain_of_title_report",
    "tax_search", "judgment_lien_search", "bankruptcy_search", "survey", "none_required",
}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only, no fences."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != {"evidence_types", "properties", "parties"}:
        fixes.append("FIX: Keys must be exactly evidence_types, properties, parties.")
    ev = obj.get("evidence_types")
    if not isinstance(ev, list):
        fixes.append("FIX: evidence_types must be an array.")
    else:
        for v in ev:
            if v not in ALLOWED_EVIDENCE:
                fixes.append(f"FIX: evidence_types value {v!r} is not allowed.")
        if len(set(ev)) != len(ev):
            fixes.append("FIX: evidence_types must not repeat a value.")
    for key, field in (("properties", "description"), ("parties", "name")):
        items = obj.get(key)
        if not isinstance(items, list):
            fixes.append(f"FIX: {key} must be an array.")
            continue
        for item in items:
            if not isinstance(item, dict) or set(item.keys()) != {field} or not isinstance(item[field], str):
                fixes.append(f"FIX: each {key} item must be an object with only a string {field}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    got = json.loads(output)
    if got.get("evidence_types") != expected["evidence_types"]:
        errors.append("FAIL: evidence_types differ from expected.")
    if got.get("properties") != expected["properties"]:
        errors.append("FAIL: properties differ from expected.")
    if got.get("parties") != expected["parties"]:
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
