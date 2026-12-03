#!/usr/bin/env python3
"""Two-layer checker for s1255 (office duties: transcription, proofreading, filing, scheduling)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^\d{2}:\d{2}$")


def _parse(output: str) -> Any:
    text = output.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    for key in ("transcription", "proofreading", "filings", "schedule"):
        if key not in data:
            fixes.append(f"FIX: Missing top-level key `{key}`.")
    for item in data.get("schedule", []) or []:
        if not isinstance(item, dict):
            fixes.append("FIX: Each schedule entry must be an object.")
            continue
        if not DATE_RE.match(str(item.get("date", ""))):
            fixes.append("FIX: Schedule dates must be YYYY-MM-DD.")
        if not TIME_RE.match(str(item.get("time", ""))):
            fixes.append("FIX: Schedule times must be HH:MM 24-hour.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if expected is None:
        return errors
    data = _parse(output)
    if not isinstance(data, dict):
        return errors or ["FAIL: not a JSON object."]
    if data != expected:
        errors.append("FAIL: output does not match expected record.")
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
