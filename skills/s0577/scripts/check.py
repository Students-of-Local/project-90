#!/usr/bin/env python3
"""Two-layer checker for s0577."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUEST_TYPES = {"streamflow", "precipitation", "groundwater", "water_quality"}
UNITS = {"cfs", "mm", "ft", "mg/L"}
DELIVERY = {"delivered", "partial", "not_available"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single valid JSON object."]


def _same_number(a: Any, b: Any) -> bool:
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool)):
        return False
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-9)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("request_type", "requester", "records", "delivery_note"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if obj.get("request_type") not in REQUEST_TYPES:
        fixes.append("FIX: request_type must be one of streamflow, precipitation, groundwater, water_quality.")
    if obj.get("delivery_note") not in DELIVERY:
        fixes.append("FIX: delivery_note must be delivered, partial, or not_available.")
    recs = obj.get("records")
    if not isinstance(recs, list):
        fixes.append("FIX: records must be an array.")
    else:
        for i, r in enumerate(recs):
            if not isinstance(r, dict) or set(r.keys()) != {"station_id", "date", "value", "units"}:
                fixes.append(f"FIX: records[{i}] must have exactly station_id, date, value, units.")
                continue
            if isinstance(r["value"], bool) or not isinstance(r["value"], (int, float)):
                fixes.append(f"FIX: records[{i}].value must be a number.")
            if r["units"] not in UNITS:
                fixes.append(f"FIX: records[{i}].units must be one of cfs, mm, ft, mg/L.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj) is not dict or set(obj.keys()) != set(exp.keys()):
        return ["FAIL: top-level keys differ from expected."]
    for key in ("request_type", "requester", "delivery_note"):
        if type(obj[key]) is not type(exp[key]) or obj[key] != exp[key]:
            return [f"FAIL: {key} differs from expected."]
    if type(obj["records"]) is not list or len(obj["records"]) != len(exp["records"]):
        return ["FAIL: records count differs from expected."]
    for i, (g, e) in enumerate(zip(obj["records"], exp["records"])):
        for key in ("station_id", "date", "units"):
            if type(g[key]) is not type(e[key]) or g[key] != e[key]:
                return [f"FAIL: records[{i}].{key} differs from expected."]
        if not _same_number(g["value"], e["value"]):
            return [f"FAIL: records[{i}].value differs from expected."]
    return []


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
