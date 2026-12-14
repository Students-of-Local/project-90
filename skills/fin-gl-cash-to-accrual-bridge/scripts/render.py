#!/usr/bin/env python3
"""Deterministic renderer for the fin-gl-cash-to-accrual-bridge Project 90 skill.

The student copies one flat GL task card. This renderer dispatches on task_id and owns
every accounting rule: cash-to-accrual and accrual-to-cash bridges, nonprofit net-asset
rolls and functional expense allocation, multi-fund self-balancing journals, XBRL calc
roll-ups, QuickBooks IIF blocks, MUS selection, FOB cutoff, HTM effective-interest
amortization, AFS OCI and tax, ASC 321 equity mark-to-market, swap clean OCI, FX forward
points, and PIK preferred accretion with EPS.

Input  (--input): the student's raw JSON card with task_id, as_of_date, entity,
                  params, and records.
Output (stdout):  one canonical computed JSON object, or rule-only FIX: lines with exit 1.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path

CARD_KEYS = {"task_id", "as_of_date", "entity", "params", "records"}
TASK_IDS = (
    "fin-gl-cash-to-accrual-bridge",
    "fin-gl-accrual-to-cash-schedc",
    "fin-gl-nonprofit-net-asset-roll",
    "fin-gl-nonprofit-func-exp-mat",
    "fin-gl-fund-accounting-selfbal",
    "fin-gl-us-gaap-xbrl-calc-check",
    "fin-gl-quickbooks-iif-export",
    "fin-gl-audit-mus-sample-select",
    "fin-gl-yearend-cutoff-bol-test",
    "fin-gl-htm-bond-eim-amort-je",
    "fin-gl-afs-debt-oci-mtm-je",
    "fin-gl-equity-sec-asc321-mtm",
    "fin-gl-ir-swap-cashflow-hedge",
    "fin-gl-fx-forward-points-hedge",
    "fin-gl-pik-preferred-div-accrete",
)
CENT = Decimal("0.01")
EPS_UNIT = Decimal("0.0001")
MAX_MONEY = Decimal("1000000000")
ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
MONEY_RE = re.compile(r"^-?\d+(?:\.\d{1,6})?$")
PCT_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
INT_RE = re.compile(r"^-?\d+$")
SAFE_TEXT_RE = re.compile(r"^[^\t\r\n]*$")


class CardError(Exception):
    """The card cannot be rendered; the student must re-emit it."""


def _date(text: str, label: str) -> datetime.date:
    match = ISO_RE.match(text.strip())
    if match is None:
        raise CardError(f"{label} must be an ISO YYYY-MM-DD date")
    try:
        return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError as exc:
        raise CardError(f"{label} must be a real calendar date") from exc


def _money(text: str, label: str, *, allow_negative: bool = False) -> Decimal:
    value = text.strip().replace("$", "").replace(",", "").strip()
    if not MONEY_RE.match(value):
        raise CardError(f"{label} must be a plain amount such as 1234.56")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a plain amount such as 1234.56") from exc
    if not amount.is_finite() or amount > MAX_MONEY or amount < -MAX_MONEY:
        raise CardError(f"{label} is outside the allowed range")
    if amount < 0 and not allow_negative:
        raise CardError(f"{label} must not be negative")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _pct(text: str, label: str, *, allow_zero: bool = True) -> Decimal:
    value = text.strip().replace("%", "").strip()
    if not PCT_RE.match(value):
        raise CardError(f"{label} must be a percentage number")
    try:
        pct = Decimal(value)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a percentage number") from exc
    if not pct.is_finite() or pct < 0 or pct > 100:
        raise CardError(f"{label} must be between 0 and 100")
    if pct == 0 and not allow_zero:
        raise CardError(f"{label} must be greater than zero")
    return pct


def _integer(text: str, label: str, *, minimum: int = 0) -> int:
    value = text.strip()
    if not INT_RE.match(value):
        raise CardError(f"{label} must be a whole number")
    number = int(value)
    if number < minimum:
        raise CardError(f"{label} is below the allowed minimum")
    return number


def _params(lines: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for index, line in enumerate(lines):
        text = line.strip()
        if not text:
            continue
        if "=" in text:
            key, value = text.split("=", 1)
        elif ":" in text:
            key, value = text.split(":", 1)
        else:
            raise CardError(f"params[{index}] must be a key=value line")
        key = key.strip().lower()
        if not key:
            raise CardError(f"params[{index}] has an empty key")
        if key in out:
            raise CardError(f"params[{index}] repeats a key")
        out[key] = value.strip()
    return out


def _require(params: dict[str, str], key: str) -> str:
    value = params.get(key)
    if value is None or not value:
        raise CardError(f"params must include {key}=<value>")
    return value


def _parts(record: str, label: str, count: int) -> list[str]:
    parts = [part.strip() for part in record.split("|")]
    if len(parts) != count:
        raise CardError(f"{label} must have {count} pipe-separated fields")
    if not parts[0]:
        raise CardError(f"{label} has an empty tag")
    return parts


def _text(value: str, label: str) -> str:
    text = value.strip()
    if not text:
        raise CardError(f"{label} must not be empty")
    if not SAFE_TEXT_RE.match(text):
        raise CardError(f"{label} must not contain tabs or newlines")
    return text


def _out(amount: Decimal) -> float:
    value = amount.quantize(CENT, rounding=ROUND_HALF_UP)
    if value == 0:
        value = Decimal("0.00")
    return float(value)


def _out_eps(amount: Decimal) -> float:
    return float(amount.quantize(EPS_UNIT, rounding=ROUND_HALF_UP))


def _sort_key(text: str) -> tuple[str, str]:
    return (text.casefold(), text)


def _add_months(start: datetime.date, months: int) -> datetime.date:
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, 28 if month == 2 else 30 if month in (4, 6, 9, 11) else 31)
    return datetime.date(year, month, day)


def _floor_div(value: Decimal, step: Decimal) -> int:
    return int((value / step).to_integral_value(rounding=ROUND_FLOOR))


def _route_records(params: list[str], records: list[str]) -> tuple[list[str], list[str]]:
    """Move any pipe-delimited record misplaced in params into records, deduplicated."""
    plain: list[str] = []
    merged = list(records)
    seen = set(merged)
    for index, item in enumerate(params):
        if not isinstance(item, str):
            raise CardError(f"params[{index}] must be a string")
        if "|" in item:
            if item not in seen:
                merged.append(item)
                seen.add(item)
        else:
            plain.append(item)
    if not merged:
        raise CardError("records must be a non-empty array of strings")
    return plain, merged


def _solve_cash_to_accrual(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    cash_receipts = _money(_require(params, "cash_receipts"), "cash_receipts")
    cash_disbursements = _money(_require(params, "cash_disbursements"), "cash_disbursements")
    order = ("AR", "DEFERRED_REV", "AP", "PREPAID", "ACCRUED", "INVENTORY")
    kinds = {"AR": "revenue", "DEFERRED_REV": "revenue", "AP": "expense", "PREPAID": "expense", "ACCRUED": "expense", "INVENTORY": "expense"}
    balances: dict[str, dict[str, Decimal]] = {tag: {} for tag in order}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 3)
        tag = parts[0].upper()
        if tag not in balances:
            raise CardError(f"{label} tag must be one of {', '.join(order)}")
        phase = parts[1].lower()
        if phase not in ("begin", "end"):
            raise CardError(f"{label} phase must be begin or end")
        if phase in balances[tag]:
            raise CardError(f"{label} repeats {tag} {phase}")
        balances[tag][phase] = _money(parts[2], f"{label} balance")
    rows: list[dict[str, object]] = []
    revenue_adjustment = Decimal("0.00")
    expense_adjustment = Decimal("0.00")
    for tag in order:
        if set(balances[tag]) != {"begin", "end"}:
            raise CardError(f"records must include {tag} begin and end balances")
        begin = balances[tag]["begin"]
        end = balances[tag]["end"]
        delta = (end - begin).quantize(CENT, rounding=ROUND_HALF_UP)
        if tag == "AR":
            adjustment = delta
        elif tag == "DEFERRED_REV":
            adjustment = (begin - end).quantize(CENT, rounding=ROUND_HALF_UP)
        elif tag == "AP":
            adjustment = (begin - end).quantize(CENT, rounding=ROUND_HALF_UP)
        elif tag == "PREPAID":
            adjustment = delta
        elif tag == "ACCRUED":
            adjustment = (begin - end).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            adjustment = delta
        if kinds[tag] == "revenue":
            revenue_adjustment += adjustment
        else:
            expense_adjustment += adjustment
        rows.append(
            {
                "account": tag,
                "kind": kinds[tag],
                "begin": _out(begin),
                "end": _out(end),
                "delta": _out(delta),
                "adjustment": _out(adjustment),
            }
        )
    cash_net = (cash_receipts - cash_disbursements).quantize(CENT, rounding=ROUND_HALF_UP)
    accrual_revenue = (cash_receipts + revenue_adjustment).quantize(CENT, rounding=ROUND_HALF_UP)
    accrual_expenses = (cash_disbursements - expense_adjustment).quantize(CENT, rounding=ROUND_HALF_UP)
    net_income = (accrual_revenue - accrual_expenses).quantize(CENT, rounding=ROUND_HALF_UP)
    bridge = (net_income - cash_net).quantize(CENT, rounding=ROUND_HALF_UP)
    totals = {
        "cash_receipts": _out(cash_receipts),
        "cash_disbursements": _out(cash_disbursements),
        "cash_net_income": _out(cash_net),
        "accrual_revenue": _out(accrual_revenue),
        "accrual_expenses": _out(accrual_expenses),
        "revenue_adjustment": _out(revenue_adjustment),
        "expense_adjustment": _out(expense_adjustment),
        "net_income": _out(net_income),
    }
    proof = {
        "cash_basis_net_income": _out(cash_net),
        "revenue_adjustments": _out(revenue_adjustment),
        "expense_adjustments": _out(expense_adjustment),
        "accrual_net_income": _out(net_income),
        "bridge_delta": _out(bridge),
        "bridge_tie": 1.0 if bridge == revenue_adjustment + expense_adjustment else 0.0,
    }
    return rows, totals, proof


def _solve_accrual_to_cash(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    accrual_revenue = _money(_require(params, "accrual_revenue"), "accrual_revenue")
    accrual_expenses = _money(_require(params, "accrual_expenses"), "accrual_expenses")
    noncash: dict[str, Decimal] = {}
    wc: dict[str, dict[str, Decimal]] = {}
    wc_order = ("AR", "INVENTORY", "AP", "DEFERRED_REV", "ACCRUED", "PREPAID")
    signs = {"AR": -1, "INVENTORY": -1, "AP": 1, "DEFERRED_REV": 1, "ACCRUED": 1, "PREPAID": -1}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        if tag == "NONCASH":
            parts = _parts(record, label, 3)
            name = _text(parts[1], f"{label} noncash name").upper()
            if name in noncash:
                raise CardError(f"{label} repeats noncash item {name}")
            noncash[name] = _money(parts[2], f"{label} amount")
        elif tag == "WC":
            parts = _parts(record, label, 4)
            name = parts[1].upper()
            if name not in wc_order:
                raise CardError(f"{label} WC item must be one of {', '.join(wc_order)}")
            if name in wc:
                raise CardError(f"{label} repeats WC item {name}")
            wc[name] = {
                "begin": _money(parts[2], f"{label} begin"),
                "end": _money(parts[3], f"{label} end"),
            }
        else:
            raise CardError(f"{label} tag must be NONCASH or WC")
    if not noncash:
        raise CardError("records must include at least one NONCASH item")
    rows: list[dict[str, object]] = []
    noncash_total = Decimal("0.00")
    for name in sorted(noncash, key=_sort_key):
        amount = noncash[name]
        noncash_total += amount
        rows.append(
            {
                "item": name,
                "row_type": "noncash",
                "amount": _out(amount),
                "begin": 0.0,
                "end": 0.0,
                "delta": 0.0,
                "adjustment": _out(amount),
            }
        )
    wc_total = Decimal("0.00")
    for name in wc_order:
        if name not in wc:
            raise CardError(f"records must include WC {name} begin and end")
        begin = wc[name]["begin"]
        end = wc[name]["end"]
        delta = (end - begin).quantize(CENT, rounding=ROUND_HALF_UP)
        adjustment = (delta * signs[name]).quantize(CENT, rounding=ROUND_HALF_UP)
        wc_total += adjustment
        rows.append(
            {
                "item": name,
                "row_type": "wc",
                "amount": 0.0,
                "begin": _out(begin),
                "end": _out(end),
                "delta": _out(delta),
                "adjustment": _out(adjustment),
            }
        )
    accrual_net = (accrual_revenue - accrual_expenses).quantize(CENT, rounding=ROUND_HALF_UP)
    total_adjustments = (noncash_total + wc_total).quantize(CENT, rounding=ROUND_HALF_UP)
    cash_net = (accrual_net + total_adjustments).quantize(CENT, rounding=ROUND_HALF_UP)
    totals = {
        "accrual_revenue": _out(accrual_revenue),
        "accrual_expenses": _out(accrual_expenses),
        "accrual_net_income": _out(accrual_net),
        "noncash_total": _out(noncash_total),
        "wc_adjustment_total": _out(wc_total),
        "total_adjustments": _out(total_adjustments),
        "cash_basis_net_income": _out(cash_net),
        "taxable_income": _out(cash_net),
    }
    proof = {
        "accrual_tie": 1.0 if (accrual_revenue - accrual_expenses).quantize(CENT, rounding=ROUND_HALF_UP) == accrual_net else 0.0,
        "cash_bridge_tie": 1.0 if (accrual_net + total_adjustments).quantize(CENT, rounding=ROUND_HALF_UP) == cash_net else 0.0,
        "adjustment_sum_tie": 1.0 if (noncash_total + wc_total).quantize(CENT, rounding=ROUND_HALF_UP) == total_adjustments else 0.0,
        "taxable_tie": 1.0 if _out(cash_net) == totals["taxable_income"] else 0.0,
    }
    return rows, totals, proof


def _solve_nonprofit_net_asset_roll(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    beg_without = _money(_require(params, "beg_without"), "beg_without")
    beg_with = _money(_require(params, "beg_with"), "beg_with")
    expenses = _money(_require(params, "expenses"), "expenses")
    rows: list[dict[str, object]] = []
    contributions_with = Decimal("0.00")
    contributions_without = Decimal("0.00")
    returns_with = Decimal("0.00")
    returns_without = Decimal("0.00")
    releases = Decimal("0.00")
    seen: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        if tag in ("CONTRIB", "RETURN"):
            parts = _parts(record, label, 4)
            event_id = _text(parts[1], f"{label} id")
            restriction = parts[2].lower()
            if restriction not in ("with", "without"):
                raise CardError(f"{label} restriction must be with or without")
            amount = _money(parts[3], f"{label} amount")
            if event_id in seen:
                raise CardError(f"{label} repeats event id {event_id}")
            seen.add(event_id)
            with_effect = amount if restriction == "with" else Decimal("0.00")
            without_effect = amount if restriction == "without" else Decimal("0.00")
            if tag == "CONTRIB":
                contributions_with += with_effect
                contributions_without += without_effect
            else:
                returns_with += with_effect
                returns_without += without_effect
            rows.append(
                {
                    "event_id": event_id,
                    "event_type": "contribution" if tag == "CONTRIB" else "return",
                    "restriction": restriction,
                    "amount": _out(amount),
                    "with_effect": _out(with_effect),
                    "without_effect": _out(without_effect),
                }
            )
        elif tag == "RELEASE":
            parts = _parts(record, label, 3)
            event_id = _text(parts[1], f"{label} id")
            amount = _money(parts[2], f"{label} amount")
            if event_id in seen:
                raise CardError(f"{label} repeats event id {event_id}")
            seen.add(event_id)
            releases += amount
            rows.append(
                {
                    "event_id": event_id,
                    "event_type": "release",
                    "restriction": "with",
                    "amount": _out(amount),
                    "with_effect": _out(-amount),
                    "without_effect": _out(amount),
                }
            )
        else:
            raise CardError(f"{label} tag must be CONTRIB, RETURN, or RELEASE")
    if not rows:
        raise CardError("records must include at least one donor event")
    if releases > beg_with + contributions_with + returns_with:
        raise CardError("releases cannot exceed restricted net assets available")
    rows.sort(key=lambda row: _sort_key(str(row["event_id"])))
    with_end = (beg_with + contributions_with + returns_with - releases).quantize(CENT, rounding=ROUND_HALF_UP)
    without_end = (beg_without + contributions_without + returns_without + releases - expenses).quantize(CENT, rounding=ROUND_HALF_UP)
    total_end = (with_end + without_end).quantize(CENT, rounding=ROUND_HALF_UP)
    totals = {
        "beg_without": _out(beg_without),
        "beg_with": _out(beg_with),
        "contributions_with": _out(contributions_with),
        "contributions_without": _out(contributions_without),
        "returns_with": _out(returns_with),
        "returns_without": _out(returns_without),
        "releases_total": _out(releases),
        "expenses": _out(expenses),
        "total_contributions": _out(contributions_with + contributions_without),
        "total_returns": _out(returns_with + returns_without),
        "with_end": _out(with_end),
        "without_end": _out(without_end),
        "total_end": _out(total_end),
    }
    release_with = sum((Decimal(str(row["with_effect"])) for row in rows if row["event_type"] == "release"), Decimal("0.00"))
    release_without = sum((Decimal(str(row["without_effect"])) for row in rows if row["event_type"] == "release"), Decimal("0.00"))
    proof = {
        "release_tie": 1.0 if release_with == -releases and release_without == releases else 0.0,
        "conservation_tie": 1.0 if total_end == (beg_without + beg_with + contributions_with + contributions_without + returns_with + returns_without - expenses).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "with_end_tie": 1.0 if with_end == (beg_with + contributions_with + returns_with - releases).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "without_end_tie": 1.0 if without_end == (beg_without + contributions_without + returns_without + releases - expenses).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
    }
    return rows, totals, proof


def _allocate(amount: Decimal, weights: list[Decimal]) -> list[Decimal]:
    total_weight = sum(weights, Decimal("0"))
    if total_weight <= 0:
        raise CardError("allocation weights must sum above zero")
    shares = [(amount * weight / total_weight).quantize(CENT, rounding=ROUND_HALF_UP) for weight in weights]
    residual = (amount - sum(shares, Decimal("0.00"))).quantize(CENT, rounding=ROUND_HALF_UP)
    if residual != 0:
        index = max(range(len(weights)), key=lambda i: (weights[i], -i))
        shares[index] = (shares[index] + residual).quantize(CENT, rounding=ROUND_HALF_UP)
    return shares


def _solve_nonprofit_func_exp_mat(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    rows: list[dict[str, object]] = []
    program_total = Decimal("0.00")
    management_total = Decimal("0.00")
    fundraising_total = Decimal("0.00")
    amount_total = Decimal("0.00")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 7)
        if parts[0].upper() != "EXP":
            raise CardError(f"{label} tag must be EXP")
        expense = _text(parts[1], f"{label} expense name")
        amount = _money(parts[2], f"{label} amount")
        driver = parts[3].lower()
        if driver == "time":
            weights = [_pct(parts[4], f"{label} program weight"), _pct(parts[5], f"{label} management weight"), _pct(parts[6], f"{label} fundraising weight")]
            if sum(weights, Decimal("0")) != 100:
                raise CardError(f"{label} time weights must sum to 100")
        elif driver == "sqft":
            weights = [_money(parts[4], f"{label} program square feet"), _money(parts[5], f"{label} management square feet"), _money(parts[6], f"{label} fundraising square feet")]
        else:
            raise CardError(f"{label} driver must be time or sqft")
        shares = _allocate(amount, weights)
        row_total = sum(shares, Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)
        if row_total != amount:
            raise CardError(f"{label} allocation does not tie to the expense amount")
        program_total += shares[0]
        management_total += shares[1]
        fundraising_total += shares[2]
        amount_total += amount
        rows.append(
            {
                "expense": expense,
                "amount": _out(amount),
                "driver": driver,
                "program": _out(shares[0]),
                "management": _out(shares[1]),
                "fundraising": _out(shares[2]),
                "total": _out(row_total),
            }
        )
    if not rows:
        raise CardError("records must include at least one EXP row")
    rows.sort(key=lambda row: _sort_key(str(row["expense"])))
    grand_total = (program_total + management_total + fundraising_total).quantize(CENT, rounding=ROUND_HALF_UP)
    row_tie_count = sum(1 for row in rows if Decimal(str(row["total"])) == Decimal(str(row["amount"])))
    totals = {
        "expense_count": len(rows),
        "program_total": _out(program_total),
        "management_total": _out(management_total),
        "fundraising_total": _out(fundraising_total),
        "grand_total": _out(grand_total),
    }
    proof = {
        "row_tie_count": float(row_tie_count),
        "grand_tie": 1.0 if grand_total == amount_total else 0.0,
        "column_tie": 1.0 if grand_total == (program_total + management_total + fundraising_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "amount_total": _out(amount_total),
    }
    return rows, totals, proof


def _solve_fund_accounting_selfbal(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    types = {"ASSET", "LIAB", "FB", "DUE_FROM", "DUE_TO"}
    funds: dict[str, dict[str, dict[str, Decimal]]] = {}
    tx_count = 0
    debit_total = Decimal("0.00")
    credit_total = Decimal("0.00")
    seen: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 6)
        if parts[0].upper() != "TX":
            raise CardError(f"{label} tag must be TX")
        tx_id = _text(parts[1], f"{label} transaction id")
        if tx_id in seen:
            raise CardError(f"{label} repeats transaction id {tx_id}")
        seen.add(tx_id)
        fund = _text(parts[2], f"{label} fund")
        debit = _text(parts[3], f"{label} debit account").upper()
        credit = _text(parts[4], f"{label} credit account").upper()
        if ":" not in debit or ":" not in credit:
            raise CardError(f"{label} accounts must be TYPE:NAME")
        debit_type, debit_name = debit.split(":", 1)
        credit_type, credit_name = credit.split(":", 1)
        if debit_type not in types or credit_type not in types or not debit_name or not credit_name:
            raise CardError(f"{label} account type must be one of {', '.join(sorted(types))}")
        amount = _money(parts[5], f"{label} amount")
        fund_row = funds.setdefault(fund, {kind: {"debit": Decimal("0.00"), "credit": Decimal("0.00")} for kind in types})
        fund_row[debit_type]["debit"] += amount
        fund_row[credit_type]["credit"] += amount
        debit_total += amount
        credit_total += amount
        tx_count += 1
    if not funds:
        raise CardError("records must include at least one TX row")
    rows: list[dict[str, object]] = []
    assets_total = Decimal("0.00")
    due_from_total = Decimal("0.00")
    liabilities_total = Decimal("0.00")
    due_to_total = Decimal("0.00")
    fund_balance_total = Decimal("0.00")
    balanced_fund_count = 0
    for fund in sorted(funds, key=_sort_key):
        book = funds[fund]
        assets = (book["ASSET"]["debit"] - book["ASSET"]["credit"]).quantize(CENT, rounding=ROUND_HALF_UP)
        due_from = (book["DUE_FROM"]["debit"] - book["DUE_FROM"]["credit"]).quantize(CENT, rounding=ROUND_HALF_UP)
        liabilities = (book["LIAB"]["credit"] - book["LIAB"]["debit"]).quantize(CENT, rounding=ROUND_HALF_UP)
        due_to = (book["DUE_TO"]["credit"] - book["DUE_TO"]["debit"]).quantize(CENT, rounding=ROUND_HALF_UP)
        fund_balance = (book["FB"]["credit"] - book["FB"]["debit"]).quantize(CENT, rounding=ROUND_HALF_UP)
        gap = (assets + due_from - liabilities - due_to - fund_balance).quantize(CENT, rounding=ROUND_HALF_UP)
        status = "balanced" if gap == 0 else "unbalanced"
        if gap == 0:
            balanced_fund_count += 1
        assets_total += assets
        due_from_total += due_from
        liabilities_total += liabilities
        due_to_total += due_to
        fund_balance_total += fund_balance
        rows.append(
            {
                "fund": fund,
                "debit_total": _out(book["ASSET"]["debit"] + book["LIAB"]["debit"] + book["FB"]["debit"] + book["DUE_FROM"]["debit"] + book["DUE_TO"]["debit"]),
                "credit_total": _out(book["ASSET"]["credit"] + book["LIAB"]["credit"] + book["FB"]["credit"] + book["DUE_FROM"]["credit"] + book["DUE_TO"]["credit"]),
                "assets": _out(assets),
                "due_from": _out(due_from),
                "liabilities": _out(liabilities),
                "due_to": _out(due_to),
                "fund_balance": _out(fund_balance),
                "balance_gap": _out(gap),
                "status": status,
            }
        )
    equation_gap = (assets_total + due_from_total - liabilities_total - due_to_total - fund_balance_total).quantize(CENT, rounding=ROUND_HALF_UP)
    totals = {
        "fund_count": len(rows),
        "tx_count": tx_count,
        "debit_total": _out(debit_total),
        "credit_total": _out(credit_total),
        "assets_total": _out(assets_total),
        "due_from_total": _out(due_from_total),
        "liabilities_total": _out(liabilities_total),
        "due_to_total": _out(due_to_total),
        "fund_balance_total": _out(fund_balance_total),
        "due_from_to_tie": 1.0 if due_from_total == due_to_total else 0.0,
        "equation_gap_total": _out(equation_gap),
        "balanced_fund_count": balanced_fund_count,
    }
    proof = {
        "debit_credit_tie": 1.0 if debit_total == credit_total else 0.0,
        "due_tie": 1.0 if due_from_total == due_to_total else 0.0,
        "equation_tie": 1.0 if equation_gap == 0 else 0.0,
        "fund_count_check": float(len(rows)),
    }
    return rows, totals, proof


def _solve_xbrl_calc(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    facts: dict[str, dict[str, object]] = {}
    order: list[str] = []
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 7)
        if parts[0].upper() != "FACT":
            raise CardError(f"{label} tag must be FACT")
        fact_id = _text(parts[1], f"{label} fact id")
        if fact_id in facts:
            raise CardError(f"{label} repeats fact id {fact_id}")
        parent = parts[2].strip()
        concept = _text(parts[3], f"{label} concept")
        weight_text = parts[4]
        if not INT_RE.match(weight_text):
            raise CardError(f"{label} weight must be a whole number")
        weight = int(weight_text)
        if weight not in (-1, 1):
            raise CardError(f"{label} weight must be 1 or -1")
        declared = _money(parts[5], f"{label} value", allow_negative=True)
        statement = _text(parts[6], f"{label} statement").upper()
        facts[fact_id] = {"parent": parent, "concept": concept, "weight": weight, "declared": declared, "statement": statement}
        order.append(fact_id)
    if not facts:
        raise CardError("records must include at least one FACT row")
    children: dict[str, list[str]] = {}
    roots = 0
    for fact_id in order:
        parent = str(facts[fact_id]["parent"])
        if parent.upper() in ("ROOT", ""):
            roots += 1
            continue
        if parent not in facts:
            raise CardError(f"FACT {fact_id} names a missing parent")
        children.setdefault(parent, []).append(fact_id)
    if roots == 0:
        raise CardError("records must include at least one ROOT fact")
    for fact_id in order:
        seen: set[str] = set()
        cursor = fact_id
        while True:
            parent = str(facts[cursor]["parent"])
            if parent.upper() in ("ROOT", ""):
                break
            if parent in seen or parent == fact_id:
                raise CardError("FACT parent links must not form a cycle")
            seen.add(parent)
            cursor = parent
    rows: list[dict[str, object]] = []
    parent_count = 0
    leaf_count = 0
    mismatch_count = 0
    abs_diff_total = Decimal("0.00")
    checked_value_total = Decimal("0.00")
    for fact_id in sorted(facts, key=_sort_key):
        fact = facts[fact_id]
        declared = fact["declared"]  # type: Decimal
        if fact_id in children:
            computed = sum((facts[child]["weight"] * facts[child]["declared"] for child in children[fact_id]), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)  # type: ignore[index,operator]
            diff = (declared - computed).quantize(CENT, rounding=ROUND_HALF_UP)
            status = "tied" if diff == 0 else "mismatch"
            parent_count += 1
            checked_value_total += computed
            if diff != 0:
                mismatch_count += 1
                abs_diff_total += abs(diff)
        else:
            computed = declared
            diff = Decimal("0.00")
            status = "leaf"
            leaf_count += 1
        rows.append(
            {
                "fact_id": fact_id,
                "parent": fact["parent"],
                "concept": fact["concept"],
                "statement": fact["statement"],
                "weight": fact["weight"],
                "declared": _out(declared),
                "computed": _out(computed),
                "diff": _out(diff),
                "status": status,
            }
        )
    totals = {
        "fact_count": len(rows),
        "parent_count": parent_count,
        "leaf_count": leaf_count,
        "root_count": roots,
        "mismatch_count": mismatch_count,
        "abs_diff_total": _out(abs_diff_total),
        "checked_value_total": _out(checked_value_total),
    }
    proof = {
        "mismatch_free": 1.0 if mismatch_count == 0 else 0.0,
        "parent_tie_count": float(parent_count - mismatch_count),
        "parent_count_check": float(parent_count),
        "abs_diff_total_check": _out(abs_diff_total),
    }
    return rows, totals, proof


def _solve_quickbooks_iif(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    txns: dict[str, list[dict[str, object]]] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 8)
        if parts[0].upper() != "JE":
            raise CardError(f"{label} tag must be JE")
        txn_id = _text(parts[1], f"{label} transaction id")
        seq = _integer(parts[2], f"{label} sequence", minimum=1)
        date = _date(parts[3], f"{label} date")
        account = _text(parts[4], f"{label} account")
        name = parts[5].strip()
        klass = parts[6].strip()
        for field, value in (("name", name), ("class", klass)):
            if not SAFE_TEXT_RE.match(value):
                raise CardError(f"{label} {field} must not contain tabs or newlines")
        amount = _money(parts[7], f"{label} amount", allow_negative=True)
        lines = txns.setdefault(txn_id, [])
        if any(line["seq"] == seq for line in lines):
            raise CardError(f"{label} repeats sequence {seq}")
        lines.append({"seq": seq, "date": date, "account": account, "name": name, "class": klass, "amount": amount})
    if not txns:
        raise CardError("records must include at least one JE line")
    rows: list[dict[str, object]] = []
    balanced = 0
    unbalanced = 0
    je_line_count = 0
    amount_total = Decimal("0.00")
    for txn_id in sorted(txns, key=_sort_key):
        lines = sorted(txns[txn_id], key=lambda line: int(line["seq"]))
        if len(lines) < 2:
            raise CardError(f"transaction {txn_id} must have at least two lines")
        if [int(line["seq"]) for line in lines] != list(range(1, len(lines) + 1)):
            raise CardError(f"transaction {txn_id} sequences must run 1 through the line count")
        txn_sum = sum((line["amount"] for line in lines), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)  # type: ignore[arg-type]
        if txn_sum != 0:
            raise CardError(f"transaction {txn_id} must sum to 0.00")
        balanced += 1
        je_line_count += len(lines)
        for line in lines:
            seq = int(line["seq"])
            line_type = "TRNS" if seq == 1 else "SPL"
            amount = line["amount"]  # type: Decimal
            amount_total += amount
            iif_line = "!{}\t{}\t{}\t{}\t{}\t{:.2f}".format(
                line_type,
                line["date"].strftime("%m/%d/%Y"),  # type: datetime.date
                line["account"],
                line["name"],
                line["class"],
                amount,
            )
            rows.append({"txn_id": txn_id, "line_no": seq, "line_type": line_type, "iif_line": iif_line, "amount": _out(amount)})
        rows.append({"txn_id": txn_id, "line_no": len(lines) + 1, "line_type": "ENDTRNS", "iif_line": "!ENDTRNS", "amount": 0.0})
    trns_count = sum(1 for row in rows if row["line_type"] == "TRNS")
    spl_count = sum(1 for row in rows if row["line_type"] == "SPL")
    endtrns_count = sum(1 for row in rows if row["line_type"] == "ENDTRNS")
    totals = {
        "txn_count": len(txns),
        "je_line_count": je_line_count,
        "iif_row_count": len(rows),
        "balanced_txn_count": balanced,
        "unbalanced_txn_count": unbalanced,
        "amount_total": _out(amount_total),
        "spl_count": spl_count,
        "trns_count": trns_count,
        "endtrns_count": endtrns_count,
    }
    proof = {
        "balanced_tie": 1.0 if balanced == len(txns) and unbalanced == 0 else 0.0,
        "amount_tie": 1.0 if amount_total == 0 else 0.0,
        "row_count_tie": 1.0 if len(rows) == je_line_count + len(txns) else 0.0,
        "line_type_tie": 1.0 if trns_count == len(txns) and endtrns_count == len(txns) and spl_count == je_line_count - len(txns) else 0.0,
    }
    return rows, totals, proof


def _solve_mus_sample(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    tolerable = _money(_require(params, "tolerable_misstatement"), "tolerable_misstatement")
    r_factor = _pct(_require(params, "r_factor"), "r_factor", allow_zero=False)
    if tolerable <= 0:
        raise CardError("tolerable_misstatement must be greater than zero")
    interval = (tolerable / r_factor).quantize(CENT, rounding=ROUND_HALF_UP)
    if interval <= 0:
        raise CardError("the sampling interval rounded to zero")
    start = interval
    if "start" in params:
        start = _money(_require(params, "start"), "start")
        if start <= 0 or start > interval:
            raise CardError("start must be above zero and no greater than the interval")
    items: dict[str, Decimal] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 3)
        if parts[0].upper() != "ITEM":
            raise CardError(f"{label} tag must be ITEM")
        item_id = _text(parts[1], f"{label} item id")
        if item_id in items:
            raise CardError(f"{label} repeats item id {item_id}")
        amount = _money(parts[2], f"{label} book value")
        if amount <= 0:
            raise CardError(f"{label} book value must be greater than zero")
        items[item_id] = amount
    if not items:
        raise CardError("records must include at least one ITEM row")
    ordered = sorted(items, key=_sort_key)
    top = {item_id for item_id in ordered if items[item_id] >= tolerable}
    sampled = [item_id for item_id in ordered if item_id not in top]
    if not sampled:
        raise CardError("the population must include at least one item below the top stratum")
    sampled_total = sum((items[item_id] for item_id in sampled), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)
    top_total = sum((items[item_id] for item_id in top), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)
    population_total = (sampled_total + top_total).quantize(CENT, rounding=ROUND_HALF_UP)
    selection_count = 0
    if sampled_total >= start:
        selection_count = _floor_div(sampled_total - start, interval) + 1
    rows: list[dict[str, object]] = []
    cumulative = Decimal("0.00")
    sample_count = 0
    sample_total = Decimal("0.00")
    for item_id in ordered:
        amount = items[item_id]
        if item_id in top:
            rows.append(
                {
                    "item_id": item_id,
                    "book_value": _out(amount),
                    "top_stratum": True,
                    "cumulative_low": _out(cumulative),
                    "cumulative_high": _out(cumulative),
                    "selected": False,
                }
            )
            continue
        low = cumulative
        high = (cumulative + amount).quantize(CENT, rounding=ROUND_HALF_UP)
        selected = False
        if high >= start:
            k_min = 0 if low < start else _floor_div(low - start, interval) + 1
            k_max = _floor_div(high - start, interval)
            selected = k_max >= k_min
        if selected:
            sample_count += 1
            sample_total += amount
        rows.append(
            {
                "item_id": item_id,
                "book_value": _out(amount),
                "top_stratum": False,
                "cumulative_low": _out(low),
                "cumulative_high": _out(high),
                "selected": selected,
            }
        )
        cumulative = high
    coverage_total = (sample_total + top_total).quantize(CENT, rounding=ROUND_HALF_UP)
    totals = {
        "item_count": len(ordered),
        "population_total": _out(population_total),
        "top_stratum_count": len(top),
        "top_stratum_total": _out(top_total),
        "sampled_count": len(sampled),
        "sampled_population_total": _out(sampled_total),
        "interval": _out(interval),
        "start": _out(start),
        "r_factor": float(r_factor),
        "tolerable_misstatement": _out(tolerable),
        "sample_count": sample_count,
        "sample_total": _out(sample_total),
        "selection_point_count": selection_count,
        "coverage_total": _out(coverage_total),
    }
    proof = {
        "population_tie": 1.0 if population_total == (sampled_total + top_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "interval_gap": _out((interval * r_factor).quantize(CENT, rounding=ROUND_HALF_UP) - tolerable),
        "sample_tie": 1.0 if sample_count <= selection_count or selection_count == 0 else 0.0,
        "coverage_tie": 1.0 if coverage_total == (sample_total + top_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
    }
    return rows, totals, proof


def _solve_cutoff(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    fye = _date(_require(params, "fiscal_year_end"), "fiscal_year_end")
    rows: list[dict[str, object]] = []
    overstatement_total = Decimal("0.00")
    understatement_total = Decimal("0.00")
    net_misstatement = Decimal("0.00")
    revenue_misstatement = Decimal("0.00")
    cogs_misstatement = Decimal("0.00")
    revenue_count = 0
    cogs_count = 0
    error_count = 0
    seen: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        if tag == "SHIP":
            parts = _parts(record, label, 7)
            record_id = _text(parts[1], f"{label} id")
            ship_date = _date(parts[2], f"{label} ship date")
            delivery_date = _date(parts[3], f"{label} delivery date") if parts[3] else None
            fob = parts[4].lower()
            if fob not in ("origin", "destination"):
                raise CardError(f"{label} FOB must be origin or destination")
            amount = _money(parts[5], f"{label} amount")
            gl_date = _date(parts[6], f"{label} GL date")
            if fob == "origin":
                event_date = ship_date
                recognition = ship_date
            else:
                if delivery_date is None:
                    raise CardError(f"{label} destination shipment needs a delivery date")
                event_date = ship_date
                recognition = delivery_date
            kind = "revenue"
            revenue_count += 1
        elif tag == "RECV":
            parts = _parts(record, label, 5)
            record_id = _text(parts[1], f"{label} id")
            receipt_date = _date(parts[2], f"{label} receipt date")
            amount = _money(parts[3], f"{label} amount")
            gl_date = _date(parts[4], f"{label} GL date")
            event_date = receipt_date
            recognition = receipt_date
            fob = ""
            kind = "cogs"
            cogs_count += 1
        else:
            raise CardError(f"{label} tag must be SHIP or RECV")
        if record_id in seen:
            raise CardError(f"{label} repeats record id {record_id}")
        seen.add(record_id)
        correct_period = "current" if recognition <= fye else "next"
        gl_period = "current" if gl_date <= fye else "next"
        if correct_period == gl_period:
            status = "ok"
            misstatement = Decimal("0.00")
        elif correct_period == "current":
            status = "understated"
            misstatement = -amount
        else:
            status = "overstated"
            misstatement = amount
        if misstatement > 0:
            overstatement_total += misstatement
        elif misstatement < 0:
            understatement_total += -misstatement
        if misstatement != 0:
            error_count += 1
        net_misstatement += misstatement
        if kind == "revenue":
            revenue_misstatement += misstatement
        else:
            cogs_misstatement += misstatement
        rows.append(
            {
                "record_id": record_id,
                "kind": kind,
                "event_date": event_date.isoformat(),
                "recognition_date": recognition.isoformat(),
                "fob": fob,
                "amount": _out(amount),
                "correct_period": correct_period,
                "gl_date": gl_date.isoformat(),
                "gl_period": gl_period,
                "status": status,
                "misstatement": _out(misstatement),
            }
        )
    if not rows:
        raise CardError("records must include at least one SHIP or RECV row")
    rows.sort(key=lambda row: _sort_key(str(row["record_id"])))
    totals = {
        "record_count": len(rows),
        "revenue_count": revenue_count,
        "cogs_count": cogs_count,
        "error_count": error_count,
        "overstatement_total": _out(overstatement_total),
        "understatement_total": _out(understatement_total),
        "net_misstatement": _out(net_misstatement),
        "revenue_misstatement": _out(revenue_misstatement),
        "cogs_misstatement": _out(cogs_misstatement),
    }
    proof = {
        "net_tie": 1.0 if net_misstatement == (revenue_misstatement + cogs_misstatement).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "over_under_tie": 1.0 if net_misstatement == (overstatement_total - understatement_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "error_count_tie": float(error_count),
        "kind_count_tie": 1.0 if revenue_count + cogs_count == len(rows) else 0.0,
    }
    return rows, totals, proof


def _solve_htm_bond_eim(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    terms: dict[str, str] = {}
    allowed = {"par", "price", "coupon", "ytm", "years", "frequency", "issue_date"}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 3)
        if parts[0].upper() != "TERM":
            raise CardError(f"{label} tag must be TERM")
        key = parts[1].lower()
        if key not in allowed:
            raise CardError(f"{label} term must be one of {', '.join(sorted(allowed))}")
        if key in terms:
            raise CardError(f"{label} repeats term {key}")
        terms[key] = parts[2]
    for key in allowed:
        if key not in terms:
            raise CardError(f"records must include TERM {key}")
    par = _money(terms["par"], "par")
    price = _money(terms["price"], "price")
    coupon_rate = _pct(terms["coupon"], "coupon")
    ytm = _pct(terms["ytm"], "ytm", allow_zero=False)
    years = _integer(terms["years"], "years", minimum=1)
    frequency = _integer(terms["frequency"], "frequency", minimum=1)
    if frequency not in (1, 2, 4):
        raise CardError("frequency must be 1, 2, or 4")
    issue = _date(terms["issue_date"], "issue_date")
    if par <= 0 or price <= 0 or years > 50:
        raise CardError("par and price must be positive and years no more than 50")
    periods = years * frequency
    coupon = (par * coupon_rate / Decimal(100) / Decimal(frequency)).quantize(CENT, rounding=ROUND_HALF_UP)
    rate_per = ytm / Decimal(100) / Decimal(frequency)
    carrying = price
    rows: list[dict[str, object]] = []
    coupon_total = Decimal("0.00")
    interest_total = Decimal("0.00")
    amortization_total = Decimal("0.00")
    for period in range(1, periods + 1):
        interest = (carrying * rate_per).quantize(CENT, rounding=ROUND_HALF_UP)
        if period == periods:
            amortization = (carrying - par).quantize(CENT, rounding=ROUND_HALF_UP)
            interest = (coupon + amortization).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            amortization = (interest - coupon).quantize(CENT, rounding=ROUND_HALF_UP)
        ending = (carrying - amortization).quantize(CENT, rounding=ROUND_HALF_UP)
        coupon_total += coupon
        interest_total += interest
        amortization_total += amortization
        rows.append(
            {
                "period": period,
                "coupon_date": _add_months(issue, (12 // frequency) * period).isoformat(),
                "begin_carrying": _out(carrying),
                "interest_income": _out(interest),
                "coupon": _out(coupon),
                "amortization": _out(amortization),
                "end_carrying": _out(ending),
            }
        )
        carrying = ending
    final_gap = (carrying - par).quantize(CENT, rounding=ROUND_HALF_UP)
    totals = {
        "period_count": periods,
        "par": _out(par),
        "purchase_price": _out(price),
        "premium_discount": _out((price - par).quantize(CENT, rounding=ROUND_HALF_UP)),
        "coupon_total": _out(coupon_total),
        "interest_total": _out(interest_total),
        "amortization_total": _out(amortization_total),
        "final_carrying": _out(carrying),
        "final_gap": _out(final_gap),
    }
    proof = {
        "par_tie": 1.0 if final_gap == 0 else 0.0,
        "amortization_tie": 1.0 if amortization_total == (price - par).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "interest_tie": 1.0 if interest_total == (coupon_total + amortization_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "schedule_tie": 1.0 if carrying == par else 0.0,
    }
    return rows, totals, proof


def _solve_afs_oci(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    tax_rate = _pct(_require(params, "tax_rate"), "tax_rate")
    rows: list[dict[str, object]] = []
    oci_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    net_aoci_total = Decimal("0.00")
    realized_total = Decimal("0.00")
    reclass_total = Decimal("0.00")
    interest_total = Decimal("0.00")
    aoci_begin_total = Decimal("0.00")
    aoci_end_total = Decimal("0.00")
    seen: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 9)
        if parts[0].upper() != "SEC":
            raise CardError(f"{label} tag must be SEC")
        security_id = _text(parts[1], f"{label} security id")
        if security_id in seen:
            raise CardError(f"{label} repeats security id {security_id}")
        seen.add(security_id)
        ac_begin = _money(parts[2], f"{label} beginning amortized cost")
        ac_end = _money(parts[3], f"{label} ending amortized cost")
        fv_begin = _money(parts[4], f"{label} beginning fair value")
        status = parts[7].lower()
        if status not in ("held", "sold"):
            raise CardError(f"{label} status must be held or sold")
        interest_income = _money(parts[6], f"{label} interest income")
        sale_price = _money(parts[8], f"{label} sale price", allow_negative=True) if parts[8] else Decimal("0.00")
        if status == "sold":
            if sale_price <= 0:
                raise CardError(f"{label} sold security needs a sale price")
            fv_end = sale_price
        else:
            if not parts[5]:
                raise CardError(f"{label} held security needs an ending fair value")
            fv_end = _money(parts[5], f"{label} ending fair value")
            if sale_price != 0:
                raise CardError(f"{label} held security must have an empty sale price")
        unrealized_before = (fv_begin - ac_begin).quantize(CENT, rounding=ROUND_HALF_UP)
        unrealized_after = Decimal("0.00") if status == "sold" else (fv_end - ac_end).quantize(CENT, rounding=ROUND_HALF_UP)
        oci_delta = (unrealized_after - unrealized_before).quantize(CENT, rounding=ROUND_HALF_UP)
        tax_effect = (oci_delta * tax_rate / Decimal(100)).quantize(CENT, rounding=ROUND_HALF_UP)
        net_aoci = (oci_delta - tax_effect).quantize(CENT, rounding=ROUND_HALF_UP)
        realized = (sale_price - ac_end).quantize(CENT, rounding=ROUND_HALF_UP) if status == "sold" else Decimal("0.00")
        reclass = unrealized_before if status == "sold" else Decimal("0.00")
        oci_total += oci_delta
        tax_total += tax_effect
        net_aoci_total += net_aoci
        realized_total += realized
        reclass_total += reclass
        interest_total += interest_income
        aoci_begin_total += unrealized_before
        aoci_end_total += unrealized_after
        rows.append(
            {
                "security_id": security_id,
                "status": status,
                "ac_begin": _out(ac_begin),
                "ac_end": _out(ac_end),
                "fv_begin": _out(fv_begin),
                "fv_end": _out(fv_end),
                "unrealized_before": _out(unrealized_before),
                "unrealized_after": _out(unrealized_after),
                "oci_delta": _out(oci_delta),
                "tax_effect": _out(tax_effect),
                "net_aoci": _out(net_aoci),
                "realized_gain": _out(realized),
                "reclass_to_income": _out(reclass),
                "interest_income": _out(interest_income),
            }
        )
    if not rows:
        raise CardError("records must include at least one SEC row")
    rows.sort(key=lambda row: _sort_key(str(row["security_id"])))
    totals = {
        "security_count": len(rows),
        "tax_rate": float(tax_rate),
        "oci_delta_total": _out(oci_total),
        "tax_effect_total": _out(tax_total),
        "net_aoci_total": _out(net_aoci_total),
        "realized_gain_total": _out(realized_total),
        "reclass_total": _out(reclass_total),
        "interest_income_total": _out(interest_total),
        "aoci_begin_total": _out(aoci_begin_total),
        "aoci_end_total": _out(aoci_end_total),
    }
    proof = {
        "aoci_roll_tie": 1.0 if aoci_end_total == (aoci_begin_total + oci_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "net_aoci_tie": 1.0 if net_aoci_total == (oci_total - tax_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "realized_tie": 1.0 if realized_total == sum((Decimal(str(row["realized_gain"])) for row in rows), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "totals_tie": 1.0 if interest_total == sum((Decimal(str(row["interest_income"])) for row in rows), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
    }
    return rows, totals, proof


def _solve_asc321_equity(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    method = _require(params, "method").lower()
    if method not in ("fifo", "specific"):
        raise CardError("method must be fifo or specific")
    lots: dict[str, dict[str, object]] = {}
    sales: list[dict[str, object]] = []
    quotes: dict[str, Decimal] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        if tag == "LOT":
            parts = _parts(record, label, 6)
            lot_id = _text(parts[1], f"{label} lot id")
            if lot_id in lots:
                raise CardError(f"{label} repeats lot id {lot_id}")
            ticker = _text(parts[2], f"{label} ticker").upper()
            acquired = _date(parts[3], f"{label} acquired")
            shares = _integer(parts[4], f"{label} shares", minimum=1)
            cost_per_share = _money(parts[5], f"{label} cost per share")
            if cost_per_share <= 0:
                raise CardError(f"{label} cost per share must be positive")
            lots[lot_id] = {
                "ticker": ticker,
                "acquired": acquired,
                "shares": shares,
                "cost_per_share": cost_per_share,
                "cost_total": (cost_per_share * shares).quantize(CENT, rounding=ROUND_HALF_UP),
                "remaining": shares,
                "cost_remaining": (cost_per_share * shares).quantize(CENT, rounding=ROUND_HALF_UP),
                "shares_sold": 0,
                "proceeds": Decimal("0.00"),
                "cost_sold": Decimal("0.00"),
            }
        elif tag == "SELL":
            parts = _parts(record, label, 6)
            sale_id = _text(parts[1], f"{label} sale id")
            ticker = _text(parts[2], f"{label} ticker").upper()
            shares = _integer(parts[3], f"{label} shares", minimum=1)
            price = _money(parts[4], f"{label} sale price")
            if price <= 0:
                raise CardError(f"{label} sale price must be positive")
            lot_id = parts[5]
            if method == "specific" and not lot_id:
                raise CardError(f"{label} specific method needs a lot id")
            if method == "fifo" and lot_id:
                raise CardError(f"{label} fifo method must leave the lot id empty")
            if lot_id and lot_id not in lots:
                raise CardError(f"{label} names a missing lot")
            sales.append({"sale_id": sale_id, "ticker": ticker, "shares": shares, "price": price, "lot_id": lot_id})
        elif tag == "QUOTE":
            parts = _parts(record, label, 3)
            ticker = _text(parts[1], f"{label} ticker").upper()
            if ticker in quotes:
                raise CardError(f"{label} repeats quote for {ticker}")
            price = _money(parts[2], f"{label} quote")
            if price <= 0:
                raise CardError(f"{label} quote must be positive")
            quotes[ticker] = price
        else:
            raise CardError(f"{label} tag must be LOT, SELL, or QUOTE")
    if not lots:
        raise CardError("records must include at least one LOT row")
    for ticker in {str(lot["ticker"]) for lot in lots.values()}:
        if ticker not in quotes:
            raise CardError(f"records must include a QUOTE for {ticker}")
    seen_sales: set[str] = set()
    for sale in sorted(sales, key=lambda item: _sort_key(str(item["sale_id"]))):
        sale_id = str(sale["sale_id"])
        if sale_id in seen_sales:
            raise CardError(f"sale id {sale_id} is repeated")
        seen_sales.add(sale_id)
        ticker = str(sale["ticker"])
        need = int(sale["shares"])
        if sale["lot_id"]:
            candidates = [str(sale["lot_id"])]
        else:
            candidates = [
                lot_id
                for lot_id in sorted(lots, key=lambda lot_id: (lots[lot_id]["acquired"], _sort_key(lot_id)))  # type: ignore[arg-type]
                if lots[lot_id]["ticker"] == ticker and int(lots[lot_id]["remaining"]) > 0
            ]
        for lot_id in candidates:
            if need <= 0:
                break
            lot = lots[lot_id]
            if lot["ticker"] != ticker:
                raise CardError(f"sale {sale_id} names a lot of another ticker")
            available = int(lot["remaining"])
            if available <= 0:
                continue
            take = min(need, available)
            cost = (lot["cost_per_share"] * take).quantize(CENT, rounding=ROUND_HALF_UP)
            lot["remaining"] = available - take
            lot["shares_sold"] = int(lot["shares_sold"]) + take
            lot["proceeds"] = (Decimal(str(lot["proceeds"])) + sale["price"] * take).quantize(CENT, rounding=ROUND_HALF_UP)
            lot["cost_sold"] = (Decimal(str(lot["cost_sold"])) + cost).quantize(CENT, rounding=ROUND_HALF_UP)
            lot["cost_remaining"] = (Decimal(str(lot["cost_total"])) - Decimal(str(lot["cost_sold"]))).quantize(CENT, rounding=ROUND_HALF_UP)
            need -= take
        if need > 0:
            raise CardError(f"sale {sale_id} exceeds the shares available")
    rows: list[dict[str, object]] = []
    cost_remaining_total = Decimal("0.00")
    market_value_total = Decimal("0.00")
    unrealized_total = Decimal("0.00")
    proceeds_total = Decimal("0.00")
    cost_sold_total = Decimal("0.00")
    realized_total = Decimal("0.00")
    shares_held_end = 0
    shares_sold_total = 0
    for lot_id in sorted(lots, key=_sort_key):
        lot = lots[lot_id]
        quote = quotes[str(lot["ticker"])]
        market_value = (quote * int(lot["remaining"])).quantize(CENT, rounding=ROUND_HALF_UP)
        unrealized = (market_value - Decimal(str(lot["cost_remaining"]))).quantize(CENT, rounding=ROUND_HALF_UP)
        realized = (Decimal(str(lot["proceeds"])) - Decimal(str(lot["cost_sold"]))).quantize(CENT, rounding=ROUND_HALF_UP)
        cost_remaining_total += Decimal(str(lot["cost_remaining"]))
        market_value_total += market_value
        unrealized_total += unrealized
        proceeds_total += Decimal(str(lot["proceeds"]))
        cost_sold_total += Decimal(str(lot["cost_sold"]))
        realized_total += realized
        shares_held_end += int(lot["remaining"])
        shares_sold_total += int(lot["shares_sold"])
        rows.append(
            {
                "lot_id": lot_id,
                "ticker": lot["ticker"],
                "acquired": lot["acquired"].isoformat(),  # type: ignore[union-attr]
                "shares": int(lot["shares"]),
                "cost_total": _out(Decimal(str(lot["cost_total"]))),
                "shares_sold": int(lot["shares_sold"]),
                "proceeds": _out(Decimal(str(lot["proceeds"]))),
                "cost_sold": _out(Decimal(str(lot["cost_sold"]))),
                "realized_gain": _out(realized),
                "shares_remaining": int(lot["remaining"]),
                "cost_remaining": _out(Decimal(str(lot["cost_remaining"]))),
                "quote": _out(quote),
                "market_value": _out(market_value),
                "unrealized": _out(unrealized),
            }
        )
    totals = {
        "lot_count": len(rows),
        "shares_held_end": shares_held_end,
        "cost_remaining_total": _out(cost_remaining_total),
        "market_value_total": _out(market_value_total),
        "unrealized_total": _out(unrealized_total),
        "proceeds_total": _out(proceeds_total),
        "cost_sold_total": _out(cost_sold_total),
        "realized_gain_total": _out(realized_total),
        "shares_sold_total": shares_sold_total,
    }
    proof = {
        "realized_tie": 1.0 if realized_total == (proceeds_total - cost_sold_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "unrealized_tie": 1.0 if unrealized_total == (market_value_total - cost_remaining_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "cost_roll_tie": 1.0 if cost_sold_total + cost_remaining_total == sum((Decimal(str(row["cost_total"])) for row in rows), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "share_roll_tie": 1.0 if shares_sold_total + shares_held_end == sum(int(row["shares"]) for row in rows) else 0.0,
    }
    return rows, totals, proof


def _solve_ir_swap(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    notional = _money(_require(params, "notional"), "notional")
    fixed_rate = _pct(_require(params, "fixed_rate"), "fixed_rate", allow_zero=False)
    periods_per_year = _integer(_require(params, "periods_per_year"), "periods_per_year", minimum=1)
    if periods_per_year not in (1, 2, 4, 12):
        raise CardError("periods_per_year must be 1, 2, 4, or 12")
    begin_fv = _money(_require(params, "begin_fv"), "begin_fv", allow_negative=True)
    resets: dict[str, Decimal] = {}
    values: dict[str, Decimal] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 3)
        tag = parts[0].upper()
        date = _date(parts[1], f"{label} date")
        key = date.isoformat()
        if tag == "RESET":
            if key in resets:
                raise CardError(f"{label} repeats a reset date")
            resets[key] = _pct(parts[2], f"{label} SOFR rate")
        elif tag == "FV":
            if key in values:
                raise CardError(f"{label} repeats a fair-value date")
            values[key] = _money(parts[2], f"{label} fair value", allow_negative=True)
        else:
            raise CardError(f"{label} tag must be RESET or FV")
    if not resets or set(resets) != set(values):
        raise CardError("records must pair every RESET date with one FV date")
    rows: list[dict[str, object]] = []
    net_total = Decimal("0.00")
    oci_total = Decimal("0.00")
    fv_change_total = Decimal("0.00")
    previous_fv = begin_fv
    for period, key in enumerate(sorted(resets), start=1):
        sofr = resets[key]
        settlement = (notional * (sofr - fixed_rate) / Decimal(100) / Decimal(periods_per_year)).quantize(CENT, rounding=ROUND_HALF_UP)
        end_fv = values[key]
        fv_change = (end_fv - previous_fv).quantize(CENT, rounding=ROUND_HALF_UP)
        oci = (fv_change - settlement).quantize(CENT, rounding=ROUND_HALF_UP)
        net_total += settlement
        oci_total += oci
        fv_change_total += fv_change
        rows.append(
            {
                "period": period,
                "date": key,
                "sofr_rate": float(sofr),
                "net_settlement": _out(settlement),
                "interest_expense_effect": _out(-settlement),
                "begin_fv": _out(previous_fv),
                "end_fv": _out(end_fv),
                "fv_change": _out(fv_change),
                "oci_clean": _out(oci),
            }
        )
        previous_fv = end_fv
    totals = {
        "period_count": len(rows),
        "notional": _out(notional),
        "fixed_rate": float(fixed_rate),
        "periods_per_year": periods_per_year,
        "net_settlement_total": _out(net_total),
        "interest_expense_total": _out(-net_total),
        "oci_total": _out(oci_total),
        "fv_change_total": _out(fv_change_total),
        "fv_end": _out(previous_fv),
        "begin_fv": _out(begin_fv),
    }
    proof = {
        "oci_bridge_tie": 1.0 if oci_total == (fv_change_total - net_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "fv_change_tie": 1.0 if fv_change_total == (previous_fv - begin_fv).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "interest_tie": 1.0 if -net_total == sum((Decimal(str(row["interest_expense_effect"])) for row in rows), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "settlement_tie": 1.0 if net_total == sum((Decimal(str(row["net_settlement"])) for row in rows), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
    }
    return rows, totals, proof


def _solve_fx_forward(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    notional = _money(_require(params, "notional"), "notional")
    contract_rate = _pct(_require(params, "contract_rate"), "contract_rate", allow_zero=False)
    inception_spot = _pct(_require(params, "inception_spot"), "inception_spot", allow_zero=False)
    spots: dict[str, Decimal] = {}
    forwards: dict[str, Decimal] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 3)
        tag = parts[0].upper()
        date = _date(parts[1], f"{label} date")
        key = date.isoformat()
        if tag == "SPOT":
            if key in spots:
                raise CardError(f"{label} repeats a spot date")
            spots[key] = _pct(parts[2], f"{label} spot rate", allow_zero=False)
        elif tag == "FORWARD":
            if key in forwards:
                raise CardError(f"{label} repeats a forward date")
            forwards[key] = _pct(parts[2], f"{label} forward rate", allow_zero=False)
        else:
            raise CardError(f"{label} tag must be SPOT or FORWARD")
    if not spots or set(spots) != set(forwards):
        raise CardError("records must pair every SPOT date with one FORWARD date")
    dates = sorted(spots)
    last = dates[-1]
    if forwards[last] != spots[last]:
        raise CardError("the final forward rate must equal the final spot rate at maturity")
    if forwards[dates[0]] != contract_rate:
        raise CardError("the first forward rate must equal the contract rate at inception")
    total_points = (notional * (contract_rate - inception_spot)).quantize(CENT, rounding=ROUND_HALF_UP)
    previous_spot = inception_spot
    previous_forward = contract_rate
    previous_remaining = total_points
    amort_total = Decimal("0.00")
    oci_total = Decimal("0.00")
    spot_total = Decimal("0.00")
    contract_total = Decimal("0.00")
    rows: list[dict[str, object]] = []
    last_period = len(dates)
    for period, key in enumerate(dates, start=1):
        spot = spots[key]
        forward = forwards[key]
        spot_change = (notional * (spot - previous_spot)).quantize(CENT, rounding=ROUND_HALF_UP)
        curve_change = (notional * (forward - previous_forward)).quantize(CENT, rounding=ROUND_HALF_UP)
        if period == last_period:
            amortization = previous_remaining
            remaining = Decimal("0.00")
            contract_change = (spot_change - amortization).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            amortization = (spot_change - curve_change).quantize(CENT, rounding=ROUND_HALF_UP)
            remaining = (previous_remaining - amortization).quantize(CENT, rounding=ROUND_HALF_UP)
            contract_change = curve_change
        amort_total += amortization
        oci_total += spot_change
        spot_total += spot_change
        contract_total += contract_change
        rows.append(
            {
                "period": period,
                "date": key,
                "spot_rate": float(spot),
                "forward_rate": float(forward),
                "remaining_points": _out(remaining),
                "points_amort": _out(amortization),
                "spot_change": _out(spot_change),
                "oci_delta": _out(spot_change),
                "contract_fv_change": _out(contract_change),
            }
        )
        previous_spot = spot
        previous_forward = forward
        previous_remaining = remaining
    remaining_end = previous_remaining
    totals = {
        "period_count": len(rows),
        "notional": _out(notional),
        "contract_rate": float(contract_rate),
        "inception_spot": float(inception_spot),
        "total_points": _out(total_points),
        "amortization_total": _out(amort_total),
        "oci_total": _out(oci_total),
        "spot_change_total": _out(spot_total),
        "contract_fv_change_total": _out(contract_total),
        "remaining_end": _out(remaining_end),
    }
    proof = {
        "amortization_tie": 1.0 if amort_total == total_points else 0.0,
        "remaining_tie": 1.0 if remaining_end == 0 else 0.0,
        "oci_tie": 1.0 if oci_total == spot_total else 0.0,
        "contract_tie": 1.0 if contract_total == (oci_total - amort_total).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
    }
    return rows, totals, proof


def _solve_pik_preferred(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    quarter_count = _integer(_require(params, "quarters"), "quarters", minimum=1)
    net_income = _money(_require(params, "net_income"), "net_income", allow_negative=True)
    shares = _integer(_require(params, "shares_outstanding"), "shares_outstanding", minimum=1)
    terms: dict[str, str] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 3)
        if parts[0].upper() != "PREF":
            raise CardError(f"{label} tag must be PREF")
        key = parts[1].lower()
        if key not in ("par", "rate") or key in terms:
            raise CardError(f"{label} needs one par and one rate term")
        terms[key] = parts[2]
    if set(terms) != {"par", "rate"}:
        raise CardError("records must include PREF par and PREF rate")
    par = _money(terms["par"], "par")
    rate = _pct(terms["rate"], "rate", allow_zero=False)
    if par <= 0 or quarter_count > 40:
        raise CardError("par must be positive and quarters no more than 40")
    quarterly_rate = rate / Decimal(4)
    carrying = par
    cumulative = Decimal("0.00")
    rows: list[dict[str, object]] = []
    for quarter in range(1, quarter_count + 1):
        dividend = (carrying * quarterly_rate / Decimal(100)).quantize(CENT, rounding=ROUND_HALF_UP)
        beginning = carrying
        carrying = (carrying + dividend).quantize(CENT, rounding=ROUND_HALF_UP)
        cumulative = (cumulative + dividend).quantize(CENT, rounding=ROUND_HALF_UP)
        rows.append(
            {
                "quarter": quarter,
                "begin_carrying": _out(beginning),
                "quarterly_rate": float(rate),
                "pik_dividend": _out(dividend),
                "end_carrying": _out(carrying),
                "cumulative_dividends": _out(cumulative),
                "liquidation_preference": _out(par + cumulative),
            }
        )
    income_to_common = (net_income - cumulative).quantize(CENT, rounding=ROUND_HALF_UP)
    eps = (income_to_common / Decimal(shares)).quantize(EPS_UNIT, rounding=ROUND_HALF_UP)
    eps_gap = (income_to_common - (eps * shares)).quantize(EPS_UNIT, rounding=ROUND_HALF_UP)
    totals = {
        "quarter_count": quarter_count,
        "par_value": _out(par),
        "quarterly_rate": float(rate),
        "pik_dividend_total": _out(cumulative),
        "ending_carrying": _out(carrying),
        "ending_liquidation_preference": _out(par + cumulative),
        "net_income": _out(net_income),
        "preferred_claim": _out(cumulative),
        "income_to_common": _out(income_to_common),
        "shares_outstanding": shares,
        "eps": _out_eps(eps),
        "eps_gap": _out_eps(eps_gap),
    }
    proof = {
        "ending_tie": 1.0 if carrying == (par + cumulative).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "income_tie": 1.0 if income_to_common == (net_income - cumulative).quantize(CENT, rounding=ROUND_HALF_UP) else 0.0,
        "eps_gap": _out_eps(eps_gap),
        "eps_tie": 1.0 if abs(eps * shares - income_to_common) <= EPS_UNIT * shares else 0.0,
    }
    return rows, totals, proof


SOLVERS = {
    "fin-gl-cash-to-accrual-bridge": _solve_cash_to_accrual,
    "fin-gl-accrual-to-cash-schedc": _solve_accrual_to_cash,
    "fin-gl-nonprofit-net-asset-roll": _solve_nonprofit_net_asset_roll,
    "fin-gl-nonprofit-func-exp-mat": _solve_nonprofit_func_exp_mat,
    "fin-gl-fund-accounting-selfbal": _solve_fund_accounting_selfbal,
    "fin-gl-us-gaap-xbrl-calc-check": _solve_xbrl_calc,
    "fin-gl-quickbooks-iif-export": _solve_quickbooks_iif,
    "fin-gl-audit-mus-sample-select": _solve_mus_sample,
    "fin-gl-yearend-cutoff-bol-test": _solve_cutoff,
    "fin-gl-htm-bond-eim-amort-je": _solve_htm_bond_eim,
    "fin-gl-afs-debt-oci-mtm-je": _solve_afs_oci,
    "fin-gl-equity-sec-asc321-mtm": _solve_asc321_equity,
    "fin-gl-ir-swap-cashflow-hedge": _solve_ir_swap,
    "fin-gl-fx-forward-points-hedge": _solve_fx_forward,
    "fin-gl-pik-preferred-div-accrete": _solve_pik_preferred,
}


def render(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise CardError("the card is empty")
    try:
        card = json.loads(text)
    except ValueError as exc:
        raise CardError("the card is not valid JSON") from exc
    if not isinstance(card, dict):
        raise CardError("the card must be one JSON object")
    if set(card) != CARD_KEYS:
        raise CardError("the card must have exactly task_id, as_of_date, entity, params, and records")
    task_id = card["task_id"]
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        raise CardError("task_id must be one of the fifteen supported GL task ids")
    as_of_text = card["as_of_date"]
    if not isinstance(as_of_text, str):
        raise CardError("as_of_date must be a string")
    as_of = _date(as_of_text, "as_of_date")
    entity = card["entity"]
    if not isinstance(entity, str) or not entity.strip():
        raise CardError("entity must be a non-empty string")
    raw_params = card["params"]
    raw_records = card["records"]
    if not isinstance(raw_params, list) or not all(isinstance(item, str) for item in raw_params):
        raise CardError("params must be an array of strings")
    if not isinstance(raw_records, list) or not all(isinstance(item, str) for item in raw_records):
        raise CardError("records must be an array of strings")
    params, records = _route_records(raw_params, raw_records)
    card = {"task_id": task_id, "as_of_date": as_of_text, "entity": entity, "params": params, "records": records}
    rows, totals, proof = SOLVERS[task_id](card, as_of)
    payload = {
        "task_id": task_id,
        "as_of_date": as_of.isoformat(),
        "entity": entity,
        "rows": rows,
        "totals": totals,
        "proof": proof,
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: Could not read the card file. Output the card as one file.")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(f"FIX: {exc}. Output one JSON card with task_id, as_of_date, entity, params, and records.")
        return 1
    except Exception:  # noqa: BLE001 - any unforeseen input still gets a FIX line, never a traceback
        print("FIX: The card could not be rendered. Output one JSON card with task_id, as_of_date, entity, params, and records.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
