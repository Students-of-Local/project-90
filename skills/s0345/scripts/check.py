#!/usr/bin/env python3
"""Deterministic two-layer checker for s0345 (backup summary)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"success", "partial", "failed"}


def _parse(output: str):
    try:
        return json.loads(output), []
    except Exception as e:
        return None, [f"FIX: Output is not valid JSON ({e})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("job_name", "target", "sources", "total_gb"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if isinstance(obj.get("sources"), list):
        for s in obj["sources"]:
            if not isinstance(s, dict) or s.get("status") not in STATUSES:
                fixes.append("FIX: Each source status must be success, partial or failed.")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj.get("job_name")) is not str or obj["job_name"] != exp["job_name"]:
        errors.append("FAIL: job_name mismatch.")
    if type(obj.get("target")) is not str or obj["target"] != exp["target"]:
        errors.append("FAIL: target mismatch.")
    if type(obj.get("sources")) is not list or obj["sources"] != exp["sources"]:
        errors.append("FAIL: sources mismatch.")
    tot = obj.get("total_gb")
    if type(tot) not in (int, float) or abs(float(tot) - float(exp["total_gb"])) > 0.005:
        errors.append("FAIL: total_gb mismatch.")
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
