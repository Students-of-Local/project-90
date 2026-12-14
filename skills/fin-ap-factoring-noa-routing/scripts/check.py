#!/usr/bin/env python3
"""Deterministic two-layer checker for the fin-ap-factoring-noa-routing Project 90 skill.

Layer 1 (`runtime`) reads ONLY the candidate output. It proves the artifact is well formed
and internally consistent: the exact top-level and row key sets, task_id dispatch, ISO
dates, cent amounts, sorted rows, and every task-specific total and tie-out. It never
reads the card, so any well-formed output from any case passes.

Layer 2 (`grade`) runs Layer 1, rebuilds the expected result from the case card with the
same deterministic rules, and compares every field against case["expected"]. It dispatches
on case["task_id"] to ten task-specific grading functions.
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

CARD_KEYS = {"task_id", "as_of_date", "entity", "params", "records"}
TASK_IDS = (
    "fin-ap-factoring-noa-routing",
    "fin-ap-interco-ap-mirror-diff",
    "fin-ap-recurring-saas-escalate",
    "fin-ap-wire-bank-change-hold",
    "fin-ap-aging-buckets-dpo-calc",
    "fin-ap-unclaimed-escheat-state",
    "fin-ap-rma-restocking-fee-tie",
    "fin-ap-ltl-fuel-surcharge-audit",
    "fin-ap-royalty-min-guarantee",
    "fin-ap-coop-mdf-claim-verify",
)
CENT = Decimal("0.01")
MAX_MONEY = Decimal("1000000000")
ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
MONEY_RE = re.compile(r"^-?\d+(?:\.\d{1,6})?$")
PCT_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
INT_RE = re.compile(r"^-?\d+$")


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
    if not amount.is_finite() or amount > MAX_MONEY:
        raise CardError(f"{label} is outside the allowed range")
    if amount < 0 and not allow_negative:
        raise CardError(f"{label} must not be negative")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _pct(text: str, label: str) -> Decimal:
    value = text.strip().replace("%", "").strip()
    if not PCT_RE.match(value):
        raise CardError(f"{label} must be a percentage number")
    try:
        pct = Decimal(value)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a percentage number") from exc
    if pct < 0 or pct > 100:
        raise CardError(f"{label} must be between 0 and 100")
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


def _out(amount: Decimal) -> float:
    value = amount.quantize(CENT, rounding=ROUND_HALF_UP)
    if value == 0:
        value = Decimal("0.00")
    return float(value)


def _sort_key(text: str) -> tuple[str, str]:
    return (text.casefold(), text)


def _add_years(start: datetime.date, years: int) -> datetime.date:
    try:
        return start.replace(year=start.year + years)
    except ValueError:
        return start.replace(year=start.year + years, day=28)


def _solve_factoring(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    notices: list[dict[str, object]] = []
    invoices: list[dict[str, object]] = []
    seen_invoices: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 8 if record.split("|", 1)[0].strip().upper() == "NOA" else 6)
        tag = parts[0].upper()
        if tag == "NOA":
            notice_id, vendor, factor, effective_text, expiration_text, status, payee = parts[1:]
            if not notice_id or not vendor or not factor or not payee:
                raise CardError(f"{label} NOA needs a notice id, vendor, factor, and payee account")
            effective = _date(effective_text, f"{label} effective date")
            expiration = _date(expiration_text, f"{label} expiration date") if expiration_text else None
            if expiration is not None and expiration < effective:
                raise CardError(f"{label} NOA expiration cannot precede its effective date")
            notices.append(
                {
                    "notice_id": notice_id,
                    "vendor": vendor,
                    "factor": factor,
                    "effective": effective,
                    "expiration": expiration,
                    "status": status.strip().lower(),
                    "payee": payee,
                }
            )
        elif tag == "INV":
            invoice_id, vendor, amount_text, due_text, account = parts[1:]
            if not invoice_id or not vendor or not account:
                raise CardError(f"{label} INV needs an invoice id, vendor, and remit account")
            if invoice_id in seen_invoices:
                raise CardError(f"{label} INV repeats an invoice id")
            seen_invoices.add(invoice_id)
            invoices.append(
                {
                    "invoice_id": invoice_id,
                    "vendor": vendor,
                    "amount": _money(amount_text, f"{label} amount"),
                    "due": _date(due_text, f"{label} due date"),
                    "account": account,
                }
            )
        else:
            raise CardError(f"{label} tag must be NOA or INV")
    if not invoices:
        raise CardError("records must include at least one INV row")

    active: dict[str, list[dict[str, object]]] = {}
    expired_vendors: set[str] = set()
    expired_count = 0
    for notice in notices:
        vendor = str(notice["vendor"])
        effective = notice["effective"]
        expiration = notice["expiration"]
        status = str(notice["status"])
        assert isinstance(effective, datetime.date)
        if expiration is not None:
            assert isinstance(expiration, datetime.date)
        if status == "active" and effective <= as_of and (expiration is None or as_of <= expiration):
            active.setdefault(vendor, []).append(notice)
        elif status == "expired" or (status == "active" and expiration is not None and expiration < as_of):
            expired_vendors.add(vendor)
            expired_count += 1

    rows: list[dict[str, object]] = []
    factor_total = Decimal("0.00")
    vendor_total = Decimal("0.00")
    for invoice in invoices:
        vendor = str(invoice["vendor"])
        amount = invoice["amount"]
        assert isinstance(amount, Decimal)
        winners = active.get(vendor, [])
        row = {
            "invoice_id": invoice["invoice_id"],
            "vendor": vendor,
            "amount": _out(amount),
            "due_date": invoice["due"].isoformat(),  # type: ignore[union-attr]
            "original_account": invoice["account"],
            "payee_account": invoice["account"],
            "route": "vendor",
            "status": "no_assignment",
            "notice_id": "",
            "factor": "",
        }
        if len(winners) == 1:
            winner = winners[0]
            row["payee_account"] = winner["payee"]
            row["route"] = "factor"
            row["status"] = "active_assignment"
            row["notice_id"] = winner["notice_id"]
            row["factor"] = winner["factor"]
            factor_total += amount
        elif len(winners) > 1:
            row["status"] = "conflicting_assignment"
            vendor_total += amount
        elif vendor in expired_vendors:
            row["status"] = "expired_assignment"
            vendor_total += amount
        else:
            vendor_total += amount
        rows.append(row)

    rows.sort(key=lambda row: _sort_key(str(row["invoice_id"])))
    total = factor_total + vendor_total
    conflict_vendors = sum(1 for vendor in active if len(active[vendor]) > 1)
    active_notice_count = sum(len(v) for v in active.values())
    totals = {
        "invoice_count": len(rows),
        "invoice_total": _out(total),
        "factor_total": _out(factor_total),
        "vendor_total": _out(vendor_total),
        "active_notice_count": active_notice_count,
        "expired_notice_count": expired_count,
        "conflict_vendor_count": conflict_vendors,
    }
    proof = {
        "invoice_total": _out(total),
        "factor_total": _out(factor_total),
        "vendor_total": _out(vendor_total),
        "active_notices": active_notice_count,
        "expired_notices": expired_count,
        "conflict_vendors": conflict_vendors,
    }
    return rows, totals, proof


def _solve_interco(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    raw = _params(card["params"])  # type: ignore[arg-type]
    rates: dict[str, Decimal] = {"USD": Decimal("1")}
    for key, value in raw.items():
        if key.startswith("fx."):
            currency = key[3:].upper()
            if not currency:
                raise CardError("each fx param must name a currency")
            rates[currency] = _money(value, f"fx rate for {currency}")
    ap: dict[str, dict[str, object]] = {}
    ar: dict[str, dict[str, object]] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        if tag not in {"AP", "AR"}:
            raise CardError(f"{label} tag must be AP or AR")
        parts = _parts(record, label, 5 if tag == "AP" else 6)
        if tag == "AP":
            invoice_id, amount_text, quantity_text, date_text = parts[1:]
            if not invoice_id:
                raise CardError(f"{label} AP needs an invoice id")
            if invoice_id in ap:
                raise CardError(f"{label} AP repeats an invoice id")
            ap[invoice_id] = {
                "amount": _money(amount_text, f"{label} AP amount"),
                "quantity": _integer(quantity_text, f"{label} AP quantity"),
                "date": _date(date_text, f"{label} AP invoice date"),
            }
        elif tag == "AR":
            invoice_id, amount_text, currency, quantity_text, date_text = parts[1:]
            if not invoice_id or not currency:
                raise CardError(f"{label} AR needs an invoice id and a currency")
            if invoice_id in ar:
                raise CardError(f"{label} AR repeats an invoice id")
            code = currency.upper()
            ar[invoice_id] = {
                "amount": _money(amount_text, f"{label} AR amount"),
                "currency": code,
                "quantity": _integer(quantity_text, f"{label} AR quantity"),
                "date": _date(date_text, f"{label} AR invoice date"),
            }
        else:
            raise CardError(f"{label} tag must be AP or AR")
    if not ap and not ar:
        raise CardError("records must include at least one AP or AR row")

    rows: list[dict[str, object]] = []
    ap_total = Decimal("0.00")
    ar_total = Decimal("0.00")
    counts = {
        "matched_count": 0,
        "fx_timing_count": 0,
        "unrecorded_ap_count": 0,
        "unrecorded_ar_count": 0,
        "quantity_dispute_count": 0,
        "amount_diff_count": 0,
    }
    for invoice_id in sorted(set(ap) | set(ar), key=_sort_key):
        left = ap.get(invoice_id)
        right = ar.get(invoice_id)
        ap_amount = left["amount"] if left is not None else Decimal("0.00")
        assert isinstance(ap_amount, Decimal)
        ar_local = right["amount"] if right is not None else Decimal("0.00")
        assert isinstance(ar_local, Decimal)
        if right is not None:
            currency = str(right["currency"])
            rate = rates.get(currency)
            if rate is None:
                raise CardError("params must include an fx rate for every AR currency")
            ar_usd = (ar_local * rate).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            ar_usd = Decimal("0.00")
        diff = ap_amount - ar_usd
        ap_quantity = int(left["quantity"]) if left is not None else 0
        ar_quantity = int(right["quantity"]) if right is not None else 0
        quantity_diff = ap_quantity - ar_quantity
        if left is None:
            category = "unrecorded_in_ar"
            counts["unrecorded_ar_count"] += 1
        elif right is None:
            category = "unrecorded_in_ap"
            counts["unrecorded_ap_count"] += 1
        elif quantity_diff != 0:
            category = "quantity_dispute"
            counts["quantity_dispute_count"] += 1
        elif diff != 0:
            left_date = left["date"]
            right_date = right["date"]
            if left_date != right_date:
                category = "fx_timing"
                counts["fx_timing_count"] += 1
            else:
                category = "amount_diff"
                counts["amount_diff_count"] += 1
        else:
            category = "matched"
            counts["matched_count"] += 1
        ap_total += ap_amount
        ar_total += ar_usd
        rows.append(
            {
                "invoice_id": invoice_id,
                "ap_amount": _out(ap_amount),
                "ar_amount": _out(ar_local),
                "ar_amount_usd": _out(ar_usd),
                "diff": _out(diff),
                "category": category,
                "in_ap": left is not None,
                "in_ar": right is not None,
                "ap_date": left["date"].isoformat() if left is not None else "",  # type: ignore[union-attr]
                "ar_date": right["date"].isoformat() if right is not None else "",  # type: ignore[union-attr]
                "quantity_diff": quantity_diff,
            }
        )

    net_diff = ap_total - ar_total
    totals = {
        "invoice_count": len(rows),
        "ap_total": _out(ap_total),
        "ar_usd_total": _out(ar_total),
        "net_diff": _out(net_diff),
        **counts,
    }
    proof = {
        "ap_total": _out(ap_total),
        "ar_usd_total": _out(ar_total),
        "net_diff": _out(net_diff),
        "matched": counts["matched_count"],
        "fx_timing": counts["fx_timing_count"],
        "unrecorded_ap": counts["unrecorded_ap_count"],
        "unrecorded_ar": counts["unrecorded_ar_count"],
        "quantity_dispute": counts["quantity_dispute_count"],
        "amount_diff": counts["amount_diff_count"],
    }
    return rows, totals, proof


def _solve_saas(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    raw = _params(card["params"])  # type: ignore[arg-type]
    cpi = _pct(_require(raw, "cpi_pct"), "cpi_pct")
    rows: list[dict[str, object]] = []
    prior_total = Decimal("0.00")
    allowed_total = Decimal("0.00")
    billed_total = Decimal("0.00")
    overcharge_total = Decimal("0.00")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 6)
        if parts[0].upper() != "SUB":
            raise CardError(f"{label} tag must be SUB")
        contract_id, vendor, prior_text, cap_text, billed_text = parts[1:]
        if not contract_id or not vendor:
            raise CardError(f"{label} SUB needs a contract id and a vendor")
        prior = _money(prior_text, f"{label} prior base")
        cap = _pct(cap_text, f"{label} cap")
        billed = _money(billed_text, f"{label} renewal billed")
        applied = min(cpi, cap)
        allowed = (prior * (Decimal("1") + applied / Decimal("100"))).quantize(CENT, rounding=ROUND_HALF_UP)
        overcharge = max(Decimal("0.00"), billed - allowed)
        status = "within_cap" if billed <= allowed else "unauthorized_hike"
        prior_total += prior
        allowed_total += allowed
        billed_total += billed
        overcharge_total += overcharge
        rows.append(
            {
                "contract_id": contract_id,
                "vendor": vendor,
                "prior_base": _out(prior),
                "cap_pct": float(cap),
                "applied_pct": float(applied),
                "allowed_renewal": _out(allowed),
                "billed_renewal": _out(billed),
                "overcharge": _out(overcharge),
                "status": status,
            }
        )
    if not rows:
        raise CardError("records must include at least one SUB row")
    rows.sort(key=lambda row: _sort_key(str(row["contract_id"])))
    totals = {
        "contract_count": len(rows),
        "prior_total": _out(prior_total),
        "allowed_total": _out(allowed_total),
        "billed_total": _out(billed_total),
        "overcharge_total": _out(overcharge_total),
    }
    proof = {
        "prior_total": _out(prior_total),
        "allowed_total": _out(allowed_total),
        "billed_total": _out(billed_total),
        "overcharge_total": _out(overcharge_total),
    }
    return rows, totals, proof


def _solve_wire(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    raw = _params(card["params"])  # type: ignore[arg-type]
    window_text = raw.get("window_days", "30")
    window = _integer(window_text, "window_days", minimum=1)
    changes: dict[str, list[dict[str, object]]] = {}
    payments: list[dict[str, object]] = []
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        parts = _parts(record, label, 6 if tag == "CHG" else 5 if tag == "PAY" else 0)
        if tag == "CHG":
            vendor, change_text, routing, account, verified = parts[1:]
            if not vendor or not routing or not account:
                raise CardError(f"{label} CHG needs a vendor, routing number, and account")
            verified_fold = verified.strip().lower()
            if verified_fold not in {"dual", "single", "none"}:
                raise CardError(f"{label} CHG verification must be dual, single, or none")
            changes.setdefault(vendor, []).append(
                {
                    "date": _date(change_text, f"{label} change date"),
                    "verified": verified_fold,
                    "index": index,
                }
            )
        elif tag == "PAY":
            payment_id, vendor, amount_text, method = parts[1:]
            if not payment_id or not vendor:
                raise CardError(f"{label} PAY needs a payment id and a vendor")
            method_fold = method.strip().upper()
            if method_fold not in {"ACH", "WIRE"}:
                raise CardError(f"{label} PAY method must be ACH or WIRE")
            payments.append(
                {
                    "payment_id": payment_id,
                    "vendor": vendor,
                    "amount": _money(amount_text, f"{label} amount"),
                    "method": method_fold,
                }
            )
        else:
            raise CardError(f"{label} tag must be CHG or PAY")
    if not payments:
        raise CardError("records must include at least one PAY row")

    rows: list[dict[str, object]] = []
    total = Decimal("0.00")
    held = Decimal("0.00")
    released = Decimal("0.00")
    hold_count = 0
    for payment in payments:
        vendor = str(payment["vendor"])
        amount = payment["amount"]
        assert isinstance(amount, Decimal)
        latest: dict[str, object] | None = None
        for change in changes.get(vendor, []):
            change_date = change["date"]
            assert isinstance(change_date, datetime.date)
            if change_date <= as_of and (latest is None or (change_date, int(change["index"])) > (latest["date"], int(latest["index"]))):  # type: ignore[operator]
                latest = change
        change_date_text = ""
        days_since = -1
        verification = ""
        status = "no_recent_change"
        hold = False
        if latest is not None:
            latest_date = latest["date"]
            assert isinstance(latest_date, datetime.date)
            days_since = (as_of - latest_date).days
            change_date_text = latest_date.isoformat()
            verification = str(latest["verified"])
            if 0 <= days_since <= window:
                if verification == "dual":
                    status = "verified_change_release"
                else:
                    status = "unverified_change_hold"
                    hold = True
        total += amount
        if hold:
            held += amount
            hold_count += 1
        else:
            released += amount
        rows.append(
            {
                "payment_id": payment["payment_id"],
                "vendor": vendor,
                "amount": _out(amount),
                "method": payment["method"],
                "change_date": change_date_text,
                "days_since_change": days_since,
                "verification": verification,
                "status": status,
                "hold": hold,
            }
        )
    rows.sort(key=lambda row: _sort_key(str(row["payment_id"])))
    totals = {
        "payment_count": len(rows),
        "total_amount": _out(total),
        "held_amount": _out(held),
        "released_amount": _out(released),
        "hold_count": hold_count,
    }
    proof = {
        "total_amount": _out(total),
        "held_amount": _out(held),
        "released_amount": _out(released),
        "hold_count": hold_count,
    }
    return rows, totals, proof


def _solve_aging(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    raw = _params(card["params"])  # type: ignore[arg-type]
    cogs_text = raw.get("annual_cogs") or raw.get("cogs")
    if not cogs_text:
        raise CardError("params must include annual_cogs=<amount>")
    cogs = _money(cogs_text, "annual_cogs")
    if cogs <= 0:
        raise CardError("annual_cogs must be greater than zero")
    rows: list[dict[str, object]] = []
    buckets = {
        "Current": Decimal("0.00"),
        "1-30": Decimal("0.00"),
        "31-60": Decimal("0.00"),
        "61-90": Decimal("0.00"),
        "90+": Decimal("0.00"),
    }
    total = Decimal("0.00")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 5)
        if parts[0].upper() != "BILL":
            raise CardError(f"{label} tag must be BILL")
        bill_id, vendor, amount_text, due_text = parts[1:]
        if not bill_id or not vendor:
            raise CardError(f"{label} BILL needs a bill id and a vendor")
        amount = _money(amount_text, f"{label} amount")
        due = _date(due_text, f"{label} due date")
        days = (as_of - due).days
        if days <= 0:
            bucket = "Current"
        elif days <= 30:
            bucket = "1-30"
        elif days <= 60:
            bucket = "31-60"
        elif days <= 90:
            bucket = "61-90"
        else:
            bucket = "90+"
        buckets[bucket] += amount
        total += amount
        rows.append(
            {
                "bill_id": bill_id,
                "vendor": vendor,
                "amount": _out(amount),
                "due_date": due.isoformat(),
                "days_past_due": days,
                "bucket": bucket,
            }
        )
    if not rows:
        raise CardError("records must include at least one BILL row")
    rows.sort(key=lambda row: _sort_key(str(row["bill_id"])))
    dpo = (total / cogs * Decimal("365")).quantize(CENT, rounding=ROUND_HALF_UP)
    totals = {
        "total_ap": _out(total),
        "current": _out(buckets["Current"]),
        "days_1_30": _out(buckets["1-30"]),
        "days_31_60": _out(buckets["31-60"]),
        "days_61_90": _out(buckets["61-90"]),
        "days_90_plus": _out(buckets["90+"]),
        "annual_cogs": _out(cogs),
        "dpo_days": _out(dpo),
    }
    bucket_sum = sum(buckets.values(), Decimal("0.00"))
    proof = {
        "total_ap": _out(total),
        "bucket_total": _out(bucket_sum),
        "annual_cogs": _out(cogs),
        "dpo_days": _out(dpo),
    }
    return rows, totals, proof


def _solve_escheat(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    raw = _params(card["params"])  # type: ignore[arg-type]
    windows: dict[str, int] = {}
    for key, value in raw.items():
        if key.startswith("dormancy."):
            state = key[len("dormancy."):].upper()
            if not state:
                raise CardError("each dormancy param must name a state")
            windows[state] = _integer(value, f"dormancy window for {state}", minimum=1)
            if windows[state] > 5:
                raise CardError("dormancy windows must be between 1 and 5 years")
    lead = _integer(raw.get("dd_lead_days", "60"), "dd_lead_days", minimum=1)
    rows: list[dict[str, object]] = []
    total = Decimal("0.00")
    remit = Decimal("0.00")
    due_diligence = Decimal("0.00")
    active = Decimal("0.00")
    remit_count = 0
    due_count = 0
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 7)
        if parts[0].upper() != "ITEM":
            raise CardError(f"{label} tag must be ITEM")
        item_id, payee, state_text, amount_text, issued_text, kind = parts[1:]
        if not item_id or not payee:
            raise CardError(f"{label} ITEM needs an item id and a payee")
        state = state_text.upper()
        years = windows.get(state)
        if years is None:
            raise CardError("params must include a dormancy window for every item state")
        kind_fold = kind.strip().lower()
        if kind_fold not in {"check", "credit"}:
            raise CardError(f"{label} ITEM type must be check or credit")
        amount = _money(amount_text, f"{label} amount")
        issued = _date(issued_text, f"{label} issued date")
        due = _add_years(issued, years)
        days_until = (due - as_of).days
        if days_until <= 0:
            status = "state_remittance"
            remit += amount
            remit_count += 1
        elif days_until <= lead:
            status = "due_diligence"
            due_diligence += amount
            due_count += 1
        else:
            status = "active"
            active += amount
        total += amount
        rows.append(
            {
                "item_id": item_id,
                "payee": payee,
                "state": state,
                "type": kind_fold,
                "amount": _out(amount),
                "issued_date": issued.isoformat(),
                "dormancy_years": years,
                "remittance_due": due.isoformat(),
                "days_until_due": days_until,
                "status": status,
            }
        )
    if not rows:
        raise CardError("records must include at least one ITEM row")
    rows.sort(key=lambda row: _sort_key(str(row["item_id"])))
    totals = {
        "item_count": len(rows),
        "total_amount": _out(total),
        "remit_amount": _out(remit),
        "due_diligence_amount": _out(due_diligence),
        "active_amount": _out(active),
        "remit_count": remit_count,
        "due_diligence_count": due_count,
    }
    proof = {
        "total_amount": _out(total),
        "remit_amount": _out(remit),
        "due_diligence_amount": _out(due_diligence),
        "active_amount": _out(active),
        "remit_count": remit_count,
        "due_diligence_count": due_count,
    }
    return rows, totals, proof


def _solve_rma(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    rows: list[dict[str, object]] = []
    gross_total = Decimal("0.00")
    fee_total = Decimal("0.00")
    freight_total = Decimal("0.00")
    net_total = Decimal("0.00")
    credit_total = Decimal("0.00")
    variance_total = Decimal("0.00")
    shortfall_total = Decimal("0.00")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        parts = _parts(record, label, 7)
        if parts[0].upper() != "RMA":
            raise CardError(f"{label} tag must be RMA")
        rma_id, vendor, gross_text, pct_text, freight_text, credit_text = parts[1:]
        if not rma_id or not vendor:
            raise CardError(f"{label} RMA needs an RMA id and a vendor")
        gross = _money(gross_text, f"{label} gross value")
        pct = _pct(pct_text, f"{label} restocking percent")
        freight = _money(freight_text, f"{label} freight")
        credit = _money(credit_text, f"{label} credit memo")
        fee = (gross * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        net = gross - fee - freight
        variance = credit - net
        if variance == 0:
            status = "exact"
        elif variance < 0:
            status = "short_credit"
        else:
            status = "over_credit"
        shortfall = max(Decimal("0.00"), -variance)
        gross_total += gross
        fee_total += fee
        freight_total += freight
        net_total += net
        credit_total += credit
        variance_total += variance
        shortfall_total += shortfall
        rows.append(
            {
                "rma_id": rma_id,
                "vendor": vendor,
                "gross_value": _out(gross),
                "restock_pct": float(pct),
                "restocking_fee": _out(fee),
                "freight": _out(freight),
                "net_recovery": _out(net),
                "credit_memo": _out(credit),
                "variance": _out(variance),
                "status": status,
            }
        )
    if not rows:
        raise CardError("records must include at least one RMA row")
    rows.sort(key=lambda row: _sort_key(str(row["rma_id"])))
    totals = {
        "rma_count": len(rows),
        "gross_total": _out(gross_total),
        "fee_total": _out(fee_total),
        "freight_total": _out(freight_total),
        "net_total": _out(net_total),
        "credit_total": _out(credit_total),
        "variance_total": _out(variance_total),
        "shortfall_total": _out(shortfall_total),
    }
    proof = {
        "gross_total": _out(gross_total),
        "fee_total": _out(fee_total),
        "freight_total": _out(freight_total),
        "net_total": _out(net_total),
        "credit_total": _out(credit_total),
        "variance_total": _out(variance_total),
        "shortfall_total": _out(shortfall_total),
    }
    return rows, totals, proof


def _solve_fsc(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    raw = _params(card["params"])  # type: ignore[arg-type]
    brackets: list[tuple[Decimal, Decimal]] = []
    for key, value in raw.items():
        if key.startswith("bracket."):
            upper_text = key[len("bracket."):]
            try:
                upper = Decimal(upper_text)
            except InvalidOperation as exc:
                raise CardError("each bracket param must be bracket.<upper>=<percent>") from exc
            if upper <= 0:
                raise CardError("each bracket upper limit must be greater than zero")
            brackets.append((upper, _pct(value, f"bracket {upper_text}")))
    if not brackets:
        raise CardError("params must include at least one bracket.<upper>=<percent> entry")
    brackets.sort(key=lambda item: item[0])
    diesel: dict[datetime.date, Decimal] = {}
    shipments: list[dict[str, object]] = []
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        parts = _parts(record, label, 3 if tag == "DIESEL" else 6 if tag == "SHIP" else 0)
        if tag == "DIESEL":
            week = _date(parts[1], f"{label} diesel week")
            price = _money(parts[2], f"{label} diesel price")
            if price <= 0:
                raise CardError(f"{label} diesel price must be greater than zero")
            if week in diesel and diesel[week] != price:
                raise CardError(f"{label} DIESEL repeats a week with a different price")
            diesel[week] = price
        elif tag == "SHIP":
            shipment_id, carrier, linehaul_text, billed_text, week_text = parts[1:]
            if not shipment_id or not carrier:
                raise CardError(f"{label} SHIP needs a shipment id and a carrier")
            shipments.append(
                {
                    "shipment_id": shipment_id,
                    "carrier": carrier,
                    "linehaul": _money(linehaul_text, f"{label} linehaul"),
                    "billed": _money(billed_text, f"{label} billed fuel surcharge"),
                    "week": _date(week_text, f"{label} shipment week"),
                }
            )
        else:
            raise CardError(f"{label} tag must be DIESEL or SHIP")
    if not shipments:
        raise CardError("records must include at least one SHIP row")

    rows: list[dict[str, object]] = []
    linehaul_total = Decimal("0.00")
    allowed_total = Decimal("0.00")
    billed_total = Decimal("0.00")
    overage_total = Decimal("0.00")
    overbilled_count = 0
    missing_index_count = 0
    for shipment in shipments:
        week = shipment["week"]
        assert isinstance(week, datetime.date)
        linehaul = shipment["linehaul"]
        billed = shipment["billed"]
        assert isinstance(linehaul, Decimal)
        assert isinstance(billed, Decimal)
        price = diesel.get(week)
        bracket_pct: Decimal | None = None
        status = "missing_index"
        if price is None:
            missing_index_count += 1
        else:
            for upper, pct in brackets:
                if price <= upper:
                    bracket_pct = pct
                    break
            if bracket_pct is None:
                status = "missing_bracket"
        allowed = Decimal("0.00")
        overage = Decimal("0.00")
        if bracket_pct is not None:
            allowed = (linehaul * bracket_pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
            overage = max(Decimal("0.00"), billed - allowed)
            status = "overbilled" if overage > 0 else "within_contract"
        linehaul_total += linehaul
        allowed_total += allowed
        billed_total += billed
        overage_total += overage
        if overage > 0:
            overbilled_count += 1
        rows.append(
            {
                "shipment_id": shipment["shipment_id"],
                "carrier": shipment["carrier"],
                "week": week.isoformat(),
                "diesel_price": _out(price) if price is not None else 0.0,
                "linehaul": _out(linehaul),
                "bracket_pct": float(bracket_pct) if bracket_pct is not None else 0.0,
                "allowed_fsc": _out(allowed),
                "billed_fsc": _out(billed),
                "overage": _out(overage),
                "status": status,
            }
        )
    rows.sort(key=lambda row: _sort_key(str(row["shipment_id"])))
    totals = {
        "shipment_count": len(rows),
        "linehaul_total": _out(linehaul_total),
        "allowed_fsc_total": _out(allowed_total),
        "billed_fsc_total": _out(billed_total),
        "overage_total": _out(overage_total),
        "overbilled_count": overbilled_count,
        "missing_index_count": missing_index_count,
    }
    proof = {
        "linehaul_total": _out(linehaul_total),
        "allowed_total": _out(allowed_total),
        "billed_total": _out(billed_total),
        "overage_total": _out(overage_total),
        "overbilled_count": overbilled_count,
        "missing_index_count": missing_index_count,
    }
    return rows, totals, proof


def _solve_royalty(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    deals: dict[str, dict[str, object]] = {}
    sales: dict[str, list[tuple[int, Decimal]]] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        parts = _parts(record, label, 6 if tag == "DEAL" else 4 if tag == "SALES" else 0)
        if tag == "DEAL":
            deal_id, licensee, pct_text, guarantee_text, recouped_text = parts[1:]
            if not deal_id or not licensee:
                raise CardError(f"{label} DEAL needs a deal id and a licensee")
            if deal_id in deals:
                raise CardError(f"{label} DEAL repeats a deal id")
            deals[deal_id] = {
                "licensee": licensee,
                "pct": _pct(pct_text, f"{label} royalty percent"),
                "guarantee": _money(guarantee_text, f"{label} minimum guarantee"),
                "recouped": _money(recouped_text, f"{label} recouped to date"),
            }
        elif tag == "SALES":
            deal_id = parts[1]
            if not deal_id:
                raise CardError(f"{label} SALES needs a deal id")
            units = _integer(parts[2], f"{label} units")
            price = _money(parts[3], f"{label} unit price")
            sales.setdefault(deal_id, []).append((units, price))
        else:
            raise CardError(f"{label} tag must be DEAL or SALES")
    if not deals:
        raise CardError("records must include at least one DEAL row")
    for deal_id in sales:
        if deal_id not in deals:
            raise CardError("every SALES row must name a declared DEAL")

    rows: list[dict[str, object]] = []
    gross_total = Decimal("0.00")
    earned_total = Decimal("0.00")
    applied_total = Decimal("0.00")
    payable_total = Decimal("0.00")
    opening_total = Decimal("0.00")
    ending_total = Decimal("0.00")
    for deal_id in sorted(deals, key=_sort_key):
        deal = deals[deal_id]
        pct = deal["pct"]
        guarantee = deal["guarantee"]
        recouped = deal["recouped"]
        assert isinstance(pct, Decimal)
        assert isinstance(guarantee, Decimal)
        assert isinstance(recouped, Decimal)
        opening = max(Decimal("0.00"), guarantee - recouped)
        gross = sum((Decimal(units) * price for units, price in sales.get(deal_id, [])), Decimal("0.00"))
        earned = (gross * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        applied = min(earned, opening)
        payable = earned - applied
        ending = opening - applied
        if payable > 0:
            status = "payable"
        elif ending > 0:
            status = "recouping"
        else:
            status = "fully_recouped"
        units_total = sum(units for units, _ in sales.get(deal_id, []))
        gross_total += gross
        earned_total += earned
        applied_total += applied
        payable_total += payable
        opening_total += opening
        ending_total += ending
        rows.append(
            {
                "deal_id": deal_id,
                "licensee": deal["licensee"],
                "royalty_pct": float(pct),
                "units": units_total,
                "gross_sales": _out(gross),
                "earned_royalty": _out(earned),
                "opening_unrecouped": _out(opening),
                "applied_to_recoup": _out(applied),
                "incremental_payable": _out(payable),
                "ending_unrecouped": _out(ending),
                "status": status,
            }
        )
    totals = {
        "deal_count": len(rows),
        "gross_sales_total": _out(gross_total),
        "earned_total": _out(earned_total),
        "applied_total": _out(applied_total),
        "payable_total": _out(payable_total),
        "opening_unrecouped_total": _out(opening_total),
        "ending_unrecouped_total": _out(ending_total),
    }
    proof = {
        "gross_sales_total": _out(gross_total),
        "earned_total": _out(earned_total),
        "applied_total": _out(applied_total),
        "payable_total": _out(payable_total),
        "opening_total": _out(opening_total),
        "ending_total": _out(ending_total),
    }
    return rows, totals, proof


def _solve_mdf(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    raw = _params(card["params"])  # type: ignore[arg-type]
    coop = _pct(_require(raw, "coop_pct"), "coop_pct")
    eligible_text = _require(raw, "eligible_types")
    eligible = {item.strip().lower() for item in eligible_text.split(",") if item.strip()}
    if not eligible:
        raise CardError("eligible_types must name at least one ad type")
    pools: dict[str, dict[str, Decimal]] = {}
    claims: list[dict[str, object]] = []
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag = record.split("|", 1)[0].strip().upper()
        parts = _parts(record, label, 4 if tag == "POOL" else 5 if tag == "CLAIM" else 0)
        if tag == "POOL":
            program_id, earned_text, prior_text = parts[1:]
            if not program_id:
                raise CardError(f"{label} POOL needs a program id")
            if program_id in pools:
                raise CardError(f"{label} POOL repeats a program id")
            pools[program_id] = {
                "earned": _money(earned_text, f"{label} earned accrual"),
                "prior": _money(prior_text, f"{label} prior claims"),
            }
        elif tag == "CLAIM":
            claim_id, program_id, ad_type, spend_text = parts[1:]
            if not claim_id or not program_id or not ad_type:
                raise CardError(f"{label} CLAIM needs a claim id, program, and ad type")
            claims.append(
                {
                    "claim_id": claim_id,
                    "program_id": program_id,
                    "ad_type": ad_type,
                    "spend": _money(spend_text, f"{label} spend"),
                }
            )
        else:
            raise CardError(f"{label} tag must be POOL or CLAIM")
    if not pools:
        raise CardError("records must include at least one POOL row")
    if not claims:
        raise CardError("records must include at least one CLAIM row")
    for claim in claims:
        if str(claim["program_id"]) not in pools:
            raise CardError("every CLAIM must name a declared POOL program")
    remaining = {program: max(Decimal("0.00"), data["earned"] - data["prior"]) for program, data in pools.items()}
    rows: list[dict[str, object]] = []
    spend_total = Decimal("0.00")
    request_total = Decimal("0.00")
    approved_total = Decimal("0.00")
    shortfall_total = Decimal("0.00")
    for claim in sorted(claims, key=lambda item: _sort_key(str(item["claim_id"]))):
        program = str(claim["program_id"])
        if program not in pools:
            raise CardError("every CLAIM must name a declared POOL program")
        ad_type = str(claim["ad_type"]).lower()
        spend = claim["spend"]
        assert isinstance(spend, Decimal)
        eligible_flag = ad_type in eligible
        request = Decimal("0.00")
        approved = Decimal("0.00")
        shortfall = Decimal("0.00")
        if eligible_flag:
            request = (spend * coop / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
            approved = min(request, remaining[program])
            remaining[program] -= approved
            shortfall = request - approved
            status = "approved" if shortfall == 0 else "pool_capped"
        else:
            status = "ineligible_type"
        spend_total += spend
        request_total += request
        approved_total += approved
        shortfall_total += shortfall
        rows.append(
            {
                "claim_id": claim["claim_id"],
                "program_id": program,
                "ad_type": ad_type,
                "spend": _out(spend),
                "eligible": eligible_flag,
                "coop_pct": float(coop),
                "approved_request": _out(request),
                "approved_amount": _out(approved),
                "shortfall": _out(shortfall),
                "status": status,
            }
        )
    ending_pool = sum(remaining.values(), Decimal("0.00"))
    earned_total = sum((data["earned"] for data in pools.values()), Decimal("0.00"))
    prior_total = sum((data["prior"] for data in pools.values()), Decimal("0.00"))
    totals = {
        "claim_count": len(rows),
        "spend_total": _out(spend_total),
        "approved_request_total": _out(request_total),
        "approved_total": _out(approved_total),
        "shortfall_total": _out(shortfall_total),
        "ending_pool_total": _out(ending_pool),
        "earned_accrual_total": _out(earned_total),
        "prior_claims_total": _out(prior_total),
    }
    proof = {
        "spend_total": _out(spend_total),
        "request_total": _out(request_total),
        "approved_total": _out(approved_total),
        "shortfall_total": _out(shortfall_total),
        "prior_total": _out(prior_total),
        "ending_pool_total": _out(ending_pool),
        "earned_total": _out(earned_total),
    }
    return rows, totals, proof


SOLVERS = {
    "fin-ap-factoring-noa-routing": _solve_factoring,
    "fin-ap-interco-ap-mirror-diff": _solve_interco,
    "fin-ap-recurring-saas-escalate": _solve_saas,
    "fin-ap-wire-bank-change-hold": _solve_wire,
    "fin-ap-aging-buckets-dpo-calc": _solve_aging,
    "fin-ap-unclaimed-escheat-state": _solve_escheat,
    "fin-ap-rma-restocking-fee-tie": _solve_rma,
    "fin-ap-ltl-fuel-surcharge-audit": _solve_fsc,
    "fin-ap-royalty-min-guarantee": _solve_royalty,
    "fin-ap-coop-mdf-claim-verify": _solve_mdf,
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
        raise CardError("task_id must be one of the ten supported AP task ids")
    as_of_text = card["as_of_date"]
    if not isinstance(as_of_text, str):
        raise CardError("as_of_date must be a string")
    as_of = _date(as_of_text, "as_of_date")
    entity = card["entity"]
    if not isinstance(entity, str) or not entity.strip():
        raise CardError("entity must be a non-empty string")
    params = card["params"]
    if not isinstance(params, list) or not all(isinstance(item, str) for item in params):
        raise CardError("params must be an array of strings")
    records = card["records"]
    if not isinstance(records, list) or not records or not all(isinstance(item, str) for item in records):
        raise CardError("records must be a non-empty array of strings")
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


TOP_KEYS = {"task_id", "as_of_date", "entity", "rows", "totals", "proof"}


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


def _nonneg(value: object) -> Decimal | None:
    amount = _num(value)
    if amount is None or amount < 0:
        return None
    return amount


def _pct_value(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        pct = Decimal(str(value))
    except InvalidOperation:
        return None
    if not pct.is_finite() or pct < 0 or pct > 100:
        return None
    return pct


def _int_value(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _text_value(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _row_keys(row: object, keys: set[str], index: int) -> list[str]:
    if not isinstance(row, dict) or set(row) != keys:
        return [f"FIX: rows[{index}] must have exactly the task row fields."]
    return []


def _total_keys(totals: dict[str, object], keys: set[str]) -> list[str]:
    if set(totals) != keys:
        return ["FIX: totals must have exactly the task total fields."]
    return []


def _row_sum(rows: list[dict[str, object]], field: str) -> Decimal | None:
    total = Decimal("0.00")
    for row in rows:
        value = _num(row.get(field))
        if value is None:
            return None
        total += value
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def _total_num(totals: dict[str, object], field: str) -> Decimal | None:
    return _num(totals.get(field))


def _check_equal(actual: Decimal | None, expected: Decimal | None, message: str) -> list[str]:
    if actual is None or expected is None or actual != expected:
        return [f"FIX: {message}"]
    return []


def _check_count(actual: object, expected: int, message: str) -> list[str]:
    if _int_value(actual) != expected:
        return [f"FIX: {message}"]
    return []


def _check_sorted(rows: list[dict[str, object]], field: str) -> list[str]:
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


def _runtime_factoring(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"invoice_id", "vendor", "amount", "due_date", "original_account", "payee_account", "route", "status", "notice_id", "factor"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["invoice_id"]) is None or _text_value(row["vendor"]) is None:
            return [f"FIX: rows[{index}] needs an invoice id and a vendor."]
        if _nonneg(row["amount"]) is None:
            return [f"FIX: rows[{index}].amount must be a non-negative cent amount."]
        errors += _check_iso_field(row, "due_date", index)
        if _text_value(row["original_account"]) is None or _text_value(row["payee_account"]) is None:
            return [f"FIX: rows[{index}] needs both remit accounts."]
        route = row["route"]
        status = row["status"]
        if not isinstance(route, str) or route not in {"factor", "vendor"}:
            return ["FIX: row route must be factor or vendor."]
        if not isinstance(status, str) or status not in {"active_assignment", "conflicting_assignment", "expired_assignment", "no_assignment"}:
            return ["FIX: row status is not a known assignment status."]
        if not isinstance(row["notice_id"], str) or not isinstance(row["factor"], str):
            return ["FIX: row notice_id and factor must be strings."]
        if route == "factor":
            if status != "active_assignment" or not row["notice_id"] or not row["factor"]:
                return ["FIX: a factor route needs an active assignment with a notice id and factor."]
        elif status == "active_assignment" or row["notice_id"] != "" or row["factor"] != "":
            return ["FIX: a vendor route cannot carry an active notice."]
    total_keys = {"invoice_count", "invoice_total", "factor_total", "vendor_total", "active_notice_count", "expired_notice_count", "conflict_vendor_count"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    count = _int_value(totals["invoice_count"])
    if count != len(rows):
        return ["FIX: totals.invoice_count must equal the number of rows."]
    invoice_total = _total_num(totals, "invoice_total")
    factor_total = _total_num(totals, "factor_total")
    vendor_total = _total_num(totals, "vendor_total")
    errors += _check_equal(_row_sum(rows, "amount"), invoice_total, "invoice_total must equal the sum of row amounts.")
    errors += _check_equal((factor_total or Decimal("0.00")) + (vendor_total or Decimal("0.00")), invoice_total, "factor_total plus vendor_total must equal invoice_total.")
    for field in ("active_notice_count", "expired_notice_count", "conflict_vendor_count"):
        if _int_value(totals[field]) is None or _int_value(totals[field]) < 0:
            return ["FIX: notice counts must be non-negative whole numbers."]
    errors += _check_sorted(rows, "invoice_id")
    return errors


def _runtime_interco(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"invoice_id", "ap_amount", "ar_amount", "ar_amount_usd", "diff", "category", "in_ap", "in_ar", "ap_date", "ar_date", "quantity_diff"}
    categories = {"matched", "fx_timing", "unrecorded_in_ap", "unrecorded_in_ar", "quantity_dispute", "amount_diff"}
    counts = {name: 0 for name in categories}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["invoice_id"]) is None:
            return [f"FIX: rows[{index}] needs an invoice id."]
        for field in ("ap_amount", "ar_amount", "ar_amount_usd"):
            if _nonneg(row[field]) is None:
                return [f"FIX: rows[{index}].{field} must be a non-negative cent amount."]
        if _num(row["diff"]) is None:
            return [f"FIX: rows[{index}].diff must be a cent amount."]
        if not isinstance(row["category"], str) or row["category"] not in categories:
            return ["FIX: row category is not a known intercompany category."]
        if not isinstance(row["in_ap"], bool) or not isinstance(row["in_ar"], bool):
            return ["FIX: row in_ap and in_ar must be booleans."]
        errors += _check_iso_field(row, "ap_date", index, optional=True)
        errors += _check_iso_field(row, "ar_date", index, optional=True)
        if _int_value(row["quantity_diff"]) is None:
            return [f"FIX: rows[{index}].quantity_diff must be a whole number."]
        ap_amount = _num(row["ap_amount"]) or Decimal("0.00")
        ar_usd = _num(row["ar_amount_usd"]) or Decimal("0.00")
        if _num(row["diff"]) != ap_amount - ar_usd:
            return [f"FIX: rows[{index}].diff must equal ap_amount minus ar_amount_usd."]
        if not row["in_ap"] and (ap_amount != 0 or row["ap_date"] != ""):
            return ["FIX: a row outside AP must have a zero AP amount and no AP date."]
        if not row["in_ar"] and (ar_usd != 0 or row["ar_date"] != ""):
            return ["FIX: a row outside AR must have a zero AR amount and no AR date."]
        if not row["in_ap"] and row["category"] != "unrecorded_in_ar":
            return ["FIX: an AR-only row must be unrecorded_in_ar."]
        if not row["in_ar"] and row["category"] != "unrecorded_in_ap":
            return ["FIX: an AP-only row must be unrecorded_in_ap."]
        if row["in_ap"] and row["in_ar"]:
            if int(row["quantity_diff"]) != 0:
                if row["category"] != "quantity_dispute":
                    return ["FIX: a quantity difference must be a quantity_dispute."]
            elif ap_amount - ar_usd != 0:
                if row["category"] not in {"fx_timing", "amount_diff"}:
                    return ["FIX: an amount difference must be fx_timing or amount_diff."]
            elif row["category"] != "matched":
                return ["FIX: an equal paired row must be matched."]
        counts[str(row["category"])] += 1
    total_keys = {"invoice_count", "ap_total", "ar_usd_total", "net_diff", "matched_count", "fx_timing_count", "unrecorded_ap_count", "unrecorded_ar_count", "quantity_dispute_count", "amount_diff_count"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["invoice_count"]) != len(rows):
        return ["FIX: totals.invoice_count must equal the number of rows."]
    ap_total = _total_num(totals, "ap_total")
    ar_total = _total_num(totals, "ar_usd_total")
    net_diff = _total_num(totals, "net_diff")
    errors += _check_equal(_row_sum(rows, "ap_amount"), ap_total, "ap_total must equal the sum of AP amounts.")
    errors += _check_equal(_row_sum(rows, "ar_amount_usd"), ar_total, "ar_usd_total must equal the sum of AR USD amounts.")
    errors += _check_equal(_row_sum(rows, "diff"), net_diff, "net_diff must equal the sum of row differences.")
    errors += _check_equal((ap_total or Decimal("0.00")) - (ar_total or Decimal("0.00")), net_diff, "net_diff must equal ap_total minus ar_usd_total.")
    for name, count in counts.items():
        field = {
            "matched": "matched_count",
            "fx_timing": "fx_timing_count",
            "unrecorded_in_ap": "unrecorded_ap_count",
            "unrecorded_in_ar": "unrecorded_ar_count",
            "quantity_dispute": "quantity_dispute_count",
            "amount_diff": "amount_diff_count",
        }[name]
        if _int_value(totals[field]) != count:
            return [f"FIX: totals.{field} must equal the number of rows in that category."]
    errors += _check_sorted(rows, "invoice_id")
    return errors


def _runtime_saas(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"contract_id", "vendor", "prior_base", "cap_pct", "applied_pct", "allowed_renewal", "billed_renewal", "overcharge", "status"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["contract_id"]) is None or _text_value(row["vendor"]) is None:
            return [f"FIX: rows[{index}] needs a contract id and a vendor."]
        prior = _nonneg(row["prior_base"])
        allowed = _nonneg(row["allowed_renewal"])
        billed = _nonneg(row["billed_renewal"])
        overcharge = _nonneg(row["overcharge"])
        cap = _pct_value(row["cap_pct"])
        applied = _pct_value(row["applied_pct"])
        if prior is None or allowed is None or billed is None or overcharge is None or cap is None or applied is None:
            return [f"FIX: rows[{index}] needs valid cent amounts and percentages."]
        if applied > cap:
            return [f"FIX: rows[{index}].applied_pct cannot exceed cap_pct."]
        expected_allowed = (prior * (Decimal("1") + applied / Decimal("100"))).quantize(CENT, rounding=ROUND_HALF_UP)
        if allowed != expected_allowed:
            return [f"FIX: rows[{index}].allowed_renewal must equal prior_base times one plus applied_pct."]
        if overcharge != max(Decimal("0.00"), billed - allowed):
            return [f"FIX: rows[{index}].overcharge must be the excess over allowed_renewal."]
        expected_status = "within_cap" if billed <= allowed else "unauthorized_hike"
        if row["status"] != expected_status:
            return ["FIX: row status must match the renewal price against the allowed renewal."]
    total_keys = {"contract_count", "prior_total", "allowed_total", "billed_total", "overcharge_total"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["contract_count"]) != len(rows):
        return ["FIX: totals.contract_count must equal the number of rows."]
    errors += _check_equal(_row_sum(rows, "prior_base"), _total_num(totals, "prior_total"), "prior_total must equal the sum of prior bases.")
    errors += _check_equal(_row_sum(rows, "allowed_renewal"), _total_num(totals, "allowed_total"), "allowed_total must equal the sum of allowed renewals.")
    errors += _check_equal(_row_sum(rows, "billed_renewal"), _total_num(totals, "billed_total"), "billed_total must equal the sum of billed renewals.")
    errors += _check_equal(_row_sum(rows, "overcharge"), _total_num(totals, "overcharge_total"), "overcharge_total must equal the sum of overcharges.")
    errors += _check_sorted(rows, "contract_id")
    return errors


def _runtime_wire(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"payment_id", "vendor", "amount", "method", "change_date", "days_since_change", "verification", "status", "hold"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["payment_id"]) is None or _text_value(row["vendor"]) is None:
            return [f"FIX: rows[{index}] needs a payment id and a vendor."]
        if _nonneg(row["amount"]) is None:
            return [f"FIX: rows[{index}].amount must be a non-negative cent amount."]
        if not isinstance(row["method"], str) or row["method"] not in {"ACH", "WIRE"}:
            return ["FIX: row method must be ACH or WIRE."]
        errors += _check_iso_field(row, "change_date", index, optional=True)
        days = _int_value(row["days_since_change"])
        if days is None or days < -1:
            return ["FIX: days_since_change must be a whole number of days or minus one."]
        if not isinstance(row["verification"], str) or row["verification"] not in {"", "dual", "single", "none"}:
            return ["FIX: verification must be dual, single, none, or empty."]
        if not isinstance(row["status"], str) or row["status"] not in {"no_recent_change", "verified_change_release", "unverified_change_hold"}:
            return ["FIX: row status is not a known bank-change status."]
        if not isinstance(row["hold"], bool):
            return ["FIX: row hold must be a boolean."]
        if row["status"] == "unverified_change_hold":
            if not row["hold"] or row["change_date"] == "" or days < 0 or row["verification"] == "dual":
                return ["FIX: an unverified hold needs a recent non-dual change."]
        elif row["status"] == "verified_change_release":
            if row["hold"] or row["change_date"] == "" or days < 0 or row["verification"] != "dual":
                return ["FIX: a verified release needs a recent dual-verified change."]
        elif row["hold"]:
            return ["FIX: only an unverified change can hold a payment."]
    total_keys = {"payment_count", "total_amount", "held_amount", "released_amount", "hold_count"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["payment_count"]) != len(rows):
        return ["FIX: totals.payment_count must equal the number of rows."]
    total = _total_num(totals, "total_amount")
    held = _total_num(totals, "held_amount")
    released = _total_num(totals, "released_amount")
    errors += _check_equal(_row_sum(rows, "amount"), total, "total_amount must equal the sum of row amounts.")
    errors += _check_equal((held or Decimal("0.00")) + (released or Decimal("0.00")), total, "held_amount plus released_amount must equal total_amount.")
    hold_count = sum(1 for row in rows if row["hold"])
    errors += _check_count(totals["hold_count"], hold_count, "hold_count must equal the number of rows on hold.")
    errors += _check_sorted(rows, "payment_id")
    return errors


def _runtime_aging(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"bill_id", "vendor", "amount", "due_date", "days_past_due", "bucket"}
    buckets = {"Current": "current", "1-30": "days_1_30", "31-60": "days_31_60", "61-90": "days_61_90", "90+": "days_90_plus"}
    sums = {name: Decimal("0.00") for name in buckets}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["bill_id"]) is None or _text_value(row["vendor"]) is None:
            return [f"FIX: rows[{index}] needs a bill id and a vendor."]
        if _nonneg(row["amount"]) is None:
            return [f"FIX: rows[{index}].amount must be a non-negative cent amount."]
        errors += _check_iso_field(row, "due_date", index)
        days = _int_value(row["days_past_due"])
        if days is None:
            return ["FIX: days_past_due must be a whole number."]
        bucket = row["bucket"]
        if not isinstance(bucket, str) or bucket not in buckets:
            return ["FIX: row bucket is not a known aging bucket."]
        expected_bucket = "Current" if days <= 0 else "1-30" if days <= 30 else "31-60" if days <= 60 else "61-90" if days <= 90 else "90+"
        if bucket != expected_bucket:
            return ["FIX: row bucket must match its days_past_due."]
        sums[str(bucket)] += _num(row["amount"]) or Decimal("0.00")
    total_keys = {"total_ap", "current", "days_1_30", "days_31_60", "days_61_90", "days_90_plus", "annual_cogs", "dpo_days"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    total = _total_num(totals, "total_ap")
    errors += _check_equal(_row_sum(rows, "amount"), total, "total_ap must equal the sum of bill amounts.")
    for bucket, field in buckets.items():
        errors += _check_equal(sums[bucket], _total_num(totals, field), f"{field} must equal the sum of rows in that bucket.")
    bucket_sum = sum(sums.values(), Decimal("0.00"))
    errors += _check_equal(bucket_sum, total, "the aging buckets must sum to total_ap.")
    cogs = _nonneg(totals.get("annual_cogs"))
    dpo = _nonneg(totals.get("dpo_days"))
    if cogs is None or cogs <= 0 or dpo is None:
        return ["FIX: annual_cogs must be positive and dpo_days must be a non-negative number."]
    expected_dpo = (total / cogs * Decimal("365")).quantize(CENT, rounding=ROUND_HALF_UP) if total is not None else None
    errors += _check_equal(dpo, expected_dpo, "dpo_days must equal total_ap divided by annual_cogs times 365.")
    errors += _check_sorted(rows, "bill_id")
    return errors


def _runtime_escheat(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"item_id", "payee", "state", "type", "amount", "issued_date", "dormancy_years", "remittance_due", "days_until_due", "status"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["item_id"]) is None or _text_value(row["payee"]) is None:
            return [f"FIX: rows[{index}] needs an item id and a payee."]
        if _text_value(row["state"]) is None or not isinstance(row["type"], str) or row["type"] not in {"check", "credit"}:
            return ["FIX: row state and type must be present, with type check or credit."]
        if _nonneg(row["amount"]) is None:
            return [f"FIX: rows[{index}].amount must be a non-negative cent amount."]
        errors += _check_iso_field(row, "issued_date", index)
        errors += _check_iso_field(row, "remittance_due", index)
        years = _int_value(row["dormancy_years"])
        if years is None or years < 1 or years > 5:
            return ["FIX: dormancy_years must be a whole number from 1 to 5."]
        days = _int_value(row["days_until_due"])
        if days is None:
            return ["FIX: days_until_due must be a whole number."]
        if not isinstance(row["status"], str) or row["status"] not in {"state_remittance", "due_diligence", "active"}:
            return ["FIX: row status is not a known escheat status."]
        if row["status"] == "state_remittance" and days > 0:
            return ["FIX: a state remittance needs a due date on or before the as-of date."]
        if row["status"] != "state_remittance" and days <= 0:
            return ["FIX: an item past its remittance date must be a state remittance."]
    total_keys = {"item_count", "total_amount", "remit_amount", "due_diligence_amount", "active_amount", "remit_count", "due_diligence_count"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["item_count"]) != len(rows):
        return ["FIX: totals.item_count must equal the number of rows."]
    total = _total_num(totals, "total_amount")
    remit = _total_num(totals, "remit_amount")
    due = _total_num(totals, "due_diligence_amount")
    active = _total_num(totals, "active_amount")
    errors += _check_equal(_row_sum(rows, "amount"), total, "total_amount must equal the sum of item amounts.")
    errors += _check_equal((remit or Decimal("0.00")) + (due or Decimal("0.00")) + (active or Decimal("0.00")), total, "remit, due-diligence, and active amounts must sum to total_amount.")
    remit_sum = sum((_num(row["amount"]) or Decimal("0.00")) for row in rows if row["status"] == "state_remittance")
    due_sum = sum((_num(row["amount"]) or Decimal("0.00")) for row in rows if row["status"] == "due_diligence")
    active_sum = sum((_num(row["amount"]) or Decimal("0.00")) for row in rows if row["status"] == "active")
    errors += _check_equal(remit_sum, remit, "remit_amount must equal the sum of remittance rows.")
    errors += _check_equal(due_sum, due, "due_diligence_amount must equal the sum of due-diligence rows.")
    errors += _check_equal(active_sum, active, "active_amount must equal the sum of active rows.")
    errors += _check_count(totals["remit_count"], sum(1 for row in rows if row["status"] == "state_remittance"), "remit_count must equal the number of remittance rows.")
    errors += _check_count(totals["due_diligence_count"], sum(1 for row in rows if row["status"] == "due_diligence"), "due_diligence_count must equal the number of due-diligence rows.")
    errors += _check_sorted(rows, "item_id")
    return errors


def _runtime_rma(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"rma_id", "vendor", "gross_value", "restock_pct", "restocking_fee", "freight", "net_recovery", "credit_memo", "variance", "status"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["rma_id"]) is None or _text_value(row["vendor"]) is None:
            return [f"FIX: rows[{index}] needs an RMA id and a vendor."]
        gross = _nonneg(row["gross_value"])
        fee = _nonneg(row["restocking_fee"])
        freight = _nonneg(row["freight"])
        net = _num(row["net_recovery"])
        credit = _nonneg(row["credit_memo"])
        variance = _num(row["variance"])
        pct = _pct_value(row["restock_pct"])
        if None in (gross, fee, freight, net, credit, variance, pct):
            return [f"FIX: rows[{index}] needs valid cent amounts and a restocking percentage."]
        expected_fee = (gross * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        if fee != expected_fee:
            return [f"FIX: rows[{index}].restocking_fee must equal gross_value times restock_pct."]
        if net != gross - fee - freight:
            return [f"FIX: rows[{index}].net_recovery must equal gross_value minus fee minus freight."]
        if variance != credit - net:
            return [f"FIX: rows[{index}].variance must equal credit_memo minus net_recovery."]
        expected_status = "exact" if variance == 0 else "short_credit" if variance < 0 else "over_credit"
        if row["status"] != expected_status:
            return ["FIX: row status must match the sign of the credit variance."]
    total_keys = {"rma_count", "gross_total", "fee_total", "freight_total", "net_total", "credit_total", "variance_total", "shortfall_total"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["rma_count"]) != len(rows):
        return ["FIX: totals.rma_count must equal the number of rows."]
    gross_total = _total_num(totals, "gross_total")
    fee_total = _total_num(totals, "fee_total")
    freight_total = _total_num(totals, "freight_total")
    net_total = _total_num(totals, "net_total")
    credit_total = _total_num(totals, "credit_total")
    variance_total = _total_num(totals, "variance_total")
    shortfall_total = _total_num(totals, "shortfall_total")
    errors += _check_equal(_row_sum(rows, "gross_value"), gross_total, "gross_total must equal the sum of gross values.")
    errors += _check_equal(_row_sum(rows, "restocking_fee"), fee_total, "fee_total must equal the sum of restocking fees.")
    errors += _check_equal(_row_sum(rows, "freight"), freight_total, "freight_total must equal the sum of freight.")
    errors += _check_equal(_row_sum(rows, "net_recovery"), net_total, "net_total must equal the sum of net recoveries.")
    errors += _check_equal(_row_sum(rows, "credit_memo"), credit_total, "credit_total must equal the sum of credit memos.")
    errors += _check_equal(_row_sum(rows, "variance"), variance_total, "variance_total must equal the sum of variances.")
    errors += _check_equal((gross_total or Decimal("0.00")) - (fee_total or Decimal("0.00")) - (freight_total or Decimal("0.00")), net_total, "gross_total minus fee_total minus freight_total must equal net_total.")
    errors += _check_equal((credit_total or Decimal("0.00")) - (net_total or Decimal("0.00")), variance_total, "credit_total minus net_total must equal variance_total.")
    shortfall_sum = sum(max(Decimal("0.00"), -(_num(row["variance"]) or Decimal("0.00"))) for row in rows)
    errors += _check_equal(shortfall_sum, shortfall_total, "shortfall_total must equal the sum of positive credit shortfalls.")
    errors += _check_sorted(rows, "rma_id")
    return errors


def _runtime_fsc(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"shipment_id", "carrier", "week", "diesel_price", "linehaul", "bracket_pct", "allowed_fsc", "billed_fsc", "overage", "status"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["shipment_id"]) is None or _text_value(row["carrier"]) is None:
            return [f"FIX: rows[{index}] needs a shipment id and a carrier."]
        errors += _check_iso_field(row, "week", index)
        if _nonneg(row["diesel_price"]) is None or _nonneg(row["linehaul"]) is None or _nonneg(row["billed_fsc"]) is None or _nonneg(row["overage"]) is None:
            return [f"FIX: rows[{index}] needs valid cent amounts."]
        if _pct_value(row["bracket_pct"]) is None:
            return [f"FIX: rows[{index}].bracket_pct must be a percentage."]
        allowed = _nonneg(row["allowed_fsc"])
        billed = _nonneg(row["billed_fsc"])
        overage = _nonneg(row["overage"])
        if allowed is None or billed is None or overage is None:
            return [f"FIX: rows[{index}] needs valid cent amounts."]
        status = row["status"]
        if not isinstance(status, str) or status not in {"overbilled", "within_contract", "missing_index", "missing_bracket"}:
            return ["FIX: row status is not a known fuel-surcharge status."]
        if status in {"missing_index", "missing_bracket"}:
            if allowed != 0 or overage != 0:
                return ["FIX: a missing index or bracket row has no allowed surcharge or overage."]
        elif overage != max(Decimal("0.00"), billed - allowed):
            return [f"FIX: rows[{index}].overage must be the billed amount above the allowed surcharge."]
        if status == "overbilled" and overage <= 0:
            return ["FIX: an overbilled row needs a positive overage."]
        if status == "within_contract" and overage != 0:
            return ["FIX: a within-contract row cannot carry an overage."]
    total_keys = {"shipment_count", "linehaul_total", "allowed_fsc_total", "billed_fsc_total", "overage_total", "overbilled_count", "missing_index_count"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["shipment_count"]) != len(rows):
        return ["FIX: totals.shipment_count must equal the number of rows."]
    errors += _check_equal(_row_sum(rows, "linehaul"), _total_num(totals, "linehaul_total"), "linehaul_total must equal the sum of linehaul amounts.")
    errors += _check_equal(_row_sum(rows, "allowed_fsc"), _total_num(totals, "allowed_fsc_total"), "allowed_fsc_total must equal the sum of allowed surcharges.")
    errors += _check_equal(_row_sum(rows, "billed_fsc"), _total_num(totals, "billed_fsc_total"), "billed_fsc_total must equal the sum of billed surcharges.")
    errors += _check_equal(_row_sum(rows, "overage"), _total_num(totals, "overage_total"), "overage_total must equal the sum of overages.")
    errors += _check_count(totals["overbilled_count"], sum(1 for row in rows if row["status"] == "overbilled"), "overbilled_count must equal the number of overbilled rows.")
    errors += _check_count(totals["missing_index_count"], sum(1 for row in rows if row["status"] == "missing_index"), "missing_index_count must equal the number of missing-index rows.")
    errors += _check_sorted(rows, "shipment_id")
    return errors


def _runtime_royalty(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"deal_id", "licensee", "royalty_pct", "units", "gross_sales", "earned_royalty", "opening_unrecouped", "applied_to_recoup", "incremental_payable", "ending_unrecouped", "status"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["deal_id"]) is None or _text_value(row["licensee"]) is None:
            return [f"FIX: rows[{index}] needs a deal id and a licensee."]
        if _pct_value(row["royalty_pct"]) is None:
            return [f"FIX: rows[{index}].royalty_pct must be a percentage."]
        if _int_value(row["units"]) is None or _int_value(row["units"]) < 0:
            return [f"FIX: rows[{index}].units must be a non-negative whole number."]
        gross = _nonneg(row["gross_sales"])
        earned = _nonneg(row["earned_royalty"])
        opening = _nonneg(row["opening_unrecouped"])
        applied = _nonneg(row["applied_to_recoup"])
        payable = _nonneg(row["incremental_payable"])
        ending = _nonneg(row["ending_unrecouped"])
        if None in (gross, earned, opening, applied, payable, ending):
            return [f"FIX: rows[{index}] needs valid cent amounts."]
        if earned != applied + payable:
            return [f"FIX: rows[{index}].earned_royalty must equal applied_to_recoup plus incremental_payable."]
        if ending != opening - applied:
            return [f"FIX: rows[{index}].ending_unrecouped must equal opening_unrecouped minus applied_to_recoup."]
        if applied > opening or applied > earned:
            return [f"FIX: rows[{index}].applied_to_recoup cannot exceed the opening balance or earned royalty."]
        expected_status = "payable" if payable > 0 else "recouping" if ending > 0 else "fully_recouped"
        if row["status"] != expected_status:
            return ["FIX: row status must match the payable and ending balances."]
    total_keys = {"deal_count", "gross_sales_total", "earned_total", "applied_total", "payable_total", "opening_unrecouped_total", "ending_unrecouped_total"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["deal_count"]) != len(rows):
        return ["FIX: totals.deal_count must equal the number of rows."]
    earned_total = _total_num(totals, "earned_total")
    applied_total = _total_num(totals, "applied_total")
    payable_total = _total_num(totals, "payable_total")
    opening_total = _total_num(totals, "opening_unrecouped_total")
    ending_total = _total_num(totals, "ending_unrecouped_total")
    errors += _check_equal(_row_sum(rows, "gross_sales"), _total_num(totals, "gross_sales_total"), "gross_sales_total must equal the sum of gross sales.")
    errors += _check_equal(_row_sum(rows, "earned_royalty"), earned_total, "earned_total must equal the sum of earned royalties.")
    errors += _check_equal(_row_sum(rows, "applied_to_recoup"), applied_total, "applied_total must equal the sum of recouped royalties.")
    errors += _check_equal(_row_sum(rows, "incremental_payable"), payable_total, "payable_total must equal the sum of incremental payables.")
    errors += _check_equal(_row_sum(rows, "opening_unrecouped"), opening_total, "opening_unrecouped_total must equal the sum of opening balances.")
    errors += _check_equal(_row_sum(rows, "ending_unrecouped"), ending_total, "ending_unrecouped_total must equal the sum of ending balances.")
    errors += _check_equal((applied_total or Decimal("0.00")) + (payable_total or Decimal("0.00")), earned_total, "earned_total must equal applied_total plus payable_total.")
    errors += _check_equal((opening_total or Decimal("0.00")) - (applied_total or Decimal("0.00")), ending_total, "ending_unrecouped_total must equal opening_unrecouped_total minus applied_total.")
    errors += _check_sorted(rows, "deal_id")
    return errors


def _runtime_mdf(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    keys = {"claim_id", "program_id", "ad_type", "spend", "eligible", "coop_pct", "approved_request", "approved_amount", "shortfall", "status"}
    errors: list[str] = []
    for index, row in enumerate(rows):
        errors += _row_keys(row, keys, index)
        if errors:
            return errors
        if _text_value(row["claim_id"]) is None or _text_value(row["program_id"]) is None or _text_value(row["ad_type"]) is None:
            return [f"FIX: rows[{index}] needs a claim id, program, and ad type."]
        if _nonneg(row["spend"]) is None:
            return [f"FIX: rows[{index}].spend must be a non-negative cent amount."]
        if not isinstance(row["eligible"], bool):
            return ["FIX: row eligible must be a boolean."]
        coop = _pct_value(row["coop_pct"])
        request = _nonneg(row["approved_request"])
        approved = _nonneg(row["approved_amount"])
        shortfall = _nonneg(row["shortfall"])
        if coop is None or request is None or approved is None or shortfall is None:
            return [f"FIX: rows[{index}] needs a co-op percentage and valid cent amounts."]
        if not isinstance(row["status"], str) or row["status"] not in {"approved", "pool_capped", "ineligible_type"}:
            return ["FIX: row status is not a known MDF claim status."]
        if not row["eligible"]:
            if row["status"] != "ineligible_type" or request != 0 or approved != 0 or shortfall != 0:
                return ["FIX: an ineligible claim must be ineligible_type with zero approved amounts."]
        else:
            expected_request = (_nonneg(row["spend"]) * coop / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
            if request != expected_request:
                return [f"FIX: rows[{index}].approved_request must equal spend times coop_pct."]
            if approved > request or shortfall != request - approved:
                return ["FIX: a claim shortfall must equal the approved request minus the approved amount."]
            expected_status = "approved" if shortfall == 0 else "pool_capped"
            if row["status"] != expected_status:
                return ["FIX: an eligible claim status must match its shortfall."]
    total_keys = {"claim_count", "spend_total", "approved_request_total", "approved_total", "shortfall_total", "ending_pool_total", "earned_accrual_total", "prior_claims_total"}
    errors += _total_keys(totals, total_keys)
    if errors:
        return errors
    if _int_value(totals["claim_count"]) != len(rows):
        return ["FIX: totals.claim_count must equal the number of rows."]
    request_total = _total_num(totals, "approved_request_total")
    approved_total = _total_num(totals, "approved_total")
    shortfall_total = _total_num(totals, "shortfall_total")
    ending = _total_num(totals, "ending_pool_total")
    earned = _total_num(totals, "earned_accrual_total")
    prior = _total_num(totals, "prior_claims_total")
    errors += _check_equal(_row_sum(rows, "spend"), _total_num(totals, "spend_total"), "spend_total must equal the sum of claim spend.")
    errors += _check_equal(_row_sum(rows, "approved_request"), request_total, "approved_request_total must equal the sum of eligible requests.")
    errors += _check_equal(_row_sum(rows, "approved_amount"), approved_total, "approved_total must equal the sum of approved amounts.")
    errors += _check_equal(_row_sum(rows, "shortfall"), shortfall_total, "shortfall_total must equal the sum of claim shortfalls.")
    errors += _check_equal((request_total or Decimal("0.00")) - (approved_total or Decimal("0.00")), shortfall_total, "approved_request_total minus approved_total must equal shortfall_total.")
    errors += _check_equal((prior or Decimal("0.00")) + (approved_total or Decimal("0.00")) + (ending or Decimal("0.00")), earned, "prior claims plus approved amounts plus ending pool must equal earned accrual.")
    errors += _check_sorted(rows, "claim_id")
    return errors


VALIDATORS = {
    "fin-ap-factoring-noa-routing": _runtime_factoring,
    "fin-ap-interco-ap-mirror-diff": _runtime_interco,
    "fin-ap-recurring-saas-escalate": _runtime_saas,
    "fin-ap-wire-bank-change-hold": _runtime_wire,
    "fin-ap-aging-buckets-dpo-calc": _runtime_aging,
    "fin-ap-unclaimed-escheat-state": _runtime_escheat,
    "fin-ap-rma-restocking-fee-tie": _runtime_rma,
    "fin-ap-ltl-fuel-surcharge-audit": _runtime_fsc,
    "fin-ap-royalty-min-guarantee": _runtime_royalty,
    "fin-ap-coop-mdf-claim-verify": _runtime_mdf,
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
        return ["FIX: task_id must be one of the ten supported AP task ids."]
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
        left_amount = _num(left)
        right_amount = _num(right)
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


def _grade_factoring(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-factoring-noa-routing")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _num(totals["factor_total"]) + _num(totals["vendor_total"]) != _num(totals["invoice_total"]):
        return ["FIX: The factoring totals must tie."]
    return []


def _grade_interco(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-interco-ap-mirror-diff")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _num(totals["ap_total"]) - _num(totals["ar_usd_total"]) != _num(totals["net_diff"]):
        return ["FIX: The intercompany totals must tie."]
    return []


def _grade_saas(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-recurring-saas-escalate")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _total_num(totals, "overcharge_total") != _row_sum(expected["rows"], "overcharge"):  # type: ignore[arg-type]
        return ["FIX: The SaaS overcharge total must tie to its rows."]
    return []


def _grade_wire(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-wire-bank-change-hold")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _num(totals["held_amount"]) + _num(totals["released_amount"]) != _num(totals["total_amount"]):
        return ["FIX: The bank-change hold totals must tie."]
    return []


def _grade_aging(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-aging-buckets-dpo-calc")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    bucket_sum = sum((_num(totals[field]) for field in ("current", "days_1_30", "days_31_60", "days_61_90", "days_90_plus")), Decimal("0.00"))
    if bucket_sum != _num(totals["total_ap"]):
        return ["FIX: The aging buckets must tie to total AP."]
    return []


def _grade_escheat(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-unclaimed-escheat-state")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _num(totals["remit_amount"]) + _num(totals["due_diligence_amount"]) + _num(totals["active_amount"]) != _num(totals["total_amount"]):
        return ["FIX: The escheat status totals must tie."]
    return []


def _grade_rma(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-rma-restocking-fee-tie")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _num(totals["gross_total"]) - _num(totals["fee_total"]) - _num(totals["freight_total"]) != _num(totals["net_total"]):
        return ["FIX: The RMA net recovery totals must tie."]
    return []


def _grade_fsc(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-ltl-fuel-surcharge-audit")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _total_num(totals, "overage_total") != _row_sum(expected["rows"], "overage"):  # type: ignore[arg-type]
        return ["FIX: The fuel-surcharge overage total must tie to its rows."]
    return []


def _grade_royalty(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-royalty-min-guarantee")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _num(totals["applied_total"]) + _num(totals["payable_total"]) != _num(totals["earned_total"]):
        return ["FIX: The royalty earned total must tie."]
    return []


def _grade_mdf(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-ap-coop-mdf-claim-verify")
    if errors:
        return errors
    totals = expected["totals"]
    assert isinstance(totals, dict)
    if _num(totals["prior_claims_total"]) + _num(totals["approved_total"]) + _num(totals["ending_pool_total"]) != _num(totals["earned_accrual_total"]):
        return ["FIX: The MDF pool totals must tie."]
    return []


GRADERS = {
    "fin-ap-factoring-noa-routing": _grade_factoring,
    "fin-ap-interco-ap-mirror-diff": _grade_interco,
    "fin-ap-recurring-saas-escalate": _grade_saas,
    "fin-ap-wire-bank-change-hold": _grade_wire,
    "fin-ap-aging-buckets-dpo-calc": _grade_aging,
    "fin-ap-unclaimed-escheat-state": _grade_escheat,
    "fin-ap-rma-restocking-fee-tie": _grade_rma,
    "fin-ap-ltl-fuel-surcharge-audit": _grade_fsc,
    "fin-ap-royalty-min-guarantee": _grade_royalty,
    "fin-ap-coop-mdf-claim-verify": _grade_mdf,
}


def _case_card(case: dict[str, object]) -> dict[str, object]:
    raw = case.get("input")
    if not isinstance(raw, str) or not raw.strip():
        raise CardError("the case has no card input")
    card = json.loads(raw)
    if not isinstance(card, dict):
        raise CardError("the case card must be one JSON object")
    return card


def check_grade(case: dict[str, object], output: str) -> list[str]:
    errors = check_runtime("", output)
    if errors:
        return errors
    task_id = case.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return ["FIX: The case task_id must be one of the ten supported AP task ids."]
    try:
        card = _case_card(case)
        expected = json.loads(render(json.dumps(card, ensure_ascii=False)))
    except (CardError, ValueError):
        return ["FIX: The case input card could not be solved."]
    if expected.get("task_id") != task_id:
        return ["FIX: The case input card task_id must match the case task_id."]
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
