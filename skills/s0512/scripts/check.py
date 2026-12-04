#!/usr/bin/env python3
"""Two-layer checker for s0512 (geographic database acquisition decisions)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = [
    "download_now",
    "request_access",
    "purchase",
    "skip_no_coverage",
    "skip_outdated",
    "skip_not_database",
    "skip_restricted",
    "skip_over_budget",
]


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```") and text.endswith("```") and len(text) >= 6:
        text = text[3:-3].strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output must be exactly one JSON object and nothing else (no fences, no extra text)."


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj.keys()) != {"results"}:
        return ['FIX: The JSON object must have exactly one key: "results".']
    res = obj["results"]
    if not isinstance(res, list) or not res:
        return ['FIX: "results" must be a non-empty list with one entry per catalog dataset.']
    text = _input_text(case_input)
    for i, item in enumerate(res, 1):
        if not isinstance(item, dict) or set(item.keys()) != {"name", "decision"}:
            fixes.append(f'FIX: Entry {i} must have exactly the keys "name" and "decision".')
            continue
        if not isinstance(item["name"], str):
            fixes.append(f"FIX: Entry {i} name must be a string.")
        elif item["name"] not in text:
            fixes.append(f"FIX: Entry {i} name {item['name']!r} is not copied exactly from the catalog.")
        if not isinstance(item["decision"], str) or item["decision"] not in DECISIONS:
            fixes.append(f"FIX: Entry {i} decision must be one of: {', '.join(DECISIONS)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is not valid JSON."]
    exp = expected["results"]
    got = obj["results"]
    if len(got) != len(exp):
        return [f"FAIL: expected {len(exp)} entries, got {len(got)}."]
    out: list[str] = []
    for i, (g, e) in enumerate(zip(got, exp), 1):
        if g["name"] != e["name"]:
            out.append(f"FAIL: entry {i} name {g['name']!r} != {e['name']!r}.")
        if g["decision"] != e["decision"]:
            out.append(f"FAIL: entry {i} ({e['name']}) decision {g['decision']!r} != {e['decision']!r}.")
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
