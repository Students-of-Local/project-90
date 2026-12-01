#!/usr/bin/env python3
"""Two-layer checker for s0055 (visit scheduling from a protocol).

Layer 1 (runtime): input + answer only. Validates JSON shape, key set, types,
real calendar dates, and that copied strings appear in the input.
Layer 2 (grade): runtime + exact comparison with case["expected"].
Comparison is strict: JSON types must match and strings must be identical.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

TOP_KEYS = ["study_code", "subject_id", "visits"]
VISIT_KEYS = ["name", "date"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty. Reply with the JSON object only."
    if s.startswith("```") and s.endswith("```") and len(s) > 6:
        lines = s.split("\n")
        if len(lines) >= 3:
            s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except ValueError:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object and no other text."


def _valid_date(s: str) -> bool:
    if not DATE_RE.match(s):
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys study_code, subject_id, visits."]
    keys = set(obj.keys())
    for k in TOP_KEYS:
        if k not in keys:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in sorted(keys - set(TOP_KEYS)):
        fixes.append(f"FIX: Remove extra key '{k}'.")
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    low = text.casefold()
    for k in ("study_code", "subject_id"):
        if k in obj:
            if not isinstance(obj[k], str):
                fixes.append(f"FIX: '{k}' must be a string.")
            elif obj[k].casefold() not in low:
                fixes.append(f"FIX: '{k}' value '{obj[k]}' is not in the input; copy it exactly.")
    visits = obj.get("visits")
    if "visits" in obj:
        if not isinstance(visits, list):
            fixes.append("FIX: 'visits' must be a list.")
        elif not visits:
            fixes.append("FIX: 'visits' is empty; list every visit from the input.")
        else:
            for i, v in enumerate(visits):
                p = f"visits[{i}]"
                if not isinstance(v, dict):
                    fixes.append(f"FIX: {p} must be an object with 'name' and 'date'.")
                    continue
                for k in VISIT_KEYS:
                    if k not in v:
                        fixes.append(f"FIX: {p} is missing '{k}'.")
                for k in sorted(set(v.keys()) - set(VISIT_KEYS)):
                    fixes.append(f"FIX: {p} has extra key '{k}'; remove it.")
                nm = v.get("name")
                if "name" in v:
                    if not isinstance(nm, str):
                        fixes.append(f"FIX: {p}.name must be a string.")
                    elif nm.casefold() not in low:
                        fixes.append(f"FIX: {p}.name '{nm}' is not in the input; copy it exactly.")
                d = v.get("date")
                if "date" in v:
                    if not isinstance(d, str):
                        fixes.append(f"FIX: {p}.date must be a string like 2026-03-09.")
                    elif not _valid_date(d):
                        fixes.append(f"FIX: {p}.date '{d}' is not a real date in YYYY-MM-DD form.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _diff(a: Any, b: Any, path: str, out: list[str]) -> None:
    if type(a) is not type(b):
        out.append(f"FAIL: {path or 'answer'} has the wrong type.")
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"FAIL: {path}.{k} missing.")
            elif k not in b:
                out.append(f"FAIL: {path}.{k} unexpected.")
            else:
                _diff(a[k], b[k], f"{path}.{k}" if path else k, out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"FAIL: {path} has {len(a)} items, expected {len(b)}.")
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out)
    elif a != b:
        out.append(f"FAIL: {path} is wrong ({a!r} != expected {b!r}).")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    expected = case["expected"]
    if isinstance(expected, dict) and "visits" not in expected and isinstance(expected.get("answer"), dict):
        expected = expected["answer"]
    if not _same(obj, expected):
        diffs: list[str] = []
        _diff(obj, expected, "", diffs)
        return diffs or ["FAIL: Answer differs from the expected answer."]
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
