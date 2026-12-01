#!/usr/bin/env python3
"""Two-layer checker for s0012 (budget and transaction review)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED_TOP = ["transactions", "budget_total", "spent_total", "all_authorized"]
REQUIRED_TX = ["id", "category", "amount", "authorized", "within_budget"]


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output.strip()), []
    except json.JSONDecodeError as e:
        return None, [f"FIX: Output is not valid JSON ({e.msg}). Reply with one JSON object only, no fences."]


def _schema_fixes(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for k in REQUIRED_TOP:
        if k not in obj:
            fixes.append(f"FIX: Missing top-level field '{k}'.")
    txs = obj.get("transactions")
    if not isinstance(txs, list):
        fixes.append("FIX: 'transactions' must be an array.")
        return fixes
    for i, t in enumerate(txs):
        if not isinstance(t, dict):
            fixes.append(f"FIX: transactions[{i}] must be an object.")
            continue
        for k in REQUIRED_TX:
            if k not in t:
                fixes.append(f"FIX: transactions[{i}] missing '{k}'.")
        if "amount" in t and (isinstance(t["amount"], bool) or not isinstance(t["amount"], (int, float))):
            fixes.append(f"FIX: transactions[{i}].amount must be a number, not a string.")
        for b in ("authorized", "within_budget"):
            if b in t and not isinstance(t[b], bool):
                fixes.append(f"FIX: transactions[{i}].{b} must be true or false (JSON boolean).")
    for n in ("budget_total", "spent_total"):
        if n in obj and (isinstance(obj[n], bool) or not isinstance(obj[n], (int, float))):
            fixes.append(f"FIX: '{n}' must be a number.")
    if "all_authorized" in obj and not isinstance(obj["all_authorized"], bool):
        fixes.append("FIX: 'all_authorized' must be a JSON boolean.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, perr = _parse(output)
    if perr:
        return perr
    fixes = _schema_fixes(obj)
    if fixes:
        return fixes
    txs = obj["transactions"]
    if txs and obj["all_authorized"] != all(t.get("authorized") is True for t in txs):
        fixes.append("FIX: 'all_authorized' must be true only if every transaction is authorized.")
    spent = sum(float(t["amount"]) for t in txs)
    if not math.isclose(spent, float(obj["spent_total"]), abs_tol=0.005):
        fixes.append(f"FIX: spent_total should equal the sum of amounts ({round(spent, 2)}).")
    return fixes


def _close(a: float, b: float) -> bool:
    # tolerance below one unit of the last written digit (cents)
    return abs(a - b) < 0.005


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    if set(obj.keys()) != set(exp.keys()):
        return ["FAIL: top-level fields differ from expected."]
    if len(obj["transactions"]) != len(exp["transactions"]):
        return ["FAIL: transaction count differs."]
    for i, (g, e) in enumerate(zip(obj["transactions"], exp["transactions"])):
        if set(g.keys()) != set(e.keys()):
            errors.append(f"FAIL: transactions[{i}] fields differ.")
            continue
        for k in REQUIRED_TX:
            gv, ev = g[k], e[k]
            if type(gv) is not type(ev):
                errors.append(f"FAIL: transactions[{i}].{k} type differs.")
            elif isinstance(ev, float) or (isinstance(ev, int) and not isinstance(ev, bool)):
                if not _close(float(gv), float(ev)):
                    errors.append(f"FAIL: transactions[{i}].{k} value differs.")
            elif gv != ev:
                errors.append(f"FAIL: transactions[{i}].{k} value differs.")
    for k in ("budget_total", "spent_total"):
        if type(obj[k]) is not type(exp[k]) and not (isinstance(obj[k], (int, float)) and isinstance(exp[k], (int, float))):
            errors.append(f"FAIL: {k} type differs.")
        elif not _close(float(obj[k]), float(exp[k])):
            errors.append(f"FAIL: {k} value differs.")
    if type(obj["all_authorized"]) is not bool or obj["all_authorized"] != exp["all_authorized"]:
        errors.append("FAIL: all_authorized differs.")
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
