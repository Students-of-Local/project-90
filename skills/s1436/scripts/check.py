#!/usr/bin/env python3
"""Two-layer checker for s1436: usable count and usable percent of a shipment."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["shipment_id", "usable_count", "usable_percent"]


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    try:
        return json.loads(text), None
    except json.JSONDecodeError as e:
        return None, f"FIX: Output is not valid JSON ({e.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in KEYS if k not in obj]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    extra = [k for k in obj if k not in KEYS]
    if extra:
        fixes.append("FIX: Remove extra keys: " + ", ".join(extra) + ".")
    if not isinstance(obj.get("shipment_id"), str):
        fixes.append("FIX: shipment_id must be a string.")
    uc = obj.get("usable_count")
    if not isinstance(uc, int) or isinstance(uc, bool):
        fixes.append("FIX: usable_count must be an integer.")
    up = obj.get("usable_percent")
    if not isinstance(up, (int, float)) or isinstance(up, bool):
        fixes.append("FIX: usable_percent must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if obj["shipment_id"] != exp["shipment_id"]:
        errors.append("FAIL: shipment_id mismatch.")
    if obj["usable_count"] != exp["usable_count"] or type(obj["usable_count"]) is not int:
        errors.append("FAIL: usable_count mismatch.")
    tol = 0.05 + 1e-9
    if not math.isclose(float(obj["usable_percent"]), float(exp["usable_percent"]), abs_tol=tol):
        errors.append("FAIL: usable_percent mismatch.")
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
