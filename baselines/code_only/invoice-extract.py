#!/usr/bin/env python3
"""Pure-code heuristic baseline for `invoice-extract` / `receipt-extract` (0 LLM calls).

Uses only general regex/arithmetic extraction heuristics (no held-out fixture hardcoding)
plus deterministic missing-input detection for the send-back contract.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def _parse_amount(token: str) -> float:
    return float(Decimal(token.replace(",", "").strip()))


def _extract_currency(text: str) -> str | None:
    if "C$" in text or re.search(r"\bCAD\b", text):
        return "CAD"
    if "£" in text or re.search(r"\bGBP\b", text):
        return "GBP"
    if "€" in text or re.search(r"\bEUR\b", text):
        return "EUR"
    if "$" in text or re.search(r"\bUSD\b", text):
        return "USD"
    for code in ("AUD", "JPY", "CHF"):
        if re.search(rf"\b{code}\b", text):
            return code
    return None


def _extract_date(text: str, currency: str | None) -> str | None:
    m_iso = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    if m_iso:
        return f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)}"

    m_dot = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", text)
    if m_dot:
        d, mo, y = int(m_dot.group(1)), int(m_dot.group(2)), int(m_dot.group(3))
        try:
            return datetime(y, mo, d).strftime("%Y-%m-%d")
        except ValueError:
            pass

    m_slash = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
    if m_slash:
        a, b, y = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
        eu_hint = currency in {"EUR", "GBP"} or bool(re.search(r"\b(?:VAT|London|UK|Berlin|Germany|Datum)\b", text, re.I))
        if eu_hint or a > 12:
            d, mo = a, b
        else:
            mo, d = a, b
        try:
            return datetime(y, mo, d).strftime("%Y-%m-%d")
        except ValueError:
            pass

    m_named = re.search(
        r"\b(Jan|January|Feb|February|Mar|March|Apr|April|May|Jun|June|Jul|July|Aug|August|Sep|Sept|September|Oct|October|Nov|November|Dec|December)\.?\s+(\d{1,2}),?\s+(\d{4})\b",
        text,
        re.I,
    )
    if m_named:
        mo = MONTHS[m_named.group(1).lower()]
        d, y = int(m_named.group(2)), int(m_named.group(3))
        try:
            return datetime(y, mo, d).strftime("%Y-%m-%d")
        except ValueError:
            pass

    return None


def _extract_invoice_number(text: str) -> str | None:
    m = re.search(
        r"(?i)\b(?:invoice|inv|receipt|check|chk|order|statement|work\s*order|rechnung)\s*(?:#|no\.?|nr\.?|id)?\s*[:#]?\s*([A-Z]{2,5}-[0-9A-Z-]+)\b",
        text,
    )
    if m:
        return m.group(1)
    m2 = re.search(r"\b((?:INV|CHK|UK|BK|CA|MED|EU|SVC|SUB|ORD|DE)-[0-9A-Z-]+)\b", text)
    if m2:
        return m2.group(1)
    return None


def _extract_items(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    # Pattern 1: "2 x Desc @ $14.50 = $29.00" or "6 hrs Desc @ $175.00 = $1,050.00" or "2 Desc @ $18.50 .... $37.00"
    p_at = re.compile(
        r"^\s*(?:-\s*)?(\d+(?:\.\d+)?)\s*(?:x|hrs?)?\s+(.+?)\s*@\s*(?:C\$|[$£€])?(\d{1,3}(?:,\d{3})*(?:\.\d{2}))\s*(?:=|\.+|\s)+\s*(?:C\$|[$£€])?(\d{1,3}(?:,\d{3})*(?:\.\d{2}))\s*$",
        re.I,
    )
    # Pattern 2: "- Desc (qty 3, $25.00 ea) .... $75.00"
    p_qty = re.compile(
        r"^\s*-\s*(.+?)\s*\(qty\s+(\d+(?:\.\d+)?)\s*,\s*(?:C\$|[$£€])?(\d{1,3}(?:,\d{3})*(?:\.\d{2}))(?:\s*ea)?\)\s*\.+\s*(?:C\$|[$£€])?(\d{1,3}(?:,\d{3})*(?:\.\d{2}))\s*$",
        re.I,
    )
    # Pattern 3: "1 x Desc ($84.00) = $84.00"
    p_paren = re.compile(
        r"^\s*(\d+(?:\.\d+)?)\s*x\s+(.+?)\s*\((?:C\$|[$£€])?(\d{1,3}(?:,\d{3})*(?:\.\d{2}))(?:\s*ea)?\)\s*=\s*(?:C\$|[$£€])?(\d{1,3}(?:,\d{3})*(?:\.\d{2}))\s*$",
        re.I,
    )
    for ln in lines:
        for pat, order in ((p_at, "qdu"), (p_paren, "qdu"), (p_qty, "dqu")):
            m = pat.match(ln)
            if m:
                if order == "qdu":
                    qty = float(m.group(1))
                    qty_val: int | float = int(qty) if qty.is_integer() else qty
                    desc = m.group(2).strip()
                    unit = _parse_amount(m.group(3))
                    line_tot = _parse_amount(m.group(4))
                else:
                    desc = m.group(1).strip()
                    qty = float(m.group(2))
                    qty_val = int(qty) if qty.is_integer() else qty
                    unit = _parse_amount(m.group(3))
                    line_tot = _parse_amount(m.group(4))
                items.append(
                    {
                        "description": desc,
                        "qty": qty_val,
                        "unit_price": unit,
                        "line_total": line_tot,
                    }
                )
                break
    return items


def _extract_labeled_amount(lines: list[str], label_re: str) -> float | None:
    pat = re.compile(rf"^\s*(?:{label_re})\b[^\n]*?[-−]?\s*(?:C\$|[$£€])?(\d{{1,3}}(?:,\d{{3}})*(?:\.\d{{2}}))\b", re.I)
    for ln in lines:
        m = pat.match(ln)
        if m:
            return _parse_amount(m.group(1))
    return None


def solve(raw_input: str, *, include_sendback: bool = False) -> str:
    text = str(raw_input)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    currency = _extract_currency(text)
    inv_no = _extract_invoice_number(text)
    dt = _extract_date(text, currency)
    items = _extract_items(lines)
    total = _extract_labeled_amount(
        lines,
        r"grand\s+total|total\s+due|total\s+paid|total\s+charged|patient\s+total|amount\s+due|amount\s+paid|balance\s+due|total",
    )

    if include_sendback:
        missing: list[str] = []
        if not inv_no:
            missing.append("invoice.invoice_number")
        if not dt:
            missing.append("invoice.date")
        if not currency:
            missing.append("invoice.currency")
        if not items:
            missing.append("invoice.items")
        if total is None:
            missing.append("invoice.total")
        if missing:
            return json.dumps(
                {
                    "status": "needs_more_data",
                    "missing": sorted(missing),
                    "reason": f"Missing required invoice fields: {', '.join(sorted(missing))}.",
                },
                ensure_ascii=False,
            )

    vendor = lines[0] if lines else ""
    subtotal = _extract_labeled_amount(lines, r"sub-?total")
    if subtotal is None and items:
        subtotal = round(sum(float(i["line_total"]) for i in items), 2)
    tax = _extract_labeled_amount(lines, r"sales\s+tax|vat|hst|gst|tax")
    discount = _extract_labeled_amount(
        lines,
        r"(?:[a-z0-9]+\s+){0,3}(?:discount|credit|coupon|rebate)",
    )

    out = {
        "vendor": vendor,
        "invoice_number": inv_no,
        "date": dt or "",
        "currency": currency or "",
        "items": items,
        "subtotal": subtotal if subtotal is not None else 0.0,
        "tax": tax if tax is not None else 0.0,
        "discount": discount if discount is not None else 0.0,
        "total": total if total is not None else 0.0,
    }
    return json.dumps(out, ensure_ascii=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--include-sendback", action="store_true")
    args = ap.parse_args()
    case: dict[str, Any] = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(str(case["input"]), include_sendback=args.include_sendback))
    return 0


if __name__ == "__main__":
    sys.exit(main())
