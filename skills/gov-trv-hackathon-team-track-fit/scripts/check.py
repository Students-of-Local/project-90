#!/usr/bin/env python3
"""Deterministic two-layer checker for the travel, hospitality and events card skill.

Layer 1 (runtime) reads only the case input brief, parses it independently,
recomputes every grounded entity, date, row and amount with Decimal math, and
compares the candidate rows against that recomputation with rule-only FIX
lines. It never reads expected output or a case id.

Layer 2 (grade) runs layer 1, requires the candidate card to equal the case
expected card, proves the expected card ties out to the brief, and then runs
one dedicated grader per task that checks the domain invariants again.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "gov-trv-hackathon-team-track-fit",
    "gov-trv-hostel-dorm-bunk-assign",
    "gov-trv-hotel-franchise-royalty-tie",
    "gov-trv-hotel-night-audit-tie",
    "gov-trv-hotel-overbook-walk-cost",
    "gov-trv-housekeeping-credit-board",
    "gov-trv-housing-bureau-multihotel",
    "gov-trv-incidental-valet-lateout",
    "gov-trv-irs-meal-entertain-50pct",
    "gov-trv-longstay-30day-tax-exempt",
    "gov-trv-lost-receipt-affidavit-qa",
    "gov-trv-loyalty-redemption-reimb",
    "gov-trv-marina-slip-loa-draft-fit",
    "gov-trv-mie-provided-meal-deduct",
    "gov-trv-motorcoach-fmcsa-10h-15h",
    "gov-trv-museum-timed-entry-pacing",
    "gov-trv-ota-expedia-comm-reconcile",
    "gov-trv-party-rental-weekend-inv",
    "gov-trv-pos-toast-square-daily-tie",
    "gov-trv-poster-board-grid-assign",
)

CUES: dict[str, str] = {
    TASK_IDS[0]: "hackathon team track fit",
    TASK_IDS[1]: "hostel dorm bunk assign",
    TASK_IDS[2]: "hotel franchise royalty tie",
    TASK_IDS[3]: "hotel night audit tie",
    TASK_IDS[4]: "overbook walk cost",
    TASK_IDS[5]: "housekeeping credit board",
    TASK_IDS[6]: "housing bureau pickup rollup",
    TASK_IDS[7]: "incidental valet lateout",
    TASK_IDS[8]: "irs meal entertain split",
    TASK_IDS[9]: "longstay 30 day refund",
    TASK_IDS[10]: "lost receipt affidavit qa",
    TASK_IDS[11]: "loyalty award reimburse",
    TASK_IDS[12]: "marina slip fit",
    TASK_IDS[13]: "mie provided meal deduct",
    TASK_IDS[14]: "motorcoach duty limits",
    TASK_IDS[15]: "museum timed entry pacing",
    TASK_IDS[16]: "ota commission reconcile",
    TASK_IDS[17]: "party rental stock check",
    TASK_IDS[18]: "pos daily close tie",
    TASK_IDS[19]: "poster board grid assign",
}

PARAM_KEY: dict[str, str] = {
    TASK_IDS[0]: "rules",
    TASK_IDS[1]: "beds",
    TASK_IDS[2]: "rates",
    TASK_IDS[3]: "ledger",
    TASK_IDS[4]: "walk",
    TASK_IDS[5]: "shift",
    TASK_IDS[6]: "block",
    TASK_IDS[7]: "charge",
    TASK_IDS[8]: "split",
    TASK_IDS[9]: "exempt",
    TASK_IDS[10]: "policy",
    TASK_IDS[11]: "occ",
    TASK_IDS[12]: "berth",
    TASK_IDS[13]: "perdiem",
    TASK_IDS[14]: "limits",
    TASK_IDS[15]: "gallery",
    TASK_IDS[16]: "commission",
    TASK_IDS[17]: "stock",
    TASK_IDS[18]: "close",
    TASK_IDS[19]: "grid",
}

RECORD_KEY: dict[str, str] = {
    TASK_IDS[0]: "roster",
    TASK_IDS[1]: "guests",
    TASK_IDS[2]: "folios",
    TASK_IDS[3]: "tenders",
    TASK_IDS[4]: "walks",
    TASK_IDS[5]: "boards",
    TASK_IDS[6]: "hotels",
    TASK_IDS[7]: "stays",
    TASK_IDS[8]: "meals",
    TASK_IDS[9]: "charges",
    TASK_IDS[10]: "claims",
    TASK_IDS[11]: "awards",
    TASK_IDS[12]: "hulls",
    TASK_IDS[13]: "trips",
    TASK_IDS[14]: "drives",
    TASK_IDS[15]: "entries",
    TASK_IDS[16]: "bookings",
    TASK_IDS[17]: "orders",
    TASK_IDS[18]: "tills",
    TASK_IDS[19]: "posters",
}

CARD_KEYS = frozenset({"task_id", "lines"})
GENERIC_TAGS = frozenset({"task", "task_id", "entity", "date"})

LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*:\s*(.*)$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*=\s*(.*)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
ENTITY_RE = re.compile(r"^(?P<name>[^|]+?)\s*\|\s*(?:Date\s*[:=]\s*)?(?P<date>\d{4}-\d{2}-\d{2})\s*$", re.I)

ELECTRIC_CENTS = {30: 900, 50: 1800, 100: 3000}


class CardFault(Exception):
    """A rule-only card fault."""


def _fault(message: str) -> None:
    raise CardFault(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def _cued(cue: str) -> str | None:
    key = _norm(cue)
    if not key:
        return None
    for task_id in TASK_IDS:
        if _norm(CUES[task_id]) == key or _norm(task_id) == key:
            return task_id
    return None


def _records(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in text.splitlines():
        line = re.sub(r"^[-*\u2022]\s+", "", raw.strip())
        if not line:
            continue
        if "<" in line or ">" in line:
            _fault("FIX: the brief must carry real data, never angle-bracket placeholders.")
        header = ENTITY_RE.match(line)
        if header is not None:
            name = re.sub(r"^Entity\s*:\s*", "", header.group("name").strip(), flags=re.I)
            out.append({"tag": "entity", "pairs": {"date": header.group("date").strip()}, "scalar": name})
            continue
        if ":" not in line and "=" not in line:
            continue
        labelled = LABEL_RE.match(line)
        if labelled is not None:
            tag = _norm(labelled.group(1))
            rest = labelled.group(2).strip()
        else:
            paired = PAIR_RE.match(line)
            if paired is None:
                continue
            tag = _norm(paired.group(1))
            rest = paired.group(2).strip()
        if not tag:
            continue
        fields = [field.strip() for field in rest.split(";") if field.strip()]
        pairs: dict[str, str] = {}
        scalar: str | None = None
        if fields and all("=" in field for field in fields):
            for field in fields:
                key, _, value = field.partition("=")
                if key.strip():
                    pairs[_norm(key)] = value.strip()
        else:
            scalar = rest
        out.append({"tag": tag, "pairs": pairs, "scalar": scalar})
    return out


def _signature(records: list[dict[str, Any]]) -> set[str]:
    keys: set[str] = set()
    for record in records:
        tag = str(record["tag"])
        if not tag or tag in GENERIC_TAGS:
            continue
        keys.add(tag)
        keys.update(str(key) for key in record["pairs"])
    return keys


def required_keys(task_id: str) -> frozenset[str]:
    return frozenset({_norm(PARAM_KEY[task_id]), _norm(RECORD_KEY[task_id])})


def _cue_of(records: list[dict[str, Any]]) -> str:
    for record in records:
        if record["tag"] == "task":
            if record["scalar"]:
                return record["scalar"]
            if record["pairs"]:
                return next(iter(record["pairs"].values()))
    return ""


def _record(records: list[dict[str, Any]], tag: str) -> dict[str, Any]:
    for record in records:
        if record["tag"] == tag:
            return record
    _fault("FIX: the brief must carry the " + tag.upper() + " line.")
    raise AssertionError("unreachable")


def _pairs(records: list[dict[str, Any]], tag: str) -> dict[str, str]:
    record = _record(records, tag)
    pairs = record["pairs"]
    if not pairs:
        _fault("FIX: the " + tag.upper() + " line must carry key=value fields.")
    return pairs


def _atoms(records: list[dict[str, Any]], tag: str) -> list[list[str]]:
    record = _record(records, tag)
    text = record["scalar"] or ""
    chunks = [chunk.strip() for chunk in text.split(";") if chunk.strip()]
    if not chunks:
        _fault("FIX: the " + tag.upper() + " line must carry semicolon-separated rows.")
    return [[item.strip() for item in chunk.split(",")] for chunk in chunks]


def _get(pairs: dict[str, str], key: str) -> str:
    value = pairs.get(key)
    if value is None or not value.strip():
        _fault("FIX: the " + key.upper() + " field must be copied from the brief.")
    return value.strip()


def _dec(text: str) -> Decimal:
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError, AttributeError):
        _fault("FIX: a copied value is not a number.")
        raise AssertionError("unreachable")
    if not value.is_finite():
        _fault("FIX: a copied value is not a finite number.")
    return value


def _money(text: str) -> Decimal:
    value = _dec(text)
    if value < 0:
        _fault("FIX: money amounts must not be negative.")
    return value


def _whole(text: str, low: int = 0) -> int:
    text = text.strip()
    if not re.fullmatch(r"-?\d+", text):
        _fault("FIX: a copied count is not a whole number.")
        raise AssertionError("unreachable")
    number = int(text, 10)
    if number < low:
        _fault("FIX: a copied count is below its allowed floor.")
    return number


def _date(text: str) -> dt.date:
    text = text.strip()
    if not DATE_RE.match(text):
        _fault("FIX: every date must be written YYYY-MM-DD.")
        raise AssertionError("unreachable")
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        _fault("FIX: a copied date is not a real calendar date.")
        raise AssertionError("unreachable")


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _ids(rows: list[list[str]], width: int) -> list[str]:
    seen: list[str] = []
    for row in rows:
        if len(row) != width:
            _fault("FIX: every row must carry the exact field count of the brief.")
        if not row[0]:
            _fault("FIX: every row must carry its identifier.")
        if row[0] in seen:
            _fault("FIX: every row identifier must be unique.")
        seen.append(row[0])
    return seen


def _entity(records: list[dict[str, Any]]) -> tuple[str, dt.date]:
    record = _record(records, "entity")
    name = (record["scalar"] or "").strip()
    if not name:
        _fault("FIX: the Entity line must carry the entity name.")
    raw = record["pairs"].get("date") or ""
    return name, _date(raw)


# --- independent recomputation ---


def _rows_hackathon(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    rules = _pairs(records, "rules")
    low = _whole(_get(rules, "min"), 1)
    high = _whole(_get(rules, "max"), 1)
    if low < 2 or high > 4 or low > high:
        _fault("FIX: the team size rule must sit inside two through four.")
    rows = _atoms(records, "roster")
    _ids(rows, 5)
    per: list[str] = []
    valid = 0
    for team, members, dupes, mentor, repo in rows:
        count = _whole(members, 1)
        repeated = _whole(dupes)
        has_mentor = _whole(mentor)
        has_repo = _whole(repo)
        if has_mentor > 1 or has_repo > 1:
            _fault("FIX: the mentor and repo flags must be zero or one.")
        ok = low <= count <= high and repeated == 0 and has_mentor == 1 and has_repo == 1
        valid += 1 if ok else 0
        per.append(f"{team}: {'ok' if ok else 'bad'}")
    return [*per, f"Teams: {len(rows)}", f"Valid: {valid}", f"Verdict: {'PASS' if valid == len(rows) else 'FAIL'}"]


def _rows_hostel(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    beds = _pairs(records, "beds")
    female = _whole(_get(beds, "female"))
    mixed = _whole(_get(beds, "mixed"))
    lower = _whole(_get(beds, "lower"))
    rows = _atoms(records, "guests")
    _ids(rows, 4)
    per: list[str] = []
    fem = mal = low_need = nights = 0
    for guest, gender, stay, need in rows:
        if gender not in {"F", "M"}:
            _fault("FIX: every guest gender must be F or M.")
        count = _whole(stay, 1)
        need_lower = _whole(need)
        if need_lower > 1:
            _fault("FIX: the lower-bunk flag must be zero or one.")
        nights += count
        low_need += need_lower
        if gender == "F":
            fem += 1
        else:
            mal += 1
        fit = female + mixed > 0 if gender == "F" else mixed > 0
        if need_lower == 1 and lower == 0:
            fit = False
        per.append(f"{guest}: {'fit' if fit else 'no'}")
    ok = fem <= female + mixed and mal <= mixed and low_need <= lower
    return [*per, f"Nights: {nights}", f"Verdict: {'PASS' if ok else 'FAIL'}"]


def _rows_franchise(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    rates = _pairs(records, "rates")
    royalty = _dec(_get(rates, "royalty"))
    marketing = _dec(_get(rates, "marketing"))
    loyalty = _dec(_get(rates, "loyalty"))
    gds = _dec(_get(rates, "gds"))
    for pct in (royalty, marketing, loyalty, gds):
        if pct < 0:
            _fault("FIX: every franchise rate must not be negative.")
    rows = _atoms(records, "folios")
    _ids(rows, 3)
    per: list[str] = []
    totals = [Decimal(0), Decimal(0), Decimal(0), Decimal(0)]
    for folio, revenue, reservations in rows:
        gross = _money(revenue)
        count = _whole(reservations)
        fees = [
            _q(gross * royalty / 100),
            _q(gross * marketing / 100),
            _q(gross * loyalty / 100),
            _q(gds * count),
        ]
        totals = [totals[index] + fees[index] for index in range(4)]
        per.append(f"{folio}: {_s(sum(fees))}")
    return [
        *per,
        f"Royalty: {_s(totals[0])}",
        f"Marketing: {_s(totals[1])}",
        f"Loyalty: {_s(totals[2])}",
        f"Gds: {_s(totals[3])}",
        f"Total: {_s(sum(totals))}",
    ]


def _rows_night_audit(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ledger = _pairs(records, "ledger")
    rooms = _money(_get(ledger, "rooms"))
    food = _money(_get(ledger, "fnb"))
    tax = _money(_get(ledger, "tax"))
    charges = rooms + food + tax
    rows = _atoms(records, "tenders")
    _ids(rows, 2)
    settled = Decimal(0)
    for _, amount in rows:
        settled += _money(amount)
    diff = charges - settled
    return [
        f"Charges: {_s(charges)}",
        f"Tenders: {_s(settled)}",
        f"Diff: {_s(diff)}",
        f"Verdict: {'PASS' if diff == 0 else 'FAIL'}",
    ]


def _rows_overbook(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    walk = _pairs(records, "walk")
    cab = _money(_get(walk, "cab"))
    call = _money(_get(walk, "call"))
    ota = _money(_get(walk, "ota"))
    rows = _atoms(records, "walks")
    _ids(rows, 3)
    per: list[str] = []
    total = Decimal(0)
    for guest, room, tax in rows:
        cost = _q(_money(room) + _money(tax) + cab + call - ota)
        total += cost
        per.append(f"{guest}: {_s(cost)}")
    return [*per, f"Net: {_s(total)}", f"Verdict: {'PASS' if total >= 0 else 'FAIL'}"]


def _rows_housekeeping(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    shift = _pairs(records, "shift")
    cap = _dec(_get(shift, "cap"))
    rates = {
        "C": _dec(_get(shift, "checkout")),
        "S": _dec(_get(shift, "stayover")),
        "U": _dec(_get(shift, "suite")),
    }
    limit = _dec(_get(shift, "spread"))
    rows = _atoms(records, "boards")
    credits: dict[str, Decimal] = {}
    for row in rows:
        if len(row) != 3 or not row[0] or not row[1]:
            _fault("FIX: every board row must carry attendant, type and count.")
        attendant, kind, count = row
        if kind not in rates:
            _fault("FIX: every board room type must be C, S or U.")
        credits[attendant] = credits.get(attendant, Decimal(0)) + _whole(count, 1) * rates[kind]
    values = [credits[key] for key in credits]
    spread = max(values) - min(values)
    ok = all(value <= cap for value in values) and spread <= limit
    return [
        *(f"{key}: {_s(value)}" for key, value in credits.items()),
        f"Spread: {_s(spread)}",
        f"Verdict: {'PASS' if ok else 'FAIL'}",
    ]


def _rows_housing(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    block = _pairs(records, "block")
    attrition = _dec(_get(block, "attrition"))
    nights = _whole(_get(block, "nights"), 1)
    if attrition < 0 or attrition > 100:
        _fault("FIX: the attrition floor must be a percentage from zero through one hundred.")
    rows = _atoms(records, "hotels")
    _ids(rows, 3)
    per: list[str] = []
    contracted_rooms = 0
    picked_rooms = 0
    short = 0
    for hotel, booked, picked in rows:
        booked_count = _whole(booked, 1)
        picked_count = _whole(picked)
        contracted_rooms += booked_count
        picked_rooms += picked_count
        if Decimal(picked_count) < Decimal(booked_count) * attrition / 100:
            short += 1
            per.append(f"{hotel}: short")
        else:
            per.append(f"{hotel}: ok")
    contracted = contracted_rooms * nights
    picked_total = picked_rooms * nights
    ratio = _q(Decimal(picked_total) / Decimal(contracted) * 100)
    return [
        *per,
        f"RoomNights: {contracted}",
        f"Pickup: {_s(ratio)}",
        f"Verdict: {'PASS' if short == 0 else 'FAIL'}",
    ]


def _rows_incidental(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    charge = _pairs(records, "charge")
    valet = _money(_get(charge, "valet"))
    late = _money(_get(charge, "late"))
    pet = _money(_get(charge, "pet"))
    tier = _get(charge, "tier").lower()
    waived = tier in {"platinum", "diamond"}
    rows = _atoms(records, "stays")
    _ids(rows, 4)
    per: list[str] = []
    total = Decimal(0)
    waived_total = Decimal(0)
    for stay, nights, lateout, pets in rows:
        count = _whole(nights, 1)
        late_flag = _whole(lateout)
        pet_count = _whole(pets)
        if late_flag > 1:
            _fault("FIX: the late-checkout flag must be zero or one.")
        amount = _q(valet * count)
        if late_flag == 1:
            if waived:
                waived_total += late
            else:
                amount += late
        if pet_count > 0:
            amount += pet
        amount = _q(amount)
        total += amount
        per.append(f"{stay}: {_s(amount)}")
    return [*per, f"Waived: {_s(waived_total)}", f"Total: {_s(total)}"]


def _rows_irs_meal(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    split = _pairs(records, "split")
    table = {
        "travel": _dec(_get(split, "travel")),
        "staff": _dec(_get(split, "staff")),
        "client": _dec(_get(split, "client")),
    }
    for pct in table.values():
        if pct < 0 or pct > 100:
            _fault("FIX: every deduction percentage must fall from zero through one hundred.")
    rows = _atoms(records, "meals")
    _ids(rows, 4)
    per: list[str] = []
    deductible = Decimal(0)
    gross = Decimal(0)
    missing = 0
    for meal, kind, amount, attendees in rows:
        if kind not in table:
            _fault("FIX: every meal class must be travel, staff or client.")
        value = _money(amount)
        heads = _whole(attendees)
        if heads < 1:
            missing += 1
        share = _q(value * table[kind] / 100)
        deductible += share
        gross += value
        per.append(f"{meal}: {_s(share)}")
    denied = gross - deductible
    return [
        *per,
        f"Deductible: {_s(deductible)}",
        f"Denied: {_s(denied)}",
        f"Verdict: {'PASS' if missing == 0 else 'FAIL'}",
    ]


def _rows_longstay(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    exempt = _pairs(records, "exempt")
    nights = _whole(_get(exempt, "nights"), 1)
    city = _dec(_get(exempt, "city"))
    state = _dec(_get(exempt, "state"))
    if city < 0 or state < 0:
        _fault("FIX: the occupancy tax rates must not be negative.")
    free_nights = max(0, nights - 30)
    rate = (city + state) / 100
    rows = _atoms(records, "charges")
    _ids(rows, 2)
    per: list[str] = []
    refund = Decimal(0)
    for name, nightly in rows:
        amount = _money(nightly)
        rebate = _q(amount * free_nights * rate)
        refund += rebate
        per.append(f"{name}: {_s(rebate)}")
    return [
        *per,
        f"ExemptNights: {free_nights}",
        f"Refund: {_s(refund)}",
        f"Verdict: {'PASS' if nights > 30 else 'FAIL'}",
    ]


def _rows_lost_receipt(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    policy = _pairs(records, "policy")
    limit = _money(_get(policy, "limit"))
    cap = _whole(_get(policy, "cap"))
    signoff = _whole(_get(policy, "signoff"))
    if signoff > 1:
        _fault("FIX: the signoff flag must be zero or one.")
    rows = _atoms(records, "claims")
    _ids(rows, 3)
    per: list[str] = []
    bad = 0
    for claim, amount, signed in rows:
        value = _money(amount)
        has_sign = _whole(signed)
        if value > limit:
            bad += 1
            per.append(f"{claim}: over")
        elif signoff == 1 and has_sign != 1:
            bad += 1
            per.append(f"{claim}: no-sign")
        else:
            per.append(f"{claim}: ok")
    over_cap = len(rows) > cap
    return [
        *per,
        f"Claims: {len(rows)}",
        f"Verdict: {'PASS' if bad == 0 and not over_cap else 'FAIL'}",
    ]


def _rows_loyalty(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    occ = _pairs(records, "occ")
    floor = _dec(_get(occ, "floor"))
    flat = _money(_get(occ, "flat"))
    share = _dec(_get(occ, "adr_pct"))
    if floor < 0 or floor > 100 or share < 0 or share > 100:
        _fault("FIX: the occupancy floor and ADR share must be percentages.")
    rows = _atoms(records, "awards")
    _ids(rows, 3)
    per: list[str] = []
    total = Decimal(0)
    tiered = 0
    lowest = None
    for award, occupancy, adr in rows:
        level = _dec(occupancy)
        if level < 0 or level > 100:
            _fault("FIX: every award occupancy must be a percentage from zero through one hundred.")
        rate = _money(adr)
        if level >= floor:
            payout = _q(rate * share / 100)
            tiered += 1
        else:
            payout = flat
        total += payout
        lowest = payout if lowest is None else min(lowest, payout)
        per.append(f"{award}: {_s(payout)}")
    assert lowest is not None
    return [
        *per,
        f"Total: {_s(total)}",
        f"Tier: {tiered}",
        f"Verdict: {'PASS' if lowest >= flat else 'FAIL'}",
    ]


def _rows_marina(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    berth = _pairs(records, "berth")
    max_loa = _dec(_get(berth, "loa"))
    max_beam = _dec(_get(berth, "beam"))
    max_draft = _dec(_get(berth, "draft"))
    rate = _money(_get(berth, "rate"))
    amps = _whole(_get(berth, "amps"))
    if max_loa <= 0 or max_beam <= 0 or max_draft <= 0:
        _fault("FIX: every berth limit must be positive.")
    rows = _atoms(records, "hulls")
    _ids(rows, 5)
    per: list[str] = []
    slips = 0
    all_fit = True
    for boat, loa, beam, draft, power in rows:
        length = _dec(loa)
        width = _dec(beam)
        depth = _dec(draft)
        amps_need = _whole(power)
        if amps_need not in ELECTRIC_CENTS:
            _fault("FIX: every boat shore power must be 30, 50 or 100 amps.")
        fit = length <= max_loa and width <= max_beam and depth <= max_draft and amps_need <= amps
        if fit:
            total = _q(length * rate + Decimal(ELECTRIC_CENTS[amps_need]) / 100)
            slips += 1
            per.append(f"{boat}: {_s(total)}")
        else:
            all_fit = False
            per.append(f"{boat}: no")
    return [*per, f"Slips: {slips}", f"Verdict: {'PASS' if all_fit else 'FAIL'}"]


def _rows_mie(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    perdiem = _pairs(records, "perdiem")
    full = _money(_get(perdiem, "full"))
    table = {
        "B": _dec(_get(perdiem, "bfast")),
        "L": _dec(_get(perdiem, "lunch")),
        "D": _dec(_get(perdiem, "dinner")),
    }
    rows = _atoms(records, "trips")
    if len(rows) < 1:
        _fault("FIX: the TRIPS line must carry at least one day.")
    per: list[str] = []
    total = Decimal(0)
    for row in rows:
        if len(row) < 1 or not row[0]:
            _fault("FIX: every trip row must start with its day label.")
        day = row[0]
        pct = Decimal(0)
        seen: set[str] = set()
        for meal in row[1:]:
            key = meal.upper()
            if key not in table:
                _fault("FIX: every provided meal must be B, L or D.")
            if key in seen:
                _fault("FIX: every provided meal must appear once in a day.")
            seen.add(key)
            pct += table[key]
        allowance = _q(full - full * pct / 100)
        if allowance < 0:
            allowance = Decimal(0)
        total += allowance
        per.append(f"{day}: {_s(allowance)}")
    saved = _q(full * len(rows) - total)
    return [*per, f"Total: {_s(total)}", f"Saved: {_s(saved)}"]


def _rows_motorcoach(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    limits = _pairs(records, "limits")
    drive = _dec(_get(limits, "drive"))
    duty = _dec(_get(limits, "duty"))
    rest = _dec(_get(limits, "rest"))
    if drive <= 0 or duty <= 0 or rest <= 0:
        _fault("FIX: every safety limit must be positive.")
    rows = _atoms(records, "drives")
    _ids(rows, 4)
    per: list[str] = []
    breaches = 0
    for day, drove, on_duty, slept in rows:
        d = _dec(drove)
        h = _dec(on_duty)
        r = _dec(slept)
        ok = d <= drive and h <= duty and r >= rest
        breaches += 0 if ok else 1
        per.append(f"{day}: {'ok' if ok else 'bad'}")
    return [*per, f"Breaches: {breaches}", f"Verdict: {'PASS' if breaches == 0 else 'FAIL'}"]


def _rows_museum(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    gallery = _pairs(records, "gallery")
    cap = _whole(_get(gallery, "cap"), 1)
    dwell = _whole(_get(gallery, "dwell"), 1)
    slot = _whole(_get(gallery, "slot"), 1)
    windows = (dwell + slot - 1) // slot
    rows = _atoms(records, "entries")
    loads: list[tuple[int, int]] = []
    last = -1
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every entry row must carry time, visitors and coach count.")
        match = TIME_RE.match(row[0].strip())
        if match is None:
            _fault("FIX: every entry time must be written HH:MM.")
        minute = int(match.group(1)) * 60 + int(match.group(2))
        if minute <= last:
            _fault("FIX: entry times must ascend down the ENTRIES line.")
        last = minute
        visitors = _whole(row[1])
        coach = _whole(row[2])
        loads.append((minute, visitors + coach))
    per: list[str] = []
    peak = 0
    for index, (minute, load) in enumerate(loads):
        active = sum(load for _, load in loads[max(0, index - windows + 1) : index + 1])
        peak = max(peak, active)
        per.append(f"Slot {minute // 60:02d}{minute % 60:02d}: {active}")
    return [*per, f"Peak: {peak}", f"Verdict: {'PASS' if peak <= cap else 'FAIL'}"]


def _rows_ota(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    commission = _pairs(records, "commission")
    pct = _dec(_get(commission, "rate"))
    net_flag = _whole(_get(commission, "net"))
    if pct < 0 or pct > 100 or net_flag > 1:
        _fault("FIX: the commission rate must be a percentage and net must be zero or one.")
    rows = _atoms(records, "bookings")
    _ids(rows, 4)
    per: list[str] = []
    total = Decimal(0)
    no_show = 0
    for booking, booked, stayed, rate in rows:
        want = _whole(booked, 1)
        got = _whole(stayed)
        if got > want:
            _fault("FIX: stayed nights must not exceed booked nights.")
        nightly = _money(rate)
        if got == 0:
            no_show += 1
            fee = Decimal(0)
        else:
            fee = _q(nightly * got * pct / 100)
        total += fee
        per.append(f"{booking}: {_s(fee)}")
    return [*per, f"NoShow: {no_show}", f"Total: {_s(total)}"]


def _rows_party(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    stock = _pairs(records, "stock")
    owned = [_whole(_get(stock, "chairs")), _whole(_get(stock, "tents")), _whole(_get(stock, "linens"))]
    turn = _whole(_get(stock, "turn"))
    rows = _atoms(records, "orders")
    _ids(rows, 6)
    spans: list[tuple[int, int, list[int]]] = []
    first = None
    last = None
    for _, start, end, chairs, tents, linens in rows:
        s = _whole(start)
        e = _whole(end)
        if e < s:
            _fault("FIX: every order end day must not precede its start day.")
        spans.append((s, e + turn, [_whole(chairs), _whole(tents), _whole(linens)]))
        first = s if first is None else min(first, s)
        last = e + turn if last is None else max(last, e + turn)
    peaks = [0, 0, 0]
    for day in range(first, last + 1):
        live = [0, 0, 0]
        for s, e, amounts in spans:
            if s <= day <= e:
                live = [live[index] + amounts[index] for index in range(3)]
        peaks = [max(peaks[index], live[index]) for index in range(3)]
    ok = all(peaks[index] <= owned[index] for index in range(3))
    return [
        f"ChairsPeak: {peaks[0]}",
        f"TentsPeak: {peaks[1]}",
        f"LinensPeak: {peaks[2]}",
        f"Verdict: {'PASS' if ok else 'FAIL'}",
    ]


def _rows_pos(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    close = _pairs(records, "close")
    gross = _money(_get(close, "gross"))
    discount = _money(_get(close, "disc"))
    comps = _money(_get(close, "comps"))
    tax = _money(_get(close, "tax"))
    tips = _money(_get(close, "tips"))
    net = gross - discount - comps
    if net < 0:
        _fault("FIX: discounts and comps must not exceed gross sales.")
    expected = net + tax + tips
    rows = _atoms(records, "tills")
    _ids(rows, 2)
    settled = Decimal(0)
    for _, amount in rows:
        settled += _money(amount)
    diff = settled - expected
    return [
        f"Net: {_s(net)}",
        f"Out: {_s(expected)}",
        f"Tenders: {_s(settled)}",
        f"Diff: {_s(diff)}",
        f"Verdict: {'PASS' if diff == 0 else 'FAIL'}",
    ]


def _rows_poster(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    grid = _pairs(records, "grid")
    per_track = _whole(_get(grid, "per"), 1)
    tracks = _whole(_get(grid, "tracks"), 1)
    rows = _atoms(records, "posters")
    _ids(rows, 4)
    counters = {track: 0 for track in range(1, tracks + 1)}
    per: list[str] = []
    pairs_seen: dict[tuple[str, str], int] = {}
    for poster, track_text, author, session in rows:
        track = _whole(track_text, 1)
        if track > tracks:
            _fault("FIX: every poster track must exist in the grid.")
        counters[track] += 1
        if counters[track] > per_track:
            _fault("FIX: a track holds more posters than its board count.")
        board = (track - 1) * per_track + counters[track]
        per.append(f"{poster}: {board}")
        key = (author, session)
        pairs_seen[key] = pairs_seen.get(key, 0) + 1
    conflicts = sum(1 for count in pairs_seen.values() if count > 1)
    return [*per, f"Conflicts: {conflicts}", f"Verdict: {'PASS' if conflicts == 0 else 'FAIL'}"]


ROWS: dict[str, Any] = {
    TASK_IDS[0]: _rows_hackathon,
    TASK_IDS[1]: _rows_hostel,
    TASK_IDS[2]: _rows_franchise,
    TASK_IDS[3]: _rows_night_audit,
    TASK_IDS[4]: _rows_overbook,
    TASK_IDS[5]: _rows_housekeeping,
    TASK_IDS[6]: _rows_housing,
    TASK_IDS[7]: _rows_incidental,
    TASK_IDS[8]: _rows_irs_meal,
    TASK_IDS[9]: _rows_longstay,
    TASK_IDS[10]: _rows_lost_receipt,
    TASK_IDS[11]: _rows_loyalty,
    TASK_IDS[12]: _rows_marina,
    TASK_IDS[13]: _rows_mie,
    TASK_IDS[14]: _rows_motorcoach,
    TASK_IDS[15]: _rows_museum,
    TASK_IDS[16]: _rows_ota,
    TASK_IDS[17]: _rows_party,
    TASK_IDS[18]: _rows_pos,
    TASK_IDS[19]: _rows_poster,
}


def cue_task(text: str) -> str:
    records = _records(text)
    cue = _cue_of(records)
    if cue:
        cued = _cued(cue)
        if cued is not None:
            return cued
    keys = _signature(records)
    matches = [task_id for task_id in TASK_IDS if required_keys(task_id) <= keys]
    if len(matches) == 1:
        return matches[0]
    _fault("FIX: the brief does not identify one task.")
    raise AssertionError("unreachable")


def expected_rows(text: str) -> tuple[str, list[str]]:
    records = _records(text)
    task = cue_task(text)
    entity, as_of = _entity(records)
    lines = [f"Entity: {entity}", f"Date: {as_of.isoformat()}", *ROWS[task](records, as_of)]
    digest = hashlib.sha256(
        json.dumps({"task_id": task, "lines": lines}, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    lines.append(f"Proof: {digest}")
    return task, lines


def _parse_output(output: str) -> tuple[str, dict[str, str]]:
    if not output.strip():
        _fault("FIX: the output is empty; print the whole card again.")
    try:
        card = json.loads(output)
    except json.JSONDecodeError:
        _fault("FIX: the output must be one JSON object.")
        raise AssertionError("unreachable")
    if not isinstance(card, dict):
        _fault("FIX: the output must be one JSON object.")
    if set(card) != {"task_id", "lines"}:
        _fault("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or task_id not in ROWS:
        _fault("FIX: task_id must be one of the twenty listed task IDs.")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fault("FIX: lines must be an array of strings.")
    if len(lines) < 2 or len(lines) > 16:
        _fault("FIX: lines must hold between 2 and 16 rows.")
    rows: dict[str, str] = {}
    for line in lines:
        match = LABEL_RE.match(line.strip())
        if match is None:
            _fault("FIX: every output row must be written Label: value.")
        label = _norm(match.group(1))
        if label in rows:
            _fault("FIX: every output row label must appear once.")
        rows[label] = match.group(2).strip()
    if "entity" not in rows or "date" not in rows or "proof" not in rows:
        _fault("FIX: copy the Entity and Date rows, and keep the Proof row.")
    return task_id, rows


def check_runtime(text: str, output: str) -> list[str]:
    try:
        task, lines = expected_rows(text)
    except CardFault as exc:
        return [str(exc)]
    try:
        task_id, rows = _parse_output(output)
    except CardFault as exc:
        return [str(exc)]
    if task_id != task:
        return ["FIX: task_id does not match the brief."]
    expected: dict[str, str] = {}
    for line in lines:
        match = LABEL_RE.match(line)
        if match is not None:
            expected[_norm(match.group(1))] = match.group(2).strip()
    if rows.get("entity") != expected["entity"]:
        return ["FIX: the copied entity does not match the brief."]
    if rows.get("date") != expected["date"]:
        return ["FIX: the copied date does not match the brief."]
    if set(rows) != set(expected):
        return ["FIX: the result rows do not match the brief's recomputed rule."]
    for label, value in expected.items():
        if rows[label] != value:
            return ["FIX: the result rows do not match the brief's recomputed rule."]
    return []


# --- dedicated graders ---


def _d(rows: dict[str, str], key: str) -> Decimal:
    return Decimal(rows[key])


def _row_labels(rows: dict[str, str], extra: set[str]) -> list[str]:
    return [key for key in rows if key not in extra]


def _grade_hackathon(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    teams = _row_labels(rows, {"entity", "date", "proof", "teams", "valid", "verdict"})
    ok = sum(1 for key in teams if rows[key] == "ok")
    if int(rows["teams"]) != len(teams):
        return ["FAIL: the team count does not match the roster rows."]
    if int(rows["valid"]) != ok:
        return ["FAIL: the valid count does not match the ok roster rows."]
    if rows["verdict"] != ("PASS" if ok == len(teams) else "FAIL"):
        return ["FAIL: the verdict does not follow the roster rows."]
    return []


def _grade_hostel(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    beds = _pairs(records, "beds")
    female = _whole(_get(beds, "female"))
    mixed = _whole(_get(beds, "mixed"))
    lower = _whole(_get(beds, "lower"))
    guests = _atoms(records, "guests")
    fem = sum(1 for row in guests if row[1] == "F")
    mal = len(guests) - fem
    low_need = sum(_whole(row[3]) for row in guests)
    nights = sum(_whole(row[2], 1) for row in guests)
    if int(rows["nights"]) != nights:
        return ["FAIL: the nights total does not match the guest rows."]
    expect = "PASS" if fem <= female + mixed and mal <= mixed and low_need <= lower else "FAIL"
    if rows["verdict"] != expect:
        return ["FAIL: the verdict does not follow the bed capacity."]
    return []


def _grade_franchise(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    folios = _row_labels(rows, {"entity", "date", "proof", "royalty", "marketing", "loyalty", "gds", "total"})
    total = _d(rows, "royalty") + _d(rows, "marketing") + _d(rows, "loyalty") + _d(rows, "gds")
    if total != _d(rows, "total"):
        return ["FAIL: the fee components do not sum to the total."]
    if sum(_d(rows, key) for key in folios) != _d(rows, "total"):
        return ["FAIL: the folio fees do not sum to the total."]
    return []


def _grade_night_audit(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ledger = _pairs(records, "ledger")
    charges = _money(_get(ledger, "rooms")) + _money(_get(ledger, "fnb")) + _money(_get(ledger, "tax"))
    if _d(rows, "charges") != charges:
        return ["FAIL: the charges row does not sum the ledger buckets."]
    if _d(rows, "diff") != _d(rows, "charges") - _d(rows, "tenders"):
        return ["FAIL: the diff does not equal charges minus tenders."]
    if rows["verdict"] != ("PASS" if _d(rows, "diff") == 0 else "FAIL"):
        return ["FAIL: the verdict does not follow the diff."]
    return []


def _grade_overbook(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    walks = _row_labels(rows, {"entity", "date", "proof", "net", "verdict"})
    if sum(_d(rows, key) for key in walks) != _d(rows, "net"):
        return ["FAIL: the walk costs do not sum to the net."]
    if rows["verdict"] != ("PASS" if _d(rows, "net") >= 0 else "FAIL"):
        return ["FAIL: the verdict does not follow the net cost."]
    return []


def _grade_housekeeping(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    shift = _pairs(records, "shift")
    cap = _dec(_get(shift, "cap"))
    limit = _dec(_get(shift, "spread"))
    attendants = _row_labels(rows, {"entity", "date", "proof", "spread", "verdict"})
    values = [_d(rows, key) for key in attendants]
    if max(values) - min(values) != _d(rows, "spread"):
        return ["FAIL: the spread does not equal the credit range."]
    expect = "PASS" if all(value <= cap for value in values) and _d(rows, "spread") <= limit else "FAIL"
    if rows["verdict"] != expect:
        return ["FAIL: the verdict does not follow the credit caps."]
    return []


def _grade_housing(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    block = _pairs(records, "block")
    nights = _whole(_get(block, "nights"), 1)
    hotels = _atoms(records, "hotels")
    contracted = sum(_whole(row[1], 1) for row in hotels) * nights
    picked = sum(_whole(row[2]) for row in hotels) * nights
    if int(rows["roomnights"]) != contracted:
        return ["FAIL: the room-night total does not match the block."]
    if _d(rows, "pickup") != _q(Decimal(picked) / Decimal(contracted) * 100):
        return ["FAIL: the pickup percent does not match picked over contracted."]
    return []


def _grade_incidental(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    stays = _row_labels(rows, {"entity", "date", "proof", "waived", "total"})
    if sum(_d(rows, key) for key in stays) != _d(rows, "total"):
        return ["FAIL: the stay charges do not sum to the total."]
    charge = _pairs(records, "charge")
    late = _money(_get(charge, "late"))
    late_count = sum(_whole(row[2]) for row in _atoms(records, "stays"))
    waived = late * late_count if _get(charge, "tier").lower() in {"platinum", "diamond"} else Decimal(0)
    if _d(rows, "waived") != waived:
        return ["FAIL: the waived amount does not follow the tier rule."]
    return []


def _grade_irs_meal(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    meals = _row_labels(rows, {"entity", "date", "proof", "deductible", "denied", "verdict"})
    shares = sum(_d(rows, key) for key in meals)
    if shares != _d(rows, "deductible"):
        return ["FAIL: the meal shares do not sum to the deductible."]
    gross = sum(_money(row[2]) for row in _atoms(records, "meals"))
    if _d(rows, "deductible") + _d(rows, "denied") != gross:
        return ["FAIL: deductible and denied do not sum to gross."]
    return []


def _grade_longstay(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    charges = _row_labels(rows, {"entity", "date", "proof", "exemptnights", "refund", "verdict"})
    if sum(_d(rows, key) for key in charges) != _d(rows, "refund"):
        return ["FAIL: the charge rebates do not sum to the refund."]
    exempt = _pairs(records, "exempt")
    nights = _whole(_get(exempt, "nights"), 1)
    if int(rows["exemptnights"]) != max(0, nights - 30):
        return ["FAIL: the exempt night count does not follow the 30 day rule."]
    if rows["verdict"] != ("PASS" if nights > 30 else "FAIL"):
        return ["FAIL: the verdict does not follow the stay length."]
    return []


def _grade_lost_receipt(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    claims = _row_labels(rows, {"entity", "date", "proof", "claims", "verdict"})
    if int(rows["claims"]) != len(claims):
        return ["FAIL: the claim count does not match the claim rows."]
    policy = _pairs(records, "policy")
    limit = _money(_get(policy, "limit"))
    cap = _whole(_get(policy, "cap"))
    signoff = _whole(_get(policy, "signoff"))
    bad = 0
    for claim, amount, signed in _atoms(records, "claims"):
        if _money(amount) > limit or (signoff == 1 and _whole(signed) != 1):
            bad += 1
    expect = "PASS" if bad == 0 and len(claims) <= cap else "FAIL"
    if rows["verdict"] != expect:
        return ["FAIL: the verdict does not follow the limit, cap and signoff rules."]
    return []


def _grade_loyalty(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    awards = _row_labels(rows, {"entity", "date", "proof", "total", "tier", "verdict"})
    if sum(_d(rows, key) for key in awards) != _d(rows, "total"):
        return ["FAIL: the award payouts do not sum to the total."]
    floor = _dec(_get(_pairs(records, "occ"), "floor"))
    tiered = sum(1 for _, occupancy, _ in _atoms(records, "awards") if _dec(occupancy) >= floor)
    if int(rows["tier"]) != tiered:
        return ["FAIL: the tier count does not follow the occupancy floor."]
    return []


def _grade_marina(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    hulls = _row_labels(rows, {"entity", "date", "proof", "slips", "verdict"})
    accepted = sum(1 for key in hulls if rows[key] != "no")
    if int(rows["slips"]) != accepted:
        return ["FAIL: the slip count does not match the accepted hulls."]
    if rows["verdict"] != ("PASS" if accepted == len(hulls) else "FAIL"):
        return ["FAIL: the verdict does not follow the hull fits."]
    return []


def _grade_mie(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    trips = _row_labels(rows, {"entity", "date", "proof", "total", "saved"})
    if sum(_d(rows, key) for key in trips) != _d(rows, "total"):
        return ["FAIL: the daily allowances do not sum to the total."]
    full = _money(_get(_pairs(records, "perdiem"), "full"))
    if _d(rows, "saved") != _q(full * len(trips) - _d(rows, "total")):
        return ["FAIL: the saved amount does not follow the full rate."]
    return []


def _grade_motorcoach(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    days = _row_labels(rows, {"entity", "date", "proof", "breaches", "verdict"})
    breaches = sum(1 for key in days if rows[key] == "bad")
    if int(rows["breaches"]) != breaches:
        return ["FAIL: the breach count does not match the bad days."]
    if rows["verdict"] != ("PASS" if breaches == 0 else "FAIL"):
        return ["FAIL: the verdict does not follow the breach count."]
    return []


def _grade_museum(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    slots = _row_labels(rows, {"entity", "date", "proof", "peak", "verdict"})
    if int(rows["peak"]) != max(int(rows[key]) for key in slots):
        return ["FAIL: the peak does not equal the largest slot."]
    cap = _whole(_get(_pairs(records, "gallery"), "cap"), 1)
    if rows["verdict"] != ("PASS" if int(rows["peak"]) <= cap else "FAIL"):
        return ["FAIL: the verdict does not follow the gallery cap."]
    return []


def _grade_ota(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    bookings = _row_labels(rows, {"entity", "date", "proof", "noshow", "total"})
    if sum(_d(rows, key) for key in bookings) != _d(rows, "total"):
        return ["FAIL: the booking commissions do not sum to the total."]
    no_show = sum(1 for row in _atoms(records, "bookings") if _whole(row[2]) == 0)
    if int(rows["noshow"]) != no_show:
        return ["FAIL: the no-show count does not match the bookings."]
    return []


def _grade_party(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    stock = _pairs(records, "stock")
    owned = [_whole(_get(stock, "chairs")), _whole(_get(stock, "tents")), _whole(_get(stock, "linens"))]
    peaks = [int(rows["chairspeak"]), int(rows["tentspeak"]), int(rows["linenspeak"])]
    expect = "PASS" if all(peaks[index] <= owned[index] for index in range(3)) else "FAIL"
    if rows["verdict"] != expect:
        return ["FAIL: the verdict does not follow the stock peaks."]
    return []


def _grade_pos(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    close = _pairs(records, "close")
    net = _money(_get(close, "gross")) - _money(_get(close, "disc")) - _money(_get(close, "comps"))
    expected = net + _money(_get(close, "tax")) + _money(_get(close, "tips"))
    if _d(rows, "net") != net or _d(rows, "out") != expected:
        return ["FAIL: the net or expected rows do not follow the close."]
    if _d(rows, "diff") != _d(rows, "tenders") - _d(rows, "out"):
        return ["FAIL: the diff does not equal tenders minus expected."]
    if rows["verdict"] != ("PASS" if _d(rows, "diff") == 0 else "FAIL"):
        return ["FAIL: the verdict does not follow the diff."]
    return []


def _grade_poster(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    posters = _row_labels(rows, {"entity", "date", "proof", "conflicts", "verdict"})
    boards = [int(rows[key]) for key in posters]
    if len(set(boards)) != len(boards):
        return ["FAIL: every poster board must be unique."]
    pairs: dict[tuple[str, str], int] = {}
    for _, _, author, session in _atoms(records, "posters"):
        pairs[(author, session)] = pairs.get((author, session), 0) + 1
    conflicts = sum(1 for count in pairs.values() if count > 1)
    if int(rows["conflicts"]) != conflicts:
        return ["FAIL: the conflict count does not match the author sessions."]
    if rows["verdict"] != ("PASS" if conflicts == 0 else "FAIL"):
        return ["FAIL: the verdict does not follow the conflicts."]
    return []


GRADERS: dict[str, Any] = {
    TASK_IDS[0]: _grade_hackathon,
    TASK_IDS[1]: _grade_hostel,
    TASK_IDS[2]: _grade_franchise,
    TASK_IDS[3]: _grade_night_audit,
    TASK_IDS[4]: _grade_overbook,
    TASK_IDS[5]: _grade_housekeeping,
    TASK_IDS[6]: _grade_housing,
    TASK_IDS[7]: _grade_incidental,
    TASK_IDS[8]: _grade_irs_meal,
    TASK_IDS[9]: _grade_longstay,
    TASK_IDS[10]: _grade_lost_receipt,
    TASK_IDS[11]: _grade_loyalty,
    TASK_IDS[12]: _grade_marina,
    TASK_IDS[13]: _grade_mie,
    TASK_IDS[14]: _grade_motorcoach,
    TASK_IDS[15]: _grade_museum,
    TASK_IDS[16]: _grade_ota,
    TASK_IDS[17]: _grade_party,
    TASK_IDS[18]: _grade_pos,
    TASK_IDS[19]: _grade_poster,
}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    text = str(case.get("input", ""))
    fixes = check_runtime(text, output)
    if fixes:
        return fixes
    expected = case.get("expected")
    if not isinstance(expected, dict) or set(expected) != {"task_id", "lines"}:
        return ["FAIL: the case expected card is missing or malformed."]
    if not isinstance(expected.get("lines"), list):
        return ["FAIL: the case expected card has no lines array."]
    try:
        card = json.loads(output)
    except json.JSONDecodeError:
        return ["FAIL: the output is not a JSON object."]
    if card.get("task_id") != expected.get("task_id"):
        return ["FAIL: task_id does not match the expected card."]
    if list(card.get("lines") or []) != list(expected["lines"]):
        return ["FAIL: the output rows do not match the expected card."]
    task, recomputed = expected_rows(text)
    if task != expected.get("task_id") or recomputed != expected["lines"]:
        return ["FAIL: the expected card does not tie out to the brief."]
    rows = {
        _norm(match.group(1)): match.group(2).strip()
        for line in expected["lines"]
        if (match := LABEL_RE.match(line)) is not None
    }
    records = _records(text)
    return GRADERS[task](rows, records, _entity(records)[1])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: the checker could not read the brief or the output file.")
        return 1
    try:
        if phase == "runtime":
            issues = check_runtime(str(case.get("input", "")), output)
        else:
            issues = check_grade(case, output)
    except CardFault as exc:
        issues = [str(exc)]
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
