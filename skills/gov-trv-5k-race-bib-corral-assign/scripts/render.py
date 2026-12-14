#!/usr/bin/env python3
"""Deterministic renderer for the gov-trv travel and events family skill.

The student copies one four line brief into a two key card. This renderer reads that
card, checks the line three and line four key signature, dispatches to the matching
solver, and prints one canonical compact JSON answer card:
{"lines": [...], "proof": "<sha256 prefix>", "task_id": "<id>"}.

Every amount is Decimal with ROUND_HALF_UP, so the same card always renders to the
same bytes. No network, no files beyond --input, stdlib only.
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

KEYS = {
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
SIGNATURE_TO_TASK = {KEYS[task]: task for task in TASK_IDS}
ALL_KEYS = {key for pair in KEYS.values() for key in pair}
MAX_LINES = 16
TOP_KEYS = {"task_id", "lines"}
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
GAL_PER_HALF = Decimal("15.5")
GAL_PER_QUARTER = Decimal("7.75")
GAL_PER_CASE = Decimal("2.25")
KEG_DEPOSIT_TYPES = ("half", "quarter", "sixth")


class CardError(ValueError):
    """The card cannot be rendered."""


class RouteError(ValueError):
    """The copied lines belong to a different task."""


# ------------------------------------------------------------------ helpers
def _dec(raw, field):
    try:
        return Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError, TypeError):
        raise CardError("the %s value is not a number" % field)


def _one(value):
    return format(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), "f")


def _two(value):
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _three(value):
    return format(value.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), "f")


def _plain(value):
    if value == value.to_integral_value():
        return str(value.to_integral_value())
    return format(value.normalize(), "f")


def _cents(value):
    return str(int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def _clock(raw):
    match = CLOCK_RE.match(str(raw).strip())
    if match is None:
        raise CardError("a clock value must be HH:MM or MM:SS")
    return int(match.group(1)) * 60 + int(match.group(2))


def _hhmm(minutes):
    return "%02d:%02d" % (minutes // 60, minutes % 60)


def proof_of(task_id, lines):
    payload = json.dumps({"lines": lines, "task_id": task_id}, sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _clean_lines(raw):
    if isinstance(raw, str):
        raw = raw.split("\n")
    if not isinstance(raw, list):
        raise CardError("lines must be an array of strings")
    rows = []
    for entry in raw:
        if not isinstance(entry, str):
            raise CardError("lines must hold only strings")
        text = entry.strip()
        for mark in BULLETS:
            if text.startswith(mark):
                text = text[len(mark):].strip()
        if not text:
            continue
        match = KEY_RE.match(text)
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
        if BARE_ENTITY_RE.match(text):
            rows.append(("entity", text))
    return rows


def _parse_pairs(value, field):
    pairs = []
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
        pairs.append((key, val))
    if not pairs:
        raise CardError("the %s value is empty" % field)
    return pairs


def _parse_records(value, field):
    records = []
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
        records.append((rid, fields))
    if not records:
        raise CardError("the %s rows are empty" % field)
    return records


def _need(values, names, field):
    for name in names:
        if name not in values:
            raise CardError("the %s value needs %s" % (field, name))


def _entity(value):
    match = ENTITY_RE.match(value.strip())
    if match is None:
        raise CardError("line two must be Entity: name | Date: YYYY-MM-DD")
    if not DATE_RE.match(match.group(2)):
        raise CardError("line two must hold a YYYY-MM-DD date")
    return match.group(1).strip(), match.group(2)


def _brief(rows):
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
    if entity_raw is None:
        raise CardError("line two must be Entity: name | Date: YYYY-MM-DD")
    if len(rest) != 2:
        raise CardError("the card must hold exactly four brief lines")
    entity, date = _entity(entity_raw)
    task_claim = task_raw if task_raw in TASK_IDS else None
    cue = task_raw if task_raw is not None and task_claim is None else None
    if cue is not None and " ".join(cue.split()).casefold() not in CUE_TO_TASK:
        raise CardError("line one must copy the task cue verbatim")
    return {"entity": entity, "date": date, "claimed": task_claim, "cue": cue,
            "param_key": rest[0][0], "param_raw": rest[0][1],
            "record_key": rest[1][0], "record_raw": rest[1][1]}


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
    if PLACEHOLDER_RE.search(json.dumps(data["lines"])):
        raise CardError("never copy an angle-bracket placeholder")
    rows = _clean_lines(data["lines"])
    if PLACEHOLDER_RE.search(json.dumps(rows)):
        raise CardError("never copy an angle-bracket placeholder")
    return task_id, rows


def _route_check(brief, task_id):
    signature = (brief["param_key"], brief["record_key"])
    sig_task = SIGNATURE_TO_TASK.get(signature)
    cue = " ".join(brief["cue"].split()).casefold() if brief["cue"] else None
    cue_task = CUE_TO_TASK.get(cue) if cue else None
    claimed = brief["claimed"] or cue_task
    if sig_task is None:
        raise CardError("line three and line four must keep the task key words")
    if claimed is not None and claimed != sig_task:
        raise RouteError("FIX: set task_id to %s" % sig_task)
    if task_id != sig_task:
        raise RouteError("FIX: set task_id to %s" % sig_task)
    if cue_task is not None and cue_task != task_id:
        raise RouteError("FIX: set task_id to %s" % cue_task)


# ------------------------------------------------------------------ solvers
def _solve_race(values, rows):
    _need(values, ("bibs", "waves", "wave", "shift"), "race")
    start = int(_dec(values["bibs"], "race bibs"))
    waves = int(_dec(values["waves"], "race waves"))
    wave = int(_dec(values["wave"], "race wave"))
    shift = int(_dec(values["shift"], "race shift"))
    if min(start, waves, wave, shift) < 1:
        raise CardError("the race values must be positive")
    runners = []
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each runner row needs id=distance/pace")
        dist = fields[0].strip().lower()
        if dist not in ("5k", "10k"):
            raise CardError("a runner distance must be 5k or 10k")
        runners.append((rid, dist, _clock(fields[1])))
    order = sorted(runners, key=lambda item: (0 if item[1] == "5k" else 1, item[2], item[0]))
    bibs = {}
    counter = start
    for rid, _, _ in order:
        bibs[rid] = counter
        counter += 1
    out = ["runners: " + str(len(rows))]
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
    out.append("shifts: " + str(shifts))
    out.append("gap_min: " + str(shifts * shift - span))
    out.append("verdict: OK")
    return out


def _solve_blackcar(values, rows):
    _need(values, ("dom", "intl", "slot", "bags"), "fleet")
    dom = int(_dec(values["dom"], "fleet dom"))
    intl = int(_dec(values["intl"], "fleet intl"))
    slot = int(_dec(values["slot"], "fleet slot"))
    capacity = int(_dec(values["bags"], "fleet bags"))
    if min(dom, intl, slot, capacity) < 0 or slot < 1:
        raise CardError("the fleet values must be positive")
    jobs = []
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each arrival row needs id=eta/updated/bags/dom")
        eta = _clock(fields[0])
        updated = _clock(fields[1])
        bags = int(_dec(fields[2], "arrival bags"))
        scope = fields[3].strip().upper()
        if scope not in ("D", "I"):
            raise CardError("an arrival scope must be D or I")
        if bags < 0:
            raise CardError("arrival bags must not be negative")
        jobs.append((rid, updated + (dom if scope == "D" else intl), bags, eta))
    order = sorted(jobs, key=lambda item: (item[1], item[0]))
    ends = []
    loads = []
    cars = {}
    for rid, pickup, bags, _ in order:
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
                raise CardError("a car cannot hold this arrival bag count")
    out = ["flights: " + str(len(rows))]
    for rid, pickup, _, _ in order:
        out.append("pick_%s: %s" % (rid.lower(), _hhmm(pickup)))
        out.append("car_%s: %d" % (rid.lower(), cars[rid]))
    out.append("cars: " + str(len(ends)))
    out.append("overlap: no")
    out.append("bags_ok: " + ("yes" if all(load <= capacity for load in loads) else "no"))
    out.append("verdict: OK")
    return out


def _solve_bsp(values, rows):
    _need(values, ("comm", "adm", "cash"), "cycle")
    comm = _dec(values["comm"], "cycle comm")
    adm = _dec(values["adm"], "cycle adm")
    cash = _dec(values["cash"], "cycle cash")
    issued = Decimal("0")
    refunded = Decimal("0")
    voids = 0
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each ticket row needs id=fare/status")
        fare = _dec(fields[0], "ticket fare")
        status = fields[1].strip().lower()
        if status == "ok":
            issued += fare
        elif status == "refund":
            refunded += fare
        elif status == "void":
            voids += 1
        else:
            raise CardError("a ticket status must be ok, void or refund")
    net = issued - refunded
    commission = (net * comm / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    due = net - commission + adm
    card = due - cash
    return ["issued_cents: " + _cents(issued), "refund_cents: " + _cents(refunded),
            "voids: " + str(voids), "net_cents: " + _cents(net),
            "comm_cents: " + _cents(commission), "adm_cents: " + _cents(adm),
            "due_cents: " + _cents(due), "cash_cents: " + _cents(cash),
            "cc_cents: " + _cents(card), "verdict: BALANCED"]


def _solve_bakery(values, rows):
    _need(values, ("flour_g", "hydro", "lev", "salt"), "formula")
    flour = _dec(values["flour_g"], "formula flour")
    hydro = _dec(values["hydro"], "formula hydro")
    lev = _dec(values["lev"], "formula lev")
    salt = _dec(values["salt"], "formula salt")
    if flour <= 0:
        raise CardError("formula flour must be positive")
    water = (flour * hydro / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    levain = (flour * lev / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    salt_g = (flour * salt / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    out = ["flour_g: " + _plain(flour), "water_g: " + _one(water),
           "levain_g: " + _one(levain), "salt_g: " + _one(salt_g)]
    total = flour + water + levain + salt_g
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each add row needs id=name/percent")
        pct = _dec(fields[1], "add percent")
        grams = (flour * pct / 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        total += grams
        out.append("%s_g: %s" % (rid.lower(), _one(grams)))
    out.append("dough_g: " + _one(total))
    out.append("verdict: TIES")
    return out


def _solve_banquet(values, rows):
    _need(values, ("plate", "buf", "bar", "bus"), "ratios")
    plate = int(_dec(values["plate"], "ratios plate"))
    buf = int(_dec(values["buf"], "ratios buf"))
    bar = int(_dec(values["bar"], "ratios bar"))
    bus = int(_dec(values["bus"], "ratios bus"))
    if min(plate, buf, bar, bus) < 1:
        raise CardError("the ratios values must be positive")
    out = []
    totals = [0, 0, 0, 0]
    hours_total = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each meal row needs id=style/guests/hours")
        style = fields[0].strip().lower()
        guests = int(_dec(fields[1], "meal guests"))
        hours = _dec(fields[2], "meal hours")
        if guests < 0 or hours < 0 or style not in ("plated", "buffet", "bar"):
            raise CardError("a meal row needs a style, guests and hours")
        servers = 0 if style == "bar" else -(-guests // (plate if style == "plated" else buf))
        bartenders = -(-guests // bar) if guests else 0
        bussers = -(-guests // bus) if guests else 0
        captains = -(-(servers + bartenders + bussers) // 12)
        shift_hours = (Decimal(servers + bartenders + bussers + captains) * (hours + 2)
                       ).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        totals = [totals[0] + servers, totals[1] + bartenders, totals[2] + bussers, totals[3] + captains]
        hours_total += shift_hours
        out.append("%s: srv=%d bar=%d bus=%d cap=%d hrs=%s"
                   % (rid.lower(), servers, bartenders, bussers, captains, _one(shift_hours)))
    out += ["servers: " + str(totals[0]), "bartenders: " + str(totals[1]),
            "bussers: " + str(totals[2]), "captains: " + str(totals[3]),
            "labor_hours: " + _one(hours_total), "verdict: STAFFED"]
    return out


def _solve_bar(values, rows):
    _need(values, ("dens", "tol"), "spirit")
    dens = _dec(values["dens"], "spirit dens")
    tol = _dec(values["tol"], "spirit tol")
    if dens <= 0:
        raise CardError("spirit dens must be positive")
    out = []
    flagged = []
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each bottle row needs id=gross/tare/pos_oz")
        gross = _dec(fields[0], "bottle gross")
        tare = _dec(fields[1], "bottle tare")
        pos = _dec(fields[2], "bottle pos")
        net = gross - tare
        if net <= 0:
            raise CardError("a bottle gross must exceed its tare")
        ounces = (net / (dens * OZ_ML)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        short = (ounces - pos).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        pct = (short / ounces * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if pct > tol:
            flagged.append(rid)
        out.append("%s: oz=%s short=%s pct=%s" % (rid.lower(), _two(ounces), _two(short), _two(pct)))
    out.append("flagged: " + (" ".join(flagged) if flagged else "none"))
    out.append("verdict: " + ("FAIL" if flagged else "PASS"))
    return out


def _solve_beo(values, rows):
    _need(values, ("fnb", "svc", "tax", "deposit"), "folio")
    minimum = _dec(values["fnb"], "folio fnb")
    svc = _dec(values["svc"], "folio svc")
    tax = _dec(values["tax"], "folio tax")
    deposit = _dec(values["deposit"], "folio deposit")
    actual = Decimal("0")
    av = Decimal("0")
    resort = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each charge row needs id=kind/cents")
        kind = fields[0].strip().lower()
        amount = _dec(fields[1], "charge cents")
        if kind == "fnb":
            actual += amount
        elif kind == "av":
            av += amount
        elif kind == "resort":
            resort += amount
        else:
            raise CardError("a charge kind must be fnb, av or resort")
    short = max(Decimal("0"), minimum - actual)
    fnb = actual + short
    subtotal = fnb + av + resort
    service = (subtotal * svc / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    taxes = (subtotal * tax / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    total = subtotal + service + taxes
    balance = total - deposit
    return ["fnb_cents: " + _cents(fnb), "short_cents: " + _cents(short),
            "av_cents: " + _cents(av), "resort_cents: " + _cents(resort),
            "subtotal_cents: " + _cents(subtotal), "svc_cents: " + _cents(service),
            "tax_cents: " + _cents(taxes), "total_cents: " + _cents(total),
            "balance_cents: " + _cents(balance), "verdict: TIES"]


def _solve_bleisure(values, rows):
    _need(values, ("bench", "nights", "cap"), "trip")
    bench = _dec(values["bench"], "trip bench")
    nights = int(_dec(values["nights"], "trip nights"))
    cap = _dec(values["cap"], "trip cap")
    if nights < 1:
        raise CardError("trip nights must be positive")
    actual = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each leg row needs id=kind/cents")
        actual += _dec(fields[1], "leg cents")
    employer = min(actual, bench, cap)
    personal = actual - employer
    per_night = (personal / nights).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return ["actual_cents: " + _cents(actual), "bench_cents: " + _cents(bench),
            "cap_cents: " + _cents(cap), "employer_cents: " + _cents(employer),
            "personal_cents: " + _cents(personal), "nights: " + str(nights),
            "per_night_cents: " + _cents(per_night), "verdict: SPLIT"]


def _solve_attrition(values, rows):
    _need(values, ("block", "allow", "rate"), "attrition")
    block = _dec(values["block"], "attrition block")
    allow = _dec(values["allow"], "attrition allow")
    rate = _dec(values["rate"], "attrition rate")
    if block <= 0 or rate < 0 or not 0 <= allow <= 100:
        raise CardError("the attrition values are out of range")
    allowed = block * (100 - allow) / 100
    picked = Decimal("0")
    resold = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each pickup row needs id=contract/actual/resold")
        picked += _dec(fields[1], "pickup actual")
        resold += _dec(fields[2], "pickup resold")
    short = max(Decimal("0"), allowed - picked - resold)
    fee = short * rate
    return ["contract: " + _plain(block), "allowed: " + _plain(allowed),
            "picked: " + _plain(picked), "resold: " + _plain(resold),
            "short: " + _plain(short), "fee_cents: " + _cents(fee),
            "verdict: " + ("CHARGE" if short else "OK")]


def _solve_bnb(values, rows):
    _need(values, ("lodging", "meal", "fmv"), "rates")
    lodging = _dec(values["lodging"], "rates lodging")
    meal = _dec(values["meal"], "rates meal")
    fmv = _dec(values["fmv"], "rates fmv")
    room = Decimal("0")
    breakfasts = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each stay row needs id=rate/breakfasts")
        room += _dec(fields[0], "stay rate")
        breakfasts += _dec(fields[1], "stay breakfasts")
    meal_total = fmv * breakfasts
    lodging_base = room - meal_total
    if lodging_base < 0:
        raise CardError("the meal value cannot exceed the room charges")
    lodging_tax = (lodging_base * lodging / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    meal_tax = (meal_total * meal / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    taxes = lodging_tax + meal_tax
    return ["room_cents: " + _cents(room), "meal_cents: " + _cents(meal_total),
            "lodging_tax_cents: " + _cents(lodging_tax), "meal_tax_cents: " + _cents(meal_tax),
            "tax_cents: " + _cents(taxes), "total_cents: " + _cents(room + taxes),
            "verdict: SPLIT"]


def _solve_ttb(values, rows):
    _need(values, ("rate", "deposit", "gal"), "ttb")
    rate = _dec(values["rate"], "ttb rate")
    deposit = _dec(values["deposit"], "ttb deposit")
    gal = _dec(values["gal"], "ttb gal")
    if rate < 0 or deposit < 0 or gal <= 0:
        raise CardError("the ttb values are out of range")
    gallons = Decimal("0")
    kegs = 0
    cases = 0
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each packaging row needs id=kind/count")
        kind = fields[0].strip().lower()
        count = int(_dec(fields[1], "packaging count"))
        if count < 0:
            raise CardError("a packaging count must not be negative")
        if kind == "half":
            gallons += GAL_PER_HALF * count
        elif kind == "quarter":
            gallons += GAL_PER_QUARTER * count
        elif kind == "sixth":
            gallons += gal / 6 * count
        elif kind == "case":
            gallons += GAL_PER_CASE * count
        else:
            raise CardError("a packaging kind must be half, quarter, sixth or case")
        if kind in KEG_DEPOSIT_TYPES:
            kegs += count
        else:
            cases += count
    barrels = gallons / gal
    excise = (barrels * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    refundable = Decimal(kegs) * deposit
    return ["kegs: " + str(kegs), "cases: " + str(cases),
            "gallons: " + _three(gallons), "barrels: " + _three(barrels),
            "excise_cents: " + _cents(excise), "deposit_cents: " + _cents(refundable),
            "verdict: TIED"]


def _solve_comp(values, rows):
    _need(values, ("gold", "silver", "host"), "compcap")
    caps = {"gold": _dec(values["gold"], "compcap gold"),
            "silver": _dec(values["silver"], "compcap silver")}
    host = _dec(values["host"], "compcap host")
    out = []
    flagged = []
    theo_total = Decimal("0")
    comps_total = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each player row needs id=tier/theo/comps")
        tier = fields[0].strip().lower()
        if tier not in caps:
            raise CardError("a player tier must be gold or silver")
        theo = _dec(fields[1], "player theo")
        comps = _dec(fields[2], "player comps")
        limit = min((theo * caps[tier] / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP), host)
        over = comps > limit
        if over:
            flagged.append(rid)
        theo_total += theo
        comps_total += comps
        out.append("%s: cap=%s over=%s" % (rid.lower(), _cents(limit), "yes" if over else "no"))
    pct = (comps_total / theo_total * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) \
        if theo_total else Decimal("0")
    out += ["flagged: " + (" ".join(flagged) if flagged else "none"),
            "theo_cents: " + _cents(theo_total), "comps_cents: " + _cents(comps_total),
            "pct: " + _two(pct), "verdict: " + ("FAIL" if flagged else "PASS")]
    return out


def _solve_dietary(values, rows):
    _need(values, ("seat", "severe"), "plan")
    seat = int(_dec(values["seat"], "plan seat"))
    severe_code = int(_dec(values["severe"], "plan severe"))
    if seat < 1:
        raise CardError("plan seat must be positive")
    sessions = {}
    allergies = {"nut": 0, "dairy": 0}
    alerts = []
    for index, (rid, fields) in enumerate(rows):
        if len(fields) != 4:
            raise CardError("each guest row needs id=session/diet/allergy/ana")
        session = fields[0].strip().lower()
        diet = fields[1].strip().lower()
        allergy = fields[2].strip().lower()
        ana = int(_dec(fields[3], "guest ana"))
        if diet not in ("vegan", "gf", "kosher", "halal", "none"):
            raise CardError("a guest diet must be vegan, gf, kosher, halal or none")
        if allergy not in ("nut", "dairy", "none"):
            raise CardError("a guest allergy must be nut, dairy or none")
        counts = sessions.setdefault(session, {"vegan": 0, "gf": 0, "kosher": 0, "halal": 0})
        if diet != "none":
            counts[diet] += 1
        if allergy != "none":
            allergies[allergy] += 1
        if ana == severe_code:
            alerts.append("%s@T%d" % (rid, index // seat + 1))
    out = ["guests: " + str(len(rows))]
    for session in sorted(sessions):
        counts = sessions[session]
        out.append("%s: vegan=%d gf=%d kosher=%d halal=%d"
                   % (session, counts["vegan"], counts["gf"], counts["kosher"], counts["halal"]))
    out += ["nut: " + str(allergies["nut"]), "dairy: " + str(allergies["dairy"]),
            "alerts: " + (" ".join(alerts) if alerts else "none"),
            "verdict: OK"]
    return out


def _solve_packout(values, rows):
    _need(values, ("van", "burn"), "kit")
    van = int(_dec(values["van"], "kit van"))
    burn = int(_dec(values["burn"], "kit burn"))
    if van < 1 or burn < 1:
        raise CardError("the kit values must be positive")
    pans = chafers = sternos = tongs = labels = 0
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each dish row needs id=service/pans/hours")
        service = fields[0].strip().lower()
        count = int(_dec(fields[1], "dish pans"))
        hours = int(_dec(fields[2], "dish hours"))
        if count < 0 or hours < 0 or service not in ("hot", "cold"):
            raise CardError("a dish row needs hot or cold, pans and hours")
        pans += count
        labels += count
        if service == "hot":
            chafers += count
            sternos += count * (-(-hours // burn))
        else:
            tongs += count
    vans = -(-pans // van) if pans else 0
    return ["pans: " + str(pans), "chafers: " + str(chafers), "sternos: " + str(sternos),
            "tongs: " + str(tongs), "labels: " + str(labels), "vans: " + str(vans),
            "verdict: PACKED"]


def _solve_citypass(values, rows):
    _need(values, ("net", "fee"), "pass")
    net = _dec(values["net"], "pass net")
    fee = _dec(values["fee"], "pass fee")
    if net < 0 or not 0 <= fee <= 100:
        raise CardError("the pass values are out of range")
    pool = int((net * (100 - fee) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    venues = []
    total = 0
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each venue row needs id=name/scans/weight")
        scans = int(_dec(fields[1], "venue scans"))
        weight = int(_dec(fields[2], "venue weight"))
        if scans < 0 or weight < 0:
            raise CardError("venue scans and weight must not be negative")
        total += scans * weight
        venues.append((rid, scans * weight))
    if total <= 0:
        raise CardError("the venue weights must not all be zero")
    exact = [(rid, Decimal(pool) * score / total) for rid, score in venues]
    floors = {rid: int(value) for rid, value in exact}
    remainders = sorted(((value - floors[rid], rid) for rid, value in exact),
                        key=lambda item: (-item[0], item[1]))
    leftover = pool - sum(floors.values())
    for index in range(leftover):
        floors[remainders[index][1]] += 1
    out = ["pool_cents: " + str(pool)]
    for rid, _ in venues:
        out.append("%s_cents: %d" % (rid.lower(), floors[rid]))
    out.append("sum_cents: " + str(sum(floors.values())))
    out.append("verdict: TIES")
    return out


def _solve_codeshare(values, rows):
    _need(values, ("limit", "over", "big", "mkt"), "rule")
    limit = _dec(values["limit"], "rule limit")
    over = _dec(values["over"], "rule over")
    big = _dec(values["big"], "rule big")
    out = []
    total = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each bag row needs id=kg/dims")
        weight = _dec(fields[0], "bag kg")
        dims = _dec(fields[1], "bag dims")
        fee = (over if weight > limit else Decimal("0")) + (big if dims > 158 else Decimal("0"))
        total += fee
        out.append("%s_fee: %s" % (rid.lower(), _cents(fee)))
    out += ["total_cents: " + _cents(total), "carrier: " + values["mkt"].strip().upper(),
            "verdict: " + ("CHARGED" if total else "CLEAR")]
    return out


def _solve_comp_room(values, rows):
    _need(values, ("ratio", "rate"), "comp")
    ratio = int(_dec(values["ratio"], "comp ratio"))
    rate = _dec(values["rate"], "comp rate")
    if ratio < 1 or rate < 0:
        raise CardError("the comp values are out of range")
    nights = 0
    for rid, fields in rows:
        if len(fields) != 2:
            raise CardError("each block row needs id=booked/actual")
        nights += int(_dec(fields[1], "block actual"))
    comps = nights // ratio
    credit = Decimal(comps) * rate
    return ["room_nights: " + str(nights), "comps: " + str(comps),
            "credit_cents: " + _cents(credit), "rate_cents: " + _cents(rate),
            "verdict: CREDIT"]


def _solve_retreat(values, rows):
    _need(values, ("sea", "den", "end"), "caps")
    caps = {"sea": _dec(values["sea"], "caps sea"), "den": _dec(values["den"], "caps den")}
    if not DATE_RE.match(values["end"].strip()):
        raise CardError("caps end must be YYYY-MM-DD")
    end = values["end"].strip()
    over_total = Decimal("0")
    over_ids = []
    late_ids = []
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each booking row needs id=hub/fare/date")
        hub = fields[0].strip().lower()
        if hub not in caps:
            raise CardError("a booking hub must be sea or den")
        fare = _dec(fields[1], "booking fare")
        if not DATE_RE.match(fields[2].strip()):
            raise CardError("a booking date must be YYYY-MM-DD")
        if fare > caps[hub]:
            over_total += fare - caps[hub]
            over_ids.append(rid)
        if fields[2].strip() > end:
            late_ids.append(rid)
    return ["bookings: " + str(len(rows)), "over_cents: " + _cents(over_total),
            "over_ids: " + (" ".join(over_ids) if over_ids else "none"),
            "late: " + str(len(late_ids)),
            "late_ids: " + (" ".join(late_ids) if late_ids else "none"),
            "verdict: " + ("FAIL" if (over_ids or late_ids) else "OK")]


def _solve_badge(values, rows):
    _need(values, ("min", "code"), "badge")
    minimum = int(_dec(values["min"], "badge min"))
    code = values["code"].strip()
    out = []
    credits = 0
    for rid, fields in rows:
        if len(fields) != 3:
            raise CardError("each scan row needs id=in/out/code")
        minutes = _clock(fields[1]) - _clock(fields[0])
        if minutes < 0:
            raise CardError("a scan must end after it starts")
        credit = 1 if (minutes >= minimum and fields[2].strip() == code) else 0
        credits += credit
        out.append("%s_min: %d" % (rid.lower(), minutes))
        out.append("%s_credit: %d" % (rid.lower(), credit))
    out.append("credits: " + str(credits))
    if credits == len(rows):
        verdict = "CREDITED"
    elif credits:
        verdict = "PARTIAL"
    else:
        verdict = "NONE"
    out.append("verdict: " + verdict)
    return out


def _solve_reg(values, rows):
    _need(values, ("early", "std", "promo", "fee"), "reg")
    prices = {"early": _dec(values["early"], "reg early"),
              "std": _dec(values["std"], "reg std")}
    promo = _dec(values["promo"], "reg promo")
    fee_bps = _dec(values["fee"], "reg fee")
    gross_total = Decimal("0")
    disc_total = Decimal("0")
    refund_total = Decimal("0")
    net_total = Decimal("0")
    for rid, fields in rows:
        if len(fields) != 4:
            raise CardError("each reg row needs id=tier/promo/refund/credit")
        tier = fields[0].strip().lower()
        if tier not in prices:
            raise CardError("a reg tier must be early or std")
        gross = prices[tier]
        promo_flag = fields[1].strip()
        refund_flag = fields[2].strip()
        credit = _dec(fields[3], "reg credit")
        if promo_flag not in ("0", "1") or refund_flag not in ("0", "1"):
            raise CardError("a reg promo and refund flag must be 0 or 1")
        discount = (gross * promo / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) \
            if promo_flag == "1" else Decimal("0")
        gross_total += gross
        if refund_flag == "1":
            refund_total += gross
            continue
        net = gross - discount - credit
        if net < 0:
            raise CardError("a reg discount and credit cannot exceed the tier price")
        disc_total += discount + credit
        net_total += net
    fee = (net_total * fee_bps / Decimal("10000")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return ["regs: " + str(len(rows)), "gross_cents: " + _cents(gross_total),
            "disc_cents: " + _cents(disc_total), "refund_cents: " + _cents(refund_total),
            "net_cents: " + _cents(net_total), "fee_cents: " + _cents(fee),
            "payout_cents: " + _cents(net_total - fee), "verdict: TIES"]


SOLVERS = {
    "gov-trv-5k-race-bib-corral-assign": _solve_race,
    "gov-trv-airport-blackcar-dispatch": _solve_blackcar,
    "gov-trv-arc-iata-bsp-settlement": _solve_bsp,
    "gov-trv-bakery-bakers-pct-scale": _solve_bakery,
    "gov-trv-banquet-server-ratio-plan": _solve_banquet,
    "gov-trv-bar-bottle-weight-pour-qa": _solve_bar,
    "gov-trv-beo-av-master-folio-tie": _solve_beo,
    "gov-trv-bleisure-airfare-compare": _solve_bleisure,
    "gov-trv-block-attrition-sliding": _solve_attrition,
    "gov-trv-bnb-breakfast-tax-split": _solve_bnb,
    "gov-trv-brewery-ttb-barrel-keg": _solve_ttb,
    "gov-trv-casino-comp-reinvest-qa": _solve_comp,
    "gov-trv-catering-dietary-allergy": _solve_dietary,
    "gov-trv-catering-drop-packout-qa": _solve_packout,
    "gov-trv-citypass-attraction-split": _solve_citypass,
    "gov-trv-codeshare-baggage-fee": _solve_codeshare,
    "gov-trv-comp-room-1per40-credit": _solve_comp_room,
    "gov-trv-company-retreat-air-cap": _solve_retreat,
    "gov-trv-conf-cpe-cle-badge-scan": _solve_badge,
    "gov-trv-conf-reg-tier-revenue-tie": _solve_reg,
}


def render(raw):
    task_id, rows = _parse_card(raw)
    brief = _brief(rows)
    _route_check(brief, task_id)
    values = dict(_parse_pairs(brief["param_raw"], brief["param_key"]))
    records = _parse_records(brief["record_raw"], brief["record_key"])
    lines = ["entity: " + brief["entity"], "date: " + brief["date"]]
    lines += SOLVERS[task_id](values, records)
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
