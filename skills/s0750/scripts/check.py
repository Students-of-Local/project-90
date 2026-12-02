#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc}). Return only the JSON object."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj.keys()) != {"corrections"}:
        fixes.append("FIX: Top-level object must have exactly the key \"corrections\".")
        return fixes
    if not isinstance(obj["corrections"], list):
        fixes.append("FIX: \"corrections\" must be an array.")
        return fixes
    for i, item in enumerate(obj["corrections"]):
        if not isinstance(item, dict) or set(item.keys()) != {"line_no", "misspelled", "correct"}:
            fixes.append(f"FIX: Entry {i} must have exactly line_no, misspelled, correct.")
            continue
        if type(item["line_no"]) is not int or item["line_no"] < 1:
            fixes.append(f"FIX: Entry {i} line_no must be a positive integer.")
        if type(item["misspelled"]) is not str or type(item["correct"]) is not str:
            fixes.append(f"FIX: Entry {i} misspelled and correct must be strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    got = obj["corrections"]
    want = exp["corrections"]
    if len(got) != len(want):
        return [f"FAIL: expected {len(want)} corrections, got {len(got)}."]
    for i, (g, w) in enumerate(zip(got, want)):
        for k in ("line_no", "misspelled", "correct"):
            if type(g[k]) is not type(w[k]) or g[k] != w[k]:
                return [f"FAIL: entry {i} field {k} mismatch."]
    return []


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
