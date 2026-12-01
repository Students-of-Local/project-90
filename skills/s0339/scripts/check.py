#!/usr/bin/env python3
"""Two-layer checker for s0339."""
from __future__ import annotations

import json
import sys
from typing import Any

ALLOWED_EQUIPMENT = {"hub", "router", "switch", "controller", "multiplexer", "other"}
ALLOWED_NETWORK = {"LAN", "WAN", "LAN and WAN"}
ALLOWED_PURPOSE = {"installation", "testing", "installation and testing"}
REQUIRED_KEYS = ["network_type", "equipment", "purpose", "parameters"]


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return only a JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for key in REQUIRED_KEYS:
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    for key in obj:
        if key not in REQUIRED_KEYS:
            fixes.append(f"FIX: Remove extra key '{key}'.")
    if fixes:
        return fixes
    if obj["network_type"] not in ALLOWED_NETWORK:
        fixes.append("FIX: network_type must be LAN, WAN, or LAN and WAN.")
    if obj["purpose"] not in ALLOWED_PURPOSE:
        fixes.append("FIX: purpose must be installation, testing, or installation and testing.")
    if not isinstance(obj["equipment"], list):
        fixes.append("FIX: equipment must be an array.")
    else:
        for item in obj["equipment"]:
            if item not in ALLOWED_EQUIPMENT:
                fixes.append(f"FIX: Unknown equipment '{item}'.")
    if not isinstance(obj["parameters"], list):
        fixes.append("FIX: parameters must be an array.")
    else:
        for p in obj["parameters"]:
            if not isinstance(p, dict) or set(p.keys()) != {"name", "value"}:
                fixes.append("FIX: each parameter needs exactly 'name' and 'value'.")
            elif not isinstance(p["name"], str) or not isinstance(p["value"], str):
                fixes.append("FIX: parameter name and value must be strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in REQUIRED_KEYS:
        if type(obj[key]) is not type(exp[key]):
            errors.append(f"FAIL: type mismatch for '{key}'.")
        elif obj[key] != exp[key]:
            errors.append(f"FAIL: '{key}' differs from expected.")
    return errors


def main() -> int:
    import argparse
    from pathlib import Path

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
