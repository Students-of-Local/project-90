#!/usr/bin/env python3
"""Deterministic renderer for the expense-categorize Project 90 skill.

Converts bounded semantic JSON from a <=3B student model:
  {"transactions": [{"id": "...", "category": "...", "tax_deductible": true|false}]}
into the full exact cent-reconciled expense summary JSON joined against the
statement CSV in case["input"].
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
REQUIRED_STUDENT_TX_KEYS = {"id", "category", "tax_deductible"}
OPTIONAL_STUDENT_TX_KEYS = {"kind"}
STATEMENT_TOTAL_RE = re.compile(r"^\s*Statement\s+Total\s*:\s*(.+?)\s*$", re.I)
ALWAYS_DEDUCTIBLE_CATEGORIES = {
    "software_saas",
    "travel",
    "meals",
    "office_supplies",
    "utilities_telecom",
    "payroll_contractors",
}
TAX_FEE_DEDUCTIBLE_RE = re.compile(
    r"\b(?:wire\s+fee|bank\s+fee|service\s+fee|merch(?:ant)?\s+fee|processing\s+fee|"
    r"fx\s+fee|franchise\s+tax|franchise\s+fee|llc|annual\s+report|license\s+fee|"
    r"bus\s+license|business\s+license|business\s+registration|filing\s+fee|card\s+fee)\b",
    re.I,
)
TAX_FEE_NONDEDUCTIBLE_RE = re.compile(
    r"\b(?:irs|eftps|1040|income\s+tax|estimated\s+tax|est\s+tax|taxpymt|ftb)\b",
    re.I,
)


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


def _cents_to_float(cents: int) -> float:
    return float((Decimal(cents) / Decimal("100")).quantize(Decimal("0.01")))


def _fmt_cents(cents: int) -> str:
    return f"{cents / 100:.2f}"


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


def _parse_json_strict(raw_text: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, ['FIX: Output is empty. Output one raw JSON object: {"transactions": [...]}.']
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences (```). Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` with no prose before or after."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def render_expense_json(raw_text: str, input_text: str) -> tuple[str | None, list[str]]:
    data, fixes = _parse_json_strict(raw_text)
    if data is None:
        return None, fixes

    if set(data.keys()) != {"transactions"}:
        missing = sorted({"transactions"} - set(data.keys()))
        extra = sorted(set(data.keys()) - {"transactions"})
        msg_parts: list[str] = []
        if missing:
            msg_parts.append(f"missing key(s): {', '.join(missing)}")
        if extra:
            msg_parts.append(f"unexpected key(s): {', '.join(extra)}")
        return None, [
            f"FIX: Top-level JSON must have ONLY the key `transactions` ({'; '.join(msg_parts)}). "
            "Do not output totals yourself."
        ]

    raw_txs = data["transactions"]
    if not isinstance(raw_txs, list) or len(raw_txs) == 0:
        return None, ["FIX: `transactions` must be a non-empty JSON array."]

    csv_rows, statement_total_cents, csv_errors = _parse_statement_csv(input_text)
    if csv_errors:
        return None, csv_errors

    student_by_id: dict[str, dict[str, Any]] = {}
    dup_ids: list[str] = []
    for idx, item in enumerate(raw_txs, start=1):
        if not isinstance(item, dict):
            fixes.append(f"FIX: transactions[{idx}] must be a JSON object.")
            continue
        missing = sorted(REQUIRED_STUDENT_TX_KEYS - set(item.keys()))
        extra = sorted(set(item.keys()) - (REQUIRED_STUDENT_TX_KEYS | OPTIONAL_STUDENT_TX_KEYS))
        if missing or extra:
            fixes.append(
                f"FIX: transactions[{idx}] must have exact keys id, category, tax_deductible (optional kind) "
                f"(missing={missing}, extra={extra})."
            )
            continue
        tx_id = item["id"]
        if not isinstance(tx_id, str) or not tx_id.strip():
            fixes.append(f"FIX: transactions[{idx}].id must be a non-empty string.")
            continue
        tx_id = tx_id.strip()
        if tx_id in student_by_id:
            dup_ids.append(tx_id)
            continue

        cat = item["category"]
        if not isinstance(cat, str) or cat not in ALLOWED_CATEGORY_SET:
            fixes.append(
                f"FIX: Row {tx_id!r} has invalid category {cat!r}. "
                f"Allowed categories: {', '.join(ALLOWED_CATEGORIES)}."
            )
            continue

        ded = item["tax_deductible"]
        if not isinstance(ded, bool):
            fixes.append(
                f"FIX: Row {tx_id!r} field `tax_deductible` must be JSON boolean `true` or `false`, got {ded!r}."
            )
            continue

        student_by_id[tx_id] = {"id": tx_id, "category": cat, "tax_deductible": ded}

    if dup_ids:
        fixes.append(f"FIX: Duplicate transaction id(s): {', '.join(sorted(set(dup_ids)))}.")

    csv_ids = [r["id"] for r in csv_rows]
    csv_id_set = set(csv_ids)
    if not fixes:
        unknown_ids = sorted(set(student_by_id.keys()) - csv_id_set)
        missing_ids = [cid for cid in csv_ids if cid not in student_by_id]
        if unknown_ids:
            fixes.append(f"FIX: Unknown transaction id(s) not in CSV: {', '.join(unknown_ids)}.")
        if missing_ids:
            fixes.append(f"FIX: Missing transaction id(s) from CSV: {', '.join(missing_ids)}.")

    if fixes:
        return None, fixes

    cat_cents: dict[str, int] = {cat: 0 for cat in ALLOWED_CATEGORIES}
    ded_cents = 0
    non_ded_cents = 0
    total_cents = 0
    rendered_txs: list[dict[str, Any]] = []

    for row in csv_rows:
        tx_id = row["id"]
        amt_cents = row["amount_cents"]
        choice = student_by_id[tx_id]
        cat = choice["category"]
        ded = choice["tax_deductible"]
        if cat == "groceries_personal":
            ded = False
        elif cat in ALWAYS_DEDUCTIBLE_CATEGORIES:
            ded = True
        elif cat == "taxes_fees":
            rtext = row.get("row_text", "")
            if TAX_FEE_DEDUCTIBLE_RE.search(rtext) and not TAX_FEE_NONDEDUCTIBLE_RE.search(rtext):
                ded = True
            elif TAX_FEE_NONDEDUCTIBLE_RE.search(rtext) and not TAX_FEE_DEDUCTIBLE_RE.search(rtext):
                ded = False

        cat_cents[cat] += amt_cents
        if ded:
            ded_cents += amt_cents
        else:
            non_ded_cents += amt_cents
        total_cents += amt_cents

        rendered_txs.append(
            {
                "id": tx_id,
                "category": cat,
                "tax_deductible": ded,
                "amount": _cents_to_float(amt_cents),
            }
        )

    if statement_total_cents is not None and total_cents != statement_total_cents:
        return None, [
            f"FIX: CSV transaction sum ({_fmt_cents(total_cents)}) does not match printed Statement Total "
            f"({_fmt_cents(statement_total_cents)})."
        ]

    rendered_obj = {
        "transactions": rendered_txs,
        "category_totals": {cat: _cents_to_float(cat_cents[cat]) for cat in ALLOWED_CATEGORIES},
        "total_deductible": _cents_to_float(ded_cents),
        "total_non_deductible": _cents_to_float(non_ded_cents),
        "statement_total": _cents_to_float(total_cents),
    }
    return json.dumps(rendered_obj, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    if not args.case:
        _, fixes = _parse_json_strict(raw)
        if fixes:
            for line in fixes:
                print(line)
        else:
            print("FIX: Missing --case file containing the statement CSV input.")
        return 1

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    rendered, fixes = render_expense_json(raw, str(case.get("input", "")))
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
