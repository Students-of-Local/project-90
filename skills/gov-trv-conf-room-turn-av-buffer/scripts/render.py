#!/usr/bin/env python3
"""Deterministic renderer for the gov-trv-conf-room-turn-av-buffer family skill.

The student copies one four-line brief into a two-key card. This renderer reads the
card, routes it by the unique line-three and line-four keys, and prints one canonical
compact JSON answer card: {"lines": [...], "proof": "<sha256 prefix>", "task_id": ...}.

Parsing is prefix agnostic: a Task line may be the cue, the task id or absent, and the
Entity prefix may be dropped. Every solver uses Decimal with ROUND_HALF_UP.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_DOWN, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "gov-trv-conf-room-turn-av-buffer",
    "gov-trv-convention-shuttle-headway",
    "gov-trv-corp-air-policy-gate",
    "gov-trv-corp-reloc-housing-cap",
    "gov-trv-corp-rfp-lra-rate-parity",
    "gov-trv-cruise-excursion-allaboard",
    "gov-trv-cruise-group-cabin-obc",
    "gov-trv-delivery-app-payout-tie",
    "gov-trv-dmc-program-margin-budget",
    "gov-trv-dot-idb-tarmac-comp",
    "gov-trv-duty-of-care-manifest",
    "gov-trv-eticket-yq-tax-tieout",
    "gov-trv-eu261-uk261-delay-comp",
    "gov-trv-event-bar-consumption-tie",
    "gov-trv-event-photo-shotlist-sla",
    "gov-trv-event-security-guard-ratio",
    "gov-trv-event-swag-bom-pallet",
    "gov-trv-event-waste-diversion-log",
    "gov-trv-eventbrite-tier-payout",
    "gov-trv-exhibitor-badge-lead-quota",
)

CUES = {
    "gov-trv-conf-room-turn-av-buffer": "Room turn buffer",
    "gov-trv-convention-shuttle-headway": "Shuttle headway plan",
    "gov-trv-corp-air-policy-gate": "Corp air policy gate",
    "gov-trv-corp-reloc-housing-cap": "Reloc housing stipend",
    "gov-trv-corp-rfp-lra-rate-parity": "RFP LRA parity",
    "gov-trv-cruise-excursion-allaboard": "Cruise all aboard",
    "gov-trv-cruise-group-cabin-obc": "Cruise group OBC",
    "gov-trv-delivery-app-payout-tie": "Delivery app payout",
    "gov-trv-dmc-program-margin-budget": "DMC program margin",
    "gov-trv-dot-idb-tarmac-comp": "DOT IDB payout",
    "gov-trv-duty-of-care-manifest": "Duty of care map",
    "gov-trv-eticket-yq-tax-tieout": "E-ticket fare tie",
    "gov-trv-eu261-uk261-delay-comp": "EU261 delay payout",
    "gov-trv-event-bar-consumption-tie": "Event bar tie",
    "gov-trv-event-photo-shotlist-sla": "Photo shotlist SLA",
    "gov-trv-event-security-guard-ratio": "Security guard ratio",
    "gov-trv-event-swag-bom-pallet": "Swag BOM pallet",
    "gov-trv-event-waste-diversion-log": "Waste diversion audit",
    "gov-trv-eventbrite-tier-payout": "Ticket tier payout",
    "gov-trv-exhibitor-badge-lead-quota": "Booth badge quota",
}

KEYS = {
    "gov-trv-conf-room-turn-av-buffer": ("turn", "sessions"),
    "gov-trv-convention-shuttle-headway": ("loop", "peak"),
    "gov-trv-corp-air-policy-gate": ("policy", "trips"),
    "gov-trv-corp-reloc-housing-cap": ("cap", "units"),
    "gov-trv-corp-rfp-lra-rate-parity": ("deal", "rates"),
    "gov-trv-cruise-excursion-allaboard": ("port", "tours"),
    "gov-trv-cruise-group-cabin-obc": ("fees", "cabins"),
    "gov-trv-delivery-app-payout-tie": ("terms", "orders"),
    "gov-trv-dmc-program-margin-budget": ("program", "quotes"),
    "gov-trv-dot-idb-tarmac-comp": ("idb", "claims"),
    "gov-trv-duty-of-care-manifest": ("window", "pnrs"),
    "gov-trv-eticket-yq-tax-tieout": ("fare", "tix"),
    "gov-trv-eu261-uk261-delay-comp": ("eu", "flights"),
    "gov-trv-event-bar-consumption-tie": ("bar", "bottles"),
    "gov-trv-event-photo-shotlist-sla": ("sla", "shots"),
    "gov-trv-event-security-guard-ratio": ("guard", "hours"),
    "gov-trv-event-swag-bom-pallet": ("bom", "items"),
    "gov-trv-event-waste-diversion-log": ("goal", "tickets"),
    "gov-trv-eventbrite-tier-payout": ("ticketing", "tiers"),
    "gov-trv-exhibitor-badge-lead-quota": ("booth", "exhibitors"),
}

SIG_TO_TASK = {KEYS[task]: task for task in TASK_IDS}
CUE_TO_TASK = {cue.casefold(): task for task, cue in CUES.items()}
SIG_KEYS = frozenset(key for pair in KEYS.values() for key in pair)
MAX_LINES = 16
TOP_KEYS = {"task_id", "lines"}
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*[:=]\s*(.+)$")
ENTITY_VALUE_RE = re.compile(r"^(.+?)\s*\|\s*(?:date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
BARE_ENTITY_RE = re.compile(r"^([^:|]+?)\s*\|\s*(?:date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLOCK_RE = re.compile(r"^(\d{2}):(\d{2})$")
TICKET_RE = re.compile(r"^\d{13}$")
SKIP_KEYS = {"heading", "title", "summary"}
BULLETS = ("- ", "* ", "\u2022 ")
PLACEHOLDER_RE = re.compile(r"<[^<>]{1,60}>")


class CardError(ValueError):
    """The card cannot be rendered."""


class RouteError(ValueError):
    """The copied lines belong to a different task."""


def _dec(raw, field):
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError):
        raise CardError("the %s value is not a number" % field)


def _dp1(raw):
    return format(raw.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), "f")


def _dp2(raw):
    return format(raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _plain(raw):
    if raw == raw.to_integral_value():
        return str(raw.to_integral_value())
    return format(raw.normalize(), "f")


def _cents(raw):
    return str(int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def proof_of(task_id, lines):
    payload = json.dumps({"lines": lines, "task_id": task_id}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _texts(raw):
    if isinstance(raw, str):
        raw = raw.split("\n")
    if not isinstance(raw, list):
        raise CardError("lines must be an array of strings")
    out = []
    for entry in raw:
        if not isinstance(entry, str):
            raise CardError("lines must hold only strings")
        text = entry.strip()
        for mark in BULLETS:
            if text.startswith(mark):
                text = text[len(mark):].strip()
        if text:
            out.append(text)
    return out


def _date(raw, field):
    if not DATE_RE.match(str(raw).strip()):
        raise CardError("the %s date must be YYYY-MM-DD" % field)
    try:
        return datetime.date.fromisoformat(str(raw).strip())
    except ValueError:
        raise CardError("the %s date is not a real date" % field)


def _clock(raw):
    match = CLOCK_RE.match(str(raw).strip())
    if match is None:
        raise CardError("a clock value must be HH:MM")
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        raise CardError("a clock value must be a real time")
    return hour * 60 + minute


def _clock_out(minutes):
    return "%02d:%02d" % (minutes // 60 % 24, minutes % 60)


def _pairs(value, field):
    out = {}
    for chunk in value.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise CardError("the %s value needs key=value pairs" % field)
        key, _, val = part.partition("=")
        key, val = key.strip().lower(), val.strip()
        if not key or not val:
            raise CardError("the %s value needs key=value pairs" % field)
        if key in out:
            raise CardError("the %s keys must be unique" % field)
        out[key] = val
    if not out:
        raise CardError("the %s value is empty" % field)
    return out


def _records(value, field):
    out = []
    seen = set()
    for chunk in value.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise CardError("each %s row needs id=fields" % field)
        rid, _, rest = part.partition("=")
        rid = rid.strip()
        fields = [item.strip() for item in rest.split("/")]
        if not rid or not rest.strip() or any(not item for item in fields):
            raise CardError("each %s row needs id=fields" % field)
        if rid.lower() in seen:
            raise CardError("the %s ids must be unique" % field)
        seen.add(rid.lower())
        out.append((rid, fields))
    if not out:
        raise CardError("the %s rows are empty" % field)
    return out


def _need(values, names, field):
    for name in names:
        if name not in values:
            raise CardError("the %s value needs %s" % (field, name))


def _yes(raw):
    return str(raw).strip().lower() in ("yes", "y")


def _brief(texts):
    """Split cleaned lines into entity, date, param line, record line and optional cue."""
    if not texts:
        raise CardError("the card is empty")
    keyed = []
    bare = []
    for text in texts:
        if PLACEHOLDER_RE.search(text):
            raise CardError("never copy an angle-bracket placeholder")
        match = KEY_RE.match(text)
        if match is not None:
            key = match.group(1).strip().lower()
            if key in SKIP_KEYS:
                continue
            keyed.append((key, match.group(2).strip()))
        else:
            bare.append(text)
    entity = date = None
    cue = None
    extra = []
    for key, val in keyed:
        if key == "entity":
            match = ENTITY_VALUE_RE.match(val)
            if match is None:
                raise CardError("line two must hold a name, a pipe and a date")
            entity, date = match.group(1).strip(), match.group(2)
        elif key == "task":
            cue = val.strip()
        else:
            extra.append((key, val))
    if entity is None:
        for text in bare:
            match = BARE_ENTITY_RE.match(text)
            if match is not None:
                entity, date = match.group(1).strip(), match.group(2)
                break
    if entity is None or date is None:
        raise CardError("line two must hold a name, a pipe and a date")
    _date(date, "brief")
    if cue is None:
        kept = []
        for key, val in extra:
            if key not in SIG_KEYS and val.casefold() in CUE_TO_TASK:
                cue = val
                continue
            kept.append((key, val))
        extra = kept
    if len(extra) != 2:
        raise CardError("line three and line four must keep the task key words")
    sig = (extra[0][0], extra[1][0])
    return {"entity": entity, "date": date, "cue": cue, "sig": sig,
            "params": _pairs(extra[0][1], sig[0]), "records": _records(extra[1][1], sig[1])}


def _parse_card(raw):
    text = (raw or "").strip()
    if not text:
        raise CardError("the reply is empty")
    try:
        data = json.loads(text)
    except ValueError:
        raise CardError("the reply is not valid JSON")
    if not isinstance(data, dict):
        raise CardError("the reply must be one JSON object")
    if set(data) != TOP_KEYS:
        raise CardError("the reply needs exactly the keys task_id and lines")
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in CUES:
        raise CardError("task_id is not one of the twenty skill ids")
    return task_id, _texts(data["lines"])


def _route(brief, task_id):
    """Prove the copied keys belong to task_id, or name the task they do belong to."""
    owner = SIG_TO_TASK.get(brief["sig"])
    cue = brief["cue"]
    cue_owner = CUE_TO_TASK.get(cue.casefold()) if cue is not None else None
    if owner is not None and owner != task_id:
        raise RouteError("FIX: set task_id to %s" % owner)
    if cue_owner is not None and cue_owner != task_id:
        raise RouteError("FIX: set task_id to %s" % cue_owner)
    if owner is None:
        raise CardError("line three and line four must keep the task key words")


# ---------------------------------------------------------------- solver 01
def _solve_room_turn(values, rows):
    _need(values, ("base", "sw", "av"), "turn")
    base, sw, av = (_dec(values["base"], "turn base"), _dec(values["sw"], "turn sw"),
                    _dec(values["av"], "turn av"))
    sessions = []
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each session row needs id=start/end/style/av")
        start, end = _clock(fields[0]), _clock(fields[1])
        if end <= start:
            raise CardError("each session must end after it starts")
        style, needs_av = fields[2].strip().lower(), _yes(fields[3])
        if style not in ("theater", "rounds"):
            raise CardError("a session style must be theater or rounds")
        sessions.append((start, end, style, needs_av, rid))
    if len(sessions) < 2:
        raise CardError("room turns need at least two sessions")
    sessions.sort(key=lambda item: (item[0], item[1], item[4]))
    gaps, needs, fails = [], [], []
    for before, after in zip(sessions, sessions[1:]):
        gap = after[0] - before[1]
        need = av if after[3] else (sw if after[2] != before[2] else base)
        gaps.append(str(gap))
        needs.append(_plain(need))
        if gap < need:
            fails.append(after[4])
    return ["sessions: " + str(len(sessions)), "gaps: " + " ".join(gaps),
            "need: " + " ".join(needs), "fail: " + (" ".join(fails) if fails else "none"),
            "verdict: " + ("FAIL" if fails else "PASS")]


# ---------------------------------------------------------------- solver 02
def _solve_shuttle(values, rows):
    _need(values, ("seats", "cycle", "hw"), "loop")
    seats = int(_dec(values["seats"], "loop seats"))
    cycle = _dec(values["cycle"], "loop cycle")
    hw = _dec(values["hw"], "loop hw")
    if seats <= 0 or cycle <= 0 or hw <= 0:
        raise CardError("loop seats, cycle and hw must be positive")
    buses = int((cycle / hw).to_integral_value(rounding=ROUND_CEILING))
    cap = int((Decimal(buses * seats) * 60 / cycle).to_integral_value(rounding=ROUND_DOWN))
    over = []
    for rid, fields in rows:
        if len(fields) != 1:
            raise CardError("each peak row needs id=riders")
        if _dec(fields[0], "peak riders") > cap:
            over.append(rid)
    return ["buses: " + str(buses), "cap: " + str(cap),
            "over: " + (" ".join(over) if over else "none"),
            "verdict: " + ("FAIL" if over else "PASS")]


# ---------------------------------------------------------------- solver 03
def _solve_air_policy(values, rows):
    _need(values, ("adv", "long", "delta"), "policy")
    adv = _dec(values["adv"], "policy adv")
    long = _dec(values["long"], "policy long")
    delta = _dec(values["delta"], "policy delta")
    adv_fail = cabin_fail = fare_fail = 0
    fails = []
    for rid, fields in rows:
        if len(fields) != 5:
            raise CardError("each trip row needs id=days/hours/cabin/fare/lowest")
        days, hours = _dec(fields[0], "trip days"), _dec(fields[1], "trip hours")
        cabin = fields[2].strip().lower()
        if cabin not in ("b", "e"):
            raise CardError("a trip cabin must be b or e")
        fare, lowest = _dec(fields[3], "trip fare"), _dec(fields[4], "trip lowest")
        bad_adv = days < adv
        bad_cabin = (hours > long) != (cabin == "b")
        bad_fare = fare > lowest + delta
        adv_fail += 1 if bad_adv else 0
        cabin_fail += 1 if bad_cabin else 0
        fare_fail += 1 if bad_fare else 0
        if bad_adv or bad_cabin or bad_fare:
            fails.append(rid)
    return ["trips: " + str(len(rows)), "adv_fail: " + str(adv_fail),
            "cabin_fail: " + str(cabin_fail), "fare_fail: " + str(fare_fail),
            "fail: " + (" ".join(fails) if fails else "none"),
            "verdict: " + ("FAIL" if fails else "PASS")]


# ---------------------------------------------------------------- solver 04
def _solve_reloc_cap(values, rows):
    _need(values, ("d30", "d60", "d90"), "cap")
    caps = {30: _dec(values["d30"], "cap d30") * 100, 60: _dec(values["d60"], "cap d60") * 100,
            90: _dec(values["d90"], "cap d90") * 100}
    rent_total = fee_total = Decimal("0")
    over = []
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each unit row needs id=days/rent/pet/parking")
        days = int(_dec(fields[0], "unit days"))
        if days <= 0:
            raise CardError("unit days must be positive")
        rent = (_dec(fields[1], "unit rent") * 100 * days / 30).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        fee = (_dec(fields[2], "unit pet") + _dec(fields[3], "unit parking")) * 100
        fee = fee.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        rent_total += rent
        fee_total += fee
        cap = caps[30] if days <= 30 else (caps[60] if days <= 60 else caps[90])
        if rent + fee > cap:
            over.append(rid)
    return ["units: " + str(len(rows)), "rent_cents: " + _cents(rent_total),
            "fee_cents: " + _cents(fee_total), "cap_cents: " + _cents(caps[90]),
            "over: " + (" ".join(over) if over else "none"),
            "verdict: " + ("OVER" if over else "PASS")]


# ---------------------------------------------------------------- solver 05
def _solve_rfp_lra(values, rows):
    _need(values, ("cap", "bo", "bocap"), "deal")
    cap = _dec(values["cap"], "deal cap")
    bo = _date(values["bo"], "deal bo")
    bocap = _dec(values["bocap"], "deal bocap")
    viol = []
    top = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each rate row needs id=date/rate/std")
        day = _date(fields[0], "rate date")
        rate = _dec(fields[1], "rate")
        if fields[2].strip().lower() not in ("yes", "no"):
            raise CardError("a rate std flag must be yes or no")
        limit = bocap if day == bo else cap
        top = max(top, rate)
        if rate > limit:
            viol.append(rid)
    return ["quotes: " + str(len(rows)), "viol: " + (" ".join(viol) if viol else "none"),
            "max: " + _plain(top), "verdict: " + ("FAIL" if viol else "PASS")]


# ---------------------------------------------------------------- solver 06
def _solve_allaboard(values, rows):
    _need(values, ("ab", "tender", "dock"), "port")
    ab = _clock(values["ab"])
    tender = _dec(values["tender"], "port tender")
    dock = _dec(values["dock"], "port dock")
    latest_t = ab - int(tender)
    latest_d = ab - int(dock)
    late = []
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each tour row needs id=end/mode")
        end = _clock(fields[0])
        mode = fields[1].strip().lower()
        if mode not in ("t", "d"):
            raise CardError("a tour mode must be t or d")
        limit = latest_t if mode == "t" else latest_d
        if end > limit:
            late.append(rid)
    return ["tours: " + str(len(rows)), "latest_t: " + _clock_out(latest_t),
            "latest_d: " + _clock_out(latest_d), "late: " + (" ".join(late) if late else "none"),
            "verdict: " + ("LATE" if late else "PASS")]


# ---------------------------------------------------------------- solver 07
def _solve_group_obc(values, rows):
    _need(values, ("ncf", "grat", "obc"), "fees")
    ncf = _dec(values["ncf"], "fees ncf")
    grat = _dec(values["grat"], "fees grat")
    obc = _dec(values["obc"], "fees obc")
    fare_total = fee_total = obc_total = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each cabin row needs id=base/third/fourth/berths")
        base, third, fourth = (_dec(fields[0], "cabin base"), _dec(fields[1], "cabin third"),
                               _dec(fields[2], "cabin fourth"))
        berths = int(_dec(fields[3], "cabin berths"))
        if berths < 2 or berths > 4:
            raise CardError("cabin berths must be 2, 3 or 4")
        fare = base + (third if berths >= 3 else Decimal("0")) + (fourth if berths >= 4 else Decimal("0"))
        fare_total += fare * 100
        fee_total += (ncf + grat) * berths * 100
        obc_total += obc * 100
    net = fare_total + fee_total - obc_total
    return ["cabins: " + str(len(rows)), "fare_cents: " + _cents(fare_total),
            "fee_cents: " + _cents(fee_total), "obc_cents: " + _cents(obc_total),
            "net_cents: " + _cents(net)]


# ---------------------------------------------------------------- solver 08
def _solve_delivery_payout(values, rows):
    _need(values, ("comm", "promo", "tablet"), "terms")
    comm = _dec(values["comm"], "terms comm")
    promo = _dec(values["promo"], "terms promo")
    tablet = _dec(values["tablet"], "terms tablet")
    subtotal = comm_total = promo_total = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each order row needs id=subtotal/tax/promo")
        sub = _dec(fields[0], "order subtotal")
        _dec(fields[1], "order tax")
        share = _dec(fields[2], "order promo")
        subtotal += sub
        comm_total += (sub * comm / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        promo_total += (share * promo / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    payout = subtotal - comm_total - promo_total - tablet
    return ["orders: " + str(len(rows)), "gross: " + _cents(subtotal),
            "comm: " + _cents(comm_total), "promo: " + _cents(promo_total),
            "payout: " + _cents(payout)]


# ---------------------------------------------------------------- solver 09
def _solve_dmc_margin(values, rows):
    _need(values, ("fee", "cont", "target"), "program")
    fee = _dec(values["fee"], "program fee")
    cont = _dec(values["cont"], "program cont")
    target = _dec(values["target"], "program target")
    cost = sum((_dec(fields[0], "quote cost") * 100 for _, fields in rows
                if len(fields) == 1), Decimal("0"))
    if cost <= 0:
        raise CardError("each quote row needs id=cost")
    cont_cents = (cost * cont / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    price = ((cost + cont_cents) * (100 + fee) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    gp = price - cost
    margin = (gp / price * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return ["quotes: " + str(len(rows)), "cost_cents: " + _cents(cost),
            "cont_cents: " + _cents(cont_cents), "price_cents: " + _cents(price),
            "gp_cents: " + _cents(gp), "margin: " + _dp2(margin),
            "verdict: " + ("PASS" if margin >= target else "FAIL")]


# ---------------------------------------------------------------- solver 10
def _solve_dot_idb(values, rows):
    _need(values, ("cap1", "cap2"), "idb")
    cap1 = _dec(values["cap1"], "idb cap1") * 100
    cap2 = _dec(values["cap2"], "idb cap2") * 100
    tier2 = tier4 = 0
    total = Decimal("0")
    zeros = []
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each claim row needs id=type/delay/fare")
        kind = fields[0].strip().lower()
        if kind not in ("dom", "intl"):
            raise CardError("a claim type must be dom or intl")
        delay = _dec(fields[1], "claim delay")
        fare = _dec(fields[2], "claim fare") * 100
        if kind == "dom":
            mult = 4 if delay >= 2 else (2 if delay >= 1 else 0)
        else:
            mult = 4 if delay >= 4 else (2 if delay >= 1 else 0)
        if mult == 0:
            zeros.append(rid)
            continue
        cap = cap2 if mult == 4 else cap1
        tier4 += 1 if mult == 4 else 0
        tier2 += 1 if mult == 2 else 0
        total += min(fare * mult, cap)
    return ["claims: " + str(len(rows)), "tier2: " + str(tier2), "tier4: " + str(tier4),
            "zero: " + (" ".join(zeros) if zeros else "none"), "payout_cents: " + _cents(total),
            "verdict: " + ("PAY" if total > 0 else "NONE")]


# ---------------------------------------------------------------- solver 11
def _solve_duty_of_care(values, rows):
    _need(values, ("a", "b"), "window")
    start = _date(values["a"], "window a")
    end = _date(values["b"], "window b")
    if end < start:
        raise CardError("the window end must not be before its start")
    active = 0
    cities = set()
    blank = []
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each pnr row needs id=city/day/phone/hotel")
        city = fields[0].strip()
        day = int(_dec(fields[1], "pnr day"))
        day_date = start.replace(day=day)
        if not start <= day_date <= end:
            continue
        active += 1
        cities.add(city)
        if not (_yes(fields[2]) and _yes(fields[3])):
            blank.append(rid)
    return ["pnrs: " + str(len(rows)), "active: " + str(active),
            "cities: " + (" ".join(sorted(cities)) if cities else "none"),
            "blank: " + (" ".join(blank) if blank else "none"),
            "verdict: " + ("FAIL" if blank else "PASS")]


# ---------------------------------------------------------------- solver 12
def _solve_eticket(values, rows):
    _need(values, ("tol",), "fare")
    tol = _dec(values["tol"], "fare tol")
    check_ok = tie_ok = 0
    bad = []
    for rid, fields in rows:
        if len(fields) != 5:
            raise CardError("each tix row needs id=number/base/yq/tax/total")
        number = fields[0].strip()
        if not TICKET_RE.match(number):
            raise CardError("a ticket number must hold thirteen digits")
        digits = [int(char) for char in number]
        weight = sum(digit * (1 if index % 2 == 0 else 2) for index, digit in enumerate(digits[:12]))
        check = weight % 7 == digits[12]
        base, yq, tax, total = (_dec(fields[1], "tix base"), _dec(fields[2], "tix yq"),
                                _dec(fields[3], "tix tax"), _dec(fields[4], "tix total"))
        tie = abs(base + yq + tax - total) <= tol
        check_ok += 1 if check else 0
        tie_ok += 1 if tie else 0
        if not (check and tie):
            bad.append(rid)
    return ["tix: " + str(len(rows)), "check_ok: " + str(check_ok), "tie_ok: " + str(tie_ok),
            "bad: " + (" ".join(bad) if bad else "none"),
            "verdict: " + ("FAIL" if bad else "PASS")]


# ---------------------------------------------------------------- solver 13
def _solve_eu261(values, rows):
    _need(values, ("b1", "b2", "red"), "eu")
    b1 = _dec(values["b1"], "eu b1")
    b2 = _dec(values["b2"], "eu b2")
    red = _dec(values["red"], "eu red")
    total = Decimal("0")
    zeros = []
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each flight row needs id=km/delay/reduced")
        km = _dec(fields[0], "flight km")
        delay = _dec(fields[1], "flight delay")
        reduced = _yes(fields[2])
        if delay < 180:
            zeros.append(rid)
            continue
        amount = Decimal("250") if km < b1 else (Decimal("400") if km <= b2 else Decimal("600"))
        if reduced:
            amount = amount * (100 - red) / 100
        total += amount
    return ["flights: " + str(len(rows)), "eur: " + _plain(total),
            "zero: " + (" ".join(zeros) if zeros else "none"),
            "verdict: " + ("PAY" if total > 0 else "NONE")]


# ---------------------------------------------------------------- solver 14
def _solve_bar_tie(values, rows):
    _need(values, ("pour", "rate", "pp", "guests", "cork"), "bar")
    pour = _dec(values["pour"], "bar pour")
    rate = _dec(values["rate"], "bar rate")
    pp = _dec(values["pp"], "bar pp")
    guests = int(_dec(values["guests"], "bar guests"))
    cork = _dec(values["cork"], "bar cork")
    if pour <= 0:
        raise CardError("bar pour must be positive")
    ml = sum((_dec(fields[0], "bottle count") * _dec(fields[1], "bottle ml")
              for _, fields in rows if len(fields) == 2), Decimal("0"))
    if len([1 for _, fields in rows if len(fields) == 2]) != len(rows):
        raise CardError("each bottle row needs id=count/ml")
    pours = int((ml / pour).to_integral_value(rounding=ROUND_DOWN))
    host = pours * rate
    package = guests * pp
    bottle_cork = len(rows) * cork
    bill = min(host, package) + bottle_cork
    return ["ml: " + _plain(ml), "pours: " + str(pours), "host: " + _plain(host),
            "pkg: " + _plain(package), "cork: " + _plain(bottle_cork), "bill: " + _plain(bill)]


# ---------------------------------------------------------------- solver 15
def _solve_photo_sla(values, rows):
    _need(values, ("days",), "sla")
    days = _dec(values["days"], "sla days")
    missing = []
    late = []
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each shot row needs id=shoot/delivery")
        shoot = _date(fields[0], "shot shoot")
        raw = fields[1].strip()
        if raw.lower() == "none":
            missing.append(rid)
            continue
        delivery = _date(raw, "shot delivery")
        if (delivery - shoot).days > days:
            late.append(rid)
    return ["shots: " + str(len(rows)), "missing: " + (" ".join(missing) if missing else "none"),
            "late: " + (" ".join(late) if late else "none"),
            "verdict: " + ("FAIL" if (missing or late) else "PASS")]


# ---------------------------------------------------------------- solver 16
def _solve_guard_ratio(values, rows):
    _need(values, ("hi", "lo", "cut"), "guard")
    hi = _dec(values["hi"], "guard hi")
    lo = _dec(values["lo"], "guard lo")
    cut = _dec(values["cut"], "guard cut")
    if hi <= 0 or lo <= 0:
        raise CardError("guard ratios must be positive")
    needs, short = [], []
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each hour row needs id=crowd/guards")
        crowd = int(_dec(fields[0], "hour crowd"))
        guards = int(_dec(fields[1], "hour guards"))
        div = hi if crowd >= cut else lo
        need = -(-crowd // int(div))
        needs.append(str(need))
        if guards < need:
            short.append(rid)
    return ["hours: " + str(len(rows)), "need: " + " ".join(needs),
            "short: " + (" ".join(short) if short else "none"),
            "verdict: " + ("FAIL" if short else "PASS")]


# ---------------------------------------------------------------- solver 17
def _solve_swag_bom(values, rows):
    _need(values, ("att", "buf", "min"), "bom")
    att = _dec(values["att"], "bom att")
    buf = _dec(values["buf"], "bom buf")
    labor_rate = _dec(values["min"], "bom min")
    units, boxes = [], []
    weight = Decimal("0")
    labor = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each item row needs id=per/pack/lb")
        per = _dec(fields[0], "item per")
        pack = int(_dec(fields[1], "item pack"))
        lb = _dec(fields[2], "item lb")
        if pack <= 0:
            raise CardError("item pack must be positive")
        raw = att * (100 + buf) / 100 * per
        count = int((raw / pack).to_integral_value(rounding=ROUND_CEILING))
        qty = count * pack
        units.append(str(qty))
        boxes.append(str(count))
        weight += Decimal(qty) * lb
        labor += Decimal(count) * labor_rate
    return ["items: " + str(len(rows)), "units: " + " ".join(units),
            "boxes: " + " ".join(boxes), "lb: " + _dp2(weight),
            "labor_min: " + _dp2(labor)]


# ---------------------------------------------------------------- solver 18
def _solve_waste(values, rows):
    _need(values, ("pct",), "goal")
    goal = _dec(values["pct"], "goal pct")
    landfill = diverted = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each ticket row needs id=landfill/recycle/compost/donation")
        landfill += _dec(fields[0], "ticket landfill")
        diverted += _dec(fields[1], "ticket recycle") + _dec(fields[2], "ticket compost") + _dec(fields[3], "ticket donation")
    total = landfill + diverted
    if total <= 0:
        raise CardError("waste tickets must add up to a positive weight")
    pct = (diverted / total * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return ["landfill: " + _plain(landfill), "diverted: " + _plain(diverted),
            "total: " + _plain(total), "pct: " + _dp2(pct),
            "verdict: " + ("PASS" if pct >= goal else "FAIL")]


# ---------------------------------------------------------------- solver 19
def _solve_ticket_tiers(values, rows):
    _need(values, ("svc", "pay", "fix"), "ticketing")
    svc = _dec(values["svc"], "ticketing svc")
    pay = _dec(values["pay"], "ticketing pay")
    fix = _dec(values["fix"], "ticketing fix") * 100
    over = []
    gross = Decimal("0")
    sold_total = 0
    for rid, fields in rows:
        if len(fields) != 5:
            raise CardError("each tier row needs id=cap/sold/comp/held/price")
        cap, sold, comp, held = (int(_dec(fields[0], "tier cap")), int(_dec(fields[1], "tier sold")),
                                 int(_dec(fields[2], "tier comp")), int(_dec(fields[3], "tier held")))
        price = _dec(fields[4], "tier price")
        if sold + comp + held > cap:
            over.append(rid)
        gross += Decimal(sold) * price * 100
        sold_total += sold
    gross = gross.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    fee = ((gross * svc / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
           + (gross * pay / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
           + fix * sold_total)
    net = gross - fee
    return ["tiers: " + str(len(rows)), "over: " + (" ".join(over) if over else "none"),
            "gross_cents: " + _cents(gross), "fee_cents: " + _cents(fee),
            "net_cents: " + _cents(net),
            "verdict: " + ("OVER" if over else "PASS")]


# ---------------------------------------------------------------- solver 20
def _solve_booth_badges(values, rows):
    _need(values, ("free", "per", "extra", "dev"), "booth")
    free = int(_dec(values["free"], "booth free"))
    per = int(_dec(values["per"], "booth per"))
    extra_price = _dec(values["extra"], "booth extra")
    dev_limit = int(_dec(values["dev"], "booth dev"))
    if per <= 0:
        raise CardError("booth per must be positive")
    frees, extras, devices = [], [], []
    charge = Decimal("0")
    short = []
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each exhibitor row needs id=sqft/staff/devices")
        sqft = int(_dec(fields[0], "exh sqft"))
        staff = int(_dec(fields[1], "exh staff"))
        asked = int(_dec(fields[2], "exh devices"))
        grant = (sqft // per) * free
        paid = max(0, staff - grant)
        frees.append(str(grant))
        extras.append(str(paid))
        charge += paid * extra_price
        devices.append(str(min(asked, dev_limit)))
        if asked > dev_limit:
            short.append(rid)
    return ["booths: " + str(len(rows)), "free: " + " ".join(frees),
            "extra: " + " ".join(extras), "charge: " + _plain(charge),
            "devices: " + " ".join(devices),
            "short: " + (" ".join(short) if short else "none"),
            "verdict: " + ("SHORT" if short else "PASS")]


SOLVERS = {
    "gov-trv-conf-room-turn-av-buffer": _solve_room_turn,
    "gov-trv-convention-shuttle-headway": _solve_shuttle,
    "gov-trv-corp-air-policy-gate": _solve_air_policy,
    "gov-trv-corp-reloc-housing-cap": _solve_reloc_cap,
    "gov-trv-corp-rfp-lra-rate-parity": _solve_rfp_lra,
    "gov-trv-cruise-excursion-allaboard": _solve_allaboard,
    "gov-trv-cruise-group-cabin-obc": _solve_group_obc,
    "gov-trv-delivery-app-payout-tie": _solve_delivery_payout,
    "gov-trv-dmc-program-margin-budget": _solve_dmc_margin,
    "gov-trv-dot-idb-tarmac-comp": _solve_dot_idb,
    "gov-trv-duty-of-care-manifest": _solve_duty_of_care,
    "gov-trv-eticket-yq-tax-tieout": _solve_eticket,
    "gov-trv-eu261-uk261-delay-comp": _solve_eu261,
    "gov-trv-event-bar-consumption-tie": _solve_bar_tie,
    "gov-trv-event-photo-shotlist-sla": _solve_photo_sla,
    "gov-trv-event-security-guard-ratio": _solve_guard_ratio,
    "gov-trv-event-swag-bom-pallet": _solve_swag_bom,
    "gov-trv-event-waste-diversion-log": _solve_waste,
    "gov-trv-eventbrite-tier-payout": _solve_ticket_tiers,
    "gov-trv-exhibitor-badge-lead-quota": _solve_booth_badges,
}


def render(raw):
    task_id, texts = _parse_card(raw)
    brief = _brief(texts)
    _route(brief, task_id)
    lines = ["entity: " + brief["entity"], "date: " + brief["date"]]
    lines += SOLVERS[task_id](brief["params"], brief["records"])
    if not 2 <= len(lines) <= MAX_LINES:
        raise CardError("the solver produced an unsupported row count")
    card = {"lines": lines, "proof": proof_of(task_id, lines), "task_id": task_id}
    return json.dumps(card, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the renderer could not read the input file")
        return 1
    try:
        print(render(raw))
    except RouteError as exc:
        print(str(exc))
        return 1
    except CardError as exc:
        print("FIX: %s" % exc)
        return 1
    except Exception:
        print("FIX: the renderer could not read this card")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
