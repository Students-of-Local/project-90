#!/usr/bin/env python3
"""Two-layer checker for twenty real-estate property copier cards.

Layer 1, runtime: reads only the case brief, recomputes the whole result with the same Decimal rules,
and compares every copied field, count, id, total and tie-out. It never reads the expected answer.
Layer 2, grade: one dedicated strict comparison per task plus tie-out invariant checks.
Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

TASK_IDS = (
    "gov-re-mortgage-amort-extra-prin",
    "gov-re-movein-proration-calc",
    "gov-re-moveout-final-ledger",
    "gov-re-multifamily-closing-credits",
    "gov-re-nnn-cpi-escalation-sched",
    "gov-re-owner-distribution-stmt",
    "gov-re-parcel-locker-aging-log",
    "gov-re-parking-decal-tow-audit",
    "gov-re-parking-stall-ratio-audit",
    "gov-re-parts-truckstock-reorder",
    "gov-re-pay-or-quit-notice-bal",
    "gov-re-payoff-perdiem-cutoff",
    "gov-re-pest-treatment-notice",
    "gov-re-pha-utility-allowance-chk",
    "gov-re-pm-hvac-elevator-ics",
    "gov-re-pm-mgmt-fee-invoice",
    "gov-re-pmi-80-78-ltv-date",
    "gov-re-pool-chem-health-code",
    "gov-re-portal-ach-fee-tieout",
    "gov-re-portfolio-walt-rollover",
)

CUES = {
    "gov-re-mortgage-amort-extra-prin": "Mortgage extra principal",
    "gov-re-movein-proration-calc": "Move-in proration calc",
    "gov-re-moveout-final-ledger": "Move-out final ledger",
    "gov-re-multifamily-closing-credits": "Multifamily closing credits",
    "gov-re-nnn-cpi-escalation-sched": "NNN CPI escalation",
    "gov-re-owner-distribution-stmt": "Owner distribution statement",
    "gov-re-parcel-locker-aging-log": "Parcel locker aging log",
    "gov-re-parking-decal-tow-audit": "Parking decal tow audit",
    "gov-re-parking-stall-ratio-audit": "Parking stall ratio audit",
    "gov-re-parts-truckstock-reorder": "Parts truckstock reorder",
    "gov-re-pay-or-quit-notice-bal": "Pay or quit notice",
    "gov-re-payoff-perdiem-cutoff": "Payoff per diem",
    "gov-re-pest-treatment-notice": "Pest treatment notice",
    "gov-re-pha-utility-allowance-chk": "PHA utility allowance",
    "gov-re-pm-hvac-elevator-ics": "PM HVAC elevator ICS",
    "gov-re-pm-mgmt-fee-invoice": "PM management fee invoice",
    "gov-re-pmi-80-78-ltv-date": "PMI 80 78 LTV",
    "gov-re-pool-chem-health-code": "Pool chem health code",
    "gov-re-portal-ach-fee-tieout": "Portal ACH fee tieout",
    "gov-re-portfolio-walt-rollover": "Portfolio WALT rollover",
}

SIGNATURE = {
    "gov-re-mortgage-amort-extra-prin": ("entity", "date", "note", "loans"),
    "gov-re-movein-proration-calc": ("entity", "date", "proration", "leases"),
    "gov-re-moveout-final-ledger": ("entity", "date", "ledger", "tenancies"),
    "gov-re-multifamily-closing-credits": ("entity", "date", "closing", "units"),
    "gov-re-nnn-cpi-escalation-sched": ("entity", "date", "cpi", "spaces"),
    "gov-re-owner-distribution-stmt": ("entity", "date", "waterfall", "owners"),
    "gov-re-parcel-locker-aging-log": ("entity", "date", "policy", "parcels"),
    "gov-re-parking-decal-tow-audit": ("entity", "date", "permits", "patrol"),
    "gov-re-parking-stall-ratio-audit": ("entity", "date", "stalls", "tenants"),
    "gov-re-parts-truckstock-reorder": ("entity", "date", "reorder", "skus"),
    "gov-re-pay-or-quit-notice-bal": ("entity", "date", "notice", "charges"),
    "gov-re-payoff-perdiem-cutoff": ("entity", "date", "wire", "mortgages"),
    "gov-re-pest-treatment-notice": ("entity", "date", "treatment", "slots"),
    "gov-re-pha-utility-allowance-chk": ("entity", "date", "allowance", "buildings"),
    "gov-re-pm-hvac-elevator-ics": ("entity", "date", "schedule", "assets"),
    "gov-re-pm-mgmt-fee-invoice": ("entity", "date", "agreement", "receipts"),
    "gov-re-pmi-80-78-ltv-date": ("entity", "date", "rules", "homes"),
    "gov-re-pool-chem-health-code": ("entity", "date", "bounds", "logs"),
    "gov-re-portal-ach-fee-tieout": ("entity", "date", "gateway", "batches"),
    "gov-re-portfolio-walt-rollover": ("entity", "date", "basis", "portfolio"),
}

SECTIONS = {
    "gov-re-mortgage-amort-extra-prin": ("note", "loans", "totals", "counts"),
    "gov-re-movein-proration-calc": ("proration", "leases", "totals", "counts"),
    "gov-re-moveout-final-ledger": ("ledger", "tenancies", "totals", "counts"),
    "gov-re-multifamily-closing-credits": ("closing", "units", "totals", "counts"),
    "gov-re-nnn-cpi-escalation-sched": ("cpi", "spaces", "totals", "counts"),
    "gov-re-owner-distribution-stmt": ("waterfall", "owners", "totals", "counts"),
    "gov-re-parcel-locker-aging-log": ("policy", "parcels", "counts"),
    "gov-re-parking-decal-tow-audit": ("permits", "patrol", "counts"),
    "gov-re-parking-stall-ratio-audit": ("stalls", "tenants", "totals", "counts"),
    "gov-re-parts-truckstock-reorder": ("reorder", "skus", "totals", "counts"),
    "gov-re-pay-or-quit-notice-bal": ("notice", "charges", "totals", "counts"),
    "gov-re-payoff-perdiem-cutoff": ("wire", "mortgages", "totals", "counts"),
    "gov-re-pest-treatment-notice": ("treatment", "slots", "counts"),
    "gov-re-pha-utility-allowance-chk": ("allowance", "buildings", "totals", "counts"),
    "gov-re-pm-hvac-elevator-ics": ("schedule", "assets", "events", "counts"),
    "gov-re-pm-mgmt-fee-invoice": ("agreement", "receipts", "totals", "counts"),
    "gov-re-pmi-80-78-ltv-date": ("rules", "homes", "counts"),
    "gov-re-pool-chem-health-code": ("bounds", "logs", "counts"),
    "gov-re-portal-ach-fee-tieout": ("gateway", "batches", "totals", "counts"),
    "gov-re-portfolio-walt-rollover": ("basis", "portfolio", "rollover", "totals", "counts"),
}

ZERO = Decimal(0)
CENT = Decimal("0.01")


class SkillError(Exception):
    """A card that cannot be rendered exactly."""


def _fail(message):
    raise SkillError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


def _clean(raw):
    line = str(raw).strip()
    while line[:2] in ("- ", "* ", "+ ", "\u2022 "):
        line = line[2:].strip()
    return line


def _split_pair(part):
    marks = [i for i in (part.find(":"), part.find("=")) if i > 0]
    if not marks:
        return None
    cut = min(marks)
    return part[:cut].strip(), part[cut + 1 :].strip()


def _dec(raw, label, default=None):
    if raw is None:
        if default is not None:
            return Decimal(default)
        _fail("missing " + label)
    match = re.search(r"-?\d+(?:\.\d+)?", str(raw).replace(",", ""))
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label, default=None):
    if raw is None:
        if default is not None:
            return int(default)
        _fail("missing " + label)
    match = re.search(r"-?\d+", str(raw))
    if match is None:
        _fail("bad " + label)
    return int(match.group(0))


def _q(value, places=2):
    quant = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quant, rounding=ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return format(out, "f")


def _money(value):
    return _q(value, 2)


def _pct(value):
    return _q(value, 2)


def _iso(text, label):
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        _fail("bad " + label)


def _iso_rel(text, base, label):
    raw = str(text).strip()
    if re.fullmatch(r"\d{2}-\d{2}", raw):
        raw = str(base.year) + "-" + raw
    return _iso(raw, label)


def _add_months(day, months):
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _dt(raw, base):
    text = str(raw).strip()
    if "T" in text:
        head, tail = text.split("T", 1)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", head):
            return datetime.fromisoformat(text.replace("Z", ""))
        return datetime.fromisoformat(str(base.year) + "-" + text.replace("Z", ""))
    return datetime.fromisoformat(base.isoformat() + "T" + text)


def _fmt_dt(value):
    return value.strftime("%Y-%m-%dT%H:%M")


def _csv(text):
    return [part.strip() for part in str(text).split(",") if part.strip()]


def _kv(text):
    out = {}
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        pair = _split_pair(part)
        if pair is None:
            _fail("bad parameter")
        out[_norm(pair[0])] = pair[1].strip()
    return out


def _param(params, name):
    value = params.get(_norm(name))
    if value is None:
        _fail("missing " + name)
    return value


def _finish(task_id, body):
    body = dict(body)
    body["task_id"] = task_id
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    body["proof"] = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]
    return body


class Doc:
    """Parsed key/value lines from one copier card."""

    def __init__(self, body):
        self.values = {}
        self.text = []
        self.header = None
        self.cue = None
        for raw in body:
            line = _clean(raw)
            if not line:
                continue
            parts = [part.strip() for part in line.split("|") if part.strip()]
            if len(parts) >= 2:
                for part in parts:
                    pair = _split_pair(part)
                    if pair is not None and _norm(pair[0]) == "date":
                        others = [item for item in parts if item != part]
                        if others and _split_pair(others[0]) is None:
                            self.header = others[0].strip()
                        break
            for part in parts:
                pair = _split_pair(part)
                if pair is None:
                    self.text.append(part)
                    continue
                key, val = pair
                name = _norm(key)
                if name in ("task", "task id"):
                    self.cue = val.strip()
                    continue
                self.values.setdefault(name, []).append(val.strip())

    def get(self, *names, **kwargs):
        for name in names:
            key = _norm(name)
            if key in self.values:
                return self.values[key][0]
        return kwargs.get("default")

    def require(self, name):
        value = self.get(name)
        if value is None:
            _fail("missing " + name)
        return value

    def records(self, name):
        values = self.values.get(_norm(name))
        if not values:
            _fail("missing " + name)
        out = []
        for value in values:
            out.extend(part.strip() for part in value.split(";") if part.strip())
        return out


def _entity(doc):
    value = doc.get("entity")
    if value is not None:
        return value.strip()
    if doc.header:
        return doc.header.strip()
    _fail("missing Entity")


def _day(doc):
    return _iso(doc.require("date"), "Date")


def _rows(text, width, label):
    parts = text.split()
    if len(parts) != width:
        _fail("bad " + label)
    return parts


def _cents(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _ceil_div(value, divisor):
    return -((-value) // divisor)


# ---------------------------------------------------------------- 1. mortgage amortization


def _solve_mortgage(doc):
    params = _kv(doc.require("note"))
    rate = _dec(_param(params, "rate"), "rate")
    term = _int(_param(params, "term"), "term")
    extra = _dec(_param(params, "extra"), "extra")
    if rate < ZERO or term <= 0 or extra < ZERO:
        _fail("bad note")
    start = _day(doc)
    monthly_rate = rate / Decimal(100) / Decimal(12)
    rows = []
    total_principal = ZERO
    total_interest = ZERO
    total_extra = ZERO
    total_paid = ZERO
    for record in doc.records("loans"):
        loan, principal_text = _rows(record, 2, "loan record")
        principal = _dec(principal_text, "principal")
        if principal <= ZERO:
            _fail("bad principal")
        if monthly_rate == ZERO:
            payment = principal / Decimal(term)
        else:
            payment = principal * monthly_rate / (Decimal(1) - (Decimal(1) + monthly_rate) ** (-term))
        payment = _cents(payment)
        balance = principal
        month = 0
        interest_paid = ZERO
        extra_paid = ZERO
        paid = ZERO
        final_payment = ZERO
        while balance > ZERO and month < term:
            month += 1
            interest = _cents(balance * monthly_rate)
            if month == term or balance + interest <= payment:
                principal_paid = balance
                pay = interest + balance
                extra_this = ZERO
                balance = ZERO
            else:
                principal_paid = payment - interest
                if principal_paid <= ZERO:
                    _fail("payment cannot amortize")
                extra_this = min(extra, balance - principal_paid)
                if extra_this < ZERO:
                    extra_this = ZERO
                balance = balance - principal_paid - extra_this
                pay = payment
            interest_paid += interest
            extra_paid += extra_this
            paid += pay + extra_this
            final_payment = pay
        if balance != ZERO:
            _fail("loan does not amortize")
        payoff = _add_months(start, month)
        rows.append(
            {
                "loan": loan,
                "principal": _money(principal),
                "payment": _money(payment),
                "months": month,
                "payoff_date": payoff.isoformat(),
                "total_interest": _money(interest_paid),
                "extra_principal": _money(extra_paid),
                "final_payment": _money(final_payment),
            }
        )
        total_principal += principal
        total_interest += interest_paid
        total_extra += extra_paid
        total_paid += paid
    totals = {
        "principal": _money(total_principal),
        "interest": _money(total_interest),
        "extra_principal": _money(total_extra),
        "paid": _money(total_paid),
    }
    counts = {
        "loans": len(rows),
        "all_zero": all(row["months"] > 0 for row in rows),
        "total_months": sum(row["months"] for row in rows),
        "within_term": all(row["months"] <= term for row in rows),
    }
    tie = {
        "principal_sum": _cents(total_principal) == sum(_dec(row["principal"], "p") for row in rows),
        "paid_identity": _cents(total_paid) == _cents(total_principal + total_interest),
        "all_balances_zero": counts["all_zero"] and counts["within_term"],
        "interest_nonnegative": total_interest >= ZERO,
    }
    return _finish(
        "gov-re-mortgage-amort-extra-prin",
        {"entity": _entity(doc), "date": start.isoformat(), "note": {"rate": _pct(rate), "term": term, "extra": _money(extra)},
         "loans": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 2. move-in proration


def _solve_movein(doc):
    params = _kv(doc.require("proration"))
    rent = _dec(_param(params, "rent"), "rent")
    method = _param(params, "method").strip().lower()
    pet = _dec(_param(params, "pet"), "pet")
    parking = _dec(_param(params, "parking"), "parking")
    if rent <= ZERO or method not in ("actual", "30"):
        _fail("bad proration")
    base_day = _day(doc)
    rows = []
    totals = {"rent": ZERO, "pet": ZERO, "parking": ZERO, "total": ZERO}
    for record in doc.records("leases"):
        lease, move_text = _rows(record, 2, "lease record")
        move = _iso(move_text, "move-in")
        days_in_month = calendar.monthrange(move.year, move.month)[1]
        charged_days = days_in_month - move.day + 1
        basis = days_in_month if method == "actual" else 30
        if method == "30":
            charged_days = min(charged_days, 30)
        factor = Decimal(charged_days) / Decimal(basis)
        rent_charge = _cents(rent * factor)
        pet_charge = _cents(pet * factor)
        parking_charge = _cents(parking * factor)
        total = rent_charge + pet_charge + parking_charge
        rows.append(
            {
                "lease": lease,
                "move_in": move.isoformat(),
                "days_charged": charged_days,
                "basis_days": basis,
                "rent": _money(rent_charge),
                "pet": _money(pet_charge),
                "parking": _money(parking_charge),
                "total": _money(total),
            }
        )
        totals["rent"] += rent_charge
        totals["pet"] += pet_charge
        totals["parking"] += parking_charge
        totals["total"] += total
    totals = {key: _money(value) for key, value in totals.items()}
    counts = {"leases": len(rows), "actual": method == "actual", "basis_days": 0 if not rows else rows[0]["basis_days"]}
    tie = {
        "components_sum": all(_cents(_dec(row["total"], "t")) == _cents(_dec(row["rent"], "r") + _dec(row["pet"], "p") + _dec(row["parking"], "k")) for row in rows),
        "totals_match": _cents(_dec(totals["total"], "t")) == _cents(sum(_dec(row["total"], "t") for row in rows)),
        "days_within_month": all(1 <= row["days_charged"] <= row["basis_days"] for row in rows),
    }
    return _finish(
        "gov-re-movein-proration-calc",
        {"entity": _entity(doc), "date": base_day.isoformat(),
         "proration": {"rent": _money(rent), "method": method, "pet": _money(pet), "parking": _money(parking)},
         "leases": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 3. move-out final ledger


def _solve_moveout(doc):
    params = _kv(doc.require("ledger"))
    deposit = _dec(_param(params, "deposit"), "deposit")
    method = _param(params, "method").strip().lower()
    if deposit < ZERO or method not in ("actual", "30"):
        _fail("bad ledger")
    notice_day = _day(doc)
    rows = []
    totals = {"prorated": ZERO, "unpaid": ZERO, "cleaning": ZERO, "repair": ZERO,
              "charges": ZERO, "deposit": ZERO, "refund": ZERO, "collections": ZERO}
    for record in doc.records("tenancies"):
        tenant, move_text, rent_text, unpaid_text, clean_text, repair_text = _rows(record, 6, "tenancy record")
        move = _iso(move_text, "move-out")
        rent = _dec(rent_text, "rent")
        unpaid = _dec(unpaid_text, "unpaid")
        cleaning = _dec(clean_text, "cleaning")
        repair = _dec(repair_text, "repair")
        days_in_month = calendar.monthrange(move.year, move.month)[1]
        basis = days_in_month if method == "actual" else 30
        occupied = move.day if method == "actual" else min(move.day, 30)
        prorated = _cents(rent * Decimal(occupied) / Decimal(basis))
        charges = prorated + unpaid + cleaning + repair
        balance = deposit - charges
        refund = balance if balance > ZERO else ZERO
        collections = -balance if balance < ZERO else ZERO
        rows.append(
            {
                "tenant": tenant,
                "move_out": move.isoformat(),
                "prorated_rent": _money(prorated),
                "unpaid_rent": _money(unpaid),
                "cleaning": _money(cleaning),
                "repair": _money(repair),
                "charges": _money(charges),
                "deposit": _money(deposit),
                "refund": _money(refund),
                "collections": _money(collections),
            }
        )
        totals["prorated"] += prorated
        totals["unpaid"] += unpaid
        totals["cleaning"] += cleaning
        totals["repair"] += repair
        totals["charges"] += charges
        totals["deposit"] += deposit
        totals["refund"] += refund
        totals["collections"] += collections
    totals = {key: _money(value) for key, value in totals.items()}
    counts = {"tenancies": len(rows), "refunds": sum(1 for row in rows if _dec(row["refund"], "r") > ZERO),
              "collections": sum(1 for row in rows if _dec(row["collections"], "c") > ZERO)}
    tie = {
        "charges_sum": _cents(_dec(totals["charges"], "t")) == _cents(sum(_dec(row["charges"], "c") for row in rows)),
        "deposit_identity": all(_cents(_dec(row["charges"], "c")) == _cents(_dec(row["deposit"], "d") + _dec(row["collections"], "c") - _dec(row["refund"], "r")) for row in rows),
        "refund_or_collections": all(_dec(row["refund"], "r") == ZERO or _dec(row["collections"], "c") == ZERO for row in rows),
    }
    return _finish(
        "gov-re-moveout-final-ledger",
        {"entity": _entity(doc), "date": notice_day.isoformat(),
         "ledger": {"deposit": _money(deposit), "method": method},
         "tenancies": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 4. multifamily closing credits


def _solve_closing(doc):
    params = _kv(doc.require("closing"))
    method = _param(params, "method").strip().lower()
    if method not in ("actual", "30"):
        _fail("bad closing")
    closing_day = _day(doc)
    days_in_month = calendar.monthrange(closing_day.year, closing_day.month)[1]
    buyer_days = days_in_month - closing_day.day
    basis = days_in_month if method == "actual" else 30
    rows = []
    totals = {"prorated": ZERO, "deposits": ZERO, "pet": ZERO, "credit": ZERO}
    for record in doc.records("units"):
        unit, rent_text, deposit_text, pet_text = _rows(record, 4, "unit record")
        rent = _dec(rent_text, "rent")
        deposit = _dec(deposit_text, "deposit")
        pet = _dec(pet_text, "pet")
        prorated = _cents(rent * Decimal(buyer_days) / Decimal(basis))
        credit = prorated + deposit + pet
        rows.append(
            {
                "unit": unit,
                "rent": _money(rent),
                "buyer_days": buyer_days,
                "prorated_rent": _money(prorated),
                "deposit": _money(deposit),
                "pet_deposit": _money(pet),
                "total_credit": _money(credit),
            }
        )
        totals["prorated"] += prorated
        totals["deposits"] += deposit
        totals["pet"] += pet
        totals["credit"] += credit
    totals = {key: _money(value) for key, value in totals.items()}
    counts = {"units": len(rows), "closing_day": closing_day.day, "buyer_days": buyer_days}
    tie = {
        "credit_sum": _cents(_dec(totals["credit"], "t")) == _cents(sum(_dec(row["total_credit"], "c") for row in rows)),
        "deposit_sum": _cents(_dec(totals["deposits"], "d")) == _cents(sum(_dec(row["deposit"], "d") for row in rows)),
        "days_math": buyer_days == days_in_month - closing_day.day,
    }
    return _finish(
        "gov-re-multifamily-closing-credits",
        {"entity": _entity(doc), "date": closing_day.isoformat(),
         "closing": {"method": method, "month_days": days_in_month},
         "units": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 5. NNN CPI escalation


def _solve_cpi(doc):
    params = _kv(doc.require("cpi"))
    floor = _dec(_param(params, "floor"), "floor")
    cap = _dec(_param(params, "cap"), "cap")
    series = [_dec(text, "series") for text in _csv(_param(params, "series"))]
    if floor > cap or not series:
        _fail("bad cpi")
    asof = _day(doc)
    rows = []
    totals = {"annual": ZERO, "final_annual": ZERO}
    for record in doc.records("spaces"):
        space, base_text = _rows(record, 2, "space record")
        base = _dec(base_text, "base")
        monthly = base
        schedule = []
        annual_total = ZERO
        for index in range(len(series) + 1):
            if index == 0:
                applied = ZERO
            else:
                applied = min(max(series[index - 1], floor), cap)
                monthly = monthly * (Decimal(1) + applied / Decimal(100))
            annual = _cents(monthly * Decimal(12))
            schedule.append(
                {
                    "year": index + 1,
                    "cpi_applied": _pct(applied),
                    "monthly": _money(monthly),
                    "annual": _money(annual),
                }
            )
            annual_total += annual
        final_monthly = _cents(monthly)
        rows.append(
            {
                "space": space,
                "base_monthly": _money(base),
                "final_monthly": _money(final_monthly),
                "final_annual": _money(final_monthly * Decimal(12)),
                "total_annual": _money(annual_total),
                "schedule": schedule,
            }
        )
        totals["annual"] += annual_total
        totals["final_annual"] += final_monthly * Decimal(12)
    totals = {key: _money(value) for key, value in totals.items()}
    counts = {"spaces": len(rows), "years": len(series) + 1, "floor": _pct(floor), "cap": _pct(cap)}
    tie = {
        "schedule_sum": all(_cents(_dec(row["total_annual"], "t")) == _cents(sum(_dec(step["annual"], "a") for step in row["schedule"])) for row in rows),
        "cpi_clamped": all(floor <= _dec(step["cpi_applied"], "c") <= cap for row in rows for step in row["schedule"] if step["year"] > 1),
        "final_annual_math": all(_cents(_dec(row["final_annual"], "f")) == _cents(_dec(row["final_monthly"], "m") * Decimal(12)) for row in rows),
    }
    return _finish(
        "gov-re-nnn-cpi-escalation-sched",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "cpi": {"floor": _pct(floor), "cap": _pct(cap), "series": [_pct(item) for item in series]},
         "spaces": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 6. owner distribution


def _solve_owner(doc):
    params = _kv(doc.require("waterfall"))
    noi = _dec(_param(params, "noi"), "noi")
    debt = _dec(_param(params, "debt"), "debt")
    capex = _dec(_param(params, "capex"), "capex")
    reserve = _dec(_param(params, "reserve"), "reserve")
    net = noi - debt - capex - reserve
    asof = _day(doc)
    rows = []
    raw_shares = []
    pct_total = ZERO
    for record in doc.records("owners"):
        owner, pct_text = _rows(record, 2, "owner record")
        pct = _dec(pct_text, "pct")
        pct_total += pct
        raw = net * pct / Decimal(100)
        raw_shares.append([owner, pct, _cents(raw)])
    if pct_total != Decimal(100):
        _fail("owner percentages must sum to 100")
    allocated = sum(item[2] for item in raw_shares)
    residual = _cents(net) - allocated
    if residual != ZERO and raw_shares:
        raw_shares[0][2] += residual
    for owner, pct, share in raw_shares:
        rows.append({"owner": owner, "pct": _pct(pct), "distribution": _money(share)})
    totals = {"noi": _money(noi), "debt": _money(debt), "capex": _money(capex), "reserve": _money(reserve),
              "net": _money(net), "distributed": _money(sum(item[2] for item in raw_shares))}
    counts = {"owners": len(rows), "pct_sum": _pct(pct_total)}
    tie = {
        "pct_sum_100": pct_total == Decimal(100),
        "distribution_sum": _cents(_dec(totals["distributed"], "d")) == _cents(net),
        "net_math": _cents(net) == _cents(noi - debt - capex - reserve),
    }
    return _finish(
        "gov-re-owner-distribution-stmt",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "waterfall": {"noi": _money(noi), "debt": _money(debt), "capex": _money(capex), "reserve": _money(reserve)},
         "owners": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 7. parcel locker aging


def _solve_parcel(doc):
    params = _kv(doc.require("policy"))
    base_day = _day(doc)
    now = _dt(_param(params, "now"), base_day)
    warn = _int(_param(params, "warn"), "warn")
    rts = _int(_param(params, "rts"), "rts")
    if warn <= 0 or rts <= warn:
        _fail("bad policy")
    rows = []
    counts = {"parcels": 0, "none": 0, "reminder_3d": 0, "reminder_7d": 0, "return_to_sender": 0}
    for record in doc.records("parcels"):
        parcel, tracking, unit, stamp_text, lease = _rows(record, 5, "parcel record")
        scanned = _dt(stamp_text, now.date())
        seconds = (now - scanned).total_seconds()
        if seconds < 0:
            _fail("parcel scanned in the future")
        hours = int(seconds // 3600)
        lease_ok = lease.lower() == "active"
        if not lease_ok or hours >= rts:
            action = "return_to_sender"
        elif hours >= 168:
            action = "reminder_7d"
        elif hours >= warn:
            action = "reminder_3d"
        else:
            action = "none"
        rows.append(
            {
                "parcel": parcel,
                "tracking": tracking,
                "unit": unit,
                "hours": hours,
                "lease": lease,
                "lease_ok": lease_ok,
                "action": action,
            }
        )
        counts["parcels"] += 1
        counts[action] += 1
    tie = {
        "counts_sum": sum(counts[key] for key in ("none", "reminder_3d", "reminder_7d", "return_to_sender")) == counts["parcels"],
        "threshold_order": warn < 168 < rts,
        "lease_return": all(row["action"] != "return_to_sender" or (not row["lease_ok"] or row["hours"] >= rts) for row in rows),
    }
    return _finish(
        "gov-re-parcel-locker-aging-log",
        {"entity": _entity(doc), "date": now.date().isoformat(),
         "policy": {"now": _fmt_dt(now), "warn": warn, "rts": rts},
         "parcels": rows, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 8. parking decal tow audit


def _solve_decal(doc):
    params = _kv(doc.require("permits"))
    cap = _int(_param(params, "cap"), "cap")
    grace = _int(_param(params, "grace"), "grace")
    decals = {}
    for item in _csv(_param(params, "decals")):
        if ":" not in item:
            _fail("bad decals")
        unit, count = item.split(":", 1)
        decals[unit.strip()] = _int(count, "decal count")
    asof = _day(doc)
    rows = []
    counts = {"plates": 0, "ok": 0, "over_cap": 0, "expired": 0, "unauthorized": 0,
              "warning": 0, "tow": 0}
    for record in doc.records("patrol"):
        plate, unit, kind, stamp_text = _rows(record, 4, "patrol record")
        stamp = _iso(stamp_text, "stamp")
        age_hours = (asof - stamp).days * 24
        if kind == "R":
            if unit not in decals:
                status = "unauthorized"
            elif decals[unit] > cap:
                status = "over_cap"
            else:
                status = "ok"
        elif kind == "V":
            if unit not in decals:
                status = "unauthorized"
            elif stamp < asof:
                status = "expired"
            else:
                status = "ok"
        else:
            status = "unauthorized"
        if status == "ok":
            action = "none"
        elif age_hours >= grace:
            action = "tow"
        else:
            action = "warning"
        rows.append({"plate": plate, "unit": unit, "kind": kind, "stamp": stamp.isoformat(),
                     "status": status, "age_hours": age_hours, "action": action})
        counts["plates"] += 1
        counts[status] += 1
        if action in ("warning", "tow"):
            counts[action] += 1
    tie = {
        "status_sum": sum(counts[key] for key in ("ok", "over_cap", "expired", "unauthorized")) == counts["plates"],
        "action_sum": all((row["action"] == "none") == (row["status"] == "ok") for row in rows),
        "grace_math": all(row["action"] != "tow" or row["age_hours"] >= grace for row in rows),
    }
    return _finish(
        "gov-re-parking-decal-tow-audit",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "permits": {"cap": cap, "grace": grace, "decals": decals},
         "patrol": rows, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 9. parking stall ratio


def _solve_stalls(doc):
    params = _kv(doc.require("stalls"))
    per1000 = _dec(_param(params, "per1000"), "per1000")
    rate = _dec(_param(params, "rate"), "rate")
    esc = _dec(_param(params, "esc"), "esc")
    year = _int(_param(params, "year"), "year")
    if per1000 <= ZERO or rate < ZERO or year < 1:
        _fail("bad stall terms")
    asof = _day(doc)
    effective = rate * (Decimal(1) + esc / Decimal(100)) ** (year - 1)
    rows = []
    totals = {"stalls": 0, "charge": ZERO}
    for record in doc.records("tenants"):
        tenant, rsf_text, allocated_text = _rows(record, 3, "tenant record")
        rsf = _dec(rsf_text, "rsf")
        allocated = _int(allocated_text, "allocated")
        cap = int(rsf / Decimal(1000) * per1000)
        charge = _cents(Decimal(allocated) * effective)
        rows.append({"tenant": tenant, "rsf": _money(rsf), "cap": cap, "allocated": allocated,
                     "over_cap": allocated > cap, "rate": _money(effective), "charge": _money(charge)})
        totals["stalls"] += allocated
        totals["charge"] += charge
    totals["charge"] = _money(totals["charge"])
    counts = {"tenants": len(rows), "over_cap": sum(1 for row in rows if row["over_cap"]),
              "year": year, "escalated_rate": _money(effective)}
    tie = {
        "charge_sum": _cents(_dec(totals["charge"], "c")) == _cents(sum(_dec(row["charge"], "c") for row in rows)),
        "cap_math": all(row["cap"] == int(_dec(row["rsf"], "r") / Decimal(1000) * per1000) for row in rows),
        "escalation_math": _cents(effective) == _cents(rate * (Decimal(1) + esc / Decimal(100)) ** (year - 1)),
    }
    return _finish(
        "gov-re-parking-stall-ratio-audit",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "stalls": {"per1000": _pct(per1000), "rate": _money(rate), "esc": _pct(esc), "year": year},
         "tenants": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 10. parts truckstock reorder


def _solve_parts(doc):
    params = _kv(doc.require("reorder"))
    lead = _int(_param(params, "lead"), "lead")
    if lead < 0:
        _fail("bad lead")
    asof = _day(doc)
    rows = []
    totals = {"short": 0, "qty": 0, "cases": 0, "cost": 0}
    for record in doc.records("skus"):
        sku, on_text, par_text, pack_text, cost_text = _rows(record, 5, "sku record")
        on_hand = _int(on_text, "on_hand")
        min_par = _int(par_text, "min_par")
        pack = _int(pack_text, "pack")
        unit_cost = _int(cost_text, "unit_cost")
        if min_par < 0 or pack <= 0 or unit_cost < 0:
            _fail("bad sku")
        short = max(0, min_par - on_hand)
        cases = _ceil_div(short, pack) if short else 0
        qty = cases * pack
        cost = qty * unit_cost
        rows.append({"sku": sku, "on_hand": on_hand, "min_par": min_par, "short": short,
                     "pack": pack, "cases": cases, "qty": qty, "cost_cents": cost})
        totals["short"] += short
        totals["qty"] += qty
        totals["cases"] += cases
        totals["cost"] += cost
    counts = {"skus": len(rows), "reorders": sum(1 for row in rows if row["qty"] > 0), "lead": lead}
    tie = {
        "qty_pack_multiple": all(row["qty"] % row["pack"] == 0 for row in rows),
        "ceil_math": all(row["cases"] == (_ceil_div(row["short"], row["pack"]) if row["short"] else 0) for row in rows),
        "cost_sum": totals["cost"] == sum(row["cost_cents"] for row in rows),
    }
    return _finish(
        "gov-re-parts-truckstock-reorder",
        {"entity": _entity(doc), "date": asof.isoformat(), "reorder": {"lead": lead},
         "skus": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 11. pay-or-quit notice


def _solve_notice(doc):
    params = _kv(doc.require("notice"))
    days = _int(_param(params, "days"), "days")
    cols = [item.lower() for item in _csv(_param(params, "cols"))]
    if len(cols) != 4 or cols[0] != "rent":
        _fail("bad notice columns")
    asof = _day(doc)
    rows = []
    totals = {"rent": ZERO, "late": ZERO, "util": ZERO, "damage": ZERO, "excluded": ZERO, "notice": ZERO}
    for record in doc.records("charges"):
        parts = record.split()
        if len(parts) != 5:
            _fail("bad charge record")
        tenant = parts[0]
        values = [_dec(text, "charge") for text in parts[1:]]
        rent, late, util, damage = values
        excluded = late + util + damage
        rows.append({"tenant": tenant, "rent": _money(rent), "late": _money(late), "util": _money(util),
                     "damage": _money(damage), "excluded": _money(excluded), "notice_balance": _money(rent)})
        totals["rent"] += rent
        totals["late"] += late
        totals["util"] += util
        totals["damage"] += damage
        totals["excluded"] += excluded
        totals["notice"] += rent
    totals = {key: _money(value) for key, value in totals.items()}
    counts = {"tenants": len(rows), "days": days, "rent_only": True}
    tie = {
        "notice_rent_only": _cents(_dec(totals["notice"], "n")) == _cents(sum(_dec(row["rent"], "r") for row in rows)),
        "excluded_math": _cents(_dec(totals["excluded"], "e")) == _cents(sum(_dec(row["excluded"], "e") for row in rows)),
        "no_excluded_in_notice": all(_dec(row["notice_balance"], "n") == _dec(row["rent"], "r") for row in rows),
    }
    return _finish(
        "gov-re-pay-or-quit-notice-bal",
        {"entity": _entity(doc), "date": asof.isoformat(), "notice": {"days": days, "cols": cols},
         "charges": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 12. payoff per diem cutoff


def _solve_payoff(doc):
    params = _kv(doc.require("wire"))
    asof = _day(doc)
    good = _iso_rel(_param(params, "good"), asof, "good through")
    fund = _iso_rel(_param(params, "fund"), asof, "fund date")
    cutoff = _param(params, "cut").strip()
    arrive = _param(params, "arr").strip()
    cushion = _dec(_param(params, "cush"), "cushion")
    days = (fund - good).days
    if days < 0 or cutoff <= arrive:
        _fail("bad wire terms")
    rows = []
    totals = {"principal": ZERO, "interest": ZERO, "fees": ZERO, "payoff": ZERO, "wire": ZERO}
    for record in doc.records("mortgages"):
        loan, principal_text, rate_text, fees_text = _rows(record, 4, "mortgage record")
        principal = _dec(principal_text, "principal")
        rate = _dec(rate_text, "rate")
        fees = _dec(fees_text, "fees")
        per_diem = principal * rate / Decimal(100) / Decimal(365)
        interest = _cents(per_diem * Decimal(days))
        payoff = principal + interest + fees
        wire = payoff + cushion
        rows.append({"loan": loan, "principal": _money(principal), "rate": _pct(rate),
                     "per_diem": _q(per_diem, 6), "days": days, "interest": _money(interest),
                     "fees": _money(fees), "payoff": _money(payoff), "wire": _money(wire),
                     "cutoff_ok": True})
        totals["principal"] += principal
        totals["interest"] += interest
        totals["fees"] += fees
        totals["payoff"] += payoff
        totals["wire"] += wire
    totals = {key: _money(value) for key, value in totals.items()}
    counts = {"mortgages": len(rows), "days": days, "cutoff": cutoff, "arrive": arrive}
    tie = {
        "payoff_sum": _cents(_dec(totals["payoff"], "p")) == _cents(sum(_dec(row["payoff"], "p") for row in rows)),
        "wire_covers": all(_dec(row["wire"], "w") >= _dec(row["payoff"], "p") for row in rows),
        "per_diem_math": all(_cents(_dec(row["interest"], "i")) == _cents(_dec(row["principal"], "p") * _dec(row["rate"], "r") / Decimal(100) / Decimal(365) * Decimal(days)) for row in rows),
    }
    return _finish(
        "gov-re-payoff-perdiem-cutoff",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "wire": {"good_through": good.isoformat(), "fund": fund.isoformat(), "cutoff": cutoff,
                  "arrive": arrive, "cushion": _money(cushion)},
         "mortgages": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 13. pest treatment notice


def _solve_pest(doc):
    params = _kv(doc.require("treatment"))
    lead = _int(_param(params, "lead"), "lead")
    reentry = _int(_param(params, "reentry"), "reentry")
    base_day = _day(doc)
    sent = _dt(_param(params, "sent"), base_day)
    if lead <= 0 or reentry < 0:
        _fail("bad treatment")
    rows = []
    counts = {"slots": 0, "timely": 0, "late": 0}
    for record in doc.records("slots"):
        unit, start_text, end_text = _rows(record, 3, "slot record")
        start = _dt(start_text, base_day)
        end = _dt(end_text, base_day)
        deadline = start - timedelta(hours=lead)
        reentry_at = end + timedelta(hours=reentry)
        timely = sent <= deadline
        rows.append({"unit": unit, "start": _fmt_dt(start), "end": _fmt_dt(end),
                     "notice_deadline": _fmt_dt(deadline), "sent": _fmt_dt(sent),
                     "timely": timely, "reentry": _fmt_dt(reentry_at)})
        counts["slots"] += 1
        counts["timely" if timely else "late"] += 1
    tie = {
        "deadline_math": all(_dt(row["notice_deadline"], base_day) == _dt(row["start"], base_day) - timedelta(hours=lead) for row in rows),
        "reentry_math": all(_dt(row["reentry"], base_day) == _dt(row["end"], base_day) + timedelta(hours=reentry) for row in rows),
        "counts_sum": counts["timely"] + counts["late"] == counts["slots"],
    }
    return _finish(
        "gov-re-pest-treatment-notice",
        {"entity": _entity(doc), "date": base_day.isoformat(),
         "treatment": {"lead": lead, "reentry": reentry, "sent": _fmt_dt(sent)},
         "slots": rows, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 14. PHA utility allowance


def _solve_pha(doc):
    params = _kv(doc.require("allowance"))
    heat = _dec(_param(params, "heat"), "heat")
    cook = _dec(_param(params, "cook"), "cook")
    water = _dec(_param(params, "water"), "water")
    trash = _dec(_param(params, "trash"), "trash")
    br_add = _dec(_param(params, "br_add"), "br_add")
    highrise = _dec(_param(params, "highrise"), "highrise")
    sfh = _dec(_param(params, "sfh"), "sfh")
    asof = _day(doc)
    base = heat + cook + water + trash
    rows = []
    totals = {"allowance": ZERO}
    for record in doc.records("buildings"):
        building, structure, br_text = _rows(record, 3, "building record")
        bedrooms = _int(br_text, "bedrooms")
        if structure == "highrise":
            modifier = highrise
        elif structure == "sfh":
            modifier = sfh
        elif structure == "garden":
            modifier = ZERO
        else:
            _fail("bad structure")
        adjustment = br_add * Decimal(bedrooms) + modifier
        total = base + adjustment
        rows.append({"building": building, "structure": structure, "bedrooms": bedrooms,
                     "base": _money(base), "adjustment": _money(adjustment), "total": _money(total)})
        totals["allowance"] += total
    totals["allowance"] = _money(totals["allowance"])
    counts = {"buildings": len(rows), "structures": len({row["structure"] for row in rows})}
    tie = {
        "allowance_sum": _cents(_dec(totals["allowance"], "a")) == _cents(sum(_dec(row["total"], "t") for row in rows)),
        "component_math": all(_cents(_dec(row["total"], "t")) == _cents(base + _dec(row["adjustment"], "a")) for row in rows),
        "base_math": _cents(base) == _cents(heat + cook + water + trash),
    }
    return _finish(
        "gov-re-pha-utility-allowance-chk",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "allowance": {"heat": _money(heat), "cook": _money(cook), "water": _money(water),
                       "trash": _money(trash), "br_add": _money(br_add), "highrise": _money(highrise), "sfh": _money(sfh)},
         "buildings": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 15. preventive maintenance ICS


def _solve_ics(doc):
    params = _kv(doc.require("schedule"))
    months = _int(_param(params, "months"), "months")
    hour = _int(_param(params, "hour"), "hour")
    if months <= 0 or not 0 <= hour <= 23:
        _fail("bad schedule")
    start = _day(doc)
    rows = []
    events = []
    for record in doc.records("assets"):
        asset, kind, interval_text = _rows(record, 3, "asset record")
        interval = _int(interval_text, "interval")
        if interval <= 0:
            _fail("bad interval")
        count = _ceil_div(months, interval)
        rrule = "FREQ=MONTHLY;INTERVAL=" + str(interval) + ";COUNT=" + str(count)
        rows.append({"asset": asset, "kind": kind, "interval": interval, "count": count,
                     "dtstart": start.isoformat(), "rrule": rrule})
        for index in range(count):
            when = _add_months(start, index * interval)
            events.append({"asset": asset, "kind": kind, "date": when.isoformat(),
                           "dtstart": when.strftime("%Y%m%d") + "T" + str(hour).zfill(2) + "0000",
                           "uid": asset + "-" + str(index + 1) + "@p90"})
    counts = {"assets": len(rows), "events": len(events), "months": months}
    tie = {
        "rrule_interval": all(("INTERVAL=" + str(row["interval"])) in row["rrule"] for row in rows),
        "event_count": len(events) == sum(row["count"] for row in rows),
        "coverage": all(row["count"] * row["interval"] >= months for row in rows),
    }
    return _finish(
        "gov-re-pm-hvac-elevator-ics",
        {"entity": _entity(doc), "date": start.isoformat(), "schedule": {"months": months, "hour": hour},
         "assets": rows, "events": events, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 16. PM management fee invoice


def _solve_pm_fee(doc):
    params = _kv(doc.require("agreement"))
    pct = _dec(_param(params, "pct"), "pct")
    floor = _dec(_param(params, "floor"), "floor")
    exempt = {item.lower() for item in _csv(_param(params, "exempt"))}
    if pct < ZERO or floor < ZERO:
        _fail("bad agreement")
    asof = _day(doc)
    rows = []
    commissionable = ZERO
    fee_parts = ZERO
    for record in doc.records("receipts"):
        receipt, kind, amount_text = _rows(record, 3, "receipt record")
        amount = _dec(amount_text, "amount")
        is_commissionable = kind.lower() not in exempt
        part = _cents(amount * pct / Decimal(100)) if is_commissionable else ZERO
        if is_commissionable:
            commissionable += amount
            fee_parts += part
        rows.append({"receipt": receipt, "kind": kind, "amount": _money(amount),
                     "commissionable": is_commissionable, "fee_part": _money(part)})
    fee = max(floor, fee_parts)
    totals = {"commissionable": _money(commissionable), "fee_parts": _money(fee_parts),
              "floor": _money(floor), "invoice": _money(fee)}
    counts = {"receipts": len(rows), "commissionable": sum(1 for row in rows if row["commissionable"]),
              "exempt": sorted(exempt)}
    tie = {
        "floor_met": fee >= floor,
        "fee_parts_sum": _cents(_dec(totals["fee_parts"], "f")) == _cents(sum(_dec(row["fee_part"], "f") for row in rows)),
        "invoice_math": _cents(fee) == _cents(max(floor, fee_parts)),
    }
    return _finish(
        "gov-re-pm-mgmt-fee-invoice",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "agreement": {"pct": _pct(pct), "floor": _money(floor), "exempt": sorted(exempt)},
         "receipts": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 17. PMI 80/78 LTV


def _solve_pmi(doc):
    params = _kv(doc.require("rules"))
    request = _dec(_param(params, "request"), "request")
    auto = _dec(_param(params, "auto"), "auto")
    term = _int(_param(params, "term"), "term")
    if not (0 < auto < request <= 100) or term <= 0:
        _fail("bad pmi rules")
    start = _day(doc)
    rows = []
    counts = {"homes": 0, "request_found": 0, "auto_found": 0}
    for record in doc.records("homes"):
        home, value_text, principal_text, rate_text = _rows(record, 4, "home record")
        value = _dec(value_text, "value")
        principal = _dec(principal_text, "principal")
        rate = _dec(rate_text, "rate")
        monthly_rate = rate / Decimal(100) / Decimal(12)
        if monthly_rate == ZERO:
            payment = principal / Decimal(term)
        else:
            payment = principal * monthly_rate / (Decimal(1) - (Decimal(1) + monthly_rate) ** (-term))
        payment = _cents(payment)
        balance = principal
        request_month = None
        auto_month = None
        for month in range(1, term + 1):
            interest = _cents(balance * monthly_rate)
            principal_paid = payment - interest
            if principal_paid > balance:
                principal_paid = balance
            balance -= principal_paid
            ltv = balance / value * Decimal(100)
            if request_month is None and ltv <= request:
                request_month = month
            if auto_month is None and ltv <= auto:
                auto_month = month
            if balance <= ZERO:
                break
        req_date = None if request_month is None else _add_months(start, request_month).isoformat()
        auto_date = None if auto_month is None else _add_months(start, auto_month).isoformat()
        rows.append({"home": home, "value": _money(value), "principal": _money(principal),
                     "rate": _pct(rate), "payment": _money(payment),
                     "request_month": request_month, "request_date": req_date,
                     "auto_month": auto_month, "auto_date": auto_date})
        counts["homes"] += 1
        counts["request_found"] += 1 if request_month else 0
        counts["auto_found"] += 1 if auto_month else 0
    tie = {
        "auto_after_request": all(row["auto_month"] is not None and row["request_month"] is not None and row["auto_month"] >= row["request_month"] for row in rows),
        "threshold_order": auto < request,
        "months_positive": all(row["request_month"] is not None and row["request_month"] <= term for row in rows),
    }
    return _finish(
        "gov-re-pmi-80-78-ltv-date",
        {"entity": _entity(doc), "date": start.isoformat(),
         "rules": {"request": _pct(request), "auto": _pct(auto), "term": term},
         "homes": rows, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 18. pool chemistry health code


def _solve_pool(doc):
    params = _kv(doc.require("bounds"))
    fc_min = _dec(_param(params, "fc_lo"), "fc_lo")
    fc_max = _dec(_param(params, "fc_hi"), "fc_hi")
    ph_min = _dec(_param(params, "ph_lo"), "ph_lo")
    ph_max = _dec(_param(params, "ph_hi"), "ph_hi")
    cya_max = _dec(_param(params, "cya"), "cya")
    flow_min = _dec(_param(params, "flow"), "flow")
    if fc_min > fc_max or ph_min > ph_max:
        _fail("bad bounds")
    asof = _day(doc)
    rows = []
    counts = {"logs": 0, "closures": 0, "violations": 0}
    for record in doc.records("logs"):
        log, fc_text, ph_text, cya_text, flow_text = _rows(record, 5, "log record")
        fc = _dec(fc_text, "fc")
        ph = _dec(ph_text, "ph")
        cya = _dec(cya_text, "cya")
        flow = _dec(flow_text, "flow")
        flags = []
        if fc < fc_min:
            flags.append("fc_low")
        if fc > fc_max:
            flags.append("fc_high")
        if ph < ph_min:
            flags.append("ph_low")
        if ph > ph_max:
            flags.append("ph_high")
        if cya > cya_max:
            flags.append("cya_high")
        if flow < flow_min:
            flags.append("flow_low")
        closure = bool(flags)
        rows.append({"log": log, "fc": _pct(fc), "ph": _pct(ph), "cya": _pct(cya),
                     "flow": _pct(flow), "flags": flags, "closure": closure})
        counts["logs"] += 1
        counts["closures"] += 1 if closure else 0
        counts["violations"] += len(flags)
    tie = {
        "closures_match": counts["closures"] == sum(1 for row in rows if row["closure"]),
        "violations_match": counts["violations"] == sum(len(row["flags"]) for row in rows),
        "bounds_math": fc_min <= fc_max and ph_min <= ph_max,
    }
    return _finish(
        "gov-re-pool-chem-health-code",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "bounds": {"fc_min": _pct(fc_min), "fc_max": _pct(fc_max), "ph_min": _pct(ph_min),
                    "ph_max": _pct(ph_max), "cya_max": _pct(cya_max), "flow_min": _pct(flow_min)},
         "logs": rows, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 19. portal ACH fee tieout


def _solve_portal(doc):
    params = _kv(doc.require("gateway"))
    card = _dec(_param(params, "card"), "card")
    nsf = _dec(_param(params, "nsf"), "nsf")
    ach = _dec(_param(params, "ach"), "ach")
    if card < ZERO or nsf < ZERO or ach < ZERO:
        _fail("bad gateway")
    asof = _day(doc)
    rows = []
    totals = {"gross": ZERO, "fee": ZERO, "nsf": ZERO, "net": ZERO}
    for record in doc.records("batches"):
        batch, method, gross_text, nsf_text = _rows(record, 4, "batch record")
        gross = _dec(gross_text, "gross")
        nsf_count = _int(nsf_text, "nsf count")
        rate = card if method.lower() == "card" else ach
        fee = _cents(gross * rate / Decimal(100))
        nsf_fee = nsf * Decimal(nsf_count)
        net = gross - fee - nsf_fee
        rows.append({"batch": batch, "method": method, "gross": _money(gross),
                     "rate": _pct(rate), "fee": _money(fee), "nsf_fee": _money(nsf_fee),
                     "net": _money(net)})
        totals["gross"] += gross
        totals["fee"] += fee
        totals["nsf"] += nsf_fee
        totals["net"] += net
    totals = {key: _money(value) for key, value in totals.items()}
    counts = {"batches": len(rows), "card": sum(1 for row in rows if row["method"].lower() == "card"),
              "ach": sum(1 for row in rows if row["method"].lower() == "ach")}
    tie = {
        "net_sum": _cents(_dec(totals["net"], "n")) == _cents(sum(_dec(row["net"], "n") for row in rows)),
        "gross_identity": _cents(_dec(totals["gross"], "g")) == _cents(_dec(totals["fee"], "f") + _dec(totals["nsf"], "s") + _dec(totals["net"], "n")),
        "fee_math": all(_cents(_dec(row["fee"], "f")) == _cents(_dec(row["gross"], "g") * _dec(row["rate"], "r") / Decimal(100)) for row in rows),
    }
    return _finish(
        "gov-re-portal-ach-fee-tieout",
        {"entity": _entity(doc), "date": asof.isoformat(),
         "gateway": {"card": _pct(card), "nsf": _money(nsf), "ach": _pct(ach)},
         "batches": rows, "totals": totals, "counts": counts, "tie_out": tie},
    )


# ---------------------------------------------------------------- 20. portfolio WALT rollover


def _solve_walt(doc):
    params = _kv(doc.require("basis"))
    asof = _iso(_param(params, "asof"), "asof")
    horizon = _int(_param(params, "horizon"), "horizon")
    if horizon <= 0:
        _fail("bad basis")
    rows = []
    rent_total = ZERO
    rsf_total = ZERO
    rent_weight = ZERO
    rsf_weight = ZERO
    by_year = {}
    for record in doc.records("portfolio"):
        lease, rent_text, rsf_text, expiry_text = _rows(record, 4, "lease record")
        rent = _dec(rent_text, "rent")
        rsf = _dec(rsf_text, "rsf")
        expiry = _iso(expiry_text, "expiry")
        months = (expiry.year - asof.year) * 12 + (expiry.month - asof.month)
        if months < 0:
            _fail("expired lease")
        years = Decimal(months) / Decimal(12)
        rows.append({"lease": lease, "annual_rent": _money(rent), "rsf": _money(rsf),
                     "expiry": expiry.isoformat(), "term_months": months})
        rent_total += rent
        rsf_total += rsf
        rent_weight += rent * years
        rsf_weight += rsf * years
        bucket = by_year.setdefault(expiry.year, {"rent": ZERO, "rsf": ZERO})
        bucket["rent"] += rent
        bucket["rsf"] += rsf
    if rent_total <= ZERO or rsf_total <= ZERO:
        _fail("bad portfolio")
    walt_rent = rent_weight / rent_total
    walt_rsf = rsf_weight / rsf_total
    rollover = []
    for year in sorted(by_year):
        bucket = by_year[year]
        rollover.append({"year": year, "rent": _money(bucket["rent"]), "rsf": _money(bucket["rsf"])})
    rent_pcts = [_cents(_dec(item["rent"], "r") / rent_total * Decimal(100)) for item in rollover]
    rsf_pcts = [_cents(_dec(item["rsf"], "r") / rsf_total * Decimal(100)) for item in rollover]
    if rollover:
        rent_pcts[-1] += _cents(Decimal(100) - sum(rent_pcts))
        rsf_pcts[-1] += _cents(Decimal(100) - sum(rsf_pcts))
    for item, rent_pct, rsf_pct in zip(rollover, rent_pcts, rsf_pcts):
        item["rent_pct"] = _q(rent_pct, 4)
        item["rsf_pct"] = _q(rsf_pct, 4)
    totals = {"rent": _money(rent_total), "rsf": _money(rsf_total),
              "walt_years_rent": _q(walt_rent, 4), "walt_years_rsf": _q(walt_rsf, 4)}
    counts = {"leases": len(rows), "years": len(rollover), "horizon": horizon}
    terms = [Decimal(row["term_months"]) / Decimal(12) for row in rows]
    tie = {
        "rent_pct_100": _cents(sum(rent_pcts)) == Decimal(100),
        "rsf_pct_100": _cents(sum(rsf_pcts)) == Decimal(100),
        "walt_between": min(terms) <= walt_rent <= max(terms) and min(terms) <= walt_rsf <= max(terms),
    }
    return _finish(
        "gov-re-portfolio-walt-rollover",
        {"entity": _entity(doc), "date": asof.isoformat(), "basis": {"asof": asof.isoformat(), "horizon": horizon},
         "portfolio": rows, "rollover": rollover, "totals": totals, "counts": counts, "tie_out": tie},
    )


SOLVERS = {
    "gov-re-mortgage-amort-extra-prin": _solve_mortgage,
    "gov-re-movein-proration-calc": _solve_movein,
    "gov-re-moveout-final-ledger": _solve_moveout,
    "gov-re-multifamily-closing-credits": _solve_closing,
    "gov-re-nnn-cpi-escalation-sched": _solve_cpi,
    "gov-re-owner-distribution-stmt": _solve_owner,
    "gov-re-parcel-locker-aging-log": _solve_parcel,
    "gov-re-parking-decal-tow-audit": _solve_decal,
    "gov-re-parking-stall-ratio-audit": _solve_stalls,
    "gov-re-parts-truckstock-reorder": _solve_parts,
    "gov-re-pay-or-quit-notice-bal": _solve_notice,
    "gov-re-payoff-perdiem-cutoff": _solve_payoff,
    "gov-re-pest-treatment-notice": _solve_pest,
    "gov-re-pha-utility-allowance-chk": _solve_pha,
    "gov-re-pm-hvac-elevator-ics": _solve_ics,
    "gov-re-pm-mgmt-fee-invoice": _solve_pm_fee,
    "gov-re-pmi-80-78-ltv-date": _solve_pmi,
    "gov-re-pool-chem-health-code": _solve_pool,
    "gov-re-portal-ach-fee-tieout": _solve_portal,
    "gov-re-portfolio-walt-rollover": _solve_walt,
}

FIX_EMPTY = "FIX: the reply is empty"
FIX_JSON = "FIX: the reply is not valid JSON"
FIX_OBJECT = "FIX: the reply must be one JSON object"
FIX_CARD = "FIX: the card must have only task_id and lines"
FIX_TASK = "FIX: task_id is not in the task table"
FIX_LINES = "FIX: lines must be a non-empty array of strings"
FIX_PLACEHOLDER = "FIX: copy the real lines, not angle-bracket placeholders"
FIX_KEYS = "FIX: the lines are missing a task key"
FIX_TASK_KEYS = "FIX: set task_id to "


def _parse(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _brief(raw):
    if not isinstance(raw, str):
        _fail("the reply is empty")
    text = raw.strip()
    if not text:
        _fail("the reply is empty")
    card = _parse(text)
    if card is None:
        _fail("the reply is not valid JSON")
    if not isinstance(card, dict):
        _fail("the reply must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("the card must have only task_id and lines")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if task_id not in TASK_IDS:
        _fail("task_id is not in the task table")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, str) for line in lines):
        _fail("lines must be a non-empty array of strings")
    for line in lines:
        if "<" in line or ">" in line:
            _fail("copy the real lines, not angle-bracket placeholders")
    return task_id, lines


def render(raw):
    task_id, lines = _brief(raw)
    doc = Doc(lines)
    if not all(key in doc.values for key in SIGNATURE[task_id]):
        others = [other for other in TASK_IDS if all(key in doc.values for key in SIGNATURE[other])]
        if len(others) == 1:
            _fail("set task_id to " + others[0])
        _fail("the lines are missing a task key")
    return SOLVERS[task_id](doc)

FIX_EMPTY = "FIX: the reply is empty"
FIX_JSON = "FIX: the reply is not valid JSON"
FIX_OBJECT = "FIX: the reply must be one JSON object"
FIX_BRIEF = "FIX: the case brief card cannot be read"
FIX_BRIEF_TASK = "FIX: the brief task_id is not in the task table"
FIX_BRIEF_KEYS = "FIX: the brief lines are missing a task key"
FIX_MISMATCH = "FIX: the reply task_id does not match the brief"
FIX_ENTITY = "FIX: entity does not match the brief"
FIX_DATE = "FIX: date does not match the brief"
FIX_PROOF = "FIX: proof does not match the brief"
FIX_TIE = "FIX: tie_out does not match the brief"
FIX_EXTRA = "FIX: the reply has extra or missing top-level keys"
FIX_EXPECTED = "FIX: the case expected card is missing"


def _parse(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _same(left, right):
    return json.dumps(left, sort_keys=True, ensure_ascii=False, default=str) == json.dumps(
        right, sort_keys=True, ensure_ascii=False, default=str
    )


def _issue(issues, message):
    if message not in issues:
        issues.append(message)


def _load_brief(case_input):
    """Parse the case brief card into (task_id, lines) or None."""
    if not isinstance(case_input, str):
        return None
    card = _parse(case_input)
    if not isinstance(card, dict) or set(card) != {"task_id", "lines"}:
        return None
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or not isinstance(lines, list) or not lines:
        return None
    if not all(isinstance(line, str) for line in lines):
        return None
    return task_id, lines


def check_runtime(case_input, output_text):
    """Return rule-only FIX lines for a result that disagrees with the brief. Empty means pass."""
    text = output_text.strip() if isinstance(output_text, str) else ""
    if not text:
        return [FIX_EMPTY]
    obj = _parse(text)
    if obj is None:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    brief = _load_brief(case_input)
    if brief is None:
        return [FIX_BRIEF]
    task_id, lines = brief
    if task_id not in TASK_IDS:
        return [FIX_BRIEF_TASK]
    if obj.get("task_id") != task_id:
        return [FIX_MISMATCH]
    doc = Doc(lines)
    if not all(key in doc.values for key in SIGNATURE[task_id]):
        return [FIX_BRIEF_KEYS]
    want = SOLVERS[task_id](doc)
    issues = []
    if not _same(obj.get("entity"), want["entity"]):
        _issue(issues, FIX_ENTITY)
    if not _same(obj.get("date"), want["date"]):
        _issue(issues, FIX_DATE)
    if not _same(obj.get("proof"), want["proof"]):
        _issue(issues, FIX_PROOF)
    for section in SECTIONS[task_id]:
        if not _same(obj.get(section), want[section]):
            _issue(issues, "FIX: " + section + " does not match the brief")
    if not _same(obj.get("tie_out"), want["tie_out"]):
        _issue(issues, FIX_TIE)
    if set(obj) != set(want):
        _issue(issues, FIX_EXTRA)
    return issues


def _invariants(label, expected):
    problems = []
    tie = expected.get("tie_out")
    if not isinstance(tie, dict) or not tie or not all(value is True for value in tie.values()):
        _issue(problems, "FIX: " + label + " tie-out invariants do not all hold")
    proof = expected.get("proof")
    if not isinstance(proof, str) or len(proof) != 16:
        _issue(problems, "FIX: " + label + " proof digest is malformed")
    return problems


def _grade(task_id, obj, expected, label):
    problems = []
    for key in ("task_id", "entity", "date", "proof") + SECTIONS[task_id] + ("tie_out",):
        if not _same(obj.get(key), expected.get(key)):
            _issue(problems, "FIX: " + label + " " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(problems, "FIX: " + label + " has extra or missing top-level keys")
    for line in _invariants(label, expected):
        _issue(problems, line)
    return problems


def _check_mortgage(expected):
    rows = expected["loans"]
    if _cents(sum(_dec(row["principal"], "p") for row in rows)) != _dec(expected["totals"]["principal"], "p"):
        return ["FIX: mortgage principal rows do not tie out"]
    if any(row["months"] <= 0 or row["months"] > expected["note"]["term"] for row in rows):
        return ["FIX: mortgage payoff month exceeds the note term"]
    return []


def _check_movein(expected):
    rows = expected["leases"]
    if any(row["days_charged"] <= 0 or row["days_charged"] > row["basis_days"] for row in rows):
        return ["FIX: move-in charged days fall outside the month basis"]
    if _cents(sum(_dec(row["total"], "t") for row in rows)) != _dec(expected["totals"]["total"], "t"):
        return ["FIX: move-in lease totals do not tie out"]
    return []


def _check_moveout(expected):
    rows = expected["tenancies"]
    for row in rows:
        if _cents(_dec(row["deposit"], "d") + _dec(row["collections"], "c") - _dec(row["refund"], "r")) != _cents(_dec(row["charges"], "c")):
            return ["FIX: move-out deposit identity does not hold"]
    return []


def _check_closing(expected):
    rows = expected["units"]
    if _cents(sum(_dec(row["prorated_rent"], "p") for row in rows)) != _dec(expected["totals"]["prorated"], "p"):
        return ["FIX: closing rent proration does not tie out"]
    if any(row["buyer_days"] != expected["counts"]["buyer_days"] for row in rows):
        return ["FIX: closing buyer days differ per unit"]
    return []


def _check_cpi(expected):
    for row in expected["spaces"]:
        for step in row["schedule"]:
            if step["year"] > 1 and not (_dec(expected["cpi"]["floor"], "f") <= _dec(step["cpi_applied"], "c") <= _dec(expected["cpi"]["cap"], "k")):
                return ["FIX: CPI step escaped the lease floor and cap"]
    return []


def _check_owner(expected):
    if _dec(expected["counts"]["pct_sum"], "p") != Decimal(100):
        return ["FIX: owner equity percentages do not sum to 100"]
    if _cents(sum(_dec(row["distribution"], "d") for row in expected["owners"])) != _dec(expected["totals"]["net"], "n"):
        return ["FIX: owner distributions do not sum to net cash flow"]
    return []


def _check_parcel(expected):
    if sum(expected["counts"][key] for key in ("none", "reminder_3d", "reminder_7d", "return_to_sender")) != expected["counts"]["parcels"]:
        return ["FIX: parcel action counts do not sum to the parcel count"]
    return []


def _check_decal(expected):
    if sum(expected["counts"][key] for key in ("ok", "over_cap", "expired", "unauthorized")) != expected["counts"]["plates"]:
        return ["FIX: parking status counts do not sum to the plate count"]
    return []


def _check_stalls(expected):
    if _cents(sum(_dec(row["charge"], "c") for row in expected["tenants"])) != _dec(expected["totals"]["charge"], "c"):
        return ["FIX: stall charges do not tie to the master total"]
    return []


def _check_parts(expected):
    if any(row["qty"] % row["pack"] for row in expected["skus"]):
        return ["FIX: reorder quantity is not a pack multiple"]
    return []


def _check_notice(expected):
    if _cents(sum(_dec(row["notice_balance"], "n") for row in expected["charges"])) != _dec(expected["totals"]["notice"], "n"):
        return ["FIX: pay-or-quit notice balance is not rent only"]
    return []


def _check_payoff(expected):
    for row in expected["mortgages"]:
        if _dec(row["wire"], "w") < _dec(row["payoff"], "p"):
            return ["FIX: wire amount does not cover the payoff"]
    return []


def _check_pest(expected):
    for row in expected["slots"]:
        if _dt(row["reentry"], _day_from(row["start"])) <= _dt(row["end"], _day_from(row["start"])):
            return ["FIX: pest reentry time does not follow the treatment end"]
    return []


def _check_pha(expected):
    if _cents(sum(_dec(row["total"], "t") for row in expected["buildings"])) != _dec(expected["totals"]["allowance"], "a"):
        return ["FIX: PHA allowances do not tie out"]
    return []


def _check_ics(expected):
    if len(expected["events"]) != expected["counts"]["events"]:
        return ["FIX: ICS event count differs from the asset schedule"]
    if any("FREQ=MONTHLY" not in row["rrule"] for row in expected["assets"]):
        return ["FIX: ICS recurring rule is not monthly"]
    return []


def _check_pm_fee(expected):
    if _dec(expected["totals"]["invoice"], "i") < _dec(expected["agreement"]["floor"], "f"):
        return ["FIX: management fee fell below the agreement floor"]
    return []


def _check_pmi(expected):
    for row in expected["homes"]:
        if row["auto_month"] is None or row["request_month"] is None or row["auto_month"] < row["request_month"]:
            return ["FIX: PMI automatic termination does not follow the borrower request"]
    return []


def _check_pool(expected):
    for row in expected["logs"]:
        if row["closure"] != bool(row["flags"]):
            return ["FIX: pool closure flag disagrees with the violation list"]
    return []


def _check_portal(expected):
    if _cents(_dec(expected["totals"]["fee"], "f") + _dec(expected["totals"]["nsf"], "n") + _dec(expected["totals"]["net"], "t")) != _dec(expected["totals"]["gross"], "g"):
        return ["FIX: gateway gross, fees and net do not tie out"]
    return []


def _check_walt(expected):
    if _cents(sum(_dec(row["rent_pct"], "r") for row in expected["rollover"])) != Decimal(100):
        return ["FIX: WALT rollover rent percentages do not sum to 100"]
    if _cents(sum(_dec(row["rsf_pct"], "r") for row in expected["rollover"])) != Decimal(100):
        return ["FIX: WALT rollover RSF percentages do not sum to 100"]
    return []


def _day_from(text):
    return date.fromisoformat(str(text)[:10])


def _grade_mortgage(obj, expected):
    return _grade("gov-re-mortgage-amort-extra-prin", obj, expected, "mortgage amortization") + _check_mortgage(expected)

def _grade_movein(obj, expected):
    return _grade("gov-re-movein-proration-calc", obj, expected, "move-in proration") + _check_movein(expected)

def _grade_moveout(obj, expected):
    return _grade("gov-re-moveout-final-ledger", obj, expected, "move-out ledger") + _check_moveout(expected)

def _grade_closing(obj, expected):
    return _grade("gov-re-multifamily-closing-credits", obj, expected, "closing credits") + _check_closing(expected)

def _grade_cpi(obj, expected):
    return _grade("gov-re-nnn-cpi-escalation-sched", obj, expected, "cpi escalation") + _check_cpi(expected)

def _grade_owner(obj, expected):
    return _grade("gov-re-owner-distribution-stmt", obj, expected, "owner distribution") + _check_owner(expected)

def _grade_parcel(obj, expected):
    return _grade("gov-re-parcel-locker-aging-log", obj, expected, "parcel aging") + _check_parcel(expected)

def _grade_decal(obj, expected):
    return _grade("gov-re-parking-decal-tow-audit", obj, expected, "parking decal") + _check_decal(expected)

def _grade_stalls(obj, expected):
    return _grade("gov-re-parking-stall-ratio-audit", obj, expected, "stall ratio") + _check_stalls(expected)

def _grade_parts(obj, expected):
    return _grade("gov-re-parts-truckstock-reorder", obj, expected, "parts reorder") + _check_parts(expected)

def _grade_notice(obj, expected):
    return _grade("gov-re-pay-or-quit-notice-bal", obj, expected, "pay or quit") + _check_notice(expected)

def _grade_payoff(obj, expected):
    return _grade("gov-re-payoff-perdiem-cutoff", obj, expected, "payoff per diem") + _check_payoff(expected)

def _grade_pest(obj, expected):
    return _grade("gov-re-pest-treatment-notice", obj, expected, "pest notice") + _check_pest(expected)

def _grade_pha(obj, expected):
    return _grade("gov-re-pha-utility-allowance-chk", obj, expected, "pha allowance") + _check_pha(expected)

def _grade_ics(obj, expected):
    return _grade("gov-re-pm-hvac-elevator-ics", obj, expected, "pm ics") + _check_ics(expected)

def _grade_pm_fee(obj, expected):
    return _grade("gov-re-pm-mgmt-fee-invoice", obj, expected, "pm fee") + _check_pm_fee(expected)

def _grade_pmi(obj, expected):
    return _grade("gov-re-pmi-80-78-ltv-date", obj, expected, "pmi ltv") + _check_pmi(expected)

def _grade_pool(obj, expected):
    return _grade("gov-re-pool-chem-health-code", obj, expected, "pool chemistry") + _check_pool(expected)

def _grade_portal(obj, expected):
    return _grade("gov-re-portal-ach-fee-tieout", obj, expected, "portal ach") + _check_portal(expected)

def _grade_walt(obj, expected):
    return _grade("gov-re-portfolio-walt-rollover", obj, expected, "portfolio walt") + _check_walt(expected)


GRADERS = {
    "gov-re-mortgage-amort-extra-prin": _grade_mortgage,
    "gov-re-movein-proration-calc": _grade_movein,
    "gov-re-moveout-final-ledger": _grade_moveout,
    "gov-re-multifamily-closing-credits": _grade_closing,
    "gov-re-nnn-cpi-escalation-sched": _grade_cpi,
    "gov-re-owner-distribution-stmt": _grade_owner,
    "gov-re-parcel-locker-aging-log": _grade_parcel,
    "gov-re-parking-decal-tow-audit": _grade_decal,
    "gov-re-parking-stall-ratio-audit": _grade_stalls,
    "gov-re-parts-truckstock-reorder": _grade_parts,
    "gov-re-pay-or-quit-notice-bal": _grade_notice,
    "gov-re-payoff-perdiem-cutoff": _grade_payoff,
    "gov-re-pest-treatment-notice": _grade_pest,
    "gov-re-pha-utility-allowance-chk": _grade_pha,
    "gov-re-pm-hvac-elevator-ics": _grade_ics,
    "gov-re-pm-mgmt-fee-invoice": _grade_pm_fee,
    "gov-re-pmi-80-78-ltv-date": _grade_pmi,
    "gov-re-pool-chem-health-code": _grade_pool,
    "gov-re-portal-ach-fee-tieout": _grade_portal,
    "gov-re-portfolio-walt-rollover": _grade_walt,
}


def check_grade(case, output_text):
    """Return FIX lines for a result that disagrees with the case expected card."""
    if not isinstance(case, dict):
        return [FIX_EXPECTED]
    issues = check_runtime(case.get("input"), output_text)
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return issues + [FIX_EXPECTED]
    obj = _parse(output_text.strip() if isinstance(output_text, str) else "")
    if not isinstance(obj, dict):
        return issues or [FIX_OBJECT]
    task_id = expected.get("task_id") if isinstance(expected.get("task_id"), str) else ""
    if task_id not in GRADERS:
        return issues or [FIX_EXPECTED]
    for line in GRADERS[task_id](obj, expected):
        _issue(issues, line)
    return issues


def main():
    argv = sys.argv[1:]
    phase = ""
    if argv and not argv[0].startswith("-"):
        phase = argv[0]
        argv = argv[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    if not phase:
        phase = args.mode or ""
    if phase not in ("runtime", "grade"):
        print("FIX: phase must be runtime or grade")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        print("FIX: the case file could not be read")
        return 1
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the output file could not be read")
        return 1
    try:
        issues = check_runtime(case.get("input"), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: the output cannot be checked")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
