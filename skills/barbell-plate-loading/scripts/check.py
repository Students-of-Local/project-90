#!/usr/bin/env python3
"""Two-layer checker for the sports, hobbies and personal-life card engine.

Layer 1, runtime: reads the case brief and the rendered result only, verifies the header,
record count, parameter echo and row identifiers against the brief, then re-derives every
task answer and its domain tie-outs. It never reads the expected answer.
Layer 2, grade: runs layer 1, compares the whole result with the case expected result and
re-proves the task-specific tie-out.
Pure standard library, read-only.
"""
import calendar
import json
import math
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "barbell-plate-loading",
    "bpm-delay-ms-table",
    "car-buy-vs-lease-tco",
    "chord-chart-transpose",
    "clinical-shadowing-hours",
    "coffee-brew-ratio-calc",
    "college-aid-offer-compare",
    "custody-holiday-calendar",
    "cycling-ftp-power-zones",
    "elo-rating-batch-update",
    "gig-setlist-time-fit",
    "grad-school-app-tracker",
    "ham-chirp-repeater-csv",
    "homebrew-abv-ibu-calc",
    "hsa-receipt-vault-ledger",
    "knitting-gauge-scaler",
    "league-standings-calc",
    "mcat-error-log-analytics",
    "nanny-tax-hours-sched-h",
    "photo-exposure-ev-table",
)

REQUIRED = {
    "barbell-plate-loading": {"target", "bar", "plate", "pairs"},
    "bpm-delay-ms-table": {"bpm", "note", "kind"},
    "car-buy-vs-lease-tco": {"price", "down", "apr", "months", "residual_pct", "money_factor", "term", "fee", "amount"},
    "chord-chart-transpose": {"from_key", "to_key", "chord", "beat"},
    "clinical-shadowing-hours": {"target_hours", "activity", "specialty", "date", "hours", "supervisor"},
    "coffee-brew-ratio-calc": {"ratio", "cup_ml", "bloom_mult", "pour", "fraction"},
    "college-aid-offer-compare": {"years", "school", "tuition", "grant", "loan_sub", "loan_unsub", "work_study"},
    "custody-holiday-calendar": {"year", "exchange_day", "start_parent", "holiday", "start", "end", "parent"},
    "cycling-ftp-power-zones": {"lthr", "weight_kg", "protocol", "test", "watts", "hr"},
    "elo-rating-batch-update": {"k_factor", "start_rating", "match", "white", "black", "score"},
    "gig-setlist-time-fit": {"slot_seconds", "transition", "song", "seconds", "tuning"},
    "grad-school-app-tracker": {"fee_budget", "school", "deadline", "fee", "essays", "lors"},
    "ham-chirp-repeater-csv": {"band", "callsign", "freq", "duplex", "offset", "tone"},
    "homebrew-abv-ibu-calc": {"og", "fg", "batch_l", "kind", "name", "grams", "minutes", "alpha", "kg", "lovibond"},
    "hsa-receipt-vault-ledger": {"opening_cents", "contributed_cents", "receipt", "date", "amount", "category", "reimbursed"},
    "knitting-gauge-scaler": {"pattern_st", "pattern_rows", "swatch_st", "swatch_rows", "repeat", "stitch_cm", "skein_m", "piece", "width_cm", "length_cm"},
    "league-standings-calc": {"points_win", "points_draw", "match", "home", "away", "home_goals", "away_goals"},
    "mcat-error-log-analytics": {"total_questions", "row", "section", "topic", "error_type", "count"},
    "nanny-tax-hours-sched-h": {"hourly_rate", "fica_pct", "threshold", "week", "hours"},
    "photo-exposure-ev-table": {"aperture", "shutter", "iso", "nd_stops", "slot", "axis", "delta"},
}

ROWS_KEY = {
    "barbell-plate-loading": "plates",
    "bpm-delay-ms-table": "delays",
    "car-buy-vs-lease-tco": "fees",
    "chord-chart-transpose": "chords",
    "clinical-shadowing-hours": "entries",
    "coffee-brew-ratio-calc": "pours",
    "college-aid-offer-compare": "offers",
    "custody-holiday-calendar": "holidays",
    "cycling-ftp-power-zones": "zones",
    "elo-rating-batch-update": "matches",
    "gig-setlist-time-fit": "setlist",
    "grad-school-app-tracker": "applications",
    "ham-chirp-repeater-csv": "channels",
    "homebrew-abv-ibu-calc": "ingredients",
    "hsa-receipt-vault-ledger": "receipts",
    "knitting-gauge-scaler": "pieces",
    "league-standings-calc": "standings",
    "mcat-error-log-analytics": "misses",
    "nanny-tax-hours-sched-h": "weeks",
    "photo-exposure-ev-table": "combinations",
}

ID_FIELD = {
    "barbell-plate-loading": "plate",
    "bpm-delay-ms-table": "note",
    "car-buy-vs-lease-tco": "fee",
    "chord-chart-transpose": "chord",
    "clinical-shadowing-hours": "date",
    "coffee-brew-ratio-calc": "pour",
    "college-aid-offer-compare": "school",
    "custody-holiday-calendar": "holiday",
    "cycling-ftp-power-zones": "zone",
    "elo-rating-batch-update": "match",
    "gig-setlist-time-fit": "song",
    "grad-school-app-tracker": "school",
    "ham-chirp-repeater-csv": "callsign",
    "homebrew-abv-ibu-calc": "name",
    "hsa-receipt-vault-ledger": "receipt",
    "knitting-gauge-scaler": "piece",
    "league-standings-calc": "team",
    "mcat-error-log-analytics": "row",
    "nanny-tax-hours-sched-h": "week",
    "photo-exposure-ev-table": "slot",
}

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
SHARP_NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_NOTES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
CTCSS = {
    "67.0", "71.9", "74.4", "77.0", "79.7", "82.5", "85.4", "88.5", "91.5", "94.8",
    "97.4", "100.0", "103.5", "107.2", "110.9", "114.8", "118.8", "123.0", "127.3", "131.8",
    "136.5", "141.3", "146.2", "151.4", "156.7", "162.2", "167.9", "173.8", "179.9", "186.2",
    "192.8", "203.5", "210.7", "218.1", "225.7", "233.6", "241.8", "250.3",
}
BANDS = {"2m": (Decimal("144"), Decimal("148")), "1.25m": (Decimal("222"), Decimal("225")), "70cm": (Decimal("420"), Decimal("450"))}
SECTIONS = {"C/P", "CARS", "B/B", "P/S"}


class SkillError(Exception):
    """A rule-only rejection of the card."""


def _fail(message):
    raise SkillError(message)


def _norm_key(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _clean(raw):
    line = str(raw).strip()
    while line[:2] in ("- ", "* ", "+ "):
        line = line[2:].strip()
    return line


def _kv(part):
    item = part.strip()
    if not item:
        return "", ""
    for sep in ("=", ":"):
        if sep in item:
            key, value = item.split(sep, 1)
            return _norm_key(key), value.strip()
    return _norm_key(item), ""


def _pairs(text):
    out = []
    for part in str(text).split("|"):
        key, value = _kv(part)
        if key:
            out.append((key, value))
    return out


def _body(line):
    for index, char in enumerate(line):
        if char in ":=":
            return line[index + 1:]
    return ""


class Brief:
    """Header, parameter map and record list parsed from copied lines."""

    def __init__(self, entity, as_of, params, records):
        self.entity = entity
        self.as_of = as_of
        self.params = params
        self.records = records

    def get(self, *names, **kwargs):
        default = kwargs.get("default", "")
        for name in names:
            key = _norm_key(name)
            if key in self.params:
                return self.params[key]
        return default


def _parse_brief(lines):
    entity = ""
    as_of = None
    params = {}
    records = []
    seen = False
    for raw in lines:
        line = _clean(raw)
        if not line:
            continue
        seen = True
        low = line.lower()
        if low.startswith("task:") or low.startswith("task_id:"):
            continue
        if low.startswith(("entity:", "entity=")):
            for part in line.split("|"):
                key, value = _kv(part)
                if key == "entity" and not entity:
                    entity = value
                elif key == "as_of":
                    as_of = _parse_date(value, "as-of date")
            continue
        if low.startswith(("param:", "params:", "param=", "params=")):
            for key, value in _pairs(_body(line)):
                params[key] = value
            continue
        if low.startswith(("record:", "records:", "record=", "records=")):
            record = {}
            for key, value in _pairs(_body(line)):
                record[key] = value
            if record:
                records.append(record)
            continue
        if ":" not in line and "=" not in line:
            continue
        for key, value in _pairs(line):
            params.setdefault(key, value)
    if not seen:
        _fail("card lines are empty")
    if not entity:
        _fail("entity line is missing")
    if as_of is None:
        _fail("as-of date is missing")
    if not records:
        _fail("record lines are missing")
    return Brief(entity, as_of, params, records)


def _signature_candidates(brief):
    present = set(brief.params)
    for record in brief.records:
        present.update(record)
    return [task_id for task_id in TASK_IDS if REQUIRED[task_id] <= present]


def _parse_card(card):
    if not isinstance(card, dict):
        _fail("card must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("card must have only task_id and lines")
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        _fail("task id missing or unknown")
    lines = card.get("lines")
    if not isinstance(lines, list) or not lines:
        _fail("lines must be a non-empty array")
    for item in lines:
        if not isinstance(item, str):
            _fail("every line must be text")
    brief = _parse_brief(lines)
    if task_id not in _signature_candidates(brief):
        matches = _signature_candidates(brief)
        if matches:
            other = max(matches, key=lambda item: len(REQUIRED[item]))
            _fail("copied lines match " + other + " keys, set task_id to " + other)
        _fail("lines do not carry the keys for task_id " + task_id)
    return task_id, brief


def _parse_date(text, label="date"):
    raw = str(text).strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", raw):
        _fail(label + " is not a date")
    try:
        return date(int(raw[0:4]), int(raw[5:7]), int(raw[8:10]))
    except ValueError:
        _fail(label + " is not a date")


def _dec(text, label):
    try:
        value = Decimal(str(text).strip())
    except (InvalidOperation, ValueError):
        _fail(label + " is not a number")
    if not value.is_finite():
        _fail(label + " is not a number")
    return value


def _money(text, label):
    return _intq(_dec(text, label) * Decimal(100))


def _integer(text, label):
    value = _dec(text, label)
    if value != value.to_integral_value():
        _fail(label + " is not a whole number")
    return int(value)


def _need(record, key):
    if key not in record or str(record[key]).strip() == "":
        _fail("record field " + key + " is missing")
    return record[key]


def _yes(text):
    return str(text).strip().lower() in {"y", "yes", "true", "1"}


def _fixed(value, places):
    quantum = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quantum, ROUND_HALF_UP)
    if out == 0:
        out = out.copy_abs()
    return format(out, "f")


def _plain(value):
    out = Decimal(value).normalize()
    text = format(out, "f")
    return "0" if text in ("-0", "-0.0") else text


def _intq(value):
    return int(Decimal(value).quantize(Decimal(1), ROUND_HALF_UP))


def _out(task_id, brief, rows, totals, tie_out, identifiers):
    totals["records"] = len(brief.records)
    return {
        "task_id": task_id,
        "entity": brief.entity,
        "as_of": brief.as_of.isoformat(),
        ROWS_KEY[task_id]: rows,
        "totals": totals,
        "tie_out": tie_out,
        "proof": {"echo": dict(brief.params), "identifiers": identifiers},
    }


def _ids(task_id, rows):
    return [str(row[ID_FIELD[task_id]]) for row in rows]


def _solve_barbell(task_id, brief):
    target = _dec(brief.get("target"), "target")
    bar = _dec(brief.get("bar"), "bar")
    inventory = []
    for record in brief.records:
        plate = _dec(_need(record, "plate"), "plate")
        pairs = _integer(_need(record, "pairs"), "pairs")
        if plate <= 0 or pairs < 0:
            _fail("plate inventory is invalid")
        inventory.append((plate, pairs))
    gap = target - bar
    if gap < 0:
        _fail("target is below the bar weight")
    per_side = gap / 2
    remaining = per_side
    rows = []
    for plate, pairs in sorted(inventory, key=lambda item: -item[0]):
        use = min(pairs, int(remaining // plate))
        if use < 0:
            use = 0
        rows.append({"plate": _plain(plate), "per_side_count": use, "plate_count": use * 2})
        remaining -= plate * use
    if remaining != 0:
        _fail("target cannot be loaded exactly from the plate inventory")
    loaded = bar + 2 * sum((Decimal(row["plate"]) * row["per_side_count"] for row in rows), Decimal(0))
    totals = {
        "target_lb": _plain(target),
        "bar_lb": _plain(bar),
        "per_side_lb": _plain(per_side),
        "loaded_lb": _plain(loaded),
        "plates_used": sum(row["plate_count"] for row in rows),
        "denominations": len(rows),
    }
    tie_out = {
        "loaded_equals_target": loaded == target,
        "per_side_equals_half_gap": per_side == gap / 2,
        "inventory_respected": all(row["per_side_count"] <= pairs for row, (_, pairs) in zip(rows, sorted(inventory, key=lambda item: -item[0]))),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_bpm(task_id, brief):
    bpm = _dec(brief.get("bpm"), "bpm")
    if bpm <= 0:
        _fail("bpm must be positive")
    rows = []
    seen = set()
    for record in brief.records:
        note = _need(record, "note")
        if note in seen:
            _fail("note values are not unique")
        seen.add(note)
        kind = _norm_key(_need(record, "kind"))
        match = re.match(r"^1/(\d+)$", note)
        if not match or int(match.group(1)) not in (1, 2, 4, 8, 16, 32, 64):
            _fail("note value is unknown")
        denom = int(match.group(1))
        if kind == "straight":
            factor = Decimal(1)
        elif kind == "dotted":
            factor = Decimal(3) / 2
        elif kind == "triplet":
            factor = Decimal(2) / 3
        else:
            _fail("note kind is unknown")
        base = Decimal(240000) / bpm / denom
        ms = base * factor
        rows.append({"note": note, "kind": kind, "ms": _fixed(ms, 3), "hz": _fixed(1000 / ms, 6)})
    totals = {
        "bpm": _plain(bpm),
        "rows": len(rows),
        "slowest_ms": max(row["ms"] for row in rows),
        "fastest_ms": min(row["ms"] for row in rows),
    }
    tie_out = {
        "dotted_one_and_half": all(
            abs(Decimal(row["ms"]) - (Decimal(240000) / bpm / int(row["note"].split("/")[1])) * Decimal("1.5")) <= Decimal("0.001")
            for row in rows if row["kind"] == "dotted"
        ),
        "triplet_two_thirds": all(
            abs(Decimal(row["ms"]) - (Decimal(240000) / bpm / int(row["note"].split("/")[1])) * Decimal(2) / 3) <= Decimal("0.001")
            for row in rows if row["kind"] == "triplet"
        ),
        "ms_hz_inverse": all(abs(Decimal(row["ms"]) * Decimal(row["hz"]) - 1000) <= Decimal("0.01") for row in rows),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_car(task_id, brief):
    price = _money(brief.get("price"), "price")
    down = _money(brief.get("down"), "down payment")
    apr = _dec(brief.get("apr"), "apr")
    months = _integer(brief.get("months"), "months")
    residual_pct = _dec(brief.get("residual_pct"), "residual percent")
    money_factor = _dec(brief.get("money_factor"), "money factor")
    term = _integer(brief.get("term"), "term")
    if months <= 0 or term <= 0 or price <= 0:
        _fail("loan or lease term is invalid")
    principal = price - down
    if principal < 0:
        _fail("down payment exceeds price")
    rate = apr / Decimal(100) / Decimal(12)
    if rate == 0:
        payment = Decimal(principal) / months
    else:
        growth = (Decimal(1) + rate) ** months
        payment = Decimal(principal) * rate / (Decimal(1) - Decimal(1) / growth)
    loan_payment = _intq(payment)
    loan_total = down + loan_payment * months
    residual = _intq(Decimal(price) * residual_pct / Decimal(100))
    lease_payment = _intq(Decimal(price - residual) / term + Decimal(price + residual) * money_factor)
    rows = []
    for record in brief.records:
        rows.append({"fee": _need(record, "fee"), "amount_cents": _money(_need(record, "amount"), "fee amount")})
    fees = sum((row["amount_cents"] for row in rows), 0)
    lease_total = down + lease_payment * term + fees
    cheaper = "loan" if loan_total <= lease_total else "lease"
    totals = {
        "price_cents": price,
        "down_cents": down,
        "principal_cents": principal,
        "loan_payment_cents": loan_payment,
        "loan_total_cents": loan_total,
        "residual_cents": residual,
        "lease_payment_cents": lease_payment,
        "fees_cents": fees,
        "lease_total_cents": lease_total,
        "difference_cents": lease_total - loan_total,
        "cheaper": cheaper,
        "months": months,
        "term": term,
    }
    tie_out = {
        "loan_total_equals_down_plus_payments": loan_total == down + loan_payment * months,
        "lease_total_equals_components": lease_total == down + lease_payment * term + fees,
        "cheaper_is_lesser_total": cheaper == ("loan" if loan_total <= lease_total else "lease"),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _note_index(note, label):
    if note in SHARP_NOTES:
        return SHARP_NOTES.index(note)
    if note in FLAT_NOTES:
        return FLAT_NOTES.index(note)
    _fail(label + " is not a note")


def _key_tonic(text):
    raw = str(text).strip()
    if not re.match(r"^[A-G][#b]?$", raw):
        _fail("key is not a note")
    return raw


def _spell(index, flats):
    table = FLAT_NOTES if flats else SHARP_NOTES
    return table[index % 12]


def _chord_split(text):
    match = re.match(r"^([A-G][#b]?)([^/]*)(?:/([A-G][#b]?))?$", text)
    if not match:
        _fail("chord is not a chord symbol")
    return match.group(1), match.group(2), match.group(3)


def _solve_chord(task_id, brief):
    from_key = _key_tonic(brief.get("from_key", "source_key"))
    to_key = _key_tonic(brief.get("to_key", "target_key"))
    semitones = (_note_index(to_key, "target key") - _note_index(from_key, "source key")) % 12
    flats = to_key.endswith("b") or to_key == "F"
    rows = []
    seen = set()
    for record in brief.records:
        chord = str(_need(record, "chord")).strip()
        if chord in seen:
            _fail("chords are not unique")
        seen.add(chord)
        beat = _integer(_need(record, "beat"), "beat")
        root, quality, bass = _chord_split(chord)
        new_root = _spell(_note_index(root, "chord root") + semitones, flats)
        transposed = new_root + quality
        if bass:
            transposed += "/" + _spell(_note_index(bass, "slash bass") + semitones, flats)
        rows.append({"beat": beat, "chord": chord, "root": root, "transposed": transposed})
    totals = {
        "semitones": semitones,
        "from_key": from_key,
        "to_key": to_key,
        "chords": len(rows),
        "changed": sum(1 for row in rows if row["transposed"] != row["chord"]),
    }
    tie_out = {
        "semitone_shift_constant": all(
            (_note_index(row["root"], "root") + semitones) % 12
            == _note_index(_chord_split(row["transposed"])[0], "root")
            for row in rows
        ),
        "quality_preserved": all(_chord_split(row["transposed"])[1] == _chord_split(row["chord"])[1] for row in rows),
        "slash_bass_preserved": all((_chord_split(row["transposed"])[2] is not None) == (_chord_split(row["chord"])[2] is not None) for row in rows),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_shadow(task_id, brief):
    target = _dec(brief.get("target_hours"), "target hours")
    rows = []
    categories = {}
    supervisors = {}
    seen_dates = set()
    for record in brief.records:
        moment = _parse_date(_need(record, "date"), "activity date")
        stamp = moment.isoformat()
        if stamp in seen_dates:
            _fail("activity dates are not unique")
        seen_dates.add(stamp)
        activity = _need(record, "activity")
        supervisor = _need(record, "supervisor")
        hours = _dec(_need(record, "hours"), "hours")
        if hours < 0:
            _fail("hours must not be negative")
        rows.append({
            "date": stamp,
            "activity": activity,
            "specialty": _need(record, "specialty"),
            "hours": _fixed(hours, 2),
            "supervisor": supervisor,
        })
        categories[activity] = categories.get(activity, Decimal(0)) + hours
        supervisors[supervisor] = supervisors.get(supervisor, Decimal(0)) + hours
    total = sum((Decimal(row["hours"]) for row in rows), Decimal(0))
    totals = {
        "target_hours": _plain(target),
        "total_hours": _fixed(total, 2),
        "remaining_hours": _fixed(max(Decimal(0), target - total), 2),
        "category_hours": {key: _fixed(value, 2) for key, value in sorted(categories.items())},
        "supervisor_hours": {key: _fixed(value, 2) for key, value in sorted(supervisors.items())},
    }
    tie_out = {
        "category_sum_equals_total": sum((Decimal(value) for value in totals["category_hours"].values()), Decimal(0)) == total,
        "supervisor_sum_equals_total": sum((Decimal(value) for value in totals["supervisor_hours"].values()), Decimal(0)) == total,
        "remaining_matches": Decimal(totals["remaining_hours"]) == max(Decimal(0), target - total),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_coffee(task_id, brief):
    ratio = _dec(brief.get("ratio"), "ratio")
    cup = _dec(brief.get("cup_ml"), "cup size")
    bloom_mult = _dec(brief.get("bloom_mult"), "bloom multiplier")
    if ratio <= 0 or cup <= 0 or bloom_mult < 0:
        _fail("brew parameters are invalid")
    dose = cup / ratio
    total_water = cup + 2 * dose
    bloom = dose * bloom_mult
    remaining = total_water - bloom
    if remaining < 0:
        _fail("bloom water exceeds total water")
    rows = []
    fractions = Decimal(0)
    poured = Decimal(0)
    cumulative = bloom
    for index, record in enumerate(brief.records, start=1):
        pour = _integer(_need(record, "pour"), "pour number")
        if pour != index:
            _fail("pour numbers are not sequential")
        fraction = _dec(_need(record, "fraction"), "pour fraction")
        if fraction < 0 or fraction > 1:
            _fail("pour fraction is out of range")
        water = remaining * fraction
        cumulative += water
        fractions += fraction
        poured += water
        rows.append({
            "pour": pour,
            "fraction": _plain(fraction),
            "water_ml": _fixed(water, 2),
            "cumulative_ml": _fixed(cumulative, 2),
        })
    if abs(fractions - 1) > Decimal("0.0001"):
        _fail("pour fractions do not sum to one")
    totals = {
        "dose_g": _fixed(dose, 2),
        "bloom_ml": _fixed(bloom, 2),
        "total_water_ml": _fixed(total_water, 2),
        "yield_ml": _fixed(cup, 2),
        "retention_ml": _fixed(2 * dose, 2),
        "pours": len(rows),
    }
    tie_out = {
        "fractions_sum_one": abs(fractions - 1) <= Decimal("0.0001"),
        "pours_sum_remaining": abs(poured - remaining) <= Decimal("0.01"),
        "retention_equals_two_doses": abs(Decimal(totals["retention_ml"]) - 2 * dose) <= Decimal("0.01"),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_college(task_id, brief):
    years = _integer(brief.get("years"), "years")
    if years <= 0:
        _fail("years must be positive")
    rows = []
    for record in brief.records:
        tuition = _money(_need(record, "tuition"), "tuition")
        grant = _money(_need(record, "grant"), "grant")
        work = _money(_need(record, "work_study"), "work study")
        loans = _money(_need(record, "loan_sub"), "subsidized loan") + _money(_need(record, "loan_unsub"), "unsubsidized loan")
        free_aid = grant + work
        net = tuition - free_aid
        rows.append({
            "school": _need(record, "school"),
            "tuition_cents": tuition,
            "free_aid_cents": free_aid,
            "loans_cents": loans,
            "net_cents": net,
            "debt_4yr_cents": loans * years,
            "net_4yr_cents": net * years,
        })
    rows.sort(key=lambda row: (row["net_cents"], row["school"]))
    cheapest = rows[0]["school"]
    totals = {
        "schools": len(rows),
        "years": years,
        "cheapest": cheapest,
        "min_net_cents": min(row["net_cents"] for row in rows),
        "max_debt_cents": max(row["debt_4yr_cents"] for row in rows),
        "total_debt_cents": sum((row["debt_4yr_cents"] for row in rows), 0),
    }
    tie_out = {
        "net_plus_aid_equals_tuition": all(row["net_cents"] + row["free_aid_cents"] == row["tuition_cents"] for row in rows),
        "debt_equals_loans_times_years": all(row["debt_4yr_cents"] == row["loans_cents"] * years for row in rows),
        "cheapest_is_min_net": cheapest == min(rows, key=lambda row: (row["net_cents"], row["school"]))["school"],
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_custody(task_id, brief):
    year = _integer(brief.get("year"), "year")
    day_name = str(brief.get("exchange_day")).strip()
    start_parent = str(brief.get("start_parent")).strip().upper()
    if year < 1900 or year > 2200:
        _fail("year is out of range")
    if day_name not in WEEKDAYS:
        _fail("exchange day is not a weekday")
    if start_parent not in {"A", "B"}:
        _fail("start parent must be A or B")
    first = date(year, 1, 1)
    last = date(year, 12, 31)
    total_days = (last - first).days + 1
    first_week = first.isocalendar()[1]
    other = "B" if start_parent == "A" else "A"
    holidays = []
    for record in brief.records:
        start = _parse_date(_need(record, "start"), "holiday start")
        end = _parse_date(_need(record, "end"), "holiday end")
        if end < start or start.year != year or end.year != year:
            _fail("holiday range is outside the year")
        parent = str(_need(record, "parent")).strip().upper()
        if parent not in {"A", "B"}:
            _fail("holiday parent must be A or B")
        holidays.append((start, end, _need(record, "holiday"), parent))
    holidays.sort(key=lambda item: item[0])
    for left, right in zip(holidays, holidays[1:]):
        if left[1] >= right[0]:
            _fail("holiday ranges overlap")
    override = {}
    holiday_rows = []
    for start, end, name, parent in holidays:
        nights = (end - start).days + 1
        for offset in range(nights):
            override[(start.toordinal() + offset) - first.toordinal()] = parent
        holiday_rows.append({"holiday": name, "start": start.isoformat(), "end": end.isoformat(), "parent": parent, "nights": nights})
    owners = []
    for offset in range(total_days):
        moment = date.fromordinal(first.toordinal() + offset)
        parity = (moment.isocalendar()[1] - first_week) % 2
        owners.append(start_parent if parity == 0 else other)
    for offset, parent in override.items():
        owners[offset] = parent
    a_nights = owners.count("A")
    b_nights = owners.count("B")
    transitions = sum(1 for index in range(1, total_days) if owners[index] != owners[index - 1])
    totals = {
        "year_days": total_days,
        "parent_a_nights": a_nights,
        "parent_b_nights": b_nights,
        "holiday_nights": sum(row["nights"] for row in holiday_rows),
        "exchange_count": transitions,
        "start_parent": start_parent,
        "exchange_day": day_name,
    }
    tie_out = {
        "nights_sum_year": a_nights + b_nights == total_days,
        "holiday_ranges_disjoint": all(left[1] < right[0] for left, right in zip(holidays, holidays[1:])),
        "exchange_count_matches": transitions == sum(1 for index in range(1, total_days) if owners[index] != owners[index - 1]),
    }
    return _out(task_id, brief, holiday_rows, totals, tie_out, _ids(task_id, holiday_rows))


def _solve_ftp(task_id, brief):
    lthr = _integer(brief.get("lthr"), "lthr")
    weight = _dec(brief.get("weight_kg"), "weight")
    protocol = brief.get("protocol")
    if len(brief.records) != 1:
        _fail("exactly one test record is required")
    record = brief.records[0]
    watts = _integer(_need(record, "watts"), "test watts")
    hr = _integer(_need(record, "hr"), "test heart rate")
    if lthr <= 0 or weight <= 0 or watts <= 0:
        _fail("test values are invalid")
    ftp = _intq(Decimal("0.95") * watts)
    names = ("active recovery", "endurance", "tempo", "threshold", "vo2max", "anaerobic", "neuromuscular")
    ceilings = (55, 75, 90, 105, 120, 150, None)
    rows = []
    prev_w = -1
    prev_hr = -1
    for index, (name, ceiling) in enumerate(zip(names, ceilings)):
        low_w = prev_w + 1
        high_w = None if ceiling is None else int((Decimal(ftp) * ceiling / 100).to_integral_value(rounding=ROUND_FLOOR))
        low_hr = prev_hr + 1
        high_hr = None if ceiling is None else int((Decimal(lthr) * ceiling / 100).to_integral_value(rounding=ROUND_FLOOR))
        if high_w is not None and (high_w < low_w or high_hr < low_hr):
            _fail("zone bounds are not contiguous")
        rows.append({
            "zone": "Z" + str(index + 1),
            "name": name,
            "low_w": low_w,
            "high_w": high_w,
            "low_hr": low_hr,
            "high_hr": high_hr,
            "open_ended": high_w is None,
        })
        prev_w = high_w if high_w is not None else low_w
        prev_hr = high_hr if high_hr is not None else low_hr
    totals = {
        "ftp_w": ftp,
        "watts_kg": _fixed(Decimal(ftp) / weight, 2),
        "lthr": lthr,
        "test_watts": watts,
        "test_hr": hr,
        "zones": len(rows),
        "protocol": protocol,
    }
    tie_out = {
        "zones_contiguous": all(
            row["low_w"] == (0 if index == 0 else rows[index - 1]["high_w"] + 1) for index, row in enumerate(rows)
        ),
        "zone7_open": rows[-1]["open_ended"] is True and rows[-1]["high_w"] is None,
        "ftp_is_95pct": ftp == _intq(Decimal("0.95") * watts),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_elo(task_id, brief):
    k_factor = _integer(brief.get("k_factor"), "k factor")
    start = _integer(brief.get("start_rating"), "start rating")
    if k_factor <= 0:
        _fail("k factor must be positive")
    ratings = {}
    rows = []
    for index, record in enumerate(brief.records, start=1):
        white = _need(record, "white")
        black = _need(record, "black")
        if white == black:
            _fail("a player cannot face themselves")
        for name in (white, black):
            if name not in ratings:
                ratings[name] = start
        score = _dec(_need(record, "score"), "score")
        if score not in (Decimal(0), Decimal("0.5"), Decimal(1)):
            _fail("score must be 0, 0.5 or 1")
        expected = 1.0 / (1.0 + 10.0 ** ((ratings[black] - ratings[white]) / 400.0))
        delta = _intq(Decimal(str(k_factor * (float(score) - expected))))
        ra = ratings[white]
        rb = ratings[black]
        ratings[white] = ra + delta
        ratings[black] = rb - delta
        rows.append({
            "round": index,
            "match": _need(record, "match"),
            "white": white,
            "black": black,
            "score": _plain(score),
            "white_delta": delta,
            "black_delta": -delta,
            "white_after": ratings[white],
            "black_after": ratings[black],
        })
    top = max(ratings.items(), key=lambda item: (item[1], item[0]))
    totals = {
        "players": len(ratings),
        "matches": len(rows),
        "rating_sum_before": start * len(ratings),
        "rating_sum_after": sum(ratings.values()),
        "top_player": top[0],
    }
    tie_out = {
        "deltas_sum_zero": sum(row["white_delta"] + row["black_delta"] for row in rows) == 0,
        "ratings_conserved": totals["rating_sum_before"] == totals["rating_sum_after"],
        "pair_offsets_zero": all(row["white_delta"] == -row["black_delta"] for row in rows),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_setlist(task_id, brief):
    slot = _integer(brief.get("slot_seconds"), "slot seconds")
    transition = _integer(brief.get("transition"), "transition seconds")
    if slot <= 0 or transition < 0:
        _fail("slot parameters are invalid")
    rows = []
    total = 0
    changes = 0
    previous = None
    songs = set()
    for record in brief.records:
        song = _need(record, "song")
        if song in songs:
            _fail("setlist repeats a song")
        songs.add(song)
        seconds = _integer(_need(record, "seconds"), "song seconds")
        tuning = _need(record, "tuning")
        if seconds <= 0:
            _fail("song length must be positive")
        penalty = 60 if previous is not None and tuning != previous else 0
        if penalty:
            changes += 1
        cost = seconds + transition + penalty
        total += cost
        rows.append({
            "song": song,
            "seconds": seconds,
            "tuning": tuning,
            "change_penalty": penalty,
            "cumulative_seconds": total,
        })
        previous = tuning
    if total > slot:
        _fail("setlist exceeds the slot duration")
    totals = {
        "slot_seconds": slot,
        "transition_seconds": transition,
        "total_seconds": total,
        "remaining_seconds": slot - total,
        "songs": len(rows),
        "tuning_changes": changes,
    }
    tie_out = {
        "unique_songs": len(songs) == len(rows),
        "fits_slot": total <= slot,
        "cumulative_matches_total": rows[-1]["cumulative_seconds"] == total,
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_grad(task_id, brief):
    budget = _money(brief.get("fee_budget"), "fee budget")
    rows = []
    seen = set()
    for record in brief.records:
        school = _need(record, "school")
        if school in seen:
            _fail("application schools are not unique")
        seen.add(school)
        rows.append({
            "school": school,
            "deadline": _parse_date(_need(record, "deadline"), "deadline").isoformat(),
            "fee_cents": _money(_need(record, "fee"), "application fee"),
            "essays": _integer(_need(record, "essays"), "essay count"),
            "lors": _integer(_need(record, "lors"), "letter count"),
        })
    rows.sort(key=lambda row: (row["deadline"], row["school"]))
    fees = sum((row["fee_cents"] for row in rows), 0)
    totals = {
        "applications": len(rows),
        "fee_budget_cents": budget,
        "fee_total_cents": fees,
        "budget_ok": fees <= budget,
        "essay_total": sum(row["essays"] for row in rows),
        "lor_total": sum(row["lors"] for row in rows),
    }
    tie_out = {
        "fee_sum_matches": fees == sum(row["fee_cents"] for row in rows),
        "chronological_order": all(rows[index]["deadline"] <= rows[index + 1]["deadline"] for index in range(len(rows) - 1)),
        "budget_matches": totals["budget_ok"] == (fees <= budget),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_chirp(task_id, brief):
    band = str(brief.get("band")).strip()
    if band not in BANDS:
        _fail("band is unknown")
    low, high = BANDS[band]
    rows = []
    seen = set()
    for index, record in enumerate(brief.records, start=1):
        callsign = _need(record, "callsign")
        if callsign in seen:
            _fail("callsigns are not unique")
        seen.add(callsign)
        freq = _dec(_need(record, "freq"), "frequency")
        duplex = str(_need(record, "duplex")).strip().lower()
        offset = _dec(_need(record, "offset"), "offset")
        tone = str(_need(record, "tone")).strip()
        if duplex not in {"simplex", "plus", "minus"}:
            _fail("duplex is unknown")
        if tone != "none" and tone not in CTCSS:
            _fail("tone is not a standard ctcss value")
        if duplex == "plus":
            tx = freq + offset
        elif duplex == "minus":
            tx = freq - offset
        else:
            tx = freq
        valid = low <= freq <= high and low <= tx <= high and (tone == "none" or tone in CTCSS)
        rows.append({
            "channel": index,
            "callsign": callsign,
            "freq_mhz": _fixed(freq, 3),
            "duplex": duplex,
            "offset_mhz": _fixed(offset, 3),
            "tone": "none" if tone == "none" else _plain(Decimal(tone)),
            "tx_mhz": _fixed(tx, 3),
            "valid": valid,
        })
    totals = {
        "band": band,
        "repeaters": len(rows),
        "valid_count": sum(1 for row in rows if row["valid"]),
        "invalid_count": sum(1 for row in rows if not row["valid"]),
        "band_low_mhz": _plain(low),
        "band_high_mhz": _plain(high),
    }
    tie_out = {
        "channels_sequential": all(row["channel"] == index for index, row in enumerate(rows, start=1)),
        "tx_offset_applied": all(
            abs(Decimal(row["tx_mhz"]) - (Decimal(row["freq_mhz"]) + (Decimal(row["offset_mhz"]) if row["duplex"] == "plus" else -Decimal(row["offset_mhz"]) if row["duplex"] == "minus" else Decimal(0)))) <= Decimal("0.001")
            for row in rows
        ),
        "valid_plus_invalid_equals_rows": totals["valid_count"] + totals["invalid_count"] == len(rows),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_homebrew(task_id, brief):
    og = _dec(brief.get("og"), "og")
    fg = _dec(brief.get("fg"), "fg")
    batch = _dec(brief.get("batch_l"), "batch size")
    if batch <= 0 or og <= 0 or fg <= 0:
        _fail("gravity or batch size is invalid")
    abv = (og - fg) * Decimal("131.25")
    rows = []
    ibu_total = 0.0
    mcu_total = 0.0
    grain_kg = Decimal(0)
    hop_grams = 0
    for record in brief.records:
        kind = _norm_key(_need(record, "kind"))
        name = _need(record, "name")
        if kind == "grain":
            kg = _dec(_need(record, "kg"), "grain weight")
            lovibond = _dec(_need(record, "lovibond"), "lovibond")
            mcu = float(lovibond) * float(kg) * 2.20462 / (float(batch) * 0.264172)
            mcu_total += mcu
            grain_kg += kg
            rows.append({"kind": "grain", "name": name, "kg": _plain(kg), "lovibond": _plain(lovibond), "mcu": _fixed(mcu, 2)})
        elif kind == "hop":
            grams = _integer(_need(record, "grams"), "hop grams")
            minutes = _integer(_need(record, "minutes"), "boil minutes")
            alpha = _dec(_need(record, "alpha"), "alpha acid")
            utilization = 1.65 * (0.000125 ** (float(og) - 1.0)) * (1 - math.exp(-0.04 * minutes)) / 4.15
            ibu = float(alpha) / 100 * grams * 1000 * utilization / float(batch)
            ibu_total += ibu
            hop_grams += grams
            rows.append({"kind": "hop", "name": name, "grams": grams, "minutes": minutes, "alpha": _plain(alpha), "ibu": _fixed(ibu, 2)})
        else:
            _fail("ingredient kind is unknown")
    srm = 1.4922 * (mcu_total ** 0.6859) if mcu_total > 0 else 0.0
    totals = {
        "og": _plain(og),
        "fg": _plain(fg),
        "batch_l": _plain(batch),
        "abv_pct": _fixed(abv, 2),
        "ibu": _fixed(ibu_total, 2),
        "srm": _fixed(srm, 2),
        "grain_kg": _fixed(grain_kg, 2),
        "hop_grams": hop_grams,
    }
    tie_out = {
        "abv_from_gravity": abs(Decimal(totals["abv_pct"]) - abv) <= Decimal("0.01"),
        "ibu_from_hops": abs(float(totals["ibu"]) - ibu_total) <= 0.01,
        "srm_from_grains": abs(float(totals["srm"]) - srm) <= 0.01,
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_hsa(task_id, brief):
    opening = _integer(brief.get("opening_cents"), "opening balance")
    contributed = _integer(brief.get("contributed_cents"), "contributed balance")
    qualified_terms = {"medical", "dental", "vision", "prescription"}
    rows = []
    qualified = 0
    ineligible = 0
    reimbursed = 0
    seen = set()
    for record in brief.records:
        receipt = _need(record, "receipt")
        if receipt in seen:
            _fail("receipt identifiers are not unique")
        seen.add(receipt)
        amount = _money(_need(record, "amount"), "receipt amount")
        category = _norm_key(_need(record, "category"))
        is_qualified = category in qualified_terms
        was_reimbursed = _yes(_need(record, "reimbursed"))
        claimable = amount if is_qualified and not was_reimbursed else 0
        if is_qualified:
            qualified += amount
            if was_reimbursed:
                reimbursed += amount
        else:
            ineligible += amount
        rows.append({
            "receipt": receipt,
            "date": _parse_date(_need(record, "date"), "receipt date").isoformat(),
            "amount_cents": amount,
            "category": category,
            "eligible": is_qualified and not was_reimbursed,
            "claimable_cents": claimable,
        })
    total = qualified + ineligible
    claimable_total = qualified - reimbursed
    totals = {
        "opening_cents": opening,
        "contributed_cents": contributed,
        "total_cents": total,
        "qualified_cents": qualified,
        "ineligible_cents": ineligible,
        "reimbursed_cents": reimbursed,
        "claimable_cents": claimable_total,
        "balance_cents": opening + contributed - reimbursed,
    }
    tie_out = {
        "qualified_plus_ineligible_equals_total": qualified + ineligible == total,
        "claimable_equals_qualified_minus_reimbursed": claimable_total == qualified - reimbursed,
        "balance_ties": opening + contributed - reimbursed == totals["balance_cents"],
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_knit(task_id, brief):
    pattern_st = _dec(brief.get("pattern_st"), "pattern stitches")
    pattern_rows = _dec(brief.get("pattern_rows"), "pattern rows")
    swatch_st = _dec(brief.get("swatch_st"), "swatch stitches")
    swatch_rows = _dec(brief.get("swatch_rows"), "swatch rows")
    repeat = _integer(brief.get("repeat"), "repeat")
    stitch_cm = _dec(brief.get("stitch_cm"), "stitch length")
    skein_m = _dec(brief.get("skein_m"), "skein length")
    if min(pattern_st, pattern_rows, swatch_st, swatch_rows, stitch_cm, skein_m) <= 0 or repeat <= 0:
        _fail("gauge or yarn parameters are invalid")
    rows = []
    seen = set()
    for record in brief.records:
        piece = _need(record, "piece")
        if piece in seen:
            _fail("piece names are not unique")
        seen.add(piece)
        width = _dec(_need(record, "width_cm"), "piece width")
        length = _dec(_need(record, "length_cm"), "piece length")
        raw = width / 10 * swatch_st
        cast_on = int((raw / repeat).to_integral_value(rounding=ROUND_CEILING)) * repeat
        rows_needed = int((length / 10 * swatch_rows).to_integral_value(rounding=ROUND_CEILING))
        yarn_m = Decimal(cast_on * rows_needed) * stitch_cm / 100
        skeins = int((yarn_m / skein_m).to_integral_value(rounding=ROUND_CEILING))
        rows.append({
            "piece": piece,
            "width_cm": _plain(width),
            "length_cm": _plain(length),
            "cast_on": cast_on,
            "rows": rows_needed,
            "yarn_m": _fixed(yarn_m, 2),
            "skeins": skeins,
        })
    totals = {
        "pieces": len(rows),
        "total_skeins": sum(row["skeins"] for row in rows),
        "gauge_shift_pct": _fixed((swatch_st - pattern_st) / pattern_st * 100, 2),
        "pattern_st": _plain(pattern_st),
        "swatch_st": _plain(swatch_st),
        "repeat": repeat,
    }
    tie_out = {
        "cast_on_multiple_of_repeat": all(row["cast_on"] % repeat == 0 for row in rows),
        "yarn_covers_rows": all(abs(Decimal(row["yarn_m"]) * 100 / (row["cast_on"] * row["rows"]) - stitch_cm) <= Decimal("0.01") for row in rows),
        "gauge_reported": abs(Decimal(totals["gauge_shift_pct"]) - (swatch_st - pattern_st) / pattern_st * 100) <= Decimal("0.01"),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_league(task_id, brief):
    points_win = _integer(brief.get("points_win"), "win points")
    points_draw = _integer(brief.get("points_draw"), "draw points")
    table = {}
    matches = 0

    def _team(name):
        if name not in table:
            table[name] = {"team": name, "played": 0, "wins": 0, "draws": 0, "losses": 0, "gf": 0, "ga": 0, "points": 0}
        return table[name]

    for record in brief.records:
        home = _need(record, "home")
        away = _need(record, "away")
        if home == away:
            _fail("a team cannot play itself")
        hg = _integer(_need(record, "home_goals"), "home goals")
        ag = _integer(_need(record, "away_goals"), "away goals")
        if hg < 0 or ag < 0:
            _fail("goals must not be negative")
        matches += 1
        h = _team(home)
        a = _team(away)
        h["played"] += 1
        a["played"] += 1
        h["gf"] += hg
        h["ga"] += ag
        a["gf"] += ag
        a["ga"] += hg
        if hg > ag:
            h["wins"] += 1
            h["points"] += points_win
            a["losses"] += 1
        elif hg < ag:
            a["wins"] += 1
            a["points"] += points_win
            h["losses"] += 1
        else:
            h["draws"] += 1
            a["draws"] += 1
            h["points"] += points_draw
            a["points"] += points_draw
    rows = list(table.values())
    for row in rows:
        row["gd"] = row["gf"] - row["ga"]
    rows.sort(key=lambda row: (-row["points"], -row["gd"], -row["gf"], row["team"]))
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    totals = {
        "teams": len(rows),
        "matches": matches,
        "total_gf": sum(row["gf"] for row in rows),
        "total_ga": sum(row["ga"] for row in rows),
        "points_awarded": sum(row["points"] for row in rows),
        "zero_sum": sum(row["gf"] for row in rows) == sum(row["ga"] for row in rows),
    }
    tie_out = {
        "gf_equals_ga": totals["total_gf"] == totals["total_ga"],
        "points_awarded_matches": totals["points_awarded"] == sum(row["wins"] for row in rows) * points_win + sum(row["draws"] for row in rows) * points_draw,
        "every_match_counted": sum(row["played"] for row in rows) == matches * 2,
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_mcat(task_id, brief):
    total_questions = _integer(brief.get("total_questions"), "total questions")
    if total_questions <= 0:
        _fail("total questions must be positive")
    rows = []
    seen = set()
    sections = {}
    misses = 0
    for record in brief.records:
        row_id = _need(record, "row")
        if row_id in seen:
            _fail("row identifiers are not unique")
        seen.add(row_id)
        section = str(_need(record, "section")).strip()
        if section not in SECTIONS:
            _fail("mcat section is unknown")
        count = _integer(_need(record, "count"), "miss count")
        if count < 0:
            _fail("miss count must not be negative")
        misses += count
        sections[section] = sections.get(section, 0) + count
        rows.append({
            "row": row_id,
            "section": section,
            "topic": _need(record, "topic"),
            "error_type": _need(record, "error_type"),
            "count": count,
        })
    if misses > total_questions:
        _fail("misses exceed total questions")
    for row in rows:
        row["share_pct"] = _fixed(Decimal(row["count"]) / Decimal(misses) * 100, 2) if misses else "0.00"
    rows.sort(key=lambda row: (-row["count"], row["section"], row["row"]))
    accuracy = Decimal(total_questions - misses) / Decimal(total_questions) * 100
    top = max(sections.items(), key=lambda item: (item[1], item[0])) if sections else ("", 0)
    totals = {
        "total_questions": total_questions,
        "misses": misses,
        "accuracy_pct": _fixed(accuracy, 2),
        "miss_rate_pct": _fixed(Decimal(misses) / Decimal(total_questions) * 100, 2),
        "section_counts": {key: sections[key] for key in sorted(sections)},
        "top_section": top[0],
    }
    tie_out = {
        "section_counts_sum": sum(sections.values()) == misses,
        "shares_basis": abs(sum(Decimal(row["share_pct"]) for row in rows) - Decimal(100)) <= Decimal("0.05") if misses else True,
        "accuracy_complement": abs(accuracy + Decimal(misses) / Decimal(total_questions) * 100 - 100) <= Decimal("0.01"),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_nanny(task_id, brief):
    rate = _dec(brief.get("hourly_rate"), "hourly rate")
    fica_pct = _dec(brief.get("fica_pct"), "fica percent")
    threshold = _money(brief.get("threshold"), "schedule h threshold")
    if rate <= 0 or fica_pct < 0:
        _fail("pay parameters are invalid")
    rows = []
    seen = set()
    total_hours = Decimal(0)
    gross_total = 0
    for record in brief.records:
        week = _need(record, "week")
        if week in seen:
            _fail("weeks are not unique")
        seen.add(week)
        hours = _dec(_need(record, "hours"), "hours")
        if hours < 0:
            _fail("hours must not be negative")
        regular_hours = min(Decimal(40), hours)
        overtime_hours = max(Decimal(0), hours - 40)
        regular_pay = _intq(regular_hours * rate * 100)
        overtime_pay = _intq(overtime_hours * rate * Decimal("1.5") * 100)
        gross = regular_pay + overtime_pay
        total_hours += hours
        gross_total += gross
        rows.append({
            "week": week,
            "hours": _fixed(hours, 2),
            "regular_pay_cents": regular_pay,
            "overtime_pay_cents": overtime_pay,
            "gross_cents": gross,
        })
    fica = _intq(Decimal(gross_total) * fica_pct / 100)
    totals = {
        "weeks": len(rows),
        "total_hours": _fixed(total_hours, 2),
        "gross_cents": gross_total,
        "fica_cents": fica,
        "employer_fica_cents": fica,
        "total_cost_cents": gross_total + fica,
        "threshold_cents": threshold,
        "schedule_h_required": gross_total >= threshold,
    }
    tie_out = {
        "regular_plus_ot_equals_gross": all(row["regular_pay_cents"] + row["overtime_pay_cents"] == row["gross_cents"] for row in rows),
        "fica_matches_rate": fica == _intq(Decimal(gross_total) * fica_pct / 100),
        "threshold_matches": totals["schedule_h_required"] == (gross_total >= threshold),
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))


def _solve_photo(task_id, brief):
    aperture = _dec(brief.get("aperture"), "aperture")
    shutter = _dec(brief.get("shutter"), "shutter")
    iso = _dec(brief.get("iso"), "iso")
    nd_stops = _dec(brief.get("nd_stops"), "nd stops")
    if min(aperture, shutter, iso) <= 0:
        _fail("exposure values must be positive")
    base_ev = math.log2(float(aperture) ** 2 / float(shutter)) - math.log2(float(iso) / 100.0) + float(nd_stops)
    rows = []
    seen = set()
    for record in brief.records:
        slot = _need(record, "slot")
        if slot in seen:
            _fail("combination slots are not unique")
        seen.add(slot)
        axis = _norm_key(_need(record, "axis"))
        delta = _integer(_need(record, "delta"), "delta stops")
        if axis == "aperture":
            new_aperture = aperture * _dec(str(2 ** (delta / 2)), "aperture shift")
            new_shutter = shutter * _dec(str(2 ** delta), "shutter shift")
            new_iso = iso
        elif axis == "shutter":
            new_aperture = aperture * _dec(str(2 ** (delta / 2)), "aperture shift")
            new_shutter = shutter * _dec(str(2 ** delta), "shutter shift")
            new_iso = iso
        elif axis == "iso":
            new_aperture = aperture
            new_shutter = shutter / _dec(str(2 ** delta), "shutter shift")
            new_iso = iso * _dec(str(2 ** delta), "iso shift")
        else:
            _fail("exposure axis is unknown")
        ev = math.log2(float(new_aperture) ** 2 / float(new_shutter)) - math.log2(float(new_iso) / 100.0) + float(nd_stops)
        rows.append({
            "slot": slot,
            "axis": axis,
            "delta": delta,
            "aperture": _fixed(new_aperture, 2),
            "shutter": _fixed(new_shutter, 6),
            "iso": _fixed(new_iso, 2),
            "ev100": _fixed(ev, 2),
        })
    totals = {
        "aperture": _plain(aperture),
        "shutter": _fixed(shutter, 6),
        "iso": _plain(iso),
        "nd_stops": _plain(nd_stops),
        "base_ev100": _fixed(base_ev, 2),
        "combinations": len(rows),
    }
    tie_out = {
        "ev_preserved": all(abs(math.log2(float(Decimal(row["aperture"])) ** 2 / float(Decimal(row["shutter"]))) - math.log2(float(Decimal(row["iso"])) / 100.0) + float(nd_stops) - base_ev) <= 0.01 for row in rows),
        "nd_applied": Decimal(totals["nd_stops"]) == nd_stops,
        "base_ev_ties": abs(float(totals["base_ev100"]) - base_ev) <= 0.01,
    }
    return _out(task_id, brief, rows, totals, tie_out, _ids(task_id, rows))



SOLVERS = {
    "barbell-plate-loading": _solve_barbell,
    "bpm-delay-ms-table": _solve_bpm,
    "car-buy-vs-lease-tco": _solve_car,
    "chord-chart-transpose": _solve_chord,
    "clinical-shadowing-hours": _solve_shadow,
    "coffee-brew-ratio-calc": _solve_coffee,
    "college-aid-offer-compare": _solve_college,
    "custody-holiday-calendar": _solve_custody,
    "cycling-ftp-power-zones": _solve_ftp,
    "elo-rating-batch-update": _solve_elo,
    "gig-setlist-time-fit": _solve_setlist,
    "grad-school-app-tracker": _solve_grad,
    "ham-chirp-repeater-csv": _solve_chirp,
    "homebrew-abv-ibu-calc": _solve_homebrew,
    "hsa-receipt-vault-ledger": _solve_hsa,
    "knitting-gauge-scaler": _solve_knit,
    "league-standings-calc": _solve_league,
    "mcat-error-log-analytics": _solve_mcat,
    "nanny-tax-hours-sched-h": _solve_nanny,
    "photo-exposure-ev-table": _solve_photo,
}

FIX_JSON = "FIX: output must be valid JSON"
FIX_OBJECT = "FIX: output must be one JSON object"
FIX_TASK = "FIX: task id missing or unknown"
FIX_SIGNATURE = "FIX: task id does not match the input key signature"
FIX_ENTITY = "FIX: entity does not copy the input header"
FIX_DATE = "FIX: as_of does not copy the input header"
FIX_COUNT = "FIX: record count does not match the input record lines"
FIX_ROWS = "FIX: row identifiers do not copy the input record lines"
FIX_ECHO = "FIX: copied parameter values do not match the input"
FIX_PROOF = "FIX: proof section missing or malformed"
FIX_TIE = "FIX: tie flag is not true"
FIX_SHAPE = "FIX: result shape is invalid"
FIX_SUM = "FIX: arithmetic tie failed"
FIX_INPUT = "FIX: input header could not be read"
FIX_CASE = "FIX: case must be a JSON object"
FIX_CASE_TASK = "FIX: case task id differs"
FIX_EXPECTED = "FIX: result differs from expected"
FIX_EXPECTED_MISSING = "FIX: expected result is missing"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _num(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _problem(problems, message):
    if message not in problems:
        problems.append(message)


def parse_brief(text):
    try:
        return _parse_brief(str(text).splitlines())
    except (SkillError, ValueError, TypeError):
        return None


def _equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if isinstance(left, dict):
        if not isinstance(right, dict) or set(left) != set(right):
            return False
        return all(_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        if not isinstance(right, list) or len(left) != len(right):
            return False
        return all(_equal(a, b) for a, b in zip(left, right))
    if isinstance(left, float) or isinstance(right, float):
        return False
    return type(left) is type(right) and left == right


def _row_ids(task_id, rows):
    field = ID_FIELD[task_id]
    out = []
    for row in rows:
        if not isinstance(row, dict):
            return None
        out.append(str(row.get(field, "")))
    return out


def check_grounding(brief, case_input, obj, task_id, derived):
    problems = []
    if obj.get("entity") != brief.entity or not _text(obj.get("entity")):
        _problem(problems, FIX_ENTITY)
    if obj.get("as_of") != brief.as_of.isoformat():
        _problem(problems, FIX_DATE)
    if brief.entity not in case_input:
        _problem(problems, FIX_ENTITY)
    if brief.as_of.isoformat() not in case_input:
        _problem(problems, FIX_DATE)
    totals = obj.get("totals")
    if not isinstance(totals, dict) or totals.get("records") != len(brief.records):
        _problem(problems, FIX_COUNT)
    proof = obj.get("proof")
    echo = proof.get("echo") if isinstance(proof, dict) else None
    if not isinstance(echo, dict):
        _problem(problems, FIX_PROOF)
        return problems
    if echo != brief.params:
        _problem(problems, FIX_ECHO)
    for value in brief.params.values():
        if value not in case_input:
            _problem(problems, FIX_ECHO)
            break
    expected_rows = derived.get(ROWS_KEY[task_id])
    if not isinstance(expected_rows, list):
        _problem(problems, FIX_ROWS)
        return problems
    expected_ids = _row_ids(task_id, expected_rows)
    rows = obj.get(ROWS_KEY[task_id])
    actual_ids = _row_ids(task_id, rows) if isinstance(rows, list) else None
    if actual_ids is None or actual_ids != expected_ids:
        _problem(problems, FIX_ROWS)
        return problems
    if task_id == "cycling-ftp-power-zones":
        totals_obj = obj.get("totals", {})
        for key in ("test_watts", "test_hr"):
            if str(totals_obj.get(key, "")) not in case_input:
                _problem(problems, FIX_ROWS)
        if proof.get("identifiers") != expected_ids:
            _problem(problems, FIX_ROWS)
        return problems
    for value in actual_ids:
        if not value or value not in case_input:
            _problem(problems, FIX_ROWS)
            break
    if proof.get("identifiers") != expected_ids:
        _problem(problems, FIX_ROWS)
    return problems


def _common(obj):
    problems = []
    if not _text(obj.get("entity")) or not _text(obj.get("as_of")):
        _problem(problems, FIX_SHAPE)
    if _text(obj.get("as_of")) and not DATE_RE.match(obj.get("as_of", "")):
        _problem(problems, FIX_SHAPE)
    for key in ("totals", "tie_out", "proof"):
        if not isinstance(obj.get(key), dict):
            _problem(problems, FIX_SHAPE)
    tie = obj.get("tie_out")
    if isinstance(tie, dict):
        if not tie:
            _problem(problems, FIX_TIE)
        for flag in tie.values():
            if flag is not True:
                _problem(problems, FIX_TIE)
    return problems


def _recheck(task_id, brief, obj):
    derived = SOLVERS[task_id](task_id, brief)
    problems = []
    if not _equal(obj.get(ROWS_KEY[task_id]), derived.get(ROWS_KEY[task_id])):
        _problem(problems, FIX_SUM)
    for key in ("totals", "tie_out", "proof"):
        if not _equal(obj.get(key), derived.get(key)):
            _problem(problems, FIX_PROOF if key == "proof" else FIX_SUM)
    return problems, derived


def _proof_barbell(obj):
    problems = []
    totals = obj.get("totals", {})
    rows = obj.get("plates", [])
    loaded = _num(totals.get("loaded_lb"))
    target = _num(totals.get("target_lb"))
    if loaded is None or target is None or loaded != target:
        _problem(problems, FIX_SUM)
    used = totals.get("plates_used")
    if not _is_int(used) or used != sum(row.get("plate_count", 0) for row in rows if isinstance(row, dict)):
        _problem(problems, FIX_SUM)
    return problems


def _proof_bpm(obj):
    problems = []
    for row in obj.get("delays", []):
        if not isinstance(row, dict):
            return [FIX_SHAPE]
        ms = _num(row.get("ms"))
        hz = _num(row.get("hz"))
        if ms is None or hz is None or abs(ms * hz - 1000) > Decimal("0.01"):
            _problem(problems, FIX_SUM)
    return problems


def _proof_car(obj):
    problems = []
    totals = obj.get("totals", {})
    down = totals.get("down_cents")
    payment = totals.get("loan_payment_cents")
    months = totals.get("months")
    total = totals.get("loan_total_cents")
    if not all(_is_int(v) for v in (down, payment, total)):
        return [FIX_SUM]
    if total != down + payment * (months if _is_int(months) else 0):
        _problem(problems, FIX_SUM)
    if totals.get("lease_total_cents") != totals.get("down_cents", 0) + totals.get("lease_payment_cents", 0) * totals.get("term", 0) + totals.get("fees_cents", 0):
        if all(_is_int(totals.get(k)) for k in ("lease_total_cents", "down_cents", "lease_payment_cents", "term", "fees_cents")):
            _problem(problems, FIX_SUM)
    return problems


def _proof_chord(obj):
    problems = []
    totals = obj.get("totals", {})
    semitones = totals.get("semitones")
    if not _is_int(semitones):
        return [FIX_SUM]
    for row in obj.get("chords", []):
        if not isinstance(row, dict) or not _text(row.get("chord")) or not _text(row.get("transposed")):
            return [FIX_SHAPE]
        root = _chord_split(row["chord"])[0]
        moved = _chord_split(row["transposed"])[0]
        if (_note_index(root, "root") + semitones) % 12 != _note_index(moved, "root"):
            _problem(problems, FIX_SUM)
    return problems


def _proof_shadow(obj):
    problems = []
    totals = obj.get("totals", {})
    total = _num(totals.get("total_hours"))
    categories = totals.get("category_hours")
    supervisors = totals.get("supervisor_hours")
    if total is None or not isinstance(categories, dict) or not isinstance(supervisors, dict):
        return [FIX_SUM]
    if sum((_num(v) or Decimal(0)) for v in categories.values()) != total:
        _problem(problems, FIX_SUM)
    if sum((_num(v) or Decimal(0)) for v in supervisors.values()) != total:
        _problem(problems, FIX_SUM)
    return problems


def _proof_coffee(obj):
    problems = []
    totals = obj.get("totals", {})
    bloom = _num(totals.get("bloom_ml"))
    total_water = _num(totals.get("total_water_ml"))
    pours = obj.get("pours", [])
    if bloom is None or total_water is None:
        return [FIX_SUM]
    poured = sum((_num(row.get("water_ml")) or Decimal(0)) for row in pours if isinstance(row, dict))
    if abs(bloom + poured - total_water) > Decimal("0.01"):
        _problem(problems, FIX_SUM)
    return problems


def _proof_college(obj):
    problems = []
    years = obj.get("totals", {}).get("years")
    for row in obj.get("offers", []):
        if not isinstance(row, dict):
            return [FIX_SHAPE]
        if row.get("net_cents", 0) + row.get("free_aid_cents", 0) != row.get("tuition_cents", -1):
            _problem(problems, FIX_SUM)
        if row.get("debt_4yr_cents") != row.get("loans_cents", 0) * (years if _is_int(years) else 0):
            _problem(problems, FIX_SUM)
    return problems


def _proof_custody(obj):
    problems = []
    totals = obj.get("totals", {})
    a = totals.get("parent_a_nights")
    b = totals.get("parent_b_nights")
    days = totals.get("year_days")
    if not all(_is_int(v) for v in (a, b, days)) or a + b != days:
        _problem(problems, FIX_SUM)
    return problems


def _proof_ftp(obj):
    problems = []
    rows = obj.get("zones", [])
    if len(rows) != 7:
        return [FIX_SUM]
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            return [FIX_SHAPE]
        if index == 0:
            if row.get("low_w") != 0 or row.get("low_hr") != 0:
                _problem(problems, FIX_SUM)
        elif row.get("low_w") != rows[index - 1].get("high_w", -2) + 1:
            _problem(problems, FIX_SUM)
    if rows[-1].get("open_ended") is not True or rows[-1].get("high_w") is not None:
        _problem(problems, FIX_SUM)
    return problems


def _proof_elo(obj):
    problems = []
    totals = obj.get("totals", {})
    if not _is_int(totals.get("rating_sum_before")) or totals.get("rating_sum_before") != totals.get("rating_sum_after"):
        _problem(problems, FIX_SUM)
    if sum(row.get("white_delta", 0) + row.get("black_delta", 0) for row in obj.get("matches", []) if isinstance(row, dict)) != 0:
        _problem(problems, FIX_SUM)
    return problems


def _proof_setlist(obj):
    problems = []
    totals = obj.get("totals", {})
    rows = obj.get("setlist", [])
    if not rows or not isinstance(rows[-1], dict):
        return [FIX_SUM]
    if rows[-1].get("cumulative_seconds") != totals.get("total_seconds"):
        _problem(problems, FIX_SUM)
    total = sum(row.get("seconds", 0) + row.get("change_penalty", 0) for row in rows if isinstance(row, dict)) + totals.get("transition_seconds", 0) * len(rows)
    if total != totals.get("total_seconds"):
        _problem(problems, FIX_SUM)
    return problems


def _proof_grad(obj):
    problems = []
    totals = obj.get("totals", {})
    fees = sum(row.get("fee_cents", 0) for row in obj.get("applications", []) if isinstance(row, dict))
    if fees != totals.get("fee_total_cents"):
        _problem(problems, FIX_SUM)
    return problems


def _proof_chirp(obj):
    problems = []
    totals = obj.get("totals", {})
    if totals.get("valid_count", -1) + totals.get("invalid_count", -1) != totals.get("repeaters", -2):
        _problem(problems, FIX_SUM)
    for index, row in enumerate(obj.get("channels", []), start=1):
        if not isinstance(row, dict) or row.get("channel") != index:
            _problem(problems, FIX_SUM)
    return problems


def _proof_homebrew(obj):
    problems = []
    totals = obj.get("totals", {})
    og = _num(totals.get("og"))
    fg = _num(totals.get("fg"))
    abv = _num(totals.get("abv_pct"))
    if og is None or fg is None or abv is None or abs(abv - (og - fg) * Decimal("131.25")) > Decimal("0.01"):
        _problem(problems, FIX_SUM)
    return problems


def _proof_hsa(obj):
    problems = []
    totals = obj.get("totals", {})
    if totals.get("qualified_cents", 0) + totals.get("ineligible_cents", 0) != totals.get("total_cents", -1):
        _problem(problems, FIX_SUM)
    if totals.get("qualified_cents", 0) - totals.get("reimbursed_cents", 0) != totals.get("claimable_cents", -1):
        _problem(problems, FIX_SUM)
    return problems


def _proof_knit(obj):
    problems = []
    repeat = _num(obj.get("totals", {}).get("repeat"))
    for row in obj.get("pieces", []):
        if not isinstance(row, dict) or not _is_int(row.get("cast_on")):
            return [FIX_SHAPE]
        if repeat != int(repeat) or row["cast_on"] % int(repeat) != 0:
            _problem(problems, FIX_SUM)
    return problems


def _proof_league(obj):
    problems = []
    totals = obj.get("totals", {})
    if totals.get("total_gf") != totals.get("total_ga"):
        _problem(problems, FIX_SUM)
    if sum(row.get("played", 0) for row in obj.get("standings", []) if isinstance(row, dict)) != totals.get("matches", 0) * 2:
        _problem(problems, FIX_SUM)
    return problems


def _proof_mcat(obj):
    problems = []
    totals = obj.get("totals", {})
    counts = totals.get("section_counts")
    if not isinstance(counts, dict) or sum(counts.values()) != totals.get("misses"):
        _problem(problems, FIX_SUM)
    return problems


def _proof_nanny(obj):
    problems = []
    totals = obj.get("totals", {})
    gross = sum(row.get("gross_cents", 0) for row in obj.get("weeks", []) if isinstance(row, dict))
    if gross != totals.get("gross_cents"):
        _problem(problems, FIX_SUM)
    return problems


def _proof_photo(obj):
    problems = []
    totals = obj.get("totals", {})
    base = _num(totals.get("base_ev100"))
    nd = _num(totals.get("nd_stops"))
    if base is None or nd is None:
        return [FIX_SUM]
    for row in obj.get("combinations", []):
        if not isinstance(row, dict):
            return [FIX_SHAPE]
        aperture = _num(row.get("aperture"))
        shutter = _num(row.get("shutter"))
        iso = _num(row.get("iso"))
        if aperture is None or shutter is None or iso is None or min(aperture, shutter, iso) <= 0:
            return [FIX_SUM]
        ev = math.log2(float(aperture) ** 2 / float(shutter)) - math.log2(float(iso) / 100.0) + float(nd)
        if abs(ev - float(base)) > 0.011:
            _problem(problems, FIX_SUM)
    return problems


def _safe_proof(fn, obj):
    try:
        return fn(obj)
    except (SkillError, ValueError, TypeError, InvalidOperation, KeyError, ZeroDivisionError, IndexError):
        return [FIX_SHAPE]


PROOFS = {
    "barbell-plate-loading": _proof_barbell,
    "bpm-delay-ms-table": _proof_bpm,
    "car-buy-vs-lease-tco": _proof_car,
    "chord-chart-transpose": _proof_chord,
    "clinical-shadowing-hours": _proof_shadow,
    "coffee-brew-ratio-calc": _proof_coffee,
    "college-aid-offer-compare": _proof_college,
    "custody-holiday-calendar": _proof_custody,
    "cycling-ftp-power-zones": _proof_ftp,
    "elo-rating-batch-update": _proof_elo,
    "gig-setlist-time-fit": _proof_setlist,
    "grad-school-app-tracker": _proof_grad,
    "ham-chirp-repeater-csv": _proof_chirp,
    "homebrew-abv-ibu-calc": _proof_homebrew,
    "hsa-receipt-vault-ledger": _proof_hsa,
    "knitting-gauge-scaler": _proof_knit,
    "league-standings-calc": _proof_league,
    "mcat-error-log-analytics": _proof_mcat,
    "nanny-tax-hours-sched-h": _proof_nanny,
    "photo-exposure-ev-table": _proof_photo,
}


def runtime_barbell(obj, brief):
    problems, _ = _recheck("barbell-plate-loading", brief, obj)
    problems.extend(_safe_proof(_proof_barbell, obj))
    return problems


def runtime_bpm(obj, brief):
    problems, _ = _recheck("bpm-delay-ms-table", brief, obj)
    problems.extend(_safe_proof(_proof_bpm, obj))
    return problems


def runtime_car(obj, brief):
    problems, _ = _recheck("car-buy-vs-lease-tco", brief, obj)
    problems.extend(_safe_proof(_proof_car, obj))
    return problems


def runtime_chord(obj, brief):
    problems, _ = _recheck("chord-chart-transpose", brief, obj)
    problems.extend(_safe_proof(_proof_chord, obj))
    return problems


def runtime_shadow(obj, brief):
    problems, _ = _recheck("clinical-shadowing-hours", brief, obj)
    problems.extend(_safe_proof(_proof_shadow, obj))
    return problems


def runtime_coffee(obj, brief):
    problems, _ = _recheck("coffee-brew-ratio-calc", brief, obj)
    problems.extend(_safe_proof(_proof_coffee, obj))
    return problems


def runtime_college(obj, brief):
    problems, _ = _recheck("college-aid-offer-compare", brief, obj)
    problems.extend(_safe_proof(_proof_college, obj))
    return problems


def runtime_custody(obj, brief):
    problems, _ = _recheck("custody-holiday-calendar", brief, obj)
    problems.extend(_safe_proof(_proof_custody, obj))
    return problems


def runtime_ftp(obj, brief):
    problems, _ = _recheck("cycling-ftp-power-zones", brief, obj)
    problems.extend(_safe_proof(_proof_ftp, obj))
    return problems


def runtime_elo(obj, brief):
    problems, _ = _recheck("elo-rating-batch-update", brief, obj)
    problems.extend(_safe_proof(_proof_elo, obj))
    return problems


def runtime_setlist(obj, brief):
    problems, _ = _recheck("gig-setlist-time-fit", brief, obj)
    problems.extend(_safe_proof(_proof_setlist, obj))
    return problems


def runtime_grad(obj, brief):
    problems, _ = _recheck("grad-school-app-tracker", brief, obj)
    problems.extend(_safe_proof(_proof_grad, obj))
    return problems


def runtime_chirp(obj, brief):
    problems, _ = _recheck("ham-chirp-repeater-csv", brief, obj)
    problems.extend(_safe_proof(_proof_chirp, obj))
    return problems


def runtime_homebrew(obj, brief):
    problems, _ = _recheck("homebrew-abv-ibu-calc", brief, obj)
    problems.extend(_safe_proof(_proof_homebrew, obj))
    return problems


def runtime_hsa(obj, brief):
    problems, _ = _recheck("hsa-receipt-vault-ledger", brief, obj)
    problems.extend(_safe_proof(_proof_hsa, obj))
    return problems


def runtime_knit(obj, brief):
    problems, _ = _recheck("knitting-gauge-scaler", brief, obj)
    problems.extend(_safe_proof(_proof_knit, obj))
    return problems


def runtime_league(obj, brief):
    problems, _ = _recheck("league-standings-calc", brief, obj)
    problems.extend(_safe_proof(_proof_league, obj))
    return problems


def runtime_mcat(obj, brief):
    problems, _ = _recheck("mcat-error-log-analytics", brief, obj)
    problems.extend(_safe_proof(_proof_mcat, obj))
    return problems


def runtime_nanny(obj, brief):
    problems, _ = _recheck("nanny-tax-hours-sched-h", brief, obj)
    problems.extend(_safe_proof(_proof_nanny, obj))
    return problems


def runtime_photo(obj, brief):
    problems, _ = _recheck("photo-exposure-ev-table", brief, obj)
    problems.extend(_safe_proof(_proof_photo, obj))
    return problems


RUNTIME = {
    "barbell-plate-loading": runtime_barbell,
    "bpm-delay-ms-table": runtime_bpm,
    "car-buy-vs-lease-tco": runtime_car,
    "chord-chart-transpose": runtime_chord,
    "clinical-shadowing-hours": runtime_shadow,
    "coffee-brew-ratio-calc": runtime_coffee,
    "college-aid-offer-compare": runtime_college,
    "custody-holiday-calendar": runtime_custody,
    "cycling-ftp-power-zones": runtime_ftp,
    "elo-rating-batch-update": runtime_elo,
    "gig-setlist-time-fit": runtime_setlist,
    "grad-school-app-tracker": runtime_grad,
    "ham-chirp-repeater-csv": runtime_chirp,
    "homebrew-abv-ibu-calc": runtime_homebrew,
    "hsa-receipt-vault-ledger": runtime_hsa,
    "knitting-gauge-scaler": runtime_knit,
    "league-standings-calc": runtime_league,
    "mcat-error-log-analytics": runtime_mcat,
    "nanny-tax-hours-sched-h": runtime_nanny,
    "photo-exposure-ev-table": runtime_photo,
}


def check_runtime(case_input, output_text):
    obj = _parse(output_text)
    if obj is None:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    task_id = obj.get("task_id")
    if task_id not in TASK_IDS:
        return [FIX_TASK]
    allowed = {"task_id", "entity", "as_of", "totals", "tie_out", "proof", ROWS_KEY[task_id]}
    if set(obj) != allowed:
        return [FIX_OBJECT]
    brief = parse_brief(case_input)
    if brief is None:
        return [FIX_INPUT]
    if task_id not in _signature_candidates(brief):
        return [FIX_SIGNATURE]
    try:
        derived = SOLVERS[task_id](task_id, brief)
    except (SkillError, ValueError, TypeError, InvalidOperation):
        return [FIX_INPUT]
    problems = check_grounding(brief, case_input, obj, task_id, derived)
    if problems:
        return problems
    problems = _common(obj)
    if problems:
        return problems
    problems.extend(RUNTIME[task_id](obj, brief))
    return problems


def _grade_common(task_id, expected, actual, case_input):
    problems = _common(actual)
    if actual.get("task_id") != task_id:
        _problem(problems, FIX_TASK)
    if expected.get("task_id") != task_id:
        _problem(problems, FIX_CASE_TASK)
    if not _equal(expected, actual):
        _problem(problems, FIX_EXPECTED)
    expected_problems = check_runtime(case_input, json.dumps(expected, ensure_ascii=False))
    if expected_problems:
        _problem(problems, FIX_EXPECTED)
    return problems


def grade_barbell(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_barbell, actual))
    return problems


def grade_bpm(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_bpm, actual))
    return problems


def grade_car(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_car, actual))
    return problems


def grade_chord(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_chord, actual))
    return problems


def grade_shadow(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_shadow, actual))
    return problems


def grade_coffee(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_coffee, actual))
    return problems


def grade_college(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_college, actual))
    return problems


def grade_custody(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_custody, actual))
    return problems


def grade_ftp(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_ftp, actual))
    return problems


def grade_elo(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_elo, actual))
    return problems


def grade_setlist(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_setlist, actual))
    return problems


def grade_grad(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_grad, actual))
    return problems


def grade_chirp(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_chirp, actual))
    return problems


def grade_homebrew(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_homebrew, actual))
    return problems


def grade_hsa(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_hsa, actual))
    return problems


def grade_knit(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_knit, actual))
    return problems


def grade_league(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_league, actual))
    return problems


def grade_mcat(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_mcat, actual))
    return problems


def grade_nanny(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_nanny, actual))
    return problems


def grade_photo(task_id, expected, actual, case_input):
    problems = _grade_common(task_id, expected, actual, case_input)
    problems.extend(_safe_proof(_proof_photo, actual))
    return problems


GRADE = {
    "barbell-plate-loading": grade_barbell,
    "bpm-delay-ms-table": grade_bpm,
    "car-buy-vs-lease-tco": grade_car,
    "chord-chart-transpose": grade_chord,
    "clinical-shadowing-hours": grade_shadow,
    "coffee-brew-ratio-calc": grade_coffee,
    "college-aid-offer-compare": grade_college,
    "custody-holiday-calendar": grade_custody,
    "cycling-ftp-power-zones": grade_ftp,
    "elo-rating-batch-update": grade_elo,
    "gig-setlist-time-fit": grade_setlist,
    "grad-school-app-tracker": grade_grad,
    "ham-chirp-repeater-csv": grade_chirp,
    "homebrew-abv-ibu-calc": grade_homebrew,
    "hsa-receipt-vault-ledger": grade_hsa,
    "knitting-gauge-scaler": grade_knit,
    "league-standings-calc": grade_league,
    "mcat-error-log-analytics": grade_mcat,
    "nanny-tax-hours-sched-h": grade_nanny,
    "photo-exposure-ev-table": grade_photo,
}


def check_grade(case, output_text):
    if not isinstance(case, dict):
        return [FIX_CASE]
    task_id = case.get("task_id")
    if task_id not in TASK_IDS:
        return [FIX_TASK]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return [FIX_EXPECTED_MISSING]
    obj = _parse(output_text)
    if obj is None:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    if obj.get("task_id") != task_id:
        return [FIX_TASK]
    return GRADE[task_id](task_id, expected, obj, case.get("input", ""))


def main():
    argv = sys.argv[1:]
    phase = ""
    if "--mode" in argv:
        index = argv.index("--mode")
        phase = argv[index + 1] if index + 1 < len(argv) else ""
    elif argv:
        phase = argv[0]
    if phase not in ("runtime", "grade"):
        print("FIX: phase must be runtime or grade")
        return 1
    if "--case" not in argv or "--output" not in argv:
        print("FIX: case and output paths are required")
        return 1
    case_path = argv[argv.index("--case") + 1] if argv.index("--case") + 1 < len(argv) else ""
    output_path = argv[argv.index("--output") + 1] if argv.index("--output") + 1 < len(argv) else ""
    try:
        case = json.loads(Path(case_path).read_text(encoding="utf-8"))
        output_text = Path(output_path).read_text(encoding="utf-8")
    except (OSError, ValueError, UnicodeError):
        print("FIX: case or output could not be read")
        return 1
    if phase == "runtime":
        problems = check_runtime(case.get("input", "") if isinstance(case, dict) else "", output_text)
    else:
        problems = check_grade(case, output_text)
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
