#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    if "```" in output:
        fixes.append("FIX: Remove code fences.")
    obj = _parse(output)
    if not isinstance(obj, dict):
        return fixes + ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != {"robot_name", "records"}:
        fixes.append("FIX: Top-level keys must be robot_name and records only.")
    if not isinstance(obj.get("records"), list):
        fixes.append("FIX: records must be an array.")
    for r in obj.get("records", []) if isinstance(obj.get("records"), list) else []:
        if not isinstance(r, dict) or set(r.keys()) != {"item_name", "kind", "destination", "complete"}:
            fixes.append("FIX: Each record needs exactly item_name, kind, destination, complete.")
            break
        if r.get("kind") not in ("program", "parameter"):
            fixes.append("FIX: kind must be program or parameter.")
        if r.get("complete") not in ("yes", "no"):
            fixes.append("FIX: complete must be yes or no.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if type(obj) is not dict:
        return ["FAIL: not an object"]
    if obj.get("robot_name") != exp["robot_name"] or type(obj.get("robot_name")) is not str:
        errors.append("FAIL: robot_name mismatch")
    got = obj.get("records")
    want = exp["records"]
    if type(got) is not list or len(got) != len(want):
        errors.append("FAIL: records count mismatch")
        return errors
    for g, w in zip(got, want):
        for k in ("item_name", "kind", "destination", "complete"):
            if type(g.get(k)) is not str or g.get(k) != w[k]:
                errors.append(f"FAIL: {k} mismatch")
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
