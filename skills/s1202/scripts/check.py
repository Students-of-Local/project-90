#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

QUALITY = {"grade_a", "grade_b", "reject"}
MATERIAL = {"steel", "copper", "polymer"}
TEST = {"pass", "fail", "pending"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def _num_ok(a, b, tol=0.006):
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isfinite(a) and abs(a - b) <= tol


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("site", "lots", "total_quantity", "total_weight_kg", "total_value"):
        if key not in data:
            fixes.append(f"FIX: Missing key {key}.")
    if isinstance(data.get("lots"), list):
        for i, lot in enumerate(data["lots"]):
            if not isinstance(lot, dict):
                fixes.append(f"FIX: lots[{i}] must be an object.")
                continue
            if lot.get("quality") not in QUALITY:
                fixes.append(f"FIX: lots[{i}].quality must be grade_a, grade_b or reject.")
            if lot.get("material") not in MATERIAL:
                fixes.append(f"FIX: lots[{i}].material must be steel, copper or polymer.")
            if lot.get("test_result") not in TEST:
                fixes.append(f"FIX: lots[{i}].test_result must be pass, fail or pending.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got, _ = _parse(output)
    if got.get("site") != exp["site"]:
        errors.append("FAIL: site mismatch.")
    if not isinstance(got.get("lots"), list) or len(got["lots"]) != len(exp["lots"]):
        errors.append("FAIL: lot count mismatch.")
    else:
        for i, (g, e) in enumerate(zip(got["lots"], exp["lots"])):
            for k in ("lot_id", "quality", "material", "test_result"):
                if type(g.get(k)) is not type(e[k]) or g.get(k) != e[k]:
                    errors.append(f"FAIL: lots[{i}].{k} mismatch.")
            if type(g.get("quantity")) is not int or g.get("quantity") != e["quantity"]:
                errors.append(f"FAIL: lots[{i}].quantity mismatch.")
            if not _num_ok(g.get("weight_kg"), e["weight_kg"]):
                errors.append(f"FAIL: lots[{i}].weight_kg mismatch.")
            if not _num_ok(g.get("value"), e["value"]):
                errors.append(f"FAIL: lots[{i}].value mismatch.")
    if type(got.get("total_quantity")) is not int or got.get("total_quantity") != exp["total_quantity"]:
        errors.append("FAIL: total_quantity mismatch.")
    if not _num_ok(got.get("total_weight_kg"), exp["total_weight_kg"]):
        errors.append("FAIL: total_weight_kg mismatch.")
    if not _num_ok(got.get("total_value"), exp["total_value"]):
        errors.append("FAIL: total_value mismatch.")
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
