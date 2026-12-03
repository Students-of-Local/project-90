#!/usr/bin/env python3
"""Two-layer checker for s0231."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED = {"lot_mismatch", "block_mismatch", "acreage_mismatch", "none"}


def _parse(output: str) -> dict | None:
    try:
        obj = json.loads(output)
    except (ValueError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != {"matches", "parcel_id", "discrepancies"}:
        fixes.append("FIX: Output must have exactly the keys matches, parcel_id, discrepancies.")
    if not isinstance(obj.get("matches"), str) or obj.get("matches") not in ("yes", "no"):
        fixes.append("FIX: matches must be the string yes or no.")
    if not isinstance(obj.get("parcel_id"), str):
        fixes.append("FIX: parcel_id must be a string.")
    d = obj.get("discrepancies")
    if not isinstance(d, list) or any(not isinstance(x, str) or x not in ALLOWED for x in d):
        fixes.append("FIX: discrepancies must be a list of allowed values.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = _parse(output)
    if type(obj["matches"]) is not str or obj["matches"] != exp["matches"]:
        errors.append("FAIL: matches differs from expected.")
    if type(obj["parcel_id"]) is not str or obj["parcel_id"] != exp["parcel_id"]:
        errors.append("FAIL: parcel_id differs from expected.")
    if type(obj["discrepancies"]) is not list or obj["discrepancies"] != exp["discrepancies"]:
        errors.append("FAIL: discrepancies differ from expected.")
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
