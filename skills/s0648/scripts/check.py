#!/usr/bin/env python3
"""Two-layer checker for s0648 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOPICS = ["federalism", "electoral_systems", "civil_society", "international_security"]
DECISIONS = ["include", "off_topic", "too_old", "wrong_type", "not_refereed", "too_long", "duplicate"]
SECTIONS = ["books", "articles", "reports", "none"]
TOP_KEYS = ["course_code", "unit_topic", "items", "included_count", "total_pages"]
ITEM_KEYS = ["title", "decision", "section", "position"]


def _load(output: str) -> Any:
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    return json.loads(s)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        data = _load(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with only one JSON object, no extra words."]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(data.keys()) != set(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + "."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if not isinstance(data["course_code"], str) or data["course_code"] not in text:
        fixes.append("FIX: course_code must be copied exactly from the memo.")
    if data["unit_topic"] not in TOPICS:
        fixes.append("FIX: unit_topic must be one of " + ", ".join(TOPICS) + " (lowercase, underscores).")
    items = data["items"]
    if not isinstance(items, list):
        fixes.append("FIX: items must be a list.")
        return fixes
    kept_positions = []
    for n, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != set(ITEM_KEYS):
            fixes.append(f"FIX: item {n} must have exactly the keys title, decision, section, position.")
            continue
        if not isinstance(it["title"], str) or it["title"] not in text:
            fixes.append(f"FIX: item {n} title must be copied exactly from the catalog.")
        if it["decision"] not in DECISIONS:
            fixes.append(f"FIX: item {n} decision must be one of " + ", ".join(DECISIONS) + ".")
            continue
        if it["section"] not in SECTIONS:
            fixes.append(f"FIX: item {n} section must be one of books, articles, reports, none.")
            continue
        if not _is_int(it["position"]) or it["position"] < 0:
            fixes.append(f"FIX: item {n} position must be a whole number, 0 or more.")
            continue
        if it["decision"] == "include":
            if it["section"] == "none":
                fixes.append(f"FIX: item {n} is include, so its section must be books, articles or reports.")
            if int(it["position"]) < 1:
                fixes.append(f"FIX: item {n} is include, so its position must be 1 or more.")
            kept_positions.append(int(it["position"]))
        else:
            if it["section"] != "none":
                fixes.append(f"FIX: item {n} is not include, so its section must be none.")
            if int(it["position"]) != 0:
                fixes.append(f"FIX: item {n} is not include, so its position must be 0.")
    if sorted(kept_positions) != list(range(1, len(kept_positions) + 1)):
        fixes.append("FIX: positions of include items must be 1, 2, 3, ... with no repeats or gaps.")
    if not _is_int(data["included_count"]) or int(data["included_count"]) != len(kept_positions):
        fixes.append("FIX: included_count must equal the number of items whose decision is include.")
    if not _is_int(data["total_pages"]) or data["total_pages"] < 0:
        fixes.append("FIX: total_pages must be a whole number, the sum of pages of include items.")
    return fixes


def _eq(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if isinstance(b, bool):
        if not isinstance(a, bool) or a != b:
            errs.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, int):
        if not _is_int(a) or int(a) != b:
            errs.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append(f"FAIL: {path} should be {b!r}.")
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            errs.append(f"FAIL: {path} has wrong keys.")
            return
        for k in b:
            _eq(a[k], b[k], f"{path}.{k}", errs)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append(f"FAIL: {path} should be a list of {len(b)} entries.")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _eq(x, y, f"{path}[{i}]", errs)
    else:
        if a != b:
            errs.append(f"FAIL: {path} should be {b!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    try:
        data = _load(output)
    except Exception:
        return ["FAIL: output is not valid JSON."]
    errs: list[str] = []
    _eq(data, expected, "$", errs)
    return errs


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
