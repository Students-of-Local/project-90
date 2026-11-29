#!/usr/bin/env python3
"""Deterministic two-layer checker for the expense-categorize Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and candidate output (strict JSON
schema, 8-category allowlist, 1-to-1 CSV row IDs and exact signed amounts, policy
deductibility invariants, cent-level category/deductible/statement reconciliation).
Layer 2 (`grade`):   runs Layer 1 + hidden ground-truth assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

ALLOWED_CATEGORIES: tuple[str, ...] = (
    "software_saas",
    "travel",
    "meals",
    "office_supplies",
    "utilities_telecom",
    "payroll_contractors",
    "groceries_personal",
    "taxes_fees",
)
ALLOWED_CATEGORY_SET = set(ALLOWED_CATEGORIES)
ALWAYS_DEDUCTIBLE_CATEGORIES = {
    "software_saas",
    "travel",
    "meals",
    "office_supplies",
    "utilities_telecom",
    "payroll_contractors",
}
NEVER_DEDUCTIBLE_CATEGORIES = {"groceries_personal"}

REQUIRED_TOP_KEYS = {
    "transactions",
    "category_totals",
    "total_deductible",
    "total_non_deductible",
    "statement_total",
}
REQUIRED_TX_KEYS = {"id", "category", "tax_deductible", "amount"}
STATEMENT_TOTAL_RE = re.compile(r"^\s*Statement\s+Total\s*:\s*(.+?)\s*$", re.I)
EXPLICIT_PERSONAL_RE = re.compile(r"\b(?:personal|household|family)\b", re.I)


def _to_cents(val: Any, label: str, fixes: list[str]) -> int | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        fixes.append(f"FIX: `{label}` must be a JSON number (not string/null/bool), got {val!r}.")
        return None
    try:
        dec = Decimal(str(val))
    except InvalidOperation:
        fixes.append(f"FIX: `{label}` is not a valid decimal number: {val!r}.")
        return None
    if not dec.is_finite():
        fixes.append(f"FIX: `{label}` must be a finite JSON number, got {val!r}.")
        return None
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _fmt_cents(cents: int) -> str:
    return f"{cents / 100:.2f}"


def _parse_money_to_cents(raw: str) -> int | None:
    s = raw.strip()
    if not s:
        return None
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1].strip()
    s = re.sub(r"\bUSD\b", "", s, flags=re.I)
    s = s.replace("$", "").replace(",", "").replace(" ", "")
    if s.startswith("-"):
        negative = not negative
        s = s[1:]
    elif s.startswith("+"):
        s = s[1:]
    if not s or not re.fullmatch(r"\d+(?:\.\d{1,2})?", s):
        return None
    try:
        dec = Decimal(s)
    except InvalidOperation:
        return None
    if negative:
        dec = -dec
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _parse_statement_csv(input_text: str) -> tuple[list[dict[str, Any]], int | None, list[str]]:
    errors: list[str] = []
    lines = input_text.splitlines()
    header_idx: int | None = None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        parsed = next(csv.reader([stripped]))
        if parsed and parsed[0].strip().lower() in {"id", "tx_id"} and "," in stripped:
            header_idx = idx
            break
    if header_idx is None:
        return [], None, ["FIX: Could not locate CSV header row starting with `id,` in statement input."]

    csv_lines: list[str] = []
    statement_total_cents: int | None = None
    for line in lines[header_idx:]:
        stripped = line.strip()
        if not stripped:
            continue
        m_tot = STATEMENT_TOTAL_RE.match(stripped)
        if m_tot:
            statement_total_cents = _parse_money_to_cents(m_tot.group(1))
            break
        csv_lines.append(line)

    parsed_rows = list(csv.reader(csv_lines))
    if len(parsed_rows) < 2:
        return [], statement_total_cents, ["FIX: Statement CSV contains no transaction rows."]

    headers = [h.strip().lower() for h in parsed_rows[0]]
    id_col_name = "id" if "id" in headers else ("tx_id" if "tx_id" in headers else "")
    if not id_col_name or "amount" not in headers:
        return [], statement_total_cents, ["FIX: CSV header must include `id` and `amount` columns."]
    id_col = headers.index(id_col_name)
    amt_col = headers.index("amount")

    rows: list[dict[str, Any]] = []
    seen_csv_ids: set[str] = set()
    for row_num, raw_row in enumerate(parsed_rows[1:], start=2):
        if not any(cell.strip() for cell in raw_row):
            continue
        if len(raw_row) <= max(id_col, amt_col):
            errors.append(f"FIX: CSV row {row_num} has too few columns: {raw_row!r}.")
            continue
        tx_id = raw_row[id_col].strip()
        raw_amt = raw_row[amt_col].strip()
        if not tx_id:
            errors.append(f"FIX: CSV row {row_num} has empty `id`.")
            continue
        if tx_id in seen_csv_ids:
            errors.append(f"FIX: Duplicate CSV row id {tx_id!r} in statement input.")
            continue
        seen_csv_ids.add(tx_id)
        amt_cents = _parse_money_to_cents(raw_amt)
        if amt_cents is None:
            errors.append(f"FIX: CSV row {tx_id!r} has unparseable amount {raw_amt!r}.")
            continue
        desc_parts = [cell.strip() for i, cell in enumerate(raw_row) if i not in {id_col, amt_col}]
        rows.append({"id": tx_id, "amount_cents": amt_cents, "row_text": " ".join(desc_parts)})

    if statement_total_cents is None:
        errors.append("FIX: Missing or unparseable `Statement Total:` line in statement input.")

    return rows, statement_total_cents, errors


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output a single raw JSON object."]
    if "```" in raw:
        fixes.append("FIX: Remove markdown code fences (```json / ```). Output ONLY the raw JSON object starting with `{`.")
        return None, fixes
    if not (raw.startswith("{") and raw.endswith("}")):
        fixes.append("FIX: Output must start with `{` and end with `}` with no prose before or after.")
        return None, fixes
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        fixes.append(f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON.")
        return None, fixes
    if not isinstance(data, dict):
        fixes.append("FIX: Top-level JSON value must be an object `{...}`.")
        return None, fixes
    return data, fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    missing = sorted(REQUIRED_TOP_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_TOP_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    csv_rows, statement_total_cents, csv_errors = _parse_statement_csv(input_text)
    if csv_errors:
        return csv_errors
    csv_amt_by_id = {r["id"]: r["amount_cents"] for r in csv_rows}
    csv_text_by_id = {r["id"]: r.get("row_text", "") for r in csv_rows}
    csv_ids = [r["id"] for r in csv_rows]

    txs = data["transactions"]
    tx_valid = True
    seen_tx_ids: set[str] = set()
    dup_ids: list[str] = []
    calc_cat_cents: dict[str, int] = {cat: 0 for cat in ALLOWED_CATEGORIES}
    calc_ded_cents = 0
    calc_non_ded_cents = 0
    calc_total_cents = 0

    if not isinstance(txs, list) or len(txs) == 0:
        fixes.append("FIX: `transactions` must be a non-empty JSON array.")
        tx_valid = False
    else:
        for idx, tx in enumerate(txs, start=1):
            if not isinstance(tx, dict):
                fixes.append(f"FIX: transactions[{idx}] must be an object.")
                tx_valid = False
                continue
            tmissing = sorted(REQUIRED_TX_KEYS - set(tx.keys()))
            textra = sorted(set(tx.keys()) - REQUIRED_TX_KEYS)
            if tmissing or textra:
                fixes.append(
                    f"FIX: transactions[{idx}] must have exact keys id, category, tax_deductible, amount "
                    f"(missing={tmissing}, extra={textra})."
                )
                tx_valid = False
                continue

            tx_id = tx["id"]
            if not isinstance(tx_id, str) or not tx_id.strip():
                fixes.append(f"FIX: transactions[{idx}].id must be a non-empty string.")
                tx_valid = False
                continue
            tx_id = tx_id.strip()
            if tx_id in seen_tx_ids:
                dup_ids.append(tx_id)
                tx_valid = False
                continue
            seen_tx_ids.add(tx_id)

            cat = tx["category"]
            if not isinstance(cat, str) or cat not in ALLOWED_CATEGORY_SET:
                fixes.append(
                    f"FIX: Row {tx_id!r} has invalid category {cat!r}. "
                    f"Allowed categories: {', '.join(ALLOWED_CATEGORIES)}."
                )
                tx_valid = False
                continue

            ded = tx["tax_deductible"]
            if not isinstance(ded, bool):
                fixes.append(f"FIX: Row {tx_id!r} field `tax_deductible` must be boolean true or false, got {ded!r}.")
                tx_valid = False
                continue

            if cat in NEVER_DEDUCTIBLE_CATEGORIES and ded:
                fixes.append(
                    f"FIX: Row {tx_id!r} has category '{cat}' (non-deductible personal spend) "
                    'and MUST have "tax_deductible": false.'
                )
                tx_valid = False
            elif cat in ALWAYS_DEDUCTIBLE_CATEGORIES and not ded:
                fixes.append(
                    f"FIX: Row {tx_id!r} has category '{cat}' (deductible business expense) "
                    'and MUST have "tax_deductible": true.'
                )
                tx_valid = False

            row_desc = csv_text_by_id.get(tx_id, "")
            if row_desc and EXPLICIT_PERSONAL_RE.search(row_desc):
                if cat != "groceries_personal" or ded:
                    fixes.append(
                        f"FIX: Row {tx_id!r} ({row_desc!r}) is explicitly marked personal/family/household — "
                        'it must use category "groceries_personal" and "tax_deductible": false.'
                    )
                    tx_valid = False

            amt_cents = _to_cents(tx["amount"], f"transactions[{tx_id}].amount", fixes)
            if amt_cents is None:
                tx_valid = False
                continue

            if tx_id in csv_amt_by_id and amt_cents != csv_amt_by_id[tx_id]:
                fixes.append(
                    f"FIX: Row {tx_id!r} amount {_fmt_cents(amt_cents)} does not match CSV amount "
                    f"{_fmt_cents(csv_amt_by_id[tx_id])} (preserve negative sign for refunds/credits)."
                )
                tx_valid = False

            calc_cat_cents[cat] += amt_cents
            if ded:
                calc_ded_cents += amt_cents
            else:
                calc_non_ded_cents += amt_cents
            calc_total_cents += amt_cents

        if dup_ids:
            fixes.append(f"FIX: Duplicate transaction id(s): {', '.join(sorted(set(dup_ids)))}.")
        unknown_ids = sorted(seen_tx_ids - set(csv_ids))
        missing_ids = [cid for cid in csv_ids if cid not in seen_tx_ids]
        if unknown_ids:
            fixes.append(f"FIX: Unknown transaction id(s) not in CSV: {', '.join(unknown_ids)}.")
            tx_valid = False
        if missing_ids:
            fixes.append(f"FIX: Missing transaction id(s) from CSV: {', '.join(missing_ids)}.")
            tx_valid = False

    cat_totals = data["category_totals"]
    cat_totals_sum_cents = 0
    cat_totals_valid = True
    if not isinstance(cat_totals, dict):
        fixes.append("FIX: `category_totals` must be a JSON object mapping all 8 allowed categories to numbers.")
        cat_totals_valid = False
    else:
        cmissing = [c for c in ALLOWED_CATEGORIES if c not in cat_totals]
        cextra = sorted(set(cat_totals.keys()) - ALLOWED_CATEGORY_SET)
        if cmissing:
            fixes.append(f"FIX: `category_totals` missing category key(s): {', '.join(cmissing)}.")
            cat_totals_valid = False
        if cextra:
            fixes.append(f"FIX: `category_totals` has invalid category key(s): {', '.join(cextra)}.")
            cat_totals_valid = False
        for cat in ALLOWED_CATEGORIES:
            if cat not in cat_totals:
                continue
            got_c = _to_cents(cat_totals[cat], f"category_totals.{cat}", fixes)
            if got_c is None:
                cat_totals_valid = False
                continue
            cat_totals_sum_cents += got_c
            if tx_valid and got_c != calc_cat_cents[cat]:
                fixes.append(
                    f"FIX: `category_totals.{cat}` is {_fmt_cents(got_c)}, "
                    f"expected {_fmt_cents(calc_cat_cents[cat])} from transactions."
                )

    ded_cents = _to_cents(data["total_deductible"], "total_deductible", fixes)
    non_ded_cents = _to_cents(data["total_non_deductible"], "total_non_deductible", fixes)
    stmt_cents = _to_cents(data["statement_total"], "statement_total", fixes)

    if tx_valid:
        if ded_cents is not None and ded_cents != calc_ded_cents:
            fixes.append(
                f"FIX: `total_deductible` is {_fmt_cents(ded_cents)}, expected {_fmt_cents(calc_ded_cents)}."
            )
        if non_ded_cents is not None and non_ded_cents != calc_non_ded_cents:
            fixes.append(
                f"FIX: `total_non_deductible` is {_fmt_cents(non_ded_cents)}, expected {_fmt_cents(calc_non_ded_cents)}."
            )
        if stmt_cents is not None and stmt_cents != calc_total_cents:
            fixes.append(
                f"FIX: `statement_total` is {_fmt_cents(stmt_cents)}, expected {_fmt_cents(calc_total_cents)}."
            )

    if ded_cents is not None and non_ded_cents is not None and stmt_cents is not None:
        if ded_cents + non_ded_cents != stmt_cents:
            fixes.append(
                f"FIX: Arithmetic mismatch: total_deductible ({_fmt_cents(ded_cents)}) + "
                f"total_non_deductible ({_fmt_cents(non_ded_cents)}) != statement_total ({_fmt_cents(stmt_cents)})."
            )

    if cat_totals_valid and stmt_cents is not None and cat_totals_sum_cents != stmt_cents:
        fixes.append(
            f"FIX: Sum of `category_totals` ({_fmt_cents(cat_totals_sum_cents)}) does not match "
            f"`statement_total` ({_fmt_cents(stmt_cents)})."
        )

    if stmt_cents is not None and statement_total_cents is not None and stmt_cents != statement_total_cents:
        fixes.append(
            f"FIX: `statement_total` ({_fmt_cents(stmt_cents)}) does not match printed Statement Total "
            f"({_fmt_cents(statement_total_cents)})."
        )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    got_by_id = {tx["id"].strip(): tx for tx in data["transactions"]}
    for etx in exp["transactions"]:
        tid = etx["id"]
        got_tx = got_by_id.get(tid)
        if got_tx is None:
            errors.append(f"FAIL: missing expected transaction {tid!r}")
            continue
        if got_tx["category"] != etx["category"]:
            errors.append(f"FAIL: tx {tid!r} category={got_tx['category']!r} expected {etx['category']!r}")
        if got_tx["tax_deductible"] is not etx["tax_deductible"]:
            errors.append(
                f"FAIL: tx {tid!r} tax_deductible={got_tx['tax_deductible']} expected {etx['tax_deductible']}"
            )
        got_amt = _to_cents(got_tx["amount"], f"transactions[{tid}].amount", errors)
        exp_amt = _to_cents(etx["amount"], f"expected.transactions[{tid}].amount", errors)
        if got_amt is not None and exp_amt is not None and got_amt != exp_amt:
            errors.append(f"FAIL: tx {tid!r} amount={got_tx['amount']} expected {etx['amount']}")

    for cat in ALLOWED_CATEGORIES:
        got_cat = _to_cents(data["category_totals"][cat], f"category_totals.{cat}", errors)
        exp_cat = _to_cents(exp["category_totals"][cat], f"expected.category_totals.{cat}", errors)
        if got_cat is not None and exp_cat is not None and got_cat != exp_cat:
            errors.append(
                f"FAIL: category_totals.{cat}={data['category_totals'][cat]} expected {exp['category_totals'][cat]}"
            )

    for field in ("total_deductible", "total_non_deductible", "statement_total"):
        got_v = _to_cents(data[field], field, errors)
        exp_v = _to_cents(exp[field], f"expected.{field}", errors)
        if got_v is not None and exp_v is not None and got_v != exp_v:
            errors.append(f"FAIL: {field}={data[field]} expected {exp[field]}")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(str(case["input"]), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
