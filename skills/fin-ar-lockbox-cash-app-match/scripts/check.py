#!/usr/bin/env python3
"""Deterministic two-layer checker for the AR lockbox and ledger skill."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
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
CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_PROBLEMS = 12

MONEY_RE = re.compile(r"^-?(?:0|[1-9]\d*)\.\d{2}$")
RATE_RE = re.compile(r"^-?(?:0|[1-9]\d*)(?:\.\d+)?$")
DAYS_RE = re.compile(r"^(?:0|[1-9]\d*)\.\d{2}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])$")
DUNNING_FLAGS = ("dispute", "legal_hold", "payment_plan")
DUNNING_ACTIONS = {
    "tier_15": ("friendly_letter", 1),
    "tier_30": ("email_and_call", 2),
    "tier_60": ("phone_call", 3),
    "tier_90": ("final_demand", 4),
}
CECL_NAMES = ("Current", "30", "60", "90", "120+")


class BadOutput(ValueError):
    """The report cannot satisfy the task rules."""


def _fail(message: str) -> None:
    raise BadOutput("FIX: " + message)


def _reject_constant(name: str) -> Any:
    raise ValueError("non-finite constant")


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key")
        out[key] = value
    return out


def _loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)


def parse_output(output: str) -> tuple[Any, list[str]]:
    raw = (output or "").strip("\ufeff").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one JSON report object."]
    try:
        return _loads(raw), []
    except (ValueError, json.JSONDecodeError):
        return None, ["FIX: Output is not one valid JSON object."]


def _obj(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{label} must be a JSON object.")
    return value


def _exact(value: Any, keys: set[str], label: str) -> dict[str, Any]:
    obj = _obj(value, label)
    if set(obj.keys()) != keys:
        _fail(f"{label} does not have exactly the required fields.")
    return obj


def _arr(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        _fail(f"{label} must be a JSON array.")
    return value


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        _fail(f"{label} must be one non-empty text value.")
    return value


def _money_value(value: Any, label: str) -> Decimal:
    if not isinstance(value, str) or not MONEY_RE.fullmatch(value):
        _fail(f"{label} must be an exact cent string.")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        _fail(f"{label} must be an exact cent string.")
    if amount != amount.quantize(CENT):
        _fail(f"{label} must be an exact cent string.")
    return amount


def _rate_value(value: Any, label: str, low: Decimal, high: Decimal) -> Decimal:
    if not isinstance(value, str) or not RATE_RE.fullmatch(value):
        _fail(f"{label} must be an exact percentage string.")
    try:
        rate = Decimal(value)
    except InvalidOperation:
        _fail(f"{label} must be an exact percentage string.")
    if rate < low or rate > high:
        _fail(f"{label} is outside the allowed range.")
    return rate


def _day_value(value: Any, label: str) -> Decimal:
    if not isinstance(value, str) or not DAYS_RE.fullmatch(value):
        _fail(f"{label} must be a nonnegative day count with two decimals.")
    return Decimal(value)


def _int_value(value: Any, label: str, low: int, high: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        _fail(f"{label} must be a whole number.")
    if value < low or value > high:
        _fail(f"{label} is outside the allowed range.")
    return value


def _bool_value(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        _fail(f"{label} must be true or false.")
    return value


def _date_value(value: Any, label: str) -> date:
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        _fail(f"{label} must be YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        _fail(f"{label} is not a real calendar date.")


def _month_value(value: Any, label: str) -> str:
    if not isinstance(value, str) or not MONTH_RE.fullmatch(value):
        _fail(f"{label} must be YYYY-MM.")
    return value


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _money_str(value: Decimal) -> str:
    amount = _q2(value)
    if amount == 0:
        amount = ZERO
    return f"{amount:.2f}"


def _days_str(value: Decimal) -> str:
    return f"{_q2(value):.2f}"


def _rate_str(value: Decimal) -> str:
    if value == 0:
        return "0"
    return format(value.normalize(), "f")


def _sum(values: list[Decimal]) -> Decimal:
    total = ZERO
    for value in values:
        total += value
    return total


def _same_money(actual: Decimal, expected: Decimal, label: str) -> None:
    if actual != expected:
        _fail(f"{label} does not tie to the row values.")


def _task(payload: dict[str, Any], expected: str) -> None:
    if payload.get("task_id") != expected:
        _fail("task_id does not match the task method.")


def _common(payload: dict[str, Any], keys: set[str], expected: str) -> None:
    _exact(payload, keys, "report")
    _task(payload, expected)
    _date_value(payload.get("as_of_date"), "as_of_date")
    _text(payload.get("entity"), "entity")
    proof = _arr(payload.get("proof"), "proof")
    if not proof or any(not isinstance(item, str) or not item.strip() for item in proof):
        _fail("proof must hold non-empty rule identities.")


def _journal_lines(value: Any, label: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in _arr(value, label):
        row = _exact(item, {"account", "name", "debit", "credit"}, label)
        account = _text(row["account"], "journal account")
        _text(row["name"], "journal name")
        debit = _money_value(row["debit"], "journal debit")
        credit = _money_value(row["credit"], "journal credit")
        if debit < 0 or credit < 0:
            _fail("journal amounts must not be negative.")
        if debit > 0 and credit > 0:
            _fail("a journal line cannot hold both a debit and a credit.")
        rows.append({"account": account, "name": row["name"], "debit": debit, "credit": credit})
    return rows


def _journal_totals(rows: list[dict[str, Any]]) -> tuple[Decimal, Decimal]:
    return _sum([row["debit"] for row in rows]), _sum([row["credit"] for row in rows])


# --------------------------------------------------------------------------- task 1

LOCKBOX_KEYS = {"task_id", "as_of_date", "entity", "payments", "invoices", "totals", "proof"}
LOCKBOX_PAYMENT_KEYS = {"payment_id", "amount", "status", "applied", "unapplied", "short", "invoice_ids"}
LOCKBOX_INVOICE_KEYS = {"invoice_id", "amount", "applied", "balance", "status"}
LOCKBOX_TOTAL_KEYS = {
    "payment_total",
    "applied_total",
    "unapplied_total",
    "short_total",
    "invoice_total",
    "invoice_open_total",
    "shortpay_count",
}


def validate_lockbox(payload: dict[str, Any]) -> None:
    _common(payload, LOCKBOX_KEYS, "fin-ar-lockbox-cash-app-match")
    invoices = _arr(payload["invoices"], "invoices")
    payments = _arr(payload["payments"], "payments")
    if not invoices or not payments:
        _fail("payments and invoices must both be present.")
    invoice_map: dict[str, Decimal] = {}
    invoice_applied = ZERO
    invoice_open = ZERO
    invoice_total = ZERO
    for item in invoices:
        row = _exact(item, LOCKBOX_INVOICE_KEYS, "invoice")
        invoice_id = _text(row["invoice_id"], "invoice id")
        if invoice_id in invoice_map:
            _fail("invoices repeat an id.")
        amount = _money_value(row["amount"], "invoice amount")
        applied = _money_value(row["applied"], "invoice applied")
        balance = _money_value(row["balance"], "invoice balance")
        if amount <= 0 or applied < 0 or balance < 0:
            _fail("invoice amounts must be positive and balances nonnegative.")
        if applied + balance != amount:
            _fail("invoice applied and balance do not tie to the invoice amount.")
        status = row["status"]
        if status not in {"paid", "open"}:
            _fail("invoice status must be paid or open.")
        if (status == "paid") != (balance == 0):
            _fail("invoice status does not match its balance.")
        invoice_map[invoice_id] = amount
        invoice_total += amount
        invoice_applied += applied
        invoice_open += balance
    payment_total = ZERO
    applied_total = ZERO
    unapplied_total = ZERO
    short_total = ZERO
    shortpay_count = 0
    for item in payments:
        row = _exact(item, LOCKBOX_PAYMENT_KEYS, "payment")
        _text(row["payment_id"], "payment id")
        amount = _money_value(row["amount"], "payment amount")
        applied = _money_value(row["applied"], "payment applied")
        unapplied = _money_value(row["unapplied"], "payment unapplied")
        short = _money_value(row["short"], "payment short")
        if amount <= 0 or applied < 0 or unapplied < 0 or short < 0:
            _fail("payment amounts must be positive and splits nonnegative.")
        if applied + unapplied != amount:
            _fail("payment applied and unapplied do not tie to the payment amount.")
        status = row["status"]
        if status not in {"matched_exact", "matched_subset", "short_pay", "overpay", "unapplied"}:
            _fail("payment status is not one of the allowed values.")
        if status in {"matched_exact", "matched_subset"}:
            if applied != amount or unapplied != 0 or short != 0:
                _fail("a matched payment must apply its full amount.")
        elif status == "short_pay":
            if applied != amount or unapplied != 0 or short <= 0:
                _fail("a short pay must apply its full amount and report a short balance.")
        elif status == "overpay":
            if unapplied <= 0 or short != 0:
                _fail("an overpay must report unapplied cash and no short balance.")
        else:
            if applied != 0 or unapplied != amount or short != 0:
                _fail("an unapplied payment must leave the full amount unapplied.")
        ids = _arr(row["invoice_ids"], "payment invoice ids")
        if len(ids) != len(set(ids)):
            _fail("a payment repeats an invoice id.")
        for invoice_id in ids:
            _text(invoice_id, "payment invoice id")
            if invoice_id not in invoice_map:
                _fail("a payment names an unknown invoice.")
        payment_total += amount
        applied_total += applied
        unapplied_total += unapplied
        short_total += short
        if status == "short_pay":
            shortpay_count += 1
    if applied_total != invoice_applied:
        _fail("payment applications do not tie to invoice applications.")
    if payment_total != applied_total + unapplied_total:
        _fail("payment total does not tie to applied and unapplied cash.")
    if invoice_total != invoice_applied + invoice_open:
        _fail("invoice total does not tie to applied and open balances.")
    totals = _exact(payload["totals"], LOCKBOX_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["payment_total"], "payment total"), payment_total, "payment total")
    _same_money(_money_value(totals["applied_total"], "applied total"), applied_total, "applied total")
    _same_money(_money_value(totals["unapplied_total"], "unapplied total"), unapplied_total, "unapplied total")
    _same_money(_money_value(totals["short_total"], "short total"), short_total, "short total")
    _same_money(_money_value(totals["invoice_total"], "invoice total"), invoice_total, "invoice total")
    _same_money(_money_value(totals["invoice_open_total"], "open total"), invoice_open, "open total")
    if _int_value(totals["shortpay_count"], "short pay count", 0, 1_000_000) != shortpay_count:
        _fail("short pay count does not match the payment rows.")


# --------------------------------------------------------------------------- task 2

SHORTPAY_KEYS = {"task_id", "as_of_date", "entity", "writeoff_threshold", "lines", "journal_lines", "totals", "proof"}
SHORTPAY_LINE_KEYS = {
    "remittance_id",
    "invoice_id",
    "invoice_amount",
    "paid",
    "short",
    "category",
    "gl_account",
    "gl_name",
    "gl_amount",
    "status",
}
SHORTPAY_TOTAL_KEYS = {
    "invoice_total",
    "paid_total",
    "short_total",
    "debit_total",
    "credit_total",
    "writeoff_count",
    "dispute_count",
    "by_gl",
}
SHORTPAY_CATEGORIES = {
    "no_deduction": ("0000", "No Deduction"),
    "trade_promo": ("5100", "Trade Promotion"),
    "freight_claim": ("5200", "Freight Claim"),
    "pricing_dispute": ("5300", "Pricing Dispute"),
    "unresolved_deduction": ("5400", "Unresolved Deduction"),
    "small_balance_writeoff": ("6100", "Small Balance Writeoff"),
}


def validate_shortpay(payload: dict[str, Any]) -> None:
    _common(payload, SHORTPAY_KEYS, "fin-ar-shortpay-reason-coding")
    threshold = _money_value(payload["writeoff_threshold"], "writeoff threshold")
    if threshold < 0:
        _fail("writeoff threshold must not be negative.")
    lines = _arr(payload["lines"], "lines")
    if not lines:
        _fail("at least one deduction line is required.")
    invoice_total = ZERO
    paid_total = ZERO
    short_total = ZERO
    by_gl: dict[str, Decimal] = {}
    writeoff_count = 0
    dispute_count = 0
    seen_remittance: set[str] = set()
    seen_invoice: set[str] = set()
    for item in lines:
        row = _exact(item, SHORTPAY_LINE_KEYS, "deduction line")
        remittance_id = _text(row["remittance_id"], "remittance id")
        invoice_id = _text(row["invoice_id"], "invoice id")
        if remittance_id in seen_remittance or invoice_id in seen_invoice:
            _fail("deduction lines repeat a remittance or invoice.")
        seen_remittance.add(remittance_id)
        seen_invoice.add(invoice_id)
        amount = _money_value(row["invoice_amount"], "invoice amount")
        paid = _money_value(row["paid"], "paid amount")
        short = _money_value(row["short"], "short amount")
        gl_amount = _money_value(row["gl_amount"], "gl amount")
        if amount <= 0 or paid <= 0 or paid > amount or short < 0 or gl_amount < 0:
            _fail("deduction amounts are outside their allowed range.")
        if short != amount - paid or gl_amount != short:
            _fail("deduction short and GL amounts do not tie to the invoice and paid values.")
        category = row["category"]
        if category not in SHORTPAY_CATEGORIES:
            _fail("deduction category is not one of the allowed values.")
        account, name = SHORTPAY_CATEGORIES[category]
        if row["gl_account"] != account or row["gl_name"] != name:
            _fail("deduction GL account does not match its category.")
        if short == 0:
            expected_category = "no_deduction"
            expected_status = "paid"
        elif short < threshold:
            expected_category = "small_balance_writeoff"
            expected_status = "written_off"
        elif category == "trade_promo":
            expected_category = "trade_promo"
            expected_status = "open_balance"
        elif category == "freight_claim":
            expected_category = "freight_claim"
            expected_status = "open_balance"
        elif category == "pricing_dispute":
            expected_category = "pricing_dispute"
            expected_status = "open_dispute"
        else:
            expected_category = "unresolved_deduction"
            expected_status = "open_balance"
        if category != expected_category or row["status"] != expected_status:
            _fail("deduction category or status does not match the threshold and reason code.")
        if gl_amount > 0:
            by_gl[account] = by_gl.get(account, ZERO) + gl_amount
        invoice_total += amount
        paid_total += paid
        short_total += short
        if category == "small_balance_writeoff":
            writeoff_count += 1
        if category == "pricing_dispute":
            dispute_count += 1
    if invoice_total != paid_total + short_total:
        _fail("invoice total does not tie to paid and short amounts.")
    journal = _journal_lines(payload["journal_lines"], "journal lines")
    debit_total, credit_total = _journal_totals(journal)
    if debit_total != invoice_total or credit_total != invoice_total:
        _fail("the deduction journal does not balance to the invoice total.")
    debit_accounts: dict[str, Decimal] = {}
    credit_accounts: dict[str, Decimal] = {}
    for row in journal:
        if row["debit"] > 0:
            debit_accounts[row["account"]] = row["debit"]
        if row["credit"] > 0:
            credit_accounts[row["account"]] = row["credit"]
    if credit_accounts != {"1200": invoice_total}:
        _fail("the deduction journal must credit accounts receivable for the invoice total.")
    if paid_total > 0 and debit_accounts.get("1000") != paid_total:
        _fail("the deduction journal cash debit does not match paid cash.")
    if paid_total == 0 and "1000" in debit_accounts:
        _fail("the deduction journal has cash when no cash was paid.")
    expected_debits = dict(by_gl)
    if paid_total > 0:
        expected_debits["1000"] = paid_total
    if debit_accounts != expected_debits:
        _fail("the deduction journal debits do not match the GL split.")
    totals = _exact(payload["totals"], SHORTPAY_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["invoice_total"], "invoice total"), invoice_total, "invoice total")
    _same_money(_money_value(totals["paid_total"], "paid total"), paid_total, "paid total")
    _same_money(_money_value(totals["short_total"], "short total"), short_total, "short total")
    _same_money(_money_value(totals["debit_total"], "debit total"), debit_total, "debit total")
    _same_money(_money_value(totals["credit_total"], "credit total"), credit_total, "credit total")
    if _int_value(totals["writeoff_count"], "writeoff count", 0, 1_000_000) != writeoff_count:
        _fail("writeoff count does not match the deduction lines.")
    if _int_value(totals["dispute_count"], "dispute count", 0, 1_000_000) != dispute_count:
        _fail("dispute count does not match the deduction lines.")
    by_gl_totals = _obj(totals["by_gl"], "by gl")
    if set(by_gl_totals.keys()) != set(by_gl.keys()):
        _fail("by gl accounts do not match the deduction lines.")
    for account, value in by_gl.items():
        _same_money(_money_value(by_gl_totals[account], "by gl amount"), value, "by gl amount")


# --------------------------------------------------------------------------- task 3

MEMO_KEYS = {"task_id", "as_of_date", "entity", "restocking_fee_pct", "credit_memos", "totals", "proof"}
MEMO_ITEM_KEYS = {
    "memo_id",
    "invoice_id",
    "invoice_subtotal",
    "invoice_tax",
    "lines",
    "merchandise_credit",
    "tax_credit",
    "restocking_fee",
    "net_credit",
}
MEMO_LINE_KEYS = {
    "rma_id",
    "sku",
    "qty",
    "unit_price",
    "merchandise_credit",
    "tax_credit",
    "restocking_fee",
    "net_credit",
}
MEMO_TOTAL_KEYS = {"merchandise_total", "tax_total", "fee_total", "net_total", "memo_count", "line_count"}


def validate_credit_memo(payload: dict[str, Any]) -> None:
    _common(payload, MEMO_KEYS, "fin-ar-credit-memo-tax-calc")
    fee_pct = _rate_value(payload["restocking_fee_pct"], "restocking fee", Decimal("0"), Decimal("100"))
    memos = _arr(payload["credit_memos"], "credit memos")
    if not memos:
        _fail("at least one credit memo is required.")
    merchandise_total = ZERO
    tax_total = ZERO
    fee_total = ZERO
    net_total = ZERO
    line_count = 0
    seen_memo_ids: set[str] = set()
    seen_invoice_ids: set[str] = set()
    seen_rmas: set[str] = set()
    for item in memos:
        memo = _exact(item, MEMO_ITEM_KEYS, "credit memo")
        memo_id = _text(memo["memo_id"], "memo id")
        invoice_id = _text(memo["invoice_id"], "memo invoice")
        if memo_id in seen_memo_ids or invoice_id in seen_invoice_ids:
            _fail("credit memos repeat an id.")
        seen_memo_ids.add(memo_id)
        seen_invoice_ids.add(invoice_id)
        subtotal = _money_value(memo["invoice_subtotal"], "invoice subtotal")
        tax = _money_value(memo["invoice_tax"], "invoice tax")
        if subtotal <= 0 or tax < 0:
            _fail("invoice subtotal must be positive and tax nonnegative.")
        lines = _arr(memo["lines"], "memo lines")
        if not lines:
            _fail("a credit memo needs at least one line.")
        memo_merchandise = ZERO
        memo_tax = ZERO
        memo_fee = ZERO
        memo_net = ZERO
        for entry in lines:
            line = _exact(entry, MEMO_LINE_KEYS, "credit memo line")
            rma_id = _text(line["rma_id"], "rma id")
            if rma_id in seen_rmas:
                _fail("credit memo lines repeat an rma id.")
            seen_rmas.add(rma_id)
            _text(line["sku"], "sku")
            qty = _int_value(line["qty"], "rma qty", 1, 1_000_000)
            unit_price = _money_value(line["unit_price"], "unit price")
            gross = _money_value(line["merchandise_credit"], "merchandise credit")
            tax_credit = _money_value(line["tax_credit"], "tax credit")
            fee = _money_value(line["restocking_fee"], "restocking fee")
            net = _money_value(line["net_credit"], "net credit")
            if unit_price < 0 or gross < 0 or tax_credit < 0 or fee < 0:
                _fail("credit memo line amounts must not be negative.")
            if gross != _q2(Decimal(qty) * unit_price):
                _fail("merchandise credit does not tie to quantity and unit price.")
            if tax_credit != _q2(gross * tax / subtotal):
                _fail("tax credit is not proportional to the invoice tax.")
            if fee != _q2(gross * fee_pct / Decimal("100")):
                _fail("restocking fee does not match the stated rate.")
            if net != gross + tax_credit - fee:
                _fail("line net credit does not tie to merchandise, tax, and fee.")
            memo_merchandise += gross
            memo_tax += tax_credit
            memo_fee += fee
            memo_net += net
            line_count += 1
        _same_money(_money_value(memo["merchandise_credit"], "memo merchandise"), memo_merchandise, "memo merchandise")
        _same_money(_money_value(memo["tax_credit"], "memo tax"), memo_tax, "memo tax")
        _same_money(_money_value(memo["restocking_fee"], "memo fee"), memo_fee, "memo fee")
        _same_money(_money_value(memo["net_credit"], "memo net"), memo_net, "memo net")
        if memo_net != memo_merchandise + memo_tax - memo_fee:
            _fail("memo net does not tie to its totals.")
        merchandise_total += memo_merchandise
        tax_total += memo_tax
        fee_total += memo_fee
        net_total += memo_net
    totals = _exact(payload["totals"], MEMO_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["merchandise_total"], "merchandise total"), merchandise_total, "merchandise total")
    _same_money(_money_value(totals["tax_total"], "tax total"), tax_total, "tax total")
    _same_money(_money_value(totals["fee_total"], "fee total"), fee_total, "fee total")
    _same_money(_money_value(totals["net_total"], "net total"), net_total, "net total")
    if _int_value(totals["memo_count"], "memo count", 0, 1_000_000) != len(memos):
        _fail("memo count does not match the credit memos.")
    if _int_value(totals["line_count"], "line count", 0, 1_000_000) != line_count:
        _fail("line count does not match the credit memo lines.")
    if net_total != merchandise_total + tax_total - fee_total:
        _fail("total net credit does not tie to merchandise, tax, and fee.")


# --------------------------------------------------------------------------- task 4

DISCOUNT_KEYS = {"task_id", "as_of_date", "entity", "receipts", "clawback_notices", "totals", "proof"}
DISCOUNT_ROW_KEYS = {
    "receipt_id",
    "invoice_id",
    "invoice_amount",
    "discount_pct",
    "discount_days",
    "invoice_date",
    "deadline",
    "received_date",
    "paid",
    "status",
    "authorized_discount",
    "clawback",
    "balance_due",
    "days_late",
}
DISCOUNT_NOTICE_KEYS = {"receipt_id", "invoice_id", "amount", "days_late"}
DISCOUNT_TOTAL_KEYS = {
    "invoice_total",
    "cash_total",
    "authorized_discount_total",
    "clawback_total",
    "balance_due_total",
    "unearned_count",
}


def validate_discount(payload: dict[str, Any]) -> None:
    _common(payload, DISCOUNT_KEYS, "fin-ar-unearned-discount-claw")
    receipts = _arr(payload["receipts"], "receipts")
    if not receipts:
        _fail("at least one receipt is required.")
    invoice_total = ZERO
    cash_total = ZERO
    authorized_total = ZERO
    clawback_total = ZERO
    balance_total = ZERO
    notices: list[dict[str, Any]] = []
    seen_receipts: set[str] = set()
    seen_invoices: set[str] = set()
    for item in receipts:
        row = _exact(item, DISCOUNT_ROW_KEYS, "receipt")
        receipt_id = _text(row["receipt_id"], "receipt id")
        invoice_id = _text(row["invoice_id"], "invoice id")
        if receipt_id in seen_receipts or invoice_id in seen_invoices:
            _fail("receipts repeat an id.")
        seen_receipts.add(receipt_id)
        seen_invoices.add(invoice_id)
        amount = _money_value(row["invoice_amount"], "invoice amount")
        pct = _rate_value(row["discount_pct"], "discount percent", Decimal("0"), Decimal("100"))
        days = _int_value(row["discount_days"], "discount days", 0, 365)
        invoice_date = _date_value(row["invoice_date"], "invoice date")
        deadline = _date_value(row["deadline"], "discount deadline")
        received = _date_value(row["received_date"], "received date")
        paid = _money_value(row["paid"], "paid amount")
        authorized = _money_value(row["authorized_discount"], "authorized discount")
        clawback = _money_value(row["clawback"], "clawback")
        balance = _money_value(row["balance_due"], "balance due")
        days_late = _int_value(row["days_late"], "days late", 0, 100_000)
        if amount <= 0 or paid <= 0 or paid > amount or authorized < 0 or clawback < 0 or balance < 0:
            _fail("receipt amounts are outside their allowed range.")
        if received < invoice_date:
            _fail("a receipt date is before its invoice date.")
        if deadline != invoice_date + timedelta(days=days):
            _fail("discount deadline does not match the invoice date and terms.")
        discount = _q2(amount * pct / Decimal("100"))
        discounted = amount - discount
        expected_authorized = ZERO
        expected_clawback = ZERO
        expected_late = 0
        if paid == amount:
            status = "paid_full"
        elif paid == discounted:
            if received <= deadline:
                status = "authorized_discount"
                expected_authorized = discount
            else:
                status = "unearned_discount"
                expected_clawback = discount
                expected_late = (received - deadline).days
        elif paid < discounted:
            status = "short_pay"
        else:
            status = "partial_payment"
        if row["status"] != status:
            _fail("receipt status does not match its date and paid amount.")
        if balance != amount - paid - expected_authorized:
            _fail("balance due does not tie to the invoice, paid amount, and authorized discount.")
        if authorized != expected_authorized or clawback != expected_clawback or days_late != expected_late:
            _fail("discount, clawback, or late days do not match the receipt terms.")
        if status == "unearned_discount":
            notices.append(
                {
                    "receipt_id": receipt_id,
                    "invoice_id": invoice_id,
                    "amount": clawback,
                    "days_late": days_late,
                }
            )
        invoice_total += amount
        cash_total += paid
        authorized_total += authorized
        clawback_total += clawback
        balance_total += balance
    if invoice_total != cash_total + authorized_total + balance_total:
        _fail("cash, authorized discounts, and balance due do not tie to the invoice total.")
    output_notices = _arr(payload["clawback_notices"], "clawback notices")
    if len(output_notices) != len(notices):
        _fail("clawback notice count does not match the unearned receipts.")
    for expected_notice, item in zip(notices, output_notices):
        notice = _exact(item, DISCOUNT_NOTICE_KEYS, "clawback notice")
        if notice["receipt_id"] != expected_notice["receipt_id"] or notice["invoice_id"] != expected_notice["invoice_id"]:
            _fail("clawback notice ids do not match the unearned receipts.")
        _same_money(_money_value(notice["amount"], "notice amount"), expected_notice["amount"], "notice amount")
        if _int_value(notice["days_late"], "notice days late", 0, 100_000) != expected_notice["days_late"]:
            _fail("clawback notice days late do not match the receipt.")
    totals = _exact(payload["totals"], DISCOUNT_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["invoice_total"], "invoice total"), invoice_total, "invoice total")
    _same_money(_money_value(totals["cash_total"], "cash total"), cash_total, "cash total")
    _same_money(_money_value(totals["authorized_discount_total"], "authorized total"), authorized_total, "authorized total")
    _same_money(_money_value(totals["clawback_total"], "clawback total"), clawback_total, "clawback total")
    _same_money(_money_value(totals["balance_due_total"], "balance total"), balance_total, "balance total")
    if _int_value(totals["unearned_count"], "unearned count", 0, 1_000_000) != len(notices):
        _fail("unearned count does not match the clawback notices.")


# --------------------------------------------------------------------------- task 5

DUNNING_KEYS = {"task_id", "as_of_date", "entity", "queue", "totals", "proof"}
DUNNING_ROW_KEYS = {
    "account_id",
    "balance",
    "days_past_due",
    "tier",
    "action",
    "level",
    "suppressed",
    "suppress_reasons",
}
DUNNING_TOTAL_KEYS = {
    "total_balance",
    "active_balance",
    "suppressed_balance",
    "queued_count",
    "suppressed_count",
    "tier_totals",
}


def validate_dunning(payload: dict[str, Any]) -> None:
    _common(payload, DUNNING_KEYS, "fin-ar-dunning-tier-queue-gen")
    queue = _arr(payload["queue"], "queue")
    if not queue:
        _fail("at least one account is required.")
    total_balance = ZERO
    active_balance = ZERO
    suppressed_balance = ZERO
    queued_count = 0
    suppressed_count = 0
    tier_balances = {"tier_15": ZERO, "tier_30": ZERO, "tier_60": ZERO, "tier_90": ZERO}
    seen: set[str] = set()
    for item in queue:
        row = _exact(item, DUNNING_ROW_KEYS, "queue row")
        account_id = _text(row["account_id"], "account id")
        if account_id in seen:
            _fail("queue repeats an account id.")
        seen.add(account_id)
        balance = _money_value(row["balance"], "account balance")
        days = _int_value(row["days_past_due"], "days past due", 0, 100_000)
        level = _int_value(row["level"], "dunning level", 0, 4)
        suppressed = _bool_value(row["suppressed"], "suppressed flag")
        if balance < 0:
            _fail("account balance must not be negative.")
        reasons = _arr(row["suppress_reasons"], "suppress reasons")
        if len(reasons) != len(set(reasons)) or any(reason not in DUNNING_FLAGS for reason in reasons):
            _fail("suppress reasons must be unique allowed flags.")
        if not suppressed and reasons:
            _fail("an unsuppressed account cannot carry suppress reasons.")
        if suppressed and not reasons:
            _fail("a suppressed account needs at least one reason.")
        if reasons != [flag for flag in DUNNING_FLAGS if flag in reasons]:
            _fail("suppress reasons are not in canonical order.")
        if days < 15:
            tier = "none"
            action = "no_action"
            expected_level = 0
        elif days < 30:
            tier = "tier_15"
            action, expected_level = DUNNING_ACTIONS[tier]
        elif days < 60:
            tier = "tier_30"
            action, expected_level = DUNNING_ACTIONS[tier]
        elif days < 90:
            tier = "tier_60"
            action, expected_level = DUNNING_ACTIONS[tier]
        else:
            tier = "tier_90"
            action, expected_level = DUNNING_ACTIONS[tier]
        if suppressed:
            expected_level = 0
            action = "suppressed"
        if row["tier"] != tier or row["action"] != action or level != expected_level:
            _fail("dunning tier, action, or level does not match the aging rules.")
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
    totals = _exact(payload["totals"], DUNNING_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["total_balance"], "total balance"), total_balance, "total balance")
    _same_money(_money_value(totals["active_balance"], "active balance"), active_balance, "active balance")
    _same_money(_money_value(totals["suppressed_balance"], "suppressed balance"), suppressed_balance, "suppressed balance")
    if _int_value(totals["queued_count"], "queued count", 0, 1_000_000) != queued_count:
        _fail("queued count does not match the active queue.")
    if _int_value(totals["suppressed_count"], "suppressed count", 0, 1_000_000) != suppressed_count:
        _fail("suppressed count does not match the queue.")
    tier_totals = _exact(totals["tier_totals"], set(tier_balances.keys()), "tier totals")
    for name, value in tier_balances.items():
        _same_money(_money_value(tier_totals[name], "tier balance"), value, "tier balance")
    if total_balance != active_balance + suppressed_balance:
        _fail("total balance does not tie to active and suppressed balances.")


# --------------------------------------------------------------------------- task 6

CECL_KEYS = {
    "task_id",
    "as_of_date",
    "entity",
    "macro_adjustment_pct",
    "existing_allowance",
    "buckets",
    "journal_lines",
    "totals",
    "proof",
}
CECL_BUCKET_KEYS = {"name", "balance", "loss_rate_pct", "base_reserve", "macro_adjustment", "required_reserve"}
CECL_TOTAL_KEYS = {
    "total_balance",
    "base_reserve",
    "macro_adjustment",
    "required_allowance",
    "existing_allowance",
    "adjustment",
    "direction",
}


def validate_cecl(payload: dict[str, Any]) -> None:
    _common(payload, CECL_KEYS, "fin-ar-cecl-rollrate-allowance")
    macro_pct = _rate_value(payload["macro_adjustment_pct"], "macro adjustment", Decimal("-100"), Decimal("1000"))
    existing = _money_value(payload["existing_allowance"], "existing allowance")
    if existing < 0:
        _fail("existing allowance must not be negative.")
    buckets = _arr(payload["buckets"], "buckets")
    if len(buckets) != 5:
        _fail("exactly five aging buckets are required.")
    total_balance = ZERO
    base_total = ZERO
    macro_total = ZERO
    seen: set[str] = set()
    expected_names = list(CECL_NAMES)
    for index, item in enumerate(buckets):
        row = _exact(item, CECL_BUCKET_KEYS, "bucket")
        name = _text(row["name"], "bucket name")
        if name not in CECL_NAMES or name in seen:
            _fail("bucket names must be the five canonical aging names.")
        seen.add(name)
        if name != expected_names[index]:
            _fail("buckets are not in canonical aging order.")
        balance = _money_value(row["balance"], "bucket balance")
        rate = _rate_value(row["loss_rate_pct"], "loss rate", Decimal("0"), Decimal("100"))
        base = _money_value(row["base_reserve"], "base reserve")
        macro = _money_value(row["macro_adjustment"], "macro adjustment")
        required = _money_value(row["required_reserve"], "required reserve")
        if balance < 0 or base < 0:
            _fail("bucket balance and base reserve must not be negative.")
        if base != _q2(balance * rate / Decimal("100")):
            _fail("base reserve does not tie to the bucket balance and loss rate.")
        if macro != _q2(base * macro_pct / Decimal("100")):
            _fail("bucket macro adjustment does not tie to the base reserve.")
        if required != base + macro:
            _fail("bucket required reserve does not tie to base and macro.")
        total_balance += balance
        base_total += base
        macro_total += macro
    required_total = base_total + macro_total
    adjustment = required_total - existing
    journal = _journal_lines(payload["journal_lines"], "journal lines")
    debit_total, credit_total = _journal_totals(journal)
    expected_journal: list[dict[str, Any]] = []
    if adjustment > 0:
        direction = "increase"
        expected_journal = [
            {"account": "6300", "debit": adjustment, "credit": ZERO},
            {"account": "1290", "debit": ZERO, "credit": adjustment},
        ]
    elif adjustment < 0:
        direction = "decrease"
        expected_journal = [
            {"account": "1290", "debit": -adjustment, "credit": ZERO},
            {"account": "6300", "debit": ZERO, "credit": -adjustment},
        ]
    else:
        direction = "none"
    if len(journal) != len(expected_journal):
        _fail("allowance journal lines do not match the adjustment direction.")
    for expected_row, row in zip(expected_journal, journal):
        if row["account"] != expected_row["account"]:
            _fail("allowance journal account does not match the adjustment direction.")
        _same_money(row["debit"], expected_row["debit"], "allowance journal debit")
        _same_money(row["credit"], expected_row["credit"], "allowance journal credit")
    if debit_total != credit_total or debit_total != abs(adjustment):
        _fail("allowance journal debits and credits do not equal the adjustment.")
    totals = _exact(payload["totals"], CECL_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["total_balance"], "total balance"), total_balance, "total balance")
    _same_money(_money_value(totals["base_reserve"], "base reserve"), base_total, "base reserve")
    _same_money(_money_value(totals["macro_adjustment"], "macro adjustment"), macro_total, "macro adjustment")
    _same_money(_money_value(totals["required_allowance"], "required allowance"), required_total, "required allowance")
    _same_money(_money_value(totals["existing_allowance"], "existing allowance"), existing, "existing allowance")
    _same_money(_money_value(totals["adjustment"], "adjustment"), adjustment, "adjustment")
    if totals["direction"] != direction:
        _fail("adjustment direction does not match the allowance change.")
    if required_total != base_total + macro_total:
        _fail("required allowance does not tie to base and macro reserves.")


# --------------------------------------------------------------------------- task 7

WRITEOFF_KEYS = {
    "task_id",
    "as_of_date",
    "entity",
    "rollforward",
    "pending_writeoffs",
    "journal_lines",
    "totals",
    "proof",
}
WRITEOFF_ROW_KEYS = {"seq", "kind", "reference_id", "invoice_id", "amount", "applied", "running_balance"}
WRITEOFF_PENDING_KEYS = {"writeoff_id", "invoice_id", "amount"}
WRITEOFF_TOTAL_KEYS = {
    "opening_allowance",
    "provision",
    "writeoffs_total",
    "recoveries_total",
    "ending_allowance",
    "pending_total",
    "item_count",
    "debit_total",
    "credit_total",
}


def validate_writeoff(payload: dict[str, Any]) -> None:
    _common(payload, WRITEOFF_KEYS, "fin-ar-bad-debt-writeoff-recov")
    totals = _exact(payload["totals"], WRITEOFF_TOTAL_KEYS, "totals")
    opening = _money_value(totals["opening_allowance"], "opening allowance")
    provision = _money_value(totals["provision"], "provision")
    if opening < 0 or provision < 0:
        _fail("opening allowance and provision must not be negative.")
    running = opening + provision
    rows = _arr(payload["rollforward"], "rollforward")
    if not rows:
        _fail("at least one rollforward row is required.")
    writeoffs_total = ZERO
    recoveries_total = ZERO
    written: dict[str, Decimal] = {}
    recovered: dict[str, Decimal] = {}
    for index, item in enumerate(rows, start=1):
        row = _exact(item, WRITEOFF_ROW_KEYS, "rollforward row")
        if _int_value(row["seq"], "rollforward sequence", 1, 1_000_000) != index:
            _fail("rollforward sequence is not consecutive.")
        kind = row["kind"]
        if kind not in {"writeoff", "recovery"}:
            _fail("rollforward kind must be writeoff or recovery.")
        _text(row["reference_id"], "rollforward reference")
        invoice_id = _text(row["invoice_id"], "rollforward invoice")
        amount = _money_value(row["amount"], "rollforward amount")
        applied = _bool_value(row["applied"], "rollforward applied")
        if amount <= 0 or not applied:
            _fail("rollforward rows must be positive and applied.")
        if kind == "writeoff":
            if invoice_id in written:
                _fail("rollforward repeats a written-off invoice.")
            written[invoice_id] = amount
            recovered[invoice_id] = ZERO
            running -= amount
            writeoffs_total += amount
        else:
            if invoice_id not in written:
                _fail("a recovery must follow its written-off invoice.")
            if recovered[invoice_id] + amount > written[invoice_id]:
                _fail("a recovery exceeds its written-off amount.")
            recovered[invoice_id] += amount
            running += amount
            recoveries_total += amount
        _same_money(_money_value(row["running_balance"], "running balance"), running, "running balance")
    if running < 0:
        _fail("ending allowance is below zero.")
    pending = _arr(payload["pending_writeoffs"], "pending writeoffs")
    pending_total = ZERO
    for item in pending:
        row = _exact(item, WRITEOFF_PENDING_KEYS, "pending writeoff")
        _text(row["writeoff_id"], "pending writeoff id")
        _text(row["invoice_id"], "pending invoice id")
        amount = _money_value(row["amount"], "pending amount")
        if amount <= 0:
            _fail("pending writeoff amounts must be positive.")
        pending_total += amount
    _same_money(_money_value(totals["writeoffs_total"], "writeoffs total"), writeoffs_total, "writeoffs total")
    _same_money(_money_value(totals["recoveries_total"], "recoveries total"), recoveries_total, "recoveries total")
    _same_money(_money_value(totals["ending_allowance"], "ending allowance"), running, "ending allowance")
    _same_money(_money_value(totals["pending_total"], "pending total"), pending_total, "pending total")
    if _int_value(totals["item_count"], "item count", 0, 1_000_000) != len(rows):
        _fail("item count does not match the rollforward.")
    if opening + provision - writeoffs_total + recoveries_total != running:
        _fail("allowance rollforward does not tie.")
    journal = _journal_lines(payload["journal_lines"], "journal lines")
    expected: list[dict[str, Any]] = []
    if provision > 0:
        expected.append({"account": "6300", "debit": provision, "credit": ZERO})
        expected.append({"account": "1290", "debit": ZERO, "credit": provision})
    if writeoffs_total > 0:
        expected.append({"account": "1290", "debit": writeoffs_total, "credit": ZERO})
        expected.append({"account": "1200", "debit": ZERO, "credit": writeoffs_total})
    if recoveries_total > 0:
        expected.append({"account": "1000", "debit": recoveries_total, "credit": ZERO})
        expected.append({"account": "1290", "debit": ZERO, "credit": recoveries_total})
    if len(journal) != len(expected):
        _fail("allowance journal lines do not match the rollforward activity.")
    for expected_row, row in zip(expected, journal):
        if row["account"] != expected_row["account"]:
            _fail("allowance journal account does not match the rollforward activity.")
        _same_money(row["debit"], expected_row["debit"], "allowance journal debit")
        _same_money(row["credit"], expected_row["credit"], "allowance journal credit")
    debit_total, credit_total = _journal_totals(journal)
    _same_money(_money_value(totals["debit_total"], "debit total"), debit_total, "debit total")
    _same_money(_money_value(totals["credit_total"], "credit total"), credit_total, "credit total")
    if debit_total != credit_total:
        _fail("allowance journal does not balance.")


# --------------------------------------------------------------------------- task 8

FIFO_KEYS = {"task_id", "as_of_date", "entity", "applications", "credits", "invoices", "totals", "proof"}
FIFO_APPLICATION_KEYS = {"credit_id", "invoice_id", "customer_id", "amount"}
FIFO_CREDIT_KEYS = {"credit_id", "customer_id", "amount", "date", "applied", "unapplied"}
FIFO_INVOICE_KEYS = {"invoice_id", "customer_id", "amount", "date", "disputed", "applied", "balance", "status"}
FIFO_TOTAL_KEYS = {
    "credits_total",
    "applied_total",
    "unapplied_total",
    "invoices_total",
    "invoice_open_total",
    "disputed_total",
    "application_count",
}


def validate_fifo(payload: dict[str, Any]) -> None:
    _common(payload, FIFO_KEYS, "fin-ar-unapplied-cash-fifo-map")
    credits = _arr(payload["credits"], "credits")
    invoices = _arr(payload["invoices"], "invoices")
    applications = _arr(payload["applications"], "applications")
    if not credits or not invoices:
        _fail("credits and invoices must both be present.")
    credit_map: dict[str, dict[str, Any]] = {}
    credit_total = ZERO
    applied_total = ZERO
    unapplied_total = ZERO
    for item in credits:
        row = _exact(item, FIFO_CREDIT_KEYS, "credit")
        credit_id = _text(row["credit_id"], "credit id")
        if credit_id in credit_map:
            _fail("credits repeat an id.")
        customer = _text(row["customer_id"], "credit customer")
        amount = _money_value(row["amount"], "credit amount")
        applied = _money_value(row["applied"], "credit applied")
        unapplied = _money_value(row["unapplied"], "credit unapplied")
        if amount <= 0 or applied < 0 or unapplied < 0 or applied + unapplied != amount:
            _fail("credit amounts do not tie.")
        credit_map[credit_id] = {
            "customer": customer,
            "amount": amount,
            "applied": applied,
            "unapplied": unapplied,
            "date": _date_value(row["date"], "credit date"),
            "id": credit_id,
        }
        credit_total += amount
        applied_total += applied
        unapplied_total += unapplied
    invoice_map: dict[str, dict[str, Any]] = {}
    invoice_total = ZERO
    invoice_open = ZERO
    disputed_total = ZERO
    invoice_applied = ZERO
    for item in invoices:
        row = _exact(item, FIFO_INVOICE_KEYS, "invoice")
        invoice_id = _text(row["invoice_id"], "invoice id")
        if invoice_id in invoice_map:
            _fail("invoices repeat an id.")
        customer = _text(row["customer_id"], "invoice customer")
        amount = _money_value(row["amount"], "invoice amount")
        when = _date_value(row["date"], "invoice date")
        disputed = _bool_value(row["disputed"], "invoice disputed")
        applied = _money_value(row["applied"], "invoice applied")
        balance = _money_value(row["balance"], "invoice balance")
        if amount <= 0 or applied < 0 or balance < 0 or applied + balance != amount:
            _fail("invoice amounts do not tie.")
        status = row["status"]
        if status not in {"paid", "open", "disputed"}:
            _fail("invoice status is not one of the allowed values.")
        if disputed:
            if status != "disputed" or applied != 0 or balance != amount:
                _fail("a disputed invoice must stay unpaid and fully open.")
            disputed_total += amount
        elif status != ("paid" if balance == 0 else "open"):
            _fail("invoice status does not match its balance.")
        invoice_map[invoice_id] = {
            "customer": customer,
            "amount": amount,
            "date": when,
            "disputed": disputed,
            "applied": applied,
            "balance": balance,
            "id": invoice_id,
        }
        invoice_total += amount
        invoice_open += balance
        invoice_applied += applied
    if applied_total != invoice_applied:
        _fail("credit applications do not tie to invoice applications.")
    if credit_total != applied_total + unapplied_total:
        _fail("credits do not tie to applied and unapplied amounts.")
    if invoice_total != invoice_applied + invoice_open:
        _fail("invoices do not tie to applied and open balances.")
    per_credit: dict[str, Decimal] = {}
    per_invoice: dict[str, Decimal] = {}
    by_credit: dict[str, list[tuple[date, str]]] = {}
    for item in applications:
        row = _exact(item, FIFO_APPLICATION_KEYS, "application")
        credit_id = _text(row["credit_id"], "application credit")
        invoice_id = _text(row["invoice_id"], "application invoice")
        if credit_id not in credit_map or invoice_id not in invoice_map:
            _fail("an application names an unknown credit or invoice.")
        credit = credit_map[credit_id]
        invoice = invoice_map[invoice_id]
        if row["customer_id"] != credit["customer"] or row["customer_id"] != invoice["customer"]:
            _fail("an application does not match its customer.")
        amount = _money_value(row["amount"], "application amount")
        if amount <= 0:
            _fail("application amounts must be positive.")
        if invoice["disputed"]:
            _fail("an application cannot clear a disputed invoice.")
        per_credit[credit_id] = per_credit.get(credit_id, ZERO) + amount
        per_invoice[invoice_id] = per_invoice.get(invoice_id, ZERO) + amount
        by_credit.setdefault(credit_id, []).append((invoice["date"], invoice_id))
    if set(per_credit.keys()) != {cid for cid, c in credit_map.items() if c["applied"] > 0}:
        _fail("credit application totals do not cover every applied credit.")
    for credit_id, credit in credit_map.items():
        if per_credit.get(credit_id, ZERO) != credit["applied"]:
            _fail("a credit application total does not match the credit row.")
        sequence = by_credit.get(credit_id, [])
        if sequence != sorted(sequence):
            _fail("applications are not in oldest-invoice order.")
    if set(per_invoice.keys()) != {iid for iid, i in invoice_map.items() if i["applied"] > 0}:
        _fail("invoice application totals do not cover every applied invoice.")
    for invoice_id, invoice in invoice_map.items():
        if per_invoice.get(invoice_id, ZERO) != invoice["applied"]:
            _fail("an invoice application total does not match the invoice row.")
    customers = {row["customer"] for row in credit_map.values()}
    for customer in customers:
        open_invoices = sorted(
            (i for i in invoice_map.values() if i["customer"] == customer and not i["disputed"]),
            key=lambda i: (i["date"], i["id"]),
        )
        for index, invoice in enumerate(open_invoices):
            if invoice["applied"] > 0:
                if any(older["balance"] > 0 for older in open_invoices[:index]):
                    _fail("a later invoice was cleared before an older open invoice.")
        customer_credits = [c for c in credit_map.values() if c["customer"] == customer]
        ordered_credits = sorted(customer_credits, key=lambda c: (c["date"], c["id"]))
        partial_seen = False
        for credit in ordered_credits:
            if credit["applied"] > 0 and partial_seen:
                _fail("a later credit was used before an earlier credit was exhausted.")
            if credit["unapplied"] > 0:
                partial_seen = True
    totals = _exact(payload["totals"], FIFO_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["credits_total"], "credits total"), credit_total, "credits total")
    _same_money(_money_value(totals["applied_total"], "applied total"), applied_total, "applied total")
    _same_money(_money_value(totals["unapplied_total"], "unapplied total"), unapplied_total, "unapplied total")
    _same_money(_money_value(totals["invoices_total"], "invoices total"), invoice_total, "invoices total")
    _same_money(_money_value(totals["invoice_open_total"], "open total"), invoice_open, "open total")
    _same_money(_money_value(totals["disputed_total"], "disputed total"), disputed_total, "disputed total")
    if _int_value(totals["application_count"], "application count", 0, 1_000_000) != len(applications):
        _fail("application count does not match the applications.")


# --------------------------------------------------------------------------- task 9

LIMIT_KEYS = {"task_id", "as_of_date", "entity", "past_due_threshold_days", "customers", "totals", "proof"}
LIMIT_CUSTOMER_KEYS = {
    "customer_id",
    "credit_limit",
    "ar_balance",
    "unbilled",
    "pending_order",
    "unapplied",
    "exposure",
    "available_credit",
    "past_due_days",
    "decision",
    "hold_reasons",
}
LIMIT_TOTAL_KEYS = {
    "total_limit",
    "total_exposure",
    "total_available_credit",
    "hold_count",
    "release_count",
    "hold_exposure",
}


def validate_credit_limit(payload: dict[str, Any]) -> None:
    _common(payload, LIMIT_KEYS, "fin-ar-credit-limit-order-hold")
    threshold = _int_value(payload["past_due_threshold_days"], "past due threshold", 1, 365)
    customers = _arr(payload["customers"], "customers")
    if not customers:
        _fail("at least one customer is required.")
    total_limit = ZERO
    total_exposure = ZERO
    hold_exposure = ZERO
    hold_count = 0
    release_count = 0
    seen: set[str] = set()
    for item in customers:
        row = _exact(item, LIMIT_CUSTOMER_KEYS, "customer")
        customer_id = _text(row["customer_id"], "customer id")
        if customer_id in seen:
            _fail("customers repeat an id.")
        seen.add(customer_id)
        limit = _money_value(row["credit_limit"], "credit limit")
        ar_balance = _money_value(row["ar_balance"], "ar balance")
        unbilled = _money_value(row["unbilled"], "unbilled")
        pending = _money_value(row["pending_order"], "pending order")
        unapplied = _money_value(row["unapplied"], "unapplied cash")
        exposure = _money_value(row["exposure"], "exposure")
        available = _money_value(row["available_credit"], "available credit")
        days = _int_value(row["past_due_days"], "past due days", 0, 100_000)
        if limit < 0 or ar_balance < 0 or unbilled < 0 or pending < 0 or unapplied < 0:
            _fail("credit inputs must not be negative.")
        expected_exposure = ar_balance + unbilled + pending - unapplied
        if exposure != expected_exposure:
            _fail("credit exposure does not tie to AR, backlog, and unapplied cash.")
        if available != limit - exposure:
            _fail("available credit does not tie to limit and exposure.")
        reasons: list[str] = []
        if exposure > limit:
            reasons.append("credit_limit_exceeded")
        if days > threshold:
            reasons.append("past_due_over_threshold")
        decision = "hold" if reasons else "release"
        if row["decision"] != decision:
            _fail("credit decision does not match the limit and past-due rules.")
        if row["hold_reasons"] != reasons:
            _fail("credit hold reasons do not match the rules.")
        total_limit += limit
        total_exposure += exposure
        if decision == "hold":
            hold_count += 1
            hold_exposure += exposure
        else:
            release_count += 1
    totals = _exact(payload["totals"], LIMIT_TOTAL_KEYS, "totals")
    _same_money(_money_value(totals["total_limit"], "total limit"), total_limit, "total limit")
    _same_money(_money_value(totals["total_exposure"], "total exposure"), total_exposure, "total exposure")
    _same_money(_money_value(totals["total_available_credit"], "total available"), total_limit - total_exposure, "total available")
    _same_money(_money_value(totals["hold_exposure"], "hold exposure"), hold_exposure, "hold exposure")
    if _int_value(totals["hold_count"], "hold count", 0, 1_000_000) != hold_count:
        _fail("hold count does not match the customers.")
    if _int_value(totals["release_count"], "release count", 0, 1_000_000) != release_count:
        _fail("release count does not match the customers.")


# --------------------------------------------------------------------------- task 10

DSO_KEYS = {"task_id", "as_of_date", "entity", "months", "totals", "proof"}
DSO_MONTH_KEYS = {"month", "credit_sales", "days", "consumed", "remaining_after", "days_counted", "status"}
DSO_TOTAL_KEYS = {"ending_ar", "consumed_total", "unexhausted_ar", "dso_days"}


def validate_dso(payload: dict[str, Any]) -> None:
    _common(payload, DSO_KEYS, "fin-ar-dso-countback-monthly")
    totals = _exact(payload["totals"], DSO_TOTAL_KEYS, "totals")
    ending_ar = _money_value(totals["ending_ar"], "ending AR")
    if ending_ar < 0:
        _fail("ending AR must not be negative.")
    months = _arr(payload["months"], "months")
    if not months:
        _fail("at least one month is required.")
    remaining = ending_ar
    consumed_total = ZERO
    dso = ZERO
    seen: set[str] = set()
    previous = ""
    for item in months:
        row = _exact(item, DSO_MONTH_KEYS, "month")
        name = _month_value(row["month"], "month name")
        if name in seen:
            _fail("months repeat a name.")
        if previous and name >= previous:
            _fail("months are not in countback order.")
        seen.add(name)
        previous = name
        sales = _money_value(row["credit_sales"], "credit sales")
        days = _int_value(row["days"], "month days", 28, 31)
        consumed = _money_value(row["consumed"], "month consumed")
        remaining_after = _money_value(row["remaining_after"], "month remaining")
        days_counted = _day_value(row["days_counted"], "days counted")
        if sales <= 0 or consumed < 0:
            _fail("credit sales must be positive and consumed must be nonnegative.")
        if remaining <= 0:
            expected_consumed = ZERO
            expected_days = ZERO
            expected_remaining = remaining
            status = "untouched"
        elif remaining >= sales:
            expected_consumed = sales
            expected_days = Decimal(days)
            expected_remaining = remaining - sales
            status = "fully_consumed"
        else:
            expected_consumed = remaining
            expected_days = _q2(Decimal(days) * remaining / sales)
            expected_remaining = ZERO
            status = "partially_consumed"
        if consumed != expected_consumed:
            _fail("month consumed sales do not match the countback.")
        if days_counted != expected_days:
            _fail("month days counted do not match the countback.")
        if remaining_after != expected_remaining:
            _fail("month remaining AR does not match the countback.")
        if row["status"] != status:
            _fail("month status does not match the countback.")
        consumed_total += consumed
        dso += days_counted
        remaining = expected_remaining
    _same_money(_money_value(totals["consumed_total"], "consumed total"), consumed_total, "consumed total")
    _same_money(_money_value(totals["unexhausted_ar"], "unexhausted AR"), remaining, "unexhausted AR")
    if _day_value(totals["dso_days"], "dso days") != _q2(dso):
        _fail("DSO days do not tie to the month days counted.")
    if consumed_total + remaining != ending_ar:
        _fail("consumed sales and unexhausted AR do not tie to ending AR.")


VALIDATORS = {
    "fin-ar-lockbox-cash-app-match": validate_lockbox,
    "fin-ar-shortpay-reason-coding": validate_shortpay,
    "fin-ar-credit-memo-tax-calc": validate_credit_memo,
    "fin-ar-unearned-discount-claw": validate_discount,
    "fin-ar-dunning-tier-queue-gen": validate_dunning,
    "fin-ar-cecl-rollrate-allowance": validate_cecl,
    "fin-ar-bad-debt-writeoff-recov": validate_writeoff,
    "fin-ar-unapplied-cash-fifo-map": validate_fifo,
    "fin-ar-credit-limit-order-hold": validate_credit_limit,
    "fin-ar-dso-countback-monthly": validate_dso,
}


def _run_validator(validator: Any, payload: dict[str, Any]) -> list[str]:
    try:
        validator(payload)
    except BadOutput as exc:
        return [str(exc)]
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return ["FIX: Report fields do not satisfy the task rules."]
    return []


def check_runtime(input_text: str, output: str) -> list[str]:
    del input_text
    payload, fixes = parse_output(output)
    if fixes:
        return fixes
    if not isinstance(payload, dict):
        return ["FIX: Output must be one JSON report object."]
    task_id = payload.get("task_id")
    validator = VALIDATORS.get(task_id) if isinstance(task_id, str) else None
    if validator is None:
        return ["FIX: task_id is not one of the known AR task ids."]
    return _run_validator(validator, payload)


# --------------------------------------------------------------------------- grade


def _expected_payload(case: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = _loads(expected.strip())
        except (ValueError, json.JSONDecodeError):
            return None, ["FIX: The expected report is not valid JSON."]
    if not isinstance(expected, dict):
        return None, ["FIX: The expected report must be a JSON object."]
    return expected, []


def _diff(expected: Any, actual: Any, path: str, problems: list[str]) -> None:
    if len(problems) >= MAX_PROBLEMS:
        return
    label = path or "report"
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            problems.append(f"FIX: {label} must be a JSON object.")
            return
        if set(expected.keys()) != set(actual.keys()):
            problems.append(f"FIX: {label} does not have the expected fields.")
            return
        for key in expected:
            _diff(expected[key], actual[key], f"{path}.{key}" if path else key, problems)
        return
    if isinstance(expected, list):
        if not isinstance(actual, list):
            problems.append(f"FIX: {label} must be a JSON array.")
            return
        if len(expected) != len(actual):
            problems.append(f"FIX: {label} does not have the expected number of items.")
            return
        for index, (left, right) in enumerate(zip(expected, actual)):
            _diff(left, right, f"{path}[{index}]", problems)
        return
    if isinstance(expected, bool) or isinstance(actual, bool):
        if expected is not actual:
            problems.append(f"FIX: {label} does not match the expected value.")
        return
    if expected != actual:
        problems.append(f"FIX: {label} does not match the expected value.")


def _grade_common(case: dict[str, Any], output: str, validator: Any, expected_task: str) -> list[str]:
    problems = check_runtime(case.get("input", ""), output)
    if problems:
        return problems
    if case.get("task_id") != expected_task:
        return ["FIX: The case task id does not match this grading method."]
    expected, fixes = _expected_payload(case)
    if fixes:
        return fixes
    if expected.get("task_id") != expected_task:
        return ["FIX: The expected report task id does not match the case."]
    expected_problems = _run_validator(validator, expected)
    if expected_problems:
        return ["FIX: The expected report does not satisfy its own task rules."]
    actual, fixes = parse_output(output)
    if fixes or not isinstance(actual, dict):
        return fixes or ["FIX: Output must be one JSON report object."]
    differences: list[str] = []
    _diff(expected, actual, "", differences)
    return differences


def grade_lockbox(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_lockbox, "fin-ar-lockbox-cash-app-match")


def grade_shortpay(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_shortpay, "fin-ar-shortpay-reason-coding")


def grade_credit_memo(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_credit_memo, "fin-ar-credit-memo-tax-calc")


def grade_discount(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_discount, "fin-ar-unearned-discount-claw")


def grade_dunning(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_dunning, "fin-ar-dunning-tier-queue-gen")


def grade_cecl(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_cecl, "fin-ar-cecl-rollrate-allowance")


def grade_writeoff(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_writeoff, "fin-ar-bad-debt-writeoff-recov")


def grade_fifo(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_fifo, "fin-ar-unapplied-cash-fifo-map")


def grade_credit_limit(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_credit_limit, "fin-ar-credit-limit-order-hold")


def grade_dso(case: dict[str, Any], output: str) -> list[str]:
    return _grade_common(case, output, validate_dso, "fin-ar-dso-countback-monthly")


GRADERS = {
    "fin-ar-lockbox-cash-app-match": grade_lockbox,
    "fin-ar-shortpay-reason-coding": grade_shortpay,
    "fin-ar-credit-memo-tax-calc": grade_credit_memo,
    "fin-ar-unearned-discount-claw": grade_discount,
    "fin-ar-dunning-tier-queue-gen": grade_dunning,
    "fin-ar-cecl-rollrate-allowance": grade_cecl,
    "fin-ar-bad-debt-writeoff-recov": grade_writeoff,
    "fin-ar-unapplied-cash-fifo-map": grade_fifo,
    "fin-ar-credit-limit-order-hold": grade_credit_limit,
    "fin-ar-dso-countback-monthly": grade_dso,
}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    if not isinstance(case, dict):
        return ["FIX: The grading case must be a JSON object."]
    task_id = case.get("task_id")
    grader = GRADERS.get(task_id) if isinstance(task_id, str) else None
    if grader is None:
        return ["FIX: The grading case task id is not a known AR task."]
    return grader(case, output)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        case = _loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError, json.JSONDecodeError):
        print("FIX: The case or output file could not be read.")
        return 1
    if not isinstance(case, dict):
        print("FIX: The case must be a JSON object.")
        return 1
    problems = check_grade(case, output) if args.phase == "grade" else check_runtime(case.get("input", ""), output)
    if not problems:
        print("PASS")
        return 0
    for problem in problems[:MAX_PROBLEMS]:
        print(problem)
    return 1


if __name__ == "__main__":
    sys.exit(main())
