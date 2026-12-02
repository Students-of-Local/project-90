#!/usr/bin/env python3
"""Two-layer checker for s0656 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ["include", "off_topic", "too_old", "not_specialized", "too_long", "duplicate"]
TOP_KEYS = {"course", "entries", "included_count", "total_pages"}
ENTRY_KEYS = {"id", "decision", "position"}


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output must be exactly one valid JSON object, with no extra text."


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing key(s): " + ", ".join(missing) + ".")
        if extra:
            fixes.append("FIX: Remove unknown key(s): " + ", ".join(extra) + ".")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["course"], str):
        fixes.append("FIX: course must be a string.")
    elif obj["course"] not in text:
        fixes.append("FIX: course must be copied exactly from the memo.")
    ents = obj["entries"]
    if not isinstance(ents, list) or not ents:
        fixes.append("FIX: entries must be a non-empty list with one object per catalog row.")
        return fixes
    ids = []
    positions = []
    inc = 0
    for n, e in enumerate(ents):
        if not isinstance(e, dict) or set(e.keys()) != ENTRY_KEYS:
            fixes.append("FIX: entries[%d] must have exactly the keys id, decision, position." % n)
            continue
        if not isinstance(e["id"], str) or e["id"] not in text:
            fixes.append("FIX: entries[%d].id must be an id copied exactly from the catalog." % n)
        else:
            ids.append(e["id"])
        if e["decision"] not in DECISIONS:
            fixes.append("FIX: entries[%d].decision must be one of %s." % (n, ", ".join(DECISIONS)))
            continue
        if not _is_int(e["position"]) or e["position"] < 0:
            fixes.append("FIX: entries[%d].position must be an integer 0 or more (no quotes)." % n)
            continue
        if e["decision"] == "include":
            inc += 1
            if e["position"] < 1:
                fixes.append("FIX: entries[%d] is include so its position must be 1 or more." % n)
            positions.append(e["position"])
        elif e["position"] != 0:
            fixes.append("FIX: entries[%d] is not include so its position must be 0." % n)
    if len(set(ids)) != len(ids):
        fixes.append("FIX: each id may appear only once in entries.")
    if positions and sorted(positions) != list(range(1, len(positions) + 1)):
        fixes.append("FIX: positions of include rows must be exactly 1, 2, 3, ... with no gaps or repeats.")
    if not _is_int(obj["included_count"]):
        fixes.append("FIX: included_count must be an integer.")
    elif obj["included_count"] != inc:
        fixes.append("FIX: included_count must equal the number of include rows (%d)." % inc)
    if not _is_int(obj["total_pages"]) or obj["total_pages"] < 0:
        fixes.append("FIX: total_pages must be an integer 0 or more.")
    return fixes


def _diff(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool) or isinstance(got, bool):
        if not (isinstance(exp, bool) and isinstance(got, bool) and exp == got):
            out.append("FAIL: %s has the wrong value or type." % path)
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: %s must be an object." % path)
            return
        for k in exp:
            if k not in got:
                out.append("FAIL: %s.%s is missing." % (path, k))
            else:
                _diff(exp[k], got[k], path + "." + k, out)
        for k in got:
            if k not in exp:
                out.append("FAIL: %s.%s is not allowed." % (path, k))
        return
    if isinstance(exp, list):
        if not isinstance(got, list):
            out.append("FAIL: %s must be a list." % path)
            return
        if len(exp) != len(got):
            out.append("FAIL: %s has %d items, expected %d." % (path, len(got), len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _diff(a, b, "%s[%d]" % (path, i), out)
        return
    if isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: %s is wrong (expected %r)." % (path, exp))
        return
    if isinstance(exp, int):
        if not _is_int(got) or got != exp:
            out.append("FAIL: %s is wrong (expected %r)." % (path, exp))
        return
    if isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: %s is wrong (expected %r)." % (path, exp))
        return
    if exp != got:
        out.append("FAIL: %s is wrong." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err:
        return errors or [err]
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    diffs: list[str] = []
    _diff(exp, obj, "answer", diffs)
    errors.extend(diffs)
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
