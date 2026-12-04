#!/usr/bin/env python3
"""Two-layer checker for s1346 (locate tower sites)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ZONES = ("northeast", "northwest", "southeast", "southwest")
ACTIONS = ("dispatch", "hold_inactive", "no_order")


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, ["FIX: Output is empty. Reply with the JSON object."]
    if s.startswith("```"):
        return None, ["FIX: Do not wrap the output in ``` fences. Reply with the bare JSON object."]
    try:
        return json.loads(s), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Reply with exactly one JSON object and no other words."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with keys sites and unlocated_orders."]
    if set(obj.keys()) != {"sites", "unlocated_orders"}:
        return ["FIX: Top-level keys must be exactly sites and unlocated_orders."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    sites = obj["sites"]
    if not isinstance(sites, list) or not sites:
        return ["FIX: sites must be a non-empty list with one entry per site row in the export."]
    for i, e in enumerate(sites):
        tag = "sites[%d]" % i
        if not isinstance(e, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(e.keys()) != {"site_id", "order_line", "zone", "action"}:
            fixes.append("FIX: %s keys must be exactly site_id, order_line, zone, action." % tag)
            continue
        if not isinstance(e["site_id"], str) or e["site_id"] not in text:
            fixes.append("FIX: %s site_id must be copied exactly from the site export table." % tag)
        if not _is_int(e["order_line"]) or e["order_line"] < 0:
            fixes.append("FIX: %s order_line must be a whole number 0 or more (not text)." % tag)
        if e["zone"] not in ZONES:
            fixes.append("FIX: %s zone must be one of northeast, northwest, southeast, southwest." % tag)
        if e["action"] not in ACTIONS:
            fixes.append("FIX: %s action must be one of dispatch, hold_inactive, no_order." % tag)
        if _is_int(e["order_line"]) and e["action"] in ACTIONS:
            if e["order_line"] == 0 and e["action"] != "no_order":
                fixes.append("FIX: %s has order_line 0 so action must be no_order." % tag)
            if e["order_line"] > 0 and e["action"] == "no_order":
                fixes.append("FIX: %s has a matching order so action must be dispatch or hold_inactive." % tag)
    u = obj["unlocated_orders"]
    if not _is_int(u) or u < 0:
        fixes.append("FIX: unlocated_orders must be a whole number 0 or more (not text).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if set(obj.keys()) != set(exp.keys()):
        return ["FAIL: top-level keys differ from expected."]
    if len(obj["sites"]) != len(exp["sites"]):
        errors.append("FAIL: expected %d site entries, got %d." % (len(exp["sites"]), len(obj["sites"])))
        return errors
    for i, (g, x) in enumerate(zip(obj["sites"], exp["sites"])):
        if set(g.keys()) != set(x.keys()):
            errors.append("FAIL: sites[%d] keys differ." % i)
            continue
        if not isinstance(g["site_id"], str) or g["site_id"] != x["site_id"]:
            errors.append("FAIL: sites[%d].site_id is wrong." % i)
        if not _is_int(g["order_line"]) or int(g["order_line"]) != x["order_line"]:
            errors.append("FAIL: sites[%d].order_line is wrong." % i)
        if not isinstance(g["zone"], str) or g["zone"] != x["zone"]:
            errors.append("FAIL: sites[%d].zone is wrong." % i)
        if not isinstance(g["action"], str) or g["action"] != x["action"]:
            errors.append("FAIL: sites[%d].action is wrong." % i)
    if not _is_int(obj["unlocated_orders"]) or int(obj["unlocated_orders"]) != exp["unlocated_orders"]:
        errors.append("FAIL: unlocated_orders is wrong.")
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
