#!/usr/bin/env python3
"""Render an accounting task card into one deterministic answer card.

The <=3B student copies the task ID and every brief line into one two-key JSON
card. This script owns every sum, ratio, bucket, schedule and tie-out. It parses
the copied rows tolerantly, refuses a card whose rows belong to another task,
dispatches on task_id to twenty dedicated solvers, and prints one canonical
compact JSON card with task_id and answer lines. Money math uses Decimal with
ROUND_HALF_UP on integer cents. Invalid cards exit 1 with rule-only FIX lines.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "ap-three-way-match",
    "ar-aging-buckets",
    "bank-feed-tx-reconcile",
    "bank-ledger-reconcile",
    "contractor-1099-threshold",
    "credit-card-statement-opt",
    "crypto-fifo-cost-basis",
    "debt-payoff-avalanche",
    "deferred-revenue-sched",
    "depreciation-schedule",
    "double-entry-journal",
    "estimated-quarterly-tax",
    "fixed-asset-register-tie",
    "fx-expense-reconcile",
    "gl-account-classify",
    "late-fee-interest-calc",
    "loan-amortization-table",
    "local-eit-lst-tax-prep",
    "medical-bill-itemized-audit",
    "net-worth-rollup",
)

DATA_LABEL = {
    "ap-three-way-match": "lines",
    "ar-aging-buckets": "invoices",
    "bank-feed-tx-reconcile": "transactions",
    "bank-ledger-reconcile": "items",
    "contractor-1099-threshold": "vendors",
    "credit-card-statement-opt": "cards",
    "crypto-fifo-cost-basis": "trades",
    "debt-payoff-avalanche": "debts",
    "deferred-revenue-sched": "subscriptions",
    "depreciation-schedule": "assets",
    "double-entry-journal": "journal",
    "estimated-quarterly-tax": "quarters",
    "fixed-asset-register-tie": "classes",
    "fx-expense-reconcile": "expenses",
    "gl-account-classify": "memos",
    "late-fee-interest-calc": "receivables",
    "loan-amortization-table": "extras",
    "local-eit-lst-tax-prep": "wages",
    "medical-bill-itemized-audit": "claims",
    "net-worth-rollup": "accounts",
}

DATA_WIDTH = {
    "ap-three-way-match": 7,
    "ar-aging-buckets": 3,
    "bank-feed-tx-reconcile": 6,
    "bank-ledger-reconcile": 5,
    "contractor-1099-threshold": 5,
    "credit-card-statement-opt": 5,
    "crypto-fifo-cost-basis": 5,
    "debt-payoff-avalanche": 4,
    "deferred-revenue-sched": 4,
    "depreciation-schedule": 4,
    "double-entry-journal": 4,
    "estimated-quarterly-tax": 3,
    "fixed-asset-register-tie": 5,
    "fx-expense-reconcile": 5,
    "gl-account-classify": 3,
    "late-fee-interest-calc": 3,
    "loan-amortization-table": 3,
    "local-eit-lst-tax-prep": 2,
    "medical-bill-itemized-audit": 5,
    "net-worth-rollup": 4,
}

TASK_PARAMS = {
    "ap-three-way-match": ("tolerance_cents",),
    "ar-aging-buckets": ("min_amount_cents",),
    "bank-feed-tx-reconcile": ("opening_chk_cents", "opening_sav_cents", "window_days"),
    "bank-ledger-reconcile": ("bank_balance_cents", "book_balance_cents", "window_days"),
    "contractor-1099-threshold": ("tax_year", "threshold_cents"),
    "credit-card-statement-opt": ("alert_pct",),
    "crypto-fifo-cost-basis": ("method", "long_days"),
    "debt-payoff-avalanche": ("budget_cents",),
    "deferred-revenue-sched": ("policy",),
    "depreciation-schedule": ("months_elapsed",),
    "double-entry-journal": ("coa",),
    "estimated-quarterly-tax": ("prior_tax_cents", "prior_agi_cents", "ytd_income_cents"),
    "fixed-asset-register-tie": ("method",),
    "fx-expense-reconcile": ("base",),
    "gl-account-classify": ("rules", "review_below_bp"),
    "late-fee-interest-calc": ("grace_days", "daily_rate_bp"),
    "loan-amortization-table": ("principal_cents", "apr_bp", "term_months"),
    "local-eit-lst-tax-prep": ("municipality", "eit_rate_bp", "lst_cents", "exempt"),
    "medical-bill-itemized-audit": ("tolerance_cents",),
    "net-worth-rollup": ("currency",),
}

TASK_SIGNATURES = {
    task: frozenset({"entity", "date", "params", DATA_LABEL[task]})
    | frozenset("param:" + name for name in TASK_PARAMS[task])
    for task in TASK_IDS
}

RESULT_KEYS = {
    "ap-three-way-match": ("exceptions", "qty_variance_units", "price_variance_cents", "accepted_cents", "verdict"),
    "ar-aging-buckets": ("current_cents", "b30_cents", "b60_cents", "b90_cents", "b90p_cents", "total_cents"),
    "bank-feed-tx-reconcile": ("posted_count", "dropped_pending", "transfer_pairs", "chk_cents", "sav_cents", "net_cents"),
    "bank-ledger-reconcile": ("matched", "bank_only", "book_only", "adjusted_bank_cents", "adjusted_book_cents", "tie"),
    "contractor-1099-threshold": ("eligible", "total_1099_cents", "excluded_card_cents", "missing_w9", "top_vendor"),
    "credit-card-statement-opt": ("util_pct", "total_balance_cents", "total_limit_cents", "over_alert", "earliest_due", "days_to_due"),
    "crypto-fifo-cost-basis": ("disposed_units", "basis_cents", "gain_cents", "short_gain_cents", "long_gain_cents", "remaining_units"),
    "debt-payoff-avalanche": ("avalanche_months", "snowball_months", "avalanche_interest_cents", "snowball_interest_cents", "interest_saved_cents", "debts"),
    "deferred-revenue-sched": ("billed_cents", "recognized_cents", "deferred_cents", "monthly_cents", "months"),
    "depreciation-schedule": ("monthly_cents", "cumulative_cents", "nbv_cents", "remaining_cents", "assets"),
    "double-entry-journal": ("entries", "debits_cents", "credits_cents", "balanced", "coa_violations"),
    "estimated-quarterly-tax": ("safe_harbor_pct", "required_cents", "installment_cents", "q4_cents", "paid_cents", "balance_due_cents"),
    "fixed-asset-register-tie": ("classes", "opening_cents", "additions_cents", "disposals_cents", "depreciation_cents", "closing_cents"),
    "fx-expense-reconcile": ("lines", "base_total_cents", "fx_variance_cents", "currencies", "largest"),
    "gl-account-classify": ("memos", "classified", "unmapped", "review", "top_code"),
    "late-fee-interest-calc": ("invoices", "overdue", "max_days_late", "fee_cents", "balance_due_cents"),
    "loan-amortization-table": ("payment_cents", "payoff_months", "total_interest_cents", "total_paid_cents", "final_balance_cents"),
    "local-eit-lst-tax-prep": ("municipality", "wages_cents", "eit_cents", "lst_cents", "total_cents", "collector"),
    "medical-bill-itemized-audit": ("bill_lines", "eob_lines", "duplicates", "overcharge_cents", "patient_resp_cents", "status"),
    "net-worth-rollup": ("liquid_cents", "investment_cents", "property_cents", "debt_cents", "total_assets_cents", "net_worth_cents"),
}

COMMON_KEYS = ("entity", "date", "record_count", "rows", "params", "records")

_LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,31})\s*[:=]\s*(.*)$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_INT_RE = re.compile(r"^-?\d+$")
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_CODE_RE = re.compile(r"^\d{4}$")
_CCY_RE = re.compile(r"^[A-Z]{3}$")
_RATE_RE = re.compile(r"^\d+(?:\.\d+)?$")
_SKIP_LABELS = {"task", "task id", "taskid"}
_BAD_VALUE = re.compile(r"[|;]")


class CardError(ValueError):
    """A card that cannot be rendered; the message is a rule-only FIX line."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm_label(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.strip().lower()).strip()


def _clean_value(text: str, limit: int = 96) -> str:
    value = text.strip()
    if not value or len(value) > limit:
        _fail("FIX: every copied value must be one short printable line.")
    if not value.isascii() or any(ord(ch) < 32 for ch in value) or _BAD_VALUE.search(value):
        _fail("FIX: every copied value must be plain ASCII without a pipe or semicolon inside a value.")
    return value


def _parse_card(raw: str) -> tuple[str, list[str]]:
    text = raw.strip()
    if not text:
        _fail("FIX: output is empty; copy the brief lines into one JSON card.")
    if "```" in text:
        _fail("FIX: remove markdown fences and output one JSON object.")
    if not (text.startswith("{") and text.endswith("}")):
        _fail("FIX: output must be one JSON object starting with { and ending with }.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        _fail("FIX: repair the JSON syntax and output the whole card again.")
    if not isinstance(data, dict) or set(data) != {"task_id", "lines"}:
        _fail("FIX: the card must contain exactly two keys: task_id and lines.")
    task = data["task_id"]
    if not isinstance(task, str) or task not in TASK_IDS:
        _fail("FIX: task_id must be one of the twenty listed task IDs.")
    lines = data["lines"]
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be an array of strings.")
    kept = [line.strip() for line in lines if line.strip()]
    if not kept:
        _fail("FIX: lines must copy every non-empty brief line.")
    return task, kept


def _sections(lines: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for raw in lines:
        text = raw.strip()
        for bullet in ("- ", "* ", "+ "):
            if text.startswith(bullet):
                text = text[len(bullet):].strip()
                break
        if not text:
            continue
        match = _LABEL_RE.match(text)
        if match is None:
            continue
        label = _norm_label(match.group(1))
        if label in _SKIP_LABELS:
            continue
        value = match.group(2).strip()
        if not value:
            continue
        if label in found:
            _fail("FIX: remove the duplicate brief label.")
        found[label] = value
    if not found:
        _fail("FIX: copy every KEY: value line from the brief card.")
    return found


def _param_parts(text: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for piece in text.split(";"):
        chunk = piece.strip()
        if not chunk:
            continue
        if "=" not in chunk:
            _fail("FIX: every Params entry must be name=value.")
        key, value = (side.strip() for side in chunk.split("=", 1))
        if not _NAME_RE.fullmatch(key):
            _fail("FIX: every Params name must be a lowercase identifier.")
        if key in parts:
            _fail("FIX: remove the duplicate Params name.")
        parts[key] = _clean_value(value, 64)
    return parts


def _parse_params(text: str, task: str) -> dict[str, object]:
    parts = _param_parts(text)
    if set(parts) != set(TASK_PARAMS[task]):
        _fail("FIX: use exactly the parameter names this task declares.")
    params: dict[str, object] = {}
    for name, value in parts.items():
        params[name] = int(value) if _INT_RE.fullmatch(value) else value
    return params


def _parse_records(text: str, width: int) -> list[tuple[str, ...]]:
    records: list[tuple[str, ...]] = []
    for piece in text.split(";"):
        chunk = piece.strip()
        if not chunk:
            continue
        fields = tuple(field.strip() for field in chunk.split("|"))
        if len(fields) != width or any(not field for field in fields):
            _fail("FIX: every data record must hold exactly the declared fields.")
        records.append(fields)
    if not records or len(records) > 12:
        _fail("FIX: the brief data line must hold between one and twelve records.")
    return records


def _check_route(task: str, sections: dict[str, str], params: dict[str, str]) -> None:
    keys = frozenset(sections) | frozenset("param:" + name for name in params)
    if keys == TASK_SIGNATURES[task]:
        return
    matches = [other for other in TASK_IDS if TASK_SIGNATURES[other] == keys]
    if matches and matches[0] != task:
        _fail("FIX: copied lines match " + matches[0] + " keys, set task_id to " + matches[0] + ".")
    _fail("FIX: the copied lines do not match this task's declared labels.")


def parse_brief(task: str, lines: list[str]) -> dict:
    sections = _sections(lines)
    if "entity" not in sections or "date" not in sections or "params" not in sections:
        _fail("FIX: the copied lines are not a complete brief card.")
    param_text = _param_parts(sections["params"])
    _check_route(task, sections, param_text)
    entity = _clean_value(sections["entity"], 64)
    date = _clean_value(sections["date"], 32)
    if not _DATE_RE.fullmatch(date) or not _valid_date(date):
        _fail("FIX: this task Date must use a real YYYY-MM-DD date.")
    params = _parse_params(sections["params"], task)
    label = DATA_LABEL[task]
    if label not in sections:
        _fail("FIX: copy the brief data line with its declared label.")
    records = _parse_records(sections[label], DATA_WIDTH[task])
    return {"task": task, "entity": entity, "date": date, "params": params, "records": records}


def _valid_date(text: str) -> bool:
    try:
        datetime.date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError:
        return False
    return True


def _to_int(value: object) -> int:
    text = str(value).strip()
    if not _INT_RE.fullmatch(text):
        _fail("FIX: this field must be an integer.")
    return int(text)


def _dec(value: object) -> Decimal:
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        _fail("FIX: this field must be a decimal number.")
    if not number.is_finite():
        _fail("FIX: this field must be a finite decimal number.")
    return number


def _quant(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _cents(value: Decimal) -> int:
    return int(_quant(value, 0))


def _fmt(value: Decimal, places: int) -> str:
    return format(_quant(value, places), "." + str(places) + "f")


def _day(text: str) -> datetime.date:
    if not _DATE_RE.fullmatch(text) or not _valid_date(text):
        _fail("FIX: every date must use a real YYYY-MM-DD date.")
    return datetime.date(int(text[0:4]), int(text[5:7]), int(text[8:10]))


def _positive(value: object, label: str) -> int:
    number = _to_int(value)
    if number <= 0:
        _fail("FIX: " + label + " must be a positive integer.")
    return number


def _nonnegative(value: object, label: str) -> int:
    number = _to_int(value)
    if number < 0:
        _fail("FIX: " + label + " must be zero or greater.")
    return number


def _solve_ap_three_way(ctx: dict) -> dict[str, str]:
    tolerance = _nonnegative(ctx["params"]["tolerance_cents"], "tolerance_cents")
    exceptions = 0
    qty_variance = 0
    price_variance = 0
    accepted = 0
    seen_ids: set[str] = set()
    for row in ctx["records"]:
        if row[0] in seen_ids:
            _fail("FIX: every PO line ID must be unique; repeated line IDs cannot be matched.")
        seen_ids.add(row[0])
        po_qty = _nonnegative(row[2], "ordered quantity")
        po_unit = _positive(row[3], "PO unit price")
        received = _nonnegative(row[4], "received quantity")
        invoiced = _nonnegative(row[5], "invoiced quantity")
        inv_unit = _positive(row[6], "invoice unit price")
        authorized = min(po_qty, received)
        qty_gap = invoiced - authorized
        qty_variance += qty_gap
        price_variance += (inv_unit - po_unit) * invoiced
        accepted += min(po_qty, received, invoiced) * po_unit
        if received > po_qty or qty_gap > 0 or abs(inv_unit - po_unit) > tolerance:
            exceptions += 1
    return {
        "exceptions": str(exceptions),
        "qty_variance_units": str(qty_variance),
        "price_variance_cents": str(price_variance),
        "accepted_cents": str(accepted),
        "verdict": "HOLD" if exceptions else "RELEASE",
    }


def _solve_ar_aging(ctx: dict) -> dict[str, str]:
    floor = _nonnegative(ctx["params"]["min_amount_cents"], "min_amount_cents")
    as_of = _day(ctx["date"])
    buckets = {"current": 0, "b30": 0, "b60": 0, "b90": 0, "b90p": 0}
    total = 0
    for row in ctx["records"]:
        due = _day(row[1])
        amount = _to_int(row[2])
        if amount < floor:
            continue
        days = (as_of - due).days
        if days <= 0:
            buckets["current"] += amount
        elif days <= 30:
            buckets["b30"] += amount
        elif days <= 60:
            buckets["b60"] += amount
        elif days <= 90:
            buckets["b90"] += amount
        else:
            buckets["b90p"] += amount
        total += amount
    return {
        "current_cents": str(buckets["current"]),
        "b30_cents": str(buckets["b30"]),
        "b60_cents": str(buckets["b60"]),
        "b90_cents": str(buckets["b90"]),
        "b90p_cents": str(buckets["b90p"]),
        "total_cents": str(total),
    }


def _solve_bank_feed(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    balances = {
        "CHK": _nonnegative(params["opening_chk_cents"], "opening_chk_cents"),
        "SAV": _nonnegative(params["opening_sav_cents"], "opening_sav_cents"),
    }
    window = _nonnegative(params["window_days"], "window_days")
    pending = []
    posted = []
    for row in ctx["records"]:
        account = row[1]
        status = row[3]
        if account not in balances:
            _fail("FIX: every transaction account must be CHK or SAV.")
        if status not in {"pending", "posted"}:
            _fail("FIX: every transaction status must be pending or posted.")
        amount = _to_int(row[4])
        if amount == 0:
            _fail("FIX: every transaction amount must be nonzero.")
        item = {"account": account, "date": _day(row[2]), "amount": amount, "merchant": row[5].casefold()}
        (posted if status == "posted" else pending).append(item)
    used = [False] * len(posted)
    dropped = 0
    for item in pending:
        for index, target in enumerate(posted):
            if used[index]:
                continue
            if target["account"] != item["account"] or target["amount"] != item["amount"]:
                continue
            if target["merchant"] != item["merchant"]:
                continue
            if abs((target["date"] - item["date"]).days) > window:
                continue
            used[index] = True
            dropped += 1
            break
    pairs = 0
    taken = [False] * len(posted)
    for i, left in enumerate(posted):
        if taken[i]:
            continue
        for j in range(i + 1, len(posted)):
            right = posted[j]
            if taken[j] or left["account"] == right["account"]:
                continue
            if left["amount"] != -right["amount"]:
                continue
            if abs((left["date"] - right["date"]).days) > window:
                continue
            taken[i] = taken[j] = True
            pairs += 1
            break
    for index, item in enumerate(posted):
        balances[item["account"]] += item["amount"]
    chk = balances["CHK"]
    sav = balances["SAV"]
    return {
        "posted_count": str(len(posted)),
        "dropped_pending": str(dropped),
        "transfer_pairs": str(pairs),
        "chk_cents": str(chk),
        "sav_cents": str(sav),
        "net_cents": str(chk + sav),
    }


def _solve_bank_ledger(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    bank_balance = _to_int(params["bank_balance_cents"])
    book_balance = _to_int(params["book_balance_cents"])
    window = _nonnegative(params["window_days"], "window_days")
    bank = []
    book = []
    for row in ctx["records"]:
        source = row[1]
        if source not in {"bank", "book"}:
            _fail("FIX: every item source must be bank or book.")
        item = {"ref": row[0], "date": _day(row[2]), "amount": _to_int(row[3])}
        (bank if source == "bank" else book).append(item)
    used = [False] * len(book)
    bank_used = [False] * len(bank)
    matched = 0
    for bank_index, item in enumerate(bank):
        for index, target in enumerate(book):
            if used[index]:
                continue
            if target["amount"] != item["amount"]:
                continue
            if abs((target["date"] - item["date"]).days) > window:
                continue
            used[index] = True
            bank_used[bank_index] = True
            matched += 1
            break
    bank_unmatched = [item for index, item in enumerate(bank) if not bank_used[index]]
    book_unmatched = [item for index, item in enumerate(book) if not used[index]]
    adjusted_bank = bank_balance + sum(item["amount"] for item in book_unmatched)
    adjusted_book = book_balance + sum(item["amount"] for item in bank_unmatched)
    return {
        "matched": str(matched),
        "bank_only": str(len(bank_unmatched)),
        "book_only": str(len(book_unmatched)),
        "adjusted_bank_cents": str(adjusted_bank),
        "adjusted_book_cents": str(adjusted_book),
        "tie": "YES" if adjusted_bank == adjusted_book else "NO",
    }


def _solve_1099(ctx: dict) -> dict[str, str]:
    threshold = _nonnegative(ctx["params"]["threshold_cents"], "threshold_cents")
    excluded_card = 0
    totals: dict[str, int] = {}
    missing: dict[str, bool] = {}
    for row in ctx["records"]:
        method = row[3]
        if method not in {"ACH", "CHECK", "CARD"}:
            _fail("FIX: every payment method must be ACH, CHECK or CARD.")
        amount = _positive(row[2], "vendor payment")
        if method == "CARD":
            excluded_card += amount
            continue
        totals[row[1]] = totals.get(row[1], 0) + amount
        if row[1] not in missing:
            missing[row[1]] = row[4] == "-"
        elif row[4] == "-":
            missing[row[1]] = True
    eligible = [vendor for vendor, total in totals.items() if total >= threshold]
    eligible_total = sum(totals[vendor] for vendor in eligible)
    top = "-"
    if eligible:
        top = sorted(eligible, key=lambda vendor: (-totals[vendor], vendor))[0]
    return {
        "eligible": str(len(eligible)),
        "total_1099_cents": str(eligible_total),
        "excluded_card_cents": str(excluded_card),
        "missing_w9": str(sum(1 for vendor in eligible if missing.get(vendor))),
        "top_vendor": top,
    }


def _solve_credit_cards(ctx: dict) -> dict[str, str]:
    alert = _nonnegative(ctx["params"]["alert_pct"], "alert_pct")
    as_of = _day(ctx["date"])
    balance_total = 0
    limit_total = 0
    over = 0
    dues = []
    for row in ctx["records"]:
        balance = _nonnegative(row[1], "card balance")
        limit = _positive(row[2], "card limit")
        _nonnegative(row[3], "card APR")
        due = _day(row[4])
        if due < as_of:
            _fail("FIX: every card due date must follow the report date.")
        balance_total += balance
        limit_total += limit
        if Decimal(balance) * Decimal(100) > Decimal(limit) * Decimal(alert):
            over += 1
        dues.append(due)
    if limit_total <= 0:
        _fail("FIX: the card limits must sum to a positive number.")
    util = Decimal(balance_total) * Decimal(100) / Decimal(limit_total)
    earliest = min(dues)
    return {
        "util_pct": _fmt(util, 2),
        "total_balance_cents": str(balance_total),
        "total_limit_cents": str(limit_total),
        "over_alert": str(over),
        "earliest_due": earliest.isoformat(),
        "days_to_due": str((earliest - as_of).days),
    }


def _solve_crypto(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    method = str(params["method"]).upper()
    if method not in {"FIFO", "LIFO"}:
        _fail("FIX: the cost-basis method must be FIFO or LIFO.")
    long_days = _nonnegative(params["long_days"], "long_days")
    lots: list[dict] = []
    last_date = None
    disposed = 0
    basis_total = 0
    short_gain = 0
    long_gain = 0
    for row in ctx["records"]:
        kind = row[1]
        if kind not in {"buy", "sell"}:
            _fail("FIX: every trade kind must be buy or sell.")
        trade_date = _day(row[2])
        if last_date is not None and trade_date < last_date:
            _fail("FIX: list the trades in date order.")
        last_date = trade_date
        qty = _positive(row[3], "trade quantity")
        amount = _positive(row[4], "trade amount")
        if kind == "buy":
            lots.append({"date": trade_date, "qty": qty, "cost": amount})
            continue
        available = sum(lot["qty"] for lot in lots)
        if qty > available:
            _fail("FIX: a sell quantity cannot exceed the units still held.")
        order = range(len(lots)) if method == "FIFO" else range(len(lots) - 1, -1, -1)
        remaining = qty
        taken = []
        for index in order:
            lot = lots[index]
            if remaining == 0:
                break
            if lot["qty"] == 0:
                continue
            take = min(lot["qty"], remaining)
            cost = lot["cost"] if take == lot["qty"] else _cents(Decimal(lot["cost"]) * Decimal(take) / Decimal(lot["qty"]))
            lot["qty"] -= take
            lot["cost"] -= cost
            remaining -= take
            taken.append((take, cost, (trade_date - lot["date"]).days))
        allocated = 0
        for position, (take, cost, held) in enumerate(taken):
            if position == len(taken) - 1:
                proceeds = amount - allocated
            else:
                proceeds = _cents(Decimal(amount) * Decimal(take) / Decimal(qty))
            allocated += proceeds
            gain = proceeds - cost
            if held <= long_days:
                short_gain += gain
            else:
                long_gain += gain
            basis_total += cost
        disposed += qty
    remaining_units = sum(lot["qty"] for lot in lots)
    return {
        "disposed_units": str(disposed),
        "basis_cents": str(basis_total),
        "gain_cents": str(short_gain + long_gain),
        "short_gain_cents": str(short_gain),
        "long_gain_cents": str(long_gain),
        "remaining_units": str(remaining_units),
    }


def _payoff(debts: list[dict], budget: int, key) -> tuple[int, int]:
    active = [dict(debt) for debt in debts]
    months = 0
    interest_total = 0
    while active and months < 600:
        months += 1
        for debt in active:
            interest = _cents(Decimal(debt["balance"]) * Decimal(debt["apr_bp"]) / Decimal(10000) / Decimal(12))
            debt["balance"] += interest
            interest_total += interest
        pool = budget
        for debt in active:
            pay = min(debt["min_cents"], debt["balance"])
            debt["balance"] -= pay
            pool -= pay
        for debt in sorted(active, key=key):
            if pool <= 0:
                break
            pay = min(pool, debt["balance"])
            debt["balance"] -= pay
            pool -= pay
        active = [debt for debt in active if debt["balance"] > 0]
    if active:
        _fail("FIX: the budget cannot retire these debts within 600 months.")
    return months, interest_total


def _solve_debt(ctx: dict) -> dict[str, str]:
    budget = _positive(ctx["params"]["budget_cents"], "budget_cents")
    debts = []
    for row in ctx["records"]:
        balance = _positive(row[1], "debt balance")
        apr = _nonnegative(row[2], "debt APR")
        minimum = _positive(row[3], "minimum payment")
        debts.append({"id": row[0], "balance": balance, "apr_bp": apr, "min_cents": minimum})
    if budget < sum(debt["min_cents"] for debt in debts):
        _fail("FIX: the budget must cover every minimum payment.")
    avalanche_months, avalanche_interest = _payoff(
        debts, budget, key=lambda debt: (-debt["apr_bp"], debt["id"])
    )
    snowball_months, snowball_interest = _payoff(
        debts, budget, key=lambda debt: (debt["balance"], debt["id"])
    )
    return {
        "avalanche_months": str(avalanche_months),
        "snowball_months": str(snowball_months),
        "avalanche_interest_cents": str(avalanche_interest),
        "snowball_interest_cents": str(snowball_interest),
        "interest_saved_cents": str(snowball_interest - avalanche_interest),
        "debts": str(len(debts)),
    }


def _month_index(value: datetime.date) -> int:
    return value.year * 12 + value.month


def _solve_deferred(ctx: dict) -> dict[str, str]:
    if str(ctx["params"]["policy"]) != "monthly":
        _fail("FIX: the revenue policy must be monthly.")
    as_of = _month_index(_day(ctx["date"]))
    billed = 0
    recognized = 0
    monthly_total = 0
    month_total = 0
    for row in ctx["records"]:
        start = _day(row[1])
        end = _day(row[2])
        amount = _positive(row[3], "subscription amount")
        months = _month_index(end) - _month_index(start) + 1
        if months < 1:
            _fail("FIX: every subscription end date must follow its start date.")
        monthly = amount // months
        elapsed = as_of - _month_index(start) + 1
        elapsed = max(0, min(months, elapsed))
        if elapsed == 0:
            earned = 0
        elif elapsed >= months:
            earned = amount
        else:
            earned = monthly * elapsed
        billed += amount
        recognized += earned
        monthly_total += monthly
        month_total += months
    return {
        "billed_cents": str(billed),
        "recognized_cents": str(recognized),
        "deferred_cents": str(billed - recognized),
        "monthly_cents": str(monthly_total),
        "months": str(month_total),
    }


def _solve_depreciation(ctx: dict) -> dict[str, str]:
    elapsed = _nonnegative(ctx["params"]["months_elapsed"], "months_elapsed")
    monthly_total = 0
    cumulative_total = 0
    nbv_total = 0
    remaining_total = 0
    for row in ctx["records"]:
        cost = _positive(row[1], "asset cost")
        salvage = _nonnegative(row[2], "asset salvage")
        life = _positive(row[3], "asset life")
        if salvage > cost:
            _fail("FIX: salvage value cannot exceed asset cost.")
        depreciable = cost - salvage
        monthly = _cents(Decimal(depreciable) / Decimal(life))
        cumulative = min(elapsed * monthly, depreciable)
        monthly_total += monthly
        cumulative_total += cumulative
        nbv_total += cost - cumulative
        remaining_total += depreciable - cumulative
    return {
        "monthly_cents": str(monthly_total),
        "cumulative_cents": str(cumulative_total),
        "nbv_cents": str(nbv_total),
        "remaining_cents": str(remaining_total),
        "assets": str(len(ctx["records"])),
    }


def _solve_journal(ctx: dict) -> dict[str, str]:
    coa = str(ctx["params"]["coa"])
    codes = set()
    for part in coa.split(","):
        piece = part.strip()
        if ":" not in piece:
            _fail("FIX: every CoA entry must read code:name.")
        code = piece.split(":", 1)[0].strip()
        if not _CODE_RE.fullmatch(code):
            _fail("FIX: every CoA code must be four digits.")
        codes.add(code)
    debits = 0
    credits = 0
    violations = 0
    for row in ctx["records"]:
        amount = _positive(row[3], "journal amount")
        if row[1] not in codes or row[2] not in codes:
            violations += 1
        debits += amount
        credits += amount
    balanced = debits == credits and violations == 0
    return {
        "entries": str(len(ctx["records"])),
        "debits_cents": str(debits),
        "credits_cents": str(credits),
        "balanced": "YES" if balanced else "NO",
        "coa_violations": str(violations),
    }


def _solve_quarterly_tax(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    prior_tax = _nonnegative(params["prior_tax_cents"], "prior_tax_cents")
    prior_agi = _nonnegative(params["prior_agi_cents"], "prior_agi_cents")
    _nonnegative(params["ytd_income_cents"], "ytd_income_cents")
    if len(ctx["records"]) != 4:
        _fail("FIX: the quarters line must hold exactly four records.")
    year = _day(ctx["date"]).year
    expected_due = (
        datetime.date(year, 4, 15),
        datetime.date(year, 6, 15),
        datetime.date(year, 9, 15),
        datetime.date(year + 1, 1, 15),
    )
    paid = 0
    for position, row in enumerate(ctx["records"]):
        if row[0] != "Q" + str(position + 1):
            _fail("FIX: the quarter records must be Q1, Q2, Q3, Q4 in order.")
        if _day(row[1]) != expected_due[position]:
            _fail("FIX: each quarter due date must be the IRS date for the card year.")
        paid += _to_int(row[2])
    percent = 110 if prior_agi > 15000000 else 100
    required = _cents(Decimal(prior_tax) * Decimal(percent) / Decimal(100))
    installment = _cents(Decimal(required) / Decimal(4))
    return {
        "safe_harbor_pct": str(percent),
        "required_cents": str(required),
        "installment_cents": str(installment),
        "q4_cents": str(required - 3 * installment),
        "paid_cents": str(paid),
        "balance_due_cents": str(max(0, required - paid)),
    }


def _solve_register(ctx: dict) -> dict[str, str]:
    if str(ctx["params"]["method"]) != "SL":
        _fail("FIX: the register method must be SL.")
    totals = [0, 0, 0, 0, 0]
    for row in ctx["records"]:
        opening = _to_int(row[1])
        additions = _nonnegative(row[2], "additions")
        disposals = _nonnegative(row[3], "disposals")
        depreciation = _nonnegative(row[4], "depreciation")
        closing = opening + additions - disposals - depreciation
        if closing < 0:
            _fail("FIX: a class closing balance cannot be negative.")
        totals[0] += opening
        totals[1] += additions
        totals[2] += disposals
        totals[3] += depreciation
        totals[4] += closing
    return {
        "classes": str(len(ctx["records"])),
        "opening_cents": str(totals[0]),
        "additions_cents": str(totals[1]),
        "disposals_cents": str(totals[2]),
        "depreciation_cents": str(totals[3]),
        "closing_cents": str(totals[4]),
    }


def _solve_fx(ctx: dict) -> dict[str, str]:
    base = str(ctx["params"]["base"])
    if not _CCY_RE.fullmatch(base):
        _fail("FIX: the base currency must be three uppercase letters.")
    total = 0
    exact = Decimal(0)
    currencies = set()
    largest = "-"
    largest_value = None
    for row in ctx["records"]:
        if not _CCY_RE.fullmatch(row[3]):
            _fail("FIX: every expense currency must be three uppercase letters.")
        if row[3] == base:
            _fail("FIX: every expense currency must differ from the base currency.")
        rate_text = row[4]
        if not _RATE_RE.fullmatch(rate_text) or Decimal(rate_text) <= 0:
            _fail("FIX: every FX rate must be a positive decimal.")
        amount = _to_int(row[2])
        rate = Decimal(rate_text)
        line = _cents(Decimal(amount) * rate)
        total += line
        exact += Decimal(amount) * rate
        currencies.add(row[3])
        if largest_value is None or line > largest_value or (line == largest_value and row[0] < largest):
            largest_value = line
            largest = row[0]
    variance = total - _cents(exact)
    return {
        "lines": str(len(ctx["records"])),
        "base_total_cents": str(total),
        "fx_variance_cents": str(variance),
        "currencies": str(len(currencies)),
        "largest": largest,
    }


def _solve_gl(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    threshold = _nonnegative(params["review_below_bp"], "review_below_bp")
    rules: dict[str, str] = {}
    for part in str(params["rules"]).split(","):
        piece = part.strip()
        if ":" not in piece:
            _fail("FIX: every rule must read TOKEN:code.")
        token, code = (side.strip() for side in piece.split(":", 1))
        if not token or not _CODE_RE.fullmatch(code):
            _fail("FIX: every rule needs a token and a four-digit code.")
        rules[token.upper()] = code
    classified = 0
    unmapped = 0
    review = 0
    by_code: dict[str, int] = {}
    for row in ctx["records"]:
        amount = _to_int(row[2])
        code = rules.get(row[1].upper())
        if code is None:
            unmapped += 1
            review += 1
            continue
        classified += 1
        by_code[code] = by_code.get(code, 0) + amount
        if 10000 < threshold:
            review += 1
    top_code = "-"
    if by_code:
        top_code = sorted(by_code.items(), key=lambda item: (-item[1], item[0]))[0][0]
    return {
        "memos": str(len(ctx["records"])),
        "classified": str(classified),
        "unmapped": str(unmapped),
        "review": str(review),
        "top_code": top_code,
    }


def _solve_late_fee(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    grace = _nonnegative(params["grace_days"], "grace_days")
    rate = _nonnegative(params["daily_rate_bp"], "daily_rate_bp")
    as_of = _day(ctx["date"])
    overdue = 0
    fee_total = 0
    balance_total = 0
    max_days = 0
    for row in ctx["records"]:
        due = _day(row[1])
        amount = _positive(row[2], "invoice amount")
        days = max(0, (as_of - due).days - grace)
        if days > 0:
            overdue += 1
        fee = _cents(Decimal(amount) * Decimal(rate) * Decimal(days) / Decimal(10000))
        fee_total += fee
        balance_total += amount + fee
        max_days = max(max_days, days)
    return {
        "invoices": str(len(ctx["records"])),
        "overdue": str(overdue),
        "max_days_late": str(max_days),
        "fee_cents": str(fee_total),
        "balance_due_cents": str(balance_total),
    }


def _solve_loan(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    principal = _positive(params["principal_cents"], "principal_cents")
    apr = _positive(params["apr_bp"], "apr_bp")
    term = _positive(params["term_months"], "term_months")
    extras: dict[int, int] = {}
    for row in ctx["records"]:
        month = _positive(row[1], "extra-payment month")
        amount = _positive(row[2], "extra-payment amount")
        if month > 600:
            _fail("FIX: every extra-payment month must be 600 or less.")
        extras[month] = extras.get(month, 0) + amount
    rate = Decimal(apr) / Decimal(10000) / Decimal(12)
    with localcontext() as context:
        context.prec = 40
        payment = Decimal(principal) * rate / (1 - (1 + rate) ** (-term))
    payment_cents = _cents(payment)
    if payment_cents <= 0:
        _fail("FIX: the loan payment must be positive.")
    balance = principal
    months = 0
    interest_total = 0
    paid_total = 0
    while balance > 0 and months < 600:
        months += 1
        interest = _cents(Decimal(balance) * rate)
        due = payment_cents + extras.get(months, 0)
        pay = balance + interest if balance + interest <= due else due
        paid_total += pay
        interest_total += interest
        balance = balance + interest - pay
    if balance > 0:
        _fail("FIX: the loan cannot be retired within 600 months.")
    return {
        "payment_cents": str(payment_cents),
        "payoff_months": str(months),
        "total_interest_cents": str(interest_total),
        "total_paid_cents": str(paid_total),
        "final_balance_cents": str(balance),
    }


def _solve_eit(ctx: dict) -> dict[str, str]:
    params = ctx["params"]
    municipality = _clean_value(str(params["municipality"]), 48).upper()
    eit_rate = _nonnegative(params["eit_rate_bp"], "eit_rate_bp")
    lst = _nonnegative(params["lst_cents"], "lst_cents")
    exempt = str(params["exempt"])
    if exempt not in {"YES", "NO"}:
        _fail("FIX: the exempt parameter must be YES or NO.")
    wages = 0
    for row in ctx["records"]:
        wages += _nonnegative(row[1], "quarter wages")
    eit = _cents(Decimal(wages) * Decimal(eit_rate) / Decimal(10000))
    lst_due = 0 if exempt == "YES" else lst
    return {
        "municipality": municipality,
        "wages_cents": str(wages),
        "eit_cents": str(eit),
        "lst_cents": str(lst_due),
        "total_cents": str(eit + lst_due),
        "collector": "CLGS-32-1",
    }


def _solve_medical(ctx: dict) -> dict[str, str]:
    tolerance = _nonnegative(ctx["params"]["tolerance_cents"], "tolerance_cents")
    bill: dict[tuple[str, str], int] = {}
    bill_lines = 0
    eob: dict[tuple[str, str], int] = {}
    eob_lines = 0
    patient = 0
    for row in ctx["records"]:
        source = row[1]
        if source not in {"bill", "eob"}:
            _fail("FIX: every claim line source must be bill or eob.")
        key = (row[2], row[3])
        amount = _to_int(row[4])
        if source == "bill":
            bill_lines += 1
            bill[key] = bill.get(key, 0) + amount
        else:
            eob_lines += 1
            eob[key] = eob.get(key, 0) + amount
            patient += amount
    duplicates = 0
    keys = set(bill) | set(eob)
    for key in keys:
        duplicates += max(0, sum(1 for row in ctx["records"] if row[1] == "bill" and (row[2], row[3]) == key) - 1)
    overcharge = 0
    flagged = False
    for key in sorted(keys):
        difference = bill.get(key, 0) - eob.get(key, 0)
        if difference > 0:
            overcharge += difference
            if difference > tolerance:
                flagged = True
    status = "REVIEW" if duplicates > 0 or flagged else "CLEAN"
    return {
        "bill_lines": str(bill_lines),
        "eob_lines": str(eob_lines),
        "duplicates": str(duplicates),
        "overcharge_cents": str(overcharge),
        "patient_resp_cents": str(patient),
        "status": status,
    }


def _solve_net_worth(ctx: dict) -> dict[str, str]:
    if not _CCY_RE.fullmatch(str(ctx["params"]["currency"])):
        _fail("FIX: the currency must be three uppercase letters.")
    groups = {"liquid": 0, "investment": 0, "property": 0, "debt": 0}
    for row in ctx["records"]:
        kind = row[1]
        group = row[2]
        balance = _to_int(row[3])
        if group not in groups:
            _fail("FIX: every account group must be liquid, investment, property or debt.")
        if kind == "asset" and group == "debt":
            _fail("FIX: a debt group account must be a liability.")
        if kind == "liability" and group != "debt":
            _fail("FIX: a non-debt group account must be an asset.")
        if kind not in {"asset", "liability"}:
            _fail("FIX: every account kind must be asset or liability.")
        groups[group] += balance
    assets = groups["liquid"] + groups["investment"] + groups["property"]
    liabilities = groups["debt"]
    return {
        "liquid_cents": str(groups["liquid"]),
        "investment_cents": str(groups["investment"]),
        "property_cents": str(groups["property"]),
        "debt_cents": str(liabilities),
        "total_assets_cents": str(assets),
        "net_worth_cents": str(assets - liabilities),
    }


_SOLVERS = {
    "ap-three-way-match": _solve_ap_three_way,
    "ar-aging-buckets": _solve_ar_aging,
    "bank-feed-tx-reconcile": _solve_bank_feed,
    "bank-ledger-reconcile": _solve_bank_ledger,
    "contractor-1099-threshold": _solve_1099,
    "credit-card-statement-opt": _solve_credit_cards,
    "crypto-fifo-cost-basis": _solve_crypto,
    "debt-payoff-avalanche": _solve_debt,
    "deferred-revenue-sched": _solve_deferred,
    "depreciation-schedule": _solve_depreciation,
    "double-entry-journal": _solve_journal,
    "estimated-quarterly-tax": _solve_quarterly_tax,
    "fixed-asset-register-tie": _solve_register,
    "fx-expense-reconcile": _solve_fx,
    "gl-account-classify": _solve_gl,
    "late-fee-interest-calc": _solve_late_fee,
    "loan-amortization-table": _solve_loan,
    "local-eit-lst-tax-prep": _solve_eit,
    "medical-bill-itemized-audit": _solve_medical,
    "net-worth-rollup": _solve_net_worth,
}


def answer_lines(ctx: dict, result: dict[str, str]) -> list[str]:
    records = ctx["records"]
    params = ctx["params"]
    common = [
        "entity: " + ctx["entity"],
        "date: " + ctx["date"],
        "record_count: " + str(len(records)),
        "rows: " + " ".join(row[0] for row in records),
        "params: " + ";".join(name + "=" + str(params[name]) for name in sorted(params)),
        "records: " + ";".join("|".join(row) for row in records),
    ]
    return common + [name + ": " + str(value) for name, value in result.items()]


def render(raw: str) -> str:
    task, lines = _parse_card(raw)
    ctx = parse_brief(task, lines)
    result = _SOLVERS[task](ctx)
    if tuple(result) != RESULT_KEYS[task]:
        _fail("FIX: the solver result does not match the declared answer rows.")
    envelope = {"task_id": task, "lines": answer_lines(ctx, result)}
    return json.dumps(envelope, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the card file could not be read.")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(str(exc))
        return 1
    except Exception:
        print("FIX: repair the card; the renderer could not build this task result.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
