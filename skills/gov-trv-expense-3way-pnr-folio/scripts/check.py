#!/usr/bin/env python3
"""Two layer deterministic checker for the gov-trv-expense-3way-pnr-folio family skill.

Layer one reads only the case brief and the candidate card, reparses the four lines on
its own, recomputes every answer row with the same solvers, and proves the candidate
against that recomputation: the copied brief lines or the solved rows, entity and date
verbatim, every row in order, and the proof digest. Diagnostics name the rule or row
index, never a task id or an answer value. Layer two runs layer one, proves the stored
expectation still equals the recomputation, and runs the task grader.

All money and tax math uses Decimal with ROUND_HALF_UP, so the same brief always
renders to the same bytes. Stdlib only, no network, no files beyond --input.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "gov-trv-expense-3way-pnr-folio",
    "gov-trv-expo-booth-floorplan-qa",
    "gov-trv-expo-drayage-cwt-invoice",
    "gov-trv-fare-exchange-addcollect",
    "gov-trv-fec-party-pkg-lane-grid",
    "gov-trv-festival-rfid-zone-gate",
    "gov-trv-festival-vendor-safety",
    "gov-trv-ffp-mqd-pqp-status-calc",
    "gov-trv-flight-co2-icao-defra",
    "gov-trv-florist-event-stem-cost",
    "gov-trv-fly-america-grant-check",
    "gov-trv-foreign-vat-reclaim-audit",
    "gov-trv-fx-receipt-date-convert",
    "gov-trv-gala-paddle-raise-batch",
    "gov-trv-gds-pnr-edifact-parse",
    "gov-trv-golf-scramble-shotgun-map",
    "gov-trv-group-manifest-6mo-pass",
    "gov-trv-gsa-conus-oconus-perdiem",
    "gov-trv-guest-recovery-comp-audit",
    "gov-trv-haccp-food-temp-danger-qa",
)

CUES = {
    "gov-trv-expense-3way-pnr-folio": "Expense 3way PNR tie",
    "gov-trv-expo-booth-floorplan-qa": "Booth grid QA",
    "gov-trv-expo-drayage-cwt-invoice": "Drayage CWT invoice",
    "gov-trv-fare-exchange-addcollect": "Fare reissue add collect",
    "gov-trv-fec-party-pkg-lane-grid": "Party lane room grid",
    "gov-trv-festival-rfid-zone-gate": "RFID zone gate check",
    "gov-trv-festival-vendor-safety": "Vendor safety packet",
    "gov-trv-ffp-mqd-pqp-status-calc": "FFP PQP status gap",
    "gov-trv-flight-co2-icao-defra": "Flight CO2 DEFRA audit",
    "gov-trv-florist-event-stem-cost": "Floral stem cost roll",
    "gov-trv-fly-america-grant-check": "Fly America grant audit",
    "gov-trv-foreign-vat-reclaim-audit": "VAT reclaim invoice audit",
    "gov-trv-fx-receipt-date-convert": "FX receipt date tie",
    "gov-trv-gala-paddle-raise-batch": "Gala paddle batch tie",
    "gov-trv-gds-pnr-edifact-parse": "GDS PNR parse check",
    "gov-trv-golf-scramble-shotgun-map": "Golf shotgun foursome map",
    "gov-trv-group-manifest-6mo-pass": "Manifest passport 6mo",
    "gov-trv-gsa-conus-oconus-perdiem": "GSA per diem cap",
    "gov-trv-guest-recovery-comp-audit": "Guest comp approval audit",
    "gov-trv-haccp-food-temp-danger-qa": "HACCP temp danger QA",
}

KEYS = {
    "gov-trv-expense-3way-pnr-folio": ("tie", "docs"),
    "gov-trv-expo-booth-floorplan-qa": ("grid", "booths"),
    "gov-trv-expo-drayage-cwt-invoice": ("rate", "tickets"),
    "gov-trv-fare-exchange-addcollect": ("fare", "coupons"),
    "gov-trv-fec-party-pkg-lane-grid": ("party", "books"),
    "gov-trv-festival-rfid-zone-gate": ("zones", "scans"),
    "gov-trv-festival-vendor-safety": ("vend", "rows"),
    "gov-trv-ffp-mqd-pqp-status-calc": ("goal", "legs"),
    "gov-trv-flight-co2-icao-defra": ("air", "routes"),
    "gov-trv-florist-event-stem-cost": ("stock", "items"),
    "gov-trv-fly-america-grant-check": ("grant", "flights"),
    "gov-trv-foreign-vat-reclaim-audit": ("vat", "inv"),
    "gov-trv-fx-receipt-date-convert": ("fx", "recs"),
    "gov-trv-gala-paddle-raise-batch": ("batch", "bids"),
    "gov-trv-gds-pnr-edifact-parse": ("pnr", "segs"),
    "gov-trv-golf-scramble-shotgun-map": ("fees", "players"),
    "gov-trv-group-manifest-6mo-pass": ("trip", "pax"),
    "gov-trv-gsa-conus-oconus-perdiem": ("perdiem", "nights"),
    "gov-trv-guest-recovery-comp-audit": ("approval", "comps"),
    "gov-trv-haccp-food-temp-danger-qa": ("haccp", "temps"),
}

CUE_TO_TASK = {cue.casefold(): task for task, cue in CUES.items()}
MAX_LINES = 16
CARD_KEYS = {"task_id", "lines"}
RENDERED_KEYS = {"task_id", "lines", "proof"}
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*[:=]\s*(.+)$")
ENTITY_RE = re.compile(r"^(.+?)\s*\|\s*(?:Date:\s*)?(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLOCK_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
CLOCK4_RE = re.compile(r"^(\d{2})(\d{2})$")
PLACEHOLDER_RE = re.compile(r"<[^<>]{1,60}>")
SKIP_KEYS = {"heading", "title", "summary", "card", "brief", "copy", "sheet"}
BULLETS = ("- ", "* ", "\u2022 ")

# DEFRA style one way emission factors in kg CO2e per km, and cabin multipliers.
HAUL_FACTORS = ((785, Decimal("0.15562")), (3700, Decimal("0.13092")), (10 ** 9, Decimal("0.19309")))
CABIN_FACTORS = {"eco": Decimal("1.0"), "prem": Decimal("1.6"), "biz": Decimal("2.9"), "first": Decimal("4.0")}
AIRPORTS = {
    "ATL": (33.6407, -84.4277), "CDG": (49.0097, 2.5479), "DEN": (39.8561, -104.6737),
    "FRA": (50.0379, 8.5622), "JFK": (40.6413, -73.7781), "LAX": (33.9416, -118.4085),
    "LHR": (51.4700, -0.4543), "NRT": (35.7720, 140.3929), "ORD": (41.9742, -87.9073),
    "SEA": (47.4502, -122.3088), "SFO": (37.6213, -122.3790), "ZRH": (47.4647, 8.5492),
}

# GSA style locality tables: city to (lodging per night, M&IE per day).
GSA_CITIES = {
    "ATL": (Decimal("246"), Decimal("79")), "CHI": (Decimal("236"), Decimal("79")),
    "DC": (Decimal("258"), Decimal("79")), "DEN": (Decimal("209"), Decimal("74")),
    "NYC": (Decimal("298"), Decimal("90")), "SEA": (Decimal("268"), Decimal("84")),
    "SF": (Decimal("276"), Decimal("84")),
}

US_CARRIERS = {"001", "003", "004", "006", "016", "020", "027", "037", "041", "044", "045", "047"}
CARRIER_HOME = {
    "AF": "fr", "BA": "uk", "EK": "ae", "JL": "jp", "LH": "de", "LX": "ch",
    "NH": "jp", "QF": "au", "SQ": "sg", "AC": "ca",
}
COUNTRY_AIRPORTS = {
    "au": {"SYD", "MEL", "BNE"}, "ca": {"YYZ", "YVR", "YUL"}, "ch": {"ZRH", "GVA"},
    "de": {"FRA", "MUC", "BER"}, "fr": {"CDG", "NCE", "LYS"}, "jp": {"NRT", "HND", "KIX"},
    "uk": {"LHR", "LGW", "MAN"}, "ae": {"DXB", "AUH"}, "sg": {"SIN"},
}


class BriefError(ValueError):
    """The brief or the candidate cannot be read."""


class RouteError(ValueError):
    """The brief row keys belong to another task."""


def _num(raw: str, field: str) -> Decimal:
    try:
        value = Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError, ValueError):
        raise BriefError("the %s value is not a number" % field)
    if not value.is_finite():
        raise BriefError("the %s value is not a number" % field)
    return value


def _whole(raw: str, field: str) -> int:
    text = str(raw).strip()
    if not re.match(r"^-?\d+$", text):
        raise BriefError("the %s value is not a whole number" % field)
    return int(text)


def _date(raw: str, field: str) -> datetime.date:
    if not DATE_RE.match(str(raw).strip()):
        raise BriefError("a %s date must be YYYY-MM-DD" % field)
    try:
        return datetime.date.fromisoformat(str(raw).strip())
    except ValueError:
        raise BriefError("a %s date is not a real date" % field)


def _text(value: Decimal) -> str:
    if value == value.to_integral_value():
        return str(value.to_integral_value())
    return format(value.normalize(), "f")


def _two(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _places(value: Decimal, places: int) -> str:
    step = Decimal(1).scaleb(-places)
    return format(value.quantize(step, rounding=ROUND_HALF_UP), "f")


def _int_text(value: Decimal) -> str:
    return str(int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


def _verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def _ceil_div(value: int, unit: int) -> int:
    return -(-value // unit)


def _add_months(day: datetime.date, months: int) -> datetime.date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    last = [31, 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28,
            31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    return datetime.date(year, month, min(day.day, last))


def _need(p: dict, name: str, field: str) -> str:
    if name not in p:
        raise BriefError("the %s value needs %s" % (field, name))
    return p[name]


def _normalize(entry: str) -> str:
    line = str(entry).strip()
    for mark in BULLETS:
        if line.startswith(mark):
            line = line[len(mark):].strip()
    return line


def _clean(raw) -> list:
    if isinstance(raw, str):
        raw = raw.splitlines()
    if not isinstance(raw, list):
        raise BriefError("lines must be an array of strings")
    out: list = []
    for entry in raw:
        if not isinstance(entry, str):
            raise BriefError("lines must hold only strings")
        line = _normalize(entry)
        if not line:
            continue
        if not line.isascii():
            raise BriefError("every line must use ASCII characters")
        if PLACEHOLDER_RE.search(line):
            raise BriefError("copy real data lines from the brief, never angle bracket placeholders")
        out.append(line)
    if not out:
        raise BriefError("the card holds no lines")
    return out


def _split_pairs(value: str, field: str) -> dict:
    pairs: dict = {}
    for chunk in value.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise BriefError("the %s value needs key=value pairs" % field)
        key, _, val = part.partition("=")
        key, val = key.strip().lower(), val.strip()
        if not key or not val:
            raise BriefError("the %s value needs key=value pairs" % field)
        pairs[key] = val
    if not pairs:
        raise BriefError("the %s value is empty" % field)
    return pairs


def _split_rows(value: str, field: str) -> list:
    rows = [chunk.strip() for chunk in value.split(";") if chunk.strip()]
    if not rows:
        raise BriefError("the %s rows are empty" % field)
    for row in rows:
        if any(token == "" for token in row.split()):
            raise BriefError("each %s row needs single spaced fields" % field)
    return rows


class Brief:
    __slots__ = ("task", "entity", "date", "params", "records", "lines")

    def __init__(self, task: str, entity: str, date: str, params: dict, records: list, lines: list) -> None:
        self.task = task
        self.entity = entity
        self.date = date
        self.params = params
        self.records = records
        self.lines = lines


def parse_brief(text: str, task_id=None) -> Brief:
    """Read a four line brief tolerantly and route it to one task id."""
    if not isinstance(text, str) or not text.strip():
        raise BriefError("the brief is missing")
    lines = _clean(text)
    rows: list = []
    entity_raw = None
    cue = None
    for line in lines:
        match = KEY_RE.match(line)
        if match is not None:
            key = match.group(1).strip()
            value = match.group(2).strip()
            low = key.lower()
            if low in ("task", "task_id", "taskid"):
                cue = " ".join(value.split())
                continue
            if low == "entity":
                entity_raw = value
                continue
            if low in SKIP_KEYS:
                continue
            rows.append((low, value))
            continue
        if "|" in line and ENTITY_RE.match(line) is not None and entity_raw is None:
            entity_raw = line
            continue
        folded = " ".join(line.split())
        if folded.casefold() in CUE_TO_TASK or folded in TASK_IDS:
            cue = folded
    if entity_raw is None:
        raise BriefError("the brief needs an entity line with a name and a date")
    match = ENTITY_RE.match(entity_raw)
    if match is None:
        raise BriefError("the entity line must read NAME | Date: YYYY-MM-DD")
    entity = match.group(1).strip()
    if not entity:
        raise BriefError("the entity line needs a name before the date")
    date_text = match.group(2)
    _date(date_text, "brief")
    names = {key for key, _ in rows}
    matches = [task for task in TASK_IDS if all(key in names for key in KEYS[task])]
    hint = task_id if isinstance(task_id, str) and task_id in TASK_IDS else None
    if hint is not None:
        if matches and matches[0] != hint:
            raise RouteError("FIX: set task_id to " + matches[0])
        if not matches:
            raise BriefError("the lines do not match any supported task signature")
        task = hint
    elif len(matches) == 1:
        task = matches[0]
    elif cue is not None and cue.casefold() in CUE_TO_TASK:
        task = CUE_TO_TASK[cue.casefold()]
        if task not in matches:
            raise BriefError("the lines do not match this task signature")
    else:
        raise BriefError("the lines do not match any supported task signature")
    cue_task = CUE_TO_TASK.get(cue.casefold()) if cue is not None else None
    if cue_task is not None and cue_task != task and not matches:
        raise RouteError("FIX: set task_id to " + cue_task)
    param_key, record_key = KEYS[task]
    params = _split_pairs(dict(rows)[param_key], param_key)
    records = _split_rows(dict(rows)[record_key], record_key)
    return Brief(task, entity, date_text, params, records, lines)


# ----------------------------------------------------------------- solvers
def _solve_expense(p, records, today):
    claimed = _num(_need(p, "claimed", "Tie"), "claimed")
    tol = _num(_need(p, "tol", "Tie"), "tol")
    codes: set = set()
    tails: set = set()
    dates: list = []
    total = Decimal("0")
    kinds: list = []
    for row in records:
        parts = row.split()
        if len(parts) != 5:
            raise BriefError("each Docs row needs KIND MM-DD CODE LAST4 AMOUNT")
        kind, mmdd, code, tail, amount = parts
        if kind not in ("air", "hotel", "car"):
            raise BriefError("a Docs kind must be air, hotel or car")
        match = re.match(r"^(\d{2})-(\d{2})$", mmdd)
        if match is None:
            raise BriefError("a Docs row needs an MM-DD merchant date")
        if not re.match(r"^[A-Z0-9]{4}$", code):
            raise BriefError("a Docs code must be four capitals or digits")
        if not re.match(r"^\d{4}$", tail):
            raise BriefError("a Docs card must be four digits")
        value = _num(amount, "amount")
        if value <= 0:
            raise BriefError("a Docs amount must be positive")
        dates.append(datetime.date(today.year, int(match.group(1)), int(match.group(2))))
        codes.add(code)
        tails.add(tail)
        kinds.append(kind)
        total += value
    date_ok = all(0 <= (day - today).days <= 2 for day in dates)
    delta = total - claimed
    out = [
        "docs: " + str(len(records)),
        "code_ok: " + _yes(len(codes) == 1),
        "last4_ok: " + _yes(len(tails) == 1),
        "date_ok: " + _yes(date_ok),
        "total_ct: " + _two(total),
        "claimed_ct: " + _two(claimed),
        "delta_ct: " + _two(delta),
    ]
    ok = len(codes) == 1 and len(tails) == 1 and date_ok and abs(delta) <= tol
    out.append("verdict: " + _verdict(ok))
    return out


def _solve_booth(p, records, today):
    max_h = _num(_need(p, "maxh", "Grid"), "maxh")
    gap = _whole(_need(p, "gap", "Grid"), "gap")
    if gap < 0:
        raise BriefError("the grid gap must not be negative")
    cells: list = []
    heights: list = []
    owners: list = []
    for row in records:
        parts = row.split()
        if len(parts) != 3:
            raise BriefError("each Booths row needs CELL HEIGHT EXHIBITOR")
        cell, height, owner = parts
        match = re.match(r"^([A-Z])(\d{1,2})$", cell)
        if match is None:
            raise BriefError("a booth cell must read one letter and one or two digits")
        value = _num(height, "height")
        if value <= 0:
            raise BriefError("a booth height must be positive")
        cells.append((match.group(1), int(match.group(2))))
        heights.append(value)
        owners.append(owner)
    dup = len(cells) - len({(col, num) for col, num in cells})
    height_fails = sum(1 for value in heights if value > max_h)
    adjacency = 0
    spacing = 0
    for left in range(len(cells)):
        for right in range(left + 1, len(cells)):
            span = max(abs(ord(cells[left][0]) - ord(cells[right][0])), abs(cells[left][1] - cells[right][1]))
            if owners[left] == owners[right]:
                if span != 1:
                    adjacency += 1
            elif span < gap:
                spacing += 1
    out = [
        "booths: " + str(len(records)),
        "dup_cells: " + str(dup),
        "height_fails: " + str(height_fails),
        "area_sqft: " + str(100 * len(records)),
        "adjacency_fails: " + str(adjacency),
        "gap_fails: " + str(spacing),
    ]
    out.append("verdict: " + _verdict(dup == 0 and height_fails == 0 and adjacency == 0 and spacing == 0))
    return out


def _solve_drayage(p, records, today):
    rate = _num(_need(p, "cwt", "Rate"), "cwt")
    ot_pct = _num(_need(p, "otpct", "Rate"), "otpct")
    invoice = _num(_need(p, "inv", "Rate"), "inv")
    billed = 0
    ot_billed = 0
    for row in records:
        parts = row.split()
        if len(parts) != 2:
            raise BriefError("each Tickets row needs POUNDS std or ot")
        pounds = _whole(parts[0], "pounds")
        if pounds <= 0:
            raise BriefError("a ticket weight must be positive")
        if parts[1] not in ("std", "ot"):
            raise BriefError("a Tickets row needs std or ot")
        units = _ceil_div(max(pounds, 200), 100)
        billed += units * 100
        if parts[1] == "ot":
            ot_billed += units * 100
    cwt = Decimal(billed) / Decimal(100)
    base = cwt * rate
    weekend = Decimal(ot_billed) / Decimal(100) * rate * ot_pct / Decimal(100)
    total = base + weekend
    tie = _two(total) == _two(invoice)
    out = [
        "tickets: " + str(len(records)),
        "billed_lb: " + str(billed),
        "cwt: " + _text(cwt),
        "base_ct: " + _two(base),
        "ot_ct: " + _two(weekend),
        "total_ct: " + _two(total),
        "inv_ct: " + _two(invoice),
        "tie_ok: " + _yes(tie),
    ]
    out.append("verdict: " + _verdict(tie))
    return out


def _solve_fare(p, records, today):
    base = _num(_need(p, "base", "Fare"), "base")
    new = _num(_need(p, "new", "Fare"), "new")
    fee = _num(_need(p, "fee", "Fare"), "fee")
    tax_pct = _num(_need(p, "taxpct", "Fare"), "taxpct")
    coupon_total = Decimal("0")
    used = 0
    for row in records:
        parts = row.split()
        if len(parts) != 3:
            raise BriefError("each Coupons row needs CODE VALUE used or unused")
        if not re.match(r"^[A-Z0-9]{4}$", parts[0]):
            raise BriefError("a coupon code must be four capitals or digits")
        value = _num(parts[1], "value")
        if value < 0:
            raise BriefError("a coupon value must not be negative")
        if parts[2] not in ("used", "unused"):
            raise BriefError("a Coupons row needs used or unused")
        coupon_total += value
        if parts[2] == "used":
            used += 1
    coupon_ok = _two(coupon_total) == _two(base)
    tax_old = base * tax_pct / Decimal(100)
    tax_new = new * tax_pct / Decimal(100)
    old_total = base + tax_old
    new_total = new + tax_new
    delta = new_total + fee - old_total
    mode = "addcollect" if delta >= 0 else "residual"
    out = [
        "coupons: " + str(len(records)),
        "coupon_ok: " + _yes(coupon_ok),
        "used: " + str(used),
        "old_ct: " + _two(old_total),
        "new_ct: " + _two(new_total),
        "fee_ct: " + _two(fee),
        "delta_ct: " + _two(delta),
        "mode: " + mode,
        "amount_ct: " + _two(abs(delta)),
    ]
    out.append("verdict: " + _verdict(coupon_ok))
    return out


def _solve_party(p, records, today):
    buffer_min = _whole(_need(p, "buf", "Party"), "buf")
    if buffer_min < 0:
        raise BriefError("the party buffer must not be negative")
    spans: list = []
    guests = 0
    lanes: list = []
    for row in records:
        parts = row.split()
        if len(parts) != 5:
            raise BriefError("each Books row needs NAME START END LANES GUESTS")
        name, start, end, lane_text, guest_text = parts
        begin = _clock(start, "start")
        finish = _clock(end, "end")
        if finish <= begin:
            raise BriefError("a booking must end after it starts")
        count = _whole(lane_text, "lanes")
        heads = _whole(guest_text, "guests")
        if count <= 0 or heads <= 0:
            raise BriefError("bookings need positive lanes and guests")
        spans.append((name, begin, finish + buffer_min))
        lanes.append(count)
        guests += heads
    events: list = []
    for index, (_, begin, finish) in enumerate(spans):
        events.append((begin, lanes[index]))
        events.append((finish, -lanes[index]))
    running = 0
    peak = 0
    for _, delta in sorted(events):
        running += delta
        peak = max(peak, running)
    conflicts = 0
    for left in range(len(spans)):
        for right in range(left + 1, len(spans)):
            if spans[left][1] < spans[right][2] and spans[right][1] < spans[left][2]:
                conflicts += 1
    pizzas = _ceil_div(guests, 3)
    cards = _ceil_div(guests, 4)
    out = [
        "books: " + str(len(records)),
        "guests: " + str(guests),
        "lanes: " + str(peak),
        "room_conflicts: " + str(conflicts),
        "pizzas: " + str(pizzas),
        "drinks: " + str(guests),
        "cards: " + str(cards),
    ]
    out.append("verdict: " + _verdict(conflicts == 0))
    return out


def _solve_rfid(p, records, today):
    caps = {
        "ga": _whole(_need(p, "ga", "Zones"), "ga"),
        "vip": _whole(_need(p, "vip", "Zones"), "vip"),
        "back": _whole(_need(p, "back", "Zones"), "back"),
    }
    allowed = {"ga": {"ga"}, "vip": {"ga", "vip"}, "back": {"ga", "vip", "back"}}
    serials: list = []
    counts = {"ga": 0, "vip": 0, "back": 0}
    tier_fails = 0
    for row in records:
        parts = row.split()
        if len(parts) != 3:
            raise BriefError("each Scans row needs SERIAL TIER ZONE")
        serial, tier, zone = parts
        if not re.match(r"^[0-9A-Z]{6}$", serial):
            raise BriefError("a wristband serial must be six capitals or digits")
        if tier.lower() not in allowed or zone.lower() not in counts:
            raise BriefError("a Scans row needs GA, VIP or BACK and a zone")
        serials.append(serial)
        counts[zone.lower()] += 1
        if zone.lower() not in allowed[tier.lower()]:
            tier_fails += 1
    dup = len(serials) - len(set(serials))
    over = any(counts[zone] > caps[zone] for zone in counts)
    out = [
        "scans: " + str(len(records)),
        "dup_serials: " + str(dup),
        "tier_fails: " + str(tier_fails),
        "ga: " + str(counts["ga"]),
        "vip: " + str(counts["vip"]),
        "back: " + str(counts["back"]),
        "over_cap: " + _yes(over),
    ]
    out.append("verdict: " + _verdict(dup == 0 and tier_fails == 0 and not over))
    return out


def _solve_vendor(p, records, today):
    coi_min = _num(_need(p, "coi", "Vend"), "coi")
    amp_cap = _num(_need(p, "amps", "Vend"), "amps")
    permit_fails = 0
    coi_fails = 0
    k_fails = 0
    total_amps = Decimal("0")
    for row in records:
        parts = row.split()
        if len(parts) != 5:
            raise BriefError("each Rows vendor needs NAME PERMIT COI K AMPS")
        name, permit, coi, k, amps = parts
        if permit not in ("valid", "expired"):
            raise BriefError("a vendor permit must read valid or expired")
        coverage = _num(coi, "coi")
        draw = _num(amps, "amps")
        if coverage < 0 or draw < 0:
            raise BriefError("vendor coverage and amps must not be negative")
        if k not in ("yes", "no"):
            raise BriefError("a vendor K column must read yes or no")
        permit_fails += 1 if permit != "valid" else 0
        coi_fails += 1 if coverage < coi_min else 0
        k_fails += 1 if k != "yes" else 0
        total_amps += draw
    amp_ok = total_amps <= amp_cap
    out = [
        "vendors: " + str(len(records)),
        "permit_fails: " + str(permit_fails),
        "coi_fails: " + str(coi_fails),
        "k_fails: " + str(k_fails),
        "amp_total: " + _text(total_amps),
        "amp_cap: " + _text(amp_cap),
        "amp_ok: " + _yes(amp_ok),
    ]
    out.append("verdict: " + _verdict(permit_fails == 0 and coi_fails == 0 and k_fails == 0 and amp_ok))
    return out


def _solve_ffp(p, records, today):
    pqp_goal = _num(_need(p, "pqp", "Goal"), "pqp")
    mqd_goal = _num(_need(p, "mqd", "Goal"), "mqd")
    seg_goal = _whole(_need(p, "seg", "Goal"), "seg")
    pqp = Decimal("0")
    mqd = Decimal("0")
    for row in records:
        parts = row.split()
        if len(parts) != 4:
            raise BriefError("each Legs row needs CARRIER BASE YQ own or part")
        carrier, base_text, yq_text, class_text = parts
        if not re.match(r"^\d{3}$", carrier):
            raise BriefError("a flight carrier must be three digits")
        base = _num(base_text, "base")
        yq = _num(yq_text, "yq")
        if base < 0 or yq < 0:
            raise BriefError("leg fares must not be negative")
        if class_text == "own":
            pqp += base + yq
            mqd += base
        elif class_text == "part":
            pqp += (base + yq) * Decimal("0.6")
            mqd += base * Decimal("0.5")
        else:
            raise BriefError("a Legs row needs own or part")
    segments = len(records)
    out = [
        "legs: " + str(segments),
        "pqp: " + _text(pqp),
        "mqd: " + _text(mqd),
        "segments: " + str(segments),
        "pqp_gap: " + _text(pqp_goal - pqp),
        "mqd_gap: " + _text(mqd_goal - mqd),
        "seg_gap: " + str(seg_goal - segments),
    ]
    ok = pqp >= pqp_goal and mqd >= mqd_goal and segments >= seg_goal
    out.append("verdict: " + _verdict(ok))
    return out


def _solve_co2(p, records, today):
    uplift = _num(_need(p, "uplift", "Air"), "uplift")
    places = _whole(_need(p, "round", "Air"), "round")
    km_total = Decimal("0")
    kg_total = Decimal("0")
    bands = {"short": 0, "med": 0, "long": 0}
    for row in records:
        parts = row.split()
        if len(parts) != 3:
            raise BriefError("each Routes row needs ORIGIN DEST CABIN")
        origin, dest, cabin = parts[0].upper(), parts[1].upper(), parts[2].lower()
        if origin not in AIRPORTS or dest not in AIRPORTS:
            raise BriefError("a Routes airport must be a known IATA code")
        if cabin not in CABIN_FACTORS:
            raise BriefError("a Routes cabin must be eco, prem, biz or first")
        km = Decimal(str(round(_great_circle(AIRPORTS[origin], AIRPORTS[dest]) + float(uplift), 1)))
        factor = next(value for limit, value in HAUL_FACTORS if km < limit)
        if km < 785:
            bands["short"] += 1
        elif km < 3700:
            bands["med"] += 1
        else:
            bands["long"] += 1
        km_total += km
        kg_total += km * factor * CABIN_FACTORS[cabin]
    tonnes = kg_total / Decimal(1000)
    out = [
        "routes: " + str(len(records)),
        "km: " + _places(km_total, 1),
        "co2_kg: " + _two(kg_total),
        "tonnes: " + _places(tonnes, places),
        "haul_mix: short %d med %d long %d" % (bands["short"], bands["med"], bands["long"]),
    ]
    out.append("verdict: " + _verdict(tonnes > 0))
    return out


def _great_circle(first, second) -> float:
    lat1, lon1 = math.radians(first[0]), math.radians(first[1])
    lat2, lon2 = math.radians(second[0]), math.radians(second[1])
    inner = (math.sin((lat2 - lat1) / 2) ** 2
             + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0088 * 2 * math.asin(min(1.0, math.sqrt(inner)))


def _solve_floral(p, records, today):
    multiples = {"ros": _whole(_need(p, "ros", "Stock"), "ros"), "hyd": _whole(_need(p, "hyd", "Stock"), "hyd")}
    markup = _num(_need(p, "mk", "Stock"), "mk")
    labor = _num(_need(p, "lab", "Stock"), "lab")
    if any(value <= 0 for value in multiples.values()) or markup < 1 or labor < 0:
        raise BriefError("Stock multiples and markup must be positive")
    stems = {"ros": 0, "hyd": 0}
    prices: dict = {}
    for row in records:
        parts = row.split()
        if len(parts) != 4:
            raise BriefError("each Items row needs KIND STEMS TYPE PRICE")
        kind, count_text, flower, price_text = parts
        if flower not in multiples:
            raise BriefError("an Items type must be ros or hyd")
        count = _whole(count_text, "stems")
        price = _num(price_text, "price")
        if count <= 0 or price <= 0:
            raise BriefError("stem counts and bunch prices must be positive")
        stems[flower] += count
        if flower in prices and prices[flower] != price:
            raise BriefError("one flower type needs one bunch price")
        prices[flower] = price
    bunches = {flower: _ceil_div(stems[flower], multiples[flower]) for flower in multiples}
    stock = sum((Decimal(bunches[flower]) * prices[flower]
                 for flower in multiples if stems[flower] > 0), Decimal("0"))
    retail = stock * markup
    total = retail + labor
    out = [
        "items: " + str(len(records)),
        "stems: " + str(stems["ros"] + stems["hyd"]),
        "ros_bunches: " + str(bunches["ros"]),
        "hyd_bunches: " + str(bunches["hyd"]),
        "stock_ct: " + _two(stock),
        "retail_ct: " + _two(retail),
        "lab_ct: " + _two(labor),
        "total_ct: " + _two(total),
    ]
    out.append("verdict: " + _verdict(total > 0))
    return out


def _solve_fly(p, records, today):
    open_countries = {item.strip().lower() for item in _need(p, "open", "Grant").split(",") if item.strip()}
    unknown = open_countries - set(COUNTRY_AIRPORTS)
    if unknown:
        raise BriefError("the Grant open list holds an unknown country code")
    us_legs = 0
    open_legs = 0
    fails = 0
    for row in records:
        parts = row.split()
        if len(parts) != 4:
            raise BriefError("each Flights row needs CARRIER FLIGHT ORIGIN DEST")
        carrier, flight, origin, dest = parts
        if not re.match(r"^[A-Z0-9]{2,3}$", carrier) or not flight.isdigit():
            raise BriefError("a Flights row needs a carrier code and a numeric flight")
        if not re.match(r"^[A-Z]{3}$", origin) or not re.match(r"^[A-Z]{3}$", dest):
            raise BriefError("a Flights leg needs two IATA airport codes")
        if carrier in US_CARRIERS:
            us_legs += 1
            continue
        home = CARRIER_HOME.get(carrier)
        if home is not None and home in open_countries:
            if origin in COUNTRY_AIRPORTS[home] or dest in COUNTRY_AIRPORTS[home]:
                open_legs += 1
                continue
        fails += 1
    out = [
        "legs: " + str(len(records)),
        "us_flag: " + str(us_legs),
        "openskies: " + str(open_legs),
        "fails: " + str(fails),
    ]
    out.append("verdict: " + _verdict(fails == 0))
    return out


def _solve_vat(p, records, today):
    floor = _num(_need(p, "min", "Vat"), "min")
    countries = {item.strip().upper() for item in _need(p, "ok", "Vat").split(",") if item.strip()}
    fields_fails = 0
    country_fails = 0
    claim = Decimal("0")
    blocked = 0
    for row in records:
        parts = row.split()
        if len(parts) != 4:
            raise BriefError("each Inv row needs COUNTRY GROSS TAX yes or no")
        country, gross_text, tax_text, complete = parts
        if not re.match(r"^[A-Z]{2}$", country):
            raise BriefError("an invoice country must be two capitals")
        gross = _num(gross_text, "gross")
        tax = _num(tax_text, "tax")
        if gross <= 0 or tax < 0:
            raise BriefError("invoice totals must be positive")
        if complete not in ("yes", "no"):
            raise BriefError("an Inv row needs yes or no for full fields")
        fields_ok = complete == "yes"
        country_ok = country in countries
        fields_fails += 0 if fields_ok else 1
        country_fails += 0 if country_ok else 1
        if fields_ok and country_ok and tax >= floor:
            claim += tax
        else:
            blocked += 1
    out = [
        "inv: " + str(len(records)),
        "fields_fails: " + str(fields_fails),
        "country_fails: " + str(country_fails),
        "claim_ct: " + _two(claim),
        "blocked: " + str(blocked),
    ]
    out.append("verdict: " + _verdict(claim > 0))
    return out


def _solve_fx(p, records, today):
    fee_pct = _num(_need(p, "fee", "Fx"), "fee")
    rates = {key: _num(value, key) for key, value in p.items() if key != "fee"}
    if not rates:
        raise BriefError("the Fx value needs at least one rate")
    converted = Decimal("0")
    fee_total = Decimal("0")
    for row in records:
        parts = row.split()
        if len(parts) != 3:
            raise BriefError("each Recs row needs CURRENCY AMOUNT RATECODE")
        currency, amount_text, code = parts
        if currency not in ("EUR", "GBP", "JPY", "CAD"):
            raise BriefError("a Recs currency must be EUR, GBP, JPY or CAD")
        amount = _num(amount_text, "amount")
        if amount <= 0:
            raise BriefError("a receipt amount must be positive")
        if code not in rates:
            raise BriefError("a Recs rate code is missing from the Fx value")
        value = amount * rates[code]
        converted += value
        fee_total += value * fee_pct / Decimal(100)
    total = converted + fee_total
    out = [
        "recs: " + str(len(records)),
        "conv_ct: " + _two(converted),
        "fee_ct: " + _two(fee_total),
        "total_ct: " + _two(total),
    ]
    out.append("verdict: " + _verdict(total > 0))
    return out


def _solve_gala(p, records, today):
    terminal = _num(_need(p, "term", "Batch"), "term")
    fee_pct = _num(_need(p, "fee", "Batch"), "fee")
    per_paddle: dict = {}
    gross = Decimal("0")
    for row in records:
        parts = row.split()
        if len(parts) != 2:
            raise BriefError("each Bids row needs PADDLE AMOUNT")
        paddle, amount_text = parts
        if not paddle.isdigit():
            raise BriefError("a gala paddle number must be digits")
        amount = _num(amount_text, "amount")
        if amount <= 0:
            raise BriefError("a bid amount must be positive")
        per_paddle[paddle] = per_paddle.get(paddle, Decimal("0")) + amount
        gross += amount
    fee = gross * fee_pct / Decimal(100)
    net = gross - fee
    tie = _two(gross) == _two(terminal)
    out = [
        "bids: " + str(len(records)),
        "paddles: " + str(len(per_paddle)),
        "gross_ct: " + _two(gross),
        "fee_ct: " + _two(fee),
        "net_ct: " + _two(net),
        "term_ct: " + _two(terminal),
        "tie_ok: " + _yes(tie),
    ]
    out.append("verdict: " + _verdict(tie))
    return out


def _solve_pnr(p, records, today):
    fare = _num(_need(p, "fare", "Pnr"), "fare")
    tax = _num(_need(p, "tax", "Pnr"), "tax")
    utc: list = []
    iata_fails = 0
    classes: list = []
    for row in records:
        parts = row.split()
        if len(parts) != 6:
            raise BriefError("each Segs row needs CARRIER FLIGHT AIRPORT HHMM OFFSET CLASS")
        carrier, flight, airport, clock, offset, seat = parts
        bad = False
        if not re.match(r"^\d{3}$", carrier):
            bad = True
        if not flight.isdigit():
            bad = True
        if not re.match(r"^[A-Z]{3}$", airport):
            bad = True
        if not re.match(r"^[A-Z]$", seat):
            bad = True
        if not re.match(r"^-?\d{1,2}$", offset):
            raise BriefError("a Segs row needs a whole hour UTC offset")
        minute = _clock(clock, "departure")
        utc.append(minute - int(offset) * 60)
        iata_fails += 1 if bad else 0
        classes.append(seat)
    chrono = all(utc[index] <= utc[index + 1] for index in range(len(utc) - 1))
    out = [
        "segs: " + str(len(records)),
        "chrono_ok: " + _yes(chrono),
        "iata_fails: " + str(iata_fails),
        "classes: " + " ".join(classes),
        "fare_ct: " + _two(fare),
        "tax_ct: " + _two(tax),
        "total_ct: " + _two(fare + tax),
    ]
    out.append("verdict: " + _verdict(chrono and iata_fails == 0))
    return out


def _clock(raw: str, field: str) -> int:
    """Return minutes after midnight for an HH:MM clock."""
    match = CLOCK_RE.match(raw)
    if match is None:
        match = CLOCK4_RE.match(raw)
    if match is None:
        raise BriefError("a %s clock must read HH:MM" % field)
    hours, minutes = int(match.group(1)), int(match.group(2))
    if hours > 23 or minutes > 59:
        raise BriefError("a %s clock must be a real time" % field)
    return hours * 60 + minutes


def _solve_golf(p, records, today):
    green = _num(_need(p, "green", "Fees"), "green")
    cart = _num(_need(p, "cart", "Fees"), "cart")
    size = _whole(_need(p, "size", "Fees"), "size")
    if size < 1 or size > 4:
        raise BriefError("the Fees size must be one to four")
    players: list = []
    for row in records:
        parts = row.split()
        if len(parts) != 2:
            raise BriefError("each Players row needs NAME HANDICAP")
        handicap = _num(parts[1], "handicap")
        if handicap < 0:
            raise BriefError("a handicap must not be negative")
        players.append((parts[0], handicap))
    ordered = sorted(players, key=lambda item: (-item[1], item[0]))
    teams = _ceil_div(len(ordered), size)
    totals = [Decimal("0") for _ in range(teams)]
    for index, (_, handicap) in enumerate(ordered):
        round_index = index // teams
        slot = index % teams if round_index % 2 == 0 else teams - 1 - index % teams
        totals[slot] += handicap
    spread = max(totals) - min(totals)
    holes_ok = teams <= 18
    green_ct = green * len(records)
    cart_ct = cart * teams
    out = [
        "players: " + str(len(records)),
        "teams: " + str(teams),
        "spread: " + _text(spread),
        "holes_ok: " + _yes(holes_ok),
        "green_ct: " + _two(green_ct),
        "cart_ct: " + _two(cart_ct),
        "total_ct: " + _two(green_ct + cart_ct),
    ]
    out.append("verdict: " + _verdict(holes_ok and len(records) >= teams))
    return out


def _solve_manifest(p, records, today):
    ret = _date(_need(p, "ret", "Trip"), "Trip")
    months = _whole(_need(p, "min", "Trip"), "min")
    cutoff = _add_months(ret, months)
    expiry_fails = 0
    gender_fails = 0
    dob_fails = 0
    adult_fails = 0
    for row in records:
        parts = row.split()
        if len(parts) != 4:
            raise BriefError("each Pax row needs NAME GENDER DOB EXPIRY")
        name, gender, dob_text, expiry_text = parts
        dob = _date(dob_text, "birth")
        expiry = _date(expiry_text, "passport")
        gender_fails += 0 if gender in ("M", "F", "X") else 1
        dob_fails += 1 if dob > ret else 0
        expiry_fails += 1 if expiry < cutoff else 0
        adult_fails += 1 if _add_months(dob, 18 * 12) > ret else 0
    out = [
        "pax: " + str(len(records)),
        "expiry_fails: " + str(expiry_fails),
        "gender_fails: " + str(gender_fails),
        "dob_fails: " + str(dob_fails),
        "adult_fails: " + str(adult_fails),
    ]
    out.append("verdict: " + _verdict(expiry_fails == 0 and gender_fails == 0 and dob_fails == 0 and adult_fails == 0))
    return out


def _solve_gsa(p, records, today):
    pct = _num(_need(p, "pct", "PerDiem"), "pct")
    nights = _whole(_need(p, "nights", "PerDiem"), "nights")
    if not 0 < pct <= 100:
        raise BriefError("the PerDiem pct must be between 1 and 100")
    lodging = Decimal("0")
    meals = Decimal("0")
    total_nights = 0
    cities: list = []
    for row in records:
        parts = row.split()
        if len(parts) != 2:
            raise BriefError("each Nights row needs CITY NIGHTS")
        city = parts[0].upper()
        count = _whole(parts[1], "nights")
        if city not in GSA_CITIES:
            raise BriefError("a Nights city must be a known locality")
        if count <= 0:
            raise BriefError("a nights count must be positive")
        rate, mie = GSA_CITIES[city]
        lodging += rate * count
        meals += mie * count
        total_nights += count
        cities.append(city)
    if total_nights != nights:
        raise BriefError("the PerDiem nights value must equal the row nights")
    first_city, last_city = cities[0], cities[-1]
    cut = Decimal(100 - pct) / Decimal(100)
    meals -= GSA_CITIES[first_city][1] * cut
    meals -= GSA_CITIES[last_city][1] * cut
    total = lodging + meals
    out = [
        "cities: " + str(len(cities)),
        "nights: " + str(total_nights),
        "lod_ct: " + _two(lodging),
        "mie_ct: " + _two(meals),
        "total_ct: " + _two(total),
    ]
    out.append("verdict: " + _verdict(total > 0))
    return out


def _solve_comp(p, records, today):
    limits = {
        "front": _num(_need(p, "front", "Approval"), "front"),
        "mgr": _num(_need(p, "mgr", "Approval"), "mgr"),
        "gm": _num(_need(p, "gm", "Approval"), "gm"),
    }
    budget = _num(_need(p, "budget", "Approval"), "budget")
    used = Decimal("0")
    over = 0
    for row in records:
        parts = row.split()
        if len(parts) != 3:
            raise BriefError("each Comps row needs REASON AMOUNT TIER")
        reason, amount_text, tier = parts
        amount = _num(amount_text, "amount")
        if amount <= 0:
            raise BriefError("a comp amount must be positive")
        if tier not in limits:
            raise BriefError("a Comps tier must be front, mgr or gm")
        used += amount
        over += 1 if amount > limits[tier] else 0
    remaining = budget - used
    out = [
        "comps: " + str(len(records)),
        "over_limit: " + str(over),
        "used_ct: " + _two(used),
        "remaining_ct: " + _two(remaining),
    ]
    out.append("verdict: " + _verdict(over == 0 and remaining >= 0))
    return out


def _solve_haccp(p, records, today):
    cold = _num(_need(p, "cold", "Haccp"), "cold")
    hot = _num(_need(p, "hot", "Haccp"), "hot")
    stage = _num(_need(p, "stage", "Haccp"), "stage")
    cold_fails = 0
    hot_fails = 0
    cool_fails = 0
    for row in records:
        parts = row.split()
        check = parts[0].lower()
        if check == "walkin" and len(parts) == 2:
            cold_fails += 1 if _num(parts[1], "temp") > cold else 0
        elif check == "line" and len(parts) == 2:
            hot_fails += 1 if _num(parts[1], "temp") < hot else 0
        elif check == "cool" and len(parts) == 4:
            start = _num(parts[1], "start")
            end = _num(parts[2], "end")
            hours = _num(parts[3], "hours")
            if start < hot or end > stage or hours > 2:
                cool_fails += 1
        else:
            raise BriefError("a Temps row must read walkin T, line T or cool START END HOURS")
    out = [
        "checks: " + str(len(records)),
        "cold_fails: " + str(cold_fails),
        "hot_fails: " + str(hot_fails),
        "cool_fails: " + str(cool_fails),
    ]
    out.append("verdict: " + _verdict(cold_fails == 0 and hot_fails == 0 and cool_fails == 0))
    return out


SOLVERS = {
    "gov-trv-expense-3way-pnr-folio": _solve_expense,
    "gov-trv-expo-booth-floorplan-qa": _solve_booth,
    "gov-trv-expo-drayage-cwt-invoice": _solve_drayage,
    "gov-trv-fare-exchange-addcollect": _solve_fare,
    "gov-trv-fec-party-pkg-lane-grid": _solve_party,
    "gov-trv-festival-rfid-zone-gate": _solve_rfid,
    "gov-trv-festival-vendor-safety": _solve_vendor,
    "gov-trv-ffp-mqd-pqp-status-calc": _solve_ffp,
    "gov-trv-flight-co2-icao-defra": _solve_co2,
    "gov-trv-florist-event-stem-cost": _solve_floral,
    "gov-trv-fly-america-grant-check": _solve_fly,
    "gov-trv-foreign-vat-reclaim-audit": _solve_vat,
    "gov-trv-fx-receipt-date-convert": _solve_fx,
    "gov-trv-gala-paddle-raise-batch": _solve_gala,
    "gov-trv-gds-pnr-edifact-parse": _solve_pnr,
    "gov-trv-golf-scramble-shotgun-map": _solve_golf,
    "gov-trv-group-manifest-6mo-pass": _solve_manifest,
    "gov-trv-gsa-conus-oconus-perdiem": _solve_gsa,
    "gov-trv-guest-recovery-comp-audit": _solve_comp,
    "gov-trv-haccp-food-temp-danger-qa": _solve_haccp,
}


def solve(brief: Brief) -> list:
    today = _date(brief.date, "brief")
    return SOLVERS[brief.task](brief.params, brief.records, today)


def expected_rows(brief: Brief) -> list:
    return ["entity: " + brief.entity, "date: " + brief.date] + solve(brief)


def digest(task_id: str, lines: list) -> str:
    payload = json.dumps({"lines": lines, "task_id": task_id}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


# ==== checker layer ====
def _parse_candidate(text: str) -> tuple:
    raw = (text or "").strip()
    if not raw:
        raise BriefError("the reply is empty")
    try:
        data = json.loads(raw)
    except ValueError:
        raise BriefError("the reply is not valid JSON")
    if not isinstance(data, dict):
        raise BriefError("the reply must be one JSON object")
    keys = set(data)
    if keys not in (CARD_KEYS, RENDERED_KEYS):
        raise BriefError("the reply needs task_id and lines, plus proof only when rendered")
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        raise BriefError("task_id is not one of the twenty skill ids")
    lines = data.get("lines")
    if not isinstance(lines, list) or not all(isinstance(row, str) for row in lines):
        raise BriefError("lines must be an array of strings")
    if not 2 <= len(lines) <= MAX_LINES:
        raise BriefError("lines must hold between two and sixteen rows")
    if any(not row.strip() for row in lines):
        raise BriefError("lines must not hold an empty row")
    if PLACEHOLDER_RE.search("\n".join(lines)):
        raise BriefError("never keep an angle bracket placeholder")
    proof = data.get("proof")
    if proof is not None and not isinstance(proof, str):
        raise BriefError("proof must be a string")
    return task_id, lines, proof


def check_runtime(input_text: str, output: str) -> list:
    try:
        brief = parse_brief(input_text)
    except RouteError:
        return ["FIX: the brief cannot be routed to one task."]
    except BriefError as exc:
        return ["FIX: the brief cannot be read: %s." % exc]
    try:
        task_id, lines, proof = _parse_candidate(output)
    except BriefError as exc:
        return ["FIX: %s." % exc]
    if task_id != brief.task:
        return ["FIX: task_id must be the id the skill table lists for this brief cue."]
    if proof is None:
        if len(lines) != len(brief.lines):
            return ["FIX: lines must hold the four brief lines, in order."]
        for index, (wanted, got) in enumerate(zip(brief.lines, lines)):
            if _normalize(got) != wanted:
                return ["FIX: lines[%d] must copy the brief line verbatim." % index]
        return []
    try:
        wanted = expected_rows(brief)
    except BriefError as exc:
        return ["FIX: the brief cannot be solved: %s." % exc]
    if len(lines) != len(wanted):
        return ["FIX: lines must hold the rows this brief needs, in order."]
    fixes: list = []
    for index, (want_row, got_row) in enumerate(zip(wanted, lines)):
        if got_row == want_row:
            continue
        if got_row.partition(":")[0].strip().lower() != want_row.partition(":")[0].strip().lower():
            fixes.append("FIX: lines[%d] must be the %s row." % (index, want_row.partition(":")[0].strip()))
        else:
            fixes.append("FIX: lines[%d] has the wrong value for %s." % (index, want_row.partition(":")[0].strip()))
    if fixes:
        return fixes
    if proof != digest(task_id, lines):
        return ["FIX: proof must be the digest of these lines and this task_id."]
    return []


# ----------------------------------------------------------------- grade
def _fail(message: str) -> list:
    return ["FAIL: " + message]


def _label(row: str) -> str:
    return row.partition(":")[0].strip().lower()


def _value(row: str) -> str:
    return row.partition(":")[2].strip()


def _by_label(rows: list) -> dict:
    return {_label(row): _value(row) for row in rows}


def _exact(got: dict, want: dict, fields: tuple) -> list:
    issues: list = []
    for name in fields:
        if name not in got:
            issues.append("FAIL: the %s row is missing." % name)
        elif got[name] != want[name]:
            issues.append("FAIL: the %s row has the wrong value." % name)
    return issues


def _dec(rows: dict, name: str):
    raw = rows.get(name)
    if raw is None:
        return None
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        return None
    return value if value.is_finite() else None


def _checksum(rows: dict, name: str, total: str) -> list:
    part = _dec(rows, name)
    whole = _dec(rows, total)
    if part is None or whole is None:
        return _fail("the %s and %s rows must be numbers." % (name, total))
    if part < 0 or part > whole:
        return _fail("%s cannot be negative or above %s." % (name, total))
    return []


def _grade_expense(got, want, brief):
    issues = _exact(got, want, ("docs", "code_ok", "last4_ok", "date_ok", "total_ct", "claimed_ct", "delta_ct", "verdict"))
    if issues:
        return issues
    total, claimed, delta = _dec(got, "total_ct"), _dec(got, "claimed_ct"), _dec(got, "delta_ct")
    if total is None or claimed is None or delta is None:
        return _fail("the cents rows must be numbers.")
    if total - claimed != delta:
        return _fail("delta_ct must equal total_ct minus claimed_ct.")
    if int(got["docs"]) < 1:
        return _fail("docs must count at least one receipt.")
    return []


def _grade_booth(got, want, brief):
    issues = _exact(got, want, ("booths", "dup_cells", "height_fails", "area_sqft", "adjacency_fails", "gap_fails", "verdict"))
    if issues:
        return issues
    if int(got["area_sqft"]) != 100 * int(got["booths"]):
        return _fail("area_sqft must be one hundred square feet per booth.")
    if int(got["dup_cells"]) >= int(got["booths"]):
        return _fail("dup_cells cannot reach the booth count.")
    return []


def _grade_drayage(got, want, brief):
    issues = _exact(got, want, ("tickets", "billed_lb", "cwt", "base_ct", "ot_ct", "total_ct", "inv_ct", "tie_ok", "verdict"))
    if issues:
        return issues
    if int(got["billed_lb"]) % 100 != 0:
        return _fail("billed_lb must round to whole 100 pound increments.")
    if _dec(got, "cwt") != Decimal(int(got["billed_lb"])) / Decimal(100):
        return _fail("cwt must equal billed_lb divided by one hundred.")
    if _dec(got, "base_ct") + _dec(got, "ot_ct") != _dec(got, "total_ct"):
        return _fail("total_ct must equal base_ct plus ot_ct.")
    return []


def _grade_fare(got, want, brief):
    issues = _exact(got, want, ("coupons", "coupon_ok", "used", "old_ct", "new_ct", "fee_ct", "delta_ct", "mode", "amount_ct", "verdict"))
    if issues:
        return issues
    if got["mode"] not in ("addcollect", "residual"):
        return _fail("mode must read addcollect or residual.")
    if int(got["used"]) > int(got["coupons"]):
        return _fail("used coupons cannot exceed the coupon count.")
    if _dec(got, "amount_ct") != abs(_dec(got, "delta_ct")):
        return _fail("amount_ct must be the size of delta_ct.")
    return []


def _grade_party(got, want, brief):
    issues = _exact(got, want, ("books", "guests", "lanes", "room_conflicts", "pizzas", "drinks", "cards", "verdict"))
    if issues:
        return issues
    guests = int(got["guests"])
    if int(got["pizzas"]) != _ceil_div(guests, 3):
        return _fail("pizzas must be one per three guests, rounded up.")
    if int(got["cards"]) != _ceil_div(guests, 4):
        return _fail("cards must be one per four guests, rounded up.")
    if int(got["drinks"]) != guests:
        return _fail("drinks must equal the guest count.")
    return []


def _grade_rfid(got, want, brief):
    issues = _exact(got, want, ("scans", "dup_serials", "tier_fails", "ga", "vip", "back", "over_cap", "verdict"))
    if issues:
        return issues
    total = int(got["ga"]) + int(got["vip"]) + int(got["back"])
    if total != int(got["scans"]):
        return _fail("the zone counts must add up to the scan count.")
    if int(got["dup_serials"]) > int(got["scans"]):
        return _fail("dup_serials cannot exceed the scan count.")
    return []


def _grade_vendor(got, want, brief):
    issues = _exact(got, want, ("vendors", "permit_fails", "coi_fails", "k_fails", "amp_total", "amp_cap", "amp_ok", "verdict"))
    if issues:
        return issues
    if got["amp_ok"] != _yes(_dec(got, "amp_total") <= _dec(got, "amp_cap")):
        return _fail("amp_ok must compare amp_total with amp_cap.")
    for name in ("permit_fails", "coi_fails", "k_fails"):
        if int(got[name]) > int(got["vendors"]):
            return _fail("%s cannot exceed the vendor count." % name)
    return []


def _grade_ffp(got, want, brief):
    issues = _exact(got, want, ("legs", "pqp", "mqd", "segments", "pqp_gap", "mqd_gap", "seg_gap", "verdict"))
    if issues:
        return issues
    if int(got["segments"]) != int(got["legs"]):
        return _fail("segments must equal the leg count.")
    goal = _num(_need(brief.params, "pqp", "Goal"), "pqp")
    if _dec(got, "pqp") + _dec(got, "pqp_gap") != goal:
        return _fail("pqp plus pqp_gap must equal the goal.")
    return []


def _grade_co2(got, want, brief):
    issues = _exact(got, want, ("routes", "km", "co2_kg", "tonnes", "haul_mix", "verdict"))
    if issues:
        return issues
    kg, tonnes = _dec(got, "co2_kg"), _dec(got, "tonnes")
    if kg is None or tonnes is None:
        return _fail("the emission rows must be numbers.")
    if abs(tonnes * Decimal(1000) - kg) > Decimal("0.5"):
        return _fail("tonnes must equal co2_kg divided by one thousand.")
    if not got["haul_mix"].startswith("short "):
        return _fail("haul_mix must list the short, med and long leg counts.")
    return []


def _grade_floral(got, want, brief):
    issues = _exact(got, want, ("items", "stems", "ros_bunches", "hyd_bunches", "stock_ct", "retail_ct", "lab_ct", "total_ct", "verdict"))
    if issues:
        return issues
    if _dec(got, "retail_ct") + _dec(got, "lab_ct") != _dec(got, "total_ct"):
        return _fail("total_ct must equal retail_ct plus lab_ct.")
    if _dec(got, "stock_ct") > _dec(got, "retail_ct"):
        return _fail("retail_ct must cover the stock cost with markup.")
    return []


def _grade_fly(got, want, brief):
    issues = _exact(got, want, ("legs", "us_flag", "openskies", "fails", "verdict"))
    if issues:
        return issues
    parts = int(got["us_flag"]) + int(got["openskies"]) + int(got["fails"])
    if parts != int(got["legs"]):
        return _fail("the us_flag, openskies and fails counts must add up to the legs.")
    return []


def _grade_vat(got, want, brief):
    issues = _exact(got, want, ("inv", "fields_fails", "country_fails", "claim_ct", "blocked", "verdict"))
    if issues:
        return issues
    if not 0 <= int(got["blocked"]) <= int(got["inv"]):
        return _fail("blocked must count between zero and the invoice count.")
    if _dec(got, "claim_ct") < 0:
        return _fail("a reclaim total cannot be negative.")
    return []


def _grade_fx(got, want, brief):
    issues = _exact(got, want, ("recs", "conv_ct", "fee_ct", "total_ct", "verdict"))
    if issues:
        return issues
    if _dec(got, "conv_ct") + _dec(got, "fee_ct") != _dec(got, "total_ct"):
        return _fail("total_ct must equal conv_ct plus fee_ct.")
    if int(got["recs"]) < 1:
        return _fail("recs must count at least one receipt.")
    return []


def _grade_gala(got, want, brief):
    issues = _exact(got, want, ("bids", "paddles", "gross_ct", "fee_ct", "net_ct", "term_ct", "tie_ok", "verdict"))
    if issues:
        return issues
    if _dec(got, "gross_ct") - _dec(got, "fee_ct") != _dec(got, "net_ct"):
        return _fail("net_ct must equal gross_ct minus fee_ct.")
    if int(got["paddles"]) > int(got["bids"]):
        return _fail("paddles cannot exceed the bid count.")
    return []


def _grade_pnr(got, want, brief):
    issues = _exact(got, want, ("segs", "chrono_ok", "iata_fails", "classes", "fare_ct", "tax_ct", "total_ct", "verdict"))
    if issues:
        return issues
    if len(got["classes"].split()) != int(got["segs"]):
        return _fail("classes must list one booking class per segment.")
    if _dec(got, "fare_ct") + _dec(got, "tax_ct") != _dec(got, "total_ct"):
        return _fail("total_ct must equal fare_ct plus tax_ct.")
    return []


def _grade_golf(got, want, brief):
    issues = _exact(got, want, ("players", "teams", "spread", "holes_ok", "green_ct", "cart_ct", "total_ct", "verdict"))
    if issues:
        return issues
    if _dec(got, "green_ct") + _dec(got, "cart_ct") != _dec(got, "total_ct"):
        return _fail("total_ct must equal green_ct plus cart_ct.")
    if int(got["teams"]) < 1 or int(got["players"]) < int(got["teams"]):
        return _fail("players must fill at least one team.")
    if _dec(got, "spread") < 0:
        return _fail("spread cannot be negative.")
    return []


def _grade_manifest(got, want, brief):
    issues = _exact(got, want, ("pax", "expiry_fails", "gender_fails", "dob_fails", "adult_fails", "verdict"))
    if issues:
        return issues
    for name in ("expiry_fails", "gender_fails", "dob_fails", "adult_fails"):
        if int(got[name]) > int(got["pax"]) or int(got[name]) < 0:
            return _fail("%s must count between zero and the passenger count." % name)
    return []


def _grade_gsa(got, want, brief):
    issues = _exact(got, want, ("cities", "nights", "lod_ct", "mie_ct", "total_ct", "verdict"))
    if issues:
        return issues
    if int(got["nights"]) != _whole(_need(brief.params, "nights", "PerDiem"), "nights"):
        return _fail("nights must equal the PerDiem nights value.")
    if _dec(got, "lod_ct") + _dec(got, "mie_ct") != _dec(got, "total_ct"):
        return _fail("total_ct must equal lod_ct plus mie_ct.")
    return []


def _grade_comp(got, want, brief):
    issues = _exact(got, want, ("comps", "over_limit", "used_ct", "remaining_ct", "verdict"))
    if issues:
        return issues
    budget = _num(_need(brief.params, "budget", "Approval"), "budget")
    if _dec(got, "used_ct") + _dec(got, "remaining_ct") != budget:
        return _fail("used_ct plus remaining_ct must equal the budget.")
    if int(got["over_limit"]) > int(got["comps"]):
        return _fail("over_limit cannot exceed the comp count.")
    return []


def _grade_haccp(got, want, brief):
    issues = _exact(got, want, ("checks", "cold_fails", "hot_fails", "cool_fails", "verdict"))
    if issues:
        return issues
    fails = int(got["cold_fails"]) + int(got["hot_fails"]) + int(got["cool_fails"])
    if fails > int(got["checks"]):
        return _fail("the fail counts cannot exceed the check count.")
    return []


GRADERS = {
    "gov-trv-expense-3way-pnr-folio": _grade_expense,
    "gov-trv-expo-booth-floorplan-qa": _grade_booth,
    "gov-trv-expo-drayage-cwt-invoice": _grade_drayage,
    "gov-trv-fare-exchange-addcollect": _grade_fare,
    "gov-trv-fec-party-pkg-lane-grid": _grade_party,
    "gov-trv-festival-rfid-zone-gate": _grade_rfid,
    "gov-trv-festival-vendor-safety": _grade_vendor,
    "gov-trv-ffp-mqd-pqp-status-calc": _grade_ffp,
    "gov-trv-flight-co2-icao-defra": _grade_co2,
    "gov-trv-florist-event-stem-cost": _grade_floral,
    "gov-trv-fly-america-grant-check": _grade_fly,
    "gov-trv-foreign-vat-reclaim-audit": _grade_vat,
    "gov-trv-fx-receipt-date-convert": _grade_fx,
    "gov-trv-gala-paddle-raise-batch": _grade_gala,
    "gov-trv-gds-pnr-edifact-parse": _grade_pnr,
    "gov-trv-golf-scramble-shotgun-map": _grade_golf,
    "gov-trv-group-manifest-6mo-pass": _grade_manifest,
    "gov-trv-gsa-conus-oconus-perdiem": _grade_gsa,
    "gov-trv-guest-recovery-comp-audit": _grade_comp,
    "gov-trv-haccp-food-temp-danger-qa": _grade_haccp,
}


def check_grade(case: dict, output: str) -> list:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    try:
        brief = parse_brief(str(case.get("input", "")))
        want = expected_rows(brief)
        task_id, lines, _ = _parse_candidate(output)
    except RouteError:
        return _fail("the case brief cannot be routed to one task.")
    except BriefError as exc:
        return _fail("the case cannot be read: %s." % exc)
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != task_id:
        return _fail("task_id does not match the expected card.")
    if expected.get("lines") != want:
        return _fail("the stored expectation drifts from the recomputed answer.")
    if expected.get("proof") != digest(task_id, want):
        return _fail("the stored expectation carries a stale proof.")
    if lines != want:
        return _fail("the answer rows drift from the recomputed answer.")
    return GRADERS[task_id](_by_label(lines), _by_label(want), brief)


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
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: the checker could not evaluate this card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
