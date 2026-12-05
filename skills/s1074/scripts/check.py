#!/usr/bin/env python3
"""Two-layer checker for the s1074 inventory transfer form."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["transfer_no", "date", "from_location", "to_location", "item_code",
        "item_name", "quantity", "unit_value", "unit", "transfer_total"]
STR_KEYS = {"transfer_no", "date", "from_location", "to_location", "item_code",
            "item_name", "unit"}
NUM_KEYS = {"unit_value", "transfer_total"}
INT_KEYS = {"quantity"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output one JSON object only."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    missing = [k for k in KEYS if k not in obj]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing))
    extra = [k for k in obj if k not in KEYS]
    if extra:
        fixes.append("FIX: Remove extra keys: " + ", ".join(extra))
    for k in STR_KEYS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be a string.")
    for k in NUM_KEYS:
        if k in obj and (isinstance(obj[k], bool) or not isinstance(obj[k], (int, float))):
            fixes.append(f"FIX: {k} must be a number.")
    for k in INT_KEYS:
        v = obj.get(k)
        if k in obj and (isinstance(v, bool) or not isinstance(v, int)):
            fixes.append(f"FIX: {k} must be a whole-number integer.")
    if isinstance(obj.get("date"), str) and not DATE_RE.match(obj["date"]):
        fixes.append("FIX: date must be YYYY-MM-DD.")
    return fixes


def _close(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, ov = exp[k], obj[k]
        if k in STR_KEYS:
            if ov != ev or type(ov) is not type(ev):
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}")
        elif k in INT_KEYS:
            if isinstance(ov, bool) or not isinstance(ov, int) or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}")
        else:
            if not _close(ov, ev):
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}")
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
