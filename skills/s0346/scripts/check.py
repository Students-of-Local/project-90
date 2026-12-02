#!/usr/bin/env python3
"""Two-layer checker for s0346 (network change documentation record).

Runtime: sees input + answer. Grade: runtime + exact comparison with case["expected"]
(type-strict, every field, strings compared exactly).
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "change_type", "doc_action", "device_name", "device_type", "site",
    "ip_address", "vlan_id", "port_count", "users_affected", "change_date", "approval",
]
STR_KEYS = ["device_name", "site", "ip_address"]
INT_KEYS = ["vlan_id", "port_count", "users_affected"]
ENUMS = {
    "change_type": ["new_installation", "configuration_change", "hardware_replacement"],
    "doc_action": ["create", "update"],
    "device_type": ["router", "switch", "firewall", "access_point"],
    "approval": ["team_lead_approval", "manager_approval"],
}


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _parse(output: Any):
    if not isinstance(output, str):
        return False, None
    s = output.strip()
    if s.startswith("```"):
        lines = s.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = chr(10).join(lines).strip()
    try:
        return True, json.loads(s)
    except Exception:
        return False, None


def _valid_date(v: str) -> bool:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", v):
        return False
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        return False
    return True


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    ok, obj = _parse(output)
    if not ok:
        return ["FIX: Output is not valid JSON. Reply with only one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object with 11 keys."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    for k in STR_KEYS + ["change_date"] + list(ENUMS):
        if type(obj[k]) is not str:
            fixes.append(f"FIX: '{k}' must be a JSON string in quotes.")
    for k in INT_KEYS:
        if type(obj[k]) is not int:
            fixes.append(f"FIX: '{k}' must be a whole JSON number without quotes.")
    if fixes:
        return fixes
    for k, allowed in ENUMS.items():
        if obj[k] not in allowed:
            fixes.append(f"FIX: '{k}' must be one of {', '.join(allowed)}.")
    if not _valid_date(obj["change_date"]):
        fixes.append("FIX: 'change_date' must be a real date written YYYY-MM-DD.")
    if obj["vlan_id"] < 1 or obj["vlan_id"] > 4094:
        fixes.append("FIX: 'vlan_id' must be between 1 and 4094.")
    if obj["port_count"] < 1:
        fixes.append("FIX: 'port_count' must be at least 1.")
    if obj["users_affected"] < 0:
        fixes.append("FIX: 'users_affected' must not be negative.")
    if fixes:
        return fixes
    want_action = "create" if obj["change_type"] == "new_installation" else "update"
    if obj["doc_action"] != want_action:
        fixes.append(f"FIX: doc_action must be '{want_action}' when change_type is '{obj['change_type']}'.")
    want_appr = "manager_approval" if obj["users_affected"] >= 50 else "team_lead_approval"
    if obj["approval"] != want_appr:
        fixes.append(f"FIX: approval must be '{want_appr}' when users_affected is {obj['users_affected']}.")
    text = _text(case_input)
    for k in STR_KEYS + ["change_date"]:
        if obj[k] not in text:
            fixes.append(f"FIX: '{k}' value '{obj[k]}' is not written in the ticket; copy it exactly.")
    tokens = set(re.findall("[0-9]+", text.replace(",", "")))
    for k in INT_KEYS:
        if str(obj[k]) not in tokens:
            fixes.append(f"FIX: '{k}' value {obj[k]} does not appear in the ticket; re-read it.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    _, obj = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    if not isinstance(exp, dict):
        return ["FAIL: expected answer is not an object."]
    for k in obj:
        if k not in exp:
            errors.append(f"FAIL: unexpected key '{k}'.")
    for k, v in exp.items():
        if k not in obj:
            errors.append(f"FAIL: missing key '{k}'.")
        elif not _same(obj[k], v):
            errors.append(f"FAIL: '{k}' is {obj[k]!r}, expected {v!r}.")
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
