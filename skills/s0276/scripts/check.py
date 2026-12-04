#!/usr/bin/env python3
"""Two-layer checker for s0276 (test results -> release readiness JSON)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

KEYS = ["change_id", "test_actions", "passed_count", "failed_count", "unexecuted_count",
        "critical_failures", "major_failures", "pass_rate_percent", "decision"]
INT_KEYS = ["passed_count", "failed_count", "unexecuted_count", "critical_failures", "major_failures"]
ACTIONS = ["accept", "fix_and_retest", "log_and_defer", "unblock_and_run", "execute"]
DECISIONS = ["release", "hold_fix_defects", "hold_finish_testing"]
TOL = 0.005


def _parse(output: str):
    text = (output or "").strip()
    if not text:
        return None, "Output is empty."
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text), None
    except Exception:
        return None, "Output is not a single valid JSON object (no extra text allowed)."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def _rate(passed: int, executed: int) -> float:
    if executed == 0:
        return 0.0
    v = (Decimal(passed) * Decimal(100)) / Decimal(executed)
    return float(v.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return ["FIX: " + err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra))
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["change_id"], str) or obj["change_id"] not in text:
        fixes.append("FIX: change_id must be copied exactly from the report header.")
    for k in INT_KEYS:
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append(f"FIX: {k} must be a whole number >= 0.")
    if not _is_num(obj["pass_rate_percent"]) or not (0 <= obj["pass_rate_percent"] <= 100):
        fixes.append("FIX: pass_rate_percent must be a plain number from 0 to 100 (no % sign).")
    if obj["decision"] not in DECISIONS:
        fixes.append("FIX: decision must be one of " + ", ".join(DECISIONS))
    ta = obj["test_actions"]
    if not isinstance(ta, list) or not ta:
        fixes.append("FIX: test_actions must be a non-empty list, one entry per test row.")
        return fixes
    counts = {a: 0 for a in ACTIONS}
    for i, e in enumerate(ta):
        if not isinstance(e, dict) or set(e.keys()) != {"test_id", "action"}:
            fixes.append(f"FIX: test_actions[{i}] must have exactly test_id and action.")
            continue
        if not isinstance(e["test_id"], str) or e["test_id"] not in text:
            fixes.append(f"FIX: test_actions[{i}].test_id is not an id found in the report.")
        if e["action"] not in ACTIONS:
            fixes.append(f"FIX: test_actions[{i}].action must be one of " + ", ".join(ACTIONS))
        else:
            counts[e["action"]] += 1
    if fixes:
        return fixes
    if not all(_is_int(obj[k]) for k in INT_KEYS) or not _is_num(obj["pass_rate_percent"]):
        return fixes
    if obj["passed_count"] != counts["accept"]:
        fixes.append("FIX: passed_count must equal the number of accept actions.")
    if obj["failed_count"] != counts["fix_and_retest"] + counts["log_and_defer"]:
        fixes.append("FIX: failed_count must equal fix_and_retest + log_and_defer actions.")
    if obj["unexecuted_count"] != counts["unblock_and_run"] + counts["execute"]:
        fixes.append("FIX: unexecuted_count must equal unblock_and_run + execute actions.")
    if obj["critical_failures"] + obj["major_failures"] != counts["fix_and_retest"]:
        fixes.append("FIX: critical_failures + major_failures must equal the number of fix_and_retest actions.")
    want = _rate(int(obj["passed_count"]), int(obj["passed_count"]) + int(obj["failed_count"]))
    if abs(obj["pass_rate_percent"] - want) > TOL:
        fixes.append(f"FIX: pass_rate_percent should be passed/(passed+failed)*100 rounded to 1 decimal = {want}.")
    if obj["critical_failures"] > 0 and obj["decision"] != "hold_fix_defects":
        fixes.append("FIX: any critical failure means decision hold_fix_defects.")
    if obj["unexecuted_count"] > 0 and obj["decision"] == "release":
        fixes.append("FIX: release is not allowed while tests are blocked or not run.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append(f"FAIL: {path} should be an object.")
            return
        if set(exp) != set(got):
            out.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", out)
    elif isinstance(exp, bool):
        if got is not exp:
            out.append(f"FAIL: {path} differs.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, float):
        if not _is_num(got) or abs(got - exp) > TOL:
            out.append(f"FAIL: {path} differs from expected.")
    else:
        if got != exp:
            out.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err or obj is None:
        return errors or ["FAIL: unparseable output."]
    _cmp(case["expected"], obj, "$", errors)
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
