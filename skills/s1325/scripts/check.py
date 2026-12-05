#!/usr/bin/env python3
"""Two-layer checker for s1325 (database verification)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = [
    "verified",
    "serial_mismatch",
    "location_mismatch",
    "both_mismatch",
    "missing_in_field",
    "retired_but_present",
]
TOP_KEYS = {"results", "verified_count", "exception_count", "database_status"}


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object only and nothing else."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with results, verified_count, exception_count, database_status."]
    missing = TOP_KEYS - set(obj)
    extra = set(obj) - TOP_KEYS
    if missing:
        fixes.append("FIX: Missing key(s): " + ", ".join(sorted(missing)) + ".")
    if extra:
        fixes.append("FIX: Remove unknown key(s): " + ", ".join(sorted(extra)) + ".")
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    results = obj["results"]
    if not isinstance(results, list) or not results:
        return ["FIX: results must be a non-empty list with one entry per asset tag."]
    n_ver = 0
    for i, item in enumerate(results):
        if not isinstance(item, dict) or set(item) != {"asset_tag", "decision"}:
            fixes.append(f"FIX: results[{i}] must have exactly the keys asset_tag and decision.")
            continue
        tag, dec = item["asset_tag"], item["decision"]
        if not isinstance(tag, str) or tag not in text:
            fixes.append(f"FIX: results[{i}].asset_tag must be copied exactly from the input.")
        if not isinstance(dec, str) or dec not in DECISIONS:
            fixes.append(f"FIX: results[{i}].decision must be one of: " + ", ".join(DECISIONS) + ".")
        elif dec == "verified":
            n_ver += 1
    if fixes:
        return fixes
    vc, ec, st = obj["verified_count"], obj["exception_count"], obj["database_status"]
    if not _is_int(vc) or not _is_int(ec):
        return ["FIX: verified_count and exception_count must be whole numbers."]
    if int(vc) != n_ver:
        fixes.append(f"FIX: verified_count must be the number of 'verified' decisions ({n_ver}).")
    if int(ec) != len(results) - n_ver:
        fixes.append(f"FIX: exception_count must be the number of non-verified decisions ({len(results) - n_ver}).")
    if st not in ("clean", "needs_correction"):
        fixes.append("FIX: database_status must be clean or needs_correction.")
    elif (st == "clean") != (len(results) - n_ver == 0):
        fixes.append("FIX: database_status is clean only when exception_count is 0.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp) != set(got):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} list length or type differs.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    _cmp(case["expected"], obj, "answer", errors)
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
