#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FIRE = {"default_deny", "default_allow", "none"}
WIN = {"maintenance", "business_hours", "anytime"}
ST = {"installed", "pending", "failed"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("package_name", "package_version", "firewall_policy", "allowed_ports", "install_window", "hosts"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if obj.get("firewall_policy") not in FIRE:
        fixes.append("FIX: firewall_policy must be default_deny, default_allow, or none.")
    if obj.get("install_window") not in WIN:
        fixes.append("FIX: install_window must be maintenance, business_hours, or anytime.")
    if not isinstance(obj.get("allowed_ports"), int) or isinstance(obj.get("allowed_ports"), bool):
        fixes.append("FIX: allowed_ports must be an integer.")
    hosts = obj.get("hosts")
    if not isinstance(hosts, list):
        fixes.append("FIX: hosts must be an array.")
    else:
        for h in hosts:
            if not isinstance(h, dict) or h.get("install_status") not in ST:
                fixes.append("FIX: each host needs install_status installed, pending, or failed.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in exp:
        if k not in obj:
            errors.append(f"FAIL: missing {k}")
            continue
        if k == "allowed_ports":
            if type(obj[k]) is not int or obj[k] != exp[k]:
                errors.append("FAIL: allowed_ports differs")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} differs")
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
