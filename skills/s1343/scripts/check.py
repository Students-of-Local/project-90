#!/usr/bin/env python3
"""Two-layer checker for s1343: timepiece repair record."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ITEM_TYPES = {"wristwatch", "pocket watch", "wall clock", "mantel clock", "alarm clock"}
WORK = {"movement cleaning", "mainspring replacement", "crystal replacement", "battery replacement", "regulation", "gasket replacement"}
REPAIR_KEYS = ["item_type", "serial_number", "model_number", "work_performed", "charge_dollars"]


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def _num_ok(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-6)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(data.keys()) != {"total_repairs", "repairs"}:
        fixes.append("FIX: Output must have exactly the keys total_repairs and repairs.")
    if not isinstance(data.get("total_repairs"), int) or isinstance(data.get("total_repairs"), bool):
        fixes.append("FIX: total_repairs must be an integer.")
    reps = data.get("repairs")
    if not isinstance(reps, list):
        fixes.append("FIX: repairs must be an array.")
        return fixes
    if isinstance(data.get("total_repairs"), int) and data["total_repairs"] != len(reps):
        fixes.append("FIX: total_repairs must equal the number of repairs.")
    for i, r in enumerate(reps):
        if not isinstance(r, dict) or set(r.keys()) != set(REPAIR_KEYS):
            fixes.append(f"FIX: repairs[{i}] must have exactly the keys {REPAIR_KEYS}.")
            continue
        if r["item_type"] not in ITEM_TYPES:
            fixes.append(f"FIX: repairs[{i}].item_type must be one of the allowed item types.")
        if r["work_performed"] not in WORK:
            fixes.append(f"FIX: repairs[{i}].work_performed must be one of the allowed work types.")
        if isinstance(r["charge_dollars"], bool) or not isinstance(r["charge_dollars"], (int, float)):
            fixes.append(f"FIX: repairs[{i}].charge_dollars must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = _parse(output)
    if not isinstance(got, dict):
        return ["FAIL: not an object"]
    if type(got["total_repairs"]) is not int or got["total_repairs"] != exp["total_repairs"]:
        errors.append("FAIL: total_repairs mismatch")
    if not isinstance(got["repairs"], list) or len(got["repairs"]) != len(exp["repairs"]):
        return errors + ["FAIL: repairs length mismatch"]
    for i, (g, e) in enumerate(zip(got["repairs"], exp["repairs"])):
        for k in ("item_type", "serial_number", "model_number", "work_performed"):
            if type(g.get(k)) is not str or g.get(k) != e[k]:
                errors.append(f"FAIL: repairs[{i}].{k} mismatch")
        if not _num_ok(g.get("charge_dollars"), e["charge_dollars"]):
            errors.append(f"FAIL: repairs[{i}].charge_dollars mismatch")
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
