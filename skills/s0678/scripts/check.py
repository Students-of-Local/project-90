#!/usr/bin/env python3
"""Two-layer checker for s0678 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("include", "skip_wrong_topic", "skip_course_textbook",
             "skip_too_old", "skip_too_long")


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()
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
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Print the JSON object."]
    try:
        data = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Print only one JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object with keys entries and included_count."]
    if set(data.keys()) != {"entries", "included_count"}:
        fixes.append("FIX: Top-level keys must be exactly entries and included_count.")
        return fixes
    entries = data["entries"]
    if not isinstance(entries, list):
        return ["FIX: entries must be a list."]
    if not _is_int(data["included_count"]):
        fixes.append("FIX: included_count must be an integer without quotes.")
    src = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    ranks = []
    included = 0
    for n, e in enumerate(entries, start=1):
        if not isinstance(e, dict) or set(e.keys()) != {"author", "title", "decision", "rank"}:
            fixes.append(f"FIX: entry {n} must have exactly author, title, decision, rank.")
            continue
        if not isinstance(e["author"], str) or not isinstance(e["title"], str):
            fixes.append(f"FIX: entry {n} author and title must be text.")
            continue
        if e["author"] not in src:
            fixes.append(f"FIX: entry {n} author '{e['author']}' is not copied exactly from the input.")
        if e["title"] not in src:
            fixes.append(f"FIX: entry {n} title '{e['title']}' is not copied exactly from the input.")
        if e["decision"] not in DECISIONS:
            fixes.append(f"FIX: entry {n} decision must be one of {', '.join(DECISIONS)}.")
            continue
        if not _is_int(e["rank"]):
            fixes.append(f"FIX: entry {n} rank must be an integer without quotes.")
            continue
        r = int(e["rank"])
        if e["decision"] == "include":
            included += 1
            ranks.append(r)
        elif r != 0:
            fixes.append(f"FIX: entry {n} is skipped so its rank must be 0.")
    if sorted(ranks) != list(range(1, included + 1)):
        fixes.append("FIX: ranks of included sources must be 1, 2, 3 ... with no repeats.")
    if _is_int(data["included_count"]) and int(data["included_count"]) != included:
        fixes.append(f"FIX: included_count must equal the number of include entries ({included}).")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} expected a list of {len(exp)} items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = _parse(output)
    errs: list[str] = []
    _cmp(expected, got, "$", errs)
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
