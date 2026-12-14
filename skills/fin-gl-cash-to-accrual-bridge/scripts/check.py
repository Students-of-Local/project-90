#!/usr/bin/env python3
"""Deterministic two-layer checker for the fin-gl-cash-to-accrual-bridge Project 90 skill.

Layer 1 (`runtime`) reads ONLY the candidate output. It proves the artifact is well formed
and internally consistent: exact top-level and row key sets, task_id dispatch, ISO dates,
cent amounts, sorted rows, and every task-specific total and tie-out. It never reads the
card, so any well-formed output from any case passes.

Layer 2 (`grade`) runs Layer 1, requires the output to match every field of
case["expected"], and dispatches on case["task_id"] to fifteen task-specific grading
functions that re-prove the task's cent totals and tie-outs.
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path

TOP_KEYS = {"task_id", "as_of_date", "entity", "rows", "totals", "proof"}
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
IIF_DATE_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")


def _date(text: str, label: str) -> datetime.date:
    match = ISO_RE.match(text.strip())
    if match is None:
        raise CardError(f"{label} must be an ISO YYYY-MM-DD date")
    try:
        return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError as exc:
        raise CardError(f"{label} must be a real calendar date") from exc


def _json_date(text: object) -> datetime.date | None:
    if not isinstance(text, str):
        return None
    match = ISO_RE.match(text.strip())
    if match is None:
        return None
    try:
        return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _num(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    if not amount.is_finite() or amount < -MAX_MONEY or amount > MAX_MONEY:
        return None
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _raw_num(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    if not amount.is_finite() or abs(amount) > MAX_MONEY:
        return None
    return amount


def _nonneg(value: object) -> Decimal | None:
    amount = _num(value)
    if amount is None or amount < 0:
        return None
    return amount


def _pct_value(value: object) -> Decimal | None:
    amount = _raw_num(value)
    if amount is None or amount < 0 or amount > 100:
        return None
    return amount


def _int_value(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _text_value(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _bool_value(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def _sort_key(text: str) -> tuple[str, str]:
    return (text.casefold(), text)


def _row_keys(row: object, keys: set[str], index: int) -> list[str]:
    if not isinstance(row, dict) or set(row) != keys:
        return [f"FIX: rows[{index}] must have exactly the task row fields."]
    return []


def _total_keys(totals: dict[str, object], keys: set[str]) -> list[str]:
    if set(totals) != keys:
        return ["FIX: totals must have exactly the task total fields."]
    return []


def _proof_keys(proof: dict[str, object], keys: set[str]) -> list[str]:
    if set(proof) != keys:
        return ["FIX: proof must have exactly the task proof fields."]
    return []


def _row_sum(rows: list[dict[str, object]], field: str) -> Decimal | None:
    total = Decimal("0.00")
    for row in rows:
        value = _num(row.get(field))
        if value is None:
            return None
        total += value
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def _int_row_sum(rows: list[dict[str, object]], field: str) -> int | None:
    total = 0
    for row in rows:
        value = _int_value(row.get(field))
        if value is None:
            return None
        total += value
    return total


def _total_num(totals: dict[str, object], field: str) -> Decimal | None:
    return _num(totals.get(field))


def _total_int(totals: dict[str, object], field: str) -> int | None:
    return _int_value(totals.get(field))


def _check_equal(actual: Decimal | int | None, expected: Decimal | int | None, message: str) -> list[str]:
    if actual is None or expected is None or actual != expected:
        return [f"FIX: {message}"]
    return []


def _check_count(actual: object, expected: int, message: str) -> list[str]:
    if _int_value(actual) != expected:
        return [f"FIX: {message}"]
    return []


def _check_sorted(rows: list[dict[str, object]], field: str) -> list[str]:
    if any(not isinstance(row, dict) or field not in row for row in rows):
        return ["FIX: rows must carry the task sort field."]
    values = [str(row[field]) for row in rows]
    if values != sorted(values, key=_sort_key):
        return ["FIX: rows must be sorted by their id field."]
    return []


def _check_iso_field(row: dict[str, object], field: str, index: int, *, optional: bool = False) -> list[str]:
    value = row.get(field)
    if optional and value == "":
        return []
    if _json_date(value) is None:
        return [f"FIX: rows[{index}].{field} must be an ISO date."]
    return []


def _check_bool(actual: object, expected: bool, message: str) -> list[str]:
    if _bool_value(actual) is not expected:
        return [f"FIX: {message}"]
    return []


def _tie(actual: Decimal, expected: Decimal) -> bool:
    return actual.quantize(CENT, rounding=ROUND_HALF_UP) == expected.quantize(CENT, rounding=ROUND_HALF_UP)


def _runtime_cash_to_accrual(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"account", "kind", "begin", "end", "delta", "adjustment"}
    total_keys = {"cash_receipts", "cash_disbursements", "cash_net_income", "accrual_revenue", "accrual_expenses", "revenue_adjustment", "expense_adjustment", "net_income"}
    proof_keys = {"cash_basis_net_income", "revenue_adjustments", "expense_adjustments", "accrual_net_income", "bridge_delta", "bridge_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    order = ("AR", "DEFERRED_REV", "AP", "PREPAID", "ACCRUED", "INVENTORY")
    kinds = {"AR": "revenue", "DEFERRED_REV": "revenue", "AP": "expense", "PREPAID": "expense", "ACCRUED": "expense", "INVENTORY": "expense"}
    if [row.get("account") for row in rows] != list(order):
        return errors + ["FIX: rows must name AR, DEFERRED_REV, AP, PREPAID, ACCRUED, INVENTORY in order."]
    revenue_adj = Decimal("0.00")
    expense_adj = Decimal("0.00")
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        account = str(row["account"])
        if row["kind"] != kinds[account]:
            errors.append("FIX: every row kind must match its account class.")
        begin = _num(row["begin"])
        end = _num(row["end"])
        delta = _num(row["delta"])
        adjustment = _num(row["adjustment"])
        if None in (begin, end, delta, adjustment):
            errors.append(f"FIX: rows[{index}] balances and adjustment must be cent amounts.")
            continue
        if not _tie(delta, end - begin):
            errors.append(f"FIX: rows[{index}] delta must equal end minus begin.")
        if account in ("AR", "PREPAID", "INVENTORY"):
            if not _tie(adjustment, delta):
                errors.append(f"FIX: rows[{index}] adjustment sign is wrong for this account.")
        else:
            if not _tie(adjustment, begin - end):
                errors.append(f"FIX: rows[{index}] adjustment sign is wrong for this account.")
        if kinds[account] == "revenue":
            revenue_adj += adjustment
        else:
            expense_adj += adjustment
    revenue_adj = revenue_adj.quantize(CENT, rounding=ROUND_HALF_UP)
    expense_adj = expense_adj.quantize(CENT, rounding=ROUND_HALF_UP)
    cash_receipts = _total_num(totals, "cash_receipts")
    cash_disbursements = _total_num(totals, "cash_disbursements")
    cash_net = _total_num(totals, "cash_net_income")
    accrual_revenue = _total_num(totals, "accrual_revenue")
    accrual_expenses = _total_num(totals, "accrual_expenses")
    net_income = _total_num(totals, "net_income")
    if None in (cash_receipts, cash_disbursements, cash_net, accrual_revenue, accrual_expenses, net_income):
        return errors + ["FIX: totals must carry the cash and accrual bridge amounts."]
    errors += _check_equal(_total_num(totals, "revenue_adjustment"), revenue_adj, "totals revenue_adjustment must equal the revenue row adjustments.")
    errors += _check_equal(_total_num(totals, "expense_adjustment"), expense_adj, "totals expense_adjustment must equal the expense row adjustments.")
    errors += _check_equal(cash_net, cash_receipts - cash_disbursements, "totals cash_net_income must equal cash receipts minus disbursements.")
    errors += _check_equal(accrual_revenue, cash_receipts + revenue_adj, "totals accrual_revenue must add revenue adjustments to cash receipts.")
    errors += _check_equal(accrual_expenses, cash_disbursements - expense_adj, "totals accrual_expenses must remove expense adjustments from cash disbursements.")
    errors += _check_equal(net_income, accrual_revenue - accrual_expenses, "totals net_income must equal accrual revenue minus accrual expenses.")
    bridge = (net_income - cash_net).quantize(CENT, rounding=ROUND_HALF_UP)
    errors += _check_equal(_total_num(proof, "cash_basis_net_income"), cash_net, "proof cash_basis_net_income must match the cash total.")
    errors += _check_equal(_total_num(proof, "revenue_adjustments"), revenue_adj, "proof revenue_adjustments must match the revenue adjustment total.")
    errors += _check_equal(_total_num(proof, "expense_adjustments"), expense_adj, "proof expense_adjustments must match the expense adjustment total.")
    errors += _check_equal(_total_num(proof, "accrual_net_income"), net_income, "proof accrual_net_income must match the accrual total.")
    errors += _check_equal(_total_num(proof, "bridge_delta"), bridge, "proof bridge_delta must equal accrual minus cash net income.")
    errors += _check_equal(_total_num(proof, "bridge_tie"), Decimal("1.00"), "proof bridge_tie must be 1.00 when the bridge ties.")
    return errors


def _runtime_accrual_to_cash(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"item", "row_type", "amount", "begin", "end", "delta", "adjustment"}
    total_keys = {"accrual_revenue", "accrual_expenses", "accrual_net_income", "noncash_total", "wc_adjustment_total", "total_adjustments", "cash_basis_net_income", "taxable_income"}
    proof_keys = {"accrual_tie", "cash_bridge_tie", "adjustment_sum_tie", "taxable_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    wc_order = ("AR", "INVENTORY", "AP", "DEFERRED_REV", "ACCRUED", "PREPAID")
    signs = {"AR": -1, "INVENTORY": -1, "AP": 1, "DEFERRED_REV": 1, "ACCRUED": 1, "PREPAID": -1}
    noncash_rows = [row for row in rows if row.get("row_type") == "noncash"]
    wc_rows = [row for row in rows if row.get("row_type") == "wc"]
    if len(noncash_rows) + len(wc_rows) != len(rows) or not noncash_rows:
        return errors + ["FIX: rows must be noncash rows followed by six working-capital rows."]
    if [row.get("item") for row in wc_rows] != list(wc_order):
        return errors + ["FIX: working-capital rows must name AR, INVENTORY, AP, DEFERRED_REV, ACCRUED, PREPAID in order."]
    noncash_total = Decimal("0.00")
    wc_total = Decimal("0.00")
    for index, row in enumerate(noncash_rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        amount = _num(row["amount"])
        if amount is None or amount < 0:
            errors.append(f"FIX: rows[{index}] noncash amount must be a non-negative cent amount.")
            continue
        zeros = [_num(row[field]) for field in ("begin", "end", "delta")]
        if any(value != 0 for value in zeros):
            errors.append(f"FIX: rows[{index}] noncash begin, end, and delta must be zero.")
        errors += _check_equal(_num(row["adjustment"]), amount, f"rows[{index}] noncash adjustment must equal its amount.")
        noncash_total += amount
    for offset, row in enumerate(wc_rows):
        index = len(noncash_rows) + offset
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        item = str(row["item"])
        begin = _num(row["begin"])
        end = _num(row["end"])
        delta = _num(row["delta"])
        adjustment = _num(row["adjustment"])
        if None in (begin, end, delta, adjustment):
            errors.append(f"FIX: rows[{index}] working-capital values must be cent amounts.")
            continue
        if _num(row["amount"]) != 0:
            errors.append(f"FIX: rows[{index}] working-capital amount must be zero.")
        errors += _check_equal(delta, end - begin, f"rows[{index}] delta must equal end minus begin.")
        errors += _check_equal(adjustment, delta * signs[item], f"rows[{index}] adjustment sign is wrong for this working-capital item.")
        wc_total += adjustment
    noncash_total = noncash_total.quantize(CENT, rounding=ROUND_HALF_UP)
    wc_total = wc_total.quantize(CENT, rounding=ROUND_HALF_UP)
    total_adjustments = (noncash_total + wc_total).quantize(CENT, rounding=ROUND_HALF_UP)
    accrual_net = _total_num(totals, "accrual_net_income")
    cash_net = _total_num(totals, "cash_basis_net_income")
    taxable = _total_num(totals, "taxable_income")
    if None in (accrual_net, cash_net, taxable):
        return errors + ["FIX: totals must carry the accrual and cash net income amounts."]
    errors += _check_equal(_total_num(totals, "accrual_net_income"), _total_num(totals, "accrual_revenue") - _total_num(totals, "accrual_expenses") if _total_num(totals, "accrual_revenue") is not None and _total_num(totals, "accrual_expenses") is not None else None, "totals accrual_net_income must equal accrual revenue minus accrual expenses.")
    errors += _check_equal(_total_num(totals, "noncash_total"), noncash_total, "totals noncash_total must equal the noncash row amounts.")
    errors += _check_equal(_total_num(totals, "wc_adjustment_total"), wc_total, "totals wc_adjustment_total must equal the working-capital adjustments.")
    errors += _check_equal(_total_num(totals, "total_adjustments"), total_adjustments, "totals total_adjustments must equal noncash plus working-capital adjustments.")
    errors += _check_equal(cash_net, accrual_net + total_adjustments, "totals cash_basis_net_income must equal accrual net income plus total adjustments.")
    errors += _check_equal(taxable, cash_net, "totals taxable_income must equal cash-basis net income.")
    errors += _check_equal(_total_num(proof, "accrual_tie"), Decimal("1.00"), "proof accrual_tie must be 1.00 when accrual net income ties.")
    errors += _check_equal(_total_num(proof, "cash_bridge_tie"), Decimal("1.00"), "proof cash_bridge_tie must be 1.00 when the cash bridge ties.")
    errors += _check_equal(_total_num(proof, "adjustment_sum_tie"), Decimal("1.00"), "proof adjustment_sum_tie must be 1.00 when the adjustment totals tie.")
    errors += _check_equal(_total_num(proof, "taxable_tie"), Decimal("1.00"), "proof taxable_tie must be 1.00 when taxable income ties.")
    return errors


def _runtime_nonprofit_net_asset_roll(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"event_id", "event_type", "restriction", "amount", "with_effect", "without_effect"}
    total_keys = {"beg_without", "beg_with", "contributions_with", "contributions_without", "returns_with", "returns_without", "releases_total", "expenses", "total_contributions", "total_returns", "with_end", "without_end", "total_end"}
    proof_keys = {"release_tie", "conservation_tie", "with_end_tie", "without_end_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "event_id")
    contributions_with = Decimal("0.00")
    contributions_without = Decimal("0.00")
    returns_with = Decimal("0.00")
    returns_without = Decimal("0.00")
    releases = Decimal("0.00")
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        event_type = row["event_type"]
        restriction = row["restriction"]
        amount = _num(row["amount"])
        with_effect = _num(row["with_effect"])
        without_effect = _num(row["without_effect"])
        if amount is None or with_effect is None or without_effect is None or amount <= 0:
            errors.append(f"FIX: rows[{index}] donor event amounts must be positive cent amounts.")
            continue
        if event_type in ("contribution", "return"):
            if restriction not in ("with", "without"):
                errors.append(f"FIX: rows[{index}] restriction must be with or without.")
                continue
            expected_with = amount if restriction == "with" else Decimal("0.00")
            expected_without = amount if restriction == "without" else Decimal("0.00")
            if not _tie(with_effect, expected_with) or not _tie(without_effect, expected_without):
                errors.append(f"FIX: rows[{index}] event effects must match its restriction.")
            if event_type == "contribution":
                contributions_with += with_effect
                contributions_without += without_effect
            else:
                returns_with += with_effect
                returns_without += without_effect
        elif event_type == "release":
            if not _tie(with_effect, -amount) or not _tie(without_effect, amount):
                errors.append(f"FIX: rows[{index}] release must decrease restricted and increase unrestricted net assets.")
            releases += amount
        else:
            errors.append(f"FIX: rows[{index}] event_type must be contribution, return, or release.")
    if errors:
        return errors
    contributions_with = contributions_with.quantize(CENT, rounding=ROUND_HALF_UP)
    contributions_without = contributions_without.quantize(CENT, rounding=ROUND_HALF_UP)
    returns_with = returns_with.quantize(CENT, rounding=ROUND_HALF_UP)
    returns_without = returns_without.quantize(CENT, rounding=ROUND_HALF_UP)
    releases = releases.quantize(CENT, rounding=ROUND_HALF_UP)
    beg_with = _total_num(totals, "beg_with")
    beg_without = _total_num(totals, "beg_without")
    expenses = _total_num(totals, "expenses")
    with_end = _total_num(totals, "with_end")
    without_end = _total_num(totals, "without_end")
    total_end = _total_num(totals, "total_end")
    if None in (beg_with, beg_without, expenses, with_end, without_end, total_end):
        return errors + ["FIX: totals must carry the beginning, expense, and ending net-asset amounts."]
    errors += _check_equal(_total_num(totals, "contributions_with"), contributions_with, "totals contributions_with must equal the restricted contribution effects.")
    errors += _check_equal(_total_num(totals, "contributions_without"), contributions_without, "totals contributions_without must equal the unrestricted contribution effects.")
    errors += _check_equal(_total_num(totals, "returns_with"), returns_with, "totals returns_with must equal the restricted return effects.")
    errors += _check_equal(_total_num(totals, "returns_without"), returns_without, "totals returns_without must equal the unrestricted return effects.")
    errors += _check_equal(_total_num(totals, "releases_total"), releases, "totals releases_total must equal the release amounts.")
    errors += _check_equal(_total_num(totals, "total_contributions"), contributions_with + contributions_without, "totals total_contributions must equal both contribution columns.")
    errors += _check_equal(_total_num(totals, "total_returns"), returns_with + returns_without, "totals total_returns must equal both return columns.")
    errors += _check_equal(with_end, beg_with + contributions_with + returns_with - releases, "totals with_end must roll the restricted column.")
    errors += _check_equal(without_end, beg_without + contributions_without + returns_without + releases - expenses, "totals without_end must roll the unrestricted column.")
    errors += _check_equal(total_end, with_end + without_end, "totals total_end must equal both ending columns.")
    errors += _check_equal(_total_num(proof, "release_tie"), Decimal("1.00"), "proof release_tie must be 1.00 when releases conserve net assets.")
    errors += _check_equal(_total_num(proof, "conservation_tie"), Decimal("1.00"), "proof conservation_tie must be 1.00 when total net assets conserve.")
    errors += _check_equal(_total_num(proof, "with_end_tie"), Decimal("1.00"), "proof with_end_tie must be 1.00 when the restricted roll ties.")
    errors += _check_equal(_total_num(proof, "without_end_tie"), Decimal("1.00"), "proof without_end_tie must be 1.00 when the unrestricted roll ties.")
    return errors


def _runtime_nonprofit_func_exp_mat(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"expense", "amount", "driver", "program", "management", "fundraising", "total"}
    total_keys = {"expense_count", "program_total", "management_total", "fundraising_total", "grand_total"}
    proof_keys = {"row_tie_count", "grand_tie", "column_tie", "amount_total"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "expense")
    program = Decimal("0.00")
    management = Decimal("0.00")
    fundraising = Decimal("0.00")
    amount_total = Decimal("0.00")
    row_ties = 0
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        amount = _num(row["amount"])
        p = _num(row["program"])
        m = _num(row["management"])
        f = _num(row["fundraising"])
        total = _num(row["total"])
        if None in (amount, p, m, f, total) or amount is None or amount <= 0:
            errors.append(f"FIX: rows[{index}] functional expense amounts must be positive cent amounts.")
            continue
        if row["driver"] not in ("time", "sqft"):
            errors.append(f"FIX: rows[{index}] driver must be time or sqft.")
        if not _tie(p + m + f, total):
            errors.append(f"FIX: rows[{index}] program, management, and fundraising must sum to the row total.")
        if not _tie(total, amount):
            errors.append(f"FIX: rows[{index}] row total must equal the natural expense amount.")
        else:
            row_ties += 1
        program += p
        management += m
        fundraising += f
        amount_total += amount
    if errors:
        return errors
    grand = (program + management + fundraising).quantize(CENT, rounding=ROUND_HALF_UP)
    errors += _check_count(totals.get("expense_count"), len(rows), "totals expense_count must equal the row count.")
    errors += _check_equal(_total_num(totals, "program_total"), program, "totals program_total must equal the program column.")
    errors += _check_equal(_total_num(totals, "management_total"), management, "totals management_total must equal the management column.")
    errors += _check_equal(_total_num(totals, "fundraising_total"), fundraising, "totals fundraising_total must equal the fundraising column.")
    errors += _check_equal(_total_num(totals, "grand_total"), grand, "totals grand_total must equal the three column totals.")
    errors += _check_equal(_total_num(proof, "row_tie_count"), Decimal(len(rows)), "proof row_tie_count must equal the row count.")
    errors += _check_equal(_total_num(proof, "grand_tie"), Decimal("1.00"), "proof grand_tie must be 1.00 when natural expenses equal the grand total.")
    errors += _check_equal(_total_num(proof, "column_tie"), Decimal("1.00"), "proof column_tie must be 1.00 when the columns tie.")
    errors += _check_equal(_total_num(proof, "amount_total"), amount_total, "proof amount_total must equal the natural expense total.")
    return errors


def _runtime_fund_accounting_selfbal(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"fund", "debit_total", "credit_total", "assets", "due_from", "liabilities", "due_to", "fund_balance", "balance_gap", "status"}
    total_keys = {"fund_count", "tx_count", "debit_total", "credit_total", "assets_total", "due_from_total", "liabilities_total", "due_to_total", "fund_balance_total", "due_from_to_tie", "equation_gap_total", "balanced_fund_count"}
    proof_keys = {"debit_credit_tie", "due_tie", "equation_tie", "fund_count_check"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "fund")
    debit_total = Decimal("0.00")
    credit_total = Decimal("0.00")
    assets_total = Decimal("0.00")
    due_from_total = Decimal("0.00")
    liabilities_total = Decimal("0.00")
    due_to_total = Decimal("0.00")
    fund_balance_total = Decimal("0.00")
    balanced = 0
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        values = {field: _num(row[field]) for field in ("debit_total", "credit_total", "assets", "due_from", "liabilities", "due_to", "fund_balance", "balance_gap")}
        if any(value is None for value in values.values()):
            errors.append(f"FIX: rows[{index}] fund values must be cent amounts.")
            continue
        debit = values["debit_total"]
        credit = values["credit_total"]
        assets = values["assets"]
        due_from = values["due_from"]
        liabilities = values["liabilities"]
        due_to = values["due_to"]
        fund_balance = values["fund_balance"]
        gap = values["balance_gap"]
        if not _tie(debit, credit):
            errors.append(f"FIX: rows[{index}] debit_total must equal credit_total within the fund.")
        expected_gap = (assets + due_from - liabilities - due_to - fund_balance).quantize(CENT, rounding=ROUND_HALF_UP)
        if not _tie(gap, expected_gap):
            errors.append(f"FIX: rows[{index}] balance_gap must equal assets plus due-from minus liabilities, due-to, and fund balance.")
        expected_status = "balanced" if expected_gap == 0 else "unbalanced"
        if row["status"] != expected_status:
            errors.append(f"FIX: rows[{index}] status must match the fund balance gap.")
        if expected_gap == 0:
            balanced += 1
        debit_total += debit
        credit_total += credit
        assets_total += assets
        due_from_total += due_from
        liabilities_total += liabilities
        due_to_total += due_to
        fund_balance_total += fund_balance
    if errors:
        return errors
    errors += _check_count(totals.get("fund_count"), len(rows), "totals fund_count must equal the row count.")
    errors += _check_equal(_total_num(totals, "debit_total"), debit_total, "totals debit_total must equal the fund debit totals.")
    errors += _check_equal(_total_num(totals, "credit_total"), credit_total, "totals credit_total must equal the fund credit totals.")
    errors += _check_equal(_total_num(totals, "assets_total"), assets_total, "totals assets_total must equal the fund asset balances.")
    errors += _check_equal(_total_num(totals, "due_from_total"), due_from_total, "totals due_from_total must equal the fund due-from balances.")
    errors += _check_equal(_total_num(totals, "liabilities_total"), liabilities_total, "totals liabilities_total must equal the fund liability balances.")
    errors += _check_equal(_total_num(totals, "due_to_total"), due_to_total, "totals due_to_total must equal the fund due-to balances.")
    errors += _check_equal(_total_num(totals, "equation_gap_total"), assets_total + due_from_total - liabilities_total - due_to_total - fund_balance_total, "totals equation_gap_total must equal the aggregate A equals L plus FB gap.")
    errors += _check_count(totals.get("balanced_fund_count"), balanced, "totals balanced_fund_count must equal the balanced rows.")
    errors += _check_equal(_total_num(totals, "due_from_to_tie"), Decimal("1.00") if due_from_total == due_to_total else Decimal("0.00"), "totals due_from_to_tie must match the due-from and due-to totals.")
    errors += _check_equal(_total_num(proof, "debit_credit_tie"), Decimal("1.00"), "proof debit_credit_tie must be 1.00 when debits equal credits.")
    errors += _check_equal(_total_num(proof, "due_tie"), Decimal("1.00") if due_from_total == due_to_total else Decimal("0.00"), "proof due_tie must match the due-from and due-to totals.")
    errors += _check_equal(_total_num(proof, "equation_tie"), Decimal("1.00") if _tie(assets_total + due_from_total, liabilities_total + due_to_total + fund_balance_total) else Decimal("0.00"), "proof equation_tie must match the aggregate fund equation.")
    errors += _check_equal(_total_num(proof, "fund_count_check"), Decimal(len(rows)), "proof fund_count_check must equal the row count.")
    return errors


def _runtime_xbrl_calc(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"fact_id", "parent", "concept", "statement", "weight", "declared", "computed", "diff", "status"}
    total_keys = {"fact_count", "parent_count", "leaf_count", "root_count", "mismatch_count", "abs_diff_total", "checked_value_total"}
    proof_keys = {"mismatch_free", "parent_tie_count", "parent_count_check", "abs_diff_total_check"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "fact_id")
    by_id: dict[str, dict[str, object]] = {}
    children: dict[str, list[dict[str, object]]] = {}
    roots = 0
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        fact_id = _text_value(row["fact_id"])
        if fact_id is None or fact_id in by_id:
            errors.append(f"FIX: rows[{index}] fact_id must be unique and non-empty.")
            continue
        if _int_value(row["weight"]) not in (-1, 1):
            errors.append(f"FIX: rows[{index}] weight must be 1 or -1.")
        if _text_value(row["concept"]) is None or _text_value(row["statement"]) is None:
            errors.append(f"FIX: rows[{index}] concept and statement must be non-empty.")
        declared = _num(row["declared"])
        computed = _num(row["computed"])
        diff = _num(row["diff"])
        if None in (declared, computed, diff):
            errors.append(f"FIX: rows[{index}] declared, computed, and diff must be cent amounts.")
            continue
        by_id[fact_id] = row
        parent = str(row["parent"]).strip()
        if parent.upper() in ("ROOT", ""):
            roots += 1
        else:
            children.setdefault(parent, []).append(row)
    if errors:
        return errors
    parent_count = 0
    leaf_count = 0
    mismatch_count = 0
    abs_diff_total = Decimal("0.00")
    checked_value_total = Decimal("0.00")
    for row in rows:
        fact_id = str(row["fact_id"])
        declared = _num(row["declared"])
        computed = _num(row["computed"])
        diff = _num(row["diff"])
        if declared is None or computed is None or diff is None:
            continue
        if fact_id in children:
            expected = sum((_num(child["weight"]) * _num(child["declared"]) for child in children[fact_id]), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)  # type: ignore[operator]
            parent_count += 1
            checked_value_total += expected
            expected_diff = (declared - expected).quantize(CENT, rounding=ROUND_HALF_UP)
            expected_status = "tied" if expected_diff == 0 else "mismatch"
            if not _tie(computed, expected) or not _tie(diff, expected_diff) or row["status"] != expected_status:
                errors.append("FIX: a parent fact must equal the signed weighted sum of its children.")
            if expected_diff != 0:
                mismatch_count += 1
                abs_diff_total += abs(expected_diff)
        else:
            leaf_count += 1
            if row["status"] != "leaf" or not _tie(computed, declared) or diff != 0:
                errors.append("FIX: a leaf fact must carry status leaf and a zero diff.")
    for row in rows:
        parent = str(row["parent"]).strip()
        if parent.upper() not in ("ROOT", "") and parent not in by_id:
            errors.append("FIX: every parent must name another fact or ROOT.")
    if roots == 0:
        errors.append("FIX: at least one fact must be a ROOT.")
    errors += _check_count(totals.get("fact_count"), len(rows), "totals fact_count must equal the row count.")
    errors += _check_count(totals.get("parent_count"), parent_count, "totals parent_count must equal the checked parent count.")
    errors += _check_count(totals.get("leaf_count"), leaf_count, "totals leaf_count must equal the leaf count.")
    errors += _check_count(totals.get("root_count"), roots, "totals root_count must equal the ROOT count.")
    errors += _check_count(totals.get("mismatch_count"), mismatch_count, "totals mismatch_count must equal the mismatch count.")
    errors += _check_equal(_total_num(totals, "abs_diff_total"), abs_diff_total, "totals abs_diff_total must equal the parent differences.")
    errors += _check_equal(_total_num(totals, "checked_value_total"), checked_value_total, "totals checked_value_total must equal the parent computed values.")
    errors += _check_equal(_total_num(proof, "mismatch_free"), Decimal("1.00") if mismatch_count == 0 else Decimal("0.00"), "proof mismatch_free must match the mismatch count.")
    errors += _check_equal(_total_num(proof, "parent_tie_count"), Decimal(parent_count - mismatch_count), "proof parent_tie_count must equal the tied parent count.")
    errors += _check_equal(_total_num(proof, "parent_count_check"), Decimal(parent_count), "proof parent_count_check must equal the parent count.")
    errors += _check_equal(_total_num(proof, "abs_diff_total_check"), abs_diff_total, "proof abs_diff_total_check must equal the parent differences.")
    return errors


def _runtime_quickbooks_iif(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"txn_id", "line_no", "line_type", "iif_line", "amount"}
    total_keys = {"txn_count", "je_line_count", "iif_row_count", "balanced_txn_count", "unbalanced_txn_count", "amount_total", "spl_count", "trns_count", "endtrns_count"}
    proof_keys = {"balanced_tie", "amount_tie", "row_count_tie", "line_type_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    groups: dict[str, list[dict[str, object]]] = {}
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        txn_id = _text_value(row["txn_id"])
        line_no = _int_value(row["line_no"])
        line_type = row["line_type"]
        iif_line = row["iif_line"]
        amount = _num(row["amount"])
        if txn_id is None or line_no is None or amount is None or not isinstance(iif_line, str):
            errors.append(f"FIX: rows[{index}] needs a transaction id, line number, amount, and IIF text.")
            continue
        if line_type not in ("TRNS", "SPL", "ENDTRNS"):
            errors.append(f"FIX: rows[{index}].line_type must be TRNS, SPL, or ENDTRNS.")
            continue
        if line_type == "ENDTRNS":
            if iif_line != "!ENDTRNS" or amount != 0:
                errors.append(f"FIX: rows[{index}] ENDTRNS must carry !ENDTRNS and a zero amount.")
        else:
            prefix = "!" + str(line_type) + "\t"
            if not iif_line.startswith(prefix):
                errors.append(f"FIX: rows[{index}] IIF text must start with {prefix!r}.")
            fields = iif_line.split("\t")
            if len(fields) != 6 or not IIF_DATE_RE.match(fields[1]):
                errors.append(f"FIX: rows[{index}] IIF text must carry a date and five tab-separated fields after the prefix.")
            else:
                try:
                    parsed = Decimal(fields[5])
                except InvalidOperation:
                    parsed = None
                if parsed is None or parsed.quantize(CENT, rounding=ROUND_HALF_UP) != amount:
                    errors.append(f"FIX: rows[{index}] IIF amount field must match the row amount.")
        groups.setdefault(txn_id, []).append(row)
    if errors:
        return errors
    for txn_id, group in groups.items():
        group.sort(key=lambda item: int(item["line_no"]))
        if [int(item["line_no"]) for item in group] != list(range(1, len(group) + 1)):
            errors.append("FIX: each transaction must number its rows 1 through the row count.")
            continue
        if group[0]["line_type"] != "TRNS" or group[-1]["line_type"] != "ENDTRNS":
            errors.append("FIX: each transaction must start with TRNS and end with ENDTRNS.")
        if any(item["line_type"] != "SPL" for item in group[1:-1]):
            errors.append("FIX: only the first transaction row may be TRNS and only the last may be ENDTRNS.")
        line_sum = sum((_num(item["amount"]) for item in group[:-1]), Decimal("0.00")).quantize(CENT, rounding=ROUND_HALF_UP)  # type: ignore[arg-type]
        if line_sum != 0:
            errors.append("FIX: every transaction line amount must sum to zero.")
    je_rows = [row for row in rows if row["line_type"] in ("TRNS", "SPL")]
    trns_count = sum(1 for row in rows if row["line_type"] == "TRNS")
    spl_count = sum(1 for row in rows if row["line_type"] == "SPL")
    endtrns_count = sum(1 for row in rows if row["line_type"] == "ENDTRNS")
    amount_total = _row_sum(je_rows, "amount")
    errors += _check_count(totals.get("txn_count"), len(groups), "totals txn_count must equal the transaction count.")
    errors += _check_count(totals.get("je_line_count"), len(je_rows), "totals je_line_count must equal the JE line count.")
    errors += _check_count(totals.get("iif_row_count"), len(rows), "totals iif_row_count must equal the row count.")
    errors += _check_count(totals.get("balanced_txn_count"), len(groups), "totals balanced_txn_count must equal the transaction count.")
    errors += _check_count(totals.get("unbalanced_txn_count"), 0, "totals unbalanced_txn_count must be zero.")
    errors += _check_count(totals.get("trns_count"), trns_count, "totals trns_count must equal the TRNS row count.")
    errors += _check_count(totals.get("spl_count"), spl_count, "totals spl_count must equal the SPL row count.")
    errors += _check_count(totals.get("endtrns_count"), endtrns_count, "totals endtrns_count must equal the ENDTRNS row count.")
    errors += _check_equal(_total_num(totals, "amount_total"), amount_total, "totals amount_total must equal the JE line amounts.")
    errors += _check_equal(_total_num(proof, "balanced_tie"), Decimal("1.00"), "proof balanced_tie must be 1.00 when every transaction balances.")
    errors += _check_equal(_total_num(proof, "amount_tie"), Decimal("1.00"), "proof amount_tie must be 1.00 when all line amounts net to zero.")
    errors += _check_equal(_total_num(proof, "row_count_tie"), Decimal("1.00"), "proof row_count_tie must be 1.00 when IIF rows equal JE lines plus transactions.")
    errors += _check_equal(_total_num(proof, "line_type_tie"), Decimal("1.00"), "proof line_type_tie must be 1.00 when the line-type counts tie.")
    return errors


def _runtime_mus_sample(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"item_id", "book_value", "top_stratum", "cumulative_low", "cumulative_high", "selected"}
    total_keys = {"item_count", "population_total", "top_stratum_count", "top_stratum_total", "sampled_count", "sampled_population_total", "interval", "start", "r_factor", "tolerable_misstatement", "sample_count", "sample_total", "selection_point_count", "coverage_total"}
    proof_keys = {"population_tie", "interval_gap", "sample_tie", "coverage_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "item_id")
    interval = _total_num(totals, "interval")
    start = _total_num(totals, "start")
    r_factor = _raw_num(totals.get("r_factor"))
    tolerable = _total_num(totals, "tolerable_misstatement")
    if interval is None or start is None or r_factor is None or tolerable is None or interval <= 0 or start <= 0 or start > interval or r_factor <= 0:
        return errors + ["FIX: totals must carry a positive interval, start, R-factor, and tolerable misstatement."]
    top_total = Decimal("0.00")
    sampled_total = Decimal("0.00")
    cumulative = Decimal("0.00")
    sample_count = 0
    sample_total = Decimal("0.00")
    top_count = 0
    sampled_count = 0
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        amount = _num(row["book_value"])
        low = _num(row["cumulative_low"])
        high = _num(row["cumulative_high"])
        top = _bool_value(row["top_stratum"])
        selected = _bool_value(row["selected"])
        if amount is None or low is None or high is None or top is None or selected is None or amount <= 0:
            errors.append(f"FIX: rows[{index}] needs a positive book value, cumulative bounds, and boolean flags.")
            continue
        if top:
            top_count += 1
            top_total += amount
            if not _tie(low, high) or selected:
                errors.append(f"FIX: rows[{index}] top-stratum items must not advance the cumulative and must not be selected.")
        else:
            sampled_count += 1
            sampled_total += amount
            if not _tie(low, cumulative) or not _tie(high, cumulative + amount):
                errors.append(f"FIX: rows[{index}] cumulative bounds must follow the sampled population.")
            expected_selected = False
            if high >= start:
                k_min = 0 if low < start else int(((low - start) / interval).to_integral_value(rounding=ROUND_FLOOR)) + 1
                k_max = int(((high - start) / interval).to_integral_value(rounding=ROUND_FLOOR))
                expected_selected = k_max >= k_min
            if selected is not expected_selected:
                errors.append(f"FIX: rows[{index}] selected flag must match the systematic interval hits.")
            if selected:
                sample_count += 1
                sample_total += amount
            cumulative = high
    if errors:
        return errors
    population = _total_num(totals, "population_total")
    top_reported = _total_num(totals, "top_stratum_total")
    sampled_reported = _total_num(totals, "sampled_population_total")
    sample_reported = _total_num(totals, "sample_total")
    coverage = _total_num(totals, "coverage_total")
    selection_count = _total_int(totals, "selection_point_count")
    if None in (population, top_reported, sampled_reported, sample_reported, coverage):
        return errors + ["FIX: totals must carry the population and sample amounts."]
    expected_selection_count = 0
    if cumulative >= start:
        expected_selection_count = int(((cumulative - start) / interval).to_integral_value(rounding=ROUND_FLOOR)) + 1
    errors += _check_count(totals.get("item_count"), len(rows), "totals item_count must equal the row count.")
    errors += _check_count(totals.get("top_stratum_count"), top_count, "totals top_stratum_count must equal the top-stratum rows.")
    errors += _check_count(totals.get("sampled_count"), sampled_count, "totals sampled_count must equal the sampled rows.")
    errors += _check_count(totals.get("sample_count"), sample_count, "totals sample_count must equal the selected rows.")
    errors += _check_count(totals.get("selection_point_count"), expected_selection_count, "totals selection_point_count must match the interval hits.")
    errors += _check_equal(top_reported, top_total, "totals top_stratum_total must equal the top-stratum book values.")
    errors += _check_equal(sampled_reported, sampled_total, "totals sampled_population_total must equal the sampled book values.")
    errors += _check_equal(population, top_total + sampled_total, "totals population_total must equal the top stratum plus sampled population.")
    errors += _check_equal(sample_reported, sample_total, "totals sample_total must equal the selected book values.")
    errors += _check_equal(coverage, sample_total + top_total, "totals coverage_total must equal the sample plus top stratum.")
    errors += _check_equal(_total_num(proof, "population_tie"), Decimal("1.00"), "proof population_tie must be 1.00 when the population splits tie.")
    errors += _check_equal(_total_num(proof, "interval_gap"), (interval * r_factor).quantize(CENT, rounding=ROUND_HALF_UP) - tolerable, "proof interval_gap must equal interval times R-factor minus tolerable misstatement.")
    errors += _check_equal(_total_num(proof, "sample_tie"), Decimal("1.00") if sample_count <= expected_selection_count or expected_selection_count == 0 else Decimal("0.00"), "proof sample_tie must match the sample and selection point counts.")
    errors += _check_equal(_total_num(proof, "coverage_tie"), Decimal("1.00"), "proof coverage_tie must be 1.00 when coverage adds the sample and top stratum.")
    return errors


def _runtime_cutoff(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"record_id", "kind", "event_date", "recognition_date", "fob", "amount", "correct_period", "gl_date", "gl_period", "status", "misstatement"}
    total_keys = {"record_count", "revenue_count", "cogs_count", "error_count", "overstatement_total", "understatement_total", "net_misstatement", "revenue_misstatement", "cogs_misstatement"}
    proof_keys = {"net_tie", "over_under_tie", "error_count_tie", "kind_count_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "record_id")
    revenue_count = 0
    cogs_count = 0
    error_count = 0
    over = Decimal("0.00")
    under = Decimal("0.00")
    net = Decimal("0.00")
    revenue_misstate = Decimal("0.00")
    cogs_misstate = Decimal("0.00")
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        kind = row["kind"]
        status = row["status"]
        amount = _num(row["amount"])
        misstatement = _num(row["misstatement"])
        if kind not in ("revenue", "cogs") or amount is None or misstatement is None or amount <= 0:
            errors.append(f"FIX: rows[{index}] needs a revenue or cogs kind and a positive amount.")
            continue
        errors += _check_iso_field(row, "event_date", index)
        errors += _check_iso_field(row, "recognition_date", index)
        errors += _check_iso_field(row, "gl_date", index)
        if row["correct_period"] not in ("current", "next") or row["gl_period"] not in ("current", "next"):
            errors.append(f"FIX: rows[{index}] periods must be current or next.")
        if row["fob"] not in ("", "origin", "destination"):
            errors.append(f"FIX: rows[{index}] fob must be origin, destination, or empty.")
        if kind == "revenue":
            revenue_count += 1
        else:
            cogs_count += 1
        if status == "ok":
            expected = Decimal("0.00")
        elif status == "overstated":
            expected = amount
        elif status == "understated":
            expected = -amount
        else:
            errors.append(f"FIX: rows[{index}] status must be ok, overstated, or understated.")
            continue
        if not _tie(misstatement, expected):
            errors.append(f"FIX: rows[{index}] misstatement sign and amount must match its status.")
        if status != "ok" and row["correct_period"] == row["gl_period"]:
            errors.append(f"FIX: rows[{index}] a cutoff error needs different correct and GL periods.")
        if status == "ok" and row["correct_period"] != row["gl_period"]:
            errors.append(f"FIX: rows[{index}] an ok row needs matching correct and GL periods.")
        if misstatement > 0:
            over += misstatement
        elif misstatement < 0:
            under += -misstatement
        if misstatement != 0:
            error_count += 1
        net += misstatement
        if kind == "revenue":
            revenue_misstate += misstatement
        else:
            cogs_misstate += misstatement
    if errors:
        return errors
    errors += _check_count(totals.get("record_count"), len(rows), "totals record_count must equal the row count.")
    errors += _check_count(totals.get("revenue_count"), revenue_count, "totals revenue_count must equal the revenue rows.")
    errors += _check_count(totals.get("cogs_count"), cogs_count, "totals cogs_count must equal the cogs rows.")
    errors += _check_count(totals.get("error_count"), error_count, "totals error_count must equal the non-zero misstatements.")
    errors += _check_equal(_total_num(totals, "overstatement_total"), over, "totals overstatement_total must equal the positive misstatements.")
    errors += _check_equal(_total_num(totals, "understatement_total"), under, "totals understatement_total must equal the absolute negative misstatements.")
    errors += _check_equal(_total_num(totals, "net_misstatement"), net, "totals net_misstatement must equal the signed misstatements.")
    errors += _check_equal(_total_num(totals, "revenue_misstatement"), revenue_misstate, "totals revenue_misstatement must equal the revenue misstatements.")
    errors += _check_equal(_total_num(totals, "cogs_misstatement"), cogs_misstate, "totals cogs_misstatement must equal the cogs misstatements.")
    errors += _check_equal(_total_num(proof, "net_tie"), Decimal("1.00"), "proof net_tie must be 1.00 when revenue and cogs misstatements tie to net.")
    errors += _check_equal(_total_num(proof, "over_under_tie"), Decimal("1.00"), "proof over_under_tie must be 1.00 when over minus under equals net.")
    errors += _check_equal(_total_num(proof, "error_count_tie"), Decimal(error_count), "proof error_count_tie must equal the error count.")
    errors += _check_equal(_total_num(proof, "kind_count_tie"), Decimal("1.00"), "proof kind_count_tie must be 1.00 when the kind counts equal the row count.")
    return errors


def _runtime_htm_bond_eim(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"period", "coupon_date", "begin_carrying", "interest_income", "coupon", "amortization", "end_carrying"}
    total_keys = {"period_count", "par", "purchase_price", "premium_discount", "coupon_total", "interest_total", "amortization_total", "final_carrying", "final_gap"}
    proof_keys = {"par_tie", "amortization_tie", "interest_tie", "schedule_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    coupon_total = Decimal("0.00")
    interest_total = Decimal("0.00")
    amort_total = Decimal("0.00")
    previous_end: Decimal | None = None
    previous_date: datetime.date | None = None
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        if _int_value(row["period"]) != index + 1:
            errors.append(f"FIX: rows[{index}] period must run in order from 1.")
        coupon_date = _json_date(row["coupon_date"])
        if coupon_date is None:
            errors.append(f"FIX: rows[{index}].coupon_date must be an ISO date.")
        elif previous_date is not None and coupon_date <= previous_date:
            errors.append(f"FIX: rows[{index}] coupon dates must increase.")
        previous_date = coupon_date
        begin = _num(row["begin_carrying"])
        interest = _num(row["interest_income"])
        coupon = _num(row["coupon"])
        amort = _num(row["amortization"])
        end = _num(row["end_carrying"])
        if None in (begin, interest, coupon, amort, end):
            errors.append(f"FIX: rows[{index}] bond values must be cent amounts.")
            continue
        if previous_end is not None and not _tie(begin, previous_end):
            errors.append(f"FIX: rows[{index}] beginning carrying value must equal the prior ending value.")
        errors += _check_equal(amort, interest - coupon, f"rows[{index}] amortization must equal interest income minus coupon.")
        errors += _check_equal(begin - amort, end, f"rows[{index}] ending carrying value must equal beginning minus amortization.")
        coupon_total += coupon
        interest_total += interest
        amort_total += amort
        previous_end = end
    if errors:
        return errors
    par = _total_num(totals, "par")
    price = _total_num(totals, "purchase_price")
    final = _total_num(totals, "final_carrying")
    if None in (par, price, final) or par <= 0 or price <= 0:
        return errors + ["FIX: totals must carry positive par and purchase prices."]
    errors += _check_count(totals.get("period_count"), len(rows), "totals period_count must equal the row count.")
    errors += _check_equal(_total_num(totals, "premium_discount"), price - par, "totals premium_discount must equal purchase price minus par.")
    errors += _check_equal(_total_num(totals, "coupon_total"), coupon_total, "totals coupon_total must equal the coupon rows.")
    errors += _check_equal(_total_num(totals, "interest_total"), interest_total, "totals interest_total must equal the interest rows.")
    errors += _check_equal(_total_num(totals, "amortization_total"), amort_total, "totals amortization_total must equal the amortization rows.")
    errors += _check_equal(final, par, "totals final_carrying must equal par.")
    errors += _check_equal(_total_num(totals, "final_gap"), final - par, "totals final_gap must equal final carrying minus par.")
    errors += _check_equal(_total_num(proof, "par_tie"), Decimal("1.00"), "proof par_tie must be 1.00 at par maturity.")
    errors += _check_equal(_total_num(proof, "amortization_tie"), Decimal("1.00"), "proof amortization_tie must be 1.00 when amortization totals to premium or discount.")
    errors += _check_equal(_total_num(proof, "interest_tie"), Decimal("1.00"), "proof interest_tie must be 1.00 when interest equals coupons plus amortization.")
    errors += _check_equal(_total_num(proof, "schedule_tie"), Decimal("1.00"), "proof schedule_tie must be 1.00 when the final carrying value is par.")
    return errors


def _runtime_afs_oci(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"security_id", "status", "ac_begin", "ac_end", "fv_begin", "fv_end", "unrealized_before", "unrealized_after", "oci_delta", "tax_effect", "net_aoci", "realized_gain", "reclass_to_income", "interest_income"}
    total_keys = {"security_count", "tax_rate", "oci_delta_total", "tax_effect_total", "net_aoci_total", "realized_gain_total", "reclass_total", "interest_income_total", "aoci_begin_total", "aoci_end_total"}
    proof_keys = {"aoci_roll_tie", "net_aoci_tie", "realized_tie", "totals_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "security_id")
    tax_rate = _pct_value(totals.get("tax_rate"))
    if tax_rate is None:
        return errors + ["FIX: totals must carry a tax_rate between 0 and 100."]
    oci_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    net_total = Decimal("0.00")
    realized_total = Decimal("0.00")
    reclass_total = Decimal("0.00")
    interest_total = Decimal("0.00")
    aoci_begin = Decimal("0.00")
    aoci_end = Decimal("0.00")
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        ac_begin = _num(row["ac_begin"])
        ac_end = _num(row["ac_end"])
        fv_begin = _num(row["fv_begin"])
        fv_end = _num(row["fv_end"])
        before = _num(row["unrealized_before"])
        after = _num(row["unrealized_after"])
        oci = _num(row["oci_delta"])
        tax = _num(row["tax_effect"])
        net = _num(row["net_aoci"])
        realized = _num(row["realized_gain"])
        reclass = _num(row["reclass_to_income"])
        interest = _num(row["interest_income"])
        if None in (ac_begin, ac_end, fv_begin, fv_end, before, after, oci, tax, net, realized, reclass, interest):
            errors.append(f"FIX: rows[{index}] AFS values must be cent amounts.")
            continue
        status = row["status"]
        if status not in ("held", "sold"):
            errors.append(f"FIX: rows[{index}] status must be held or sold.")
        if not _tie(before, fv_begin - ac_begin):
            errors.append(f"FIX: rows[{index}] unrealized_before must equal beginning fair value minus amortized cost.")
        if status == "held" and not _tie(after, fv_end - ac_end):
            errors.append(f"FIX: rows[{index}] held unrealized_after must equal ending fair value minus amortized cost.")
        if status == "sold" and after != 0:
            errors.append(f"FIX: rows[{index}] sold unrealized_after must be zero.")
        if not _tie(oci, after - before):
            errors.append(f"FIX: rows[{index}] oci_delta must equal unrealized_after minus unrealized_before.")
        if not _tie(tax, oci * tax_rate / Decimal(100)):
            errors.append(f"FIX: rows[{index}] tax_effect must equal oci_delta times the tax rate.")
        if not _tie(net, oci - tax):
            errors.append(f"FIX: rows[{index}] net_aoci must equal oci_delta minus tax_effect.")
        if status == "held" and (realized != 0 or reclass != 0):
            errors.append(f"FIX: rows[{index}] held securities must not carry realized gain or reclassification.")
        if status == "sold" and not _tie(reclass, before):
            errors.append(f"FIX: rows[{index}] sold reclassification must equal the beginning unrealized amount.")
        oci_total += oci
        tax_total += tax
        net_total += net
        realized_total += realized
        reclass_total += reclass
        interest_total += interest
        aoci_begin += before
        aoci_end += after
    if errors:
        return errors
    errors += _check_count(totals.get("security_count"), len(rows), "totals security_count must equal the row count.")
    errors += _check_equal(_total_num(totals, "oci_delta_total"), oci_total, "totals oci_delta_total must equal the row OCI changes.")
    errors += _check_equal(_total_num(totals, "tax_effect_total"), tax_total, "totals tax_effect_total must equal the row tax effects.")
    errors += _check_equal(_total_num(totals, "net_aoci_total"), net_total, "totals net_aoci_total must equal the row net AOCI changes.")
    errors += _check_equal(_total_num(totals, "realized_gain_total"), realized_total, "totals realized_gain_total must equal the row realized gains.")
    errors += _check_equal(_total_num(totals, "reclass_total"), reclass_total, "totals reclass_total must equal the row reclassifications.")
    errors += _check_equal(_total_num(totals, "interest_income_total"), interest_total, "totals interest_income_total must equal the row interest income.")
    errors += _check_equal(_total_num(totals, "aoci_begin_total"), aoci_begin, "totals aoci_begin_total must equal the row beginning unrealized amounts.")
    errors += _check_equal(_total_num(totals, "aoci_end_total"), aoci_end, "totals aoci_end_total must equal the row ending unrealized amounts.")
    errors += _check_equal(_total_num(proof, "aoci_roll_tie"), Decimal("1.00"), "proof aoci_roll_tie must be 1.00 when ending AOCI equals beginning plus OCI.")
    errors += _check_equal(_total_num(proof, "net_aoci_tie"), Decimal("1.00"), "proof net_aoci_tie must be 1.00 when net AOCI equals OCI minus tax.")
    errors += _check_equal(_total_num(proof, "realized_tie"), Decimal("1.00"), "proof realized_tie must be 1.00 when realized gains tie.")
    errors += _check_equal(_total_num(proof, "totals_tie"), Decimal("1.00"), "proof totals_tie must be 1.00 when interest income ties.")
    return errors


def _runtime_asc321_equity(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"lot_id", "ticker", "acquired", "shares", "cost_total", "shares_sold", "proceeds", "cost_sold", "realized_gain", "shares_remaining", "cost_remaining", "quote", "market_value", "unrealized"}
    total_keys = {"lot_count", "shares_held_end", "cost_remaining_total", "market_value_total", "unrealized_total", "proceeds_total", "cost_sold_total", "realized_gain_total", "shares_sold_total"}
    proof_keys = {"realized_tie", "unrealized_tie", "cost_roll_tie", "share_roll_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    errors += _check_sorted(rows, "lot_id")
    shares_held = 0
    shares_sold = 0
    cost_remaining_total = Decimal("0.00")
    market_total = Decimal("0.00")
    unrealized_total = Decimal("0.00")
    proceeds_total = Decimal("0.00")
    cost_sold_total = Decimal("0.00")
    realized_total = Decimal("0.00")
    cost_total_total = Decimal("0.00")
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        shares = _int_value(row["shares"])
        sold = _int_value(row["shares_sold"])
        remaining = _int_value(row["shares_remaining"])
        cost_total = _num(row["cost_total"])
        proceeds = _num(row["proceeds"])
        cost_sold = _num(row["cost_sold"])
        realized = _num(row["realized_gain"])
        cost_remaining = _num(row["cost_remaining"])
        quote = _num(row["quote"])
        market = _num(row["market_value"])
        unrealized = _num(row["unrealized"])
        if None in (shares, sold, remaining, cost_total, proceeds, cost_sold, realized, cost_remaining, quote, market, unrealized):
            errors.append(f"FIX: rows[{index}] equity lot values must be whole shares and cent amounts.")
            continue
        if shares <= 0 or sold < 0 or remaining < 0 or shares != sold + remaining:
            errors.append(f"FIX: rows[{index}] shares must equal shares_sold plus shares_remaining.")
        if not _tie(cost_total, cost_sold + cost_remaining):
            errors.append(f"FIX: rows[{index}] cost_total must equal cost_sold plus cost_remaining.")
        if not _tie(realized, proceeds - cost_sold):
            errors.append(f"FIX: rows[{index}] realized_gain must equal proceeds minus cost_sold.")
        if not _tie(market, quote * remaining):
            errors.append(f"FIX: rows[{index}] market_value must equal the quote times remaining shares.")
        if not _tie(unrealized, market - cost_remaining):
            errors.append(f"FIX: rows[{index}] unrealized must equal market value minus remaining cost.")
        shares_held += remaining
        shares_sold += sold
        cost_remaining_total += cost_remaining
        market_total += market
        unrealized_total += unrealized
        proceeds_total += proceeds
        cost_sold_total += cost_sold
        realized_total += realized
        cost_total_total += cost_total
    if errors:
        return errors
    errors += _check_count(totals.get("lot_count"), len(rows), "totals lot_count must equal the row count.")
    errors += _check_count(totals.get("shares_held_end"), shares_held, "totals shares_held_end must equal the remaining lot shares.")
    errors += _check_count(totals.get("shares_sold_total"), shares_sold, "totals shares_sold_total must equal the sold lot shares.")
    errors += _check_equal(_total_num(totals, "cost_remaining_total"), cost_remaining_total, "totals cost_remaining_total must equal the remaining lot cost.")
    errors += _check_equal(_total_num(totals, "market_value_total"), market_total, "totals market_value_total must equal the lot market values.")
    errors += _check_equal(_total_num(totals, "unrealized_total"), unrealized_total, "totals unrealized_total must equal the lot unrealized amounts.")
    errors += _check_equal(_total_num(totals, "proceeds_total"), proceeds_total, "totals proceeds_total must equal the lot proceeds.")
    errors += _check_equal(_total_num(totals, "cost_sold_total"), cost_sold_total, "totals cost_sold_total must equal the sold lot cost.")
    errors += _check_equal(_total_num(totals, "realized_gain_total"), realized_total, "totals realized_gain_total must equal the lot realized gains.")
    errors += _check_equal(_total_num(proof, "realized_tie"), Decimal("1.00") if _tie(realized_total, proceeds_total - cost_sold_total) else Decimal("0.00"), "proof realized_tie must match proceeds minus cost sold.")
    errors += _check_equal(_total_num(proof, "unrealized_tie"), Decimal("1.00") if _tie(unrealized_total, market_total - cost_remaining_total) else Decimal("0.00"), "proof unrealized_tie must match market minus remaining cost.")
    errors += _check_equal(_total_num(proof, "cost_roll_tie"), Decimal("1.00") if _tie(cost_sold_total + cost_remaining_total, cost_total_total) else Decimal("0.00"), "proof cost_roll_tie must match the lot cost roll.")
    errors += _check_equal(_total_num(proof, "share_roll_tie"), Decimal("1.00") if shares_sold + shares_held == sum((_int_value(row["shares"]) or 0 for row in rows)) else Decimal("0.00"), "proof share_roll_tie must match the lot share roll.")
    return errors


def _runtime_ir_swap(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"period", "date", "sofr_rate", "net_settlement", "interest_expense_effect", "begin_fv", "end_fv", "fv_change", "oci_clean"}
    total_keys = {"period_count", "notional", "fixed_rate", "periods_per_year", "net_settlement_total", "interest_expense_total", "oci_total", "fv_change_total", "fv_end", "begin_fv"}
    proof_keys = {"oci_bridge_tie", "fv_change_tie", "interest_tie", "settlement_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    notional = _total_num(totals, "notional")
    fixed_rate = _pct_value(totals.get("fixed_rate"))
    ppy = _total_int(totals, "periods_per_year")
    if notional is None or fixed_rate is None or ppy is None or ppy <= 0:
        return errors + ["FIX: totals must carry the notional, fixed rate, and periods per year."]
    net_total = Decimal("0.00")
    oci_total = Decimal("0.00")
    fv_total = Decimal("0.00")
    previous_fv: Decimal | None = None
    previous_date: datetime.date | None = None
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        if _int_value(row["period"]) != index + 1:
            errors.append(f"FIX: rows[{index}] period must run in order from 1.")
        date = _json_date(row["date"])
        if date is None:
            errors.append(f"FIX: rows[{index}].date must be an ISO date.")
        elif previous_date is not None and date <= previous_date:
            errors.append(f"FIX: rows[{index}] dates must increase.")
        previous_date = date
        sofr = _pct_value(row["sofr_rate"])
        settlement = _num(row["net_settlement"])
        expense = _num(row["interest_expense_effect"])
        begin = _num(row["begin_fv"])
        end = _num(row["end_fv"])
        change = _num(row["fv_change"])
        oci = _num(row["oci_clean"])
        if None in (sofr, settlement, expense, begin, end, change, oci):
            errors.append(f"FIX: rows[{index}] swap values must be rates and cent amounts.")
            continue
        expected_settlement = (notional * (sofr - fixed_rate) / Decimal(100) / Decimal(ppy)).quantize(CENT, rounding=ROUND_HALF_UP)
        if not _tie(settlement, expected_settlement):
            errors.append(f"FIX: rows[{index}] net_settlement must equal notional times the rate difference over periods.")
        if not _tie(expense, -settlement):
            errors.append(f"FIX: rows[{index}] interest_expense_effect must be the negative settlement.")
        if previous_fv is not None and not _tie(begin, previous_fv):
            errors.append(f"FIX: rows[{index}] begin_fv must equal the prior end_fv.")
        if not _tie(change, end - begin):
            errors.append(f"FIX: rows[{index}] fv_change must equal end_fv minus begin_fv.")
        if not _tie(oci, change - settlement):
            errors.append(f"FIX: rows[{index}] oci_clean must equal fv_change minus net settlement.")
        net_total += settlement
        oci_total += oci
        fv_total += change
        previous_fv = end
    if errors:
        return errors
    begin_fv = _total_num(totals, "begin_fv")
    fv_end = _total_num(totals, "fv_end")
    if begin_fv is None or fv_end is None:
        return errors + ["FIX: totals must carry beginning and ending swap fair values."]
    errors += _check_count(totals.get("period_count"), len(rows), "totals period_count must equal the row count.")
    errors += _check_equal(_total_num(totals, "net_settlement_total"), net_total, "totals net_settlement_total must equal the settlement rows.")
    errors += _check_equal(_total_num(totals, "interest_expense_total"), -net_total, "totals interest_expense_total must equal the negative settlements.")
    errors += _check_equal(_total_num(totals, "oci_total"), oci_total, "totals oci_total must equal the clean OCI rows.")
    errors += _check_equal(_total_num(totals, "fv_change_total"), fv_total, "totals fv_change_total must equal the fair-value changes.")
    errors += _check_equal(fv_total, fv_end - begin_fv, "totals fv_change_total must equal ending fair value minus beginning fair value.")
    errors += _check_equal(_total_num(proof, "oci_bridge_tie"), Decimal("1.00"), "proof oci_bridge_tie must be 1.00 when clean OCI equals fair-value change minus settlement.")
    errors += _check_equal(_total_num(proof, "fv_change_tie"), Decimal("1.00"), "proof fv_change_tie must be 1.00 when the fair-value change totals tie.")
    errors += _check_equal(_total_num(proof, "interest_tie"), Decimal("1.00"), "proof interest_tie must be 1.00 when interest expense is the negative settlement.")
    errors += _check_equal(_total_num(proof, "settlement_tie"), Decimal("1.00"), "proof settlement_tie must be 1.00 when the settlement rows tie.")
    return errors


def _runtime_fx_forward(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"period", "date", "spot_rate", "forward_rate", "remaining_points", "points_amort", "spot_change", "oci_delta", "contract_fv_change"}
    total_keys = {"period_count", "notional", "contract_rate", "inception_spot", "total_points", "amortization_total", "oci_total", "spot_change_total", "contract_fv_change_total", "remaining_end"}
    proof_keys = {"amortization_tie", "remaining_tie", "oci_tie", "contract_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    notional = _total_num(totals, "notional")
    contract_rate = _pct_value(totals.get("contract_rate"))
    inception_spot = _pct_value(totals.get("inception_spot"))
    total_points = _total_num(totals, "total_points")
    if notional is None or contract_rate is None or inception_spot is None or total_points is None:
        return errors + ["FIX: totals must carry notional, contract rate, inception spot, and total points."]
    if not _tie(total_points, notional * (contract_rate - inception_spot)):
        errors.append("FIX: totals total_points must equal notional times contract rate minus inception spot.")
    previous_spot = inception_spot
    previous_forward = contract_rate
    previous_remaining = total_points
    amort_total = Decimal("0.00")
    oci_total = Decimal("0.00")
    spot_total = Decimal("0.00")
    contract_total = Decimal("0.00")
    previous_date: datetime.date | None = None
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        if _int_value(row["period"]) != index + 1:
            errors.append(f"FIX: rows[{index}] period must run in order from 1.")
        date = _json_date(row["date"])
        if date is None:
            errors.append(f"FIX: rows[{index}].date must be an ISO date.")
        elif previous_date is not None and date <= previous_date:
            errors.append(f"FIX: rows[{index}] dates must increase.")
        previous_date = date
        spot = _pct_value(row["spot_rate"])
        forward = _pct_value(row["forward_rate"])
        remaining = _num(row["remaining_points"])
        amort = _num(row["points_amort"])
        spot_change = _num(row["spot_change"])
        oci = _num(row["oci_delta"])
        contract = _num(row["contract_fv_change"])
        if None in (spot, forward, remaining, amort, spot_change, oci, contract):
            errors.append(f"FIX: rows[{index}] forward values must be rates and cent amounts.")
            continue
        if index == 0 and forward != contract_rate:
            errors.append("FIX: the first forward rate must equal the contract rate at inception.")
        expected_spot = (notional * (spot - previous_spot)).quantize(CENT, rounding=ROUND_HALF_UP)
        if not _tie(spot_change, expected_spot):
            errors.append(f"FIX: rows[{index}] spot_change must equal notional times the spot-rate change.")
        curve_change = (notional * (forward - previous_forward)).quantize(CENT, rounding=ROUND_HALF_UP)
        if index == len(rows) - 1:
            expected_amort = previous_remaining
            expected_remaining = Decimal("0.00")
            expected_contract = (spot_change - expected_amort).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            expected_amort = (spot_change - curve_change).quantize(CENT, rounding=ROUND_HALF_UP)
            expected_remaining = (previous_remaining - expected_amort).quantize(CENT, rounding=ROUND_HALF_UP)
            expected_contract = curve_change
        if not _tie(amort, expected_amort):
            errors.append(f"FIX: rows[{index}] points_amort must equal the spot change minus the forward-curve change.")
        if not _tie(remaining, expected_remaining):
            errors.append(f"FIX: rows[{index}] remaining_points must equal the prior remaining points minus amortization.")
        if not _tie(oci, spot_change):
            errors.append(f"FIX: rows[{index}] oci_delta must equal the clean spot change.")
        if not _tie(contract, expected_contract):
            errors.append(f"FIX: rows[{index}] contract_fv_change must equal the forward-curve change or the final true-up.")
        amort_total += amort
        oci_total += oci
        spot_total += spot_change
        contract_total += contract
        previous_spot = spot
        previous_forward = forward
        previous_remaining = remaining
    if errors:
        return errors
    errors += _check_count(totals.get("period_count"), len(rows), "totals period_count must equal the row count.")
    errors += _check_equal(_total_num(totals, "amortization_total"), amort_total, "totals amortization_total must equal the points amortization rows.")
    errors += _check_equal(_total_num(totals, "oci_total"), oci_total, "totals oci_total must equal the OCI rows.")
    errors += _check_equal(_total_num(totals, "spot_change_total"), spot_total, "totals spot_change_total must equal the spot-change rows.")
    errors += _check_equal(_total_num(totals, "contract_fv_change_total"), contract_total, "totals contract_fv_change_total must equal the contract-change rows.")
    errors += _check_equal(_total_num(totals, "remaining_end"), previous_remaining, "totals remaining_end must equal the last remaining points.")
    errors += _check_equal(_total_num(proof, "amortization_tie"), Decimal("1.00") if _tie(amort_total, total_points) else Decimal("0.00"), "proof amortization_tie must match total points.")
    errors += _check_equal(_total_num(proof, "remaining_tie"), Decimal("1.00") if previous_remaining == 0 else Decimal("0.00"), "proof remaining_tie must be 1.00 at maturity.")
    errors += _check_equal(_total_num(proof, "oci_tie"), Decimal("1.00") if _tie(oci_total, spot_total) else Decimal("0.00"), "proof oci_tie must match the spot changes.")
    errors += _check_equal(_total_num(proof, "contract_tie"), Decimal("1.00") if _tie(contract_total, oci_total - amort_total) else Decimal("0.00"), "proof contract_tie must match clean OCI minus amortization.")
    return errors


def _runtime_pik_preferred(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    row_keys = {"quarter", "begin_carrying", "quarterly_rate", "pik_dividend", "end_carrying", "cumulative_dividends", "liquidation_preference"}
    total_keys = {"quarter_count", "par_value", "quarterly_rate", "pik_dividend_total", "ending_carrying", "ending_liquidation_preference", "net_income", "preferred_claim", "income_to_common", "shares_outstanding", "eps", "eps_gap"}
    proof_keys = {"ending_tie", "income_tie", "eps_gap", "eps_tie"}
    errors = _total_keys(totals, total_keys) + _proof_keys(proof, proof_keys)
    par = _total_num(totals, "par_value")
    rate = _pct_value(totals.get("quarterly_rate"))
    shares = _total_int(totals, "shares_outstanding")
    if par is None or rate is None or shares is None or par <= 0 or shares <= 0:
        return errors + ["FIX: totals must carry positive par, rate, and shares outstanding."]
    carrying = par
    cumulative = Decimal("0.00")
    dividend_total = Decimal("0.00")
    for index, row in enumerate(rows):
        errors += _row_keys(row, row_keys, index)
        if errors:
            return errors
        if _int_value(row["quarter"]) != index + 1:
            errors.append(f"FIX: rows[{index}] quarter must run in order from 1.")
        beginning = _num(row["begin_carrying"])
        row_rate = _pct_value(row["quarterly_rate"])
        dividend = _num(row["pik_dividend"])
        ending = _num(row["end_carrying"])
        row_cumulative = _num(row["cumulative_dividends"])
        preference = _num(row["liquidation_preference"])
        if None in (beginning, row_rate, dividend, ending, row_cumulative, preference):
            errors.append(f"FIX: rows[{index}] PIK values must be rates and cent amounts.")
            continue
        if row_rate != rate:
            errors.append(f"FIX: rows[{index}] quarterly_rate must match the rate total.")
        if not _tie(beginning, carrying):
            errors.append(f"FIX: rows[{index}] begin_carrying must equal the prior ending carrying value.")
        if not _tie(dividend, beginning * rate / Decimal(400)):
            errors.append(f"FIX: rows[{index}] pik_dividend must equal carrying times the quarterly rate.")
        if not _tie(ending, beginning + dividend):
            errors.append(f"FIX: rows[{index}] end_carrying must equal beginning plus the PIK dividend.")
        cumulative = (cumulative + dividend).quantize(CENT, rounding=ROUND_HALF_UP)
        if not _tie(row_cumulative, cumulative):
            errors.append(f"FIX: rows[{index}] cumulative_dividends must compound the PIK dividends.")
        if not _tie(preference, par + cumulative):
            errors.append(f"FIX: rows[{index}] liquidation_preference must equal par plus cumulative dividends.")
        carrying = ending
        dividend_total += dividend
    if errors:
        return errors
    net_income = _total_num(totals, "net_income")
    income_to_common = _total_num(totals, "income_to_common")
    eps = _raw_num(totals.get("eps"))
    if net_income is None or income_to_common is None or eps is None:
        return errors + ["FIX: totals must carry net income, income to common, and EPS."]
    errors += _check_count(totals.get("quarter_count"), len(rows), "totals quarter_count must equal the row count.")
    errors += _check_equal(_total_num(totals, "pik_dividend_total"), dividend_total, "totals pik_dividend_total must equal the quarterly PIK dividends.")
    errors += _check_equal(_total_num(totals, "preferred_claim"), dividend_total, "totals preferred_claim must equal the PIK dividend total.")
    errors += _check_equal(_total_num(totals, "ending_carrying"), carrying, "totals ending_carrying must equal the last carrying value.")
    errors += _check_equal(_total_num(totals, "ending_liquidation_preference"), par + dividend_total, "totals ending_liquidation_preference must equal par plus dividends.")
    errors += _check_equal(income_to_common, net_income - dividend_total, "totals income_to_common must equal net income minus the preferred claim.")
    expected_eps = (income_to_common / Decimal(shares)).quantize(EPS_UNIT, rounding=ROUND_HALF_UP)
    if eps.quantize(EPS_UNIT, rounding=ROUND_HALF_UP) != expected_eps:
        errors.append("FIX: totals eps must equal income to common divided by shares outstanding.")
    errors += _check_equal(_total_num(proof, "ending_tie"), Decimal("1.00"), "proof ending_tie must be 1.00 when carrying equals par plus dividends.")
    errors += _check_equal(_total_num(proof, "income_tie"), Decimal("1.00"), "proof income_tie must be 1.00 when income to common deducts the preferred claim.")
    errors += _check_equal(_raw_num(proof.get("eps_gap")), income_to_common - expected_eps * shares, "proof eps_gap must equal income to common minus EPS times shares.")
    errors += _check_equal(_total_num(proof, "eps_tie"), Decimal("1.00"), "proof eps_tie must be 1.00 when EPS times shares reconciles.")
    return errors


VALIDATORS = {
    "fin-gl-cash-to-accrual-bridge": _runtime_cash_to_accrual,
    "fin-gl-accrual-to-cash-schedc": _runtime_accrual_to_cash,
    "fin-gl-nonprofit-net-asset-roll": _runtime_nonprofit_net_asset_roll,
    "fin-gl-nonprofit-func-exp-mat": _runtime_nonprofit_func_exp_mat,
    "fin-gl-fund-accounting-selfbal": _runtime_fund_accounting_selfbal,
    "fin-gl-us-gaap-xbrl-calc-check": _runtime_xbrl_calc,
    "fin-gl-quickbooks-iif-export": _runtime_quickbooks_iif,
    "fin-gl-audit-mus-sample-select": _runtime_mus_sample,
    "fin-gl-yearend-cutoff-bol-test": _runtime_cutoff,
    "fin-gl-htm-bond-eim-amort-je": _runtime_htm_bond_eim,
    "fin-gl-afs-debt-oci-mtm-je": _runtime_afs_oci,
    "fin-gl-equity-sec-asc321-mtm": _runtime_asc321_equity,
    "fin-gl-ir-swap-cashflow-hedge": _runtime_ir_swap,
    "fin-gl-fx-forward-points-hedge": _runtime_fx_forward,
    "fin-gl-pik-preferred-div-accrete": _runtime_pik_preferred,
}


def check_runtime(input_text: str, output: str) -> list[str]:
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: Output must be one JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object."]
    if set(data) != TOP_KEYS:
        return ["FIX: Output must have exactly task_id, as_of_date, entity, rows, totals, and proof."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return ["FIX: task_id must be one of the fifteen supported GL task ids."]
    if _json_date(data["as_of_date"]) is None:
        return ["FIX: as_of_date must be an ISO YYYY-MM-DD date."]
    if _text_value(data["entity"]) is None:
        return ["FIX: entity must be a non-empty string."]
    rows = data["rows"]
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        return ["FIX: rows must be a non-empty array of JSON objects."]
    totals = data["totals"]
    if not isinstance(totals, dict):
        return ["FIX: totals must be one JSON object."]
    proof = data["proof"]
    if not isinstance(proof, dict) or not proof or not all(_num(value) is not None for value in proof.values()):
        return ["FIX: proof must be a non-empty object of numeric tie-out values."]
    return VALIDATORS[task_id](rows, totals, proof)  # type: ignore[arg-type]


def _same(left: object, right: object) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        left_amount = _raw_num(left)
        right_amount = _raw_num(right)
        return left_amount is not None and right_amount is not None and left_amount == right_amount
    if isinstance(left, dict) and isinstance(right, dict):
        return set(left) == set(right) and all(_same(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_same(a, b) for a, b in zip(left, right))
    return left == right


def _grade_common(case: dict[str, object], data: dict[str, object], expected: dict[str, object], task_id: str) -> list[str]:
    if data.get("task_id") != task_id:
        return ["FIX: The output task_id must match the case task_id."]
    if not _same(data, expected):
        return ["FIX: The output must match every expected field, row, total, and proof line."]
    if not _same(expected, case.get("expected")):
        return ["FIX: The case expected value must match the deterministic solver."]
    return []


def _grade_cash_to_accrual(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-cash-to-accrual-bridge")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    revenue = sum((_num(row["adjustment"]) or Decimal("0.00") for row in rows if row["kind"] == "revenue"), Decimal("0.00"))
    expense = sum((_num(row["adjustment"]) or Decimal("0.00") for row in rows if row["kind"] == "expense"), Decimal("0.00"))
    errors += _check_equal(_num(totals["revenue_adjustment"]), revenue, "The revenue adjustment total must equal the revenue rows.")
    errors += _check_equal(_num(totals["expense_adjustment"]), expense, "The expense adjustment total must equal the expense rows.")
    errors += _check_equal(_num(totals["net_income"]), _num(totals["accrual_revenue"]) - _num(totals["accrual_expenses"]) if _num(totals["accrual_revenue"]) is not None and _num(totals["accrual_expenses"]) is not None else None, "Accrual net income must tie to revenue minus expenses.")
    errors += _check_equal(_num(totals["cash_net_income"]) + revenue + expense, _num(totals["net_income"]), "The cash-to-accrual bridge must tie to net income.")
    return errors


def _grade_accrual_to_cash(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-accrual-to-cash-schedc")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    noncash = sum((_num(row["adjustment"]) or Decimal("0.00") for row in rows if row["row_type"] == "noncash"), Decimal("0.00"))
    wc = sum((_num(row["adjustment"]) or Decimal("0.00") for row in rows if row["row_type"] == "wc"), Decimal("0.00"))
    errors += _check_equal(_num(totals["noncash_total"]), noncash, "The noncash total must equal the noncash rows.")
    errors += _check_equal(_num(totals["wc_adjustment_total"]), wc, "The working-capital adjustment must equal the working-capital rows.")
    errors += _check_equal(_num(totals["accrual_net_income"]) + noncash + wc, _num(totals["cash_basis_net_income"]), "Accrual net income plus adjustments must equal cash-basis net income.")
    errors += _check_equal(_num(totals["cash_basis_net_income"]), _num(totals["taxable_income"]), "Cash-basis net income must equal taxable income.")
    return errors


def _grade_nonprofit_net_asset_roll(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-nonprofit-net-asset-roll")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    releases = sum((_num(row["amount"]) or Decimal("0.00") for row in rows if row["event_type"] == "release"), Decimal("0.00"))
    with_effects = sum((_num(row["with_effect"]) or Decimal("0.00") for row in rows if row["event_type"] == "release"), Decimal("0.00"))
    without_effects = sum((_num(row["without_effect"]) or Decimal("0.00") for row in rows if row["event_type"] == "release"), Decimal("0.00"))
    errors += _check_equal(_num(totals["releases_total"]), releases, "The release total must equal the release rows.")
    errors += _check_equal(with_effects, -releases, "Releases must reduce restricted net assets by their amount.")
    errors += _check_equal(without_effects, releases, "Releases must increase unrestricted net assets by their amount.")
    errors += _check_equal(_num(totals["total_end"]), _num(totals["with_end"]) + _num(totals["without_end"]), "Ending net assets must equal both ending columns.")
    return errors


def _grade_nonprofit_func_exp_mat(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-nonprofit-func-exp-mat")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    program = sum((_num(row["program"]) or Decimal("0.00") for row in rows), Decimal("0.00"))
    management = sum((_num(row["management"]) or Decimal("0.00") for row in rows), Decimal("0.00"))
    fundraising = sum((_num(row["fundraising"]) or Decimal("0.00") for row in rows), Decimal("0.00"))
    natural = sum((_num(row["amount"]) or Decimal("0.00") for row in rows), Decimal("0.00"))
    errors += _check_equal(_num(totals["program_total"]), program, "The program total must equal the program column.")
    errors += _check_equal(_num(totals["management_total"]), management, "The management total must equal the management column.")
    errors += _check_equal(_num(totals["fundraising_total"]), fundraising, "The fundraising total must equal the fundraising column.")
    errors += _check_equal(_num(totals["grand_total"]), natural, "The grand total must equal the natural expense total.")
    errors += _check_equal(program + management + fundraising, natural, "The functional columns must tie to natural expenses.")
    return errors


def _grade_fund_accounting_selfbal(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-fund-accounting-selfbal")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    for index, row in enumerate(rows):
        errors += _check_equal(_num(row["debit_total"]), _num(row["credit_total"]), f"The fund row {index} must balance debits and credits.")
        errors += _check_equal(_num(row["assets"]) + _num(row["due_from"]), _num(row["liabilities"]) + _num(row["due_to"]) + _num(row["fund_balance"]), f"The fund row {index} must satisfy A equals L plus FB.")
    errors += _check_equal(_num(totals["due_from_total"]), _num(totals["due_to_total"]), "Inter-fund due-from must equal due-to.")
    errors += _check_equal(_num(totals["equation_gap_total"]), Decimal("0.00"), "The aggregate fund equation gap must be zero.")
    return errors


def _grade_xbrl_calc(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-us-gaap-xbrl-calc-check")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    parents = [row for row in rows if row["status"] in ("tied", "mismatch")]
    errors += _check_count(totals["parent_count"], len(parents), "The parent count must equal the tied and mismatched rows.")
    errors += _check_equal(_num(totals["abs_diff_total"]), sum((abs(_num(row["diff"]) or Decimal("0.00")) for row in parents), Decimal("0.00")), "The absolute difference total must equal the parent differences.")
    errors += _check_equal(_num(totals["mismatch_count"]), Decimal(sum(1 for row in parents if row["status"] == "mismatch")), "The mismatch count must equal the mismatched parents.")
    errors += _check_equal(_num(totals["fact_count"]), Decimal(len(rows)), "The fact count must equal the row count.")
    return errors


def _grade_quickbooks_iif(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-quickbooks-iif-export")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    groups: dict[str, list[Decimal]] = {}
    for row in rows:
        if row["line_type"] in ("TRNS", "SPL"):
            groups.setdefault(str(row["txn_id"]), []).append(_num(row["amount"]) or Decimal("0.00"))
    errors += _check_count(totals["txn_count"], len(groups), "The transaction count must equal the TRNS groups.")
    for txn_id, amounts in groups.items():
        errors += _check_equal(sum(amounts, Decimal("0.00")), Decimal("0.00"), f"Transaction {txn_id} must sum to zero.")
    errors += _check_equal(_num(totals["amount_total"]), Decimal("0.00"), "All IIF line amounts must net to zero.")
    errors += _check_equal(_num(totals["iif_row_count"]), Decimal(len(rows)), "The IIF row count must equal the output rows.")
    return errors


def _grade_mus_sample(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-audit-mus-sample-select")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    selected = [row for row in rows if row["selected"] is True]
    top = [row for row in rows if row["top_stratum"] is True]
    errors += _check_count(totals["sample_count"], len(selected), "The sample count must equal the selected rows.")
    errors += _check_count(totals["top_stratum_count"], len(top), "The top-stratum count must equal the top-stratum rows.")
    errors += _check_equal(_num(totals["sample_total"]), sum((_num(row["book_value"]) or Decimal("0.00") for row in selected), Decimal("0.00")), "The sample total must equal the selected book values.")
    errors += _check_equal(_num(totals["population_total"]), _num(totals["top_stratum_total"]) + _num(totals["sampled_population_total"]), "The population must split into top stratum plus sampled.")
    return errors


def _grade_cutoff(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-yearend-cutoff-bol-test")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    errors_count = sum(1 for row in rows if (_num(row["misstatement"]) or Decimal("0.00")) != 0)
    errors += _check_count(totals["error_count"], errors_count, "The error count must equal the non-zero misstatements.")
    errors += _check_equal(_num(totals["net_misstatement"]), sum((_num(row["misstatement"]) or Decimal("0.00") for row in rows), Decimal("0.00")), "Net misstatement must equal the row misstatements.")
    errors += _check_equal(_num(totals["overstatement_total"]) - _num(totals["understatement_total"]), _num(totals["net_misstatement"]), "Overstatement minus understatement must equal net misstatement.")
    errors += _check_equal(_num(totals["revenue_misstatement"]) + _num(totals["cogs_misstatement"]), _num(totals["net_misstatement"]), "Revenue plus COGS misstatement must equal net misstatement.")
    return errors


def _grade_htm_bond_eim(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-htm-bond-eim-amort-je")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    errors += _check_count(totals["period_count"], len(rows), "The period count must equal the schedule rows.")
    errors += _check_equal(_num(totals["final_carrying"]), _num(totals["par"]), "The final carrying value must equal par.")
    errors += _check_equal(_num(totals["final_gap"]), Decimal("0.00"), "The final carrying gap must be zero.")
    errors += _check_equal(_num(totals["interest_total"]), _num(totals["coupon_total"]) + _num(totals["amortization_total"]), "Interest must equal coupons plus amortization.")
    errors += _check_equal(_num(totals["amortization_total"]), _num(totals["premium_discount"]), "Total amortization must equal the premium or discount.")
    return errors


def _grade_afs_oci(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-afs-debt-oci-mtm-je")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    errors += _check_equal(_num(totals["aoci_end_total"]), _num(totals["aoci_begin_total"]) + _num(totals["oci_delta_total"]), "Ending AOCI must equal beginning AOCI plus OCI.")
    errors += _check_equal(_num(totals["net_aoci_total"]), _num(totals["oci_delta_total"]) - _num(totals["tax_effect_total"]), "Net AOCI must equal OCI minus tax.")
    errors += _check_equal(_num(totals["oci_delta_total"]), sum((_num(row["oci_delta"]) or Decimal("0.00") for row in rows), Decimal("0.00")), "The OCI total must equal the row OCI changes.")
    errors += _check_equal(_num(totals["tax_effect_total"]), sum((_num(row["tax_effect"]) or Decimal("0.00") for row in rows), Decimal("0.00")), "The tax total must equal the row tax effects.")
    return errors


def _grade_asc321_equity(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-equity-sec-asc321-mtm")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    errors += _check_equal(_num(totals["realized_gain_total"]), _num(totals["proceeds_total"]) - _num(totals["cost_sold_total"]), "Realized gains must equal proceeds minus cost sold.")
    errors += _check_equal(_num(totals["unrealized_total"]), _num(totals["market_value_total"]) - _num(totals["cost_remaining_total"]), "Unrealized gains must equal market value minus remaining cost.")
    errors += _check_count(totals["shares_held_end"], sum((_int_value(row["shares_remaining"]) or 0 for row in rows)), "The ending shares must equal the remaining lot shares.")
    errors += _check_equal(_num(totals["cost_sold_total"]) + _num(totals["cost_remaining_total"]), sum((_num(row["cost_total"]) or Decimal("0.00") for row in rows), Decimal("0.00")), "Sold plus remaining cost must equal the lot cost total.")
    return errors


def _grade_ir_swap(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-ir-swap-cashflow-hedge")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    errors += _check_count(totals["period_count"], len(rows), "The period count must equal the reset rows.")
    errors += _check_equal(_num(totals["interest_expense_total"]), -_num(totals["net_settlement_total"]), "Interest expense must be the negative net settlement.")
    errors += _check_equal(_num(totals["oci_total"]), _num(totals["fv_change_total"]) - _num(totals["net_settlement_total"]), "Clean OCI must equal the fair-value change minus the settlement.")
    errors += _check_equal(_num(totals["fv_change_total"]), _num(totals["fv_end"]) - _num(totals["begin_fv"]), "The fair-value change must tie to beginning and ending fair value.")
    return errors


def _grade_fx_forward(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-fx-forward-points-hedge")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    errors += _check_count(totals["period_count"], len(rows), "The period count must equal the curve rows.")
    errors += _check_equal(_num(totals["amortization_total"]), _num(totals["total_points"]), "Forward-point amortization must equal total points.")
    errors += _check_equal(_num(totals["remaining_end"]), Decimal("0.00"), "Remaining forward points must be zero at maturity.")
    errors += _check_equal(_num(totals["contract_fv_change_total"]), _num(totals["oci_total"]) - _num(totals["amortization_total"]), "Contract change must equal OCI minus points amortization.")
    return errors


def _grade_pik_preferred(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-pik-preferred-div-accrete")
    if errors:
        return errors
    rows = data["rows"]
    totals = data["totals"]
    errors += _check_count(totals["quarter_count"], len(rows), "The quarter count must equal the PIK rows.")
    errors += _check_equal(_num(totals["ending_carrying"]), _num(totals["par_value"]) + _num(totals["pik_dividend_total"]), "Ending carrying value must equal par plus PIK dividends.")
    errors += _check_equal(_num(totals["income_to_common"]), _num(totals["net_income"]) - _num(totals["preferred_claim"]), "Income to common must deduct the preferred claim.")
    eps = _raw_num(totals["eps"])
    shares = _total_int(totals, "shares_outstanding")
    errors += _check_equal(eps, (_num(totals["income_to_common"]) / Decimal(shares)).quantize(EPS_UNIT, rounding=ROUND_HALF_UP) if eps is not None and shares else None, "EPS must equal income to common divided by shares.")
    return errors


GRADERS = {
    "fin-gl-cash-to-accrual-bridge": _grade_cash_to_accrual,
    "fin-gl-accrual-to-cash-schedc": _grade_accrual_to_cash,
    "fin-gl-nonprofit-net-asset-roll": _grade_nonprofit_net_asset_roll,
    "fin-gl-nonprofit-func-exp-mat": _grade_nonprofit_func_exp_mat,
    "fin-gl-fund-accounting-selfbal": _grade_fund_accounting_selfbal,
    "fin-gl-us-gaap-xbrl-calc-check": _grade_xbrl_calc,
    "fin-gl-quickbooks-iif-export": _grade_quickbooks_iif,
    "fin-gl-audit-mus-sample-select": _grade_mus_sample,
    "fin-gl-yearend-cutoff-bol-test": _grade_cutoff,
    "fin-gl-htm-bond-eim-amort-je": _grade_htm_bond_eim,
    "fin-gl-afs-debt-oci-mtm-je": _grade_afs_oci,
    "fin-gl-equity-sec-asc321-mtm": _grade_asc321_equity,
    "fin-gl-ir-swap-cashflow-hedge": _grade_ir_swap,
    "fin-gl-fx-forward-points-hedge": _grade_fx_forward,
    "fin-gl-pik-preferred-div-accrete": _grade_pik_preferred,
}


def check_grade(case: dict[str, object], output: str) -> list[str]:
    errors = check_runtime("", output)
    if errors:
        return errors
    task_id = case.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return ["FIX: The case task_id must be one of the fifteen supported GL task ids."]
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != task_id:
        return ["FIX: The case expected value must be one task result for the case task_id."]
    if not _same(expected, case.get("expected")):
        return ["FIX: The case expected value must match the deterministic solver."]
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: Output must be one JSON object."]
    return GRADERS[task_id](case, data, expected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: Could not read the case or output file.")
        return 1
    if not isinstance(case, dict):
        print("FIX: The case must be one JSON object.")
        return 1
    errors = check_runtime(str(case.get("input", "")), output) if args.phase == "runtime" else check_grade(case, output)
    if errors:
        print("\n".join(errors))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
