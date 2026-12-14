#!/usr/bin/env python3
"""Deterministic solver for the gov-re-closing-disclosure-tie P90 skill.

Reads one task card from --input: a JSON object with task_id and a lines array
of four short brief rows. Parses the rows tolerantly, verifies the line-key
signature, dispatches on task_id to one of twenty dedicated real-estate
solvers, and prints one canonical compact JSON card with a proof digest.

The twenty solvers cover closing-disclosure cash-to-close, concession net
effective rent, condo warrantability ratios, contract contingency dates,
cost-approach depreciation, co-tenancy triggers, early termination buyouts,
easement acre payouts, escrow wire ties, ENERGY STAR EUI, RESPA surplus,
exclusive-use conflicts, fair-housing phrase audits, NFIP flood coverage,
fix-and-flip profit, free-rent abatement dates, ground-lease resets, HAP rent
splits, HELOC draw interest and historic COA checklists. Money and rates use
Decimal with ROUND_HALF_UP.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "gov-re-closing-disclosure-tie",
    "gov-re-concession-amort-table",
    "gov-re-condo-warrantability-qa",
    "gov-re-contract-contingency-ics",
    "gov-re-cost-approach-deprec",
    "gov-re-cotenancy-trigger-check",
    "gov-re-early-term-buyout-calc",
    "gov-re-easement-row-comp-calc",
    "gov-re-emd-wire-escrow-tie",
    "gov-re-energy-star-eui-calc",
    "gov-re-escrow-disburse-shortage",
    "gov-re-exclusive-use-conflict",
    "gov-re-fair-housing-ad-audit",
    "gov-re-fema-flood-nfip-check",
    "gov-re-fix-flip-profit-tieout",
    "gov-re-free-rent-abatement-dates",
    "gov-re-ground-lease-reset-math",
    "gov-re-hap-section8-rent-split",
    "gov-re-heloc-draw-repay-split",
    "gov-re-historic-coa-checklist",
)

CUES: dict[str, str] = {
    TASK_IDS[0]: "Closing cash tie",
    TASK_IDS[1]: "Concession net rent",
    TASK_IDS[2]: "Condo warrantability audit",
    TASK_IDS[3]: "Contract contingency dates",
    TASK_IDS[4]: "Cost approach value",
    TASK_IDS[5]: "Cotenancy trigger check",
    TASK_IDS[6]: "Early termination buyout",
    TASK_IDS[7]: "Easement acre payout",
    TASK_IDS[8]: "Escrow wire tie",
    TASK_IDS[9]: "Energy star EUI",
    TASK_IDS[10]: "RESPA escrow surplus",
    TASK_IDS[11]: "Exclusive use conflict",
    TASK_IDS[12]: "Fair housing ad audit",
    TASK_IDS[13]: "FEMA flood coverage",
    TASK_IDS[14]: "Fix flip profit tie",
    TASK_IDS[15]: "Free rent abatement dates",
    TASK_IDS[16]: "Ground lease reset",
    TASK_IDS[17]: "HAP section 8 split",
    TASK_IDS[18]: "HELOC draw repay",
    TASK_IDS[19]: "Historic COA checklist",
}

SIGNATURES: dict[str, tuple[str, str]] = {
    TASK_IDS[0]: ("Cdrule", "Cdrows"),
    TASK_IDS[1]: ("Rentrule", "Rentrows"),
    TASK_IDS[2]: ("Warrant", "Hoarows"),
    TASK_IDS[3]: ("Conting", "Holidayrows"),
    TASK_IDS[4]: ("Costrule", "Sectionrows"),
    TASK_IDS[5]: ("Coten", "Anchorrows"),
    TASK_IDS[6]: ("Buyout", "Costrows"),
    TASK_IDS[7]: ("Easement", "Striprows"),
    TASK_IDS[8]: ("Escrow", "Ledgerrows"),
    TASK_IDS[9]: ("Energy", "Billrows"),
    TASK_IDS[10]: ("Respa", "Disbrows"),
    TASK_IDS[11]: ("Exclusive", "Tenantrows"),
    TASK_IDS[12]: ("Listing", "Phraserows"),
    TASK_IDS[13]: ("Flood", "Structrows"),
    TASK_IDS[14]: ("Flip", "Drawrows"),
    TASK_IDS[15]: ("Abate", "Milestonerows"),
    TASK_IDS[16]: ("Ground", "Resetrows"),
    TASK_IDS[17]: ("Hap", "Unitrows"),
    TASK_IDS[18]: ("Heloc", "Helocrows"),
    TASK_IDS[19]: ("Coa", "Workrows"),
}

GENERIC_LABELS = frozenset({"task", "task_id", "entity", "date"})
FLAGGED_PHRASES = (
    "no section 8",
    "income requirement",
    "adults only",
    "no children",
    "no kids",
    "family only",
    "able-bodied",
    "couples only",
    "christian",
    "55+",
)
COA_RULES: dict[tuple[str, str], str] = {
    ("window", "replace"): "hearing",
    ("window", "repair"): "staff",
    ("roof", "repair"): "staff",
    ("roof", "replace"): "hearing",
    ("sign", "new"): "hearing",
    ("sign", "repaint"): "staff",
    ("siding", "replace"): "hearing",
    ("paint", "exterior"): "staff",
    ("door", "replace"): "hearing",
}

ENTITY_RE = re.compile(r"^(?:Entity\s*[:=]\s*)?(.+?)\s*\|\s*Date\s*[:=]\s*(\d{4}-\d{2}-\d{2})\s*$")
LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*:\s*(.*)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*=\s*(.*)$")
BULLET_RE = re.compile(r"^[-*\u2022]\s+")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def _key_value(text: str):
    entry = BULLET_RE.sub("", text.strip())
    match = LINE_RE.match(entry)
    if match is None:
        match = EQ_RE.match(entry)
    if match is None:
        return None
    label = match.group(1).strip()
    value = match.group(2).strip()
    if _norm(label) in {"task", "task_id"} or not value:
        return None
    return label, value


def parse_lines(lines: Any) -> list[tuple[str, str]]:
    """Tolerant parse of copied rows into labelled key/value pairs."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        _fail("the card needs a lines array of 1 to 40 strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every lines entry must be an ASCII string")
        entry = BULLET_RE.sub("", raw.strip())
        if not entry.isascii():
            _fail("every lines entry must be an ASCII string")
        if "<" in entry or ">" in entry:
            _fail("copy real data lines from the brief, never angle-bracket placeholders")
        if not entry:
            continue
        match = ENTITY_RE.match(entry)
        if match is not None:
            name = match.group(1).strip()
            if not name:
                _fail("the Entity line must carry the entity name")
            pairs.append(("Entity", name))
            pairs.append(("Date", match.group(2)))
            continue
        parsed = _key_value(entry)
        if parsed is not None:
            pairs.append(parsed)
    if not pairs:
        _fail("the card has no KEY: value row")
    return pairs


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs if _norm(name) not in GENERIC_LABELS)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in SIGNATURES[task_id])


def check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            _fail("set task_id to " + other)
    _fail("the brief keys do not match the task_id, copy every brief key")


def _one(pairs: list[tuple[str, str]], label: str) -> str:
    want = _norm(label)
    found = [value for name, value in pairs if _norm(name) == want]
    if len(found) != 1:
        _fail("the brief needs exactly one " + label + " line")
    return found[0]


def _records(pairs: list[tuple[str, str]], label: str) -> list[str]:
    want = _norm(label)
    out: list[str] = []
    for value in [value for name, value in pairs if _norm(name) == want]:
        for part in value.split(";"):
            part = part.strip()
            if part:
                out.append(part)
    if len(out) != 3:
        _fail(label + " must hold exactly three semicolon rows")
    return out


def _settings(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in str(text).split(";"):
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            _fail("a setting must hold key=value")
        key, value = token.split("=", 1)
        key = key.strip().lower()
        if not key or key in out:
            _fail("a setting row repeats a key")
        out[key] = value.strip()
    return out


def _need(settings: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in settings or settings[key] == "":
            _fail("a setting needs a " + key + " value")


def _pipe(text: str, width: int, label: str) -> list[str]:
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != width:
        _fail(label + " must hold " + str(width) + " pipe fields")
    return parts


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, dt.date]:
    entity = _one(pairs, "Entity")
    stamp = _date(_one(pairs, "Date"))
    return entity, stamp


def _dec(text: str) -> Decimal:
    try:
        value = Decimal(str(text).strip())
    except (InvalidOperation, ValueError):
        _fail("a copied value is not a number")
    if not value.is_finite():
        _fail("a copied value is not a finite number")
    return value


def _money(text: str) -> Decimal:
    value = _dec(text)
    if value < 0:
        _fail("money amounts must not be negative")
    return value


def _int(text: str, low: int = 0) -> int:
    if not re.fullmatch(r"-?\d+", str(text).strip()):
        _fail("a copied count is not a whole number")
    value = int(str(text).strip(), 10)
    if value < low:
        _fail("a copied count is below its allowed floor")
    return value


def _date(text: str) -> dt.date:
    if not DATE_RE.match(str(text).strip()):
        _fail("every date must be written YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(str(text).strip())
    except ValueError:
        _fail("a copied date is not a real calendar date")


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


def _verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def _joined(values: list[str]) -> str:
    return " ".join(values) if values else "NONE"


def _split_commas(text: str) -> list[str]:
    return [part.strip() for part in str(text).split(",") if part.strip()]


def _add_months(day: dt.date, months: int) -> dt.date:
    year = day.year + (day.month - 1 + months) // 12
    month = (day.month - 1 + months) % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(day.day, last))


def _business_days(base: dt.date, count: int, holidays: set[dt.date]) -> dt.date:
    day = base
    while count > 0:
        day += dt.timedelta(days=1)
        if day.weekday() < 5 and day not in holidays:
            count -= 1
    return day


def _amort_payment(principal: Decimal, monthly_rate: Decimal, months: int) -> Decimal:
    if monthly_rate <= 0:
        return principal / Decimal(months)
    factor = (Decimal(1) + monthly_rate) ** (-months)
    return principal * monthly_rate / (Decimal(1) - factor)


def _amort_balance(principal: Decimal, monthly_rate: Decimal, months: int,
                   payment: Decimal, paid: int) -> Decimal:
    if monthly_rate <= 0:
        return principal - payment * paid
    grown = (Decimal(1) + monthly_rate) ** paid
    return principal * grown - payment * ((grown - 1) / monthly_rate)


# 1 closing disclosure cash-to-close


def _solve_cd(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Cdrule"))
    _need(p, ("price", "loan", "e", "f", "g", "h", "lc", "sc", "emd"))
    price = _money(p["price"])
    loan = _money(p["loan"])
    e = _money(p["e"])
    f = _money(p["f"])
    g = _money(p["g"])
    h = _money(p["h"])
    lender = _money(p["lc"])
    seller = _money(p["sc"])
    earnest = _money(p["emd"])
    amounts = {"A": Decimal(0), "B": Decimal(0), "C": Decimal(0)}
    ids: list[str] = []
    for record in _records(pairs, "Cdrows"):
        row_id, amount = _pipe(record, 2, "Cdrows")
        if row_id not in amounts:
            _fail("Cdrows ids must be A, B or C")
        if row_id in ids:
            _fail("Cdrows repeats an id")
        amounts[row_id] = _money(amount)
        ids.append(row_id)
    loan_costs = amounts["A"] + amounts["B"] + amounts["C"]
    other_costs = e + f + g + h
    total = loan_costs + other_costs
    credits = lender + seller
    cash = price - loan + total - credits - earnest
    return [
        ("ids", _joined(ids)),
        ("loan_costs", _s(loan_costs)),
        ("other_costs", _s(other_costs)),
        ("total_costs", _s(total)),
        ("credits", _s(credits)),
        ("earnest", _s(earnest)),
        ("cash_to_close", _s(cash)),
        ("verdict", _verdict(cash == price - loan + total - credits - earnest)),
    ]


# 2 concession net effective rent


def _solve_concession(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Rentrule"))
    _need(p, ("months", "upfront", "elapsed"))
    months = _int(p["months"], 1)
    upfront = _money(p["upfront"])
    elapsed = _int(p["elapsed"])
    gross = concessions = net = 0
    remaining = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Rentrows"):
        row_id, base_text, free_text, discount_text = _pipe(record, 4, "Rentrows")
        base = _money(base_text)
        free = _int(free_text)
        discount = _money(discount_text)
        if free > months:
            _fail("a Rentrows free month count exceeds the term")
        ids.append(row_id)
        unit_gross = base * Decimal(months)
        unit_concessions = base * Decimal(free) + discount * Decimal(months - free)
        unit_net = unit_gross - unit_concessions
        gross += unit_gross
        concessions += unit_concessions
        net += unit_net
        remaining += unit_concessions * Decimal(max(months - elapsed, 0)) / Decimal(months)
    remaining += upfront * Decimal(max(months - elapsed, 0)) / Decimal(months)
    concessions += upfront
    net -= upfront
    avg_ner = net / Decimal(months * len(ids))
    return [
        ("ids", _joined(ids)),
        ("units", str(len(ids))),
        ("gross_rent", _s(gross)),
        ("concessions", _s(concessions)),
        ("net_rent", _s(net)),
        ("avg_ner", _s(avg_ner)),
        ("remaining", _s(remaining)),
        ("verdict", _verdict(net > 0 and concessions < gross)),
    ]


# 3 condo warrantability ratio audit


def _solve_warrant(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Warrant"))
    _need(p, ("single", "comm", "delinq", "reserve"))
    single_max = _dec(p["single"])
    comm_max = _dec(p["comm"])
    delinq_max = _dec(p["delinq"])
    reserve_min = _dec(p["reserve"])
    ids: list[str] = []
    single_fail = comm_fail = delinq_fail = reserve_fail = 0
    for record in _records(pairs, "Hoarows"):
        row_id, units_text, single_text, comm_text, delinq_text, reserve_text = _pipe(
            record, 6, "Hoarows")
        _int(units_text, 1)
        ids.append(row_id)
        if _dec(single_text) > single_max:
            single_fail += 1
        if _dec(comm_text) > comm_max:
            comm_fail += 1
        if _dec(delinq_text) > delinq_max:
            delinq_fail += 1
        if _dec(reserve_text) < reserve_min:
            reserve_fail += 1
    ok = single_fail == comm_fail == delinq_fail == reserve_fail == 0
    return [
        ("ids", _joined(ids)),
        ("projects", str(len(ids))),
        ("single_fail", str(single_fail)),
        ("commercial_fail", str(comm_fail)),
        ("delinq_fail", str(delinq_fail)),
        ("reserve_fail", str(reserve_fail)),
        ("verdict", _verdict(ok)),
    ]


# 4 contract contingency dates


def _solve_contingency(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Conting"))
    _need(p, ("insp", "appr", "loan", "close", "biz"))
    biz = p["biz"].lower()
    if biz not in ("yes", "no"):
        _fail("Conting biz must be yes or no")
    days = {name: _int(p[name], 1) for name in ("insp", "appr", "loan", "close")}
    holidays: set[dt.date] = set()
    for record in _records(pairs, "Holidayrows"):
        if _pipe(record, 1, "Holidayrows")[0]:
            holidays.add(_date(record))
    if biz == "yes":
        dates = {name: _business_days(asof, days[name], holidays) for name in days}
    else:
        dates = {name: asof + dt.timedelta(days=days[name]) for name in days}
    ordered = (dates["insp"] <= dates["appr"] <= dates["loan"] <= dates["close"])
    return [
        ("holidays", str(len(holidays))),
        ("inspection", dates["insp"].isoformat()),
        ("appraisal", dates["appr"].isoformat()),
        ("loan", dates["loan"].isoformat()),
        ("closing", dates["close"].isoformat()),
        ("verdict", _verdict(ordered)),
    ]


# 5 cost approach depreciation value


def _solve_cost(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Costrule"))
    _need(p, ("land", "age", "life", "cure"))
    land = _money(p["land"])
    age = _int(p["age"])
    life = _int(p["life"], 1)
    curable = _money(p["cure"])
    if age > life:
        _fail("Costrule age must not exceed life")
    rcn = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Sectionrows"):
        row_id, sqft_text, rate_text = _pipe(record, 3, "Sectionrows")
        ids.append(row_id)
        rcn += _int(sqft_text, 1) * _money(rate_text)
    physical = rcn * Decimal(age) / Decimal(life)
    dep = physical + curable
    value = land + rcn - dep
    return [
        ("ids", _joined(ids)),
        ("rcn", _s(rcn)),
        ("physical_dep", _s(physical)),
        ("functional_dep", _s(curable)),
        ("total_dep", _s(dep)),
        ("value", _s(value)),
        ("verdict", _verdict(value > 0)),
    ]


# 6 co-tenancy trigger check


def _solve_cotenancy(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Coten"))
    _need(p, ("min_open", "occ_min", "gla", "alt", "cure"))
    min_open = _int(p["min_open"], 1)
    occ_min = _dec(p["occ_min"])
    total_gla = _int(p["gla"], 1)
    alt_rent = _money(p["alt"])
    cure = _int(p["cure"], 1)
    ids: list[str] = []
    open_count = 0
    occupied = 0
    for record in _records(pairs, "Anchorrows"):
        row_id, status, gla_text = _pipe(record, 3, "Anchorrows")
        if status not in ("open", "closed"):
            _fail("Anchorrows status must be open or closed")
        ids.append(row_id)
        gla = _int(gla_text, 1)
        if status == "open":
            open_count += 1
            occupied += gla
    occ_pct = Decimal(occupied) / Decimal(total_gla) * Decimal(100)
    trigger = open_count < min_open or occ_pct < occ_min
    cure_end = asof + dt.timedelta(days=cure)
    return [
        ("ids", _joined(ids)),
        ("anchors", str(len(ids))),
        ("open_anchors", str(open_count)),
        ("occupancy_pct", _s(occ_pct)),
        ("trigger", _yes(trigger)),
        ("cure_end", cure_end.isoformat()),
        ("alt_rent", _s(alt_rent)),
        ("verdict", _verdict(not trigger)),
    ]


# 7 early termination buyout invoice


def _solve_buyout(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Buyout"))
    _need(p, ("months", "elapsed", "rate", "fee", "base"))
    months = _int(p["months"], 1)
    elapsed = _int(p["elapsed"])
    rate = _dec(p["rate"])
    fee_months = _int(p["fee"], 1)
    base_rent = _money(p["base"])
    if elapsed > months:
        _fail("Buyout elapsed must not exceed months")
    principal = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Costrows"):
        row_id, amount = _pipe(record, 2, "Costrows")
        ids.append(row_id)
        principal += _money(amount)
    monthly_rate = rate / Decimal(100) / Decimal(12)
    payment = _amort_payment(principal, monthly_rate, months)
    remaining = _amort_balance(principal, monthly_rate, months, payment, elapsed)
    fee = base_rent * Decimal(fee_months)
    buyout = remaining + fee
    return [
        ("ids", _joined(ids)),
        ("cost_base", _s(principal)),
        ("payment", _s(payment)),
        ("remaining", _s(remaining)),
        ("fee", _s(fee)),
        ("buyout", _s(buyout)),
        ("verdict", _verdict(remaining >= 0 and buyout > 0)),
    ]


# 8 easement acre payout


def _solve_easement(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Easement"))
    _need(p, ("fee", "perm", "temp"))
    fee = _money(p["fee"])
    perm_pct = _dec(p["perm"])
    temp_pct = _dec(p["temp"])
    if not 0 <= perm_pct <= 100 or not 0 <= temp_pct <= 100:
        _fail("Easement percentages must be between 0 and 100")
    perm_acres = temp_acres = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Striprows"):
        row_id, width_text, length_text, kind = _pipe(record, 4, "Striprows")
        ids.append(row_id)
        acres = Decimal(_int(width_text, 1) * _int(length_text, 1)) / Decimal(43560)
        if kind == "permanent":
            perm_acres += acres
        elif kind == "temporary":
            temp_acres += acres
        else:
            _fail("Striprows kind must be permanent or temporary")
    perm_payout = perm_acres * fee * perm_pct / Decimal(100)
    temp_payout = temp_acres * fee * temp_pct / Decimal(100)
    total = perm_payout + temp_payout
    return [
        ("ids", _joined(ids)),
        ("perm_acres", _s(perm_acres, 4)),
        ("temp_acres", _s(temp_acres, 4)),
        ("perm_payout", _s(perm_payout)),
        ("temp_payout", _s(temp_payout)),
        ("total_payout", _s(total)),
        ("verdict", _verdict(total > 0)),
    ]


# 9 escrow wire disbursement tie


def _solve_escrow(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Escrow"))
    _need(p, ("option", "closing"))
    option = _money(p["option"])
    closing = _money(p["closing"])
    wires = disb = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Ledgerrows"):
        row_id, kind, amount_text = _pipe(record, 3, "Ledgerrows")
        if kind not in ("wire", "disb"):
            _fail("Ledgerrows kind must be wire or disb")
        ids.append(row_id)
        amount = _money(amount_text)
        if kind == "wire":
            wires += amount
        else:
            disb += amount
    credits = option
    balance = wires + credits - disb - closing
    return [
        ("ids", _joined(ids)),
        ("wires", _s(wires)),
        ("credits", _s(credits)),
        ("disbursements", _s(disb + closing)),
        ("balance", _s(balance)),
        ("verdict", _verdict(balance == 0)),
    ]


# 10 ENERGY STAR EUI


def _solve_energy(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Energy"))
    _need(p, ("sqft", "weather", "target"))
    sqft = _int(p["sqft"], 1)
    weather = _dec(p["weather"])
    target = _dec(p["target"])
    if weather <= 0:
        _fail("Energy weather must be positive")
    electric = gas = 0
    ids: list[str] = []
    for record in _records(pairs, "Billrows"):
        row_id, fuel, usage_text = _pipe(record, 3, "Billrows")
        ids.append(row_id)
        usage = _int(usage_text, 0)
        if fuel == "electric":
            electric += usage
        elif fuel == "gas":
            gas += usage
        else:
            _fail("Billrows fuel must be electric or gas")
    kbtu = Decimal(electric) * Decimal("3.412") + Decimal(gas) * Decimal(100)
    site_eui = kbtu / Decimal(sqft)
    norm_eui = site_eui / weather
    return [
        ("ids", _joined(ids)),
        ("kbtu", _s(kbtu)),
        ("site_eui", _s(site_eui)),
        ("norm_eui", _s(norm_eui)),
        ("ready", _yes(norm_eui <= target)),
        ("verdict", _verdict(norm_eui <= target)),
    ]


# 11 RESPA escrow surplus refund


def _solve_respa(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Respa"))
    _need(p, ("cushion", "monthly", "collected"))
    cushion_months = _int(p["cushion"], 1)
    monthly = _money(p["monthly"])
    collected = _money(p["collected"])
    annual = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Disbrows"):
        row_id, amount_text = _pipe(record, 2, "Disbrows")
        ids.append(row_id)
        annual += _money(amount_text)
    cushion = monthly * Decimal(cushion_months)
    surplus = collected - annual
    refund = surplus >= Decimal("50.00")
    return [
        ("ids", _joined(ids)),
        ("annual_bills", _s(annual)),
        ("cushion", _s(cushion)),
        ("surplus", _s(surplus)),
        ("refund", _yes(refund)),
        ("verdict", _verdict(not refund)),
    ]


# 12 exclusive use conflict audit


def _solve_exclusive(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Exclusive"))
    _need(p, ("cat", "pct", "cap", "radius"))
    category = p["cat"].strip().lower()
    proposed = _dec(p["pct"])
    cap = _dec(p["cap"])
    radius = _dec(p["radius"])
    ids: list[str] = []
    conflicts = 0
    for record in _records(pairs, "Tenantrows"):
        row_id, tenant_cat, pct_text, miles_text = _pipe(record, 4, "Tenantrows")
        ids.append(row_id)
        if tenant_cat.strip().lower() != category:
            continue
        if _dec(miles_text) > radius:
            continue
        remaining = cap - _dec(pct_text)
        if proposed > remaining:
            conflicts += 1
    allowed = conflicts == 0
    return [
        ("ids", _joined(ids)),
        ("tenants", str(len(ids))),
        ("conflicts", str(conflicts)),
        ("allowed", _yes(allowed)),
        ("verdict", _verdict(allowed)),
    ]


# 13 fair housing ad audit


def _solve_fair_housing(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Listing"))
    _need(p, ("senior_ok",))
    senior_ok = p["senior_ok"].strip().lower()
    if senior_ok not in ("yes", "no"):
        _fail("Listing senior_ok must be yes or no")
    ids: list[str] = []
    flagged: list[str] = []
    spans: list[str] = []
    hits = 0
    for record in _records(pairs, "Phraserows"):
        row_id, phrase = _pipe(record, 2, "Phraserows")
        ids.append(row_id)
        lowered = phrase.lower()
        for term in FLAGGED_PHRASES:
            if term == "55+" and senior_ok == "yes":
                continue
            offset = lowered.find(term)
            if offset >= 0:
                hits += 1
                flagged.append(row_id)
                spans.append(f"{row_id}@{offset}")
                break
    return [
        ("ids", _joined(ids)),
        ("phrases", str(len(ids))),
        ("hits", str(hits)),
        ("flagged", _joined(flagged)),
        ("spans", _joined(spans)),
        ("verdict", _verdict(hits == 0)),
    ]


# 14 FEMA flood NFIP coverage


def _solve_flood(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Flood"))
    _need(p, ("zone", "loan", "cover", "cap"))
    zone = p["zone"].strip().upper()
    loan = _money(p["loan"])
    coverage = _money(p["cover"])
    cap = _money(p["cap"])
    rcv = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Structrows"):
        row_id, value_text = _pipe(record, 2, "Structrows")
        ids.append(row_id)
        rcv += _money(value_text)
    sfha = zone in {"A", "AE", "V", "VE"}
    required = min(loan, rcv, cap) if sfha else Decimal(0)
    short = max(Decimal(0), required - coverage)
    return [
        ("ids", _joined(ids)),
        ("zone", zone),
        ("sfha", _yes(sfha)),
        ("rcv", _s(rcv)),
        ("required", _s(required)),
        ("coverage", _s(coverage)),
        ("short", _s(short)),
        ("verdict", _verdict(short == 0)),
    ]


# 15 fix and flip profit tie-out


def _solve_flip(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Flip"))
    _need(p, ("buy", "close", "arv", "sellpct", "hold", "rate", "carry"))
    purchase = _money(p["buy"])
    closing = _money(p["close"])
    arv = _money(p["arv"])
    sell_pct = _dec(p["sellpct"])
    hold = _int(p["hold"], 1)
    rate = _dec(p["rate"])
    carry = _money(p["carry"])
    rehab = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Drawrows"):
        row_id, amount_text = _pipe(record, 2, "Drawrows")
        ids.append(row_id)
        rehab += _money(amount_text)
    interest = (purchase + closing + rehab) * rate / Decimal(100) * Decimal(hold) / Decimal(12)
    selling = arv * sell_pct / Decimal(100)
    all_in = purchase + closing + rehab + interest + carry + selling
    net = arv - all_in
    roi = net / all_in * Decimal(100)
    return [
        ("ids", _joined(ids)),
        ("rehab", _s(rehab)),
        ("interest", _s(interest)),
        ("selling", _s(selling)),
        ("all_in", _s(all_in)),
        ("net", _s(net)),
        ("roi_pct", _s(roi)),
        ("verdict", _verdict(net > 0)),
    ]


# 16 free rent abatement dates


def _solve_abatement(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Abate"))
    _need(p, ("term", "free", "rent", "buildout"))
    term = _int(p["term"], 1)
    free = _int(p["free"])
    rent = _money(p["rent"])
    buildout = _int(p["buildout"])
    if free > term:
        _fail("Abate free months must not exceed the term")
    milestones: dict[str, dt.date] = {}
    for record in _records(pairs, "Milestonerows"):
        name, date_text = _pipe(record, 2, "Milestonerows")
        key = name.strip().upper()
        if key not in {"DELIVERY", "COMMENCE", "OUTSIDE"}:
            _fail("Milestonerows names must be DELIVERY, COMMENCE and OUTSIDE")
        if key in milestones:
            _fail("Milestonerows repeats a milestone")
        milestones[key] = _date(date_text)
    if len(milestones) != 3:
        _fail("Milestonerows must hold DELIVERY, COMMENCE and OUTSIDE")
    delivery = milestones["DELIVERY"]
    commence = milestones["COMMENCE"]
    outside = milestones["OUTSIDE"]
    outside_ok = delivery + dt.timedelta(days=buildout) <= outside and commence <= outside
    rent_start = _add_months(commence, free)
    expiry = _add_months(commence, term) - dt.timedelta(days=1)
    free_value = rent * Decimal(free)
    return [
        ("milestones", "DELIVERY COMMENCE OUTSIDE"),
        ("free_value", _s(free_value)),
        ("rent_start", rent_start.isoformat()),
        ("expiry", expiry.isoformat()),
        ("outside_ok", _yes(outside_ok)),
        ("verdict", _verdict(outside_ok)),
    ]


# 17 ground lease reset math


def _solve_ground(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Ground"))
    _need(p, ("land", "pct", "floor", "ceil"))
    land = _money(p["land"])
    pct = _dec(p["pct"])
    floor = _money(p["floor"])
    ceiling = _money(p["ceil"])
    if floor > ceiling:
        _fail("Ground floor must not exceed the ceiling")
    ids: list[str] = []
    rents: list[str] = []
    clamped = 0
    annual = Decimal(0)
    for index, record in enumerate(_records(pairs, "Resetrows")):
        row_id, year_text, value_text = _pipe(record, 3, "Resetrows")
        _int(year_text, 1900)
        ids.append(row_id)
        value = _money(value_text)
        raw = value * pct / Decimal(100)
        amount = min(max(raw, floor), ceiling)
        if amount != raw:
            clamped += 1
        if index == 0:
            annual = amount
        rents.append(_s(amount))
    monthly = annual / Decimal(12)
    return [
        ("ids", _joined(ids)),
        ("resets", str(len(ids))),
        ("annual_rent", _s(annual)),
        ("monthly_rent", _s(monthly)),
        ("clamped", str(clamped)),
        ("verdict", _verdict(floor <= annual <= ceiling)),
    ]


# 18 HAP and tenant rent split


def _solve_hap(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Hap"))
    _need(p, ("utility", "tol"))
    utility = _money(p["utility"])
    tol = _money(p["tol"])
    ids: list[str] = []
    contract_sum = hap_sum = tenant_sum = Decimal(0)
    mismatch = 0
    for record in _records(pairs, "Unitrows"):
        row_id, contract_text, hap_text, tenant_text = _pipe(record, 4, "Unitrows")
        ids.append(row_id)
        contract = _money(contract_text)
        hap = _money(hap_text)
        tenant = _money(tenant_text)
        expected = contract - hap - utility
        if abs(expected - tenant) > tol:
            mismatch += 1
        contract_sum += contract
        hap_sum += hap
        tenant_sum += tenant
    tie = hap_sum + tenant_sum + utility * Decimal(len(ids)) == contract_sum
    return [
        ("ids", _joined(ids)),
        ("units", str(len(ids))),
        ("contract", _s(contract_sum)),
        ("hap", _s(hap_sum)),
        ("tenant", _s(tenant_sum)),
        ("mismatch", str(mismatch)),
        ("verdict", _verdict(mismatch == 0 and tie)),
    ]


# 19 HELOC draw and repayment split


def _solve_heloc(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Heloc"))
    _need(p, ("limit", "prime", "margin", "term", "days"))
    limit = _money(p["limit"])
    rate = _dec(p["prime"]) + _dec(p["margin"])
    term = _int(p["term"], 1)
    days = _int(p["days"], 1)
    weighted = Decimal(0)
    ids: list[str] = []
    for record in _records(pairs, "Helocrows"):
        row_id, draw_days_text, amount_text = _pipe(record, 3, "Helocrows")
        ids.append(row_id)
        weighted += Decimal(_int(draw_days_text, 0)) * _money(amount_text)
    adb = weighted / Decimal(days)
    interest = adb * rate / Decimal(100)
    payment = _amort_payment(adb, rate / Decimal(100) / Decimal(12), term)
    return [
        ("ids", _joined(ids)),
        ("adb", _s(adb)),
        ("rate", _s(rate)),
        ("interest", _s(interest)),
        ("payment", _s(payment)),
        ("verdict", _verdict(adb <= limit and payment > 0)),
    ]


# 20 historic COA permit checklist


def _solve_coa(pairs: list[tuple[str, str]], entity: str, asof: dt.date) -> list[tuple[str, str]]:
    p = _settings(_one(pairs, "Coa"))
    _need(p, ("district", "hearing_days"))
    district = p["district"].strip().lower()
    if district not in ("yes", "no"):
        _fail("Coa district must be yes or no")
    hearing_days = _int(p["hearing_days"], 1)
    ids: list[str] = []
    hearing = staff = 0
    for record in _records(pairs, "Workrows"):
        row_id, item, action = _pipe(record, 3, "Workrows")
        ids.append(row_id)
        route = COA_RULES.get((item.strip().lower(), action.strip().lower()))
        if route is None:
            route = "hearing"
        if route == "hearing":
            hearing += 1
        else:
            staff += 1
    deadline = asof + dt.timedelta(days=hearing_days)
    return [
        ("ids", _joined(ids)),
        ("works", str(len(ids))),
        ("hearing_items", str(hearing)),
        ("staff_items", str(staff)),
        ("deadline", deadline.isoformat()),
        ("verdict", _verdict(hearing + staff == len(ids))),
    ]


SOLVERS = {
    TASK_IDS[0]: _solve_cd,
    TASK_IDS[1]: _solve_concession,
    TASK_IDS[2]: _solve_warrant,
    TASK_IDS[3]: _solve_contingency,
    TASK_IDS[4]: _solve_cost,
    TASK_IDS[5]: _solve_cotenancy,
    TASK_IDS[6]: _solve_buyout,
    TASK_IDS[7]: _solve_easement,
    TASK_IDS[8]: _solve_escrow,
    TASK_IDS[9]: _solve_energy,
    TASK_IDS[10]: _solve_respa,
    TASK_IDS[11]: _solve_exclusive,
    TASK_IDS[12]: _solve_fair_housing,
    TASK_IDS[13]: _solve_flood,
    TASK_IDS[14]: _solve_flip,
    TASK_IDS[15]: _solve_abatement,
    TASK_IDS[16]: _solve_ground,
    TASK_IDS[17]: _solve_hap,
    TASK_IDS[18]: _solve_heloc,
    TASK_IDS[19]: _solve_coa,
}


def proof_of(task_id: str, lines: list[str]) -> str:
    body = task_id + "\n" + "\n".join(lines)
    return hashlib.sha256(body.encode("ascii")).hexdigest()[:16]


def build_result(task_id: str, pairs: list[tuple[str, str]]) -> dict[str, Any]:
    entity, asof = _entity_date(pairs)
    lines = [f"entity: {entity}", f"date: {asof.isoformat()}"]
    lines.extend(f"{label}: {value}" for label, value in SOLVERS[task_id](pairs, entity, asof))
    lines.append(f"proof: {proof_of(task_id, lines)}")
    return {"task_id": task_id, "lines": lines}


def render(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        _fail("the card is empty")
    try:
        card = json.loads(text)
    except ValueError as exc:
        raise CardError("the card is not valid JSON") from exc
    if not isinstance(card, dict):
        _fail("the card must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("the card must have exactly task_id and lines")
    task_id = card["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("task_id must be one of the twenty supported task ids")
    lines = card["lines"]
    pairs = parse_lines(lines)
    _entity_date(pairs)
    check_signature(task_id, pairs)
    answer = build_result(task_id, pairs)
    return json.dumps(answer, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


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
        print(f"FIX: {exc}")
        return 1
    except Exception:
        print("FIX: The card could not be rendered. Output one JSON card with task_id and a lines array.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
