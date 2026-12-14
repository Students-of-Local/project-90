#!/usr/bin/env python3
"""Deterministic renderer for the fin-ap-factoring-noa-routing Project 90 skill.

The student copies one flat AP task card. This renderer dispatches on task_id and owns
every AP rule: payee overrides, intercompany pairing, CPI caps, bank-change holds,
aging and DPO, escheat dormancy, RMA net recovery, LTL fuel surcharge tiers, royalty
recoupment, and co-op MDF ceilings.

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
    if not isinstance(records, list) or not all(isinstance(item, str) for item in records):
        raise CardError("records must be a non-empty array of strings")
    clean_params: list[str] = []
    clean_records: list[str] = list(records)
    seen_records = {r.strip() for r in clean_records if r.strip()}
    for item in params:
        s = item.strip()
        if not s:
            continue
        if "|" in s:
            if s not in seen_records:
                clean_records.append(s)
                seen_records.add(s)
        else:
            clean_params.append(s)
    if not clean_records:
        raise CardError("records must be a non-empty array of strings")
    card = {**card, "params": clean_params, "records": clean_records}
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
