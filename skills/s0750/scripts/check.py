#!/usr/bin/env python3
"""Two-layer checker for s0750."""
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
        fixes.append("FIX: Output is empty.")
        return fixes
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be a single JSON object.")
        return fixes
    if set(obj.keys()) != {"transcript", "corrections"}:
        fixes.append("FIX: Output must have exactly the keys transcript and corrections.")
    if not isinstance(obj.get("corrections"), list):
        fixes.append("FIX: corrections must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if not isinstance(obj.get("transcript"), str) or obj["transcript"] != exp["transcript"]:
        errors.append("FAIL: transcript does not match.")
    got = obj.get("corrections")
    want = exp["corrections"]
    if not isinstance(got, list) or len(got) != len(want):
        errors.append("FAIL: corrections list does not match.")
        return errors
    for g, w in zip(got, want):
        if not isinstance(g, dict) or set(g.keys()) != {"transcribed", "correct"}:
            errors.append("FAIL: correction entry has wrong keys.")
            continue
        if not isinstance(g["transcribed"], str) or g["transcribed"] != w["transcribed"]:
            errors.append("FAIL: transcribed word mismatch.")
        if not isinstance(g["correct"], str) or g["correct"] != w["correct"]:
            errors.append("FAIL: correct word mismatch.")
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
