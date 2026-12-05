#!/usr/bin/env python3
"""Two-layer checker for s1363: record production data."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "machine_id",
    "product_type",
    "product_name",
    "weight_kg",
    "amount_processed_units",
    "processing_minutes",
    "temperature_c",
]
TYPES = {
    "machine_id": str,
    "product_type": str,
    "product_name": str,
    "weight_kg": (int, float),
    "amount_processed_units": int,
    "processing_minutes": int,
    "temperature_c": (int, float),
}
PRODUCT_TYPES = {"roasted", "baked", "dried"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes or ["FIX: Output is not parseable."]
    extra = set(obj) - set(KEYS)
    missing = set(KEYS) - set(obj)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    for k in KEYS:
        if k not in obj:
            continue
        t = TYPES[k]
        v = obj[k]
        if isinstance(v, bool) or not isinstance(v, t):
            fixes.append(f"FIX: Field {k} has the wrong JSON type.")
    if obj.get("product_type") not in PRODUCT_TYPES:
        fixes.append("FIX: product_type must be roasted, baked, or dried.")
    return fixes


def _close(a: Any, b: Any) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9)
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        if k in ("weight_kg", "temperature_c"):
            if not _close(obj[k], exp[k]):
                errors.append(f"FAIL: {k} expected {exp[k]} got {obj[k]}.")
        else:
            if type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
                errors.append(f"FAIL: {k} expected {exp[k]!r} got {obj[k]!r}.")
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
