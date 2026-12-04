#!/usr/bin/env python3
"""Two-layer checker for s0346 (network documentation plan)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

TOP = ["change_ref", "site_name", "document_type", "revision_date", "next_review_date",
       "devices", "pages_to_create", "pages_to_update", "diagram_update"]
DEV = ["hostname", "ip_address", "doc_action", "sections"]
DOC_TYPES = ["installation_record", "change_record"]
ACTIONS = ["create_page", "update_page", "mark_decommissioned", "no_action"]
SECTIONS = ["hardware_inventory", "ip_addressing", "vlan_assignment", "topology_diagram",
            "config_backup", "firewall_rules"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _date(s: Any):
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return None
    try:
        return date(int(s[0:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return None


def _next_review(d: date) -> str:
    y = d.year
    m = d.month + 3
    if m > 12:
        m -= 12
        y += 1
    return "%04d-%02d-01" % (y, m)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = json.loads(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with one JSON object only, no ``` fences, no extra words."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in TOP:
        if k not in obj:
            fixes.append("FIX: Missing key '%s'." % k)
    for k in obj:
        if k not in TOP:
            fixes.append("FIX: Remove unknown key '%s'." % k)
    if fixes:
        return fixes
    for k in ("change_ref", "site_name"):
        if not isinstance(obj[k], str) or obj[k] not in text:
            fixes.append("FIX: '%s' must be copied exactly from the input." % k)
    if obj["document_type"] not in DOC_TYPES:
        fixes.append("FIX: document_type must be installation_record or change_record.")
    rd = _date(obj["revision_date"])
    if rd is None:
        fixes.append("FIX: revision_date must be a real date written YYYY-MM-DD.")
    elif obj["revision_date"] not in text:
        fixes.append("FIX: revision_date must be the change date written in the input.")
    nd = _date(obj["next_review_date"])
    if nd is None:
        fixes.append("FIX: next_review_date must be a real date written YYYY-MM-DD.")
    elif rd is not None and obj["next_review_date"] != _next_review(rd):
        fixes.append("FIX: next_review_date must be day 01 of the month 3 months after the change month (expected %s)." % _next_review(rd))
    if obj["diagram_update"] not in ("yes", "no"):
        fixes.append("FIX: diagram_update must be yes or no.")
    for k in ("pages_to_create", "pages_to_update"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: '%s' must be a whole number, 0 or more." % k)
    devs = obj["devices"]
    if not isinstance(devs, list) or not devs:
        fixes.append("FIX: devices must be a non-empty list.")
        return fixes
    create = update = 0
    diagram = False
    names = []
    for i, d in enumerate(devs):
        tag = "devices[%d]" % i
        if not isinstance(d, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        for k in DEV:
            if k not in d:
                fixes.append("FIX: %s is missing '%s'." % (tag, k))
        for k in d:
            if k not in DEV:
                fixes.append("FIX: %s has unknown key '%s'." % (tag, k))
        if any(k not in d for k in DEV):
            continue
        for k in ("hostname", "ip_address"):
            if not isinstance(d[k], str) or d[k] not in text:
                fixes.append("FIX: %s.%s must be copied exactly from the input." % (tag, k))
        names.append(d["hostname"] if isinstance(d["hostname"], str) else "")
        act = d["doc_action"]
        if act not in ACTIONS:
            fixes.append("FIX: %s.doc_action must be one of %s." % (tag, ", ".join(ACTIONS)))
            continue
        secs = d["sections"]
        if not isinstance(secs, list) or any(s not in SECTIONS for s in secs) or len(set(secs)) != len(secs):
            fixes.append("FIX: %s.sections must be a list of distinct allowed section names." % tag)
            continue
        if act == "no_action" and secs:
            fixes.append("FIX: %s has no_action so sections must be []." % tag)
        if act != "no_action" and not secs:
            fixes.append("FIX: %s needs a non-empty sections list." % tag)
        if act == "mark_decommissioned" and not ("hardware_inventory" in secs and "topology_diagram" in secs):
            fixes.append("FIX: %s mark_decommissioned needs hardware_inventory and topology_diagram." % tag)
        if act == "create_page":
            create += 1
        elif act in ("update_page", "mark_decommissioned"):
            update += 1
        if "topology_diagram" in secs:
            diagram = True
    pos = [text.find(n) for n in names]
    if names and all(p >= 0 for p in pos) and pos != sorted(pos):
        fixes.append("FIX: devices must stay in the same order as the input rows.")
    if _is_int(obj["pages_to_create"]) and obj["pages_to_create"] != create:
        fixes.append("FIX: pages_to_create must count create_page devices (%d)." % create)
    if _is_int(obj["pages_to_update"]) and obj["pages_to_update"] != update:
        fixes.append("FIX: pages_to_update must count update_page plus mark_decommissioned devices (%d)." % update)
    if obj["diagram_update"] in ("yes", "no") and obj["diagram_update"] != ("yes" if diagram else "no"):
        fixes.append("FIX: diagram_update is yes only if some device lists topology_diagram.")
    return fixes


def _eq(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, int):
        if not _is_int(act) or act != exp:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, float):
        if isinstance(act, bool) or not isinstance(act, (int, float)) or abs(act - exp) > 1e-9:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append("FAIL: %s differs from the expected value." % path)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append("FAIL: %s differs from the expected list." % path)
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _eq(e, a, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(act, dict) or set(act) != set(exp):
            errs.append("FAIL: %s has different keys." % path)
            return
        for k in exp:
            _eq(exp[k], act[k], "%s.%s" % (path, k), errs)
    else:
        if exp != act:
            errs.append("FAIL: %s differs from the expected value." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    _eq(case["expected"], obj, "answer", errors)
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
