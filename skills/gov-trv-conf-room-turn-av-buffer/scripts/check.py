#!/usr/bin/env python3
"""Two-layer deterministic checker for the gov-trv-conf-room-turn-av-buffer family skill.

Layer 1 (runtime) reads only the case brief. It parses the brief on its own, verifies a
copied card line for line with exact case, and verifies a rendered card against its own
recomputation and the proof digest. It prints rule-only FIX lines and never names the
expected task id.

Layer 2 (grade) runs layer 1, proves the stored expectation still equals the
recomputation, and then runs the dedicated grader for the case's task.

stdlib only, Decimal only, no network, no files beyond --case and --output.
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
MAX_LINES = 16
CARD_KEYS = {"task_id", "lines"}
RENDERED_KEYS = {"task_id", "lines", "proof"}
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*[:=]\s*(.+)$")
ENTITY_VALUE_RE = re.compile(r"^(.+?)\s*\|\s*(?:date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
BARE_ENTITY_RE = re.compile(r"^([^:|]+?)\s*\|\s*(?:date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLOCK_RE = re.compile(r"^(\d{2}):(\d{2})$")
TICKET_RE = re.compile(r"^\d{13}$")
PLACEHOLDER_RE = re.compile(r"<[^<>]{1,60}>")
SKIP_KEYS = {"heading", "title", "summary"}
BULLETS = ("- ", "* ", "\u2022 ")


class BriefError(ValueError):
    """The brief or the candidate cannot be read."""


def _num(raw, field):
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError):
        raise BriefError("the %s value is not a number" % field)


def _text(value):
    if value == value.to_integral_value():
        return str(value.to_integral_value())
    return format(value.normalize(), "f")


def _one(value):
    return format(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), "f")


def _two(value):
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _int(value):
    return str(int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def digest(task_id, lines):
    payload = json.dumps({"lines": lines, "task_id": task_id}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _date(raw, field):
    if not DATE_RE.match(str(raw).strip()):
        raise BriefError("a %s date must be YYYY-MM-DD" % field)
    try:
        return datetime.date.fromisoformat(str(raw).strip())
    except ValueError:
        raise BriefError("a %s date is not a real date" % field)


def _clock(raw):
    match = CLOCK_RE.match(str(raw).strip())
    if match is None:
        raise BriefError("a clock value must be HH:MM")
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        raise BriefError("a clock value must be a real time")
    return hour * 60 + minute


def _clock_out(minutes):
    return "%02d:%02d" % (minutes // 60 % 24, minutes % 60)


def _yes(raw):
    return str(raw).strip().lower() in ("yes", "y")


def _clean(texts):
    out = []
    for entry in texts:
        text = str(entry).strip()
        for mark in BULLETS:
            if text.startswith(mark):
                text = text[len(mark):].strip()
        if text:
            out.append(text)
    return out


def _split(texts):
    keyed, bare = [], []
    for text in texts:
        if PLACEHOLDER_RE.search(text):
            raise BriefError("the brief must not hold an angle-bracket placeholder")
        match = KEY_RE.match(text)
        if match is not None:
            key = match.group(1).strip().lower()
            if key in SKIP_KEYS:
                continue
            keyed.append((key, match.group(2).strip()))
        else:
            bare.append(text)
    return keyed, bare


def _pairs(raw, field):
    out = {}
    for chunk in raw.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise BriefError("the %s value needs key=value pairs" % field)
        key, _, val = part.partition("=")
        key, val = key.strip().lower(), val.strip()
        if not key or not val:
            raise BriefError("the %s value needs key=value pairs" % field)
        if key in out:
            raise BriefError("the %s keys must be unique" % field)
        out[key] = val
    if not out:
        raise BriefError("the %s value is empty" % field)
    return out


def _records(raw, field):
    out = []
    seen = set()
    for chunk in raw.split(";"):
        part = chunk.strip()
        if not part:
            continue
        if "=" not in part:
            raise BriefError("each %s row needs id=fields" % field)
        rid, _, rest = part.partition("=")
        rid = rid.strip()
        fields = [item.strip() for item in rest.split("/")]
        if not rid or not rest.strip() or any(not item for item in fields):
            raise BriefError("each %s row needs id=fields" % field)
        if rid.lower() in seen:
            raise BriefError("the %s ids must be unique" % field)
        seen.add(rid.lower())
        out.append((rid, fields))
    if not out:
        raise BriefError("the %s rows are empty" % field)
    return out


class Brief:
    __slots__ = ("task", "entity", "date", "params", "records", "lines")

    def __init__(self, task, entity, date, params, records, lines):
        self.task = task
        self.entity = entity
        self.date = date
        self.params = params
        self.records = records
        self.lines = lines


def parse_brief(text):
    if not isinstance(text, str) or not text.strip():
        raise BriefError("the brief is missing")
    texts = _clean(text.splitlines())
    keyed, bare = _split(texts)
    entity = date = None
    extra = []
    for key, val in keyed:
        if key == "entity":
            match = ENTITY_VALUE_RE.match(val)
            if match is None:
                raise BriefError("line two must hold a name, a pipe and a date")
            entity, date = match.group(1).strip(), match.group(2)
        elif key == "task":
            continue
        else:
            extra.append((key, val))
    if entity is None:
        for text in bare:
            match = BARE_ENTITY_RE.match(text)
            if match is not None:
                entity, date = match.group(1).strip(), match.group(2)
                break
    if entity is None or date is None:
        raise BriefError("line two must hold a name, a pipe and a date")
    _date(date, "brief")
    if len(extra) != 2:
        raise BriefError("line three and line four must keep the task key words")
    sig = (extra[0][0], extra[1][0])
    task = SIG_TO_TASK.get(sig)
    if task is None:
        raise BriefError("line three and line four must keep the task key words")
    params = _pairs(extra[0][1], sig[0])
    records = _records(extra[1][1], sig[1])
    return Brief(task, entity, date, params, records, texts)


# ----------------------------------------------------------------- solvers
def solve(brief):
    task, p, records = brief.task, brief.params, brief.records
    today = _date(brief.date, "brief")

    if task == "gov-trv-conf-room-turn-av-buffer":
        base, sw, av = _num(p["base"], "base"), _num(p["sw"], "sw"), _num(p["av"], "av")
        sessions = []
        for rid, fields in records:
            if len(fields) != 4:
                raise BriefError("each session row needs id=start/end/style/av")
            start, end = _clock(fields[0]), _clock(fields[1])
            if end <= start:
                raise BriefError("each session must end after it starts")
            style = fields[2].strip().lower()
            if style not in ("theater", "rounds"):
                raise BriefError("a session style must be theater or rounds")
            sessions.append((start, end, style, _yes(fields[3]), rid))
        if len(sessions) < 2:
            raise BriefError("room turns need at least two sessions")
        sessions.sort(key=lambda item: (item[0], item[1], item[4]))
        gaps, needs, fails = [], [], []
        for before, after in zip(sessions, sessions[1:]):
            gap = after[0] - before[1]
            need = av if after[3] else (sw if after[2] != before[2] else base)
            gaps.append(str(gap))
            needs.append(_text(need))
            if gap < need:
                fails.append(after[4])
        return ["sessions: " + str(len(sessions)), "gaps: " + " ".join(gaps),
                "need: " + " ".join(needs), "fail: " + (" ".join(fails) if fails else "none"),
                "verdict: " + ("FAIL" if fails else "PASS")]

    if task == "gov-trv-convention-shuttle-headway":
        seats = int(_num(p["seats"], "seats"))
        cycle, hw = _num(p["cycle"], "cycle"), _num(p["hw"], "hw")
        if seats <= 0 or cycle <= 0 or hw <= 0:
            raise BriefError("seats, cycle and hw must be positive")
        buses = int((cycle / hw).to_integral_value(rounding=ROUND_CEILING))
        cap = int((Decimal(buses * seats) * 60 / cycle).to_integral_value(rounding=ROUND_DOWN))
        over = [rid for rid, fields in records if _num(fields[0], "riders") > cap]
        return ["buses: " + str(buses), "cap: " + str(cap),
                "over: " + (" ".join(over) if over else "none"),
                "verdict: " + ("FAIL" if over else "PASS")]

    if task == "gov-trv-corp-air-policy-gate":
        adv, long = _num(p["adv"], "adv"), _num(p["long"], "long")
        delta = _num(p["delta"], "delta")
        counts = [0, 0, 0]
        fails = []
        for rid, fields in records:
            if len(fields) != 5:
                raise BriefError("each trip row needs id=days/hours/cabin/fare/lowest")
            days, hours = _num(fields[0], "days"), _num(fields[1], "hours")
            cabin = fields[2].strip().lower()
            if cabin not in ("b", "e"):
                raise BriefError("a trip cabin must be b or e")
            flags = (days < adv, (hours > long) != (cabin == "b"),
                     _num(fields[3], "fare") > _num(fields[4], "lowest") + delta)
            counts = [value + (1 if flag else 0) for value, flag in zip(counts, flags)]
            if any(flags):
                fails.append(rid)
        return ["trips: " + str(len(records)), "adv_fail: " + str(counts[0]),
                "cabin_fail: " + str(counts[1]), "fare_fail: " + str(counts[2]),
                "fail: " + (" ".join(fails) if fails else "none"),
                "verdict: " + ("FAIL" if fails else "PASS")]

    if task == "gov-trv-corp-reloc-housing-cap":
        caps = {30: _num(p["d30"], "d30") * 100, 60: _num(p["d60"], "d60") * 100,
                90: _num(p["d90"], "d90") * 100}
        rent_total = fee_total = Decimal("0")
        over = []
        for rid, fields in records:
            if len(fields) != 4:
                raise BriefError("each unit row needs id=days/rent/pet/parking")
            days = int(_num(fields[0], "days"))
            if days <= 0:
                raise BriefError("unit days must be positive")
            rent = (_num(fields[1], "rent") * 100 * days / 30).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            fee = ((_num(fields[2], "pet") + _num(fields[3], "parking")) * 100).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP)
            rent_total += rent
            fee_total += fee
            cap = caps[30] if days <= 30 else (caps[60] if days <= 60 else caps[90])
            if rent + fee > cap:
                over.append(rid)
        return ["units: " + str(len(records)), "rent_cents: " + _int(rent_total),
                "fee_cents: " + _int(fee_total), "cap_cents: " + _int(caps[90]),
                "over: " + (" ".join(over) if over else "none"),
                "verdict: " + ("OVER" if over else "PASS")]

    if task == "gov-trv-corp-rfp-lra-rate-parity":
        cap = _num(p["cap"], "cap")
        bo = _date(p["bo"], "bo")
        bocap = _num(p["bocap"], "bocap")
        viol = []
        top = Decimal("0")
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each rate row needs id=date/rate/std")
            day = _date(fields[0], "rate")
            rate = _num(fields[1], "rate")
            if fields[2].strip().lower() not in ("yes", "no"):
                raise BriefError("a rate std flag must be yes or no")
            top = max(top, rate)
            if rate > (bocap if day == bo else cap):
                viol.append(rid)
        return ["quotes: " + str(len(records)), "viol: " + (" ".join(viol) if viol else "none"),
                "max: " + _text(top), "verdict: " + ("FAIL" if viol else "PASS")]

    if task == "gov-trv-cruise-excursion-allaboard":
        ab = _clock(p["ab"])
        latest_t = ab - int(_num(p["tender"], "tender"))
        latest_d = ab - int(_num(p["dock"], "dock"))
        late = []
        for rid, fields in records:
            if len(fields) != 2:
                raise BriefError("each tour row needs id=end/mode")
            end = _clock(fields[0])
            mode = fields[1].strip().lower()
            if mode not in ("t", "d"):
                raise BriefError("a tour mode must be t or d")
            if end > (latest_t if mode == "t" else latest_d):
                late.append(rid)
        return ["tours: " + str(len(records)), "latest_t: " + _clock_out(latest_t),
                "latest_d: " + _clock_out(latest_d), "late: " + (" ".join(late) if late else "none"),
                "verdict: " + ("LATE" if late else "PASS")]

    if task == "gov-trv-cruise-group-cabin-obc":
        ncf, grat = _num(p["ncf"], "ncf"), _num(p["grat"], "grat")
        obc = _num(p["obc"], "obc")
        fare_total = fee_total = obc_total = Decimal("0")
        for rid, fields in records:
            if len(fields) != 4:
                raise BriefError("each cabin row needs id=base/third/fourth/berths")
            base, third, fourth = (_num(fields[0], "base"), _num(fields[1], "third"),
                                   _num(fields[2], "fourth"))
            berths = int(_num(fields[3], "berths"))
            if berths < 2 or berths > 4:
                raise BriefError("cabin berths must be 2, 3 or 4")
            fare = base + (third if berths >= 3 else Decimal("0")) + (fourth if berths >= 4 else Decimal("0"))
            fare_total += fare * 100
            fee_total += (ncf + grat) * berths * 100
            obc_total += obc * 100
        return ["cabins: " + str(len(records)), "fare_cents: " + _int(fare_total),
                "fee_cents: " + _int(fee_total), "obc_cents: " + _int(obc_total),
                "net_cents: " + _int(fare_total + fee_total - obc_total)]

    if task == "gov-trv-delivery-app-payout-tie":
        comm, promo = _num(p["comm"], "comm"), _num(p["promo"], "promo")
        tablet = _num(p["tablet"], "tablet")
        subtotal = comm_total = promo_total = Decimal("0")
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each order row needs id=subtotal/tax/promo")
            sub, share = _num(fields[0], "subtotal"), _num(fields[2], "promo")
            subtotal += sub
            comm_total += (sub * comm / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            promo_total += (share * promo / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return ["orders: " + str(len(records)), "gross: " + _int(subtotal),
                "comm: " + _int(comm_total), "promo: " + _int(promo_total),
                "payout: " + _int(subtotal - comm_total - promo_total - tablet)]

    if task == "gov-trv-dmc-program-margin-budget":
        fee, cont = _num(p["fee"], "fee"), _num(p["cont"], "cont")
        target = _num(p["target"], "target")
        cost = sum((_num(fields[0], "cost") * 100 for _, fields in records), Decimal("0"))
        cont_cents = (cost * cont / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        price = ((cost + cont_cents) * (100 + fee) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        gp = price - cost
        margin = (gp / price * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return ["quotes: " + str(len(records)), "cost_cents: " + _int(cost),
                "cont_cents: " + _int(cont_cents), "price_cents: " + _int(price),
                "gp_cents: " + _int(gp), "margin: " + _two(margin),
                "verdict: " + ("PASS" if margin >= target else "FAIL")]

    if task == "gov-trv-dot-idb-tarmac-comp":
        cap1 = _num(p["cap1"], "cap1") * 100
        cap2 = _num(p["cap2"], "cap2") * 100
        tier2 = tier4 = 0
        total = Decimal("0")
        zeros = []
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each claim row needs id=type/delay/fare")
            kind = fields[0].strip().lower()
            if kind not in ("dom", "intl"):
                raise BriefError("a claim type must be dom or intl")
            delay, fare = _num(fields[1], "delay"), _num(fields[2], "fare") * 100
            if kind == "dom":
                mult = 4 if delay >= 2 else (2 if delay >= 1 else 0)
            else:
                mult = 4 if delay >= 4 else (2 if delay >= 1 else 0)
            if mult == 0:
                zeros.append(rid)
                continue
            tier4 += 1 if mult == 4 else 0
            tier2 += 1 if mult == 2 else 0
            total += min(fare * mult, cap2 if mult == 4 else cap1)
        return ["claims: " + str(len(records)), "tier2: " + str(tier2), "tier4: " + str(tier4),
                "zero: " + (" ".join(zeros) if zeros else "none"), "payout_cents: " + _int(total),
                "verdict: " + ("PAY" if total > 0 else "NONE")]

    if task == "gov-trv-duty-of-care-manifest":
        start, end = _date(p["a"], "a"), _date(p["b"], "b")
        if end < start:
            raise BriefError("the window end must not be before its start")
        active = 0
        cities = set()
        blank = []
        for rid, fields in records:
            if len(fields) != 4:
                raise BriefError("each pnr row needs id=city/day/phone/hotel")
            day_date = start.replace(day=int(_num(fields[1], "day")))
            if not start <= day_date <= end:
                continue
            active += 1
            cities.add(fields[0].strip())
            if not (_yes(fields[2]) and _yes(fields[3])):
                blank.append(rid)
        return ["pnrs: " + str(len(records)), "active: " + str(active),
                "cities: " + (" ".join(sorted(cities)) if cities else "none"),
                "blank: " + (" ".join(blank) if blank else "none"),
                "verdict: " + ("FAIL" if blank else "PASS")]

    if task == "gov-trv-eticket-yq-tax-tieout":
        tol = _num(p["tol"], "tol")
        check_ok = tie_ok = 0
        bad = []
        for rid, fields in records:
            if len(fields) != 5:
                raise BriefError("each tix row needs id=number/base/yq/tax/total")
            number = fields[0].strip()
            if not TICKET_RE.match(number):
                raise BriefError("a ticket number must hold thirteen digits")
            digits = [int(char) for char in number]
            check = sum(d * (1 if i % 2 == 0 else 2) for i, d in enumerate(digits[:12])) % 7 == digits[12]
            tie = abs(_num(fields[1], "base") + _num(fields[2], "yq") + _num(fields[3], "tax")
                      - _num(fields[4], "total")) <= tol
            check_ok += 1 if check else 0
            tie_ok += 1 if tie else 0
            if not (check and tie):
                bad.append(rid)
        return ["tix: " + str(len(records)), "check_ok: " + str(check_ok), "tie_ok: " + str(tie_ok),
                "bad: " + (" ".join(bad) if bad else "none"),
                "verdict: " + ("FAIL" if bad else "PASS")]

    if task == "gov-trv-eu261-uk261-delay-comp":
        b1, b2 = _num(p["b1"], "b1"), _num(p["b2"], "b2")
        red = _num(p["red"], "red")
        total = Decimal("0")
        zeros = []
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each flight row needs id=km/delay/reduced")
            km, delay = _num(fields[0], "km"), _num(fields[1], "delay")
            if delay < 180:
                zeros.append(rid)
                continue
            amount = Decimal("250") if km < b1 else (Decimal("400") if km <= b2 else Decimal("600"))
            if _yes(fields[2]):
                amount = amount * (100 - red) / 100
            total += amount
        return ["flights: " + str(len(records)), "eur: " + _text(total),
                "zero: " + (" ".join(zeros) if zeros else "none"),
                "verdict: " + ("PAY" if total > 0 else "NONE")]

    if task == "gov-trv-event-bar-consumption-tie":
        pour = _num(p["pour"], "pour")
        rate, pp = _num(p["rate"], "rate"), _num(p["pp"], "pp")
        guests, cork = int(_num(p["guests"], "guests")), _num(p["cork"], "cork")
        if pour <= 0:
            raise BriefError("bar pour must be positive")
        ml = Decimal("0")
        for rid, fields in records:
            if len(fields) != 2:
                raise BriefError("each bottle row needs id=count/ml")
            ml += _num(fields[0], "count") * _num(fields[1], "ml")
        pours = int((ml / pour).to_integral_value(rounding=ROUND_DOWN))
        host, package = pours * rate, guests * pp
        bottle_cork = len(records) * cork
        return ["ml: " + _text(ml), "pours: " + str(pours), "host: " + _text(host),
                "pkg: " + _text(package), "cork: " + _text(bottle_cork),
                "bill: " + _text(min(host, package) + bottle_cork)]

    if task == "gov-trv-event-photo-shotlist-sla":
        days = _num(p["days"], "days")
        missing, late = [], []
        for rid, fields in records:
            if len(fields) != 2:
                raise BriefError("each shot row needs id=shoot/delivery")
            shoot = _date(fields[0], "shoot")
            if fields[1].strip().lower() == "none":
                missing.append(rid)
                continue
            if (_date(fields[1], "delivery") - shoot).days > days:
                late.append(rid)
        return ["shots: " + str(len(records)), "missing: " + (" ".join(missing) if missing else "none"),
                "late: " + (" ".join(late) if late else "none"),
                "verdict: " + ("FAIL" if (missing or late) else "PASS")]

    if task == "gov-trv-event-security-guard-ratio":
        hi, lo = _num(p["hi"], "hi"), _num(p["lo"], "lo")
        cut = _num(p["cut"], "cut")
        if hi <= 0 or lo <= 0:
            raise BriefError("guard ratios must be positive")
        needs, short = [], []
        for rid, fields in records:
            if len(fields) != 2:
                raise BriefError("each hour row needs id=crowd/guards")
            crowd, guards = int(_num(fields[0], "crowd")), int(_num(fields[1], "guards"))
            need = -(-crowd // int(hi if crowd >= cut else lo))
            needs.append(str(need))
            if guards < need:
                short.append(rid)
        return ["hours: " + str(len(records)), "need: " + " ".join(needs),
                "short: " + (" ".join(short) if short else "none"),
                "verdict: " + ("FAIL" if short else "PASS")]

    if task == "gov-trv-event-swag-bom-pallet":
        att, buf = _num(p["att"], "att"), _num(p["buf"], "buf")
        labor_rate = _num(p["min"], "min")
        units, boxes = [], []
        weight = labor = Decimal("0")
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each item row needs id=per/pack/lb")
            per, lb = _num(fields[0], "per"), _num(fields[2], "lb")
            pack = int(_num(fields[1], "pack"))
            if pack <= 0:
                raise BriefError("item pack must be positive")
            count = int((att * (100 + buf) / 100 * per / pack).to_integral_value(rounding=ROUND_CEILING))
            qty = count * pack
            units.append(str(qty))
            boxes.append(str(count))
            weight += Decimal(qty) * lb
            labor += Decimal(count) * labor_rate
        return ["items: " + str(len(records)), "units: " + " ".join(units),
                "boxes: " + " ".join(boxes), "lb: " + _two(weight),
                "labor_min: " + _two(labor)]

    if task == "gov-trv-event-waste-diversion-log":
        goal = _num(p["pct"], "pct")
        landfill = diverted = Decimal("0")
        for rid, fields in records:
            if len(fields) != 4:
                raise BriefError("each ticket row needs id=landfill/recycle/compost/donation")
            landfill += _num(fields[0], "landfill")
            diverted += _num(fields[1], "recycle") + _num(fields[2], "compost") + _num(fields[3], "donation")
        total = landfill + diverted
        if total <= 0:
            raise BriefError("waste tickets must add up to a positive weight")
        pct = (diverted / total * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return ["landfill: " + _text(landfill), "diverted: " + _text(diverted),
                "total: " + _text(total), "pct: " + _two(pct),
                "verdict: " + ("PASS" if pct >= goal else "FAIL")]

    if task == "gov-trv-eventbrite-tier-payout":
        svc, pay = _num(p["svc"], "svc"), _num(p["pay"], "pay")
        fix = _num(p["fix"], "fix") * 100
        over = []
        gross = Decimal("0")
        sold_total = 0
        for rid, fields in records:
            if len(fields) != 5:
                raise BriefError("each tier row needs id=cap/sold/comp/held/price")
            cap, sold = int(_num(fields[0], "cap")), int(_num(fields[1], "sold"))
            comp, held = int(_num(fields[2], "comp")), int(_num(fields[3], "held"))
            if sold + comp + held > cap:
                over.append(rid)
            gross += Decimal(sold) * _num(fields[4], "price") * 100
            sold_total += sold
        gross = gross.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        fee = ((gross * svc / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
               + (gross * pay / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
               + fix * sold_total)
        return ["tiers: " + str(len(records)), "over: " + (" ".join(over) if over else "none"),
                "gross_cents: " + _int(gross), "fee_cents: " + _int(fee),
                "net_cents: " + _int(gross - fee),
                "verdict: " + ("OVER" if over else "PASS")]

    if task == "gov-trv-exhibitor-badge-lead-quota":
        free = int(_num(p["free"], "free"))
        per = int(_num(p["per"], "per"))
        extra_price = _num(p["extra"], "extra")
        dev_limit = int(_num(p["dev"], "dev"))
        if per <= 0:
            raise BriefError("booth per must be positive")
        frees, extras, devices = [], [], []
        charge = Decimal("0")
        short = []
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each exhibitor row needs id=sqft/staff/devices")
            sqft, staff = int(_num(fields[0], "sqft")), int(_num(fields[1], "staff"))
            asked = int(_num(fields[2], "devices"))
            grant = (sqft // per) * free
            paid = max(0, staff - grant)
            frees.append(str(grant))
            extras.append(str(paid))
            charge += paid * extra_price
            devices.append(str(min(asked, dev_limit)))
            if asked > dev_limit:
                short.append(rid)
        return ["booths: " + str(len(records)), "free: " + " ".join(frees),
                "extra: " + " ".join(extras), "charge: " + _text(charge),
                "devices: " + " ".join(devices),
                "short: " + (" ".join(short) if short else "none"),
                "verdict: " + ("SHORT" if short else "PASS")]

    raise BriefError("the brief task is not supported")


def _label(row):
    return row.partition(":")[0].strip().lower()


def _value(row):
    return row.partition(":")[2].strip()


def _by_label(rows):
    return {_label(row): _value(row) for row in rows}


def expected_rows(brief):
    return ["entity: " + brief.entity, "date: " + brief.date] + solve(brief)


# ----------------------------------------------------------------- runtime
def _parse_candidate(text):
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
        raise BriefError("lines must hold between two and %d rows" % MAX_LINES)
    if any(not row.strip() for row in lines):
        raise BriefError("lines must not hold an empty row")
    if PLACEHOLDER_RE.search("\n".join(lines)):
        raise BriefError("never keep an angle-bracket placeholder")
    proof = data.get("proof")
    if proof is not None and not isinstance(proof, str):
        raise BriefError("proof must be a string")
    return task_id, lines, proof


def _normal(row):
    text = row.strip()
    for mark in BULLETS:
        if text.startswith(mark):
            text = text[len(mark):].strip()
    low = text.lower()
    if low.startswith("entity:"):
        text = text[len("entity:"):].strip()
    elif low.startswith("task:"):
        text = text[len("task:"):].strip()
    return text


def _copy_fixes(brief, task_id, lines):
    if task_id != brief.task:
        return ["FIX: task_id must be the id whose line three and line four keys match."]
    want = [_normal(row) for row in brief.lines]
    got = [_normal(row) for row in lines]
    if len(got) == len(want) - 1 and got == want[1:]:
        return []
    if len(got) != len(want):
        return ["FIX: lines must copy every brief line, in order."]
    for index, (want_row, got_row) in enumerate(zip(want, got)):
        if got_row != want_row:
            return ["FIX: lines[%d] must copy the brief line verbatim." % index]
    joined = "\n".join(lines)
    tokens = [brief.entity, brief.date]
    for rid, fields in brief.records:
        tokens.append(rid)
        tokens.extend(fields)
    tokens.extend(brief.params.values())
    for token in tokens:
        if token and token not in joined:
            return ["FIX: lines must keep every copied id and value exactly as printed."]
    return []


def _rendered_fixes(brief, task_id, lines, proof):
    if task_id != brief.task:
        return ["FIX: task_id must be the id whose line three and line four keys match."]
    if proof != digest(task_id, lines):
        return ["FIX: proof must be the digest of these lines and this task_id."]
    try:
        want = expected_rows(brief)
    except BriefError as exc:
        return ["FIX: the brief cannot be solved: %s." % exc]
    if len(lines) != len(want):
        return ["FIX: lines must hold the rows this brief needs, in order."]
    fixes = []
    for index, (want_row, got_row) in enumerate(zip(want, lines)):
        if got_row == want_row:
            continue
        if _label(got_row) != _label(want_row):
            fixes.append("FIX: lines[%d] must be the %s row." % (index, _label(want_row)))
        else:
            fixes.append("FIX: lines[%d] has the wrong value for %s." % (index, _label(want_row)))
    return fixes


def check_runtime(input_text, output):
    try:
        brief = parse_brief(input_text)
    except BriefError as exc:
        return ["FIX: the brief cannot be read: %s." % exc]
    try:
        task_id, lines, proof = _parse_candidate(output)
    except BriefError as exc:
        return ["FIX: %s." % exc]
    if proof is None:
        return _copy_fixes(brief, task_id, lines)
    return _rendered_fixes(brief, task_id, lines, proof)


# ----------------------------------------------------------------- grade
def _fail(message):
    return ["FAIL: " + message]


def _exact(got, want, fields):
    issues = []
    for name in fields:
        if name not in got:
            issues.append("FAIL: the %s row is missing." % name)
        elif got[name] != want[name]:
            issues.append("FAIL: the %s row has the wrong value." % name)
    return issues


def _dec(rows, name):
    raw = rows.get(name)
    if raw is None:
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _grade_room(got, want, brief):
    issues = _exact(got, want, ("sessions", "gaps", "need", "fail", "verdict"))
    if issues:
        return issues
    sessions = int(_dec(got, "sessions") or 0)
    if len(got["gaps"].split()) != sessions - 1 or len(got["need"].split()) != sessions - 1:
        return _fail("gaps and need must hold one value per consecutive pair.")
    if (got["verdict"] == "FAIL") != (got["fail"] != "none"):
        return _fail("verdict must follow the fail row.")
    return []


def _grade_shuttle(got, want, brief):
    issues = _exact(got, want, ("buses", "cap", "over", "verdict"))
    if issues:
        return issues
    cycle = _num(brief.params["cycle"], "cycle")
    seats = _num(brief.params["seats"], "seats")
    buses = _dec(got, "buses")
    if buses is None or buses * seats * 60 / cycle < _dec(got, "cap"):
        return _fail("cap must not exceed the fleet capacity per hour.")
    if (got["verdict"] == "FAIL") != (got["over"] != "none"):
        return _fail("verdict must follow the over row.")
    return []


def _grade_air(got, want, brief):
    issues = _exact(got, want, ("trips", "adv_fail", "cabin_fail", "fare_fail", "fail", "verdict"))
    if issues:
        return issues
    trips = int(_dec(got, "trips") or 0)
    if max(int(_dec(got, name) or 0) for name in ("adv_fail", "cabin_fail", "fare_fail")) > trips:
        return _fail("no failure count may exceed the trip count.")
    if (got["verdict"] == "FAIL") != (got["fail"] != "none"):
        return _fail("verdict must follow the fail row.")
    return []


def _grade_reloc(got, want, brief):
    issues = _exact(got, want, ("units", "rent_cents", "fee_cents", "cap_cents", "over", "verdict"))
    if issues:
        return issues
    if (got["verdict"] == "OVER") != (got["over"] != "none"):
        return _fail("verdict must follow the over row.")
    return []


def _grade_rfp(got, want, brief):
    issues = _exact(got, want, ("quotes", "viol", "max", "verdict"))
    if issues:
        return issues
    if (got["verdict"] == "FAIL") != (got["viol"] != "none"):
        return _fail("verdict must follow the violation row.")
    return []


def _grade_cruise(got, want, brief):
    issues = _exact(got, want, ("tours", "latest_t", "latest_d", "late", "verdict"))
    if issues:
        return issues
    if _clock(got["latest_t"]) >= _clock(got["latest_d"]):
        return _fail("the tender cutoff must fall before the dock cutoff.")
    if (got["verdict"] == "LATE") != (got["late"] != "none"):
        return _fail("verdict must follow the late row.")
    return []


def _grade_obc(got, want, brief):
    issues = _exact(got, want, ("cabins", "fare_cents", "fee_cents", "obc_cents", "net_cents"))
    if issues:
        return issues
    if _dec(got, "fare_cents") + _dec(got, "fee_cents") - _dec(got, "obc_cents") != _dec(got, "net_cents"):
        return _fail("net_cents must equal fares plus fees minus on-board credit.")
    return []


def _grade_delivery(got, want, brief):
    issues = _exact(got, want, ("orders", "gross", "comm", "promo", "payout"))
    if issues:
        return issues
    tablet = _num(brief.params["tablet"], "tablet")
    if _dec(got, "gross") - _dec(got, "comm") - _dec(got, "promo") - tablet != _dec(got, "payout"):
        return _fail("payout must equal gross minus commission, promo share and tablet fee.")
    return []


def _grade_dmc(got, want, brief):
    issues = _exact(got, want, ("quotes", "cost_cents", "cont_cents", "price_cents", "gp_cents",
                                "margin", "verdict"))
    if issues:
        return issues
    cost, price, gp = _dec(got, "cost_cents"), _dec(got, "price_cents"), _dec(got, "gp_cents")
    if price - cost != gp:
        return _fail("gp_cents must equal price minus cost.")
    if (gp / price * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) != _dec(got, "margin"):
        return _fail("margin must equal gross profit over price.")
    target = _num(brief.params["target"], "target")
    if (got["verdict"] == "PASS") != (_dec(got, "margin") >= target):
        return _fail("verdict must follow the margin target.")
    return []


def _grade_dot(got, want, brief):
    issues = _exact(got, want, ("claims", "tier2", "tier4", "zero", "payout_cents", "verdict"))
    if issues:
        return issues
    zeroes = 0 if got["zero"] == "none" else len(got["zero"].split())
    if int(_dec(got, "tier2") or 0) + int(_dec(got, "tier4") or 0) + zeroes > int(_dec(got, "claims") or 0):
        return _fail("the tier and zero counts cannot exceed the claim count.")
    if _dec(got, "payout_cents") < 0:
        return _fail("the payout cannot be negative.")
    return []


def _grade_duty(got, want, brief):
    issues = _exact(got, want, ("pnrs", "active", "cities", "blank", "verdict"))
    if issues:
        return issues
    if int(_dec(got, "active") or 0) > int(_dec(got, "pnrs") or 0):
        return _fail("active cannot exceed the pnr count.")
    if (got["verdict"] == "FAIL") != (got["blank"] != "none"):
        return _fail("verdict must follow the blank row.")
    return []


def _grade_eticket(got, want, brief):
    issues = _exact(got, want, ("tix", "check_ok", "tie_ok", "bad", "verdict"))
    if issues:
        return issues
    tix = int(_dec(got, "tix") or 0)
    if int(_dec(got, "check_ok") or 0) > tix or int(_dec(got, "tie_ok") or 0) > tix:
        return _fail("the pass counts cannot exceed the ticket count.")
    if (got["verdict"] == "FAIL") != (got["bad"] != "none"):
        return _fail("verdict must follow the bad row.")
    return []


def _grade_eu(got, want, brief):
    issues = _exact(got, want, ("flights", "eur", "zero", "verdict"))
    if issues:
        return issues
    if (got["verdict"] == "PAY") != (_dec(got, "eur") > 0):
        return _fail("verdict must follow the compensation total.")
    return []


def _grade_bar(got, want, brief):
    issues = _exact(got, want, ("ml", "pours", "host", "pkg", "cork", "bill"))
    if issues:
        return issues
    if min(_dec(got, "host"), _dec(got, "pkg")) + _dec(got, "cork") != _dec(got, "bill"):
        return _fail("bill must equal the lower of host bar and package plus corkage.")
    return []


def _grade_photo(got, want, brief):
    issues = _exact(got, want, ("shots", "missing", "late", "verdict"))
    if issues:
        return issues
    if (got["verdict"] == "FAIL") != (got["missing"] != "none" or got["late"] != "none"):
        return _fail("verdict must follow the missing and late rows.")
    return []


def _grade_guard(got, want, brief):
    issues = _exact(got, want, ("hours", "need", "short", "verdict"))
    if issues:
        return issues
    if len(got["need"].split()) != int(_dec(got, "hours") or 0):
        return _fail("need must hold one value per event hour.")
    if (got["verdict"] == "FAIL") != (got["short"] != "none"):
        return _fail("verdict must follow the short row.")
    return []


def _grade_swag(got, want, brief):
    issues = _exact(got, want, ("items", "units", "boxes", "lb", "labor_min"))
    if issues:
        return issues
    units = [int(item) for item in got["units"].split()]
    boxes = [int(item) for item in got["boxes"].split()]
    if len(units) != len(boxes) or any(qty <= 0 or qty % box for qty, box in zip(units, boxes)):
        return _fail("every unit count must be a positive multiple of its carton pack.")
    return []


def _grade_waste(got, want, brief):
    issues = _exact(got, want, ("landfill", "diverted", "total", "pct", "verdict"))
    if issues:
        return issues
    if _dec(got, "landfill") + _dec(got, "diverted") != _dec(got, "total"):
        return _fail("total must equal landfill plus diverted pounds.")
    if abs(_dec(got, "diverted") / _dec(got, "total") * 100 - _dec(got, "pct")) > Decimal("0.01"):
        return _fail("pct must equal diverted over total.")
    return []


def _grade_tiers(got, want, brief):
    issues = _exact(got, want, ("tiers", "over", "gross_cents", "fee_cents", "net_cents", "verdict"))
    if issues:
        return issues
    if _dec(got, "gross_cents") - _dec(got, "fee_cents") != _dec(got, "net_cents"):
        return _fail("net_cents must equal gross minus fees.")
    if (got["verdict"] == "OVER") != (got["over"] != "none"):
        return _fail("verdict must follow the over row.")
    return []


def _grade_booth(got, want, brief):
    issues = _exact(got, want, ("booths", "free", "extra", "charge", "devices", "short", "verdict"))
    if issues:
        return issues
    extra = [int(item) for item in got["extra"].split()]
    price = _num(brief.params["extra"], "extra")
    if sum(extra) * price != _dec(got, "charge"):
        return _fail("charge must equal the paid extra badges times the badge price.")
    if (got["verdict"] == "SHORT") != (got["short"] != "none"):
        return _fail("verdict must follow the short row.")
    return []


GRADERS = {
    "gov-trv-conf-room-turn-av-buffer": _grade_room,
    "gov-trv-convention-shuttle-headway": _grade_shuttle,
    "gov-trv-corp-air-policy-gate": _grade_air,
    "gov-trv-corp-reloc-housing-cap": _grade_reloc,
    "gov-trv-corp-rfp-lra-rate-parity": _grade_rfp,
    "gov-trv-cruise-excursion-allaboard": _grade_cruise,
    "gov-trv-cruise-group-cabin-obc": _grade_obc,
    "gov-trv-delivery-app-payout-tie": _grade_delivery,
    "gov-trv-dmc-program-margin-budget": _grade_dmc,
    "gov-trv-dot-idb-tarmac-comp": _grade_dot,
    "gov-trv-duty-of-care-manifest": _grade_duty,
    "gov-trv-eticket-yq-tax-tieout": _grade_eticket,
    "gov-trv-eu261-uk261-delay-comp": _grade_eu,
    "gov-trv-event-bar-consumption-tie": _grade_bar,
    "gov-trv-event-photo-shotlist-sla": _grade_photo,
    "gov-trv-event-security-guard-ratio": _grade_guard,
    "gov-trv-event-swag-bom-pallet": _grade_swag,
    "gov-trv-event-waste-diversion-log": _grade_waste,
    "gov-trv-eventbrite-tier-payout": _grade_tiers,
    "gov-trv-exhibitor-badge-lead-quota": _grade_booth,
}


def check_grade(case, output):
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    try:
        brief = parse_brief(str(case.get("input", "")))
        want = expected_rows(brief)
        task_id, lines, _ = _parse_candidate(output)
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


def main():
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
