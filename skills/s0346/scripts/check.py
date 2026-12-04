#!/usr/bin/env python3
"""Two-layer checker for s0346 (network documentation update JSON)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NL = chr(10)
TOP_KEYS = ["change_ref", "document_title", "project_type", "doc_action", "new_revision", "sections_to_revise", "entries"]
ENTRY_KEYS = ["hostname", "device_type", "mgmt_ip", "uplink_port", "vlan", "entry_action", "changed_fields", "doc_label"]
PROJECT = ["new_installation", "change_to_existing"]
DOC_ACTION = ["create_new", "update_existing"]
SECTIONS = ["device_inventory", "ip_address_plan", "vlan_table", "port_map"]
DEVICE = ["switch", "router", "firewall", "access_point"]
ENTRY_ACTION = ["add_entry", "update_entry", "keep_entry", "retire_entry"]
CHANGED = ["mgmt_ip", "uplink_port", "vlan"]
LABEL = ["as_built", "planned_unverified", "retired"]


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            s = NL.join(lines[1:-1]).strip()
    return json.loads(s)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with exactly one JSON object and nothing else."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in TOP_KEYS if k not in obj]
    extra = [k for k in obj if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing or extra:
        return fixes
    text = _text(case_input)
    for k in ("change_ref", "document_title"):
        if not isinstance(obj[k], str):
            fixes.append("FIX: " + k + " must be a string.")
        elif obj[k] not in text:
            fixes.append("FIX: " + k + " must be copied exactly from the input.")
    if obj["project_type"] not in PROJECT or not isinstance(obj["project_type"], str):
        fixes.append("FIX: project_type must be new_installation or change_to_existing.")
    if obj["doc_action"] not in DOC_ACTION or not isinstance(obj["doc_action"], str):
        fixes.append("FIX: doc_action must be create_new or update_existing.")
    if not _is_int(obj["new_revision"]) or obj["new_revision"] < 1:
        fixes.append("FIX: new_revision must be a whole number >= 1 (existing revision + 1).")
    secs = obj["sections_to_revise"]
    if not isinstance(secs, list) or any(not isinstance(s, str) or s not in SECTIONS for s in secs):
        fixes.append("FIX: sections_to_revise must be a list of device_inventory, ip_address_plan, vlan_table, port_map.")
    else:
        order = [s for s in SECTIONS if s in secs]
        if order != secs:
            fixes.append("FIX: sections_to_revise must be in the order device_inventory, ip_address_plan, vlan_table, port_map, no repeats.")
        if obj["doc_action"] == "create_new" and secs != SECTIONS:
            fixes.append("FIX: create_new needs all four sections in sections_to_revise.")
        if obj["doc_action"] == "update_existing" and obj["new_revision"] == 1 if _is_int(obj["new_revision"]) else False:
            fixes.append("FIX: update_existing means a revision already exists, so new_revision must be 2 or more.")
    ents = obj["entries"]
    if not isinstance(ents, list) or not ents:
        fixes.append("FIX: entries must be a non-empty list, one record per device.")
        return fixes
    for i, e in enumerate(ents):
        tag = "entries[" + str(i) + "]"
        if not isinstance(e, dict):
            fixes.append("FIX: " + tag + " must be an object.")
            continue
        miss = [k for k in ENTRY_KEYS if k not in e]
        ext = [k for k in e if k not in ENTRY_KEYS]
        if miss or ext:
            fixes.append("FIX: " + tag + " has missing keys " + str(miss) + " or unknown keys " + str(ext) + ".")
            continue
        for k in ("hostname", "mgmt_ip", "uplink_port"):
            if not isinstance(e[k], str):
                fixes.append("FIX: " + tag + "." + k + " must be a string.")
            elif e[k] not in text:
                fixes.append("FIX: " + tag + "." + k + " must be copied exactly from the field sheet.")
        if not isinstance(e["device_type"], str) or e["device_type"] not in DEVICE:
            fixes.append("FIX: " + tag + ".device_type must be switch, router, firewall or access_point.")
        if not _is_int(e["vlan"]) or not (1 <= e["vlan"] <= 4094):
            fixes.append("FIX: " + tag + ".vlan must be a whole number 1-4094, not a string.")
        if not isinstance(e["entry_action"], str) or e["entry_action"] not in ENTRY_ACTION:
            fixes.append("FIX: " + tag + ".entry_action must be add_entry, update_entry, keep_entry or retire_entry.")
        if not isinstance(e["doc_label"], str) or e["doc_label"] not in LABEL:
            fixes.append("FIX: " + tag + ".doc_label must be as_built, planned_unverified or retired.")
        cf = e["changed_fields"]
        if not isinstance(cf, list) or any(not isinstance(c, str) or c not in CHANGED for c in cf):
            fixes.append("FIX: " + tag + ".changed_fields must be a list of mgmt_ip, uplink_port, vlan.")
            continue
        if [c for c in CHANGED if c in cf] != cf:
            fixes.append("FIX: " + tag + ".changed_fields must be in the order mgmt_ip, uplink_port, vlan, no repeats.")
        if e["entry_action"] == "update_entry" and not cf:
            fixes.append("FIX: " + tag + " is update_entry so changed_fields must list what differs.")
        if e["entry_action"] in ("add_entry", "keep_entry", "retire_entry") and cf:
            fixes.append("FIX: " + tag + ".changed_fields must be [] unless entry_action is update_entry.")
        if e["entry_action"] == "retire_entry" and e["doc_label"] != "retired":
            fixes.append("FIX: " + tag + " is retire_entry so doc_label must be retired.")
        if e["doc_label"] == "retired" and e["entry_action"] != "retire_entry":
            fixes.append("FIX: " + tag + ".doc_label retired is only for retire_entry.")
    return fixes


def _diff(path: str, got: Any, exp: Any, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: " + path + " should be an object.")
            return
        for k in exp:
            if k not in got:
                out.append("FAIL: " + path + "." + k + " is missing.")
            else:
                _diff(path + "." + k, got[k], exp[k], out)
        for k in got:
            if k not in exp:
                out.append("FAIL: " + path + "." + k + " is not allowed.")
    elif isinstance(exp, list):
        if not isinstance(got, list):
            out.append("FAIL: " + path + " should be a list.")
            return
        if len(got) != len(exp):
            out.append("FAIL: " + path + " has " + str(len(got)) + " items, expected " + str(len(exp)) + ".")
            return
        for i, (g, x) in enumerate(zip(got, exp)):
            _diff(path + "[" + str(i) + "]", g, x, out)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            out.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append("FAIL: " + path + " is wrong (expected a whole number).")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: " + path + " is wrong.")
    else:
        if got != exp:
            out.append("FAIL: " + path + " is wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    obj = _parse(output)
    out: list[str] = []
    _diff("answer", obj, expected, out)
    return out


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
