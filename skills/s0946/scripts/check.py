#!/usr/bin/env python3
"""Two-layer checker for s0946 (animal care record).

Layer 1 (runtime): sees only the input text and the answer.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

CATEGORIES = ("health", "diet", "behavior")
STATUS_BY_CAT = {
    "health": ("stable", "gain", "loss"),
    "diet": ("full", "partial", "poor"),
    "behavior": ("on_target", "developing", "off_target"),
}
FLAGGED = ("poor", "gain", "loss", "off_target")
TOP_KEYS = {"animal", "entries", "follow_up_count"}
ENTRY_KEYS = {"date", "category", "status", "follow_up"}


def _parse(output: Any):
    text = output.strip() if isinstance(output, str) else ""
    if not text:
        return None, "Output is empty."
    lines = text.splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip().startswith("```"):
        lines = lines[:-1]
    text = chr(10).join(lines).strip()
    try:
        obj, end = json.JSONDecoder().raw_decode(text)
    except ValueError:
        return None, "Output is not valid JSON."
    if text[end:].strip():
        return None, "There is extra text after the JSON object."
    return obj, ""


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str):
        return False
    parts = s.split("-")
    if len(parts) != 3 or [len(p) for p in parts] != [4, 2, 2]:
        return False
    if not all(p.isdigit() and p.isascii() for p in parts):
        return False
    try:
        datetime.date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return False
    return True


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return ["FIX: " + err + " Reply with one JSON object only, no prose."]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with animal, entries, follow_up_count."]
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)
    fixes: list[str] = []
    missing = sorted(TOP_KEYS - set(obj))
    extra = sorted(set(obj) - TOP_KEYS)
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    animal = obj.get("animal")
    if not isinstance(animal, str) or animal not in src:
        fixes.append("FIX: animal must be the animal's name copied exactly from the log.")
    entries = obj.get("entries")
    yes_count = 0
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: entries must be a non-empty list, one item per dated log entry.")
        entries = []
    for i, e in enumerate(entries, start=1):
        tag = "entries[%d]" % i
        if not isinstance(e, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(e) != ENTRY_KEYS:
            fixes.append("FIX: %s must have exactly date, category, status, follow_up." % tag)
            continue
        d = e["date"]
        if not _valid_date(d):
            fixes.append("FIX: %s date must be a real date written YYYY-MM-DD." % tag)
        elif d not in src:
            fixes.append("FIX: %s date %s is not in the log; copy it exactly." % (tag, d))
        cat = e["category"]
        st = e["status"]
        fu = e["follow_up"]
        if cat not in CATEGORIES:
            fixes.append("FIX: %s category must be health, diet or behavior." % tag)
            continue
        if st not in STATUS_BY_CAT[cat]:
            fixes.append(
                "FIX: %s status for %s must be one of %s." % (tag, cat, ", ".join(STATUS_BY_CAT[cat]))
            )
            continue
        if fu not in ("yes", "no"):
            fixes.append("FIX: %s follow_up must be yes or no." % tag)
            continue
        want = "yes" if st in FLAGGED else "no"
        if fu != want:
            fixes.append("FIX: %s follow_up must be %s when status is %s." % (tag, want, st))
        if fu == "yes":
            yes_count += 1
    cnt = obj.get("follow_up_count")
    if isinstance(cnt, bool) or not isinstance(cnt, int):
        fixes.append("FIX: follow_up_count must be a whole number.")
    elif cnt != yes_count:
        fixes.append("FIX: follow_up_count must equal the number of entries with follow_up yes (%d)." % yes_count)
    return fixes


def _diff(got: Any, exp: Any, path: str) -> list[str]:
    if isinstance(exp, bool):
        if isinstance(got, bool) and got == exp:
            return []
        return ["%s should be %r" % (path, exp)]
    if exp is None:
        return [] if got is None else ["%s should be null" % path]
    if isinstance(exp, str):
        if isinstance(got, str) and got == exp:
            return []
        return ["%s should be the text %r" % (path, exp)]
    if isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            return ["%s should be the number %r" % (path, exp)]
        if isinstance(exp, int) and isinstance(got, float) and not got.is_integer():
            return ["%s should be the whole number %r" % (path, exp)]
        if abs(got - exp) <= 1e-9:
            return []
        return ["%s should be %r" % (path, exp)]
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            return ["%s should be an object" % path]
        out: list[str] = []
        if set(got) != set(exp):
            out.append("%s has wrong keys" % path)
        for k in exp:
            if k in got:
                out.extend(_diff(got[k], exp[k], path + "." + k))
        return out
    if isinstance(exp, list):
        if not isinstance(got, list):
            return ["%s should be a list" % path]
        if len(got) != len(exp):
            return ["%s should have %d items" % (path, len(exp))]
        out = []
        for i, (g, x) in enumerate(zip(got, exp)):
            out.extend(_diff(g, x, "%s[%d]" % (path, i)))
        return out
    return ["%s has an unsupported expected type" % path]


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj, err = _parse(output)
    if err:
        if not errors:
            errors.append("FAIL: " + err)
        return errors
    for d in _diff(obj, expected, "answer"):
        errors.append("FAIL: " + d)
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
