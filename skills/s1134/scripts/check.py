#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(data.keys()) != {"project", "items"}:
        fixes.append("FIX: Top-level keys must be exactly project and items.")
    if not isinstance(data.get("items"), list):
        fixes.append("FIX: items must be an array.")
    for it in data.get("items", []) if isinstance(data.get("items"), list) else []:
        if not isinstance(it, dict):
            fixes.append("FIX: each item must be an object.")
            continue
        if it.get("revision_needed") not in ("yes", "no"):
            fixes.append("FIX: revision_needed must be yes or no.")
        if it.get("status") not in ("open", "done"):
            fixes.append("FIX: status must be open or done.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if type(data["project"]) is not str or data["project"] != exp["project"]:
        errors.append("FAIL: project mismatch.")
    if type(data["items"]) is not list or len(data["items"]) != len(exp["items"]):
        errors.append("FAIL: items count mismatch.")
        return errors
    for got, want in zip(data["items"], exp["items"]):
        for key in ("item_id", "revision_needed", "status"):
            if type(got.get(key)) is not str or got.get(key) != want[key]:
                errors.append(f"FAIL: {key} mismatch.")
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
