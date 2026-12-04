#!/usr/bin/env python3
"""Two-layer checker for s0276 (test a system change, decide go / no-go).

Layer 1 (runtime): sees only the input and the answer; returns FIX: lines.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

OUTCOMES = ("pass", "fail", "deferred")
DECISIONS = ("go", "conditional_go", "no_go")
KEYS = ("change_id", "results", "passed", "failed", "deferred", "decision")


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Reply with JSON only, no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _eq(a: Any, b: Any) -> bool:
    if isinstance(b, bool):
        return a is b
    if isinstance(b, int):
        return _is_int(a) and int(a) == b
    if isinstance(b, float):
        return (not isinstance(a, bool)) and isinstance(a, (int, float)) and abs(a - b) < 1e-9
    if isinstance(b, str):
        return isinstance(a, str) and a == b
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(b, dict):
        return isinstance(a, dict) and set(a) == set(b) and all(_eq(a[k], b[k]) for k in b)
    return a == b


def check_runtime(case_input: Any, output: str) -> list[str]:
    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input)
    obj, err = _parse(output if isinstance(output, str) else "")
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object, not a list or a bare value."]
    fixes: list[str] = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if missing:
        return fixes
    cid = obj["change_id"]
    if not isinstance(cid, str) or cid not in text_in:
        fixes.append("FIX: change_id must be copied exactly from the report header.")
    res = obj["results"]
    outcomes: list[str] = []
    if not isinstance(res, list) or not res:
        fixes.append("FIX: results must be a non-empty list with one entry per test case.")
    else:
        seen = set()
        for i, r in enumerate(res):
            if not isinstance(r, dict) or set(r) != {"case_id", "outcome"}:
                fixes.append(f"FIX: results[{i}] must have exactly the keys case_id and outcome.")
                continue
            c, o = r["case_id"], r["outcome"]
            if not isinstance(c, str) or c not in text_in:
                fixes.append(f"FIX: results[{i}].case_id must be copied exactly from the report.")
            elif c in seen:
                fixes.append(f"FIX: case_id {c} appears twice; list each test case once.")
            else:
                seen.add(c)
            if o not in OUTCOMES or not isinstance(o, str):
                fixes.append(f"FIX: results[{i}].outcome must be one of pass, fail, deferred.")
            else:
                outcomes.append(o)
    for key, word in (("passed", "pass"), ("failed", "fail"), ("deferred", "deferred")):
        v = obj[key]
        if not _is_int(v) or v < 0:
            fixes.append(f"FIX: {key} must be a whole number 0 or more.")
        elif isinstance(res, list) and len(outcomes) == len(res) and int(v) != outcomes.count(word):
            fixes.append(f"FIX: {key} must equal the number of results with outcome {word} ({outcomes.count(word)}).")
    if obj["decision"] not in DECISIONS or not isinstance(obj["decision"], str):
        fixes.append("FIX: decision must be one of go, conditional_go, no_go.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected value is unreadable."]
    out: list[str] = []
    if not isinstance(exp, dict):
        return ["FAIL: expected value is not an object."]
    for k in exp:
        if k not in obj:
            out.append(f"FAIL: missing {k}.")
        elif not _eq(obj[k], exp[k]):
            out.append(f"FAIL: {k} is {json.dumps(obj[k])}, expected {json.dumps(exp[k])}.")
    for k in obj:
        if k not in exp:
            out.append(f"FAIL: unexpected key {k}.")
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
