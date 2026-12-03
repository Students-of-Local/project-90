#!/usr/bin/env python3
"""Two-layer checker for s0648 (reading-list bibliography).

Layer 1 (runtime): sees only the input and the answer; prints FIX: lines.
Layer 2 (grade): runtime plus strict comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DECISIONS = ["include", "not_scholarly", "wrong_topic", "too_old", "too_long", "duplicate"]
TOP_KEYS = {"items", "included_count", "total_pages"}
ITEM_KEYS = {"item", "author_surname", "decision", "rank"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Write one JSON object."
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    try:
        obj = json.loads(text)
    except Exception:
        return None, "FIX: Output is not valid JSON. Write only one JSON object, with no extra words."
    if not isinstance(obj, dict):
        return None, "FIX: Output must be a JSON object with items, included_count and total_pages."
    return obj, None


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing top-level keys: " + ", ".join(missing) + ".")
        if extra:
            fixes.append("FIX: Remove unknown top-level keys: " + ", ".join(extra) + ".")
        return fixes
    items = obj["items"]
    if not isinstance(items, list) or not items:
        return ["FIX: items must be a non-empty list with one entry per catalog source."]
    src = _text(case_input)
    n_inc = 0
    ranks = []
    for idx, e in enumerate(items):
        tag = "items[%d]" % idx
        if not isinstance(e, dict) or set(e.keys()) != ITEM_KEYS:
            fixes.append("FIX: " + tag + " must have exactly the keys item, author_surname, decision, rank.")
            continue
        if not _is_int(e["item"]) or int(e["item"]) != idx + 1:
            fixes.append("FIX: " + tag + " item must be " + str(idx + 1) + " (catalog position, in order).")
        s = e["author_surname"]
        if not isinstance(s, str) or not s.strip():
            fixes.append("FIX: " + tag + " author_surname must be the surname as text.")
        elif s not in src:
            fixes.append("FIX: " + tag + " author_surname '" + s + "' is not written that way in the input; copy it exactly.")
        d = e["decision"]
        if not isinstance(d, str) or d not in DECISIONS:
            fixes.append("FIX: " + tag + " decision must be one of " + ", ".join(DECISIONS) + ".")
            continue
        r = e["rank"]
        if not _is_int(r) or int(r) < 0:
            fixes.append("FIX: " + tag + " rank must be a whole number, 0 or more.")
            continue
        r = int(r)
        if d == "include":
            n_inc += 1
            if r < 1:
                fixes.append("FIX: " + tag + " is included so its rank must be 1 or more.")
            ranks.append(r)
        elif r != 0:
            fixes.append("FIX: " + tag + " is excluded so its rank must be 0.")
    if not fixes:
        if sorted(ranks) != list(range(1, n_inc + 1)):
            fixes.append("FIX: Ranks of included items must be 1 to " + str(n_inc) + " with no repeats or gaps.")
        ic = obj["included_count"]
        if not _is_int(ic) or int(ic) != n_inc:
            fixes.append("FIX: included_count must equal the number of items with decision include (" + str(n_inc) + ").")
        tp = obj["total_pages"]
        if not _is_int(tp) or int(tp) < 0:
            fixes.append("FIX: total_pages must be a whole number, 0 or more.")
        elif n_inc == 0 and int(tp) != 0:
            fixes.append("FIX: No item is included, so total_pages must be 0.")
    return fixes


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: " + path + " expected " + json.dumps(exp) + ".")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: " + path + " expected " + json.dumps(exp) + ", got " + json.dumps(got) + ".")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: " + path + " expected " + json.dumps(exp) + ", got " + json.dumps(got) + ".")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: " + path + " expected " + json.dumps(exp) + ", got " + json.dumps(got) + ".")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: " + path + " must be a list of length " + str(len(exp)) + ".")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _compare(a, b, path + "[" + str(i) + "]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: " + path + " has the wrong keys.")
            return
        for k in exp:
            _compare(exp[k], got[k], path + "." + k, errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: " + path + " expected null.")
    else:
        if got != exp:
            errs.append("FAIL: " + path + " differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    errs: list[str] = []
    _compare(expected, obj, "answer", errs)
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
