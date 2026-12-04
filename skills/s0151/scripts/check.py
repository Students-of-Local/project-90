#!/usr/bin/env python3
"""Two-layer checker for s0151 (online store revenue, sales, expenses)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 0.004
TOP_KEYS = ["store_name", "period", "gross_sales", "refunds", "net_revenue", "expenses", "net_profit"]
EXP_KEYS = ["cost_of_goods", "shipping", "advertising", "software", "other", "processing_fees", "total"]


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON only (no fences, no extra text): %s" % exc


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:  # noqa: BLE001
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    if sorted(obj.keys()) != sorted(TOP_KEYS):
        fixes.append("FIX: Top-level keys must be exactly: %s." % ", ".join(TOP_KEYS))
        return fixes
    for k in ("store_name", "period"):
        if not isinstance(obj[k], str):
            fixes.append("FIX: %s must be a string." % k)
        elif obj[k] not in _text(case_input):
            fixes.append("FIX: %s must be copied exactly from the ledger header." % k)
    for k in ("gross_sales", "refunds", "net_revenue", "net_profit"):
        if not _is_num(obj[k]):
            fixes.append("FIX: %s must be a JSON number (no $ or commas)." % k)
    exp = obj["expenses"]
    if not isinstance(exp, dict) or sorted(exp.keys()) != sorted(EXP_KEYS):
        fixes.append("FIX: expenses must have exactly keys: %s." % ", ".join(EXP_KEYS))
        return fixes
    for k in EXP_KEYS:
        if not _is_num(exp[k]):
            fixes.append("FIX: expenses.%s must be a JSON number." % k)
    if fixes:
        return fixes
    if abs(obj["gross_sales"] - obj["refunds"] - obj["net_revenue"]) > 0.011:
        fixes.append("FIX: net_revenue must equal gross_sales minus refunds.")
    parts = sum(exp[k] for k in EXP_KEYS[:-1])
    if abs(parts - exp["total"]) > 0.011:
        fixes.append("FIX: expenses.total must equal the sum of the six expense amounts above it.")
    if abs(obj["net_revenue"] - exp["total"] - obj["net_profit"]) > 0.011:
        fixes.append("FIX: net_profit must equal net_revenue minus expenses.total.")
    if obj["refunds"] > obj["gross_sales"] + 0.011:
        fixes.append("FIX: refunds cannot exceed gross_sales.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: %s should be an object." % path)
            return
        if sorted(exp.keys()) != sorted(got.keys()):
            out.append("FAIL: %s keys differ from expected." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, out)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append("FAIL: %s should be a list of %d." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), out)
    elif isinstance(exp, bool):
        if got is not exp:
            out.append("FAIL: %s wrong boolean." % path)
    elif _is_num(exp):
        if not _is_num(got):
            out.append("FAIL: %s should be a number." % path)
        elif abs(float(got) - float(exp)) > TOL:
            out.append("FAIL: %s is %s, expected %s." % (path, got, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: %s should be %r." % (path, exp))
    else:
        if got != exp:
            out.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err:
        return errors or [err]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    _cmp(expected, obj, "answer", errors)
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
