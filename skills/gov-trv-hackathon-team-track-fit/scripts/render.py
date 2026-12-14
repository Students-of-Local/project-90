#!/usr/bin/env python3
"""Deterministic renderer for the travel, hospitality and events card skill.

The model copies one four-line brief into a two-key JSON card: task_id and
lines. This renderer parses the copied lines with a prefix-tolerant reader,
routes the card by its Task cue and its line-key signature, dispatches to one
of twenty dedicated Decimal solvers, and prints one canonical compact JSON
object whose rows are the grounded result.

The twenty solvers cover:
1.  hackathon team size, duplicate, mentor and repo audit
2.  hostel dorm gender, lower-bunk and capacity fit
3.  hotel franchise royalty, marketing, loyalty and GDS fees
4.  hotel night-audit charge and tender zero-diff tie
5.  overbook guest walk relocation net cost
6.  housekeeping credit board balance
7.  multi-hotel housing bureau pickup and attrition floors
8.  incidental valet, late-checkout and pet fee audit
9.  IRS meal and entertainment deduction split
10. extended-stay occupancy tax refund
11. missing-receipt limit, count cap and signoff gate
12. loyalty award occupancy-tier reimbursement
13. marina slip length, beam, draft and power fit
14. M&IE provided-meal deduction
15. motorcoach drive, duty and rest limits
16. museum timed-entry dwell occupancy
17. OTA commission reconcile over actual stays
18. party rental stock peak with turnaround buffer
19. POS closeout gross to tender tie
20. poster board grid assignment and author conflicts

Every invalid card exits 1 with a rule-only FIX line. The renderer never reads
eval data and never invents a value the model did not copy.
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


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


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


def parse_lines(lines: Any) -> list[dict[str, Any]]:
    """Tolerant parse of copied lines into tagged records with key/value pairs."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list):
        return []
    records: list[dict[str, Any]] = []
    for raw in lines:
        if not isinstance(raw, str):
            continue
        line = re.sub(r"^[-*\u2022]\s+", "", raw.strip())
        if not line:
            continue
        if "<" in line or ">" in line:
            _fail("FIX: copy real data lines from the brief, never angle-bracket placeholders.")
        header = ENTITY_RE.match(line)
        if header is not None:
            name = re.sub(r"^Entity\s*:\s*", "", header.group("name").strip(), flags=re.I)
            records.append({"tag": "entity", "pairs": {"date": header.group("date").strip()}, "scalar": name})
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
        records.append({"tag": tag, "pairs": pairs, "scalar": scalar})
    return records


def signature(records: list[dict[str, Any]]) -> set[str]:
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


def cue_of(records: list[dict[str, Any]]) -> str:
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
    _fail("FIX: the card must copy the " + tag.upper() + " line.")


def _pairs(records: list[dict[str, Any]], tag: str) -> dict[str, str]:
    record = _record(records, tag)
    pairs = record["pairs"]
    if not pairs:
        _fail("FIX: the " + tag.upper() + " line must carry key=value fields.")
    return pairs


def _atoms(records: list[dict[str, Any]], tag: str) -> list[list[str]]:
    record = _record(records, tag)
    text = record["scalar"] or ""
    chunks = [chunk.strip() for chunk in text.split(";") if chunk.strip()]
    if not chunks:
        _fail("FIX: the " + tag.upper() + " line must carry semicolon-separated rows.")
    return [[item.strip() for item in chunk.split(",")] for chunk in chunks]


def _get(pairs: dict[str, str], key: str) -> str:
    value = pairs.get(key)
    if value is None or not value.strip():
        _fail("FIX: the " + key.upper() + " field must be copied from the brief.")
    return value.strip()


def _dec(text: str) -> Decimal:
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError, AttributeError):
        _fail("FIX: a copied value is not a number.")
    if not value.is_finite():
        _fail("FIX: a copied value is not a finite number.")
    return value


def _money(text: str) -> Decimal:
    value = _dec(text)
    if value < 0:
        _fail("FIX: money amounts must not be negative.")
    return value


def _whole(text: str, low: int = 0) -> int:
    text = text.strip()
    if not re.fullmatch(r"-?\d+", text):
        _fail("FIX: a copied count is not a whole number.")
    number = int(text, 10)
    if number < low:
        _fail("FIX: a copied count is below its allowed floor.")
    return number


def _date(text: str) -> dt.date:
    text = text.strip()
    if not DATE_RE.match(text):
        _fail("FIX: every date must be written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        _fail("FIX: a copied date is not a real calendar date.")


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _split(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def _ids(rows: list[list[str]], width: int) -> list[str]:
    seen: list[str] = []
    for row in rows:
        if len(row) != width:
            _fail("FIX: every row must carry the exact field count of the brief.")
        if not row[0]:
            _fail("FIX: every row must carry its identifier.")
        if row[0] in seen:
            _fail("FIX: every row identifier must be unique.")
        seen.append(row[0])
    return seen


def _entity(records: list[dict[str, Any]]) -> tuple[str, dt.date]:
    record = _record(records, "entity")
    name = (record["scalar"] or "").strip()
    if not name:
        _fail("FIX: the Entity line must carry the entity name.")
    raw = record["pairs"].get("date") or ""
    return name, _date(raw)


# --- solvers ---


def _solve_hackathon(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    rules = _pairs(records, "rules")
    low = _whole(_get(rules, "min"), 1)
    high = _whole(_get(rules, "max"), 1)
    if low < 2 or high > 4 or low > high:
        _fail("FIX: the team size rule must sit inside two through four.")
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
            _fail("FIX: the mentor and repo flags must be zero or one.")
        ok = low <= count <= high and repeated == 0 and has_mentor == 1 and has_repo == 1
        valid += 1 if ok else 0
        per.append(f"{team}: {'ok' if ok else 'bad'}")
    return [*per, f"Teams: {len(rows)}", f"Valid: {valid}", f"Verdict: {'PASS' if valid == len(rows) else 'FAIL'}"]


def _solve_hostel(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
            _fail("FIX: every guest gender must be F or M.")
        count = _whole(stay, 1)
        need_lower = _whole(need)
        if need_lower > 1:
            _fail("FIX: the lower-bunk flag must be zero or one.")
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


def _solve_franchise(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    rates = _pairs(records, "rates")
    royalty = _dec(_get(rates, "royalty"))
    marketing = _dec(_get(rates, "marketing"))
    loyalty = _dec(_get(rates, "loyalty"))
    gds = _dec(_get(rates, "gds"))
    for pct in (royalty, marketing, loyalty, gds):
        if pct < 0:
            _fail("FIX: every franchise rate must not be negative.")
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


def _solve_night_audit(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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


def _solve_overbook(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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


def _solve_housekeeping(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
            _fail("FIX: every board row must carry attendant, type and count.")
        attendant, kind, count = row
        if kind not in rates:
            _fail("FIX: every board room type must be C, S or U.")
        credits[attendant] = credits.get(attendant, Decimal(0)) + _whole(count, 1) * rates[kind]
    values = [credits[key] for key in credits]
    spread = max(values) - min(values)
    ok = all(value <= cap for value in values) and spread <= limit
    return [
        *(f"{key}: {_s(value)}" for key, value in credits.items()),
        f"Spread: {_s(spread)}",
        f"Verdict: {'PASS' if ok else 'FAIL'}",
    ]


def _solve_housing(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    block = _pairs(records, "block")
    attrition = _dec(_get(block, "attrition"))
    nights = _whole(_get(block, "nights"), 1)
    if attrition < 0 or attrition > 100:
        _fail("FIX: the attrition floor must be a percentage from zero through one hundred.")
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


def _solve_incidental(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
            _fail("FIX: the late-checkout flag must be zero or one.")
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


def _solve_irs_meal(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    split = _pairs(records, "split")
    table = {
        "travel": _dec(_get(split, "travel")),
        "staff": _dec(_get(split, "staff")),
        "client": _dec(_get(split, "client")),
    }
    for pct in table.values():
        if pct < 0 or pct > 100:
            _fail("FIX: every deduction percentage must fall from zero through one hundred.")
    rows = _atoms(records, "meals")
    _ids(rows, 4)
    per: list[str] = []
    deductible = Decimal(0)
    gross = Decimal(0)
    missing = 0
    for meal, kind, amount, attendees in rows:
        if kind not in table:
            _fail("FIX: every meal class must be travel, staff or client.")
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


def _solve_longstay(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    exempt = _pairs(records, "exempt")
    nights = _whole(_get(exempt, "nights"), 1)
    city = _dec(_get(exempt, "city"))
    state = _dec(_get(exempt, "state"))
    if city < 0 or state < 0:
        _fail("FIX: the occupancy tax rates must not be negative.")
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


def _solve_lost_receipt(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    policy = _pairs(records, "policy")
    limit = _money(_get(policy, "limit"))
    cap = _whole(_get(policy, "cap"))
    signoff = _whole(_get(policy, "signoff"))
    if signoff > 1:
        _fail("FIX: the signoff flag must be zero or one.")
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


def _solve_loyalty(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    occ = _pairs(records, "occ")
    floor = _dec(_get(occ, "floor"))
    flat = _money(_get(occ, "flat"))
    share = _dec(_get(occ, "adr_pct"))
    if floor < 0 or floor > 100 or share < 0 or share > 100:
        _fail("FIX: the occupancy floor and ADR share must be percentages.")
    rows = _atoms(records, "awards")
    _ids(rows, 3)
    per: list[str] = []
    total = Decimal(0)
    tiered = 0
    lowest = None
    for award, occupancy, adr in rows:
        level = _dec(occupancy)
        if level < 0 or level > 100:
            _fail("FIX: every award occupancy must be a percentage from zero through one hundred.")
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


def _solve_marina(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    berth = _pairs(records, "berth")
    max_loa = _dec(_get(berth, "loa"))
    max_beam = _dec(_get(berth, "beam"))
    max_draft = _dec(_get(berth, "draft"))
    rate = _money(_get(berth, "rate"))
    amps = _whole(_get(berth, "amps"))
    if max_loa <= 0 or max_beam <= 0 or max_draft <= 0:
        _fail("FIX: every berth limit must be positive.")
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
            _fail("FIX: every boat shore power must be 30, 50 or 100 amps.")
        fit = length <= max_loa and width <= max_beam and depth <= max_draft and amps_need <= amps
        if fit:
            total = _q(length * rate + Decimal(ELECTRIC_CENTS[amps_need]) / 100)
            slips += 1
            per.append(f"{boat}: {_s(total)}")
        else:
            all_fit = False
            per.append(f"{boat}: no")
    return [*per, f"Slips: {slips}", f"Verdict: {'PASS' if all_fit else 'FAIL'}"]


def _solve_mie(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    perdiem = _pairs(records, "perdiem")
    full = _money(_get(perdiem, "full"))
    table = {
        "B": _dec(_get(perdiem, "bfast")),
        "L": _dec(_get(perdiem, "lunch")),
        "D": _dec(_get(perdiem, "dinner")),
    }
    rows = _atoms(records, "trips")
    if len(rows) < 1:
        _fail("FIX: the TRIPS line must carry at least one day.")
    per: list[str] = []
    total = Decimal(0)
    for row in rows:
        if len(row) < 1 or not row[0]:
            _fail("FIX: every trip row must start with its day label.")
        day = row[0]
        pct = Decimal(0)
        seen: set[str] = set()
        for meal in row[1:]:
            key = meal.upper()
            if key not in table:
                _fail("FIX: every provided meal must be B, L or D.")
            if key in seen:
                _fail("FIX: every provided meal must appear once in a day.")
            seen.add(key)
            pct += table[key]
        allowance = _q(full - full * pct / 100)
        if allowance < 0:
            allowance = Decimal(0)
        total += allowance
        per.append(f"{day}: {_s(allowance)}")
    saved = _q(full * len(rows) - total)
    return [*per, f"Total: {_s(total)}", f"Saved: {_s(saved)}"]


def _solve_motorcoach(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    limits = _pairs(records, "limits")
    drive = _dec(_get(limits, "drive"))
    duty = _dec(_get(limits, "duty"))
    rest = _dec(_get(limits, "rest"))
    if drive <= 0 or duty <= 0 or rest <= 0:
        _fail("FIX: every safety limit must be positive.")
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


def _solve_museum(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
            _fail("FIX: every entry row must carry time, visitors and coach count.")
        match = TIME_RE.match(row[0].strip())
        if match is None:
            _fail("FIX: every entry time must be written HH:MM.")
        minute = int(match.group(1)) * 60 + int(match.group(2))
        if minute <= last:
            _fail("FIX: entry times must ascend down the ENTRIES line.")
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


def _solve_ota(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    commission = _pairs(records, "commission")
    pct = _dec(_get(commission, "rate"))
    net_flag = _whole(_get(commission, "net"))
    if pct < 0 or pct > 100 or net_flag > 1:
        _fail("FIX: the commission rate must be a percentage and net must be zero or one.")
    rows = _atoms(records, "bookings")
    _ids(rows, 4)
    per: list[str] = []
    total = Decimal(0)
    no_show = 0
    for booking, booked, stayed, rate in rows:
        want = _whole(booked, 1)
        got = _whole(stayed)
        if got > want:
            _fail("FIX: stayed nights must not exceed booked nights.")
        nightly = _money(rate)
        if got == 0:
            no_show += 1
            fee = Decimal(0)
        else:
            fee = _q(nightly * got * pct / 100)
        total += fee
        per.append(f"{booking}: {_s(fee)}")
    return [*per, f"NoShow: {no_show}", f"Total: {_s(total)}"]


def _solve_party(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
            _fail("FIX: every order end day must not precede its start day.")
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


def _solve_pos(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    close = _pairs(records, "close")
    gross = _money(_get(close, "gross"))
    discount = _money(_get(close, "disc"))
    comps = _money(_get(close, "comps"))
    tax = _money(_get(close, "tax"))
    tips = _money(_get(close, "tips"))
    net = gross - discount - comps
    if net < 0:
        _fail("FIX: discounts and comps must not exceed gross sales.")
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


def _solve_poster(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
            _fail("FIX: every poster track must exist in the grid.")
        counters[track] += 1
        if counters[track] > per_track:
            _fail("FIX: a track holds more posters than its board count.")
        board = (track - 1) * per_track + counters[track]
        per.append(f"{poster}: {board}")
        key = (author, session)
        pairs_seen[key] = pairs_seen.get(key, 0) + 1
    conflicts = sum(1 for count in pairs_seen.values() if count > 1)
    return [*per, f"Conflicts: {conflicts}", f"Verdict: {'PASS' if conflicts == 0 else 'FAIL'}"]


SOLVERS: dict[str, Any] = {
    TASK_IDS[0]: _solve_hackathon,
    TASK_IDS[1]: _solve_hostel,
    TASK_IDS[2]: _solve_franchise,
    TASK_IDS[3]: _solve_night_audit,
    TASK_IDS[4]: _solve_overbook,
    TASK_IDS[5]: _solve_housekeeping,
    TASK_IDS[6]: _solve_housing,
    TASK_IDS[7]: _solve_incidental,
    TASK_IDS[8]: _solve_irs_meal,
    TASK_IDS[9]: _solve_longstay,
    TASK_IDS[10]: _solve_lost_receipt,
    TASK_IDS[11]: _solve_loyalty,
    TASK_IDS[12]: _solve_marina,
    TASK_IDS[13]: _solve_mie,
    TASK_IDS[14]: _solve_motorcoach,
    TASK_IDS[15]: _solve_museum,
    TASK_IDS[16]: _solve_ota,
    TASK_IDS[17]: _solve_party,
    TASK_IDS[18]: _solve_pos,
    TASK_IDS[19]: _solve_poster,
}


def build_result(task_id: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    entity, as_of = _entity(records)
    lines = [f"Entity: {entity}", f"Date: {as_of.isoformat()}"]
    try:
        lines.extend(SOLVERS[task_id](records, as_of))
    except CardError:
        raise
    except (ValueError, KeyError, ArithmeticError, InvalidOperation):
        _fail("FIX: the copied lines do not satisfy this task rule.")
    if len(lines) + 1 > 16:
        _fail("FIX: the result carries more rows than the card allows.")
    digest = hashlib.sha256(
        json.dumps({"task_id": task_id, "lines": lines}, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    lines.append(f"Proof: {digest}")
    return {"task_id": task_id, "lines": lines}


def _route(task_id: str, records: list[dict[str, Any]]) -> None:
    keys = signature(records)
    cue = cue_of(records)
    cued = _cued(cue) if cue else None
    if required_keys(task_id) <= keys:
        if cue:
            if cued is None:
                _fail("FIX: the Task cue does not match any task in the table.")
            if cued != task_id:
                _fail("FIX: set task_id to " + cued)
        return
    others = [
        other
        for other in TASK_IDS
        if other != task_id and required_keys(other) <= keys
    ]
    if len(others) == 1:
        _fail("FIX: set task_id to " + others[0])
    if cued is not None and cued != task_id and required_keys(cued) <= keys:
        _fail("FIX: set task_id to " + cued)
    _fail("FIX: the copied lines do not match this task_id.")


def read_card(text: str) -> dict[str, Any]:
    if not text.strip():
        _fail("FIX: the reply is empty; output the whole card as one JSON object.")
    stripped = text.strip()
    if not stripped.startswith("{") or not stripped.endswith("}"):
        _fail("FIX: output must be one JSON object starting with { and ending with }.")
    try:
        card = json.loads(stripped)
    except json.JSONDecodeError:
        _fail("FIX: repair the JSON syntax and output the whole card again.")
    if not isinstance(card, dict):
        _fail("FIX: the top-level JSON value must be an object.")
    return card


def render_card(card: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(card, dict):
        _fail("FIX: the card must be one JSON object.")
    if set(card) != CARD_KEYS:
        _fail("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("FIX: task_id must be one of the twenty listed task IDs.")
    lines = card.get("lines")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be an array of strings.")
    if not any(line.strip() for line in lines):
        _fail("FIX: copy every non-empty brief line into lines.")
    records = parse_lines(lines)
    if not records:
        _fail("FIX: the card must copy the brief lines.")
    _entity(records)
    _route(task_id, records)
    return build_result(task_id, records)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        text = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the card file could not be read.")
        return 1
    try:
        result = render_card(read_card(text))
    except CardError as exc:
        print(str(exc))
        return 1
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
