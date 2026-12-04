#!/usr/bin/env python3
"""Two-layer checker for s0938 (ledger, account totals, merchandise order).

Layer 1 (runtime): sees only case input and the candidate output; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ENTRY_TYPES = ("charge", "payment", "credit")
STATUSES = ("paid_in_full", "balance_due", "overpaid")
DECISIONS = ("order", "hold")
TOP_KEYS = ["account_holder", "ledger", "total_charges", "total_payments",
            "total_credits", "balance", "account_status", "orders",
            "total_order_cost"]
INT_TOP = ["total_charges", "total_payments", "total_credits", "balance",
           "total_order_cost"]
LEDGER_KEYS = ["entry_ref", "entry_type", "amount", "running_balance"]
ORDER_KEYS = ["item_name", "decision", "order_qty", "line_cost"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    text = output.strip()
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except ValueError:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text."


def _rows_problems(rows: Any, name: str, keys: list, int_keys: list,
                   enum_key: str, enum_vals: tuple) -> list:
    fixes: list[str] = []
    if not isinstance(rows, list):
        return [f'FIX: "{name}" must be a list of objects.']
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            fixes.append(f'FIX: {name} row {i} must be an object.')
            continue
        bad = False
        for k in keys:
            if k not in row:
                fixes.append(f'FIX: {name} row {i} is missing "{k}".')
                bad = True
        for k in row:
            if k not in keys:
                fixes.append(f'FIX: {name} row {i} has unknown key "{k}".')
                bad = True
        if bad:
            continue
        if not isinstance(row[keys[0]], str):
            fixes.append(f'FIX: {name} row {i}: "{keys[0]}" must be text.')
        if not isinstance(row[enum_key], str) or row[enum_key] not in enum_vals:
            fixes.append(f'FIX: {name} row {i}: "{enum_key}" must be one of {list(enum_vals)}.')
        for k in int_keys:
            if not _is_int(row[k]):
                fixes.append(f'FIX: {name} row {i}: "{k}" must be a whole number without quotes, $ or commas.')
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: The reply must be one JSON object starting with {."]
    fixes: list[str] = []
    for k in TOP_KEYS:
        if k not in data:
            fixes.append(f'FIX: missing key "{k}".')
    for k in data:
        if k not in TOP_KEYS:
            fixes.append(f'FIX: unknown key "{k}"; remove it.')
    if fixes:
        return fixes
    if not isinstance(data["account_holder"], str):
        fixes.append('FIX: "account_holder" must be text.')
    for k in INT_TOP:
        if not _is_int(data[k]):
            fixes.append(f'FIX: "{k}" must be a whole number without quotes, $ or commas.')
    if not isinstance(data["account_status"], str) or data["account_status"] not in STATUSES:
        fixes.append(f'FIX: "account_status" must be one of {list(STATUSES)}.')
    fixes += _rows_problems(data["ledger"], "ledger", LEDGER_KEYS,
                            ["amount", "running_balance"], "entry_type", ENTRY_TYPES)
    fixes += _rows_problems(data["orders"], "orders", ORDER_KEYS,
                            ["order_qty", "line_cost"], "decision", DECISIONS)
    if fixes:
        return fixes

    # Copy checks against the input text.
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if data["account_holder"] not in text:
        fixes.append(f'FIX: account_holder "{data["account_holder"]}" is not written that way in the input; copy it exactly.')
    for row in data["ledger"]:
        if row["entry_ref"] not in text:
            fixes.append(f'FIX: entry_ref "{row["entry_ref"]}" is not in the input; copy the reference exactly.')
    for row in data["orders"]:
        if row["item_name"] not in text:
            fixes.append(f'FIX: item_name "{row["item_name"]}" is not in the input; copy the item name exactly.')

    # Ledger arithmetic.
    bal = 0
    tc = tp = tcr = 0
    for i, row in enumerate(data["ledger"], 1):
        amt = int(row["amount"])
        kind = row["entry_type"]
        prev = bal
        if amt < 0:
            fixes.append(f'FIX: ledger row {i} ({row["entry_ref"]}): amount must be positive; the type decides the sign.')
        if kind == "charge":
            bal += amt
            tc += amt
            op = "+"
        elif kind == "payment":
            bal -= amt
            tp += amt
            op = "-"
        else:
            bal -= amt
            tcr += amt
            op = "-"
        if int(row["running_balance"]) != bal:
            fixes.append(f'FIX: ledger row {i} ({row["entry_ref"]}): running_balance should be {bal} ({prev} {op} {amt}).')
    if int(data["total_charges"]) != tc:
        fixes.append(f'FIX: total_charges should be {tc} (sum of charge amounts).')
    if int(data["total_payments"]) != tp:
        fixes.append(f'FIX: total_payments should be {tp} (sum of payment amounts).')
    if int(data["total_credits"]) != tcr:
        fixes.append(f'FIX: total_credits should be {tcr} (sum of credit amounts).')
    want_balance = tc - tp - tcr
    if int(data["balance"]) != want_balance:
        fixes.append(f'FIX: balance should be {want_balance} (charges {tc} - payments {tp} - credits {tcr}).')
    if want_balance > 0:
        want_status = "balance_due"
    elif want_balance == 0:
        want_status = "paid_in_full"
    else:
        want_status = "overpaid"
    if data["account_status"] != want_status:
        fixes.append(f'FIX: account_status should be "{want_status}" for balance {want_balance}.')

    # Orders consistency.
    total = 0
    for i, row in enumerate(data["orders"], 1):
        qty = int(row["order_qty"])
        cost = int(row["line_cost"])
        total += cost
        if qty < 0 or cost < 0:
            fixes.append(f'FIX: orders row {i} ({row["item_name"]}): order_qty and line_cost cannot be negative.')
        if row["decision"] == "hold" and (qty != 0 or cost != 0):
            fixes.append(f'FIX: orders row {i} ({row["item_name"]}): a hold row needs order_qty 0 and line_cost 0.')
        if row["decision"] == "order" and qty < 1:
            fixes.append(f'FIX: orders row {i} ({row["item_name"]}): an order row needs order_qty of at least 1 (par_level - on_hand).')
    if int(data["total_order_cost"]) != total:
        fixes.append(f'FIX: total_order_cost should be {total} (sum of line_cost values).')
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        for k, v in exp.items():
            if k not in got:
                errs.append(f"FAIL: {path}.{k} is missing.")
            else:
                _cmp(v, got[k], f"{path}.{k}", errs)
        for k in got:
            if k not in exp:
                errs.append(f"FAIL: {path}.{k} is not expected.")
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append(f"FAIL: {path} should be a list.")
            return
        if len(exp) != len(got):
            errs.append(f"FAIL: {path} has {len(got)} items, expected {len(exp)}.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}, got {got!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} should be {exp}, got {got!r}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}, got {got!r}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    if isinstance(expected, dict) and set(expected.keys()) == {"answer"}:
        expected = expected["answer"]
    data, err = _parse(output) if isinstance(output, str) and output.strip() else (None, "FAIL: Output is empty.")
    if err:
        if err not in errors:
            errors.append(err)
        return errors
    _cmp(expected, data, "output", errors)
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
