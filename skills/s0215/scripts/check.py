#!/usr/bin/env python3
"""Two-layer checker for s0215 license fee collection."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 0.005


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception:
        return None, ["FIX: Output must be a single valid JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if set(obj.keys()) != {"schedule_name", "applications", "total_to_collect"}:
        fixes.append("FIX: Use exactly the keys schedule_name, applications, total_to_collect.")
    apps = obj.get("applications")
    if not isinstance(apps, list):
        fixes.append("FIX: applications must be a list.")
    else:
        for item in apps:
            if not isinstance(item, dict) or set(item.keys()) != {"applicant", "fee"}:
                fixes.append("FIX: Each application must have exactly the keys applicant and fee.")
                break
    if not isinstance(obj.get("total_to_collect"), (int, float)) or isinstance(obj.get("total_to_collect"), bool):
        fixes.append("FIX: total_to_collect must be a number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if not isinstance(obj.get("schedule_name"), str) or obj["schedule_name"] != exp["schedule_name"]:
        errors.append("FAIL: schedule_name differs from expected.")
    got_apps = obj.get("applications", [])
    exp_apps = exp["applications"]
    if not isinstance(got_apps, list) or len(got_apps) != len(exp_apps):
        errors.append("FAIL: applications count differs from expected.")
    else:
        for g, e in zip(got_apps, exp_apps):
            if not isinstance(g.get("applicant"), str) or g["applicant"] != e["applicant"]:
                errors.append("FAIL: applicant differs from expected.")
            gf = g.get("fee")
            if not isinstance(gf, (int, float)) or isinstance(gf, bool) or abs(gf - e["fee"]) > TOL:
                errors.append("FAIL: fee differs from expected.")
    tot = obj.get("total_to_collect")
    if not isinstance(tot, (int, float)) or isinstance(tot, bool) or abs(tot - exp["total_to_collect"]) > TOL:
        errors.append("FAIL: total_to_collect differs from expected.")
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
