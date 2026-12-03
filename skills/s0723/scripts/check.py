#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID = {"fidelity", "brightness", "contrast"}
STATUS = {"within", "above", "below"}


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    if set(data) != {"console", "channel", "adjustments"}:
        fixes.append("FIX: Top-level keys must be console, channel, adjustments.")
    if not isinstance(data.get("adjustments"), list):
        fixes.append("FIX: adjustments must be a list.")
    else:
        for a in data["adjustments"]:
            if not isinstance(a, dict) or set(a) != {"name", "status", "correction"}:
                fixes.append("FIX: each adjustment needs name, status, correction.")
                continue
            if a["name"] not in VALID:
                fixes.append("FIX: name must be fidelity, brightness or contrast.")
            if a["status"] not in STATUS:
                fixes.append("FIX: status must be within, above or below.")
            if isinstance(a["correction"], bool) or not isinstance(a["correction"], (int, float)):
                fixes.append("FIX: correction must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output)
    exp = case["expected"]
    if data["console"] != exp["console"]:
        errors.append("FAIL: console mismatch")
    if data["channel"] != exp["channel"]:
        errors.append("FAIL: channel mismatch")
    got = {a["name"]: a for a in data["adjustments"]}
    want = {a["name"]: a for a in exp["adjustments"]}
    if set(got) != set(want):
        errors.append("FAIL: parameter set mismatch")
    for name, w in want.items():
        g = got.get(name)
        if g is None:
            continue
        if g["status"] != w["status"]:
            errors.append(f"FAIL: {name} status mismatch")
        if abs(float(g["correction"]) - float(w["correction"])) > 1e-6:
            errors.append(f"FAIL: {name} correction mismatch")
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
