#!/usr/bin/env python3
"""Two-layer checker for the s0635 bibliography skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ["include_required", "include_supplementary", "exclude_duplicate",
             "exclude_not_specialized", "exclude_off_topic", "exclude_too_old",
             "exclude_unavailable"]
UNITS = ["unit_1", "unit_2", "none"]
TOP_KEYS = {"entries", "included_count", "required_pages"}
ENTRY_KEYS = {"author", "title", "year", "decision", "unit", "position"}


def _norm(t: str) -> str:
    return "".join(ch for ch in t.lower() if ch.isalnum())


def _isint(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str) -> Any:
    s = output.strip()
    if s.startswith("```") and s.endswith("```") and len(s) > 6:
        s = s[3:-3].strip()
        if s.startswith("json"):
            s = s[4:].strip()
    try:
        return json.loads(s)
    except ValueError:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with the JSON object only."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Reply must be one JSON object, with no text before or after it."]
    if set(obj.keys()) != TOP_KEYS:
        return ["FIX: Top-level keys must be exactly entries, included_count, required_pages."]
    entries = obj["entries"]
    if not isinstance(entries, list) or not entries:
        return ["FIX: entries must be a non-empty list with one object per source."]
    if not _isint(obj["included_count"]) or obj["included_count"] < 0:
        fixes.append("FIX: included_count must be a whole number.")
    if not _isint(obj["required_pages"]) or obj["required_pages"] < 0:
        fixes.append("FIX: required_pages must be a whole number.")
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    seen = set()
    included = []
    for i, e in enumerate(entries):
        tag = "entries[%d]" % i
        if not isinstance(e, dict) or set(e.keys()) != ENTRY_KEYS:
            fixes.append("FIX: %s must have exactly author, title, year, decision, unit, position." % tag)
            continue
        ok = True
        if not isinstance(e["author"], str) or not isinstance(e["title"], str):
            fixes.append("FIX: %s author and title must be text." % tag)
            continue
        if e["author"] not in text:
            fixes.append("FIX: %s author is not copied exactly from the input." % tag)
        if e["title"] not in text:
            fixes.append("FIX: %s title is not copied exactly from the input." % tag)
        if not _isint(e["year"]):
            fixes.append("FIX: %s year must be a whole number." % tag)
            ok = False
        if e["decision"] not in DECISIONS:
            fixes.append("FIX: %s decision must be one of %s." % (tag, ", ".join(DECISIONS)))
            ok = False
        if e["unit"] not in UNITS:
            fixes.append("FIX: %s unit must be unit_1, unit_2 or none." % tag)
            ok = False
        if not _isint(e["position"]) or e["position"] < 0:
            fixes.append("FIX: %s position must be a whole number, 0 or more." % tag)
            ok = False
        if not ok:
            continue
        key = _norm(e["title"])
        is_dup = key in seen
        seen.add(key)
        if is_dup and e["decision"] != "exclude_duplicate":
            fixes.append("FIX: %s repeats the title of an earlier source; decision must be exclude_duplicate." % tag)
        if not is_dup and e["decision"] == "exclude_duplicate":
            fixes.append("FIX: %s is not a repeat of an earlier title; it cannot be exclude_duplicate." % tag)
        inc = e["decision"].startswith("include")
        if inc and (e["unit"] == "none" or e["position"] < 1):
            fixes.append("FIX: %s is included, so it needs unit_1 or unit_2 and a position of 1 or more." % tag)
        if not inc and (e["unit"] != "none" or e["position"] != 0):
            fixes.append("FIX: %s is excluded, so unit must be none and position 0." % tag)
        if inc:
            included.append((i, e))
    if fixes:
        return fixes
    n = len(included)
    if obj["included_count"] != n:
        fixes.append("FIX: included_count must equal the number of include decisions (%d)." % n)
    if sorted(e["position"] for _, e in included) != list(range(1, n + 1)):
        fixes.append("FIX: included positions must be exactly 1..%d with no repeats." % n)
        return fixes
    ordered = sorted(included, key=lambda p: p[1]["position"])
    prev = None
    for i, e in ordered:
        k = (0 if e["unit"] == "unit_1" else 1, e["author"].casefold(), e["year"], i)
        if prev is not None and k < prev:
            fixes.append("FIX: positions must go unit_1 first, then unit_2; inside a unit by author A-Z, then year, then export order.")
            break
        prev = k
    return fixes


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s wrong." % path)
    elif isinstance(exp, int):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or \
                (isinstance(got, float) and not got.is_integer()) or got != exp:
            errs.append("FAIL: %s wrong." % path)
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s wrong." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s wrong." % path)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s wrong length or type." % path)
        else:
            for i, (a, b) in enumerate(zip(exp, got)):
                _eq(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s keys wrong." % path)
        else:
            for k in exp:
                _eq(exp[k], got[k], "%s.%s" % (path, k), errs)
    else:
        if exp != got:
            errs.append("FAIL: %s wrong." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj = _parse(output) if isinstance(output, str) else None
    if obj is None:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    _eq(expected, obj, "answer", errors)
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
