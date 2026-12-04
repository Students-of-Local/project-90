#!/usr/bin/env python3
"""Two-layer checker for s0678 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("include", "duplicate", "wrong_topic", "not_specialized", "too_old", "too_long")
TOP_KEYS = {"entries", "included_count"}
ENTRY_KEYS = {"title", "decision", "position"}


def _parse(output: str) -> Any:
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    return json.loads(s)


def _norm(s: str) -> str:
    return " ".join(s.split()).casefold()


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _runtime(case_input: Any, output: str, check_titles: bool) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with only one JSON object, no extra words, no ``` fences."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with keys entries and included_count."]
    if set(obj.keys()) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly entries and included_count.")
    entries = obj.get("entries")
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: entries must be a non-empty list with one object per source row.")
        return fixes
    if check_titles:
        text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
        text_n = _norm(text)
    seen_titles: list[str] = []
    positions: list[int] = []
    included = 0
    for n, e in enumerate(entries, start=1):
        if not isinstance(e, dict) or set(e.keys()) != ENTRY_KEYS:
            fixes.append(f"FIX: entry {n} must have exactly the keys title, decision, position.")
            continue
        t, d, p = e["title"], e["decision"], e["position"]
        if not isinstance(t, str):
            fixes.append(f"FIX: entry {n} title must be a string.")
            continue
        if check_titles and _norm(t) not in text_n:
            fixes.append(f"FIX: entry {n} title '{t}' is not in the input. Copy titles exactly.")
        if d not in DECISIONS:
            fixes.append(f"FIX: entry {n} decision must be one of {', '.join(DECISIONS)}.")
            continue
        if not _is_int(p) or p < 0:
            fixes.append(f"FIX: entry {n} position must be a whole number, 0 or more.")
            continue
        p = int(p)
        if d == "include":
            included += 1
            if p < 1:
                fixes.append(f"FIX: entry {n} is include, so its position must be 1 or more.")
            positions.append(p)
        elif p != 0:
            fixes.append(f"FIX: entry {n} is not include, so its position must be 0.")
        if d == "duplicate" and _norm(t) not in seen_titles:
            fixes.append(f"FIX: entry {n} is marked duplicate but no earlier row has the same title.")
        seen_titles.append(_norm(t))
    if sorted(positions) != list(range(1, included + 1)):
        fixes.append("FIX: positions of include rows must be exactly 1, 2, 3 ... with no repeats or gaps.")
    ic = obj.get("included_count")
    if not _is_int(ic):
        fixes.append("FIX: included_count must be a whole number.")
    elif int(ic) != included:
        fixes.append(f"FIX: included_count must equal the number of include rows ({included}).")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    return _runtime(case_input, output, True)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = _runtime(case.get("input"), output, False)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    obj = _parse(output)
    errs: list[str] = []
    if set(obj.keys()) != set(expected.keys()):
        return ["FAIL: top-level keys differ from expected."]
    if not _is_int(expected["included_count"]) or not _is_int(obj["included_count"]) or int(obj["included_count"]) != int(expected["included_count"]):
        errs.append("FAIL: included_count differs from expected.")
    got, exp = obj["entries"], expected["entries"]
    if len(got) != len(exp):
        errs.append(f"FAIL: expected {len(exp)} entries, got {len(got)}.")
        return errs
    for n, (g, x) in enumerate(zip(got, exp), start=1):
        if g.get("title") != x["title"]:
            errs.append(f"FAIL: entry {n} title differs from expected.")
        if g.get("decision") != x["decision"]:
            errs.append(f"FAIL: entry {n} decision differs from expected.")
        if not _is_int(g.get("position")) or int(g["position"]) != int(x["position"]):
            errs.append(f"FAIL: entry {n} position differs from expected.")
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
