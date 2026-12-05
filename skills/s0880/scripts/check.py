#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEVERITIES = {"felony", "misdemeanor", "infraction"}
STATUSES = {"pending", "arraigned", "dismissed"}
TOP_KEYS = ["booking_number", "prisoner_name", "date_of_birth", "facility", "charges", "charge_count"]
CHARGE_KEYS = ["statute", "description", "severity", "status"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FAIL: output must not be wrapped in markdown fences."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"FAIL: output is not valid JSON ({exc.msg})."]
    if not isinstance(obj, dict):
        return None, ["FAIL: output must be a JSON object."]
    return obj, []


def _shape_errors(obj: dict) -> list[str]:
    errs: list[str] = []
    if set(obj.keys()) != set(TOP_KEYS):
        errs.append(f"FAIL: top-level keys must be exactly {TOP_KEYS}.")
    for k in ["booking_number", "prisoner_name", "date_of_birth", "facility"]:
        if k in obj and not isinstance(obj[k], str):
            errs.append(f"FAIL: {k} must be a string.")
    if isinstance(obj.get("date_of_birth"), str) and not DATE_RE.match(obj["date_of_birth"]):
        errs.append("FIX: date_of_birth must be YYYY-MM-DD.")
    if "charge_count" in obj and (type(obj["charge_count"]) is not int):
        errs.append("FAIL: charge_count must be an integer.")
    charges = obj.get("charges")
    if not isinstance(charges, list):
        errs.append("FAIL: charges must be an array.")
        return errs
    for i, c in enumerate(charges):
        if not isinstance(c, dict) or set(c.keys()) != set(CHARGE_KEYS):
            errs.append(f"FAIL: charges[{i}] must have exactly keys {CHARGE_KEYS}.")
            continue
        for k in ["statute", "description"]:
            if not isinstance(c[k], str):
                errs.append(f"FAIL: charges[{i}].{k} must be a string.")
        if c["severity"] not in SEVERITIES:
            errs.append(f"FIX: charges[{i}].severity must be felony, misdemeanor, or infraction.")
        if c["status"] not in STATUSES:
            errs.append(f"FIX: charges[{i}].status must be pending, arraigned, or dismissed.")
    if isinstance(obj.get("charge_count"), int) and isinstance(charges, list) and obj["charge_count"] != len(charges):
        errs.append("FIX: charge_count must equal the number of charges.")
    return errs


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FAIL: output is empty."]
    obj, errs = _parse(output)
    if obj is None:
        return errs
    return _shape_errors(obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errs = check_runtime(case["input"], output)
    if errs:
        return errs
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in TOP_KEYS:
        if k not in exp:
            continue
        if k == "charges":
            if len(obj["charges"]) != len(exp["charges"]):
                errs.append("FAIL: charges count differs from expected.")
                continue
            for i, (a, b) in enumerate(zip(obj["charges"], exp["charges"])):
                for ck in CHARGE_KEYS:
                    if type(a.get(ck)) is not type(b[ck]) or a.get(ck) != b[ck]:
                        errs.append(f"FAIL: charges[{i}].{ck} differs from expected.")
        elif type(obj.get(k)) is not type(exp[k]) or obj.get(k) != exp[k]:
            errs.append(f"FAIL: {k} differs from expected.")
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
