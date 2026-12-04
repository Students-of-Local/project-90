#!/usr/bin/env python3
"""Two-layer checker for s0719 (notify supervisors of major equipment repairs).

Layer 1 (runtime): sees only the input and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("notify_urgent", "notify_routine", "no_notice")
ENTRY_KEYS = ("equipment", "supervisor", "decision")


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be text containing one JSON object."
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("```"):
        return None, "FIX: Remove the ``` fences; reply with the raw JSON object only."
    try:
        return json.loads(s), None
    except ValueError:
        return None, "FIX: Output is not valid JSON. Reply with only {\"notices\": [...]}."


def _structure(obj: Any, src: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict) or set(obj.keys()) != {"notices"}:
        return ["FIX: Top level must be an object with exactly one key, \"notices\"."]
    notices = obj["notices"]
    if not isinstance(notices, list) or not notices:
        return ["FIX: \"notices\" must be a non-empty list, one entry per log item."]
    for i, e in enumerate(notices, 1):
        if not isinstance(e, dict) or set(e.keys()) != set(ENTRY_KEYS):
            fixes.append("FIX: Entry %d must have exactly the keys equipment, supervisor, decision." % i)
            continue
        for k in ("equipment", "supervisor"):
            v = e[k]
            if not isinstance(v, str) or not v:
                fixes.append("FIX: Entry %d: %s must be a text string." % (i, k))
            elif v not in src:
                fixes.append("FIX: Entry %d: %s '%s' is not written that way in the input; copy it exactly." % (i, k, v))
        d = e["decision"]
        if not isinstance(d, str) or d not in DECISIONS:
            fixes.append("FIX: Entry %d: decision must be one of notify_urgent, notify_routine, no_notice." % i)
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    return _structure(obj, _text(case_input))


def _diff(a: Any, b: Any, path: str) -> list[str]:
    if isinstance(a, bool) or isinstance(b, bool):
        if not (isinstance(a, bool) and isinstance(b, bool) and a == b):
            return ["FAIL: %s differs." % path]
        return []
    if isinstance(a, dict) or isinstance(b, dict):
        if not (isinstance(a, dict) and isinstance(b, dict)):
            return ["FAIL: %s has the wrong type." % path]
        out: list[str] = []
        if set(a.keys()) != set(b.keys()):
            return ["FAIL: %s has different keys." % path]
        for k in b:
            out += _diff(a[k], b[k], path + "." + k)
        return out
    if isinstance(a, list) or isinstance(b, list):
        if not (isinstance(a, list) and isinstance(b, list)):
            return ["FAIL: %s has the wrong type." % path]
        if len(a) != len(b):
            return ["FAIL: %s has %d entries, expected %d." % (path, len(a), len(b))]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += _diff(x, y, "%s[%d]" % (path, i))
        return out
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) > 1e-9:
            return ["FAIL: %s differs." % path]
        return []
    if type(a) is not type(b):
        return ["FAIL: %s has the wrong type." % path]
    if a != b:
        return ["FAIL: %s is '%s', expected '%s'." % (path, a, b)]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FAIL: expected answer is unreadable."]
    obj, err = _parse(output)
    if err:
        return [err]
    return _diff(obj, expected, "answer")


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
