#!/usr/bin/env python3
"""Two-layer checker for s0317 (QA test specification handoff)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TEST_TYPES = ["performance_test", "network_test", "data_integrity_test", "localization_test", "functional_test", "compatibility_test"]
PRIORITIES = ["P1", "P2", "P3", "P4"]
COMPARATORS = ["at_most", "at_least", "exactly"]
SCOPES = ["all_platforms", "primary_only"]
EXECUTIONS = ["automated", "manual"]
STATUSES = ["ready_to_test", "blocked_draft"]
CASES = {"P1": 5, "P2": 3, "P3": 2, "P4": 1}

TOP_KEYS = ["feature_name", "build_version", "requirements", "total_test_runs", "blocked_count"]
ENTRY_KEYS = ["req_id", "test_type", "priority", "comparator", "unit", "pass_value", "fail_value", "platform_scope", "test_cases", "test_runs", "execution", "status"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse(output: Any) -> Any:
    if not isinstance(output, str):
        return None
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except ValueError:
        return None


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be exactly one JSON object with no extra words."]
    if sorted(data.keys()) != sorted(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + "."]
    text = _input_text(case_input)
    for key in ("feature_name", "build_version"):
        v = data[key]
        if not isinstance(v, str):
            fixes.append("FIX: %s must be a string." % key)
        elif v not in text:
            fixes.append("FIX: %s must be copied exactly from the spec header." % key)
    for key in ("total_test_runs", "blocked_count"):
        if not _is_int(data[key]):
            fixes.append("FIX: %s must be a whole number." % key)
    reqs = data["requirements"]
    if not isinstance(reqs, list) or not reqs:
        fixes.append("FIX: requirements must be a non-empty list, one entry per requirement row.")
        return fixes
    total = 0
    blocked = 0
    for i, e in enumerate(reqs):
        tag = "requirements[%d]" % i
        if not isinstance(e, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if sorted(e.keys()) != sorted(ENTRY_KEYS):
            fixes.append("FIX: %s keys must be exactly: %s." % (tag, ", ".join(ENTRY_KEYS)))
            continue
        ok = True
        for k, allowed in (("test_type", TEST_TYPES), ("priority", PRIORITIES), ("comparator", COMPARATORS), ("platform_scope", SCOPES), ("execution", EXECUTIONS), ("status", STATUSES)):
            if e[k] not in allowed or not isinstance(e[k], str):
                fixes.append("FIX: %s.%s must be one of %s." % (tag, k, ", ".join(allowed)))
                ok = False
        for k in ("req_id", "unit"):
            if not isinstance(e[k], str) or not e[k]:
                fixes.append("FIX: %s.%s must be a string copied from the spec." % (tag, k))
                ok = False
            elif e[k] not in text:
                fixes.append("FIX: %s.%s must be copied exactly from the spec." % (tag, k))
        for k in ("pass_value", "fail_value", "test_cases", "test_runs"):
            if not _is_int(e[k]):
                fixes.append("FIX: %s.%s must be a whole number (digits only, no commas)." % (tag, k))
                ok = False
        if not ok:
            continue
        pv, fv = int(e["pass_value"]), int(e["fail_value"])
        if e["comparator"] == "at_least" and fv != pv - 1:
            fixes.append("FIX: %s fail_value must be pass_value - 1 for at_least." % tag)
        if e["comparator"] != "at_least" and fv != pv + 1:
            fixes.append("FIX: %s fail_value must be pass_value + 1 for at_most and exactly." % tag)
        cases, runs = int(e["test_cases"]), int(e["test_runs"])
        if e["status"] == "blocked_draft":
            blocked += 1
            if cases != 0 or runs != 0:
                fixes.append("FIX: %s is blocked_draft so test_cases and test_runs must be 0." % tag)
        else:
            if cases != CASES[e["priority"]]:
                fixes.append("FIX: %s test_cases must be %d for priority %s." % (tag, CASES[e["priority"]], e["priority"]))
            if e["platform_scope"] == "primary_only" and runs != cases:
                fixes.append("FIX: %s primary_only means test_runs equals test_cases." % tag)
            if e["platform_scope"] == "all_platforms" and cases and runs % cases != 0:
                fixes.append("FIX: %s test_runs must be test_cases times the number of platforms." % tag)
        if e["test_type"] in ("performance_test", "data_integrity_test"):
            if e["execution"] != "automated":
                fixes.append("FIX: %s execution must be automated for %s." % (tag, e["test_type"]))
        elif e["execution"] != "manual":
            fixes.append("FIX: %s execution must be manual for %s." % (tag, e["test_type"]))
        total += runs
    if _is_int(data["total_test_runs"]) and int(data["total_test_runs"]) != total:
        fixes.append("FIX: total_test_runs must equal the sum of test_runs (%d)." % total)
    if _is_int(data["blocked_count"]) and int(data["blocked_count"]) != blocked:
        fixes.append("FIX: blocked_count must equal the number of blocked_draft rows (%d)." % blocked)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if sorted(exp.keys()) != sorted(got.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif exp != got:
        errs.append("FAIL: %s expected %r." % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    data = _parse(output)
    if data is None:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    _cmp(expected, data, "$", errors)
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
