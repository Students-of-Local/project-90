#!/usr/bin/env python3
"""Deterministic two-layer checker for the invoice-extract Project 90 skill.

Layer 1 (`runtime`): checks ONLY case["input"] and candidate output (JSON schema,
ISO date, ISO currency, exact cent-level math reconciliation, and total groundedness).
Layer 2 (`grade`):   runs Layer 1 + hidden ground-truth assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

REQUIRED_TOP_KEYS = {
    "vendor",
    "invoice_number",
    "date",
    "currency",
    "items",
    "subtotal",
    "tax",
    "discount",
    "total",
}
REQUIRED_ITEM_KEYS = {"description", "qty", "unit_price", "line_total"}
ALLOWED_CURRENCIES = {"USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF"}
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _to_cents(val: Any, label: str, fixes: list[str]) -> int | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        fixes.append(f"FIX: `{label}` must be a JSON number (not string/null/bool), got {val!r}.")
        return None
    try:
        dec = Decimal(str(val))
    except InvalidOperation:
        fixes.append(f"FIX: `{label}` is not a valid decimal number: {val!r}.")
        return None
    cents = int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return cents


def _fmt_cents(cents: int) -> str:
    return f"{cents / 100:.2f}"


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


def _total_present_in_input(input_text: str, total_cents: int) -> bool:
    """Verify the extracted grand total actually appears in the raw invoice text."""
    # Extract all decimal/integer monetary numbers from raw text (e.g., 1,000.00 -> 100000 cents)
    tokens = re.findall(r"\b\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?\b|\b\d+(?:\.\d{1,2})?\b", input_text)
    seen_cents: set[int] = set()
    for tok in tokens:
        cleaned = tok.replace(",", "")
        try:
            d = Decimal(cleaned)
            seen_cents.add(int((d * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
        except InvalidOperation:
            continue
    return total_cents in seen_cents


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

    vendor = data["vendor"]
    if not isinstance(vendor, str) or not vendor.strip():
        fixes.append("FIX: `vendor` must be a non-empty string.")

    inv_no = data["invoice_number"]
    if inv_no is not None:
        if not isinstance(inv_no, str) or not inv_no.strip():
            fixes.append("FIX: `invoice_number` must be a non-empty string or `null` if absent.")
        else:
            inv_clean = inv_no.strip()
            if inv_clean == data["date"] or re.fullmatch(r"\d{4}[-/.]\d{2}[-/.]\d{2}|\d{2}[-/.]\d{2}[-/.]\d{4}", inv_clean):
                fixes.append(
                    f"FIX: `invoice_number` ({inv_clean!r}) is a date, not an invoice ID. "
                    "If no invoice/receipt/order/check ID is printed, set `\"invoice_number\": null`."
                )
            elif inv_clean not in input_text:
                fixes.append(
                    f"FIX: `invoice_number` ({inv_clean!r}) does not appear in the receipt text. "
                    "Copy the exact printed ID or set `\"invoice_number\": null` if none exists."
                )

    date_str = data["date"]
    if not isinstance(date_str, str) or not ISO_DATE_RE.match(date_str):
        fixes.append(f"FIX: `date` must be ISO format `YYYY-MM-DD`, got {date_str!r}.")
    else:
        try:
            y, m, d = (int(p) for p in date_str.split("-"))
            date(y, m, d)
        except ValueError:
            fixes.append(f"FIX: `date` {date_str!r} is not a real calendar date (check month/day order).")

    currency = data["currency"]
    if not isinstance(currency, str) or currency not in ALLOWED_CURRENCIES:
        fixes.append(
            f"FIX: `currency` must be a 3-letter uppercase ISO code ({', '.join(sorted(ALLOWED_CURRENCIES))}), got {currency!r}."
        )

    items = data["items"]
    items_sum_cents = 0
    items_valid = True
    if not isinstance(items, list) or len(items) == 0:
        fixes.append("FIX: `items` must be a non-empty JSON array of line items.")
        items_valid = False
    else:
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                fixes.append(f"FIX: items[{idx}] must be an object.")
                items_valid = False
                continue
            imissing = sorted(REQUIRED_ITEM_KEYS - set(item.keys()))
            iextra = sorted(set(item.keys()) - REQUIRED_ITEM_KEYS)
            if imissing or iextra:
                fixes.append(
                    f"FIX: items[{idx}] must have exact keys description, qty, unit_price, line_total "
                    f"(missing={imissing}, extra={iextra})."
                )
                items_valid = False
                continue
            if not isinstance(item["description"], str) or not item["description"].strip():
                fixes.append(f"FIX: items[{idx}].description must be a non-empty string.")
                items_valid = False
            qty = item["qty"]
            if isinstance(qty, bool) or not isinstance(qty, (int, float)) or qty <= 0:
                fixes.append(f"FIX: items[{idx}].qty must be a positive number, got {qty!r}.")
                items_valid = False
                continue
            unit_cents = _to_cents(item["unit_price"], f"items[{idx}].unit_price", fixes)
            line_cents = _to_cents(item["line_total"], f"items[{idx}].line_total", fixes)
            if unit_cents is None or line_cents is None:
                items_valid = False
                continue
            expected_line = int(
                (Decimal(str(qty)) * Decimal(str(item["unit_price"])) * Decimal("100")).quantize(
                    Decimal("1"), rounding=ROUND_HALF_UP
                )
            )
            if expected_line != line_cents:
                fixes.append(
                    f"FIX: items[{idx}] math mismatch: qty ({qty}) * unit_price ({_fmt_cents(unit_cents)}) = "
                    f"{_fmt_cents(expected_line)}, but line_total is {_fmt_cents(line_cents)}."
                )
                items_valid = False
            items_sum_cents += line_cents

    sub_cents = _to_cents(data["subtotal"], "subtotal", fixes)
    tax_cents = _to_cents(data["tax"], "tax", fixes)
    disc_cents = _to_cents(data["discount"], "discount", fixes)
    tot_cents = _to_cents(data["total"], "total", fixes)

    if tax_cents is not None and tax_cents < 0:
        fixes.append("FIX: `tax` must be >= 0 (use a positive number).")
    if disc_cents is not None and disc_cents < 0:
        fixes.append("FIX: `discount` must be >= 0 (positive magnitude even if shown with a minus sign on the receipt).")
    if tot_cents is not None and tot_cents <= 0:
        fixes.append("FIX: `total` must be > 0.")

    if items_valid and sub_cents is not None and items_sum_cents != sub_cents:
        fixes.append(
            f"FIX: Sum of item line_totals is {_fmt_cents(items_sum_cents)}, but `subtotal` is {_fmt_cents(sub_cents)}. "
            "Check each line item and subtotal."
        )

    if sub_cents is not None and tax_cents is not None and disc_cents is not None and tot_cents is not None:
        calc_total = sub_cents + tax_cents - disc_cents
        if calc_total != tot_cents:
            fixes.append(
                f"FIX: Arithmetic mismatch: subtotal ({_fmt_cents(sub_cents)}) + tax ({_fmt_cents(tax_cents)}) "
                f"- discount ({_fmt_cents(disc_cents)}) = {_fmt_cents(calc_total)}, but `total` is {_fmt_cents(tot_cents)}."
            )

    if tot_cents is not None and not _total_present_in_input(input_text, tot_cents):
        fixes.append(
            f"FIX: `total` ({_fmt_cents(tot_cents)}) does not appear in the source invoice text. Re-read the printed total."
        )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    if exp["vendor_contains"].lower() not in data["vendor"].lower():
        errors.append(f"FAIL: vendor={data['vendor']!r} does not contain {exp['vendor_contains']!r}")

    if data["invoice_number"] != exp["invoice_number"]:
        errors.append(f"FAIL: invoice_number={data['invoice_number']!r} expected {exp['invoice_number']!r}")

    if data["date"] != exp["date"]:
        errors.append(f"FAIL: date={data['date']!r} expected {exp['date']!r}")

    if data["currency"] != exp["currency"]:
        errors.append(f"FAIL: currency={data['currency']!r} expected {exp['currency']!r}")

    if len(data["items"]) != exp["item_count"]:
        errors.append(f"FAIL: item_count={len(data['items'])} expected {exp['item_count']}")

    for field in ("subtotal", "tax", "discount", "total"):
        got_c = _to_cents(data[field], field, [])
        exp_c = _to_cents(exp[field], field, [])
        if got_c != exp_c:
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
