#!/usr/bin/env python3
"""Two-layer checker for s1363 (production data record)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "batch_id", "product_name", "product_type", "line",
    "weight_kg", "units_processed", "start_time", "end_time", "temperature_c",
]
TYPES = {
    "batch_id": str, "product_name": str, "product_type": str, "line": str,
    "weight_kg": (int, float), "units_processed": int,
    "start_time": str, "end_time": str, "temperature_c": (int, float),
}
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
TYPE_ENUM = {"roasted", "baked", "dried", "other"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be one JSON object with no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != set(KEYS):
        fixes.append(f"FIX: Keys must be exactly {KEYS}.")
        return fixes
    for k, t in TYPES.items():
        v = obj[k]
        if isinstance(v, bool) or not isinstance(v, t):
            fixes.append(f"FIX: `{k}` has the wrong JSON type.")
    if isinstance(obj.get("units_processed"), float) and not isinstance(obj.get("units_processed"), bool):
        fixes.append("FIX: `units_processed` must be an integer.")
    if obj.get("product_type") not in TYPE_ENUM:
        fixes.append("FIX: `product_type` must be roasted, baked, dried, or other.")
    for k in ("start_time", "end_time"):
        if isinstance(obj.get(k), str) and not TIME_RE.match(obj[k]):
            fixes.append(f"FIX: `{k}` must be HH:MM 24-hour.")
    return fixes


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-6 * max(1.0, abs(b))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: `{k}` expected {ev!r}, got {ov!r}.")
        elif isinstance(ev, (int, float)):
            if not _close(float(ov), float(ev)):
                errors.append(f"FAIL: `{k}` expected {ev}, got {ov}.")
        elif type(ev) is not type(ov) or ev != ov:
            errors.append(f"FAIL: `{k}` expected {ev!r}, got {ov!r}.")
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
