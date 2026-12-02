#!/usr/bin/env python3
"""Two-layer checker for s0656 (bibliography compilation).

Layer 1 (runtime): structure, types, positions consistent, ids present in input.
Layer 2 (grade): runtime checks + exact deep comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, str | None]:
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    if not s:
        return None, "FIX: Output is empty. Reply with one JSON object."
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only one JSON object, no extra words."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict) or set(obj.keys()) != {"entries"}:
        return ['FIX: The JSON object must have exactly one key: "entries".']
    entries = obj["entries"]
    if not isinstance(entries, list) or not entries:
        return ['FIX: "entries" must be a non-empty list with one entry per catalog record.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    seen = set()
    inc_positions = []
    for n, e in enumerate(entries, 1):
        tag = "entry %d" % n
        if not isinstance(e, dict) or set(e.keys()) != {"record_id", "decision", "position"}:
            fixes.append('FIX: %s must have exactly the keys record_id, decision, position.' % tag)
            continue
        rid, dec, pos = e["record_id"], e["decision"], e["position"]
        if not isinstance(rid, str):
            fixes.append("FIX: %s record_id must be a string." % tag)
        else:
            if rid not in text:
                fixes.append("FIX: %s record_id %s is not in the catalog; copy ids exactly." % (tag, rid))
            if rid in seen:
                fixes.append("FIX: record_id %s appears twice; one entry per record." % rid)
            seen.add(rid)
        if not isinstance(dec, str) or dec not in ("include", "exclude"):
            fixes.append('FIX: %s decision must be "include" or "exclude".' % tag)
            continue
        if isinstance(pos, bool) or not isinstance(pos, int):
            fixes.append("FIX: %s position must be a whole number, not text." % tag)
            continue
        if dec == "exclude" and pos != 0:
            fixes.append("FIX: %s is excluded so its position must be 0." % tag)
        if dec == "include":
            inc_positions.append(pos)
    if sorted(inc_positions) != list(range(1, len(inc_positions) + 1)):
        fixes.append("FIX: Included records must be numbered 1,2,3,... with no gaps or repeats.")
    return fixes


def _eq(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if isinstance(a, bool) or isinstance(b, bool):
        if type(a) is not type(b) or a != b:
            errs.append("FAIL: %s differs from expected." % path)
        return
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in b:
            _eq(a[k], b[k], path + "." + k, errs)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            errs.append("FAIL: %s has %d items, expected %d." % (path, len(a), len(b)))
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _eq(x, y, "%s[%d]" % (path, i), errs)
        return
    if type(a) is not type(b):
        errs.append("FAIL: %s has the wrong type." % path)
        return
    if a != b:
        errs.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err:
        return errors or ["FAIL: output is not JSON."]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    _eq(obj, expected, "answer", errors)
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
