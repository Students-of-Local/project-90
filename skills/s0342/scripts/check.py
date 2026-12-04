#!/usr/bin/env python3
"""Two-layer checker for the network software install plan."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ("install", "upgrade", "skip", "blocked")
STAGES = ("security_first", "general_second")
KEYS = {"ticket", "items", "changes", "blocked"}
ITEM_KEYS = {"host", "package", "action", "stage"}


def _parse(output: str) -> Any:
    t = output.strip()
    if t.startswith("```"):
        lines = t.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t)
    except Exception:
        return None


def _isint(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object with no extra text."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(obj.keys()) != KEYS:
        fixes.append("FIX: Keys must be exactly ticket, items, changes, blocked.")
        return fixes
    if not isinstance(obj["ticket"], str) or obj["ticket"] not in text:
        fixes.append("FIX: ticket must be copied exactly from the input.")
    items = obj["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list, one object per row.")
        return fixes
    for n, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != ITEM_KEYS:
            fixes.append(f"FIX: item {n} must have exactly host, package, action, stage.")
            continue
        for k in ("host", "package"):
            if not isinstance(it[k], str) or it[k] not in text:
                fixes.append(f"FIX: item {n} {k} must be copied exactly from the input.")
        if it["action"] not in ACTIONS:
            fixes.append(f"FIX: item {n} action must be install, upgrade, skip or blocked.")
        if it["stage"] not in STAGES:
            fixes.append(f"FIX: item {n} stage must be security_first or general_second.")
    if fixes:
        return fixes
    if not _isint(obj["changes"]) or obj["changes"] != sum(1 for i in items if i["action"] in ("install", "upgrade")):
        fixes.append("FIX: changes must be the count of install and upgrade rows (whole number).")
    if not _isint(obj["blocked"]) or obj["blocked"] != sum(1 for i in items if i["action"] == "blocked"):
        fixes.append("FIX: blocked must be the count of blocked rows (whole number).")
    return fixes


def _eq(a: Any, b: Any) -> bool:
    if isinstance(b, bool) or isinstance(a, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(b, int):
        if isinstance(a, float):
            return a.is_integer() and int(a) == b
        return _isint(a) and a == b
    if isinstance(b, float):
        return isinstance(a, (int, float)) and abs(a - b) < 1e-9
    if isinstance(b, str):
        return isinstance(a, str) and a == b
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(b, dict):
        return isinstance(a, dict) and set(a) == set(b) and all(_eq(a[k], b[k]) for k in b)
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, dict) and "answer" in exp and "items" not in exp:
        exp = exp["answer"]
    obj = _parse(output)
    if not _eq(obj, exp):
        errors.append("FAIL: answer differs from the expected install plan.")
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
