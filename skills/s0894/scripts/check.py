#!/usr/bin/env python3
"""Two-layer checker for s0894. Runtime FIX lines name the rule, never the expected answer."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"validated", "contradicted", "unconfirmed"}
OVERALL = {"validated", "contradicted", "unconfirmed", "mixed"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("report_id", "overall_status", "corroborating_sources", "claims"):
        if key not in obj:
            fixes.append(f"FIX: Missing required key '{key}'.")
    if fixes:
        return fixes
    if not isinstance(obj["report_id"], str):
        fixes.append("FIX: 'report_id' must be a string.")
    if obj["overall_status"] not in OVERALL:
        fixes.append("FIX: 'overall_status' must be one of the allowed enum values.")
    cs = obj["corroborating_sources"]
    if type(cs) is not int or cs < 0:
        fixes.append("FIX: 'corroborating_sources' must be a non-negative integer, not a string or float.")
    if not isinstance(obj["claims"], list):
        fixes.append("FIX: 'claims' must be an array.")
    else:
        for i, c in enumerate(obj["claims"]):
            if not isinstance(c, dict):
                fixes.append(f"FIX: Claim at index {i} must be an object.")
                continue
            for k in ("claim_id", "status", "source_id"):
                if k not in c:
                    fixes.append(f"FIX: Claim at index {i} is missing '{k}'.")
            if "status" in c and c["status"] not in STATUSES:
                fixes.append(f"FIX: Claim at index {i} has a status outside the allowed enum.")
            if set(c) - {"claim_id", "status", "source_id"}:
                fixes.append(f"FIX: Claim at index {i} has keys not in the schema.")
    if set(obj) - {"report_id", "overall_status", "corroborating_sources", "claims"}:
        fixes.append("FIX: Top-level object has keys not in the schema.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    return _shape(obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["corroborating_sources"]) is not type(exp["corroborating_sources"]) or obj["corroborating_sources"] != exp["corroborating_sources"]:
        errors.append("FAIL: corroborating_sources differs from expected.")
    if obj["report_id"] != exp["report_id"]:
        errors.append("FAIL: report_id differs from expected.")
    if obj["overall_status"] != exp["overall_status"]:
        errors.append("FAIL: overall_status differs from expected.")
    if obj["claims"] != exp["claims"]:
        errors.append("FAIL: claims differ from expected.")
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
