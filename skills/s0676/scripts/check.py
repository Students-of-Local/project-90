#!/usr/bin/env python3
"""Two-layer checker for s0676 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("include", "wrong_topic", "general_source", "too_old", "unavailable", "over_budget")
TOP_KEYS = {"items", "included_count", "total_pages"}
ITEM_KEYS = {"title", "decision", "position"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        nl = t.find("\n")
        t = t[nl + 1:] if nl >= 0 else ""
        t = t.strip()
        if t.endswith("```"):
            t = t[:-3]
    t = t.strip()
    if not t:
        return None, "FIX: Output is empty."
    try:
        return json.loads(t), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != TOP_KEYS:
        return ["FIX: Top-level keys must be exactly items, included_count, total_pages."]
    items = obj["items"]
    if not isinstance(items, list) or not items:
        return ["FIX: items must be a non-empty list with one object per catalog entry."]
    doc = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    positions = []
    inc = 0
    for n, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != ITEM_KEYS:
            fixes.append(f"FIX: Item {n} must have exactly title, decision, position.")
            continue
        if not isinstance(it["title"], str) or it["title"] not in doc:
            fixes.append(f"FIX: Item {n} title must be copied exactly from the input.")
        if it["decision"] not in DECISIONS:
            fixes.append(f"FIX: Item {n} decision must be one of {', '.join(DECISIONS)}.")
            continue
        if not _is_int(it["position"]) or it["position"] < 0:
            fixes.append(f"FIX: Item {n} position must be a whole number, 0 or more.")
            continue
        if it["decision"] == "include":
            inc += 1
            positions.append(int(it["position"]))
        elif it["position"] != 0:
            fixes.append(f"FIX: Item {n} is not include, so position must be 0.")
    if not fixes:
        if sorted(positions) != list(range(1, inc + 1)):
            fixes.append("FIX: Positions of included entries must be 1..N with no repeats or gaps.")
        if not _is_int(obj["included_count"]) or obj["included_count"] != inc:
            fixes.append("FIX: included_count must equal the number of include entries.")
        if not _is_int(obj["total_pages"]) or obj["total_pages"] < 0:
            fixes.append("FIX: total_pages must be a whole number, 0 or more.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj, err = _parse(output)
    if err:
        return [err]
    out: list[str] = []
    if set(obj.keys()) != set(exp.keys()):
        return ["FAIL: top-level keys differ from expected."]
    if len(obj["items"]) != len(exp["items"]):
        return ["FAIL: wrong number of items."]
    for n, (a, b) in enumerate(zip(obj["items"], exp["items"]), 1):
        if set(a.keys()) != set(b.keys()):
            out.append(f"FAIL: item {n} keys differ.")
            continue
        if not isinstance(a["title"], str) or a["title"] != b["title"]:
            out.append(f"FAIL: item {n} title differs.")
        if not isinstance(a["decision"], str) or a["decision"] != b["decision"]:
            out.append(f"FAIL: item {n} decision should be {b['decision']}.")
        if not _is_int(a["position"]) or int(a["position"]) != b["position"]:
            out.append(f"FAIL: item {n} position should be {b['position']}.")
    for k in ("included_count", "total_pages"):
        if not _is_int(obj[k]) or int(obj[k]) != exp[k]:
            out.append(f"FAIL: {k} should be {exp[k]}.")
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
