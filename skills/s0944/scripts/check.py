#!/usr/bin/env python3
"""Two-layer checker for s0944 (assign rooms to students).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

STATUSES = ("assigned", "waitlist")
KEYS = {"student", "room", "status"}


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _parse(output: str):
    text = output.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object like {\"assignments\":[...]}."]
    data, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with only one JSON object, no extra words."]
    if not isinstance(data, dict) or set(data.keys()) != {"assignments"}:
        return ["FIX: The JSON object must have exactly one key: \"assignments\"."]
    items = data["assignments"]
    if not isinstance(items, list) or not items:
        return ["FIX: \"assignments\" must be a non-empty list with one entry per student, in roster order."]
    text = _text(case_input)
    fixes: list[str] = []
    for n, it in enumerate(items, 1):
        tag = "Entry %d: " % n
        if not isinstance(it, dict) or set(it.keys()) != KEYS:
            fixes.append("FIX: " + tag + "each entry needs exactly the keys student, room, status.")
            continue
        name, room, status = it["student"], it["room"], it["status"]
        if not isinstance(name, str) or not name:
            fixes.append("FIX: " + tag + "student must be a non-empty string.")
        elif name not in text:
            fixes.append("FIX: " + tag + "student name '" + name + "' is not written exactly like that in the input. Copy it character for character.")
        if not _is_int(room) or room < 0:
            fixes.append("FIX: " + tag + "room must be a whole number (digits only), 0 for waitlist.")
            continue
        if status not in STATUSES:
            fixes.append("FIX: " + tag + "status must be exactly assigned or waitlist.")
            continue
        if status == "waitlist" and room != 0:
            fixes.append("FIX: " + tag + "a waitlist student must have room 0.")
        if status == "assigned":
            if room == 0:
                fixes.append("FIX: " + tag + "an assigned student needs a real room number, not 0.")
            elif not re.search(r"(?<![0-9])%d(?![0-9])" % int(room), text):
                fixes.append("FIX: " + tag + "room %d is not in the room list of the input." % int(room))
    return fixes


def _diff(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 5:
        return
    if isinstance(b, bool):
        if not (isinstance(a, bool) and a == b):
            errs.append("FAIL: %s expected %r" % (path, b))
    elif isinstance(b, int):
        if not _is_int(a) or int(a) != b:
            errs.append("FAIL: %s expected %r" % (path, b))
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append("FAIL: %s expected %r" % (path, b))
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append("FAIL: %s expected %r" % (path, b))
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append("FAIL: %s expected a list of %d entries" % (path, len(b)))
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, "%s[%d]" % (path, i), errs)
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            errs.append("FAIL: %s has wrong keys, expected %s" % (path, sorted(b.keys())))
            return
        for k in b:
            _diff(a[k], b[k], path + "." + k, errs)
    elif a != b:
        errs.append("FAIL: %s expected %r" % (path, b))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data, _ = _parse(output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    diffs: list[str] = []
    _diff(data, expected, "answer", diffs)
    return errors + diffs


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
