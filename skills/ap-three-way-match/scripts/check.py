#!/usr/bin/env python3
"""Deterministic two-layer checker for the accounting task-card skill.

Layer 1 (`runtime`) reads only the case brief and the rendered answer card. It
validates the two-key shape, proves the task ID, entity, date, record count, row
IDs, parameter echo and record echo against the brief verbatim, then applies one
task-specific domain tie-out per task. Diagnostics name the rule or the row,
never a computed answer.

Layer 2 (`grade`) runs Layer 1, then dispatches on task_id to twenty dedicated
task graders that type-check every row, reapply the tie-out, and compare the
whole answer with the case expected card.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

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
INT_KEYS = {
    "exceptions", "qty_variance_units", "price_variance_cents", "accepted_cents",
    "current_cents", "b30_cents", "b60_cents", "b90_cents", "b90p_cents", "total_cents",
    "posted_count", "dropped_pending", "transfer_pairs", "chk_cents", "sav_cents", "net_cents",
    "matched", "bank_only", "book_only", "adjusted_bank_cents", "adjusted_book_cents",
    "eligible", "total_1099_cents", "excluded_card_cents", "missing_w9",
    "total_balance_cents", "total_limit_cents", "over_alert", "days_to_due",
    "disposed_units", "basis_cents", "gain_cents", "short_gain_cents", "long_gain_cents", "remaining_units",
    "avalanche_months", "snowball_months", "avalanche_interest_cents", "snowball_interest_cents", "interest_saved_cents", "debts",
    "billed_cents", "recognized_cents", "deferred_cents", "monthly_cents", "months",
    "cumulative_cents", "nbv_cents", "remaining_cents", "assets",
    "entries", "debits_cents", "credits_cents", "coa_violations",
    "safe_harbor_pct", "required_cents", "installment_cents", "q4_cents", "paid_cents", "balance_due_cents",
    "classes", "opening_cents", "additions_cents", "disposals_cents", "depreciation_cents", "closing_cents",
    "lines", "base_total_cents", "fx_variance_cents", "currencies",
    "memos", "classified", "unmapped", "review",
    "invoices", "overdue", "max_days_late", "fee_cents", "balance_due_cents",
    "payment_cents", "payoff_months", "total_interest_cents", "total_paid_cents", "final_balance_cents",
    "wages_cents", "eit_cents", "lst_cents",
    "bill_lines", "eob_lines", "duplicates", "overcharge_cents", "patient_resp_cents",
    "liquid_cents", "investment_cents", "property_cents", "debt_cents", "total_assets_cents", "net_worth_cents",
}
ENUM_KEYS = {
    "verdict": {"HOLD", "RELEASE"},
    "tie": {"YES", "NO"},
    "balanced": {"YES", "NO"},
    "status": {"REVIEW", "CLEAN"},
}
DATE_KEYS = {"earliest_due"}
PCT_KEYS = {"util_pct"}

_LINE_RE = re.compile(r"^([a-z][a-z0-9_]*): (.+)$")
_LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,31})\s*[:=]\s*(.*)$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_INT_RE = re.compile(r"^-?\d+$")
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_PCT_RE = re.compile(r"^\d+\.\d{2}$")
_CODE_RE = re.compile(r"^\d{4}$")
_SKIP_LABELS = {"task", "task id", "taskid"}
_SHAPE_FIX = "FIX: output must be one JSON object with exactly the keys task_id and lines."
_LABEL_FIX = "FIX: the answer must hold the declared rows in order."
_CARD_FIX = "FIX: the case brief could not be parsed with the declared labels."


class CardError(ValueError):
    """A card or an answer row that cannot be parsed; the message is rule-only."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm_label(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.strip().lower()).strip()


def _clean_value(text: str, limit: int = 96) -> str:
    value = text.strip()
    if not value or len(value) > limit or not value.isascii() or any(ord(ch) < 32 for ch in value):
        _fail("FIX: every copied value must be one short printable line.")
    return value


def _valid_date(text: str) -> bool:
    try:
        datetime.date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except (ValueError, IndexError):
        return False
    return True


def _day(text: str) -> datetime.date:
    if not _DATE_RE.fullmatch(text) or not _valid_date(text):
        _fail("FIX: every date must use a real YYYY-MM-DD date.")
    return datetime.date(int(text[0:4]), int(text[5:7]), int(text[8:10]))


def _to_int(value: object) -> int:
    text = str(value).strip()
    if not _INT_RE.fullmatch(text):
        _fail("FIX: this field must be an integer.")
    return int(text)


def _cents(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _quant(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _fmt(value: Decimal, places: int) -> str:
    return format(_quant(value, places), "." + str(places) + "f")


# ---------------------------------------------------------------------------
# Layer 1 helpers: the case brief is parsed here again, independent of render.
# ---------------------------------------------------------------------------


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


def _parse_source(text: str) -> dict:
    stripped = (text or "").strip()
    if not stripped:
        _fail("FIX: the case brief is empty.")
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        _fail("FIX: the case brief is not valid JSON.")
    if not isinstance(data, dict) or set(data) != {"task_id", "lines"}:
        _fail("FIX: the case brief must have task_id and lines.")
    task = data["task_id"]
    if not isinstance(task, str) or task not in TASK_IDS:
        _fail("FIX: the case brief task_id is unknown.")
    lines = data["lines"]
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fail("FIX: the case brief lines must be strings.")
    sections: dict[str, str] = {}
    for raw in lines:
        entry = raw.strip()
        for bullet in ("- ", "* ", "+ "):
            if entry.startswith(bullet):
                entry = entry[len(bullet):].strip()
                break
        match = _LABEL_RE.match(entry)
        if match is None:
            continue
        label = _norm_label(match.group(1))
        if label in _SKIP_LABELS:
            continue
        value = match.group(2).strip()
        if not value:
            continue
        if label in sections:
            _fail("FIX: the case brief repeats a label.")
        sections[label] = value
    parts = _param_parts(sections.get("params", ""))
    keys = frozenset(sections) | frozenset("param:" + name for name in parts)
    if keys != TASK_SIGNATURES[task]:
        _fail(_CARD_FIX)
    if set(parts) != set(TASK_PARAMS[task]):
        _fail(_CARD_FIX)
    if "entity" not in sections or "date" not in sections or DATA_LABEL[task] not in sections:
        _fail(_CARD_FIX)
    entity = _clean_value(sections["entity"], 64)
    date = _clean_value(sections["date"], 32)
    if not _DATE_RE.fullmatch(date) or not _valid_date(date):
        _fail(_CARD_FIX)
    params: dict[str, object] = {}
    for name, value in parts.items():
        params[name] = int(value) if _INT_RE.fullmatch(value) else value
    records: list[tuple[str, ...]] = []
    for piece in sections[DATA_LABEL[task]].split(";"):
        chunk = piece.strip()
        if not chunk:
            continue
        fields = tuple(field.strip() for field in chunk.split("|"))
        if len(fields) != DATA_WIDTH[task] or any(not field for field in fields):
            _fail(_CARD_FIX)
        records.append(fields)
    if not records:
        _fail(_CARD_FIX)
    return {"task": task, "entity": entity, "date": date, "params": params, "records": records}


def _load_answer(text: str) -> tuple[str, list[tuple[str, str]]] | None:
    stripped = (text or "").strip()
    if not stripped or "```" in stripped:
        return None
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or set(data) != {"task_id", "lines"}:
        return None
    task = data.get("task_id")
    lines = data.get("lines")
    if not isinstance(task, str) or not isinstance(lines, list):
        return None
    if not all(isinstance(line, str) and line.isascii() for line in lines):
        return None
    rows: list[tuple[str, str]] = []
    for raw in lines:
        match = _LINE_RE.match(raw)
        if match is None:
            return None
        rows.append((match.group(1), match.group(2)))
    return task, rows


def _expected_shape(task: str) -> tuple[str, ...]:
    return COMMON_KEYS + RESULT_KEYS[task]


def _common_rows(ctx: dict) -> dict[str, str]:
    records = ctx["records"]
    params = ctx["params"]
    return {
        "entity": ctx["entity"],
        "date": ctx["date"],
        "record_count": str(len(records)),
        "rows": " ".join(row[0] for row in records),
        "params": ";".join(name + "=" + str(params[name]) for name in sorted(params)),
        "records": ";".join("|".join(row) for row in records),
    }


def _ground(ctx: dict, case_input: str, common: dict[str, str]) -> list[str]:
    errors: list[str] = []
    if common["entity"] != ctx["entity"] or common["entity"] not in case_input:
        errors.append("FIX: entity must copy the brief Entity line verbatim.")
    if common["date"] != ctx["date"] or common["date"] not in case_input:
        errors.append("FIX: date must copy the brief Date line verbatim.")
    if common["record_count"] != str(len(ctx["records"])):
        errors.append("FIX: record_count must equal the number of brief data records.")
    ids = [row[0] for row in ctx["records"]]
    if common["rows"] != " ".join(ids):
        errors.append("FIX: rows must list every brief row ID in order.")
    elif any(row_id not in case_input for row_id in ids):
        errors.append("FIX: every rows entry must copy a brief row ID verbatim.")
    for name in sorted(ctx["params"]):
        token = name + "=" + str(ctx["params"][name])
        if common["params"].split(";").count(token) != 1 or token not in case_input:
            errors.append("FIX: params must copy every brief parameter name and value verbatim.")
            break
    if common["records"] != ";".join("|".join(row) for row in ctx["records"]):
        errors.append("FIX: records must copy every brief data record field verbatim.")
    else:
        for row in ctx["records"]:
            for field in row:
                if field not in case_input:
                    errors.append("FIX: every copied record field must appear in the brief verbatim.")
                    return errors
    return errors


def _int_row(result: dict[str, str], name: str) -> int:
    try:
        return int(result[name])
    except (KeyError, ValueError):
        raise CardError("FIX: " + name + " must be an integer.")


# ---------------------------------------------------------------------------
# Per-task domain tie-outs (Layer 1) and type checks (Layer 2).
# ---------------------------------------------------------------------------


def _tie_ap(ctx: dict, result: dict[str, str]) -> list[str]:
    seen_ids: set[str] = set()
    for row in ctx["records"]:
        if row[0] in seen_ids:
            return ["FIX: every PO line ID must be unique; repeated line IDs cannot be matched."]
        seen_ids.add(row[0])
    errors = []
    count = len(ctx["records"])
    if not 0 <= _int_row(result, "exceptions") <= count:
        errors.append("FIX: exceptions must fall between zero and the line count.")
    if result["verdict"] not in {"HOLD", "RELEASE"}:
        errors.append("FIX: verdict must be HOLD or RELEASE.")
    elif (result["verdict"] == "HOLD") != (_int_row(result, "exceptions") > 0):
        errors.append("FIX: verdict must follow the exception count.")
    if _int_row(result, "accepted_cents") < 0:
        errors.append("FIX: accepted_cents cannot be negative.")
    tolerance = _to_int(ctx["params"]["tolerance_cents"])
    exceptions = 0
    qty_variance = 0
    price_variance = 0
    accepted = 0
    for row in ctx["records"]:
        po_qty = _to_int(row[2])
        po_unit = _to_int(row[3])
        received = _to_int(row[4])
        invoiced = _to_int(row[5])
        inv_unit = _to_int(row[6])
        authorized = min(po_qty, received)
        qty_gap = invoiced - authorized
        qty_variance += qty_gap
        price_variance += (inv_unit - po_unit) * invoiced
        accepted += min(po_qty, received, invoiced) * po_unit
        if received > po_qty or qty_gap > 0 or abs(inv_unit - po_unit) > tolerance:
            exceptions += 1
    if _int_row(result, "exceptions") != exceptions:
        errors.append("FIX: exceptions must count every line with PO over-receipt, quantity variance, or unit price variance beyond tolerance.")
    if _int_row(result, "qty_variance_units") != qty_variance:
        errors.append("FIX: qty_variance_units must sum invoiced minus min(PO, received) quantity across lines.")
    if _int_row(result, "price_variance_cents") != price_variance:
        errors.append("FIX: price_variance_cents must sum (invoice unit price minus PO unit price) times invoiced quantity.")
    if _int_row(result, "accepted_cents") != accepted:
        errors.append("FIX: accepted_cents must sum min(PO, received, invoiced) quantity times PO unit price.")
    if result["verdict"] != ("HOLD" if exceptions else "RELEASE"):
        errors.append("FIX: verdict must be HOLD when any PO, receipt, quantity, or price exception exists.")
    return errors


def _tie_aging(ctx: dict, result: dict[str, str]) -> list[str]:
    parts = ["current_cents", "b30_cents", "b60_cents", "b90_cents", "b90p_cents"]
    if sum(_int_row(result, name) for name in parts) != _int_row(result, "total_cents"):
        return ["FIX: total_cents must equal the sum of the five bucket rows."]
    return []


def _tie_feed(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    count = len(ctx["records"])
    posted_out = _int_row(result, "posted_count")
    if not 0 <= posted_out <= count:
        errors.append("FIX: posted_count must fall between zero and the record count.")
    if not 0 <= _int_row(result, "dropped_pending") <= count - posted_out:
        errors.append("FIX: dropped_pending cannot exceed the pending records.")
    if _int_row(result, "chk_cents") + _int_row(result, "sav_cents") != _int_row(result, "net_cents"):
        errors.append("FIX: net_cents must equal the CHK and SAV balances.")
    balances = {
        "CHK": _to_int(ctx["params"]["opening_chk_cents"]),
        "SAV": _to_int(ctx["params"]["opening_sav_cents"]),
    }
    window = _to_int(ctx["params"]["window_days"])
    pending, posted = [], []
    for row in ctx["records"]:
        item = {"account": row[1], "date": _day(row[2]), "amount": _to_int(row[4]), "merchant": row[5].casefold()}
        (posted if row[3] == "posted" else pending).append(item)
    used = [False] * len(posted)
    dropped = 0
    for item in pending:
        for idx, target in enumerate(posted):
            if not used[idx] and target["account"] == item["account"] and target["amount"] == item["amount"] and target["merchant"] == item["merchant"] and abs((target["date"] - item["date"]).days) <= window:
                used[idx] = True
                dropped += 1
                break
    pairs = 0
    taken = [False] * len(posted)
    for i, left in enumerate(posted):
        if taken[i]:
            continue
        for j in range(i + 1, len(posted)):
            right = posted[j]
            if not taken[j] and left["account"] != right["account"] and left["amount"] == -right["amount"] and abs((left["date"] - right["date"]).days) <= window:
                taken[i] = taken[j] = True
                pairs += 1
                break
    for item in posted:
        balances[item["account"]] += item["amount"]
    if posted_out != len(posted) or _int_row(result, "dropped_pending") != dropped or _int_row(result, "transfer_pairs") != pairs:
        errors.append("FIX: posted_count, dropped_pending, and transfer_pairs must match the posted and pending feed rules.")
    if _int_row(result, "chk_cents") != balances["CHK"] or _int_row(result, "sav_cents") != balances["SAV"]:
        errors.append("FIX: chk_cents and sav_cents must equal opening balances plus posted transactions.")
    return errors


def _tie_ledger(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    count = len(ctx["records"])
    matched_out = _int_row(result, "matched")
    used_out = 2 * matched_out + _int_row(result, "bank_only") + _int_row(result, "book_only")
    if used_out != count:
        errors.append("FIX: matched pairs and unmatched items must account for every record.")
    tied = _int_row(result, "adjusted_bank_cents") == _int_row(result, "adjusted_book_cents")
    if result["tie"] not in {"YES", "NO"} or (result["tie"] == "YES") != tied:
        errors.append("FIX: tie must follow the two adjusted balances.")
    bank_balance = _to_int(ctx["params"]["bank_balance_cents"])
    book_balance = _to_int(ctx["params"]["book_balance_cents"])
    window = _to_int(ctx["params"]["window_days"])
    bank = []
    book = []
    for row in ctx["records"]:
        item = {"date": _day(row[2]), "amount": _to_int(row[3])}
        (bank if row[1] == "bank" else book).append(item)
    book_used = [False] * len(book)
    bank_used = [False] * len(bank)
    matched = 0
    for b_idx, item in enumerate(bank):
        for k_idx, target in enumerate(book):
            if book_used[k_idx]:
                continue
            if target["amount"] != item["amount"]:
                continue
            if abs((target["date"] - item["date"]).days) > window:
                continue
            book_used[k_idx] = True
            bank_used[b_idx] = True
            matched += 1
            break
    bank_unmatched = [item for idx, item in enumerate(bank) if not bank_used[idx]]
    book_unmatched = [item for idx, item in enumerate(book) if not book_used[idx]]
    adj_bank = bank_balance + sum(item["amount"] for item in book_unmatched)
    adj_book = book_balance + sum(item["amount"] for item in bank_unmatched)
    if matched_out != matched or _int_row(result, "bank_only") != len(bank_unmatched) or _int_row(result, "book_only") != len(book_unmatched):
        errors.append("FIX: matched, bank_only, and book_only must match bank and book entries within the date window.")
    if _int_row(result, "adjusted_bank_cents") != adj_bank:
        errors.append("FIX: adjusted_bank_cents must add unmatched book items to bank_balance_cents.")
    if _int_row(result, "adjusted_book_cents") != adj_book:
        errors.append("FIX: adjusted_book_cents must add unmatched bank items to book_balance_cents.")
    return errors


def _tie_1099(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    eligible_out = _int_row(result, "eligible")
    if not 0 <= eligible_out <= len(ctx["records"]):
        errors.append("FIX: eligible must fall between zero and the payee count.")
    if not 0 <= _int_row(result, "missing_w9") <= eligible_out:
        errors.append("FIX: missing_w9 cannot exceed the eligible payees.")
    threshold = _to_int(ctx["params"]["threshold_cents"])
    excluded_card = 0
    totals: dict[str, int] = {}
    missing: dict[str, bool] = {}
    for row in ctx["records"]:
        amount = _to_int(row[2])
        if row[3] == "CARD":
            excluded_card += amount
            continue
        totals[row[1]] = totals.get(row[1], 0) + amount
        if row[1] not in missing or row[4] == "-":
            missing[row[1]] = row[4] == "-"
    eligible = [vendor for vendor, total in totals.items() if total >= threshold]
    eligible_total = sum(totals[vendor] for vendor in eligible)
    top = sorted(eligible, key=lambda v: (-totals[v], v))[0] if eligible else "-"
    if eligible_out != len(eligible):
        errors.append("FIX: eligible must count non-CARD payees at or above threshold_cents.")
    if _int_row(result, "total_1099_cents") != eligible_total:
        errors.append("FIX: total_1099_cents must sum non-CARD payments for eligible payees.")
    if _int_row(result, "excluded_card_cents") != excluded_card:
        errors.append("FIX: excluded_card_cents must sum all CARD method payments.")
    if _int_row(result, "missing_w9") != sum(1 for v in eligible if missing.get(v)):
        errors.append("FIX: missing_w9 must count eligible payees with a missing TIN.")
    if result["top_vendor"] != top:
        errors.append("FIX: top_vendor must name the highest-paid eligible payee.")
    return errors


def _tie_cards(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    as_of = _day(ctx["date"])
    alert = _to_int(ctx["params"]["alert_pct"])
    balances = sum(_to_int(row[1]) for row in ctx["records"])
    limits = sum(_to_int(row[2]) for row in ctx["records"])
    over = sum(1 for row in ctx["records"] if Decimal(_to_int(row[1])) * Decimal(100) > Decimal(_to_int(row[2])) * Decimal(alert))
    dues = [_day(row[4]) for row in ctx["records"]]
    earliest = min(dues)
    util = _fmt(Decimal(balances) * Decimal(100) / Decimal(limits), 2) if limits > 0 else "0.00"
    if _int_row(result, "total_balance_cents") != balances:
        errors.append("FIX: total_balance_cents must sum the card balances.")
    if _int_row(result, "total_limit_cents") != limits:
        errors.append("FIX: total_limit_cents must sum the card limits.")
    if _int_row(result, "over_alert") != over:
        errors.append("FIX: over_alert must count cards exceeding alert_pct utilization.")
    if result["earliest_due"] != earliest.isoformat():
        errors.append("FIX: earliest_due must be the earliest card due date.")
    if _int_row(result, "days_to_due") != (earliest - as_of).days:
        errors.append("FIX: days_to_due must equal earliest_due minus the report date in days.")
    if not _PCT_RE.fullmatch(result["util_pct"]) or result["util_pct"] != util:
        errors.append("FIX: util_pct must equal total_balance_cents divided by total_limit_cents as a two-place percentage.")
    return errors


def _tie_crypto(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    bought = sum(_to_int(row[3]) for row in ctx["records"] if row[1] == "buy")
    sold = sum(_to_int(row[3]) for row in ctx["records"] if row[1] == "sell")
    if _int_row(result, "disposed_units") != sold:
        errors.append("FIX: disposed_units must equal the sold quantity.")
    if _int_row(result, "remaining_units") + sold != bought:
        errors.append("FIX: remaining and disposed units must equal the bought quantity.")
    if _int_row(result, "short_gain_cents") + _int_row(result, "long_gain_cents") != _int_row(result, "gain_cents"):
        errors.append("FIX: gain_cents must equal the short and long gains.")
    method = str(ctx["params"]["method"]).upper()
    long_days = _to_int(ctx["params"]["long_days"])
    lots: list[dict] = []
    basis_total = 0
    short_gain = 0
    long_gain = 0
    for row in ctx["records"]:
        trade_date = _day(row[2])
        qty = _to_int(row[3])
        amount = _to_int(row[4])
        if row[1] == "buy":
            lots.append({"date": trade_date, "qty": qty, "cost": amount})
            continue
        order = range(len(lots)) if method == "FIFO" else range(len(lots) - 1, -1, -1)
        remaining = qty
        taken = []
        for idx in order:
            lot = lots[idx]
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
        for pos, (take, cost, held) in enumerate(taken):
            proceeds = (amount - allocated) if pos == len(taken) - 1 else _cents(Decimal(amount) * Decimal(take) / Decimal(qty))
            allocated += proceeds
            gain = proceeds - cost
            if held <= long_days:
                short_gain += gain
            else:
                long_gain += gain
            basis_total += cost
    if _int_row(result, "basis_cents") != basis_total or _int_row(result, "short_gain_cents") != short_gain or _int_row(result, "long_gain_cents") != long_gain:
        errors.append("FIX: basis_cents, short_gain_cents, and long_gain_cents must follow the configured lot cost-basis method.")
    return errors


def _sim_payoff(debts: list[dict], budget: int, key) -> tuple[int, int]:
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
    return months, interest_total


def _tie_debt(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    for name in ("avalanche_months", "snowball_months"):
        if not 1 <= _int_row(result, name) <= 600:
            errors.append("FIX: every payoff month count must fall between one and 600.")
    if _int_row(result, "snowball_interest_cents") - _int_row(result, "avalanche_interest_cents") != _int_row(result, "interest_saved_cents"):
        errors.append("FIX: interest_saved_cents must equal snowball minus avalanche interest.")
    if _int_row(result, "debts") != len(ctx["records"]):
        errors.append("FIX: debts must equal the debt record count.")
    budget = _to_int(ctx["params"]["budget_cents"])
    debts = [{"id": row[0], "balance": _to_int(row[1]), "apr_bp": _to_int(row[2]), "min_cents": _to_int(row[3])} for row in ctx["records"]]
    av_m, av_i = _sim_payoff(debts, budget, key=lambda d: (-d["apr_bp"], d["id"]))
    sn_m, sn_i = _sim_payoff(debts, budget, key=lambda d: (d["balance"], d["id"]))
    if _int_row(result, "avalanche_months") != av_m or _int_row(result, "snowball_months") != sn_m or _int_row(result, "avalanche_interest_cents") != av_i or _int_row(result, "snowball_interest_cents") != sn_i:
        errors.append("FIX: avalanche and snowball payoff months and interest must match the monthly debt simulation.")
    return errors


def _tie_deferred(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "recognized_cents") + _int_row(result, "deferred_cents") != _int_row(result, "billed_cents"):
        errors.append("FIX: recognized and deferred revenue must sum to the billed amount.")
    as_of_idx = _day(ctx["date"]).year * 12 + _day(ctx["date"]).month
    billed = 0
    recognized = 0
    monthly_total = 0
    month_total = 0
    for row in ctx["records"]:
        start = _day(row[1])
        end = _day(row[2])
        amount = _to_int(row[3])
        months = (end.year * 12 + end.month) - (start.year * 12 + start.month) + 1
        monthly = amount // months if months >= 1 else 0
        elapsed = max(0, min(months, as_of_idx - (start.year * 12 + start.month) + 1))
        earned = 0 if elapsed == 0 else (amount if elapsed >= months else monthly * elapsed)
        billed += amount
        recognized += earned
        monthly_total += monthly
        month_total += months
    if _int_row(result, "billed_cents") != billed:
        errors.append("FIX: billed_cents must sum the subscription amounts.")
    if _int_row(result, "recognized_cents") != recognized or _int_row(result, "deferred_cents") != billed - recognized:
        errors.append("FIX: recognized_cents and deferred_cents must match monthly proration through the report date.")
    if _int_row(result, "monthly_cents") != monthly_total:
        errors.append("FIX: monthly_cents must sum per-subscription monthly recognition amounts.")
    if _int_row(result, "months") != month_total:
        errors.append("FIX: months must sum the inclusive service months across subscriptions.")
    return errors


def _tie_depreciation(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    depreciable = sum(_to_int(row[1]) - _to_int(row[2]) for row in ctx["records"])
    if _int_row(result, "cumulative_cents") + _int_row(result, "remaining_cents") != depreciable:
        errors.append("FIX: cumulative and remaining depreciation must sum to the depreciable basis.")
    if _int_row(result, "assets") != len(ctx["records"]):
        errors.append("FIX: assets must equal the asset record count.")
    elapsed = _to_int(ctx["params"]["months_elapsed"])
    monthly_total = 0
    cumulative_total = 0
    nbv_total = 0
    for row in ctx["records"]:
        cost = _to_int(row[1])
        salvage = _to_int(row[2])
        life = _to_int(row[3])
        dep = cost - salvage
        monthly = _cents(Decimal(dep) / Decimal(life))
        cum = min(elapsed * monthly, dep)
        monthly_total += monthly
        cumulative_total += cum
        nbv_total += cost - cum
    if _int_row(result, "monthly_cents") != monthly_total or _int_row(result, "cumulative_cents") != cumulative_total or _int_row(result, "nbv_cents") != nbv_total:
        errors.append("FIX: monthly_cents, cumulative_cents, and nbv_cents must match straight-line depreciation across assets.")
    return errors


def _tie_journal(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "debits_cents") != _int_row(result, "credits_cents"):
        errors.append("FIX: debits_cents must equal credits_cents.")
    balanced = _int_row(result, "debits_cents") == _int_row(result, "credits_cents") and _int_row(result, "coa_violations") == 0
    if result["balanced"] not in {"YES", "NO"} or (result["balanced"] == "YES") != balanced:
        errors.append("FIX: balanced must follow the debit-credit tie and the CoA check.")
    if _int_row(result, "coa_violations") > len(ctx["records"]):
        errors.append("FIX: coa_violations cannot exceed the entry count.")
    codes = {part.split(":", 1)[0].strip() for part in str(ctx["params"]["coa"]).split(",") if ":" in part}
    debits = sum(_to_int(row[3]) for row in ctx["records"])
    violations = sum(1 for row in ctx["records"] if row[1] not in codes or row[2] not in codes)
    if _int_row(result, "entries") != len(ctx["records"]) or _int_row(result, "debits_cents") != debits or _int_row(result, "coa_violations") != violations:
        errors.append("FIX: entries, debits_cents, credits_cents, and coa_violations must match the journal lines and CoA.")
    return errors


def _tie_tax(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    required = _int_row(result, "required_cents")
    if 3 * _int_row(result, "installment_cents") + _int_row(result, "q4_cents") != required:
        errors.append("FIX: the four installments must sum to the required annual amount.")
    paid = sum(_to_int(row[2]) for row in ctx["records"])
    if _int_row(result, "paid_cents") != paid:
        errors.append("FIX: paid_cents must sum the quarter payments.")
    if _int_row(result, "balance_due_cents") != max(0, required - paid):
        errors.append("FIX: balance_due_cents must follow the required amount less payments.")
    prior_tax = _to_int(ctx["params"]["prior_tax_cents"])
    prior_agi = _to_int(ctx["params"]["prior_agi_cents"])
    pct = 110 if prior_agi > 15000000 else 100
    exp_req = _cents(Decimal(prior_tax) * Decimal(pct) / Decimal(100))
    exp_inst = _cents(Decimal(exp_req) / Decimal(4))
    if _int_row(result, "safe_harbor_pct") != pct or required != exp_req or _int_row(result, "installment_cents") != exp_inst:
        errors.append("FIX: safe_harbor_pct, required_cents, and installment_cents must follow the prior-year safe harbor rule.")
    return errors


def _tie_register(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "opening_cents") + _int_row(result, "additions_cents") - _int_row(result, "disposals_cents") - _int_row(result, "depreciation_cents") != _int_row(result, "closing_cents"):
        errors.append("FIX: closing_cents must follow the roll-forward of the four movement rows.")
    if _int_row(result, "classes") != len(ctx["records"]):
        errors.append("FIX: classes must equal the class record count.")
    if (
        _int_row(result, "opening_cents") != sum(_to_int(r[1]) for r in ctx["records"])
        or _int_row(result, "additions_cents") != sum(_to_int(r[2]) for r in ctx["records"])
        or _int_row(result, "disposals_cents") != sum(_to_int(r[3]) for r in ctx["records"])
        or _int_row(result, "depreciation_cents") != sum(_to_int(r[4]) for r in ctx["records"])
    ):
        errors.append("FIX: movement totals must sum the asset class rows.")
    return errors


def _tie_fx(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "lines") != len(ctx["records"]):
        errors.append("FIX: lines must equal the expense record count.")
    if not 1 <= _int_row(result, "currencies") <= len(ctx["records"]):
        errors.append("FIX: currencies must fall between one and the expense count.")
    ids = {row[0] for row in ctx["records"]}
    if result["largest"] not in ids:
        errors.append("FIX: largest must copy an expense row ID.")
    total = 0
    exact = Decimal(0)
    currencies = set()
    largest = "-"
    largest_val = None
    for row in ctx["records"]:
        amount = _to_int(row[2])
        rate = Decimal(row[4])
        line = _cents(Decimal(amount) * rate)
        total += line
        exact += Decimal(amount) * rate
        currencies.add(row[3])
        if largest_val is None or line > largest_val or (line == largest_val and row[0] < largest):
            largest_val = line
            largest = row[0]
    if _int_row(result, "base_total_cents") != total or _int_row(result, "fx_variance_cents") != total - _cents(exact) or _int_row(result, "currencies") != len(currencies) or result["largest"] != largest:
        errors.append("FIX: base_total_cents, fx_variance_cents, currencies, and largest must match converted expense lines.")
    return errors


def _tie_gl(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "classified") + _int_row(result, "unmapped") != len(ctx["records"]):
        errors.append("FIX: classified and unmapped memos must sum to the memo count.")
    if not _int_row(result, "unmapped") <= _int_row(result, "review") <= len(ctx["records"]):
        errors.append("FIX: review must include every unmapped memo and no more than the memo count.")
    if result["top_code"] != "-" and not _CODE_RE.fullmatch(result["top_code"]):
        errors.append("FIX: top_code must be a four-digit code or a single hyphen.")
    threshold = _to_int(ctx["params"]["review_below_bp"])
    rules: dict[str, str] = {}
    for part in str(ctx["params"]["rules"]).split(","):
        piece = part.strip()
        if ":" in piece:
            token, code = (side.strip() for side in piece.split(":", 1))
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
    top_code = sorted(by_code.items(), key=lambda item: (-item[1], item[0]))[0][0] if by_code else "-"
    if _int_row(result, "memos") != len(ctx["records"]) or _int_row(result, "classified") != classified or _int_row(result, "unmapped") != unmapped or _int_row(result, "review") != review:
        errors.append("FIX: memos, classified, unmapped, and review counts must match the GL classification rules.")
    if result["top_code"] != top_code:
        errors.append("FIX: top_code must be the highest-amount classified GL account code.")
    return errors


def _tie_late(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if not 0 <= _int_row(result, "overdue") <= len(ctx["records"]):
        errors.append("FIX: overdue must fall between zero and the invoice count.")
    principal = sum(_to_int(row[2]) for row in ctx["records"])
    if _int_row(result, "fee_cents") + principal != _int_row(result, "balance_due_cents"):
        errors.append("FIX: balance_due_cents must equal the fees plus the invoice amounts.")
    if _int_row(result, "max_days_late") < 0:
        errors.append("FIX: max_days_late cannot be negative.")
    grace = _to_int(ctx["params"]["grace_days"])
    rate = _to_int(ctx["params"]["daily_rate_bp"])
    as_of = _day(ctx["date"])
    overdue = 0
    fee_total = 0
    max_days = 0
    for row in ctx["records"]:
        days = max(0, (as_of - _day(row[1])).days - grace)
        if days > 0:
            overdue += 1
        fee_total += _cents(Decimal(_to_int(row[2])) * Decimal(rate) * Decimal(days) / Decimal(10000))
        max_days = max(max_days, days)
    if _int_row(result, "invoices") != len(ctx["records"]) or _int_row(result, "overdue") != overdue or _int_row(result, "max_days_late") != max_days or _int_row(result, "fee_cents") != fee_total:
        errors.append("FIX: invoices, overdue, max_days_late, and fee_cents must match the grace-period daily interest calculation.")
    return errors


def _tie_loan(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "payment_cents") <= 0:
        errors.append("FIX: payment_cents must be positive.")
    if not 1 <= _int_row(result, "payoff_months") <= 600:
        errors.append("FIX: payoff_months must fall between one and 600.")
    if _int_row(result, "final_balance_cents") != 0:
        errors.append("FIX: final_balance_cents must be zero after payoff.")
    if _int_row(result, "total_paid_cents") < _to_int(ctx["params"]["principal_cents"]):
        errors.append("FIX: total_paid_cents cannot be less than the principal.")
    principal = _to_int(ctx["params"]["principal_cents"])
    apr = _to_int(ctx["params"]["apr_bp"])
    term = _to_int(ctx["params"]["term_months"])
    extras: dict[int, int] = {}
    for row in ctx["records"]:
        extras[_to_int(row[1])] = extras.get(_to_int(row[1]), 0) + _to_int(row[2])
    rate = Decimal(apr) / Decimal(10000) / Decimal(12)
    with localcontext() as context:
        context.prec = 40
        payment_cents = _cents(Decimal(principal) * rate / (1 - (1 + rate) ** (-term)))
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
    if (
        _int_row(result, "payment_cents") != payment_cents
        or _int_row(result, "payoff_months") != months
        or _int_row(result, "total_interest_cents") != interest_total
        or _int_row(result, "total_paid_cents") != paid_total
    ):
        errors.append("FIX: payment_cents, payoff_months, total_interest_cents, and total_paid_cents must match the loan amortization schedule.")
    return errors


def _tie_eit(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "eit_cents") + _int_row(result, "lst_cents") != _int_row(result, "total_cents"):
        errors.append("FIX: total_cents must equal the EIT plus LST amounts.")
    if result["municipality"] != str(ctx["params"]["municipality"]).upper():
        errors.append("FIX: municipality must copy the brief municipality in uppercase.")
    if result["collector"] != "CLGS-32-1":
        errors.append("FIX: collector must be the CLGS-32-1 collector code.")
    wages = sum(_to_int(row[1]) for row in ctx["records"])
    eit = _cents(Decimal(wages) * Decimal(_to_int(ctx["params"]["eit_rate_bp"])) / Decimal(10000))
    lst_due = 0 if str(ctx["params"]["exempt"]) == "YES" else _to_int(ctx["params"]["lst_cents"])
    if _int_row(result, "wages_cents") != wages or _int_row(result, "eit_cents") != eit or _int_row(result, "lst_cents") != lst_due:
        errors.append("FIX: wages_cents, eit_cents, and lst_cents must match the EIT rate and LST exemption rules.")
    return errors


def _tie_medical(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "bill_lines") + _int_row(result, "eob_lines") != len(ctx["records"]):
        errors.append("FIX: bill and EOB line counts must sum to the claim record count.")
    if _int_row(result, "duplicates") > _int_row(result, "bill_lines"):
        errors.append("FIX: duplicates cannot exceed the bill line count.")
    patient = sum(_to_int(row[4]) for row in ctx["records"] if row[1] == "eob")
    if _int_row(result, "patient_resp_cents") != patient:
        errors.append("FIX: patient_resp_cents must sum the EOB amounts.")
    tolerance = _to_int(ctx["params"]["tolerance_cents"])
    bill: dict[tuple[str, str], int] = {}
    eob: dict[tuple[str, str], int] = {}
    for row in ctx["records"]:
        key = (row[2], row[3])
        amt = _to_int(row[4])
        if row[1] == "bill":
            bill[key] = bill.get(key, 0) + amt
        else:
            eob[key] = eob.get(key, 0) + amt
    keys = set(bill) | set(eob)
    duplicates = sum(max(0, sum(1 for row in ctx["records"] if row[1] == "bill" and (row[2], row[3]) == key) - 1) for key in keys)
    overcharge = 0
    flagged = False
    for key in sorted(keys):
        diff = bill.get(key, 0) - eob.get(key, 0)
        if diff > 0:
            overcharge += diff
            if diff > tolerance:
                flagged = True
    exp_status = "REVIEW" if duplicates > 0 or flagged else "CLEAN"
    if _int_row(result, "duplicates") != duplicates or _int_row(result, "overcharge_cents") != overcharge or result["status"] != exp_status:
        errors.append("FIX: duplicates, overcharge_cents, and status must match the itemized bill vs EOB audit.")
    return errors


def _tie_net(ctx: dict, result: dict[str, str]) -> list[str]:
    errors = []
    if _int_row(result, "liquid_cents") + _int_row(result, "investment_cents") + _int_row(result, "property_cents") != _int_row(result, "total_assets_cents"):
        errors.append("FIX: total_assets_cents must sum the three asset groups.")
    if _int_row(result, "total_assets_cents") - _int_row(result, "debt_cents") != _int_row(result, "net_worth_cents"):
        errors.append("FIX: net_worth_cents must equal assets less liabilities.")
    return errors


_TIES = {
    "ap-three-way-match": _tie_ap,
    "ar-aging-buckets": _tie_aging,
    "bank-feed-tx-reconcile": _tie_feed,
    "bank-ledger-reconcile": _tie_ledger,
    "contractor-1099-threshold": _tie_1099,
    "credit-card-statement-opt": _tie_cards,
    "crypto-fifo-cost-basis": _tie_crypto,
    "debt-payoff-avalanche": _tie_debt,
    "deferred-revenue-sched": _tie_deferred,
    "depreciation-schedule": _tie_depreciation,
    "double-entry-journal": _tie_journal,
    "estimated-quarterly-tax": _tie_tax,
    "fixed-asset-register-tie": _tie_register,
    "fx-expense-reconcile": _tie_fx,
    "gl-account-classify": _tie_gl,
    "late-fee-interest-calc": _tie_late,
    "loan-amortization-table": _tie_loan,
    "local-eit-lst-tax-prep": _tie_eit,
    "medical-bill-itemized-audit": _tie_medical,
    "net-worth-rollup": _tie_net,
}

_TEXT_KEYS = {"top_vendor", "largest", "municipality", "collector"}


def _check_types(task: str, result: dict[str, str]) -> list[str]:
    errors: list[str] = []
    for name in RESULT_KEYS[task]:
        value = result.get(name)
        if not isinstance(value, str):
            errors.append("FAIL: the " + name + " row is missing.")
            continue
        if name in INT_KEYS and not _INT_RE.fullmatch(value):
            errors.append("FAIL: the " + name + " row must be an integer.")
        elif name in ENUM_KEYS and value not in ENUM_KEYS[name]:
            errors.append("FAIL: the " + name + " row has an invalid value.")
        elif name in DATE_KEYS and (not _DATE_RE.fullmatch(value) or not _valid_date(value)):
            errors.append("FAIL: the " + name + " row must be a real date.")
        elif name in PCT_KEYS and not _PCT_RE.fullmatch(value):
            errors.append("FAIL: the " + name + " row must be a two-place decimal string.")
        elif name in _TEXT_KEYS and (not value or not value.isascii()):
            errors.append("FAIL: the " + name + " row must be short ASCII text.")
    return errors


def _split_result(task: str, rows: list[tuple[str, str]]) -> tuple[dict[str, str], list[str]]:
    if len(rows) != len(COMMON_KEYS) + len(RESULT_KEYS[task]):
        return {}, [_LABEL_FIX]
    common = dict(rows[: len(COMMON_KEYS)])
    if [label for label, _ in rows[: len(COMMON_KEYS)]] != list(COMMON_KEYS):
        return {}, [_LABEL_FIX]
    result = {}
    for label, value in rows[len(COMMON_KEYS):]:
        result[label] = value
    if tuple(result) != RESULT_KEYS[task]:
        return {}, [_LABEL_FIX]
    return {**common, **result}, []


def check_runtime(case_input: str, output: str) -> list[str]:
    loaded = _load_answer(output)
    if loaded is None:
        return [_SHAPE_FIX]
    task, rows = loaded
    try:
        ctx = _parse_source(case_input)
    except CardError:
        return [_CARD_FIX]
    if task != ctx["task"]:
        return ["FIX: task_id must match the input card task_id."]
    result, errors = _split_result(task, rows)
    if errors:
        return errors
    common = {key: result[key] for key in COMMON_KEYS}
    errors = _ground(ctx, case_input, common)
    if errors:
        return errors
    errors = _check_types(task, result)
    if errors:
        return errors
    return _TIES[task](ctx, result)


# ---------------------------------------------------------------------------
# Layer 2: twenty dedicated task graders.
# ---------------------------------------------------------------------------


def _expected_rows(case: dict[str, Any]) -> tuple[list[tuple[str, str]], str | None]:
    expected = case.get("expected")
    if not isinstance(expected, dict) or not isinstance(expected.get("lines"), list):
        return [], "FAIL: the case expected card is missing."
    task = expected.get("task_id")
    if task not in TASK_IDS:
        return [], "FAIL: the case expected task_id is unknown."
    rows: list[tuple[str, str]] = []
    for entry in expected["lines"]:
        if not isinstance(entry, str):
            return [], "FAIL: the case expected card has a non-string row."
        match = _LINE_RE.match(entry)
        if match is None:
            return [], "FAIL: the case expected card has a malformed row."
        rows.append((match.group(1), match.group(2)))
    return rows, None


def _grade_common(task: str, ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    errors = _check_types(task, result)
    if not errors:
        errors = _TIES[task](ctx, result)
    if errors:
        return errors
    want = dict(expected)
    got = {key: result[key] for key in COMMON_KEYS + RESULT_KEYS[task]}
    if len(expected) != len(got):
        return ["FAIL: the answer row count does not match the expected card."]
    if [label for label, _ in expected] != list(COMMON_KEYS + RESULT_KEYS[task]):
        return ["FAIL: the answer rows do not match the expected card order."]
    for label, value in expected:
        if got.get(label) != value:
            return ["FAIL: the " + label + " row does not match the expected card."]
    return []


def _grade_ap(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("ap-three-way-match", ctx, result, expected)


def _grade_aging(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("ar-aging-buckets", ctx, result, expected)


def _grade_feed(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("bank-feed-tx-reconcile", ctx, result, expected)


def _grade_ledger(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("bank-ledger-reconcile", ctx, result, expected)


def _grade_1099(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("contractor-1099-threshold", ctx, result, expected)


def _grade_cards(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("credit-card-statement-opt", ctx, result, expected)


def _grade_crypto(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("crypto-fifo-cost-basis", ctx, result, expected)


def _grade_debt(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("debt-payoff-avalanche", ctx, result, expected)


def _grade_deferred(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("deferred-revenue-sched", ctx, result, expected)


def _grade_depreciation(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("depreciation-schedule", ctx, result, expected)


def _grade_journal(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("double-entry-journal", ctx, result, expected)


def _grade_tax(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("estimated-quarterly-tax", ctx, result, expected)


def _grade_register(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("fixed-asset-register-tie", ctx, result, expected)


def _grade_fx(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("fx-expense-reconcile", ctx, result, expected)


def _grade_gl(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("gl-account-classify", ctx, result, expected)


def _grade_late(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("late-fee-interest-calc", ctx, result, expected)


def _grade_loan(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("loan-amortization-table", ctx, result, expected)


def _grade_eit(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("local-eit-lst-tax-prep", ctx, result, expected)


def _grade_medical(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("medical-bill-itemized-audit", ctx, result, expected)


def _grade_net(ctx: dict, result: dict[str, str], expected: list[tuple[str, str]]) -> list[str]:
    return _grade_common("net-worth-rollup", ctx, result, expected)


_GRADERS = {
    "ap-three-way-match": _grade_ap,
    "ar-aging-buckets": _grade_aging,
    "bank-feed-tx-reconcile": _grade_feed,
    "bank-ledger-reconcile": _grade_ledger,
    "contractor-1099-threshold": _grade_1099,
    "credit-card-statement-opt": _grade_cards,
    "crypto-fifo-cost-basis": _grade_crypto,
    "debt-payoff-avalanche": _grade_debt,
    "deferred-revenue-sched": _grade_deferred,
    "depreciation-schedule": _grade_depreciation,
    "double-entry-journal": _grade_journal,
    "estimated-quarterly-tax": _grade_tax,
    "fixed-asset-register-tie": _grade_register,
    "fx-expense-reconcile": _grade_fx,
    "gl-account-classify": _grade_gl,
    "late-fee-interest-calc": _grade_late,
    "loan-amortization-table": _grade_loan,
    "local-eit-lst-tax-prep": _grade_eit,
    "medical-bill-itemized-audit": _grade_medical,
    "net-worth-rollup": _grade_net,
}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors
    loaded = _load_answer(output)
    if loaded is None:
        return [_SHAPE_FIX]
    task, rows = loaded
    expected, problem = _expected_rows(case)
    if problem is not None:
        return [problem]
    if not expected:
        return ["FAIL: the case expected card has no rows."]
    if task != str(case.get("expected", {}).get("task_id")):
        return ["FAIL: task_id does not match the expected card."]
    result, split_errors = _split_result(task, rows)
    if split_errors:
        return split_errors
    try:
        ctx = _parse_source(str(case.get("input", "")))
    except CardError:
        return [_CARD_FIX]
    return _GRADERS[task](ctx, result, expected)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        print("FIX: the case file could not be read.")
        return 1
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the output file could not be read.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: the checker could not evaluate the card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
