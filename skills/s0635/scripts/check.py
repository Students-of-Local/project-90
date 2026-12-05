#!/usr/bin/env python3
"""Two-layer checker for s0635 (bibliography compilation).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ("entries", "included_count", "total_pages")
ENTRY_KEYS = ("authors", "year", "title", "venue", "decision", "reason", "section", "order")
DECISIONS = ("include", "exclude")
REASONS = ("none", "duplicate", "off_topic", "too_old", "too_advanced", "too_long", "not_accessible")
SECTIONS = ("primary_literature", "reviews_and_texts", "agency_reports", "none")


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _source_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return ""


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    text = output.strip()
    if text.startswith("```"):
        return ["FIX: Remove the ``` fences. Reply with the JSON object only."]
    try:
        data = json.loads(text)
    except ValueError:
        return ["FIX: Output is not valid JSON. Check commas and quotes and remove any text outside the object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object with keys entries, included_count, total_pages."]
    if set(data.keys()) != set(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly entries, included_count, total_pages."]
    entries = data["entries"]
    if not isinstance(entries, list) or not entries:
        return ["FIX: entries must be a non-empty list, one object per catalog line."]
    src = _source_text(case_input)
    included_orders: list[int] = []
    for n, e in enumerate(entries, start=1):
        tag = f"entry {n}"
        if not isinstance(e, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        if set(e.keys()) != set(ENTRY_KEYS):
            fixes.append(f"FIX: {tag} keys must be exactly {', '.join(ENTRY_KEYS)}.")
            continue
        for k in ("authors", "title", "venue"):
            if not isinstance(e[k], str) or not e[k]:
                fixes.append(f"FIX: {tag} {k} must be a non-empty string.")
            elif src and e[k] not in src:
                fixes.append(f"FIX: {tag} {k} is not copied exactly from the input: {e[k]!r}.")
        if not _is_int(e["year"]):
            fixes.append(f"FIX: {tag} year must be a number like 2016, not text.")
        if not _is_int(e["order"]) or e["order"] < 0:
            fixes.append(f"FIX: {tag} order must be a whole number, 0 or more.")
            continue
        for k, allowed in (("decision", DECISIONS), ("reason", REASONS), ("section", SECTIONS)):
            if not isinstance(e[k], str) or e[k] not in allowed:
                fixes.append(f"FIX: {tag} {k} must be one of {', '.join(allowed)}.")
        if e["decision"] == "include":
            if e["reason"] != "none" or e["section"] == "none" or int(e["order"]) < 1:
                fixes.append(f"FIX: {tag} is included, so reason must be none, section a real section, order 1 or more.")
            included_orders.append(int(e["order"]))
        elif e["decision"] == "exclude":
            if e["reason"] == "none" or e["section"] != "none" or int(e["order"]) != 0:
                fixes.append(f"FIX: {tag} is excluded, so it needs a reason other than none, section none, order 0.")
    if not _is_int(data["included_count"]):
        fixes.append("FIX: included_count must be a whole number.")
    elif int(data["included_count"]) != len(included_orders):
        fixes.append("FIX: included_count must equal the number of included entries.")
    if not _is_int(data["total_pages"]) or data["total_pages"] < 0:
        fixes.append("FIX: total_pages must be a whole number, 0 or more.")
    if sorted(included_orders) != list(range(1, len(included_orders) + 1)):
        fixes.append("FIX: order numbers of included entries must be 1, 2, 3, ... with no gaps or repeats.")
    return fixes


def _compare(got: Any, exp: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 8:
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} keys differ from the expected keys.")
            return
        for k in exp:
            _compare(got[k], exp[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append(f"FAIL: {path} should be a list.")
            return
        if len(got) != len(exp):
            errs.append(f"FAIL: {path} has {len(got)} items, expected {len(exp)}.")
            return
        for i, (g, x) in enumerate(zip(got, exp)):
            _compare(g, x, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}, got {got!r}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FAIL: expected answer is unreadable."]
    try:
        got = json.loads(output.strip())
    except ValueError:
        return ["FAIL: output is not valid JSON."]
    _compare(got, expected, "answer", errors)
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
