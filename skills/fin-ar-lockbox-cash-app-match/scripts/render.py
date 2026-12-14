#!/usr/bin/env python3
"""Render a copied accounts-receivable task card into its canonical report JSON."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from itertools import combinations
from pathlib import Path
from typing import Any

TASK_IDS = (
    "fin-ar-lockbox-cash-app-match",
    "fin-ar-shortpay-reason-coding",
    "fin-ar-credit-memo-tax-calc",
    "fin-ar-unearned-discount-claw",
    "fin-ar-dunning-tier-queue-gen",
    "fin-ar-cecl-rollrate-allowance",
    "fin-ar-bad-debt-writeoff-recov",
    "fin-ar-unapplied-cash-fifo-map",
    "fin-ar-credit-limit-order-hold",
    "fin-ar-dso-countback-monthly",
)
TASK_SET = set(TASK_IDS)
CARD_KEYS = {"task_id", "as_of_date", "entity", "params", "records"}
CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_ITEMS = 80
MAX_LINE_CHARS = 500
MAX_ID_CHARS = 64

MONEY_RE = re.compile(r"^[+-]?\d+(?:\.\d{1,2})?$")
RATE_RE = re.compile(r"^[+-]?\d+(?:\.\d{1,4})?$")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])$")


class CardError(ValueError):
    """The copied card cannot be rendered; the student must re-emit the whole card."""


def _fail(message: str) -> None:
    raise CardError("FIX: " + message)


def _reject_constant(name: str) -> Any:
    raise ValueError("non-finite constant")


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key")
        out[key] = value
    return out


def _strict_loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)


def _has_control(text: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in text)


def parse_card(raw: str) -> dict[str, Any]:
    text = (raw or "").strip("\ufeff").strip()
    if not text:
        _fail("The reply is empty. Output one JSON card object.")
    try:
        data = _strict_loads(text)
    except (ValueError, json.JSONDecodeError):
        _fail("The reply is not one valid JSON object.")
    if not isinstance(data, dict):
        _fail("The card must be a JSON object.")
    if set(data.keys()) != CARD_KEYS or len(data.keys()) != len(CARD_KEYS):
        _fail("The card must have exactly the keys task_id, as_of_date, entity, params, records.")
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in TASK_SET:
        _fail("task_id must be one exact id from the task table.")
    as_of = data["as_of_date"]
    if not isinstance(as_of, str) or not DATE_RE.fullmatch(as_of.strip()):
        _fail("as_of_date must be copied as YYYY-MM-DD.")
    try:
        date.fromisoformat(as_of.strip())
    except ValueError:
        _fail("as_of_date is not a real calendar date.")
    entity = data["entity"]
    if not isinstance(entity, str):
        _fail("entity must be one copied text value.")
    entity = entity.strip()
    if not entity or len(entity) > 160 or _has_control(entity):
        _fail("entity must be one non-empty copied line.")
    params = data["params"]
    records = data["records"]
    for label, value in (("params", params), ("records", records)):
        if not isinstance(value, list):
            _fail(f"{label} must be an array of copied lines.")
        if len(value) > MAX_ITEMS:
            _fail(f"{label} has too many lines.")
        for line in value:
            if not isinstance(line, str):
                _fail(f"Every {label} entry must be one copied line string.")
            if not line.strip() or len(line) > MAX_LINE_CHARS or _has_control(line):
                _fail(f"Every {label} entry must be one non-empty copied line.")
    if not records:
        _fail("records must contain at least one RECORD line.")
    return {
        "task_id": task_id,
        "as_of_date": as_of.strip(),
        "entity": entity,
        "params": list(params),
        "records": list(records),
    }


def _parse_items(items: list[str], label: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for index, raw in enumerate(items, start=1):
        pairs: dict[str, str] = {}
        parts = raw.split("|")
        for part in parts:
            chunk = part.strip()
            if not chunk:
                _fail(f"{label} line {index} has an empty field.")
            if "=" not in chunk:
                _fail(f"{label} line {index} needs key=value fields.")
            key, value = chunk.split("=", 1)
            key = key.strip().lower()
            value = value.strip()
            if not key or not value:
                _fail(f"{label} line {index} has an empty key or value.")
            if key in pairs:
                _fail(f"{label} line {index} repeats a key.")
            pairs[key] = value
        if not pairs:
            _fail(f"{label} line {index} is empty.")
        rows.append(pairs)
    return rows


def _params(card: dict[str, Any]) -> dict[str, str]:
    rows = _parse_items(card["params"], "PARAM")
    out: dict[str, str] = {}
    for row in rows:
        for key, value in row.items():
            if key in out:
                _fail("PARAM repeats a key.")
            out[key] = value
    return out


def _req(row: dict[str, str], key: str, label: str) -> str:
    value = row.get(key, "").strip()
    if not value:
        _fail(f"{label} line is missing {key}=.")
    return value


def _optional(row: dict[str, str], key: str) -> str:
    return row.get(key, "").strip()


def _clean_id(raw: str, label: str) -> str:
    value = raw.strip()
    if not ID_RE.fullmatch(value) or len(value) > MAX_ID_CHARS:
        _fail(f"{label} is not a valid identifier.")
    return value


def _parse_date(raw: str, label: str) -> date:
    value = raw.strip()
    if not DATE_RE.fullmatch(value):
        _fail(f"{label} must be YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        _fail(f"{label} is not a real calendar date.")


def _money(raw: str, label: str) -> Decimal:
    value = raw.strip().replace("$", "").replace(",", "")
    negative = value.startswith("(") and value.endswith(")")
    if negative:
        value = value[1:-1]
    if not MONEY_RE.fullmatch(value):
        _fail(f"{label} must be an exact money value.")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        _fail(f"{label} must be an exact money value.")
    if negative:
        amount = -amount
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _pct(raw: str, label: str, *, low: Decimal, high: Decimal) -> Decimal:
    value = raw.strip().replace("%", "").strip()
    if not RATE_RE.fullmatch(value):
        _fail(f"{label} must be an exact percentage.")
    try:
        rate = Decimal(value)
    except InvalidOperation:
        _fail(f"{label} must be an exact percentage.")
    if rate < low or rate > high:
        _fail(f"{label} is outside the allowed range.")
    return rate


def _integer(raw: str, label: str, *, low: int, high: int) -> int:
    value = raw.strip()
    if not re.fullmatch(r"[+-]?\d+", value):
        _fail(f"{label} must be a whole number.")
    number = int(value)
    if number < low or number > high:
        _fail(f"{label} is outside the allowed range.")
    return number


def _yes_no(raw: str, label: str) -> bool:
    value = raw.strip().lower()
    if value == "yes":
        return True
    if value == "no":
        return False
    _fail(f"{label} must be yes or no.")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _money_str(value: Decimal) -> str:
    amount = _q2(value)
    if amount == 0:
        amount = ZERO
    return f"{amount:.2f}"


def _rate_str(value: Decimal) -> str:
    if value == 0:
        return "0"
    return format(value.normalize(), "f")


def _days_str(value: Decimal) -> str:
    return f"{_q2(value):.2f}"


def _sum(values: list[Decimal]) -> Decimal:
    total = ZERO
    for value in values:
        total += value
    return total


def _journal(account: str, name: str, debit: Decimal, credit: Decimal) -> dict[str, str]:
    return {
        "account": account,
        "name": name,
        "debit": _money_str(debit),
        "credit": _money_str(credit),
    }


# --------------------------------------------------------------------------- task 1


def solve_lockbox(card: dict[str, Any]) -> dict[str, Any]:
    """Apply lockbox payments to open invoices by id or subset sum."""
    _params(card)
    rows = _parse_items(card["records"], "RECORD")
    invoices: dict[str, dict[str, Any]] = {}
    invoice_order: list[str] = []
    payments: list[dict[str, Any]] = []
    payment_ids: set[str] = set()
    for row in rows:
        kind = _req(row, "type", "RECORD").lower()
        if kind == "invoice":
            invoice_id = _clean_id(_req(row, "id", "invoice"), "invoice id")
            amount = _money(_req(row, "amount", "invoice"), "invoice amount")
            if amount <= 0:
                _fail("invoice amount must be greater than zero.")
            if invoice_id in invoices:
                _fail("RECORD repeats an invoice id.")
            invoices[invoice_id] = {
                "invoice_id": invoice_id,
                "amount": amount,
                "applied": ZERO,
                "remaining": amount,
            }
            invoice_order.append(invoice_id)
        elif kind == "payment":
            payment_id = _clean_id(_req(row, "id", "payment"), "payment id")
            amount = _money(_req(row, "amount", "payment"), "payment amount")
            if amount <= 0:
                _fail("payment amount must be greater than zero.")
            if payment_id in payment_ids:
                _fail("RECORD repeats a payment id.")
            refs_raw = _optional(row, "ref")
            refs: list[str] = []
            if refs_raw:
                for part in refs_raw.split(","):
                    token = part.strip()
                    if token:
                        refs.append(_clean_id(token, "payment ref"))
                if len(refs) != len(set(refs)):
                    _fail("a payment ref repeats an invoice id.")
            payment_ids.add(payment_id)
            payments.append({"payment_id": payment_id, "amount": amount, "refs": refs})
        else:
            _fail("RECORD type must be invoice or payment.")
    if not invoice_order:
        _fail("at least one invoice record is required.")
    if not payments:
        _fail("at least one payment record is required.")

    output_payments: list[dict[str, Any]] = []
    for payment in payments:
        amount = payment["amount"]
        refs = payment["refs"]
        invoice_ids: list[str] = []
        applied = ZERO
        unapplied = ZERO
        short = ZERO
        status = "unapplied"
        if refs:
            for invoice_id in refs:
                if invoice_id not in invoices:
                    _fail("a payment ref names an unknown invoice.")
            target = _sum([invoices[i]["remaining"] for i in refs])
            left = amount
            for invoice_id in refs:
                invoice = invoices[invoice_id]
                take = min(invoice["remaining"], left)
                if take > 0:
                    invoice["remaining"] -= take
                    invoice["applied"] += take
                    left -= take
                if left == 0:
                    break
            applied = amount - left
            invoice_ids = list(refs)
            if amount > target:
                status = "overpay"
                unapplied = amount - target
                applied = target
            elif amount == target:
                status = "matched_exact" if len(refs) == 1 else "matched_subset"
            else:
                status = "short_pay"
                short = target - amount
        else:
            exact = [i for i in sorted(invoices) if invoices[i]["remaining"] == amount and invoices[i]["remaining"] > 0]
            chosen: list[str] | None = [exact[0]] if exact else None
            if chosen is None:
                open_ids = sorted(i for i in invoices if invoices[i]["remaining"] > 0)
                if len(open_ids) > 16:
                    _fail("too many open invoices for subset matching.")
                found: list[str] | None = None
                for size in range(1, len(open_ids) + 1):
                    for combo in combinations(open_ids, size):
                        total = _sum([invoices[i]["remaining"] for i in combo])
                        if total == amount:
                            found = list(combo)
                            break
                    if found is not None:
                        break
                chosen = found
            if chosen is not None:
                left = amount
                for invoice_id in chosen:
                    invoice = invoices[invoice_id]
                    take = min(invoice["remaining"], left)
                    if take > 0:
                        invoice["remaining"] -= take
                        invoice["applied"] += take
                        left -= take
                    if left == 0:
                        break
                applied = amount
                status = "matched_exact" if len(chosen) == 1 else "matched_subset"
                invoice_ids = list(chosen)
            else:
                unapplied = amount
        output_payments.append(
            {
                "payment_id": payment["payment_id"],
                "amount": _money_str(amount),
                "status": status,
                "applied": _money_str(applied),
                "unapplied": _money_str(unapplied),
                "short": _money_str(short),
                "invoice_ids": invoice_ids,
            }
        )

    output_invoices: list[dict[str, Any]] = []
    for invoice_id in invoice_order:
        invoice = invoices[invoice_id]
        balance = invoice["remaining"]
        output_invoices.append(
            {
                "invoice_id": invoice_id,
                "amount": _money_str(invoice["amount"]),
                "applied": _money_str(invoice["applied"]),
                "balance": _money_str(balance),
                "status": "paid" if balance == 0 else "open",
            }
        )

    payment_total = _sum([Decimal(p["amount"]) for p in output_payments])
    applied_total = _sum([Decimal(p["applied"]) for p in output_payments])
    unapplied_total = _sum([Decimal(p["unapplied"]) for p in output_payments])
    short_total = _sum([Decimal(p["short"]) for p in output_payments])
    invoice_total = _sum([Decimal(i["amount"]) for i in output_invoices])
    invoice_applied = _sum([Decimal(i["applied"]) for i in output_invoices])
    invoice_open = _sum([Decimal(i["balance"]) for i in output_invoices])
    if applied_total != invoice_applied:
        _fail("payment applications do not tie to invoice applications.")
    if invoice_total != invoice_applied + invoice_open:
        _fail("invoice amounts do not tie to applied and open balances.")
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "payments": output_payments,
        "invoices": output_invoices,
        "totals": {
            "payment_total": _money_str(payment_total),
            "applied_total": _money_str(applied_total),
            "unapplied_total": _money_str(unapplied_total),
            "short_total": _money_str(short_total),
            "invoice_total": _money_str(invoice_total),
            "invoice_open_total": _money_str(invoice_open),
            "shortpay_count": sum(1 for p in output_payments if p["status"] == "short_pay"),
        },
        "proof": [
            f"payments {_money_str(payment_total)} = applied {_money_str(applied_total)} + unapplied {_money_str(unapplied_total)}",
            f"invoices {_money_str(invoice_total)} = applied {_money_str(invoice_applied)} + open {_money_str(invoice_open)}",
        ],
    }


# --------------------------------------------------------------------------- task 2

SHORTPAY_GL = {
    "PROMO": ("trade_promo", "5100", "Trade Promotion"),
    "FREIGHT": ("freight_claim", "5200", "Freight Claim"),
    "DISPUTE": ("pricing_dispute", "5300", "Pricing Dispute"),
}
SHORTPAY_OTHER = ("unresolved_deduction", "5400", "Unresolved Deduction")
SHORTPAY_WRITEOFF = ("small_balance_writeoff", "6100", "Small Balance Writeoff")
SHORTPAY_NONE = ("no_deduction", "0000", "No Deduction")


def solve_shortpay(card: dict[str, Any]) -> dict[str, Any]:
    """Code invoice short payments into deduction categories and GL journal splits."""
    params = _params(card)
    threshold = _money(_req(params, "writeoff_threshold", "PARAM"), "writeoff threshold")
    if threshold < 0:
        _fail("writeoff threshold must not be negative.")
    rows = _parse_items(card["records"], "RECORD")
    invoices: dict[str, dict[str, Any]] = {}
    invoice_order: list[str] = []
    remittances: list[dict[str, Any]] = []
    for row in rows:
        kind = _req(row, "type", "RECORD").lower()
        if kind == "invoice":
            invoice_id = _clean_id(_req(row, "id", "invoice"), "invoice id")
            amount = _money(_req(row, "amount", "invoice"), "invoice amount")
            if amount <= 0:
                _fail("invoice amount must be greater than zero.")
            if invoice_id in invoices:
                _fail("RECORD repeats an invoice id.")
            invoices[invoice_id] = {"amount": amount}
            invoice_order.append(invoice_id)
        elif kind == "remittance":
            remittance_id = _clean_id(_req(row, "id", "remittance"), "remittance id")
            invoice_id = _clean_id(_req(row, "invoice", "remittance"), "remittance invoice")
            paid = _money(_req(row, "paid", "remittance"), "remittance paid")
            code = _optional(row, "code").upper()
            if paid <= 0:
                _fail("remittance paid must be greater than zero.")
            if code and code not in {"PROMO", "FREIGHT", "DISPUTE", "OTHER"}:
                _fail("remittance code must be PROMO, FREIGHT, DISPUTE, OTHER, or blank.")
            remittances.append({"id": remittance_id, "invoice": invoice_id, "paid": paid, "code": code})
        else:
            _fail("RECORD type must be invoice or remittance.")
    if not invoice_order or not remittances:
        _fail("invoice and remittance records are both required.")
    seen_remittance: set[str] = set()
    seen_invoice: set[str] = set()
    lines: list[dict[str, Any]] = []
    gl_totals: dict[str, Decimal] = {}
    paid_total = ZERO
    short_total = ZERO
    invoice_total = ZERO
    for item in remittances:
        if item["id"] in seen_remittance:
            _fail("RECORD repeats a remittance id.")
        if item["invoice"] in seen_invoice:
            _fail("a second remittance names the same invoice.")
        if item["invoice"] not in invoices:
            _fail("a remittance names an unknown invoice.")
        seen_remittance.add(item["id"])
        seen_invoice.add(item["invoice"])
        amount = invoices[item["invoice"]]["amount"]
        paid = item["paid"]
        if paid > amount:
            _fail("remittance paid must not exceed the invoice amount.")
        short = amount - paid
        if short == 0:
            category, account, name = SHORTPAY_NONE
            status = "paid"
        elif short < threshold:
            category, account, name = SHORTPAY_WRITEOFF
            status = "written_off"
        else:
            category, account, name = SHORTPAY_GL.get(item["code"], SHORTPAY_OTHER)
            status = "open_dispute" if category == "pricing_dispute" else "open_balance"
        gl_amount = short if short > 0 else ZERO
        if gl_amount > 0:
            gl_totals[account] = gl_totals.get(account, ZERO) + gl_amount
        lines.append(
            {
                "remittance_id": item["id"],
                "invoice_id": item["invoice"],
                "invoice_amount": _money_str(amount),
                "paid": _money_str(paid),
                "short": _money_str(short),
                "category": category,
                "gl_account": account,
                "gl_name": name,
                "gl_amount": _money_str(gl_amount),
                "status": status,
            }
        )
        paid_total += paid
        short_total += short
        invoice_total += amount

    journal: list[dict[str, str]] = []
    if paid_total > 0:
        journal.append(_journal("1000", "Cash", paid_total, ZERO))
    for account in sorted(gl_totals):
        total = gl_totals[account]
        if total > 0:
            name = {
                "5100": "Trade Promotion",
                "5200": "Freight Claim",
                "5300": "Pricing Dispute",
                "5400": "Unresolved Deduction",
                "6100": "Small Balance Writeoff",
            }[account]
            journal.append(_journal(account, name, total, ZERO))
    journal.append(_journal("1200", "Accounts Receivable", ZERO, invoice_total))
    debit_total = _sum([Decimal(line["debit"]) for line in journal])
    credit_total = _sum([Decimal(line["credit"]) for line in journal])
    if debit_total != invoice_total or credit_total != invoice_total:
        _fail("the short-pay journal does not balance to the invoice total.")
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "writeoff_threshold": _money_str(threshold),
        "lines": lines,
        "journal_lines": journal,
        "totals": {
            "invoice_total": _money_str(invoice_total),
            "paid_total": _money_str(paid_total),
            "short_total": _money_str(short_total),
            "debit_total": _money_str(debit_total),
            "credit_total": _money_str(credit_total),
            "writeoff_count": sum(1 for line in lines if line["category"] == "small_balance_writeoff"),
            "dispute_count": sum(1 for line in lines if line["category"] == "pricing_dispute"),
            "by_gl": {account: _money_str(gl_totals[account]) for account in sorted(gl_totals)},
        },
        "proof": [
            f"invoices {_money_str(invoice_total)} = paid {_money_str(paid_total)} + short {_money_str(short_total)}",
            f"journal debits {_money_str(debit_total)} = credits {_money_str(credit_total)}",
        ],
    }


# --------------------------------------------------------------------------- task 3


def solve_credit_memo(card: dict[str, Any]) -> dict[str, Any]:
    """Build RMA credit memos with proportional tax reversal and restocking fee netting."""
    params = _params(card)
    fee_pct = _pct(_req(params, "restocking_fee_pct", "PARAM"), "restocking fee", low=Decimal("0"), high=Decimal("100"))
    rows = _parse_items(card["records"], "RECORD")
    invoices: dict[str, dict[str, Any]] = {}
    invoice_order: list[str] = []
    rmas: list[dict[str, Any]] = []
    for row in rows:
        kind = _req(row, "type", "RECORD").lower()
        if kind == "invoice":
            invoice_id = _clean_id(_req(row, "id", "invoice"), "invoice id")
            subtotal = _money(_req(row, "subtotal", "invoice"), "invoice subtotal")
            tax = _money(_req(row, "tax", "invoice"), "invoice tax")
            if subtotal <= 0 or tax < 0:
                _fail("invoice subtotal must be positive and tax must not be negative.")
            if invoice_id in invoices:
                _fail("RECORD repeats an invoice id.")
            invoices[invoice_id] = {"subtotal": subtotal, "tax": tax}
            invoice_order.append(invoice_id)
        elif kind == "rma":
            rma_id = _clean_id(_req(row, "id", "rma"), "rma id")
            invoice_id = _clean_id(_req(row, "invoice", "rma"), "rma invoice")
            sku = _req(row, "sku", "rma")
            qty = _integer(_req(row, "qty", "rma"), "rma qty", low=1, high=1_000_000)
            unit_price = _money(_req(row, "unit_price", "rma"), "rma unit price")
            if unit_price < 0:
                _fail("rma unit price must not be negative.")
            rmas.append({"id": rma_id, "invoice": invoice_id, "sku": sku, "qty": qty, "unit_price": unit_price})
        else:
            _fail("RECORD type must be invoice or rma.")
    if not invoice_order or not rmas:
        _fail("invoice and rma records are both required.")
    seen_rma: set[str] = set()
    memos: dict[str, dict[str, Any]] = {}
    memo_order: list[str] = []
    gross_by_invoice: dict[str, Decimal] = {}
    for item in rmas:
        if item["id"] in seen_rma:
            _fail("RECORD repeats an rma id.")
        seen_rma.add(item["id"])
        if item["invoice"] not in invoices:
            _fail("an rma names an unknown invoice.")
        invoice = invoices[item["invoice"]]
        gross = _q2(Decimal(item["qty"]) * item["unit_price"])
        tax_credit = _q2(gross * invoice["tax"] / invoice["subtotal"])
        fee = _q2(gross * fee_pct / Decimal("100"))
        net = gross + tax_credit - fee
        gross_by_invoice[item["invoice"]] = gross_by_invoice.get(item["invoice"], ZERO) + gross
        if item["invoice"] not in memos:
            memos[item["invoice"]] = {
                "memo_id": "CM-" + item["invoice"],
                "invoice_id": item["invoice"],
                "invoice_subtotal": _money_str(invoice["subtotal"]),
                "invoice_tax": _money_str(invoice["tax"]),
                "lines": [],
                "merchandise_credit": ZERO,
                "tax_credit": ZERO,
                "restocking_fee": ZERO,
                "net_credit": ZERO,
            }
            memo_order.append(item["invoice"])
        memo = memos[item["invoice"]]
        memo["lines"].append(
            {
                "rma_id": item["id"],
                "sku": item["sku"],
                "qty": item["qty"],
                "unit_price": _money_str(item["unit_price"]),
                "merchandise_credit": _money_str(gross),
                "tax_credit": _money_str(tax_credit),
                "restocking_fee": _money_str(fee),
                "net_credit": _money_str(net),
            }
        )
        memo["merchandise_credit"] += gross
        memo["tax_credit"] += tax_credit
        memo["restocking_fee"] += fee
        memo["net_credit"] += net
    for invoice_id in memo_order:
        if gross_by_invoice[invoice_id] > invoices[invoice_id]["subtotal"]:
            _fail("returned merchandise exceeds the invoice subtotal.")
    output_memos: list[dict[str, Any]] = []
    for invoice_id in memo_order:
        memo = memos[invoice_id]
        output_memos.append(
            {
                "memo_id": memo["memo_id"],
                "invoice_id": memo["invoice_id"],
                "invoice_subtotal": memo["invoice_subtotal"],
                "invoice_tax": memo["invoice_tax"],
                "lines": memo["lines"],
                "merchandise_credit": _money_str(memo["merchandise_credit"]),
                "tax_credit": _money_str(memo["tax_credit"]),
                "restocking_fee": _money_str(memo["restocking_fee"]),
                "net_credit": _money_str(memo["net_credit"]),
            }
        )
    merchandise_total = _sum([Decimal(m["merchandise_credit"]) for m in output_memos])
    tax_total = _sum([Decimal(m["tax_credit"]) for m in output_memos])
    fee_total = _sum([Decimal(m["restocking_fee"]) for m in output_memos])
    net_total = _sum([Decimal(m["net_credit"]) for m in output_memos])
    if net_total != merchandise_total + tax_total - fee_total:
        _fail("credit memo net totals do not tie to merchandise, tax, and fee.")
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "restocking_fee_pct": _rate_str(fee_pct),
        "credit_memos": output_memos,
        "totals": {
            "merchandise_total": _money_str(merchandise_total),
            "tax_total": _money_str(tax_total),
            "fee_total": _money_str(fee_total),
            "net_total": _money_str(net_total),
            "memo_count": len(output_memos),
            "line_count": sum(len(m["lines"]) for m in output_memos),
        },
        "proof": [
            f"net {_money_str(net_total)} = merchandise {_money_str(merchandise_total)} + tax {_money_str(tax_total)} - fee {_money_str(fee_total)}",
            "tax credits use each invoice tax divided by its subtotal, rounded once per rma line",
        ],
    }


# --------------------------------------------------------------------------- task 4


def solve_discount(card: dict[str, Any]) -> dict[str, Any]:
    """Test receipt dates against discount deadlines and list unearned clawbacks."""
    _params(card)
    rows = _parse_items(card["records"], "RECORD")
    invoices: dict[str, dict[str, Any]] = {}
    invoice_order: list[str] = []
    receipts: dict[str, dict[str, Any]] = {}
    for row in rows:
        kind = _req(row, "type", "RECORD").lower()
        if kind == "invoice":
            invoice_id = _clean_id(_req(row, "id", "invoice"), "invoice id")
            amount = _money(_req(row, "amount", "invoice"), "invoice amount")
            discount_pct = _pct(_req(row, "discount_pct", "invoice"), "discount percent", low=Decimal("0"), high=Decimal("100"))
            discount_days = _integer(_req(row, "discount_days", "invoice"), "discount days", low=0, high=365)
            invoice_date = _parse_date(_req(row, "invoice_date", "invoice"), "invoice date")
            if amount <= 0:
                _fail("invoice amount must be greater than zero.")
            if invoice_id in invoices:
                _fail("RECORD repeats an invoice id.")
            invoices[invoice_id] = {
                "amount": amount,
                "discount_pct": discount_pct,
                "discount_days": discount_days,
                "invoice_date": invoice_date,
            }
            invoice_order.append(invoice_id)
        elif kind == "receipt":
            receipt_id = _clean_id(_req(row, "id", "receipt"), "receipt id")
            invoice_id = _clean_id(_req(row, "invoice", "receipt"), "receipt invoice")
            amount = _money(_req(row, "amount", "receipt"), "receipt amount")
            received_date = _parse_date(_req(row, "received_date", "receipt"), "receipt date")
            if amount <= 0:
                _fail("receipt amount must be greater than zero.")
            if invoice_id in receipts:
                _fail("a second receipt names the same invoice.")
            receipts[invoice_id] = {"id": receipt_id, "amount": amount, "received_date": received_date}
        else:
            _fail("RECORD type must be invoice or receipt.")
    if not invoice_order:
        _fail("at least one invoice record is required.")
    output: list[dict[str, Any]] = []
    notices: list[dict[str, Any]] = []
    invoice_total = ZERO
    cash_total = ZERO
    authorized_total = ZERO
    clawback_total = ZERO
    balance_total = ZERO
    for invoice_id in invoice_order:
        if invoice_id not in receipts:
            _fail("every invoice needs one receipt record.")
        invoice = invoices[invoice_id]
        receipt = receipts[invoice_id]
        if receipt["received_date"] < invoice["invoice_date"]:
            _fail("a receipt date is before its invoice date.")
        if receipt["amount"] > invoice["amount"]:
            _fail("a receipt amount exceeds its invoice amount.")
        deadline = invoice["invoice_date"] + timedelta(days=invoice["discount_days"])
        discount = _q2(invoice["amount"] * invoice["discount_pct"] / Decimal("100"))
        discounted = invoice["amount"] - discount
        paid = receipt["amount"]
        authorized = ZERO
        clawback = ZERO
        days_late = 0
        if paid == invoice["amount"]:
            status = "paid_full"
        elif paid == discounted:
            if receipt["received_date"] <= deadline:
                status = "authorized_discount"
                authorized = discount
            else:
                status = "unearned_discount"
                clawback = discount
                days_late = (receipt["received_date"] - deadline).days
        elif paid < discounted:
            status = "short_pay"
        else:
            status = "partial_payment"
        balance = invoice["amount"] - paid - authorized
        if status == "unearned_discount":
            notices.append(
                {
                    "receipt_id": receipt["id"],
                    "invoice_id": invoice_id,
                    "amount": _money_str(clawback),
                    "days_late": days_late,
                }
            )
        output.append(
            {
                "receipt_id": receipt["id"],
                "invoice_id": invoice_id,
                "invoice_amount": _money_str(invoice["amount"]),
                "discount_pct": _rate_str(invoice["discount_pct"]),
                "discount_days": invoice["discount_days"],
                "invoice_date": invoice["invoice_date"].isoformat(),
                "deadline": deadline.isoformat(),
                "received_date": receipt["received_date"].isoformat(),
                "paid": _money_str(paid),
                "status": status,
                "authorized_discount": _money_str(authorized),
                "clawback": _money_str(clawback),
                "balance_due": _money_str(balance),
                "days_late": days_late,
            }
        )
        if status != "authorized_discount":
            authorized = ZERO
        invoice_total += invoice["amount"]
        cash_total += paid
        authorized_total += authorized
        clawback_total += clawback
        balance_total += balance
    if invoice_total != cash_total + authorized_total + balance_total:
        _fail("cash, authorized discounts, and balance due do not tie to the invoice total.")
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "receipts": output,
        "clawback_notices": notices,
        "totals": {
            "invoice_total": _money_str(invoice_total),
            "cash_total": _money_str(cash_total),
            "authorized_discount_total": _money_str(authorized_total),
            "clawback_total": _money_str(clawback_total),
            "balance_due_total": _money_str(balance_total),
            "unearned_count": len(notices),
        },
        "proof": [
            f"invoices {_money_str(invoice_total)} = cash {_money_str(cash_total)} + authorized {_money_str(authorized_total)} + balance due {_money_str(balance_total)}",
            f"clawbacks {_money_str(clawback_total)} are discounts taken after the printed deadline",
        ],
    }


# --------------------------------------------------------------------------- task 5

DUNNING_FLAGS = ("dispute", "legal_hold", "payment_plan")
DUNNING_ACTIONS = {
    "tier_15": ("friendly_letter", 1),
    "tier_30": ("email_and_call", 2),
    "tier_60": ("phone_call", 3),
    "tier_90": ("final_demand", 4),
}


def solve_dunning(card: dict[str, Any]) -> dict[str, Any]:
    """Assign 15/30/60/90 dunning tiers while suppressing held accounts."""
    _params(card)
    rows = _parse_items(card["records"], "RECORD")
    queue: list[dict[str, Any]] = []
    seen_accounts: set[str] = set()
    tier_balances = {"tier_15": ZERO, "tier_30": ZERO, "tier_60": ZERO, "tier_90": ZERO}
    total_balance = ZERO
    active_balance = ZERO
    suppressed_balance = ZERO
    queued_count = 0
    suppressed_count = 0
    for row in rows:
        if _req(row, "type", "RECORD").lower() != "account":
            _fail("RECORD type must be account.")
        account_id = _clean_id(_req(row, "id", "account"), "account id")
        if account_id in seen_accounts:
            _fail("RECORD repeats an account id.")
        seen_accounts.add(account_id)
        balance = _money(_req(row, "balance", "account"), "account balance")
        days = _integer(_req(row, "days_past_due", "account"), "days past due", low=0, high=100_000)
        if balance < 0:
            _fail("account balance must not be negative.")
        flags_raw = _optional(row, "flags")
        flags: list[str] = []
        if flags_raw and flags_raw.lower() != "none":
            for part in flags_raw.split(","):
                flag = part.strip().lower()
                if not flag:
                    continue
                if flag not in DUNNING_FLAGS:
                    _fail("account flags must be dispute, legal_hold, payment_plan, or none.")
                if flag not in flags:
                    flags.append(flag)
        reasons = [flag for flag in DUNNING_FLAGS if flag in flags]
        suppressed = bool(reasons)
        if days < 15:
            tier = "none"
            action = "no_action"
            level = 0
        elif days < 30:
            tier = "tier_15"
            action, level = DUNNING_ACTIONS[tier]
        elif days < 60:
            tier = "tier_30"
            action, level = DUNNING_ACTIONS[tier]
        elif days < 90:
            tier = "tier_60"
            action, level = DUNNING_ACTIONS[tier]
        else:
            tier = "tier_90"
            action, level = DUNNING_ACTIONS[tier]
        if suppressed:
            action = "suppressed"
            level = 0
        queue.append(
            {
                "account_id": account_id,
                "balance": _money_str(balance),
                "days_past_due": days,
                "tier": tier,
                "action": action,
                "level": level,
                "suppressed": suppressed,
                "suppress_reasons": reasons,
            }
        )
        total_balance += balance
        if suppressed:
            suppressed_balance += balance
            suppressed_count += 1
        else:
            active_balance += balance
            if tier in tier_balances:
                tier_balances[tier] += balance
            if level > 0:
                queued_count += 1
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "queue": queue,
        "totals": {
            "total_balance": _money_str(total_balance),
            "active_balance": _money_str(active_balance),
            "suppressed_balance": _money_str(suppressed_balance),
            "queued_count": queued_count,
            "suppressed_count": suppressed_count,
            "tier_totals": {name: _money_str(tier_balances[name]) for name in ("tier_15", "tier_30", "tier_60", "tier_90")},
        },
        "proof": [
            f"total {_money_str(total_balance)} = active {_money_str(active_balance)} + suppressed {_money_str(suppressed_balance)}",
            "tier boundaries are 15, 30, 60, and 90 days past due",
        ],
    }


# --------------------------------------------------------------------------- task 6

CECL_NAMES = ("Current", "30", "60", "90", "120+")


def _cecl_name(raw: str) -> str:
    value = raw.strip().lower().replace(" ", "")
    if value in {"current", "cur", "0"}:
        return "Current"
    if value in {"30", "31-60"}:
        return "30"
    if value in {"60", "61-90"}:
        return "60"
    if value in {"90", "91-120"}:
        return "90"
    if value in {"120+", "120plus", "121+", "over120"}:
        return "120+"
    _fail("bucket name must be Current, 30, 60, 90, or 120+.")


def solve_cecl(card: dict[str, Any]) -> dict[str, Any]:
    """Multiply aging buckets by loss rates, add the macro adjustment, and size the JE."""
    params = _params(card)
    existing = _money(_req(params, "existing_allowance", "PARAM"), "existing allowance")
    macro_pct = _pct(_req(params, "macro_adjustment_pct", "PARAM"), "macro adjustment", low=Decimal("-100"), high=Decimal("1000"))
    if existing < 0:
        _fail("existing allowance must not be negative.")
    rows = _parse_items(card["records"], "RECORD")
    buckets: dict[str, dict[str, Any]] = {}
    for row in rows:
        if _req(row, "type", "RECORD").lower() != "bucket":
            _fail("RECORD type must be bucket.")
        name = _cecl_name(_req(row, "name", "bucket"))
        balance = _money(_req(row, "balance", "bucket"), "bucket balance")
        rate = _pct(_req(row, "loss_rate_pct", "bucket"), "loss rate", low=Decimal("0"), high=Decimal("100"))
        if balance < 0:
            _fail("bucket balance must not be negative.")
        if name in buckets:
            _fail("RECORD repeats an aging bucket.")
        buckets[name] = {"balance": balance, "rate": rate}
    if set(buckets.keys()) != set(CECL_NAMES):
        _fail("all five aging buckets Current, 30, 60, 90, and 120+ are required.")
    output: list[dict[str, Any]] = []
    total_balance = ZERO
    base_total = ZERO
    macro_total = ZERO
    for name in CECL_NAMES:
        bucket = buckets[name]
        base = _q2(bucket["balance"] * bucket["rate"] / Decimal("100"))
        macro = _q2(base * macro_pct / Decimal("100"))
        required = base + macro
        output.append(
            {
                "name": name,
                "balance": _money_str(bucket["balance"]),
                "loss_rate_pct": _rate_str(bucket["rate"]),
                "base_reserve": _money_str(base),
                "macro_adjustment": _money_str(macro),
                "required_reserve": _money_str(required),
            }
        )
        total_balance += bucket["balance"]
        base_total += base
        macro_total += macro
    required_total = base_total + macro_total
    adjustment = required_total - existing
    journal: list[dict[str, str]] = []
    if adjustment > 0:
        direction = "increase"
        journal.append(_journal("6300", "Bad Debt Expense", adjustment, ZERO))
        journal.append(_journal("1290", "Allowance for Credit Losses", ZERO, adjustment))
    elif adjustment < 0:
        direction = "decrease"
        journal.append(_journal("1290", "Allowance for Credit Losses", -adjustment, ZERO))
        journal.append(_journal("6300", "Bad Debt Expense", ZERO, -adjustment))
    else:
        direction = "none"
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "macro_adjustment_pct": _rate_str(macro_pct),
        "existing_allowance": _money_str(existing),
        "buckets": output,
        "journal_lines": journal,
        "totals": {
            "total_balance": _money_str(total_balance),
            "base_reserve": _money_str(base_total),
            "macro_adjustment": _money_str(macro_total),
            "required_allowance": _money_str(required_total),
            "existing_allowance": _money_str(existing),
            "adjustment": _money_str(adjustment),
            "direction": direction,
        },
        "proof": [
            f"required {_money_str(required_total)} = base {_money_str(base_total)} + macro {_money_str(macro_total)}",
            f"adjustment {_money_str(adjustment)} = required {_money_str(required_total)} - existing {_money_str(existing)}",
        ],
    }


# --------------------------------------------------------------------------- task 7


def solve_writeoff(card: dict[str, Any]) -> dict[str, Any]:
    """Roll opening allowance, provision, approved writeoffs, and recoveries to ending."""
    params = _params(card)
    opening = _money(_req(params, "opening_allowance", "PARAM"), "opening allowance")
    provision = _money(_req(params, "provision", "PARAM"), "period provision")
    if opening < 0 or provision < 0:
        _fail("opening allowance and provision must not be negative.")
    rows = _parse_items(card["records"], "RECORD")
    running = opening + provision
    items: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    written: dict[str, Decimal] = {}
    recovered: dict[str, Decimal] = {}
    seen_writeoff_invoices: set[str] = set()
    seen_reference_ids: set[str] = set()
    writeoffs_total = ZERO
    recoveries_total = ZERO
    pending_total = ZERO
    for row in rows:
        kind = _req(row, "type", "RECORD").lower()
        amount = _money(_req(row, "amount", "RECORD"), "record amount")
        if amount <= 0:
            _fail("writeoff and recovery amounts must be greater than zero.")
        if kind == "writeoff":
            reference = _clean_id(_req(row, "id", "writeoff"), "writeoff id")
            invoice_id = _clean_id(_req(row, "invoice", "writeoff"), "invoice id")
            approved = _yes_no(_req(row, "approved", "writeoff"), "writeoff approved")
            if reference in seen_reference_ids:
                _fail("RECORD repeats a writeoff or recovery id.")
            seen_reference_ids.add(reference)
            if invoice_id in seen_writeoff_invoices:
                _fail("a second writeoff names the same invoice.")
            seen_writeoff_invoices.add(invoice_id)
            if approved:
                written[invoice_id] = amount
                recovered[invoice_id] = ZERO
                running -= amount
                writeoffs_total += amount
            else:
                pending.append({"writeoff_id": reference, "invoice_id": invoice_id, "amount": _money_str(amount)})
                pending_total += amount
                continue
        elif kind == "recovery":
            reference = _clean_id(_req(row, "id", "recovery"), "recovery id")
            invoice_id = _clean_id(_req(row, "invoice", "recovery"), "invoice id")
            if reference in seen_reference_ids:
                _fail("RECORD repeats a writeoff or recovery id.")
            seen_reference_ids.add(reference)
            if invoice_id not in written:
                _fail("a recovery must name an earlier approved writeoff invoice.")
            if recovered[invoice_id] + amount > written[invoice_id]:
                _fail("a recovery exceeds the written-off amount for its invoice.")
            recovered[invoice_id] += amount
            running += amount
            recoveries_total += amount
        else:
            _fail("RECORD type must be writeoff or recovery.")
        items.append(
            {
                "seq": len(items) + 1,
                "kind": kind,
                "reference_id": reference,
                "invoice_id": invoice_id,
                "amount": _money_str(amount),
                "applied": True,
                "running_balance": _money_str(running),
            }
        )
    if running < 0:
        _fail("the allowance rollforward ends below zero.")
    ending = running
    if opening + provision - writeoffs_total + recoveries_total != ending:
        _fail("the allowance rollforward does not tie.")
    journal: list[dict[str, str]] = []
    if provision > 0:
        journal.append(_journal("6300", "Bad Debt Expense", provision, ZERO))
        journal.append(_journal("1290", "Allowance for Doubtful Accounts", ZERO, provision))
    if writeoffs_total > 0:
        journal.append(_journal("1290", "Allowance for Doubtful Accounts", writeoffs_total, ZERO))
        journal.append(_journal("1200", "Accounts Receivable", ZERO, writeoffs_total))
    if recoveries_total > 0:
        journal.append(_journal("1000", "Cash", recoveries_total, ZERO))
        journal.append(_journal("1290", "Allowance for Doubtful Accounts", ZERO, recoveries_total))
    debit_total = _sum([Decimal(line["debit"]) for line in journal])
    credit_total = _sum([Decimal(line["credit"]) for line in journal])
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "rollforward": items,
        "pending_writeoffs": pending,
        "journal_lines": journal,
        "totals": {
            "opening_allowance": _money_str(opening),
            "provision": _money_str(provision),
            "writeoffs_total": _money_str(writeoffs_total),
            "recoveries_total": _money_str(recoveries_total),
            "ending_allowance": _money_str(ending),
            "pending_total": _money_str(pending_total),
            "item_count": len(items),
            "debit_total": _money_str(debit_total),
            "credit_total": _money_str(credit_total),
        },
        "proof": [
            f"ending {_money_str(ending)} = opening {_money_str(opening)} + provision {_money_str(provision)} - writeoffs {_money_str(writeoffs_total)} + recoveries {_money_str(recoveries_total)}",
            f"journal debits {_money_str(debit_total)} = credits {_money_str(credit_total)}",
        ],
    }


# --------------------------------------------------------------------------- task 8


def solve_fifo(card: dict[str, Any]) -> dict[str, Any]:
    """Clear on-account credits against the oldest undisputed invoices per customer."""
    _params(card)
    rows = _parse_items(card["records"], "RECORD")
    credits: list[dict[str, Any]] = []
    invoices: list[dict[str, Any]] = []
    for row in rows:
        kind = _req(row, "type", "RECORD").lower()
        if kind == "credit":
            credit_id = _clean_id(_req(row, "id", "credit"), "credit id")
            customer = _clean_id(_req(row, "customer", "credit"), "credit customer")
            amount = _money(_req(row, "amount", "credit"), "credit amount")
            when = _parse_date(_req(row, "date", "credit"), "credit date")
            if amount <= 0:
                _fail("credit amount must be greater than zero.")
            credits.append({"id": credit_id, "customer": customer, "amount": amount, "date": when, "applied": ZERO})
        elif kind == "invoice":
            invoice_id = _clean_id(_req(row, "id", "invoice"), "invoice id")
            customer = _clean_id(_req(row, "customer", "invoice"), "invoice customer")
            amount = _money(_req(row, "amount", "invoice"), "invoice amount")
            when = _parse_date(_req(row, "date", "invoice"), "invoice date")
            disputed = _yes_no(_optional(row, "disputed") or "no", "invoice disputed")
            if amount <= 0:
                _fail("invoice amount must be greater than zero.")
            invoices.append(
                {
                    "id": invoice_id,
                    "customer": customer,
                    "amount": amount,
                    "date": when,
                    "disputed": disputed,
                    "applied": ZERO,
                    "remaining": amount,
                }
            )
        else:
            _fail("RECORD type must be credit or invoice.")
    if not credits or not invoices:
        _fail("credit and invoice records are both required.")
    if len({c["id"] for c in credits}) != len(credits):
        _fail("RECORD repeats a credit id.")
    if len({i["id"] for i in invoices}) != len(invoices):
        _fail("RECORD repeats an invoice id.")
    applications: list[dict[str, Any]] = []
    credit_order = sorted(credits, key=lambda c: (c["customer"], c["date"], c["id"]))
    for credit in credit_order:
        queue = [
            invoice
            for invoice in sorted(
                (i for i in invoices if i["customer"] == credit["customer"] and not i["disputed"]),
                key=lambda i: (i["date"], i["id"]),
            )
        ]
        left = credit["amount"]
        for invoice in queue:
            if left <= 0:
                break
            if invoice["remaining"] <= 0:
                continue
            take = min(invoice["remaining"], left)
            invoice["remaining"] -= take
            invoice["applied"] += take
            left -= take
            applications.append(
                {
                    "credit_id": credit["id"],
                    "invoice_id": invoice["id"],
                    "customer_id": credit["customer"],
                    "amount": _money_str(take),
                }
            )
        credit["applied"] = credit["amount"] - left
    output_credits: list[dict[str, Any]] = []
    for credit in credits:
        output_credits.append(
            {
                "credit_id": credit["id"],
                "customer_id": credit["customer"],
                "amount": _money_str(credit["amount"]),
                "date": credit["date"].isoformat(),
                "applied": _money_str(credit["applied"]),
                "unapplied": _money_str(credit["amount"] - credit["applied"]),
            }
        )
    output_invoices: list[dict[str, Any]] = []
    for invoice in invoices:
        if invoice["disputed"]:
            status = "disputed"
        elif invoice["remaining"] == 0:
            status = "paid"
        else:
            status = "open"
        output_invoices.append(
            {
                "invoice_id": invoice["id"],
                "customer_id": invoice["customer"],
                "amount": _money_str(invoice["amount"]),
                "date": invoice["date"].isoformat(),
                "disputed": invoice["disputed"],
                "applied": _money_str(invoice["applied"]),
                "balance": _money_str(invoice["remaining"]),
                "status": status,
            }
        )
    credits_total = _sum([Decimal(c["amount"]) for c in output_credits])
    applied_total = _sum([Decimal(c["applied"]) for c in output_credits])
    unapplied_total = _sum([Decimal(c["unapplied"]) for c in output_credits])
    invoices_total = _sum([Decimal(i["amount"]) for i in output_invoices])
    invoice_open = _sum([Decimal(i["balance"]) for i in output_invoices])
    disputed_total = _sum([Decimal(i["amount"]) for i in output_invoices if i["disputed"]])
    if credits_total != applied_total + unapplied_total:
        _fail("credits do not tie to applied and unapplied amounts.")
    if invoices_total != applied_total + invoice_open:
        _fail("invoices do not tie to applied and open balances.")
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "applications": applications,
        "credits": output_credits,
        "invoices": output_invoices,
        "totals": {
            "credits_total": _money_str(credits_total),
            "applied_total": _money_str(applied_total),
            "unapplied_total": _money_str(unapplied_total),
            "invoices_total": _money_str(invoices_total),
            "invoice_open_total": _money_str(invoice_open),
            "disputed_total": _money_str(disputed_total),
            "application_count": len(applications),
        },
        "proof": [
            f"credits {_money_str(credits_total)} = applied {_money_str(applied_total)} + unapplied {_money_str(unapplied_total)}",
            f"invoices {_money_str(invoices_total)} = applied {_money_str(applied_total)} + open {_money_str(invoice_open)}",
        ],
    }


# --------------------------------------------------------------------------- task 9


def solve_credit_limit(card: dict[str, Any]) -> dict[str, Any]:
    """Compute credit exposure against limits and past-due stop-ship triggers."""
    params = _params(card)
    threshold = _integer(_req(params, "past_due_threshold_days", "PARAM"), "past due threshold", low=1, high=365)
    rows = _parse_items(card["records"], "RECORD")
    customers: list[dict[str, Any]] = []
    seen_customers: set[str] = set()
    total_limit = ZERO
    total_exposure = ZERO
    hold_exposure = ZERO
    hold_count = 0
    release_count = 0
    for row in rows:
        if _req(row, "type", "RECORD").lower() != "customer":
            _fail("RECORD type must be customer.")
        customer_id = _clean_id(_req(row, "id", "customer"), "customer id")
        if customer_id in seen_customers:
            _fail("RECORD repeats a customer id.")
        seen_customers.add(customer_id)
        limit = _money(_req(row, "credit_limit", "customer"), "credit limit")
        ar_balance = _money(_req(row, "ar_balance", "customer"), "ar balance")
        unbilled = _money(_req(row, "unbilled", "customer"), "unbilled shipments")
        pending_order = _money(_req(row, "pending_order", "customer"), "pending order")
        unapplied = _money(_req(row, "unapplied", "customer"), "unapplied cash")
        days = _integer(_req(row, "past_due_days", "customer"), "past due days", low=0, high=100_000)
        if limit < 0 or ar_balance < 0 or unbilled < 0 or pending_order < 0 or unapplied < 0:
            _fail("credit limit, balances, orders, and unapplied cash must not be negative.")
        exposure = ar_balance + unbilled + pending_order - unapplied
        available = limit - exposure
        reasons: list[str] = []
        if exposure > limit:
            reasons.append("credit_limit_exceeded")
        if days > threshold:
            reasons.append("past_due_over_threshold")
        decision = "hold" if reasons else "release"
        customers.append(
            {
                "customer_id": customer_id,
                "credit_limit": _money_str(limit),
                "ar_balance": _money_str(ar_balance),
                "unbilled": _money_str(unbilled),
                "pending_order": _money_str(pending_order),
                "unapplied": _money_str(unapplied),
                "exposure": _money_str(exposure),
                "available_credit": _money_str(available),
                "past_due_days": days,
                "decision": decision,
                "hold_reasons": reasons,
            }
        )
        total_limit += limit
        total_exposure += exposure
        if decision == "hold":
            hold_count += 1
            hold_exposure += exposure
        else:
            release_count += 1
    if not customers:
        _fail("at least one customer record is required.")
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "past_due_threshold_days": threshold,
        "customers": customers,
        "totals": {
            "total_limit": _money_str(total_limit),
            "total_exposure": _money_str(total_exposure),
            "total_available_credit": _money_str(total_limit - total_exposure),
            "hold_count": hold_count,
            "release_count": release_count,
            "hold_exposure": _money_str(hold_exposure),
        },
        "proof": [
            f"available credit {_money_str(total_limit - total_exposure)} = limits {_money_str(total_limit)} - exposure {_money_str(total_exposure)}",
            f"each exposure = ar + unbilled + pending order - unapplied cash",
        ],
    }


# --------------------------------------------------------------------------- task 10


def solve_dso(card: dict[str, Any]) -> dict[str, Any]:
    """Consume ending AR backward through monthly credit sales to countback DSO days."""
    params = _params(card)
    ending_ar = _money(_req(params, "ending_ar", "PARAM"), "ending AR")
    if ending_ar < 0:
        _fail("ending AR must not be negative.")
    rows = _parse_items(card["records"], "RECORD")
    months: list[dict[str, Any]] = []
    for row in rows:
        if _req(row, "type", "RECORD").lower() != "month":
            _fail("RECORD type must be month.")
        name = _req(row, "name", "month")
        if not MONTH_RE.fullmatch(name):
            _fail("month name must be YYYY-MM.")
        sales = _money(_req(row, "credit_sales", "month"), "credit sales")
        days = _integer(_req(row, "days", "month"), "month days", low=28, high=31)
        if sales <= 0:
            _fail("credit sales must be greater than zero.")
        months.append({"name": name, "sales": sales, "days": days})
    if not months:
        _fail("at least one month record is required.")
    if len({m["name"] for m in months}) != len(months):
        _fail("RECORD repeats a month name.")
    months.sort(key=lambda m: m["name"], reverse=True)
    remaining = ending_ar
    output: list[dict[str, Any]] = []
    consumed_total = ZERO
    dso = ZERO
    for month in months:
        sales = month["sales"]
        if remaining <= 0:
            consumed = ZERO
            days_counted = ZERO
            status = "untouched"
        elif remaining >= sales:
            consumed = sales
            days_counted = Decimal(month["days"])
            remaining -= sales
            status = "fully_consumed"
        else:
            consumed = remaining
            days_counted = _q2(Decimal(month["days"]) * remaining / sales)
            remaining = ZERO
            status = "partially_consumed"
        output.append(
            {
                "month": month["name"],
                "credit_sales": _money_str(sales),
                "days": month["days"],
                "consumed": _money_str(consumed),
                "remaining_after": _money_str(remaining),
                "days_counted": _days_str(days_counted),
                "status": status,
            }
        )
        consumed_total += consumed
        dso += days_counted
    if consumed_total + remaining != ending_ar:
        _fail("consumed sales and unexhausted AR do not tie to ending AR.")
    return {
        "task_id": card["task_id"],
        "as_of_date": card["as_of_date"],
        "entity": card["entity"],
        "months": output,
        "totals": {
            "ending_ar": _money_str(ending_ar),
            "consumed_total": _money_str(consumed_total),
            "unexhausted_ar": _money_str(remaining),
            "dso_days": _days_str(dso),
        },
        "proof": [
            f"ending AR {_money_str(ending_ar)} = consumed {_money_str(consumed_total)} + unexhausted {_money_str(remaining)}",
            f"dso {_days_str(dso)} = sum of the month days counted in countback order",
        ],
    }


SOLVERS = {
    "fin-ar-lockbox-cash-app-match": solve_lockbox,
    "fin-ar-shortpay-reason-coding": solve_shortpay,
    "fin-ar-credit-memo-tax-calc": solve_credit_memo,
    "fin-ar-unearned-discount-claw": solve_discount,
    "fin-ar-dunning-tier-queue-gen": solve_dunning,
    "fin-ar-cecl-rollrate-allowance": solve_cecl,
    "fin-ar-bad-debt-writeoff-recov": solve_writeoff,
    "fin-ar-unapplied-cash-fifo-map": solve_fifo,
    "fin-ar-credit-limit-order-hold": solve_credit_limit,
    "fin-ar-dso-countback-monthly": solve_dso,
}


def render_card(raw: str) -> dict[str, Any]:
    card = parse_card(raw)
    raw_params = card.get("params")
    raw_records = card.get("records")
    if isinstance(raw_params, list) and isinstance(raw_records, list):
        clean_params = []
        clean_records = list(raw_records)
        seen_records = {str(r).strip() for r in clean_records if str(r).strip()}
        for item in raw_params:
            s = str(item).strip()
            if not s:
                continue
            if "|" in s:
                if s not in seen_records:
                    clean_records.append(s)
                    seen_records.add(s)
            else:
                clean_params.append(s)
        card = {**card, "params": clean_params, "records": clean_records}
    solver = SOLVERS[card["task_id"]]
    return solver(card)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        report = render_card(text)
    except CardError as exc:
        print(str(exc))
        return 1
    except OSError:
        print("FIX: The card file could not be read.")
        return 1
    except Exception:
        print("FIX: The card could not be rendered. Output one strict JSON card with five keys.")
        return 1
    print(json.dumps(report, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
