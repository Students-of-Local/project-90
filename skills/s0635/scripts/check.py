#!/usr/bin/env python3
"""Two-layer checker for s0635 (reading-list bibliography)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("include", "exclude_topic", "exclude_format", "exclude_old", "exclude_length")
ENTRY_KEYS = ("author", "title", "year", "decision", "reading_order")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _parse(output: str):
    text = output.strip()
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        text = text[3:-3]
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (%s). Output one JSON object only." % str(exc)[:60]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data.keys()) != {"included_count", "entries"}:
        return ["FIX: Top level must be an object with exactly the keys included_count and entries."]
    if not _is_int(data["included_count"]):
        fixes.append("FIX: included_count must be a whole number.")
    entries = data["entries"]
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: entries must be a non-empty list with one entry per candidate record.")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    ntext = _norm(text)
    kept = []
    for n, e in enumerate(entries, 1):
        if not isinstance(e, dict) or set(e.keys()) != set(ENTRY_KEYS):
            fixes.append("FIX: entry %d must have exactly the keys author, title, year, decision, reading_order." % n)
            continue
        ok = True
        for k in ("author", "title", "decision"):
            if not isinstance(e[k], str):
                fixes.append("FIX: entry %d: %s must be a string." % (n, k))
                ok = False
        for k in ("year", "reading_order"):
            if not _is_int(e[k]):
                fixes.append("FIX: entry %d: %s must be a whole number, not text." % (n, k))
                ok = False
        if not ok:
            continue
        if e["decision"] not in DECISIONS:
            fixes.append("FIX: entry %d: decision must be one of %s." % (n, ", ".join(DECISIONS)))
            continue
        if _norm(e["title"]) not in ntext:
            fixes.append("FIX: entry %d: title '%s' is not copied exactly from the input." % (n, e["title"][:40]))
        if _norm(e["author"]) not in ntext:
            fixes.append("FIX: entry %d: author '%s' is not copied exactly from the input." % (n, e["author"][:40]))
        if str(int(e["year"])) not in ntext:
            fixes.append("FIX: entry %d: year %s does not appear in the input." % (n, e["year"]))
        if e["decision"] == "include":
            if int(e["reading_order"]) < 1:
                fixes.append("FIX: entry %d is include, so reading_order must be 1 or more." % n)
            kept.append((int(e["reading_order"]), int(e["year"])))
        elif int(e["reading_order"]) != 0:
            fixes.append("FIX: entry %d is excluded, so reading_order must be 0." % n)
    if fixes:
        return fixes
    k = len(kept)
    if sorted(o for o, _ in kept) != list(range(1, k + 1)):
        fixes.append("FIX: reading_order of included entries must be exactly 1..%d, each used once." % k)
    else:
        years = [y for _, y in sorted(kept)]
        if years != sorted(years):
            fixes.append("FIX: reading_order must go from the oldest year to the newest year.")
    if _is_int(data["included_count"]) and int(data["included_count"]) != k:
        fixes.append("FIX: included_count must equal the number of include entries (%d)." % k)
    return fixes


def _same(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            out.append("FAIL: %s differs." % path)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            out.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _same(exp[k], got[k], path + "." + k, out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append("FAIL: %s has wrong length." % path)
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _same(a, b, "%s[%d]" % (path, i), out)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: %s expected %r." % (path, exp))
    elif got != exp:
        out.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data, err = _parse(output if isinstance(output, str) else "")
    if err:
        return errors or [err]
    diffs: list[str] = []
    _same(case["expected"], data, "answer", diffs)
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
