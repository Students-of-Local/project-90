#!/usr/bin/env python3
"""Two-layer checker for s0656 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = {"course_code", "included_count", "entries"}
ENTRY_KEYS = {"title", "author", "decision", "position"}


def _flatten(x: Any) -> str:
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        return "\n".join(_flatten(v) for v in x.values())
    if isinstance(x, (list, tuple)):
        return "\n".join(_flatten(v) for v in x)
    return str(x)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = json.loads(output.strip())
    except ValueError:
        return ["FIX: Output must be a single valid JSON object with no ``` fences and no text before or after it."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    missing = TOP_KEYS - set(data)
    extra = set(data) - TOP_KEYS
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(sorted(missing)) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(sorted(extra)) + ".")
    text = _flatten(case_input)
    cc = data.get("course_code")
    if "course_code" in data:
        if not isinstance(cc, str):
            fixes.append("FIX: course_code must be a string.")
        elif text and cc not in text:
            fixes.append("FIX: course_code must be copied exactly from the memo.")
    entries = data.get("entries")
    if "entries" in data and not isinstance(entries, list):
        fixes.append("FIX: entries must be an array.")
        return fixes
    if entries is None:
        return fixes
    if not entries:
        fixes.append("FIX: entries must list every source in the input, in input order.")
    inc_positions: list[int] = []
    inc_authors: list[tuple[int, str]] = []
    n_inc = 0
    for i, e in enumerate(entries, 1):
        if not isinstance(e, dict):
            fixes.append(f"FIX: entry {i} must be an object.")
            continue
        if set(e) != ENTRY_KEYS:
            fixes.append(f"FIX: entry {i} must have exactly the keys title, author, decision, position.")
            continue
        for k in ("title", "author"):
            if not isinstance(e[k], str):
                fixes.append(f"FIX: entry {i} {k} must be a string.")
            elif text and e[k] not in text:
                fixes.append(f"FIX: entry {i} {k} is not copied exactly from the input: {e[k]!r}.")
        dec = e["decision"]
        if dec not in ("include", "exclude") or not isinstance(dec, str):
            fixes.append(f"FIX: entry {i} decision must be include or exclude.")
            continue
        p = e["position"]
        if not _is_int(p) or p < 0:
            fixes.append(f"FIX: entry {i} position must be a whole number, 0 or more.")
            continue
        p = int(p)
        if dec == "exclude":
            if p != 0:
                fixes.append(f"FIX: entry {i} is exclude so its position must be 0.")
        else:
            n_inc += 1
            inc_positions.append(p)
            if isinstance(e["author"], str):
                inc_authors.append((p, e["author"].casefold()))
    ic = data.get("included_count")
    if "included_count" in data:
        if not _is_int(ic):
            fixes.append("FIX: included_count must be a whole number.")
        elif int(ic) != n_inc:
            fixes.append(f"FIX: included_count is {ic} but {n_inc} entries are include.")
    if sorted(inc_positions) != list(range(1, n_inc + 1)):
        fixes.append("FIX: positions of include entries must be exactly 1..N with no gaps and no repeats.")
    else:
        inc_authors.sort()
        names = [a for _, a in inc_authors]
        if names != sorted(names):
            fixes.append("FIX: positions must follow author family names A to Z (ignore case).")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append(f"FAIL: {path} should be an object with keys {sorted(exp)}.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    try:
        data = json.loads(output.strip())
    except ValueError:
        return errors or ["FAIL: output is not valid JSON."]
    _cmp(case["expected"], data, "answer", errors)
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
