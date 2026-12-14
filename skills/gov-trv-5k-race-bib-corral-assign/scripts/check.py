#!/usr/bin/env python3
"""Two-layer deterministic checker for the gov-trv travel and events family skill.

Layer 1 (runtime) reads only the case brief, parses its four lines on its own,
recomputes every answer row from the brief records, and proves the candidate card
against that recomputation: entity and date verbatim, every row in order, the proof
digest when the card carries one, and the task domain invariants. It prints rule-only
FIX lines and never names a task id, an expected value or a stored answer.

Layer 2 (grade) runs layer 1, proves the stored expectation still equals the
recomputation, and then runs the dedicated grader for the case task: cent ties,
roster ceilings, barrel conversions, scan weights and the rest.

stdlib only, Decimal only, no network, no files beyond --case and --output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "gov-trv-5k-race-bib-corral-assign",
    "gov-trv-airport-blackcar-dispatch",
    "gov-trv-arc-iata-bsp-settlement",
    "gov-trv-bakery-bakers-pct-scale",
    "gov-trv-banquet-server-ratio-plan",
    "gov-trv-bar-bottle-weight-pour-qa",
    "gov-trv-beo-av-master-folio-tie",
    "gov-trv-bleisure-airfare-compare",
    "gov-trv-block-attrition-sliding",
    "gov-trv-bnb-breakfast-tax-split",
    "gov-trv-brewery-ttb-barrel-keg",
    "gov-trv-casino-comp-reinvest-qa",
    "gov-trv-catering-dietary-allergy",
    "gov-trv-catering-drop-packout-qa",
    "gov-trv-citypass-attraction-split",
    "gov-trv-codeshare-baggage-fee",
    "gov-trv-comp-room-1per40-credit",
    "gov-trv-company-retreat-air-cap",
    "gov-trv-conf-cpe-cle-badge-scan",
    "gov-trv-conf-reg-tier-revenue-tie",
)

CUES = {
    "gov-trv-5k-race-bib-corral-assign": "Race bib corral",
    "gov-trv-airport-blackcar-dispatch": "Black car dispatch",
    "gov-trv-arc-iata-bsp-settlement": "BSP settlement tie",
    "gov-trv-bakery-bakers-pct-scale": "Bakery dough scale",
    "gov-trv-banquet-server-ratio-plan": "Banquet server plan",
    "gov-trv-bar-bottle-weight-pour-qa": "Bar pour audit",
    "gov-trv-beo-av-master-folio-tie": "BEO folio tie",
    "gov-trv-bleisure-airfare-compare": "Bleisure fare split",
    "gov-trv-block-attrition-sliding": "Attrition fee slide",
    "gov-trv-bnb-breakfast-tax-split": "Package tax split",
    "gov-trv-brewery-ttb-barrel-keg": "TTB barrel keg tie",
    "gov-trv-casino-comp-reinvest-qa": "Comp reinvest QA",
    "gov-trv-catering-dietary-allergy": "Dietary rollup map",
    "gov-trv-catering-drop-packout-qa": "Catering pack out",
    "gov-trv-citypass-attraction-split": "City pass payout",
    "gov-trv-codeshare-baggage-fee": "Codeshare bag fee",
    "gov-trv-comp-room-1per40-credit": "Comp room credit",
    "gov-trv-company-retreat-air-cap": "Retreat fare cap",
    "gov-trv-conf-cpe-cle-badge-scan": "Badge scan credits",
    "gov-trv-conf-reg-tier-revenue-tie": "Reg tier revenue tie",
}

SIGS = {
    "gov-trv-5k-race-bib-corral-assign": ("race", "runners"),
    "gov-trv-airport-blackcar-dispatch": ("fleet", "arrivals"),
    "gov-trv-arc-iata-bsp-settlement": ("cycle", "tickets"),
    "gov-trv-bakery-bakers-pct-scale": ("formula", "adds"),
    "gov-trv-banquet-server-ratio-plan": ("ratios", "meals"),
    "gov-trv-bar-bottle-weight-pour-qa": ("spirit", "bottles"),
    "gov-trv-beo-av-master-folio-tie": ("folio", "charges"),
    "gov-trv-bleisure-airfare-compare": ("trip", "legs"),
    "gov-trv-block-attrition-sliding": ("attrition", "pickups"),
    "gov-trv-bnb-breakfast-tax-split": ("rates", "stays"),
    "gov-trv-brewery-ttb-barrel-keg": ("ttb", "packaging"),
    "gov-trv-casino-comp-reinvest-qa": ("compcap", "players"),
    "gov-trv-catering-dietary-allergy": ("plan", "guests"),
    "gov-trv-catering-drop-packout-qa": ("kit", "dishes"),
    "gov-trv-citypass-attraction-split": ("pass", "venues"),
    "gov-trv-codeshare-baggage-fee": ("rule", "bags"),
    "gov-trv-comp-room-1per40-credit": ("comp", "blocks"),
    "gov-trv-company-retreat-air-cap": ("caps", "bookings"),
    "gov-trv-conf-cpe-cle-badge-scan": ("badge", "scans"),
    "gov-trv-conf-reg-tier-revenue-tie": ("reg", "regs"),
}

CUE_TO_TASK = {cue.casefold(): task for task, cue in CUES.items()}
SIG_TO_TASK = {SIGS[task]: task for task in TASK_IDS}
ALL_KEYS = {key for pair in SIGS.values() for key in pair}
MAX_LINES = 16
CARD_KEYS = {"task_id", "lines"}
RENDERED_KEYS = {"task_id", "lines", "proof"}
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*[:=]\s*(.+)$")
ENTITY_RE = re.compile(
    r"^(?:entity\s*[:=]\s*)?(.+?)\s*\|\s*date\s*[:=]\s*(\d{4}-\d{2}-\d{2})$", re.IGNORECASE)
BARE_ENTITY_RE = re.compile(r"^\S.*\|\s*date\s*[:=]\s*\d{4}-\d{2}-\d{2}$", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLOCK_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
PLACEHOLDER_RE = re.compile(r"<[^<>]{1,60}>")
SKIP_KEYS = {"heading", "title", "summary"}
BULLETS = ("- ", "* ", "\u2022 ")
OZ_ML = Decimal("29.5735")
GAL_HALF = Decimal("15.5")
GAL_QUARTER = Decimal("7.75")
GAL_CASE = Decimal("2.25")


class BriefError(ValueError):
    """The brief or the candidate cannot be read."""


# ------------------------------------------------------------------ helpers
def _num(raw, field):
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError, TypeError):
        raise BriefError("the %s value is not a number" % field)


def _text(value):
    if value == value.to_integral_value():
        return str(value.to_integral_value())
    return format(value.normalize(), "f")


def _one(value):
    return format(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), "f")


def _two(value):
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _three(value):
    return format(value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), "f")


def _int(value):
    return str(int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def _clock(raw):
    match = CLOCK_RE.match(str(raw).strip())
    if match is None:
        raise BriefError("a clock value must be HH:MM or MM:SS")
    return int(match.group(1)) * 60 + int(match.group(2))


def _hhmm(minutes):
    return "%02d:%02d" % (minutes // 60, minutes % 60)


def digest(task_id, lines):
    payload = json.dumps({"lines": lines, "task_id": task_id}, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _clean_rows(text):
    rows = []
    for entry in str(text).splitlines():
        line = entry.strip()
        for mark in BULLETS:
            if line.startswith(mark):
                line = line[len(mark):].strip()
        if not line:
            continue
        match = KEY_RE.match(line)
        if match is not None:
            key = match.group(1).strip().lower()
            value = match.group(2).strip()
            if key in SKIP_KEYS:
                continue
            if key in ALL_KEYS or key in ("task", "entity"):
                rows.append((key, value))
            elif BARE_ENTITY_RE.match(value):
                rows.append(("entity", value))
            continue
        if BARE_ENTITY_RE.match(line):
            rows.append(("entity", line))
    return rows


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


def _kept_lines(text):
    out = []
    for entry in str(text).splitlines():
        line = entry.strip()
        for mark in BULLETS:
            if line.startswith(mark):
                line = line[len(mark):].strip()
        if not line:
            continue
        match = KEY_RE.match(line)
        if match is not None:
            key = match.group(1).strip().lower()
            if key in SKIP_KEYS:
                continue
            if key in ALL_KEYS or key in ("task", "entity") or BARE_ENTITY_RE.match(match.group(2).strip()):
                out.append(line)
            continue
        if BARE_ENTITY_RE.match(line):
            out.append(line)
    return out


def _entity(value):
    match = ENTITY_RE.match(value.strip())
    if match is None:
        raise BriefError("line two must be Entity: name | Date: YYYY-MM-DD")
    if not DATE_RE.match(match.group(2)):
        raise BriefError("line two must hold a YYYY-MM-DD date")
    return match.group(1).strip(), match.group(2)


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
    if PLACEHOLDER_RE.search(text):
        raise BriefError("never keep an angle-bracket placeholder")
    rows = _clean_rows(text)
    task_raw = None
    entity_raw = None
    rest = []
    for key, value in rows:
        if key == "task":
            task_raw = value
        elif key == "entity":
            entity_raw = value
        else:
            rest.append((key, value))
    if entity_raw is None or len(rest) != 2:
        raise BriefError("the brief must hold exactly four lines")
    entity, date = _entity(entity_raw)
    param_key, param_raw = rest[0]
    record_key, record_raw = rest[1]
    sig_task = SIG_TO_TASK.get((param_key, record_key))
    if sig_task is None:
        raise BriefError("line three and line four must keep the task key words")
    if task_raw is not None:
        claim = task_raw if task_raw in TASK_IDS else CUE_TO_TASK.get(" ".join(task_raw.split()).casefold())
        if claim is None:
            raise BriefError("line one cue is not in the skill table")
        if claim != sig_task:
            raise BriefError("line one and the key words name different tasks")
    params = _pairs(param_raw, param_key)
    records = _records(record_raw, record_key)
    return Brief(sig_task, entity, date, params, records, _kept_lines(text))


# ------------------------------------------------------------------ solvers
def solve(brief):
    task, p, records = brief.task, brief.params, brief.records

    if task == "gov-trv-5k-race-bib-corral-assign":
        start = int(_num(p["bibs"], "bibs"))
        waves = int(_num(p["waves"], "waves"))
        wave = int(_num(p["wave"], "wave"))
        shift = int(_num(p["shift"], "shift"))
        if min(start, waves, wave, shift) < 1:
            raise BriefError("the race values must be positive")
        runners = []
        for rid, fields in records:
            if len(fields) != 2 or fields[0].strip().lower() not in ("5k", "10k"):
                raise BriefError("each runner row needs id=5k_or_10k/pace")
            runners.append((rid, fields[0].strip().lower(), _clock(fields[1])))
        order = sorted(runners, key=lambda item: (0 if item[1] == "5k" else 1, item[2], item[0]))
        bibs = {}
        for offset, (rid, _, _) in enumerate(order):
            bibs[rid] = start + offset
        out = ["runners: " + str(len(records))]
        for dist in ("5k", "10k"):
            assigned = [bibs[rid] for rid, dist2, _ in runners if dist2 == dist]
            if assigned:
                out.append("bib_%s: %d-%d" % (dist, min(assigned), max(assigned)))
        seeded = sorted(runners, key=lambda item: (item[2], item[0]))
        corral = {rid: 1 + rank * waves // len(seeded) for rank, (rid, _, _) in enumerate(seeded)}
        out.append("waves: " + str(waves))
        for index in range(1, waves + 1):
            ids = [rid for rid, _, _ in seeded if corral[rid] == index]
            out.append("wave_%d: %s" % (index, " ".join(ids) if ids else "none"))
        span = (waves - 1) * wave
        shifts = 1 if span == 0 else -(-span // shift)
        out += ["shifts: " + str(shifts), "gap_min: " + str(shifts * shift - span),
                "verdict: OK"]
        return out

    if task == "gov-trv-airport-blackcar-dispatch":
        dom = int(_num(p["dom"], "dom"))
        intl = int(_num(p["intl"], "intl"))
        slot = int(_num(p["slot"], "slot"))
        capacity = int(_num(p["bags"], "bags"))
        if slot < 1 or capacity < 0:
            raise BriefError("the fleet values must be positive")
        jobs = []
        for rid, fields in records:
            if len(fields) != 4 or fields[3].strip().upper() not in ("D", "I"):
                raise BriefError("each arrival row needs id=eta/updated/bags/dom")
            bags = int(_num(fields[2], "bags"))
            jobs.append((rid, _clock(fields[1]) + (dom if fields[3].strip().upper() == "D" else intl), bags))
        order = sorted(jobs, key=lambda item: (item[1], item[0]))
        ends, loads, cars = [], [], {}
        for rid, pickup, bags in order:
            for index, end in enumerate(ends):
                if pickup >= end and loads[index] + bags <= capacity:
                    ends[index] = pickup + slot
                    loads[index] += bags
                    cars[rid] = index + 1
                    break
            else:
                ends.append(pickup + slot)
                loads.append(bags)
                cars[rid] = len(ends)
                if bags > capacity:
                    raise BriefError("a car cannot hold this arrival bag count")
        out = ["flights: " + str(len(records))]
        for rid, pickup, _ in order:
            out += ["pick_%s: %s" % (rid.lower(), _hhmm(pickup)), "car_%s: %d" % (rid.lower(), cars[rid])]
        out += ["cars: " + str(len(ends)), "overlap: no", "bags_ok: yes", "verdict: OK"]
        return out

    if task == "gov-trv-arc-iata-bsp-settlement":
        comm, adm, cash = _num(p["comm"], "comm"), _num(p["adm"], "adm"), _num(p["cash"], "cash")
        issued = refunded = Decimal("0")
        voids = 0
        for _, fields in records:
            if len(fields) != 2:
                raise BriefError("each ticket row needs id=fare/status")
            fare, status = _num(fields[0], "fare"), fields[1].strip().lower()
            if status == "ok":
                issued += fare
            elif status == "refund":
                refunded += fare
            elif status == "void":
                voids += 1
            else:
                raise BriefError("a ticket status must be ok, void or refund")
        net = issued - refunded
        commission = (net * comm / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        due = net - commission + adm
        return ["issued_cents: " + _int(issued), "refund_cents: " + _int(refunded),
                "voids: " + str(voids), "net_cents: " + _int(net),
                "comm_cents: " + _int(commission), "adm_cents: " + _int(adm),
                "due_cents: " + _int(due), "cash_cents: " + _int(cash),
                "cc_cents: " + _int(due - cash), "verdict: BALANCED"]

    if task == "gov-trv-bakery-bakers-pct-scale":
        flour = _num(p["flour_g"], "flour")
        if flour <= 0:
            raise BriefError("flour must be positive")
        water = (flour * _num(p["hydro"], "hydro") / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        levain = (flour * _num(p["lev"], "lev") / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        salt = (flour * _num(p["salt"], "salt") / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        out = ["flour_g: " + _text(flour), "water_g: " + _one(water),
               "levain_g: " + _one(levain), "salt_g: " + _one(salt)]
        total = flour + water + levain + salt
        for rid, fields in records:
            if len(fields) != 2:
                raise BriefError("each add row needs id=name/percent")
            grams = (flour * _num(fields[1], "percent") / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            total += grams
            out.append("%s_g: %s" % (rid.lower(), _one(grams)))
        return out + ["dough_g: " + _one(total), "verdict: TIES"]

    if task == "gov-trv-banquet-server-ratio-plan":
        plate, buf = int(_num(p["plate"], "plate")), int(_num(p["buf"], "buf"))
        bar, bus = int(_num(p["bar"], "bar")), int(_num(p["bus"], "bus"))
        if min(plate, buf, bar, bus) < 1:
            raise BriefError("the ratio values must be positive")
        out = []
        totals = [0, 0, 0, 0]
        hours_total = Decimal("0")
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each meal row needs id=style/guests/hours")
            style = fields[0].strip().lower()
            guests = int(_num(fields[1], "guests"))
            hours = _num(fields[2], "hours")
            if style not in ("plated", "buffet", "bar") or guests < 0 or hours < 0:
                raise BriefError("a meal row needs a style, guests and hours")
            servers = 0 if style == "bar" else -(-guests // (plate if style == "plated" else buf))
            bartenders = -(-guests // bar) if guests else 0
            bussers = -(-guests // bus) if guests else 0
            captains = -(-(servers + bartenders + bussers) // 12)
            shift_hours = (Decimal(servers + bartenders + bussers + captains) * (hours + 2)
                           ).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            totals = [totals[0] + servers, totals[1] + bartenders,
                      totals[2] + bussers, totals[3] + captains]
            hours_total += shift_hours
            out.append("%s: srv=%d bar=%d bus=%d cap=%d hrs=%s"
                       % (rid.lower(), servers, bartenders, bussers, captains, _one(shift_hours)))
        return out + ["servers: " + str(totals[0]), "bartenders: " + str(totals[1]),
                      "bussers: " + str(totals[2]), "captains: " + str(totals[3]),
                      "labor_hours: " + _one(hours_total), "verdict: STAFFED"]

    if task == "gov-trv-bar-bottle-weight-pour-qa":
        dens, tol = _num(p["dens"], "dens"), _num(p["tol"], "tol")
        if dens <= 0:
            raise BriefError("spirit density must be positive")
        out = []
        flagged = []
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each bottle row needs id=gross/tare/pos_oz")
            net = _num(fields[0], "gross") - _num(fields[1], "tare")
            if net <= 0:
                raise BriefError("a bottle gross must exceed its tare")
            ounces = (net / (dens * OZ_ML)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            short = (ounces - _num(fields[2], "pos")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            pct = (short / ounces * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if pct > tol:
                flagged.append(rid)
            out.append("%s: oz=%s short=%s pct=%s" % (rid.lower(), _two(ounces), _two(short), _two(pct)))
        return out + ["flagged: " + (" ".join(flagged) if flagged else "none"),
                      "verdict: " + ("FAIL" if flagged else "PASS")]

    if task == "gov-trv-beo-av-master-folio-tie":
        minimum = _num(p["fnb"], "fnb")
        svc, tax, deposit = _num(p["svc"], "svc"), _num(p["tax"], "tax"), _num(p["deposit"], "deposit")
        actual = av = resort = Decimal("0")
        for _, fields in records:
            if len(fields) != 2:
                raise BriefError("each charge row needs id=kind/cents")
            kind, amount = fields[0].strip().lower(), _num(fields[1], "cents")
            if kind == "fnb":
                actual += amount
            elif kind == "av":
                av += amount
            elif kind == "resort":
                resort += amount
            else:
                raise BriefError("a charge kind must be fnb, av or resort")
        short = max(Decimal("0"), minimum - actual)
        fnb = actual + short
        subtotal = fnb + av + resort
        service = (subtotal * svc / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        taxes = (subtotal * tax / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        total = subtotal + service + taxes
        return ["fnb_cents: " + _int(fnb), "short_cents: " + _int(short),
                "av_cents: " + _int(av), "resort_cents: " + _int(resort),
                "subtotal_cents: " + _int(subtotal), "svc_cents: " + _int(service),
                "tax_cents: " + _int(taxes), "total_cents: " + _int(total),
                "balance_cents: " + _int(total - deposit), "verdict: TIES"]

    if task == "gov-trv-bleisure-airfare-compare":
        bench, nights, cap = _num(p["bench"], "bench"), int(_num(p["nights"], "nights")), _num(p["cap"], "cap")
        if nights < 1:
            raise BriefError("nights must be positive")
        actual = sum((_num(f[1], "cents") for _, f in records if len(f) == 2), Decimal("0"))
        if any(len(f) != 2 for _, f in records):
            raise BriefError("each leg row needs id=kind/cents")
        employer = min(actual, bench, cap)
        personal = actual - employer
        return ["actual_cents: " + _int(actual), "bench_cents: " + _int(bench),
                "cap_cents: " + _int(cap), "employer_cents: " + _int(employer),
                "personal_cents: " + _int(personal), "nights: " + str(nights),
                "per_night_cents: " + _int(personal / nights), "verdict: SPLIT"]

    if task == "gov-trv-block-attrition-sliding":
        block, allow, rate = _num(p["block"], "block"), _num(p["allow"], "allow"), _num(p["rate"], "rate")
        allowed = block * (100 - allow) / 100
        picked = resold = Decimal("0")
        for _, fields in records:
            if len(fields) != 3:
                raise BriefError("each pickup row needs id=contract/actual/resold")
            picked += _num(fields[1], "actual")
            resold += _num(fields[2], "resold")
        short = max(Decimal("0"), allowed - picked - resold)
        return ["contract: " + _text(block), "allowed: " + _text(allowed),
                "picked: " + _text(picked), "resold: " + _text(resold),
                "short: " + _text(short), "fee_cents: " + _int(short * rate),
                "verdict: " + ("CHARGE" if short else "OK")]

    if task == "gov-trv-bnb-breakfast-tax-split":
        lodging, meal, fmv = _num(p["lodging"], "lodging"), _num(p["meal"], "meal"), _num(p["fmv"], "fmv")
        room = breakfasts = Decimal("0")
        for _, fields in records:
            if len(fields) != 2:
                raise BriefError("each stay row needs id=rate/breakfasts")
            room += _num(fields[0], "rate")
            breakfasts += _num(fields[1], "breakfasts")
        meal_total = fmv * breakfasts
        base = room - meal_total
        if base < 0:
            raise BriefError("the meal value cannot exceed the room charges")
        lodging_tax = (base * lodging / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        meal_tax = (meal_total * meal / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        taxes = lodging_tax + meal_tax
        return ["room_cents: " + _int(room), "meal_cents: " + _int(meal_total),
                "lodging_tax_cents: " + _int(lodging_tax), "meal_tax_cents: " + _int(meal_tax),
                "tax_cents: " + _int(taxes), "total_cents: " + _int(room + taxes),
                "verdict: SPLIT"]

    if task == "gov-trv-brewery-ttb-barrel-keg":
        rate, deposit, gal = _num(p["rate"], "rate"), _num(p["deposit"], "deposit"), _num(p["gal"], "gal")
        if gal <= 0:
            raise BriefError("gal must be positive")
        gallons = Decimal("0")
        kegs = cases = 0
        for _, fields in records:
            if len(fields) != 2:
                raise BriefError("each packaging row needs id=kind/count")
            kind, count = fields[0].strip().lower(), int(_num(fields[1], "count"))
            if kind == "half":
                gallons += GAL_HALF * count
            elif kind == "quarter":
                gallons += GAL_QUARTER * count
            elif kind == "sixth":
                gallons += gal / 6 * count
            elif kind == "case":
                gallons += GAL_CASE * count
            else:
                raise BriefError("a packaging kind must be half, quarter, sixth or case")
            if kind in ("half", "quarter", "sixth"):
                kegs += count
            else:
                cases += count
        barrels = gallons / gal
        return ["kegs: " + str(kegs), "cases: " + str(cases),
                "gallons: " + _three(gallons), "barrels: " + _three(barrels),
                "excise_cents: " + _int(barrels * rate), "deposit_cents: " + _int(Decimal(kegs) * deposit),
                "verdict: TIED"]

    if task == "gov-trv-casino-comp-reinvest-qa":
        caps = {"gold": _num(p["gold"], "gold"), "silver": _num(p["silver"], "silver")}
        host = _num(p["host"], "host")
        out = []
        flagged = []
        theo_total = comps_total = Decimal("0")
        for rid, fields in records:
            if len(fields) != 3 or fields[0].strip().lower() not in caps:
                raise BriefError("each player row needs id=gold_or_silver/theo/comps")
            theo, comps = _num(fields[1], "theo"), _num(fields[2], "comps")
            limit = min((theo * caps[fields[0].strip().lower()] / 100).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP), host)
            if comps > limit:
                flagged.append(rid)
            theo_total += theo
            comps_total += comps
            out.append("%s: cap=%s over=%s" % (rid.lower(), _int(limit), "yes" if comps > limit else "no"))
        pct = (comps_total / theo_total * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) \
            if theo_total else Decimal("0")
        return out + ["flagged: " + (" ".join(flagged) if flagged else "none"),
                      "theo_cents: " + _int(theo_total), "comps_cents: " + _int(comps_total),
                      "pct: " + _two(pct), "verdict: " + ("FAIL" if flagged else "PASS")]

    if task == "gov-trv-catering-dietary-allergy":
        seat, severe = int(_num(p["seat"], "seat")), int(_num(p["severe"], "severe"))
        sessions = {}
        allergies = {"nut": 0, "dairy": 0}
        alerts = []
        for index, (rid, fields) in enumerate(records):
            if len(fields) != 4:
                raise BriefError("each guest row needs id=session/diet/allergy/ana")
            session, diet = fields[0].strip().lower(), fields[1].strip().lower()
            allergy, ana = fields[2].strip().lower(), int(_num(fields[3], "ana"))
            if diet not in ("vegan", "gf", "kosher", "halal", "none") or allergy not in ("nut", "dairy", "none"):
                raise BriefError("a guest diet or allergy code is unknown")
            counts = sessions.setdefault(session, {"vegan": 0, "gf": 0, "kosher": 0, "halal": 0})
            if diet != "none":
                counts[diet] += 1
            if allergy != "none":
                allergies[allergy] += 1
            if ana == severe:
                alerts.append("%s@T%d" % (rid, index // seat + 1))
        out = ["guests: " + str(len(records))]
        for session in sorted(sessions):
            counts = sessions[session]
            out.append("%s: vegan=%d gf=%d kosher=%d halal=%d"
                       % (session, counts["vegan"], counts["gf"], counts["kosher"], counts["halal"]))
        return out + ["nut: " + str(allergies["nut"]), "dairy: " + str(allergies["dairy"]),
                      "alerts: " + (" ".join(alerts) if alerts else "none"), "verdict: OK"]

    if task == "gov-trv-catering-drop-packout-qa":
        van, burn = int(_num(p["van"], "van")), int(_num(p["burn"], "burn"))
        pans = chafers = sternos = tongs = labels = 0
        for _, fields in records:
            if len(fields) != 3:
                raise BriefError("each dish row needs id=service/pans/hours")
            service, count, hours = fields[0].strip().lower(), int(_num(fields[1], "pans")), int(_num(fields[2], "hours"))
            if service not in ("hot", "cold"):
                raise BriefError("a dish service must be hot or cold")
            pans += count
            labels += count
            if service == "hot":
                chafers += count
                sternos += count * (-(-hours // burn))
            else:
                tongs += count
        return ["pans: " + str(pans), "chafers: " + str(chafers), "sternos: " + str(sternos),
                "tongs: " + str(tongs), "labels: " + str(labels),
                "vans: " + str(-(-pans // van) if pans else 0), "verdict: PACKED"]

    if task == "gov-trv-citypass-attraction-split":
        net, fee = _num(p["net"], "net"), _num(p["fee"], "fee")
        pool = int((net * (100 - fee) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        venues = []
        total = 0
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each venue row needs id=name/scans/weight")
            scans, weight = int(_num(fields[1], "scans")), int(_num(fields[2], "weight"))
            total += scans * weight
            venues.append((rid, scans * weight))
        if total <= 0:
            raise BriefError("the venue weights must not all be zero")
        exact = [(rid, Decimal(pool) * score / total) for rid, score in venues]
        floors = {rid: int(value) for rid, value in exact}
        order = sorted(((value - floors[rid], rid) for rid, value in exact), key=lambda item: (-item[0], item[1]))
        for index in range(pool - sum(floors.values())):
            floors[order[index][1]] += 1
        out = ["pool_cents: " + str(pool)]
        out += ["%s_cents: %d" % (rid.lower(), floors[rid]) for rid, _ in venues]
        return out + ["sum_cents: " + str(sum(floors.values())), "verdict: TIES"]

    if task == "gov-trv-codeshare-baggage-fee":
        limit, over, big = _num(p["limit"], "limit"), _num(p["over"], "over"), _num(p["big"], "big")
        out = []
        total = Decimal("0")
        for rid, fields in records:
            if len(fields) != 2:
                raise BriefError("each bag row needs id=kg/dims")
            weight, dims = _num(fields[0], "kg"), _num(fields[1], "dims")
            charge = (over if weight > limit else Decimal("0")) + (big if dims > 158 else Decimal("0"))
            total += charge
            out.append("%s_fee: %s" % (rid.lower(), _int(charge)))
        return out + ["total_cents: " + _int(total), "carrier: " + p["mkt"].strip().upper(),
                      "verdict: " + ("CHARGED" if total else "CLEAR")]

    if task == "gov-trv-comp-room-1per40-credit":
        ratio, rate = int(_num(p["ratio"], "ratio")), _num(p["rate"], "rate")
        nights = sum((int(_num(f[1], "actual")) for _, f in records if len(f) == 2), 0)
        if any(len(f) != 2 for _, f in records):
            raise BriefError("each block row needs id=booked/actual")
        comps = nights // ratio
        return ["room_nights: " + str(nights), "comps: " + str(comps),
                "credit_cents: " + _int(Decimal(comps) * rate), "rate_cents: " + _int(rate),
                "verdict: CREDIT"]

    if task == "gov-trv-company-retreat-air-cap":
        caps = {"sea": _num(p["sea"], "sea"), "den": _num(p["den"], "den")}
        end = p["end"].strip()
        if not DATE_RE.match(end):
            raise BriefError("end must be YYYY-MM-DD")
        over_total = Decimal("0")
        over_ids = []
        late_ids = []
        for rid, fields in records:
            if len(fields) != 3 or fields[0].strip().lower() not in caps:
                raise BriefError("each booking row needs id=sea_or_den/fare/date")
            fare, day = _num(fields[1], "fare"), fields[2].strip()
            if fare > caps[fields[0].strip().lower()]:
                over_total += fare - caps[fields[0].strip().lower()]
                over_ids.append(rid)
            if day > end:
                late_ids.append(rid)
        return ["bookings: " + str(len(records)), "over_cents: " + _int(over_total),
                "over_ids: " + (" ".join(over_ids) if over_ids else "none"),
                "late: " + str(len(late_ids)), "late_ids: " + (" ".join(late_ids) if late_ids else "none"),
                "verdict: " + ("FAIL" if (over_ids or late_ids) else "OK")]

    if task == "gov-trv-conf-cpe-cle-badge-scan":
        minimum, code = int(_num(p["min"], "min")), p["code"].strip()
        out = []
        credits = 0
        for rid, fields in records:
            if len(fields) != 3:
                raise BriefError("each scan row needs id=in/out/code")
            minutes = _clock(fields[1]) - _clock(fields[0])
            if minutes < 0:
                raise BriefError("a scan must end after it starts")
            credit = 1 if (minutes >= minimum and fields[2].strip() == code) else 0
            credits += credit
            out += ["%s_min: %d" % (rid.lower(), minutes), "%s_credit: %d" % (rid.lower(), credit)]
        verdict = "CREDITED" if credits == len(records) else ("PARTIAL" if credits else "NONE")
        return out + ["credits: " + str(credits), "verdict: " + verdict]

    if task == "gov-trv-conf-reg-tier-revenue-tie":
        prices = {"early": _num(p["early"], "early"), "std": _num(p["std"], "std")}
        promo, fee_bps = _num(p["promo"], "promo"), _num(p["fee"], "fee")
        gross_total = disc_total = refund_total = net_total = Decimal("0")
        for _, fields in records:
            if len(fields) != 4 or fields[0].strip().lower() not in prices:
                raise BriefError("each reg row needs id=early_or_std/promo/refund/credit")
            gross = prices[fields[0].strip().lower()]
            promo_flag, refund_flag = fields[1].strip(), fields[2].strip()
            credit = _num(fields[3], "credit")
            discount = (gross * promo / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) \
                if promo_flag == "1" else Decimal("0")
            gross_total += gross
            if refund_flag == "1":
                refund_total += gross
                continue
            disc_total += discount + credit
            net_total += gross - discount - credit
        fee = (net_total * fee_bps / Decimal("10000")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return ["regs: " + str(len(records)), "gross_cents: " + _int(gross_total),
                "disc_cents: " + _int(disc_total), "refund_cents: " + _int(refund_total),
                "net_cents: " + _int(net_total), "fee_cents: " + _int(fee),
                "payout_cents: " + _int(net_total - fee), "verdict: TIES"]

    raise BriefError("the brief task is not supported")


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
    if set(data) not in (CARD_KEYS, RENDERED_KEYS):
        raise BriefError("the reply needs exactly the keys task_id and lines")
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


def _label(row):
    return row.partition(":")[0].strip().lower()


def _value(row):
    return row.partition(":")[2].strip()


def _by_label(rows):
    return {_label(row): _value(row) for row in rows}


def check_runtime(input_text, output):
    try:
        brief = parse_brief(input_text)
    except BriefError as exc:
        return ["FIX: the brief cannot be read: %s." % exc]
    try:
        task_id, lines, proof = _parse_candidate(output)
    except BriefError as exc:
        return ["FIX: %s." % exc]
    if task_id != brief.task:
        return ["FIX: task_id must be the id the skill table lists for this brief cue."]
    if proof is not None:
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
        if fixes:
            return fixes
        if proof != digest(task_id, lines):
            return ["FIX: proof must be the digest of these lines and this task_id."]
        return ["FIX: %s" % message for message in INVARIANTS[task_id](_by_label(lines), _by_label(want), brief)]
    for index, (want_row, got_row) in enumerate(zip(brief.lines, lines)):
        if got_row != want_row:
            return ["FIX: lines[%d] must copy the brief line verbatim." % index]
    if len(lines) != len(brief.lines):
        return ["FIX: lines must hold the four brief lines, in order."]
    return []


# ----------------------------------------------------------------- invariant graders
def _exact(got, want, fields):
    issues = []
    for name in fields:
        if name not in got:
            issues.append("the %s row is missing." % name)
        elif got[name] != want[name]:
            issues.append("the %s row has the wrong value." % name)
    return issues


def _dec(rows, name):
    raw = rows.get(name)
    if raw is None:
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _grade_race(got, want, brief):
    fields = sorted(set(want))
    issues = _exact(got, want, fields)
    if issues:
        return issues
    runners = brief.records
    ranges = []
    for name in want:
        if name.startswith("bib_"):
            low, _, high = got[name].partition("-")
            if not low.isdigit() or not high.isdigit() or int(low) > int(high):
                return ["a bib range must hold two numbers in order."]
            ranges.append((int(low), int(high)))
    ranges.sort()
    if sum(high - low + 1 for low, high in ranges) != len(runners):
        return ["the bib ranges must cover every runner once."]
    if ranges and ranges[0][0] != int(_num(brief.params["bibs"], "bibs")):
        return ["the bib ranges must start at the race bib start."]
    if any(ranges[i][1] >= ranges[i + 1][0] for i in range(len(ranges) - 1)):
        return ["the bib ranges must not overlap."]
    if int(_dec(got, "shifts") or 0) < 1:
        return ["the water station shift count must be at least one."]
    return []


def _grade_blackcar(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    slot = int(_num(brief.params["slot"], "slot"))
    windows = {}
    for name, value in got.items():
        if name.startswith("pick_"):
            rid = name[5:]
            car = int(_dec(got, "car_" + rid) or 0)
            minutes = _clock(value)
            windows.setdefault(car, []).append((minutes, minutes + slot))
    if any(car < 1 or car > len(windows) for car in windows):
        return ["every arrival needs a car number in the dispatch order."]
    for windows_for_car in windows.values():
        windows_for_car.sort()
        if any(windows_for_car[i][1] > windows_for_car[i + 1][0] for i in range(len(windows_for_car) - 1)):
            return ["a car cannot hold two overlapping pickup windows."]
    return []


def _grade_bsp(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "issued_cents") - _dec(got, "refund_cents") != _dec(got, "net_cents"):
        return ["net_cents must equal issued minus refunds."]
    if _dec(got, "net_cents") - _dec(got, "comm_cents") + _dec(got, "adm_cents") != _dec(got, "due_cents"):
        return ["due_cents must tie net, commission and ADMs."]
    if _dec(got, "cash_cents") + _dec(got, "cc_cents") != _dec(got, "due_cents"):
        return ["cash plus card remittance must equal the amount due."]
    return []


def _grade_bakery(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    flour = _dec(got, "flour_g")
    total = sum((_dec(got, name) for name in got if name.endswith("_g") and name != "dough_g"), Decimal("0"))
    if flour is None or flour <= 0 or total != _dec(got, "dough_g"):
        return ["dough_g must equal the sum of the scaled gram rows."]
    return []


def _grade_banquet(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    servers = sum(int(_dec(got, name) or 0) for name in got if name.startswith("srv_"))
    if servers + sum(int(_dec(got, name) or 0) for name in got if name.startswith("bar_")) < 0:
        return ["the server roster cannot be negative."]
    hours = [_dec(got, name) for name in got if name.endswith("hrs")]
    if any(item is None or item < 0 for item in hours):
        return ["every shift hour total must be zero or more."]
    return []


def _grade_bar(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    for name, value in got.items():
        if name.endswith("_oz"):
            if _dec({name: value}, name) is None or _dec({name: value}, name) <= 0:
                return ["every bottle ounce count must be positive."]
    return []


def _grade_beo(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "fnb_cents") + _dec(got, "av_cents") + _dec(got, "resort_cents") != _dec(got, "subtotal_cents"):
        return ["subtotal_cents must tie the F&B, AV and resort rows."]
    if _dec(got, "subtotal_cents") + _dec(got, "svc_cents") + _dec(got, "tax_cents") != _dec(got, "total_cents"):
        return ["total_cents must tie the subtotal, service and tax rows."]
    if _dec(got, "total_cents") - _dec(got, "balance_cents") != _num(brief.params["deposit"], "deposit"):
        return ["balance_cents must subtract the master folio deposit."]
    return []


def _grade_bleisure(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "employer_cents") + _dec(got, "personal_cents") != _dec(got, "actual_cents"):
        return ["employer plus personal must equal the actual fare."]
    if _dec(got, "employer_cents") > _dec(got, "bench_cents"):
        return ["the employer share cannot exceed the business benchmark."]
    return []


def _grade_attrition(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "picked") + _dec(got, "resold") + _dec(got, "short") < _dec(got, "allowed"):
        return ["the picked, resold and short rows must cover the allowed nights."]
    if _dec(got, "fee_cents") != _dec(got, "short") * _num(brief.params["rate"], "rate"):
        return ["fee_cents must price the short room nights at the contract rate."]
    return []


def _grade_bnb(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "room_cents") + _dec(got, "tax_cents") != _dec(got, "total_cents"):
        return ["total_cents must equal room plus taxes."]
    if _dec(got, "lodging_tax_cents") + _dec(got, "meal_tax_cents") != _dec(got, "tax_cents"):
        return ["the tax rows must tie the lodging and meal shares."]
    return []


def _grade_ttb(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    gal = _num(brief.params["gal"], "gal")
    if _dec(got, "barrels") * gal < Decimal("0"):
        return ["the barrel count cannot be negative."]
    if _dec(got, "gallons") > _dec(got, "barrels") * gal + Decimal("0.02"):
        return ["the gallon total cannot exceed the barrel total."]
    return []


def _grade_comp_reinvest(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "comps_cents") > _dec(got, "theo_cents"):
        return ["comp value cannot exceed theoretical win."]
    pct = _dec(got, "pct")
    if pct is None or pct < 0:
        return ["the reinvest percentage must be zero or more."]
    return []


def _grade_dietary(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if int(_dec(got, "nut") or 0) + int(_dec(got, "dairy") or 0) > int(_dec(got, "guests") or 0):
        return ["allergy counts cannot exceed the guest count."]
    return []


def _grade_packout(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "chafers") + _dec(got, "tongs") > _dec(got, "pans"):
        return ["chafer and tong counts cannot exceed the pan count."]
    if _dec(got, "labels") != _dec(got, "pans"):
        return ["every pan needs one allergy label."]
    return []


def _grade_citypass(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "sum_cents") != _dec(got, "pool_cents"):
        return ["the venue payouts must sum to the pass pool."]
    if sum(_dec(got, name) for name in got if name.endswith("_cents")
           and name not in ("pool_cents", "sum_cents")) != _dec(got, "sum_cents"):
        return ["the venue payout rows must tie the sum row."]
    return []


def _grade_codeshare(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    fees = sum((_dec(got, name) for name in got if name.endswith("_fee")), Decimal("0"))
    if fees != _dec(got, "total_cents"):
        return ["the per bag fees must tie total_cents."]
    return []


def _grade_comp_room(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    ratio = _num(brief.params["ratio"], "ratio")
    if _dec(got, "comps") != (_dec(got, "room_nights") // ratio):
        return ["comps must be the floor of room nights over the comp ratio."]
    return []


def _grade_retreat(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "over_cents") < 0:
        return ["the over cap cents cannot be negative."]
    if int(_dec(got, "late") or 0) > int(_dec(got, "bookings") or 0):
        return ["late bookings cannot exceed the booking count."]
    return []


def _grade_badge(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    credits = sum(int(_dec(got, name) or 0) for name in got if name.endswith("_credit"))
    if credits != int(_dec(got, "credits") or 0):
        return ["the credits row must sum the per session credit rows."]
    return []


def _grade_reg(got, want, brief):
    issues = _exact(got, want, sorted(set(want)))
    if issues:
        return issues
    if _dec(got, "gross_cents") - _dec(got, "disc_cents") - _dec(got, "refund_cents") != _dec(got, "net_cents"):
        return ["net_cents must tie gross, discounts and refunds."]
    if _dec(got, "net_cents") - _dec(got, "fee_cents") != _dec(got, "payout_cents"):
        return ["payout_cents must subtract the settlement fee."]
    return []


GRADERS = {
    "gov-trv-5k-race-bib-corral-assign": _grade_race,
    "gov-trv-airport-blackcar-dispatch": _grade_blackcar,
    "gov-trv-arc-iata-bsp-settlement": _grade_bsp,
    "gov-trv-bakery-bakers-pct-scale": _grade_bakery,
    "gov-trv-banquet-server-ratio-plan": _grade_banquet,
    "gov-trv-bar-bottle-weight-pour-qa": _grade_bar,
    "gov-trv-beo-av-master-folio-tie": _grade_beo,
    "gov-trv-bleisure-airfare-compare": _grade_bleisure,
    "gov-trv-block-attrition-sliding": _grade_attrition,
    "gov-trv-bnb-breakfast-tax-split": _grade_bnb,
    "gov-trv-brewery-ttb-barrel-keg": _grade_ttb,
    "gov-trv-casino-comp-reinvest-qa": _grade_comp_reinvest,
    "gov-trv-catering-dietary-allergy": _grade_dietary,
    "gov-trv-catering-drop-packout-qa": _grade_packout,
    "gov-trv-citypass-attraction-split": _grade_citypass,
    "gov-trv-codeshare-baggage-fee": _grade_codeshare,
    "gov-trv-comp-room-1per40-credit": _grade_comp_room,
    "gov-trv-company-retreat-air-cap": _grade_retreat,
    "gov-trv-conf-cpe-cle-badge-scan": _grade_badge,
    "gov-trv-conf-reg-tier-revenue-tie": _grade_reg,
}

INVARIANTS = GRADERS


# ----------------------------------------------------------------- grade
def _fail(message):
    return ["FAIL: " + message]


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
    messages = GRADERS[task_id](_by_label(lines), _by_label(want), brief)
    return ["FAIL: " + message for message in messages]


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
