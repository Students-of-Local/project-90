#!/usr/bin/env python3
"""Two-layer checker for s0676 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("include", "exclude")
REASONS = ("ok", "wrong_topic", "web_source", "too_old", "unavailable")
SECTIONS = ("primary", "secondary", "none")


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = _parse(output)
    except Exception:
        return ["FIX: Output must be one valid JSON object with no extra text."]
    if not isinstance(data, dict) or set(data.keys()) != {"items", "included_count"}:
        return ["FIX: Top level must have exactly the keys items and included_count."]
    items = data["items"]
    if not isinstance(items, list):
        return ["FIX: items must be a list."]
    positions = []
    for n, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != {"title", "decision", "reason", "section", "position"}:
            fixes.append(f"FIX: Entry {n} must have exactly title, decision, reason, section, position.")
            continue
        if not isinstance(it["title"], str):
            fixes.append(f"FIX: Entry {n} title must be text.")
        if it["decision"] not in DECISIONS:
            fixes.append(f"FIX: Entry {n} decision must be include or exclude.")
        if it["reason"] not in REASONS:
            fixes.append(f"FIX: Entry {n} reason must be one of {', '.join(REASONS)}.")
        if it["section"] not in SECTIONS:
            fixes.append(f"FIX: Entry {n} section must be primary, secondary or none.")
        if not _is_int(it["position"]) or it["position"] < 0:
            fixes.append(f"FIX: Entry {n} position must be a whole number, 0 or more.")
            continue
        inc = it["decision"] == "include"
        if inc and (it["reason"] != "ok" or it["section"] == "none" or it["position"] < 1):
            fixes.append(f"FIX: Entry {n} is included, so reason must be ok, section primary or secondary, position 1 or more.")
        if not inc and (it["reason"] == "ok" or it["section"] != "none" or it["position"] != 0):
            fixes.append(f"FIX: Entry {n} is excluded, so reason must not be ok, section none, position 0.")
        if inc:
            positions.append(int(it["position"]))
    if not fixes:
        if sorted(positions) != list(range(1, len(positions) + 1)):
            fixes.append("FIX: Included positions must be 1, 2, 3 ... with no gaps or repeats.")
        if not _is_int(data["included_count"]) or int(data["included_count"]) != len(positions):
            fixes.append("FIX: included_count must equal the number of included entries.")
    return fixes


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp) != set(got):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _eq(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)}.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _eq(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif exp != got:
        errs.append(f"FAIL: {path} expected {exp!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    errs: list[str] = []
    _eq(case["expected"], _parse(output), "answer", errs)
    return errors + errs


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
