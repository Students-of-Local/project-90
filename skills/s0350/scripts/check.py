#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-01$")
STATUSES = {"stable", "watch", "degraded"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output.strip())
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Return only one JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not DATE_RE.match(str(obj.get("report_month", ""))):
        fixes.append("FIX: report_month must be the first day of the month, YYYY-MM-01.")
    for d in obj.get("devices", []) or []:
        if d.get("status") not in STATUSES:
            fixes.append(f"FIX: device status must be one of stable, watch, degraded (got {d.get('status')!r}).")
    return fixes


def _num_eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, perr = _parse(output)
    if perr or obj is None:
        return errors or perr
    exp = case["expected"]
    if obj.get("report_month") != exp["report_month"]:
        errors.append("FAIL: report_month differs.")
    if obj.get("network_name") != exp["network_name"]:
        errors.append("FAIL: network_name differs.")
    if not _num_eq(obj.get("network_availability_percent"), exp["network_availability_percent"]):
        errors.append("FAIL: network_availability_percent differs.")
    if obj.get("total_outage_minutes") != exp["total_outage_minutes"] or isinstance(obj.get("total_outage_minutes"), bool):
        errors.append("FAIL: total_outage_minutes differs.")
    if obj.get("total_incidents") != exp["total_incidents"] or isinstance(obj.get("total_incidents"), bool):
        errors.append("FAIL: total_incidents differs.")
    got_devs = obj.get("devices", [])
    exp_devs = exp["devices"]
    if not isinstance(got_devs, list) or len(got_devs) != len(exp_devs):
        errors.append("FAIL: device list length differs.")
    else:
        for g, e in zip(got_devs, exp_devs):
            if g.get("device_name") != e["device_name"]:
                errors.append("FAIL: device_name differs.")
            if not _num_eq(g.get("availability_percent"), e["availability_percent"]):
                errors.append("FAIL: availability_percent differs.")
            if g.get("status") != e["status"]:
                errors.append("FAIL: device status differs.")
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
