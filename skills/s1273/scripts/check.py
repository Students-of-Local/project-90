#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "employer", "quarter", "federal_withholding", "fica_employee", "fica_employer",
    "total_federal_deposit", "futa_liability", "state_unemployment_liability",
    "state_return_status", "federal_return_status", "federal_due_date", "state_due_date",
]
NUMERIC = {
    "federal_withholding", "fica_employee", "fica_employer", "total_federal_deposit",
    "futa_liability", "state_unemployment_liability",
}
STATUS = {"filed on time", "due soon", "late"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object with no fences or prose."]
    missing = [k for k in KEYS if k not in data]
    extra = [k for k in data if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove extra keys: " + ", ".join(extra))
    for k in NUMERIC:
        v = data.get(k)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
            fixes.append(f"FIX: {k} must be a plain number.")
    for k in ("state_return_status", "federal_return_status"):
        if data.get(k) not in STATUS:
            fixes.append(f"FIX: {k} must be one of filed on time, due soon, late.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 0.005
    return type(a) is type(b) and a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    expected = case["expected"]
    for k in KEYS:
        if not _same(data.get(k), expected.get(k)):
            errors.append(f"FAIL: {k} expected {expected.get(k)!r} got {data.get(k)!r}")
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
