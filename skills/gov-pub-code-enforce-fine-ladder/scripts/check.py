#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-pub-code-enforce-fine-ladder skill.

Layer 1 (runtime) reads only the case input card and the candidate card. It
reparses the brief rows, recomputes the whole answer, proves every label and
value, and proves each copied entity, date, and record identifier appears in
the input text exactly. Diagnostics name the rule or the row index, never an
answer and never the expected task_id.

Layer 2 (grade) runs runtime, requires the candidate task_id to match the case
expected task_id, and dispatches on task_id to twenty dedicated graders that
compare every expected row exactly, case-sensitively, and re-check the domain
invariant for that task.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "gov-pub-code-enforce-fine-ladder",
    "gov-pub-contractor-reg-bond-gate",
    "gov-pub-coop-piggyback-contract",
    "gov-pub-coroner-me-case-sla-log",
    "gov-pub-council-packet-vote-tie",
    "gov-pub-court-speedy-trial-clock",
    "gov-pub-crossing-guard-bell-ics",
    "gov-pub-delinquent-tax-redemption",
    "gov-pub-demo-permit-asbestos-gate",
    "gov-pub-evidence-custody-destroy",
    "gov-pub-exec-session-motion-qa",
    "gov-pub-expungement-wait-clock",
    "gov-pub-fema-bfe-freeboard-chk",
    "gov-pub-fema-equip-costcode-tie",
    "gov-pub-fema-pa-force-account",
    "gov-pub-fleet-fuelcard-anomaly",
    "gov-pub-flsa-7k-police-fire-ot",
    "gov-pub-foia-appeal-ext-ics",
    "gov-pub-foia-fee-waiver-calc",
    "gov-pub-foia-vaughn-exemption-log",
)

CUES = {
    "Fine cure ladder audit": "gov-pub-code-enforce-fine-ladder",
    "Contractor bond gate": "gov-pub-contractor-reg-bond-gate",
    "Coop piggyback contract": "gov-pub-coop-piggyback-contract",
    "Coroner ME SLA log": "gov-pub-coroner-me-case-sla-log",
    "Council packet vote tie": "gov-pub-council-packet-vote-tie",
    "Speedy trial clock": "gov-pub-court-speedy-trial-clock",
    "Crossing guard bell ICS": "gov-pub-crossing-guard-bell-ics",
    "Delinquent tax redemption": "gov-pub-delinquent-tax-redemption",
    "Demo asbestos permit gate": "gov-pub-demo-permit-asbestos-gate",
    "Evidence custody destroy": "gov-pub-evidence-custody-destroy",
    "Exec session motion QA": "gov-pub-exec-session-motion-qa",
    "Expunge wait clock": "gov-pub-expungement-wait-clock",
    "FEMA BFE freeboard": "gov-pub-fema-bfe-freeboard-chk",
    "FEMA equipment cost tie": "gov-pub-fema-equip-costcode-tie",
    "FEMA PA force account": "gov-pub-fema-pa-force-account",
    "Fleet fuel card anomaly": "gov-pub-fleet-fuelcard-anomaly",
    "FLSA 7k overtime": "gov-pub-flsa-7k-police-fire-ot",
    "FOIA appeal extension ICS": "gov-pub-foia-appeal-ext-ics",
    "FOIA fee waiver calc": "gov-pub-foia-fee-waiver-calc",
    "FOIA Vaughn exemption log": "gov-pub-foia-vaughn-exemption-log",
}

SIGNATURES = {
    "gov-pub-code-enforce-fine-ladder": ("Window", "Citations"),
    "gov-pub-contractor-reg-bond-gate": ("Gate", "Contractors"),
    "gov-pub-coop-piggyback-contract": ("Master", "Lines"),
    "gov-pub-coroner-me-case-sla-log": ("SLA", "Cases"),
    "gov-pub-council-packet-vote-tie": ("Rules", "Ordinances"),
    "gov-pub-court-speedy-trial-clock": ("Clock", "Dockets"),
    "gov-pub-crossing-guard-bell-ics": ("Bell", "Calendar"),
    "gov-pub-delinquent-tax-redemption": ("Cert", "Liens"),
    "gov-pub-demo-permit-asbestos-gate": ("Permit", "Sites"),
    "gov-pub-evidence-custody-destroy": ("Custody", "Items"),
    "gov-pub-exec-session-motion-qa": ("Session", "Motions"),
    "gov-pub-expungement-wait-clock": ("Relief", "Petitions"),
    "gov-pub-fema-bfe-freeboard-chk": ("Flood", "Elevations"),
    "gov-pub-fema-equip-costcode-tie": ("Rates", "Equipment"),
    "gov-pub-fema-pa-force-account": ("Force", "Timesheets"),
    "gov-pub-fleet-fuelcard-anomaly": ("Fleet", "Fuel"),
    "gov-pub-flsa-7k-police-fire-ot": ("Period", "Shifts"),
    "gov-pub-foia-appeal-ext-ics": ("FOIA", "Requests"),
    "gov-pub-foia-fee-waiver-calc": ("Fees", "Quotes"),
    "gov-pub-foia-vaughn-exemption-log": ("Batch", "Documents"),
}

DECIMAL_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE6_RE = re.compile(r"^\d{6}$")
MMDD_RE = re.compile(r"^\d{4}$")
TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
KEY_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _./()-]*?):[ ]*(.*)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _./()-]*?)=[ ]*(.*)$")
BULLET_RE = re.compile(r"^[-*\u2022][ ]+")
TASK_LINE_RE = re.compile(r"^task\s*[:\-]\s*(.+)$", re.IGNORECASE)
ENTITY_RE = re.compile(r"^(.+?) \| Date: (\d{4}-\d{2}-\d{2})$")
BARE_BRIEF_RE = re.compile(r"^(.+?) \| (\d{4}-\d{2}-\d{2})$")
STITCH_TAIL = (";", ",")


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.casefold()).split())


CUE_LOOKUP = {_norm(cue): task_id for cue, task_id in CUES.items()}
ID_LOOKUP = {_norm(task_id): task_id for task_id in TASK_IDS}


def _resolve_task(text: str) -> str | None:
    key = _norm(text)
    return CUE_LOOKUP.get(key) or ID_LOOKUP.get(key)


class CardError(Exception):
    """A task card that cannot be solved as printed."""


def _dec(text: str, label: str) -> Decimal:
    if not DECIMAL_RE.match(text):
        raise CardError(f"{label} must be a number")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a number") from exc
    if not value.is_finite():
        raise CardError(f"{label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    try:
        return int(text)
    except ValueError as exc:
        raise CardError(f"{label} must be an integer") from exc


def _date(text: str, label: str) -> datetime.date:
    if not ISO_RE.match(text):
        raise CardError(f"{label} must be an ISO date")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError as exc:
        raise CardError(f"{label} must be a real ISO date") from exc


def _date6(text: str, label: str) -> datetime.date:
    if not DATE6_RE.match(text):
        raise CardError(f"{label} must read YYMMDD")
    try:
        return datetime.date(2000 + int(text[:2]), int(text[2:4]), int(text[4:]))
    except ValueError as exc:
        raise CardError(f"{label} must be a real YYMMDD date") from exc


def _md_date(year: int, text: str, label: str) -> datetime.date:
    if not MMDD_RE.match(text):
        raise CardError(f"{label} must read MMDD")
    try:
        return datetime.date(year, int(text[:2]), int(text[2:]))
    except ValueError as exc:
        raise CardError(f"{label} must be a real MMDD date") from exc


def _money(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _trim(value: Decimal) -> str:
    text = format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


def _verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def _key_value(text: str) -> tuple[str, str] | None:
    stripped = text.strip()
    match = KEY_RE.match(stripped) or EQ_RE.match(stripped)
    if match is None:
        return None
    key = match.group(1).strip()
    if key.casefold() in {"task", "task_id"}:
        return None
    return key, match.group(2).strip()


def _has_placeholder(text: str) -> bool:
    for index, char in enumerate(text):
        if char not in "<>":
            continue
        follower = text[index + 1] if index + 1 < len(text) else ""
        if follower != "=" and not follower.isdigit():
            return True
    return False


def _entry_texts(lines: object) -> list[str]:
    entries: list[str] = []
    if not isinstance(lines, list):
        return entries
    for raw in lines:
        if not isinstance(raw, str):
            continue
        for part in raw.splitlines():
            entry = BULLET_RE.sub("", part.strip())
            if entry:
                entries.append(entry)
    return entries


def _row_texts(lines: object) -> list[str]:
    rows: list[str] = []
    for entry in _entry_texts(lines):
        if rows and rows[-1].rstrip().endswith(STITCH_TAIL):
            rows[-1] = rows[-1].rstrip() + " " + entry
        else:
            rows.append(entry)
    return rows


def _parse_lines(lines: object) -> list[tuple[str, str]]:
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        raise CardError("lines must be an array of 2 to 16 strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str):
            raise CardError("every lines entry must be an ASCII string")
        if _has_placeholder(raw):
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        for part in raw.splitlines():
            if not BULLET_RE.sub("", part.strip()).isascii():
                raise CardError("every lines entry must be an ASCII string")
    for entry in _row_texts(lines):
        parsed = _key_value(entry)
        if parsed is not None:
            pairs.append(parsed)
            continue
        if ENTITY_RE.match(entry) is not None or BARE_BRIEF_RE.match(entry) is not None:
            pairs.append(("Entity", entry))
    if len(pairs) < 2:
        raise CardError("the lines array has fewer than two KEY value rows")
    return pairs


def _cue(lines: list) -> str | None:
    rows = _row_texts(lines)
    for entry in rows:
        match = TASK_LINE_RE.match(entry)
        if match is not None:
            return match.group(1).strip()
    for entry in rows:
        if _resolve_task(entry) is not None:
            return entry
    return None


def matches_signature(pairs: list[tuple[str, str]], task_id: str) -> bool:
    param_key, row_key = SIGNATURES[task_id]
    names = [name for name, _ in pairs]
    return param_key in names and row_key in names


def matched_tasks(pairs: list[tuple[str, str]]) -> list[str]:
    return [task_id for task_id in TASK_IDS if matches_signature(pairs, task_id)]


def _one(pairs: list[tuple[str, str]], key: str) -> str:
    found = [value for name, value in pairs if name == key]
    if len(found) != 1:
        raise CardError(f"the card needs exactly one {key} line")
    return found[0]


def _records(pairs: list[tuple[str, str]], key: str) -> list[tuple[str, str]]:
    chunk = _one(pairs, key)
    rows = [part.strip() for part in chunk.split(";") if part.strip()]
    if not rows:
        raise CardError(f"the {key} line needs at least one record")
    return [(key + " " + str(index + 1), row) for index, row in enumerate(rows)]


def _params(pairs: list[tuple[str, str]], key: str, names: tuple[str, ...]) -> dict[str, str]:
    chunk = _one(pairs, key)
    out: dict[str, str] = {}
    for part in chunk.split(";"):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise CardError(f"{key} must hold key=value pairs")
        name, value = part.split("=", 1)
        name = name.strip()
        if name in out:
            raise CardError(f"{key} repeats {name}")
        out[name] = value.strip()
    if set(out) != set(names):
        raise CardError(f"{key} must print exactly: " + " ".join(names))
    return out


def _brief(pairs: list[tuple[str, str]]) -> tuple[str, str]:
    value = _one(pairs, "Entity")
    match = ENTITY_RE.match(value) or BARE_BRIEF_RE.match(value)
    if match is None:
        raise CardError("Entity must read NAME | Date: YYYY-MM-DD")
    name = match.group(1).strip()
    if not name:
        raise CardError("Entity needs a name before the date")
    return name, _date(match.group(2), "Date").isoformat()


def _minutes(text: str, label: str) -> int:
    if not TIME_RE.match(text):
        raise CardError(f"{label} must read HH:MM")
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def _window(text: str, label: str) -> tuple[int, int]:
    if "-" not in text:
        raise CardError(f"{label} must read HH:MM-HH:MM")
    start, end = text.split("-", 1)
    first, second = _minutes(start, label), _minutes(end, label)
    if first >= second:
        raise CardError(f"{label} must end after it starts")
    return first, second


def _business_days(start: datetime.date, end: datetime.date) -> int:
    if end < start:
        raise CardError("an end date must not precede its start date")
    days = 0
    cursor = start
    while cursor < end:
        cursor += datetime.timedelta(days=1)
        if cursor.weekday() < 5:
            days += 1
    return days


def _add_business_days(start: datetime.date, count: int) -> datetime.date:
    if count < 0:
        raise CardError("a business-day count must not be negative")
    cursor = start
    remaining = count
    while remaining:
        cursor += datetime.timedelta(days=1)
        if cursor.weekday() < 5:
            remaining -= 1
    return cursor


def _solve_fine(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Window", ("cure", "t1", "t2", "t3", "cap"))
    cure = _int(p["cure"], "cure")
    t1, t2, t3 = _dec(p["t1"], "t1"), _dec(p["t2"], "t2"), _dec(p["t3"], "t3")
    cap = _dec(p["cap"], "cap")
    if cure < 0 or min(t1, t2, t3) < 0 or cap <= 0:
        raise CardError("Window values must not be negative and cap must be positive")
    ids: list[str] = []
    total = Decimal(0)
    uncured_total = 0
    d1_total = d2_total = d3_total = 0
    capped = 0
    for _, row in _records(pairs, "Citations"):
        match = re.match(r"^(\S+) (\d{6}) (\d{6})$", row)
        if match is None:
            raise CardError("Citations records must read ID NOTICE REINSPECT")
        case_id, notice_text, reinspect_text = match.groups()
        notice = _date6(notice_text, "notice")
        reinspect = _date6(reinspect_text, "reinspect")
        if reinspect < notice:
            raise CardError("a reinspect date must not precede its notice date")
        ids.append(case_id)
        uncured = max(0, (reinspect - notice).days - cure)
        d1 = min(uncured, 10)
        d2 = min(max(uncured - 10, 0), 10)
        d3 = max(uncured - 20, 0)
        fine = Decimal(d1) * t1 + Decimal(d2) * t2 + Decimal(d3) * t3
        if fine > cap:
            capped += 1
            fine = cap
        total += fine
        uncured_total += uncured
        d1_total += d1
        d2_total += d2
        d3_total += d3
    out = [
        ("entity", entity),
        ("date", date),
        ("citations", str(len(ids))),
        ("cure_days", str(cure)),
        ("uncured_days", str(uncured_total)),
        ("tier1_days", str(d1_total)),
        ("tier2_days", str(d2_total)),
        ("tier3_days", str(d3_total)),
        ("fine_ct", _money(total)),
        ("capped", str(capped)),
        ("verdict", _verdict(total <= cap * len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_contractor(pairs):
    entity, date = _brief(pairs)
    permit = _date(date, "Date")
    p = _params(pairs, "Gate", ("bond", "coi"))
    bond_min = _dec(p["bond"], "bond")
    if bond_min < 0:
        raise CardError("Gate bond minimum must not be negative")
    if p["coi"] not in {"yes", "no"}:
        raise CardError("coi must read yes or no")
    ids: list[str] = []
    license_fail = bond_fail = wc_fail = valid = 0
    for _, row in _records(pairs, "Contractors"):
        match = re.match(r"^(\S+) (\d{6}) (\d+(?:\.\d+)?) (\d{6})$", row)
        if match is None:
            raise CardError("Contractors records must read ID LICENSE_EXP BOND WC_EXP")
        cid, license_text, bond_text, wc_text = match.groups()
        license_exp = _date6(license_text, "license")
        wc_exp = _date6(wc_text, "wc")
        bond = _dec(bond_text, "bond")
        ids.append(cid)
        license_ok = license_exp >= permit
        bond_ok = bond >= bond_min
        wc_ok = p["coi"] == "yes" and wc_exp >= permit
        license_fail += 0 if license_ok else 1
        bond_fail += 0 if bond_ok else 1
        wc_fail += 0 if wc_ok else 1
        valid += 1 if license_ok and bond_ok and wc_ok else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("contractors", str(len(ids))),
        ("license_fail", str(license_fail)),
        ("bond_fail", str(bond_fail)),
        ("wc_fail", str(wc_fail)),
        ("valid", str(valid)),
        ("verdict", _verdict(valid == len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_coop(pairs):
    entity, date = _brief(pairs)
    po_date = _date(date, "Date")
    p = _params(pairs, "Master", ("exp", "clause", "ceiling", "council"))
    expiry = _date6(p["exp"], "exp")
    ceiling = _dec(p["ceiling"], "ceiling")
    council_cap = _dec(p["council"], "council")
    if ceiling <= 0 or council_cap < 0:
        raise CardError("Master ceilings must be positive")
    if p["clause"] not in {"yes", "no"}:
        raise CardError("clause must read yes or no")
    ids: list[str] = []
    total = Decimal(0)
    over = 0
    for _, row in _records(pairs, "Lines"):
        match = re.match(r"^(\S+) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)$", row)
        if match is None:
            raise CardError("Lines records must read ID QTY UNIT_PRICE")
        line_id, qty_text, price_text = match.groups()
        qty, price = _dec(qty_text, "qty"), _dec(price_text, "price")
        if qty <= 0 or price < 0:
            raise CardError("line quantity must be positive and price must not be negative")
        ids.append(line_id)
        total += qty * price
        over += 1 if price > ceiling else 0
    expired = expiry < po_date
    clause_ok = p["clause"] == "yes"
    council_needed = total > council_cap
    out = [
        ("entity", entity),
        ("date", date),
        ("lines", str(len(ids))),
        ("po_ct", _money(total)),
        ("over_ceiling", str(over)),
        ("expired", _yes(expired)),
        ("clause_ok", _yes(clause_ok)),
        ("council_needed", _yes(council_needed)),
        ("verdict", _verdict(not expired and clause_ok and over == 0)),
    ]
    return out, [entity, date, *ids]


def _solve_coroner(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "SLA", ("tox", "dc", "year"))
    tox_limit, dc_limit = _int(p["tox"], "tox"), _int(p["dc"], "dc")
    year = _int(p["year"], "year")
    if tox_limit <= 0 or dc_limit <= 0:
        raise CardError("SLA days must be positive")
    ids: list[str] = []
    dc_breach = tox_breach = 0
    property_total = 0
    for _, row in _records(pairs, "Cases"):
        match = re.match(r"^(\S+) (\d{4}) (\d{4}) (\d{4}) (\d{4}) (\d+)$", row)
        if match is None:
            raise CardError("Cases records must read ID INTAKE AUTOPSY TOX RELEASE ITEMS")
        case_id, intake_text, autopsy_text, tox_text, release_text, items_text = match.groups()
        intake = _md_date(year, intake_text, "intake")
        autopsy = _md_date(year, autopsy_text, "autopsy")
        tox_done = _md_date(year, tox_text, "tox")
        release = _md_date(year, release_text, "release")
        ids.append(case_id)
        dc_breach += 1 if _business_days(autopsy, release) > dc_limit else 0
        tox_breach += 1 if _business_days(intake, tox_done) > tox_limit else 0
        property_total += int(items_text)
    out = [
        ("entity", entity),
        ("date", date),
        ("cases", str(len(ids))),
        ("dc_breach", str(dc_breach)),
        ("tox_breach", str(tox_breach)),
        ("property_total", str(property_total)),
        ("verdict", _verdict(dc_breach == 0 and tox_breach == 0)),
    ]
    return out, [entity, date, *ids]


def _solve_council(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Rules", ("readings", "majority"))
    readings, majority = _int(p["readings"], "readings"), _int(p["majority"], "majority")
    if readings <= 0 or majority <= 0:
        raise CardError("Rules values must be positive")
    ids: list[str] = []
    reading_fail = fiscal_fail = vote_fail = passed = 0
    for _, row in _records(pairs, "Ordinances"):
        match = re.match(r"^(\S+) (\d{6}) (\d{6}) (yes|no) (\d+) (\d+)$", row)
        if match is None:
            raise CardError("Ordinances records must read ID FIRST SECOND FISCAL YES NO")
        ord_id, first_text, second_text, fiscal, yes_text, no_text = match.groups()
        first = _date6(first_text, "first")
        second = _date6(second_text, "second")
        yes, no = int(yes_text), int(no_text)
        ids.append(ord_id)
        reading_ok = readings == 2 and first < second
        fiscal_ok = fiscal == "yes"
        vote_ok = yes >= majority and yes > no
        reading_fail += 0 if reading_ok else 1
        fiscal_fail += 0 if fiscal_ok else 1
        vote_fail += 0 if vote_ok else 1
        passed += 1 if reading_ok and fiscal_ok and vote_ok else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("ordinances", str(len(ids))),
        ("reading_fail", str(reading_fail)),
        ("fiscal_fail", str(fiscal_fail)),
        ("vote_fail", str(vote_fail)),
        ("passed", str(passed)),
        ("verdict", _verdict(passed == len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_speedy(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Clock", ("limit",))
    limit = _int(p["limit"], "limit")
    if limit <= 0:
        raise CardError("Clock limit must be positive")
    ids: list[str] = []
    net_total = 0
    max_net = 0
    worst = ""
    over = 0
    for _, row in _records(pairs, "Dockets"):
        match = re.match(r"^(\S+) (\d{6}) (\d{6}) (\d+) (\d+)$", row)
        if match is None:
            raise CardError("Dockets records must read ID ARRAIGN TRIAL DEFENSE COMPETENCY")
        dock_id, arraign_text, trial_text, defense_text, competency_text = match.groups()
        arraign = _date6(arraign_text, "arraign")
        trial = _date6(trial_text, "trial")
        if trial < arraign:
            raise CardError("a trial date must not precede its arraignment")
        net = max(0, (trial - arraign).days - int(defense_text) - int(competency_text))
        ids.append(dock_id)
        net_total += net
        if net > max_net:
            max_net = net
            worst = dock_id
        over += 1 if net > limit else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("dockets", str(len(ids))),
        ("net_days", str(net_total)),
        ("max_net", str(max_net)),
        ("over_limit", str(over)),
        ("worst_case", worst),
        ("verdict", _verdict(over == 0)),
    ]
    return out, [entity, date, *ids]


def _clock(mins: int) -> str:
    return format(mins // 60, "02d") + format(mins % 60, "02d")


def _solve_crossing(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Bell", ("am", "pm", "early", "lead"))
    am = _minutes(p["am"], "am")
    pm = _minutes(p["pm"], "pm")
    early = _minutes(p["early"], "early")
    lead = _int(p["lead"], "lead")
    if lead < 0:
        raise CardError("lead must not be negative")
    ids: list[str] = []
    events: list[tuple[str, str, str]] = []
    early_shifts = 0
    skipped = 0
    for _, row in _records(pairs, "Calendar"):
        match = re.match(r"^(\d{6}) (normal|early|holiday)$", row)
        if match is None:
            raise CardError("Calendar records must read YYMMDD normal, early, or holiday")
        day_text, kind = match.groups()
        day = _date6(day_text, "calendar")
        ids.append(day_text)
        if day.weekday() >= 5 or kind == "holiday":
            skipped += 1
            continue
        stamp = day.strftime("%Y%m%d")
        events.append((stamp, "AM", _clock(am - lead) + "-" + _clock(am)))
        end = early if kind == "early" else pm
        events.append((stamp, "PM", _clock(end - lead) + "-" + _clock(end)))
        if kind == "early":
            early_shifts += 1
    if not events:
        raise CardError("Calendar needs at least one working day")
    first = events[0][0] + " " + events[0][1] + " " + events[0][2]
    last = events[-1][0] + " " + events[-1][1] + " " + events[-1][2]
    out = [
        ("entity", entity),
        ("date", date),
        ("days", str(len(ids))),
        ("shifts", str(len(events))),
        ("early_shifts", str(early_shifts)),
        ("skipped", str(skipped)),
        ("event_first", first),
        ("event_last", last),
        ("verdict", _verdict(len(events) > 0)),
    ]
    return out, [entity, date, *ids]


def _solve_tax(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Cert", ("rate", "premium", "advert", "mail"))
    rate = _dec(p["rate"], "rate")
    premium = _dec(p["premium"], "premium")
    advert, mail = _dec(p["advert"], "advert"), _dec(p["mail"], "mail")
    if rate < 0 or premium < 0 or advert < 0 or mail < 0:
        raise CardError("Cert values must not be negative")
    ids: list[str] = []
    face_total = interest_total = fee_total = premium_total = payoff_total = Decimal(0)
    for _, row in _records(pairs, "Liens"):
        match = re.match(r"^(\S+) (\d{6}) (\d+(?:\.\d+)?) (\d{6})$", row)
        if match is None:
            raise CardError("Liens records must read ID SALE FACE REDEEM")
        lien_id, sale_text, face_text, redeem_text = match.groups()
        sale = _date6(sale_text, "sale")
        redeem = _date6(redeem_text, "redeem")
        if redeem < sale:
            raise CardError("a redemption date must not precede its sale date")
        face = _dec(face_text, "face")
        if face <= 0:
            raise CardError("face value must be positive")
        days = (redeem - sale).days
        interest = face * rate / Decimal(100) * Decimal(days) / Decimal(365)
        fee = advert + mail
        buyer = face * premium / Decimal(100)
        ids.append(lien_id)
        face_total += face
        interest_total += interest
        fee_total += fee
        premium_total += buyer
        payoff_total += face + interest + fee + buyer
    out = [
        ("entity", entity),
        ("date", date),
        ("liens", str(len(ids))),
        ("face_ct", _money(face_total)),
        ("interest_ct", _money(interest_total)),
        ("fee_ct", _money(fee_total)),
        ("premium_ct", _money(premium_total)),
        ("payoff_ct", _money(payoff_total)),
        ("verdict", _verdict(payoff_total >= face_total)),
    ]
    return out, [entity, date, *ids]


def _solve_demo(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Permit", ("historic", "disconnect"))
    required = _int(p["disconnect"], "disconnect")
    if required < 0:
        raise CardError("disconnect must not be negative")
    ids: list[str] = []
    neshaps_fail = utility_fail = historic_fail = released = 0
    for _, row in _records(pairs, "Sites"):
        match = re.match(r"^(\S+) (yes|no) (yes|no) (yes|no) (yes|no) (yes|no) (\S+)$", row)
        if match is None:
            raise CardError("Sites records must read ID SURVEY MANIFEST GAS ELEC WATER HISTORIC")
        site_id, survey, manifest, gas, elec, water, historic = match.groups()
        ids.append(site_id)
        neshaps_ok = survey == "yes" and manifest == "yes"
        utility_ok = sum(1 for flag in (gas, elec, water) if flag == "yes") >= required
        historic_ok = historic == p["historic"]
        neshaps_fail += 0 if neshaps_ok else 1
        utility_fail += 0 if utility_ok else 1
        historic_fail += 0 if historic_ok else 1
        released += 1 if neshaps_ok and utility_ok and historic_ok else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("sites", str(len(ids))),
        ("neshaps_fail", str(neshaps_fail)),
        ("utility_fail", str(utility_fail)),
        ("historic_fail", str(historic_fail)),
        ("released", str(released)),
        ("verdict", _verdict(released == len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_evidence(pairs):
    entity, date = _brief(pairs)
    review = _date(date, "Date")
    p = _params(pairs, "Custody", ("appeal", "order"))
    appeal_days = _int(p["appeal"], "appeal")
    if appeal_days < 0:
        raise CardError("appeal must not be negative")
    if p["order"] not in {"yes", "no"}:
        raise CardError("order must read yes or no")
    ids: list[str] = []
    chain_fail = appeal_open = order_fail = destroy_ok = 0
    for _, row in _records(pairs, "Items"):
        match = re.match(r"^(\S+) (\d{6}) (\d+) (yes|no)$", row)
        if match is None:
            raise CardError("Items records must read ID CLOSED MOVES ORDER")
        item_id, closed_text, moves_text, order = match.groups()
        closed = _date6(closed_text, "closed")
        moves = int(moves_text)
        ids.append(item_id)
        chain_ok = moves >= 2
        appeal_ok = (review - closed).days > appeal_days
        order_ok = order == p["order"]
        chain_fail += 0 if chain_ok else 1
        appeal_open += 0 if appeal_ok else 1
        order_fail += 0 if order_ok else 1
        destroy_ok += 1 if chain_ok and appeal_ok and order_ok else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("items", str(len(ids))),
        ("chain_fail", str(chain_fail)),
        ("appeal_open", str(appeal_open)),
        ("order_fail", str(order_fail)),
        ("destroy_ok", str(destroy_ok)),
        ("verdict", _verdict(destroy_ok == len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_exec(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Session", ("allowed", "majority"))
    allowed = {part.strip() for part in p["allowed"].split(",") if part.strip()}
    majority = _int(p["majority"], "majority")
    if not allowed or majority <= 0:
        raise CardError("Session rules need allowed citations and a positive majority")
    ids: list[str] = []
    citation_fail = vote_fail = reconvene_fail = valid = 0
    for _, row in _records(pairs, "Motions"):
        match = re.match(r"^(\S+) (\S+) (\d+) (\d+) (yes|no)$", row)
        if match is None:
            raise CardError("Motions records must read ID CITATION YES NO RECONVENED")
        motion_id, citation, yes_text, no_text, recon = match.groups()
        yes, no = int(yes_text), int(no_text)
        ids.append(motion_id)
        citation_ok = citation in allowed
        vote_ok = yes >= majority and yes > no
        recon_ok = recon == "yes"
        citation_fail += 0 if citation_ok else 1
        vote_fail += 0 if vote_ok else 1
        reconvene_fail += 0 if recon_ok else 1
        valid += 1 if citation_ok and vote_ok and recon_ok else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("motions", str(len(ids))),
        ("citation_fail", str(citation_fail)),
        ("vote_fail", str(vote_fail)),
        ("reconvene_fail", str(reconvene_fail)),
        ("valid", str(valid)),
        ("verdict", _verdict(valid == len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_expunge(pairs):
    entity, date = _brief(pairs)
    review = _date(date, "Date")
    p = _params(pairs, "Relief", ("wait", "excluded"))
    wait = _int(p["wait"], "wait")
    excluded = {part.strip() for part in p["excluded"].split(",") if part.strip()}
    if wait < 0:
        raise CardError("wait must not be negative")
    ids: list[str] = []
    excluded_hits = balance_due = wait_ok_count = eligible = 0
    for _, row in _records(pairs, "Petitions"):
        match = re.match(r"^(\S+) (\d{6}) (\d{6}) (\d+(?:\.\d+)?) (\S+)$", row)
        if match is None:
            raise CardError("Petitions records must read ID DISPOSITION COMPLETION BALANCE OFFENSE")
        pet_id, disposition_text, completion_text, balance_text, offense = match.groups()
        _date6(disposition_text, "disposition")
        completion = _date6(completion_text, "completion")
        balance = _dec(balance_text, "balance")
        ids.append(pet_id)
        is_excluded = offense in excluded
        zero = balance == 0
        waited = (review - completion).days >= wait * 365
        excluded_hits += 1 if is_excluded else 0
        balance_due += 0 if zero else 1
        wait_ok_count += 1 if waited else 0
        eligible += 1 if not is_excluded and zero and waited else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("petitions", str(len(ids))),
        ("excluded", str(excluded_hits)),
        ("balance_due", str(balance_due)),
        ("wait_ok", str(wait_ok_count)),
        ("eligible", str(eligible)),
        ("verdict", _verdict(eligible == len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_bfe(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Flood", ("bfe", "freeboard"))
    bfe = _dec(p["bfe"], "bfe")
    freeboard = _dec(p["freeboard"], "freeboard")
    if bfe < 0 or freeboard < 0:
        raise CardError("Flood values must not be negative")
    required = bfe + freeboard
    ids: list[str] = []
    floor_fail = equip_fail = compliant = 0
    for _, row in _records(pairs, "Elevations"):
        match = re.match(r"^(\S+) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)$", row)
        if match is None:
            raise CardError("Elevations records must read ID LOWEST_FLOOR EQUIPMENT")
        site_id, floor_text, equip_text = match.groups()
        floor, equip = _dec(floor_text, "floor"), _dec(equip_text, "equipment")
        ids.append(site_id)
        floor_ok = floor >= required
        equip_ok = equip >= required
        floor_fail += 0 if floor_ok else 1
        equip_fail += 0 if equip_ok else 1
        compliant += 1 if floor_ok and equip_ok else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("sites", str(len(ids))),
        ("required_ft", _trim(required)),
        ("floor_fail", str(floor_fail)),
        ("equip_fail", str(equip_fail)),
        ("compliant", str(compliant)),
        ("verdict", _verdict(compliant == len(ids))),
    ]
    return out, [entity, date, *ids]


def _solve_equipment(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Rates", ("truck", "saw", "gen"))
    rates = {
        "truck": _dec(p["truck"], "truck"),
        "saw": _dec(p["saw"], "saw"),
        "gen": _dec(p["gen"], "gen"),
    }
    if min(rates.values()) < 0:
        raise CardError("Rates must not be negative")
    ids: list[str] = []
    active_total = standby_total = Decimal(0)
    reimb = Decimal(0)
    for _, row in _records(pairs, "Equipment"):
        match = re.match(r"^(\S+) (truck|saw|gen) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)$", row)
        if match is None:
            raise CardError("Equipment records must read ID truck, saw, or gen with ACTIVE STANDBY hours")
        unit_id, kind, active_text, standby_text = match.groups()
        active, standby = _dec(active_text, "active"), _dec(standby_text, "standby")
        if active < 0 or standby < 0:
            raise CardError("equipment hours must not be negative")
        ids.append(unit_id)
        active_total += active
        standby_total += standby
        reimb += active * rates[kind]
    out = [
        ("entity", entity),
        ("date", date),
        ("units", str(len(ids))),
        ("active_hours", _trim(active_total)),
        ("standby_hours", _trim(standby_total)),
        ("reimb_ct", _money(reimb)),
        ("verdict", _verdict(reimb >= 0)),
    ]
    return out, [entity, date, *ids]


def _solve_force(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Force", ("fringe", "mult"))
    fringe = _dec(p["fringe"], "fringe")
    mult = _dec(p["mult"], "mult")
    if fringe < 0 or mult <= 0:
        raise CardError("Force fringe must not be negative and mult must be positive")
    ids: list[str] = []
    eligible_ot = ineligible_ot = Decimal(0)
    ot_ct = Decimal(0)
    for _, row in _records(pairs, "Timesheets"):
        match = re.match(r"^(\S+) ([A-Z]) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)$", row)
        if match is None:
            raise CardError("Timesheets records must read ID A or B OT_HOURS RATE")
        sheet_id, category, ot_text, rate_text = match.groups()
        hours, rate = _dec(ot_text, "hours"), _dec(rate_text, "rate")
        if hours < 0 or rate < 0:
            raise CardError("timesheet hours and rate must not be negative")
        ids.append(sheet_id)
        if category in {"A", "B"}:
            eligible_ot += hours
            ot_ct += hours * rate * mult
        else:
            ineligible_ot += hours
    fringe_ct = ot_ct * fringe / Decimal(100)
    total = ot_ct + fringe_ct
    out = [
        ("entity", entity),
        ("date", date),
        ("timesheets", str(len(ids))),
        ("eligible_ot", _trim(eligible_ot)),
        ("ineligible_ot", _trim(ineligible_ot)),
        ("ot_ct", _money(ot_ct)),
        ("fringe_ct", _money(fringe_ct)),
        ("total_ct", _money(total)),
        ("verdict", _verdict(total >= 0)),
    ]
    return out, [entity, date, *ids]


def _solve_fuel(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Fleet", ("tank", "mpg", "shift"))
    tank = _dec(p["tank"], "tank")
    mpg_min = _dec(p["mpg"], "mpg")
    shift_start, shift_end = _window(p["shift"], "shift")
    if tank <= 0 or mpg_min < 0:
        raise CardError("Fleet tank must be positive and mpg must not be negative")
    ids: list[str] = []
    tank_over = odo_bad = grade_bad = off_shift = mpg_bad = 0
    last: dict[str, tuple[Decimal, Decimal]] = {}
    for _, row in _records(pairs, "Fuel"):
        match = re.match(r"^(\S+) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?) (\S+) (\d{4})$", row)
        if match is None:
            raise CardError("Fuel records must read ID ODOMETER GALLONS GRADE HHMM")
        vehicle, odo_text, gal_text, grade, time_text = match.groups()
        odo, gallons = _dec(odo_text, "odometer"), _dec(gal_text, "gallons")
        if gallons <= 0:
            raise CardError("fuel gallons must be positive")
        clock = int(time_text[:2]) * 60 + int(time_text[2:])
        if not TIME_RE.match(time_text[:2] + ":" + time_text[2:]):
            raise CardError("fuel time must read HHMM")
        ids.append(vehicle)
        tank_over += 1 if gallons > tank else 0
        grade_bad += 1 if grade != "regular" else 0
        off_shift += 1 if not shift_start <= clock <= shift_end else 0
        previous = last.get(vehicle)
        if previous is not None:
            prev_odo, prev_gallons = previous
            if odo <= prev_odo:
                odo_bad += 1
            else:
                mpg = (odo - prev_odo) / gallons
                mpg_bad += 1 if mpg < mpg_min else 0
            _ = prev_gallons
        last[vehicle] = (odo, gallons)
    out = [
        ("entity", entity),
        ("date", date),
        ("transactions", str(len(ids))),
        ("tank_over", str(tank_over)),
        ("odo_bad", str(odo_bad)),
        ("grade_bad", str(grade_bad)),
        ("off_shift", str(off_shift)),
        ("mpg_bad", str(mpg_bad)),
        ("verdict", _verdict(tank_over + odo_bad + grade_bad + off_shift + mpg_bad == 0)),
    ]
    return out, [entity, date, *ids]


def _solve_flsa(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Period", ("days", "kind", "rate"))
    days = _int(p["days"], "days")
    kind = p["kind"]
    rate = _dec(p["rate"], "rate")
    if days not in {14, 28} or kind not in {"police", "fire"} or rate <= 0:
        raise CardError("Period needs 14 or 28 days, police or fire, and a positive rate")
    table = {
        ("police", 14): 86,
        ("police", 28): 171,
        ("fire", 14): 106,
        ("fire", 28): 212,
    }
    threshold = table[(kind, days)]
    ids: list[str] = []
    hours_total = trade_total = ot_hours = Decimal(0)
    for _, row in _records(pairs, "Shifts"):
        match = re.match(r"^(\S+) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)$", row)
        if match is None:
            raise CardError("Shifts records must read ID HOURS TRADE_HOURS")
        emp_id, hours_text, trade_text = match.groups()
        hours, trade = _dec(hours_text, "hours"), _dec(trade_text, "trade")
        if hours < 0 or trade < 0 or trade > hours:
            raise CardError("shift hours must be nonnegative and trade must not exceed hours")
        ids.append(emp_id)
        hours_total += hours
        trade_total += trade
        ot_hours += max(Decimal(0), hours - trade - Decimal(threshold))
    ot_ct = ot_hours * rate * Decimal("1.5")
    out = [
        ("entity", entity),
        ("date", date),
        ("employees", str(len(ids))),
        ("hours_total", _trim(hours_total)),
        ("trade_total", _trim(trade_total)),
        ("threshold", str(threshold)),
        ("ot_hours", _trim(ot_hours)),
        ("ot_ct", _money(ot_ct)),
        ("verdict", _verdict(ot_hours >= 0)),
    ]
    return out, [entity, date, *ids]


def _solve_foia_appeal(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "FOIA", ("base", "ext", "appeal"))
    base, ext, appeal = _int(p["base"], "base"), _int(p["ext"], "ext"), _int(p["appeal"], "appeal")
    if min(base, ext, appeal) < 0:
        raise CardError("FOIA day counts must not be negative")
    ids: list[str] = []
    latest_deadline = None
    latest_appeal = None
    toll_total = 0
    late = 0
    for _, row in _records(pairs, "Requests"):
        match = re.match(r"^(\S+) (\d{6}) (\d+) (\d{6})$", row)
        if match is None:
            raise CardError("Requests records must read ID RECEIVED TOLL_DAYS APPEAL_DATE")
        req_id, received_text, toll_text, appeal_text = match.groups()
        received = _date6(received_text, "received")
        appeal_date = _date6(appeal_text, "appeal")
        toll = int(toll_text)
        ids.append(req_id)
        toll_total += toll
        deadline = _add_business_days(received, base + ext + toll)
        due = _add_business_days(deadline, appeal)
        latest_deadline = deadline if latest_deadline is None or deadline > latest_deadline else latest_deadline
        latest_appeal = due if latest_appeal is None or due > latest_appeal else latest_appeal
        late += 1 if appeal_date > due else 0
    out = [
        ("entity", entity),
        ("date", date),
        ("requests", str(len(ids))),
        ("base_days", str(base)),
        ("ext_days", str(ext)),
        ("toll_days", str(toll_total)),
        ("deadline", latest_deadline.isoformat()),
        ("appeal_due", latest_appeal.isoformat()),
        ("appeal_late", str(late)),
        ("verdict", _verdict(late == 0)),
    ]
    return out, [entity, date, *ids]


def _solve_foia_fee(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Fees", ("search", "review", "copy", "tier"))
    search_rate = _dec(p["search"], "search")
    review_rate = _dec(p["review"], "review")
    copy_rate = _dec(p["copy"], "copy")
    tier = p["tier"]
    if min(search_rate, review_rate, copy_rate) < 0:
        raise CardError("Fees rates must not be negative")
    if tier not in {"commercial", "news", "edu", "noncommercial"}:
        raise CardError("tier must be commercial, news, edu, or noncommercial")
    free_allowance = tier != "commercial"
    ids: list[str] = []
    search_ct = review_ct = copy_ct = Decimal(0)
    for _, row in _records(pairs, "Quotes"):
        match = re.match(r"^(\S+) (\d+(?:\.\d+)?) (\d+(?:\.\d+)?) (\d+)$", row)
        if match is None:
            raise CardError("Quotes records must read ID SEARCH_HOURS REVIEW_HOURS PAGES")
        quote_id, search_text, review_text, pages_text = match.groups()
        search_hours = _dec(search_text, "search hours")
        review_hours = _dec(review_text, "review hours")
        pages = int(pages_text)
        if search_hours < 0 or review_hours < 0 or pages < 0:
            raise CardError("quote hours and pages must not be negative")
        ids.append(quote_id)
        bill_search = max(Decimal(0), search_hours - Decimal(2)) if free_allowance else search_hours
        bill_pages = max(0, pages - 100) if free_allowance else pages
        search_ct += bill_search * search_rate
        review_ct += (review_hours if tier == "commercial" else Decimal(0)) * review_rate
        copy_ct += Decimal(bill_pages) * copy_rate
    total = search_ct + review_ct + copy_ct
    out = [
        ("entity", entity),
        ("date", date),
        ("quotes", str(len(ids))),
        ("tier", tier),
        ("search_ct", _money(search_ct)),
        ("review_ct", _money(review_ct)),
        ("copy_ct", _money(copy_ct)),
        ("total_ct", _money(total)),
        ("verdict", _verdict(total >= 0)),
    ]
    return out, [entity, date, *ids]


def _solve_vaughn(pairs):
    entity, date = _brief(pairs)
    p = _params(pairs, "Batch", ("total",))
    total_pages = _int(p["total"], "total")
    if total_pages <= 0:
        raise CardError("Batch total pages must be positive")
    valid_codes = {f"(b)({index})" for index in range(1, 10)}
    ids: list[str] = []
    invalid = 0
    withheld = released = 0
    for _, row in _records(pairs, "Documents"):
        match = re.match(r"^(\S+) (\(b\)\(\d+\)|none) (\d+) (withheld|partial|released)$", row)
        if match is None:
            raise CardError("Documents records must read ID CODE PAGES withheld, partial, or released")
        doc_id, code, pages_text, status = match.groups()
        pages = int(pages_text)
        ids.append(doc_id)
        if status == "released":
            if code != "none":
                invalid += 1
            released += pages
        else:
            if code not in valid_codes:
                invalid += 1
            withheld += pages
    page_tie = withheld + released == total_pages
    out = [
        ("entity", entity),
        ("date", date),
        ("documents", str(len(ids))),
        ("invalid_code", str(invalid)),
        ("withheld_pages", str(withheld)),
        ("released_pages", str(released)),
        ("page_tie", _yes(page_tie)),
        ("verdict", _verdict(invalid == 0 and page_tie)),
    ]
    return out, [entity, date, *ids]


SOLVERS = {
    "gov-pub-code-enforce-fine-ladder": _solve_fine,
    "gov-pub-contractor-reg-bond-gate": _solve_contractor,
    "gov-pub-coop-piggyback-contract": _solve_coop,
    "gov-pub-coroner-me-case-sla-log": _solve_coroner,
    "gov-pub-council-packet-vote-tie": _solve_council,
    "gov-pub-court-speedy-trial-clock": _solve_speedy,
    "gov-pub-crossing-guard-bell-ics": _solve_crossing,
    "gov-pub-delinquent-tax-redemption": _solve_tax,
    "gov-pub-demo-permit-asbestos-gate": _solve_demo,
    "gov-pub-evidence-custody-destroy": _solve_evidence,
    "gov-pub-exec-session-motion-qa": _solve_exec,
    "gov-pub-expungement-wait-clock": _solve_expunge,
    "gov-pub-fema-bfe-freeboard-chk": _solve_bfe,
    "gov-pub-fema-equip-costcode-tie": _solve_equipment,
    "gov-pub-fema-pa-force-account": _solve_force,
    "gov-pub-fleet-fuelcard-anomaly": _solve_fuel,
    "gov-pub-flsa-7k-police-fire-ot": _solve_flsa,
    "gov-pub-foia-appeal-ext-ics": _solve_foia_appeal,
    "gov-pub-foia-fee-waiver-calc": _solve_foia_fee,
    "gov-pub-foia-vaughn-exemption-log": _solve_vaughn,
}


def _solved(task_id: str, pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    answer, ground = SOLVERS[task_id](pairs)
    rows = [answer[0], answer[1], ("ids", " ".join(ground[2:])), *answer[2:]]
    return rows, ground



class _Card:
    __slots__ = ("task_id", "pairs")

    def __init__(self, task_id: str, pairs: list[tuple[str, str]]) -> None:
        self.task_id = task_id
        self.pairs = pairs


def _label_key(text: str) -> str:
    return text.strip().casefold()


def _parse_card(output: str) -> tuple[_Card | None, list[str]]:
    try:
        card = json.loads(output)
    except (TypeError, ValueError):
        return None, ["FIX: the output is not valid JSON."]
    if not isinstance(card, dict):
        return None, ["FIX: the output must be one JSON object with exactly task_id and lines."]
    if set(card) != {"task_id", "lines"}:
        return None, ["FIX: the output must be one JSON object with exactly task_id and lines."]
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    try:
        pairs = _parse_lines(card.get("lines"))
    except CardError as exc:
        return None, [f"FIX: {exc}."]
    return _Card(task_id, pairs), []


def _source_pairs(input_text: str) -> tuple[str | None, list[tuple[str, str]], list[str]]:
    try:
        source = json.loads(input_text)
    except (TypeError, ValueError):
        return None, [], ["FIX: the input card is missing or malformed."]
    if not isinstance(source, dict) or set(source) != {"task_id", "lines"}:
        return None, [], ["FIX: the input card is missing or malformed."]
    source_id = source.get("task_id")
    if not isinstance(source_id, str) or source_id not in TASK_IDS:
        return None, [], ["FIX: the input card task_id must be one of the twenty supported task ids."]
    try:
        pairs = _parse_lines(source.get("lines"))
    except CardError as exc:
        return None, [], [f"FIX: the input card lines are invalid: {exc}."]
    cue = _cue(source.get("lines"))
    cue_task = _resolve_task(cue) if cue is not None else None
    if source_id not in matched_tasks(pairs):
        return None, [], ["FIX: the input card lines do not match its declared task_id keys."]
    if cue_task is not None and cue_task != source_id:
        return None, [], ["FIX: the input card lines do not match its declared task_id keys."]
    return source_id, pairs, []


def _diff_rows(want: list[tuple[str, str]], card: _Card) -> list[str]:
    if len(card.pairs) != len(want):
        return [f"FIX: lines must hold {len(want)} rows for this task."]
    fixes: list[str] = []
    for index, (label, value) in enumerate(want):
        got_label, got_value = card.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif got_value != value:
            fixes.append(f"FIX: lines[{index}] must copy the {label} value from the input card exactly.")
    return fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    card, fixes = _parse_card(output)
    if card is None:
        return fixes
    source_id, source_pairs, fixes = _source_pairs(input_text)
    if fixes:
        return fixes
    if card.task_id != source_id:
        return ["FIX: task_id must equal the input card task_id."]
    try:
        want, ground = _solved(source_id, source_pairs)
    except CardError as exc:
        return [f"FIX: the input card is invalid: {exc}."]
    except Exception:
        return ["FIX: the input card could not be solved."]
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    for token in ground:
        if token not in input_text:
            return ["FIX: a lines entry must copy its identifier, name, or date from the input card."]
    return []


def _grade_exact(got: _Card, exp: list[tuple[str, str]], labels: tuple[str, ...]) -> list[str]:
    labels = (labels[0], labels[1], "ids", *labels[2:])
    if tuple(label for label, _ in exp) != labels:
        return ["FAIL: The case expected card is malformed for this task."]
    if len(got.pairs) != len(labels):
        return [f"FAIL: lines must hold {len(labels)} rows for this task."]
    fixes: list[str] = []
    for index, label in enumerate(labels):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif got_value != exp[index][1]:
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _val(exp: list[tuple[str, str]], label: str) -> str:
    for name, value in exp:
        if name == label:
            return value
    return ""


def _num(exp: list[tuple[str, str]], label: str) -> Decimal:
    return _dec(_val(exp, label), label)


def _invariant(fixes: list[str], ok: bool, note: str) -> list[str]:
    if fixes:
        return fixes
    return [] if ok else [f"FAIL: {note}"]


def _grade_fine(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "citations", "cure_days", "uncured_days", "tier1_days", "tier2_days", "tier3_days", "fine_ct", "capped", "verdict"))
    return _invariant(fixes, _num(exp, "uncured_days") == _num(exp, "tier1_days") + _num(exp, "tier2_days") + _num(exp, "tier3_days"), "fine days must sum across tiers")


def _grade_contractor(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "contractors", "license_fail", "bond_fail", "wc_fail", "valid", "verdict"))
    return _invariant(fixes, _num(exp, "valid") <= _num(exp, "contractors") and max(_num(exp, "license_fail"), _num(exp, "bond_fail"), _num(exp, "wc_fail")) <= _num(exp, "contractors"), "contractor gate counts cannot exceed contractors")


def _grade_coop(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "lines", "po_ct", "over_ceiling", "expired", "clause_ok", "council_needed", "verdict"))
    return _invariant(fixes, _num(exp, "po_ct") >= 0 and _num(exp, "over_ceiling") <= _num(exp, "lines"), "line totals must reconcile")


def _grade_coroner(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "cases", "dc_breach", "tox_breach", "property_total", "verdict"))
    return _invariant(fixes, _num(exp, "dc_breach") <= _num(exp, "cases") and _num(exp, "tox_breach") <= _num(exp, "cases"), "breach counts cannot exceed cases")


def _grade_council(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "ordinances", "reading_fail", "fiscal_fail", "vote_fail", "passed", "verdict"))
    return _invariant(fixes, _num(exp, "passed") <= _num(exp, "ordinances") and max(_num(exp, "reading_fail"), _num(exp, "fiscal_fail"), _num(exp, "vote_fail")) <= _num(exp, "ordinances"), "ordinance gate counts cannot exceed ordinances")


def _grade_speedy(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "dockets", "net_days", "max_net", "over_limit", "worst_case", "verdict"))
    return _invariant(fixes, _num(exp, "max_net") <= _num(exp, "net_days") and _num(exp, "over_limit") <= _num(exp, "dockets"), "net days and over-limit counts must reconcile")


def _grade_crossing(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "days", "shifts", "early_shifts", "skipped", "event_first", "event_last", "verdict"))
    return _invariant(fixes, _num(exp, "shifts") == (_num(exp, "days") - _num(exp, "skipped")) * 2, "each working day gets an AM and a PM shift")


def _grade_tax(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "liens", "face_ct", "interest_ct", "fee_ct", "premium_ct", "payoff_ct", "verdict"))
    return _invariant(fixes, _num(exp, "payoff_ct") == _num(exp, "face_ct") + _num(exp, "interest_ct") + _num(exp, "fee_ct") + _num(exp, "premium_ct"), "payoff must equal face plus interest, fees, and premium")


def _grade_demo(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "sites", "neshaps_fail", "utility_fail", "historic_fail", "released", "verdict"))
    return _invariant(fixes, _num(exp, "released") <= _num(exp, "sites") and max(_num(exp, "neshaps_fail"), _num(exp, "utility_fail"), _num(exp, "historic_fail")) <= _num(exp, "sites"), "permit gate counts cannot exceed sites")


def _grade_evidence(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "items", "chain_fail", "appeal_open", "order_fail", "destroy_ok", "verdict"))
    return _invariant(fixes, _num(exp, "destroy_ok") <= _num(exp, "items") and max(_num(exp, "chain_fail"), _num(exp, "appeal_open"), _num(exp, "order_fail")) <= _num(exp, "items"), "evidence gate counts cannot exceed items")


def _grade_exec(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "motions", "citation_fail", "vote_fail", "reconvene_fail", "valid", "verdict"))
    return _invariant(fixes, _num(exp, "valid") <= _num(exp, "motions") and max(_num(exp, "citation_fail"), _num(exp, "vote_fail"), _num(exp, "reconvene_fail")) <= _num(exp, "motions"), "motion gate counts cannot exceed motions")


def _grade_expunge(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "petitions", "excluded", "balance_due", "wait_ok", "eligible", "verdict"))
    return _invariant(fixes, _num(exp, "eligible") <= _num(exp, "wait_ok") and _num(exp, "excluded") <= _num(exp, "petitions"), "eligibility must respect waits and exclusions")


def _grade_bfe(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "sites", "required_ft", "floor_fail", "equip_fail", "compliant", "verdict"))
    return _invariant(fixes, _num(exp, "compliant") <= _num(exp, "sites") and _num(exp, "floor_fail") <= _num(exp, "sites"), "elevation failures and compliant sites cannot exceed sites")


def _grade_equipment(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "units", "active_hours", "standby_hours", "reimb_ct", "verdict"))
    return _invariant(fixes, _num(exp, "reimb_ct") >= 0 and _num(exp, "units") >= 0, "equipment reimbursement must be nonnegative")


def _grade_force(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "timesheets", "eligible_ot", "ineligible_ot", "ot_ct", "fringe_ct", "total_ct", "verdict"))
    return _invariant(fixes, _num(exp, "total_ct") == _num(exp, "ot_ct") + _num(exp, "fringe_ct"), "force-account total must equal overtime plus fringe")


def _grade_fuel(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "transactions", "tank_over", "odo_bad", "grade_bad", "off_shift", "mpg_bad", "verdict"))
    return _invariant(fixes, all(_num(exp, label) <= _num(exp, "transactions") for label in ("tank_over", "odo_bad", "grade_bad", "off_shift", "mpg_bad")), "fuel anomaly counts cannot exceed transactions")


def _grade_flsa(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "employees", "hours_total", "trade_total", "threshold", "ot_hours", "ot_ct", "verdict"))
    return _invariant(fixes, _num(exp, "ot_hours") <= _num(exp, "hours_total") and _num(exp, "trade_total") <= _num(exp, "hours_total"), "overtime and trade hours cannot exceed total hours")


def _grade_foia_appeal(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "requests", "base_days", "ext_days", "toll_days", "deadline", "appeal_due", "appeal_late", "verdict"))
    return _invariant(fixes, _date(_val(exp, "deadline"), "deadline") < _date(_val(exp, "appeal_due"), "appeal_due"), "the appeal due date must follow the production deadline")


def _grade_foia_fee(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "quotes", "tier", "search_ct", "review_ct", "copy_ct", "total_ct", "verdict"))
    return _invariant(fixes, _num(exp, "total_ct") == _num(exp, "search_ct") + _num(exp, "review_ct") + _num(exp, "copy_ct"), "fee total must equal search plus review plus copy")


def _grade_vaughn(got, exp):
    fixes = _grade_exact(got, exp, ("entity", "date", "documents", "invalid_code", "withheld_pages", "released_pages", "page_tie", "verdict"))
    return _invariant(fixes, _val(exp, "page_tie") in {"yes", "no"} and _num(exp, "invalid_code") <= _num(exp, "documents"), "every document must carry a valid exemption code or a clean release")


GRADERS = {
    "gov-pub-code-enforce-fine-ladder": _grade_fine,
    "gov-pub-contractor-reg-bond-gate": _grade_contractor,
    "gov-pub-coop-piggyback-contract": _grade_coop,
    "gov-pub-coroner-me-case-sla-log": _grade_coroner,
    "gov-pub-council-packet-vote-tie": _grade_council,
    "gov-pub-court-speedy-trial-clock": _grade_speedy,
    "gov-pub-crossing-guard-bell-ics": _grade_crossing,
    "gov-pub-delinquent-tax-redemption": _grade_tax,
    "gov-pub-demo-permit-asbestos-gate": _grade_demo,
    "gov-pub-evidence-custody-destroy": _grade_evidence,
    "gov-pub-exec-session-motion-qa": _grade_exec,
    "gov-pub-expungement-wait-clock": _grade_expunge,
    "gov-pub-fema-bfe-freeboard-chk": _grade_bfe,
    "gov-pub-fema-equip-costcode-tie": _grade_equipment,
    "gov-pub-fema-pa-force-account": _grade_force,
    "gov-pub-fleet-fuelcard-anomaly": _grade_fuel,
    "gov-pub-flsa-7k-police-fire-ot": _grade_flsa,
    "gov-pub-foia-appeal-ext-ics": _grade_foia_appeal,
    "gov-pub-foia-fee-waiver-calc": _grade_foia_fee,
    "gov-pub-foia-vaughn-exemption-log": _grade_vaughn,
}


def _expected_rows(case: dict) -> tuple[list[tuple[str, str]], list[str]]:
    expected = case.get("expected")
    if not isinstance(expected, dict) or set(expected) != {"task_id", "lines"}:
        return [], ["FAIL: The case expected card is missing or malformed."]
    if not isinstance(expected.get("lines"), list):
        return [], ["FAIL: The case expected card has no lines array."]
    rows: list[tuple[str, str]] = []
    for entry in expected["lines"]:
        if not isinstance(entry, str):
            return [], ["FAIL: The case expected card has a non-string row."]
        match = KEY_RE.match(entry)
        if match is None:
            return [], ["FAIL: The case expected card has a malformed row."]
        rows.append((match.group(1).strip(), match.group(2).strip()))
    return rows, []


def check_grade(case: dict, output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_card(output)
    if card is None:
        return fixes
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != card.task_id:
        return ["FAIL: task_id does not match the expected card."]
    rows, fixes = _expected_rows(case)
    if fixes:
        return fixes
    return GRADERS[card.task_id](card, rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: The checker could not read the case or the output file.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: The checker could not evaluate the card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
