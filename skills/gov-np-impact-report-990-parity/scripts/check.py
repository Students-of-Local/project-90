#!/usr/bin/env python3
"""Deterministic solver for the gov-np-impact-report-990-parity Project 90 skill.

Reads one task card from --input: a JSON object with task_id and lines, where the
four lines are a Task cue, an Entity line with a Date, a unique parameter line and
a unique record line. Dispatches on task_id to twenty dedicated solvers covering
990 report parity, in-kind 8283 thresholds, IRC 4958 review, conservation parcel
inspection, liturgical feast dates, livestream mute mapping, donor cohorts,
major-gift portfolios, matching gifts, meal routes, mentoring contact, missions
readiness, mutual-aid caps, patrol coverage, noncash gift acceptance, peer-to-peer
fee tie-out, parish family links, pastoral-care SLA, petition validity and
precinct cleanup kits. Money and ratio math uses Decimal with ROUND_HALF_UP.
Prints one compact JSON answer card.
"""
from __future__ import annotations

import argparse
import calendar
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "gov-np-impact-report-990-parity",
    "gov-np-inkind-8283-threshold",
    "gov-np-irc4958-excess-benefit",
    "gov-np-landtrust-parcel-steward",
    "gov-np-liturgical-feast-cal-ics",
    "gov-np-livestream-tech-mute-log",
    "gov-np-lybunt-sybunt-retention",
    "gov-np-majorgift-portfolio-bal",
    "gov-np-matching-gift-reconcile",
    "gov-np-meals-on-wheels-route-diet",
    "gov-np-mentor-foster-contact-qa",
    "gov-np-missions-trip-support-chk",
    "gov-np-mutual-aid-dup-cap-audit",
    "gov-np-neighborhood-watch-patrol",
    "gov-np-noncash-gift-accept-chk",
    "gov-np-p2p-fundraise-fee-tieout",
    "gov-np-parish-census-sacrament",
    "gov-np-pastoral-care-visit-sla",
    "gov-np-petition-sig-validity",
    "gov-np-precinct-cleanup-kit-bom",
)

CUES = {
    "gov-np-impact-report-990-parity": "Impact 990 parity",
    "gov-np-inkind-8283-threshold": "In-kind 8283 flags",
    "gov-np-irc4958-excess-benefit": "4958 benefit review",
    "gov-np-landtrust-parcel-steward": "Parcel steward QA",
    "gov-np-liturgical-feast-cal-ics": "Easter feast offsets",
    "gov-np-livestream-tech-mute-log": "Livestream mute map",
    "gov-np-lybunt-sybunt-retention": "LYBUNT SYBUNT split",
    "gov-np-majorgift-portfolio-bal": "Portfolio cap 150",
    "gov-np-matching-gift-reconcile": "Match gift tie-out",
    "gov-np-meals-on-wheels-route-diet": "Meal route diet QA",
    "gov-np-mentor-foster-contact-qa": "Mentor 30-day contact",
    "gov-np-missions-trip-support-chk": "Missions support gate",
    "gov-np-mutual-aid-dup-cap-audit": "Mutual aid dup cap",
    "gov-np-neighborhood-watch-patrol": "Patrol pair coverage",
    "gov-np-noncash-gift-accept-chk": "Noncash gift gate",
    "gov-np-p2p-fundraise-fee-tieout": "P2P fee tie-out",
    "gov-np-parish-census-sacrament": "Parish family link",
    "gov-np-pastoral-care-visit-sla": "Pastoral visit SLA",
    "gov-np-petition-sig-validity": "Petition sig audit",
    "gov-np-precinct-cleanup-kit-bom": "Cleanup kit BOM",
}

REQUIRED = {
    "gov-np-impact-report-990-parity": ("Task", "Entity", "Copy", "Form990"),
    "gov-np-inkind-8283-threshold": ("Task", "Entity", "Rules", "Gifts"),
    "gov-np-irc4958-excess-benefit": ("Task", "Entity", "Conduct", "Contracts"),
    "gov-np-landtrust-parcel-steward": ("Task", "Entity", "SLA", "Parcels"),
    "gov-np-liturgical-feast-cal-ics": ("Task", "Entity", "Offsets", "Feasts"),
    "gov-np-livestream-tech-mute-log": ("Task", "Entity", "Shift", "Cues"),
    "gov-np-lybunt-sybunt-retention": ("Task", "Entity", "Years", "Donors"),
    "gov-np-majorgift-portfolio-bal": ("Task", "Entity", "Limits", "Prospects"),
    "gov-np-matching-gift-reconcile": ("Task", "Entity", "Terms", "Claims"),
    "gov-np-meals-on-wheels-route-diet": ("Task", "Entity", "Route", "Clients"),
    "gov-np-mentor-foster-contact-qa": ("Task", "Entity", "Match", "Pairs"),
    "gov-np-missions-trip-support-chk": ("Task", "Entity", "Trip", "Travelers"),
    "gov-np-mutual-aid-dup-cap-audit": ("Task", "Entity", "Aid", "Grants"),
    "gov-np-neighborhood-watch-patrol": ("Task", "Entity", "Watch", "Shifts"),
    "gov-np-noncash-gift-accept-chk": ("Task", "Entity", "Accept", "Assets"),
    "gov-np-p2p-fundraise-fee-tieout": ("Task", "Entity", "Gateway", "Donations"),
    "gov-np-parish-census-sacrament": ("Task", "Entity", "Census", "Households"),
    "gov-np-pastoral-care-visit-sla": ("Task", "Entity", "Care", "Requests"),
    "gov-np-petition-sig-validity": ("Task", "Entity", "Petition", "Signers"),
    "gov-np-precinct-cleanup-kit-bom": ("Task", "Entity", "Kit", "Wards"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-\u2022*][ ]+")
SKIP_LABELS = {"task_id", "task id"}
STAGES = ("identify", "cultivate", "solicit", "steward")
DIETS = {"none", "veg", "low", "salt", "diab"}
PATROL_KINDS = {"none", "theft", "suspicious", "hazard"}


class CardError(Exception):
    """A task card that cannot be solved as printed."""


def _int(text: str, label: str) -> int:
    try:
        return int(text)
    except (TypeError, ValueError) as exc:
        raise CardError(f"{label} must be an integer") from exc


def _date(text: str, label: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(text)
    except (TypeError, ValueError) as exc:
        raise CardError(f"{label} must be an ISO date") from exc


def _q(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), "f")


def _pct(part: int, total: int) -> str:
    if total <= 0:
        raise CardError("a percentage total must be above zero")
    return str(int(_q(Decimal(part) * 100 / Decimal(total), 0)))


def _add_months(day: datetime.date, months: int) -> datetime.date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return datetime.date(year, month, min(day.day, last))


def _norm(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _key_value(text: str) -> tuple[str, str] | None:
    entry = BULLET_RE.sub("", text.strip())
    if " | Date: " in entry and LINE_RE.match(entry) is None:
        return "Entity", entry
    match = LINE_RE.match(entry) or EQ_RE.match(entry)
    if match is None:
        return None
    label = match.group(1).strip()
    if _norm(label) in SKIP_LABELS:
        return None
    return label, match.group(2).strip()


def _parse_lines(lines: object) -> list[tuple[str, str]]:
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        raise CardError("lines must be an array of strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw or ">" in raw:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        parsed = _key_value(raw)
        if parsed is None or not parsed[1]:
            continue
        pairs.append(parsed)
    if not pairs:
        raise CardError("the card has no KEY: value row")
    return pairs


def _one(pairs: list[tuple[str, str]], label: str) -> str:
    want = _norm(label)
    found = [value for name, value in pairs if _norm(name) == want]
    if len(found) != 1:
        raise CardError(f"the brief needs exactly one {label} line")
    return found[0]


def _params(pairs: list[tuple[str, str]], label: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for chunk in _one(pairs, label).split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" not in chunk:
            raise CardError(f"{label} must hold key=value pairs")
        key, value = chunk.split("=", 1)
        key, value = key.strip().lower(), value.strip()
        if not key or not value or key in out:
            raise CardError(f"{label} needs one non-empty key=value pair per field")
        out[key] = value
    if not out:
        raise CardError(f"{label} must hold at least one key=value pair")
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a parameter line is missing its {key} value")


def _recs(pairs: list[tuple[str, str]], label: str, width: int) -> list[list[str]]:
    out: list[list[str]] = []
    for chunk in _one(pairs, label).split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        tokens = chunk.split()
        if len(tokens) != width:
            raise CardError(f"{label} rows must hold {width} fields")
        out.append(tokens)
    if not out:
        raise CardError(f"{label} must hold at least one row")
    return out


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, datetime.date]:
    raw = _one(pairs, "Entity")
    if " | Date: " not in raw:
        raise CardError("the Entity line must hold Entity: name | Date: YYYY-MM-DD")
    name, date_text = raw.split(" | Date: ", 1)
    name = name.strip()
    if not name or "|" in name:
        raise CardError("the Entity line must hold a name before the date")
    return name, _date(date_text.strip(), "Date")


def _head(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    return [("entity", name), ("date", day.isoformat())]


def _cue(pairs: list[tuple[str, str]]) -> str:
    return _one(pairs, "Task")


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        if _cue(pairs) != CUES[task_id]:
            for other in TASK_IDS:
                if other != task_id and _cue(pairs) == CUES[other]:
                    raise CardError(f"copied lines match {other} keys, set task_id to {other}")
            raise CardError("the Task line must repeat the cue printed in the brief")
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"copied lines match {other} keys, set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _joined(values: list[str]) -> str:
    return " ".join(values) if values else "NONE"


def _yes(value: str, label: str) -> bool:
    word = value.lower()
    if word not in {"yes", "no"}:
        raise CardError(f"{label} must be yes or no")
    return word == "yes"


def _solve_impact_report_990_parity(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    copy = _params(pairs, "Copy")
    _need(copy, ("rev", "net", "prog", "mgmt"))
    copy_rev = _int(copy["rev"], "copy rev")
    copy_net = _int(copy["net"], "copy net")
    copy_prog = _int(copy["prog"], "copy prog")
    copy_mgmt = _int(copy["mgmt"], "copy mgmt")
    if not 0 <= copy_prog <= 100 or not 0 <= copy_mgmt <= 100:
        raise CardError("Copy percentages must run from 0 to 100")
    form: dict[str, int] = {}
    for key, value in _recs(pairs, "Form990", 2):
        key = key.lower()
        if key in form:
            raise CardError("Form990 must use one row per line")
        if key not in {"rev", "net", "prog", "mgmt", "fund"}:
            raise CardError("a Form990 row must name rev, net, prog, mgmt or fund")
        form[key] = _int(value, f"Form990 {key}")
    _need(form, ("rev", "net", "prog", "mgmt", "fund"))
    expense = form["prog"] + form["mgmt"] + form["fund"]
    prog_pct = _pct(form["prog"], expense)
    mgmt_pct = _pct(form["mgmt"], expense)
    fund_pct = _pct(form["fund"], expense)
    rev_diff = copy_rev - form["rev"]
    net_diff = copy_net - form["net"]
    verdict = "PARITY" if rev_diff == 0 and net_diff == 0 and copy_prog == int(prog_pct) and copy_mgmt == int(mgmt_pct) else "DIFF"
    return _head(pairs) + [
        ("copy_rev", str(copy_rev)),
        ("form_rev", str(form["rev"])),
        ("rev_diff", str(rev_diff)),
        ("copy_net", str(copy_net)),
        ("form_net", str(form["net"])),
        ("net_diff", str(net_diff)),
        ("prog_pct", prog_pct),
        ("mgmt_pct", mgmt_pct),
        ("fund_pct", fund_pct),
        ("verdict", verdict),
    ]


def _solve_inkind_8283_threshold(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _params(pairs, "Rules")
    _need(rules, ("a", "b"))
    if _int(rules["a"], "a") != 500 or _int(rules["b"], "b") != 5000:
        raise CardError("Rules must read a=500 and b=5000")
    seen: set[str] = set()
    section_a = 0
    section_b = 0
    ack_bad = 0
    appr_missing = 0
    rows = _recs(pairs, "Gifts", 4)
    for gift, amount_text, ack, appr in rows:
        if gift in seen:
            raise CardError("Gifts must use one id per gift")
        seen.add(gift)
        amount = _int(amount_text, "a gift amount")
        if amount <= 0:
            raise CardError("a gift amount must be above zero")
        if ack not in {"noval", "valued"}:
            raise CardError("a Gifts acknowledgment must be noval or valued")
        if _yes(appr, "an appraisal flag"):
            pass
        if ack != "noval":
            ack_bad += 1
        if amount > 5000:
            section_b += 1
            if appr != "yes":
                appr_missing += 1
        elif amount > 500:
            section_a += 1
    verdict = "CLEAN" if ack_bad == 0 and appr_missing == 0 else "ALERT"
    return _head(pairs) + [
        ("gifts", str(len(rows))),
        ("section_a", str(section_a)),
        ("section_b", str(section_b)),
        ("ack_bad", str(ack_bad)),
        ("appr_missing", str(appr_missing)),
        ("verdict", verdict),
    ]


def _solve_irc4958_excess_benefit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    conduct = _params(pairs, "Conduct")
    _need(conduct, ("board", "survey"))
    if conduct["board"] != "prior" or conduct["survey"] != "yes":
        raise CardError("Conduct must read board=prior and survey=yes")
    seen: set[str] = set()
    approved = 0
    surveyed = 0
    undocumented = 0
    total = 0
    rows = _recs(pairs, "Contracts", 5)
    for contract, amount_text, board, survey, transfer in rows:
        if contract in seen:
            raise CardError("Contracts must use one id per contract")
        seen.add(contract)
        amount = _int(amount_text, "a contract amount")
        if amount < 0:
            raise CardError("a contract amount must be zero or above")
        if board not in {"yes", "no"} or survey not in {"yes", "no"}:
            raise CardError("a Contract board and survey flag must be yes or no")
        if transfer not in {"doc", "undoc"}:
            raise CardError("a Contract transfer must be doc or undoc")
        total += amount
        approved += 1 if board == "yes" else 0
        surveyed += 1 if survey == "yes" else 0
        undocumented += 1 if transfer != "doc" else 0
    verdict = "COMPLIANT" if approved == len(rows) and surveyed == len(rows) and undocumented == 0 else "REVIEW"
    return _head(pairs) + [
        ("contracts", str(len(rows))),
        ("approved", str(approved)),
        ("surveyed", str(surveyed)),
        ("undocumented", str(undocumented)),
        ("benefit_total", str(total)),
        ("verdict", verdict),
    ]


def _solve_landtrust_parcel_steward(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    sla = _params(pairs, "SLA")
    _need(sla, ("year", "cure"))
    year = _int(sla["year"], "year")
    cure_limit = _int(sla["cure"], "cure")
    if cure_limit < 0:
        raise CardError("cure must be zero or above")
    seen: set[str] = set()
    inspected = 0
    gps_ok = 0
    encroachments = 0
    overdue = 0
    rows = _recs(pairs, "Parcels", 5)
    for parcel, date_text, gps, encroach, cure_text in rows:
        if parcel in seen:
            raise CardError("Parcels must use one id per parcel")
        seen.add(parcel)
        day = _date(date_text, "a parcel inspection date")
        if gps not in {"yes", "no"} or encroach not in {"yes", "no"}:
            raise CardError("a Parcel gps and encroachment flag must be yes or no")
        cure = _int(cure_text, "a parcel cure day count")
        if cure < 0:
            raise CardError("a parcel cure count must be zero or above")
        inspected += 1 if day.year == year else 0
        gps_ok += 1 if gps == "yes" else 0
        if encroach == "yes":
            encroachments += 1
            overdue += 1 if cure > cure_limit else 0
    verdict = "PASS" if inspected == len(rows) and gps_ok == len(rows) and overdue == 0 else "FAIL"
    return _head(pairs) + [
        ("parcels", str(len(rows))),
        ("inspected_ytd", str(inspected)),
        ("gps_ok", str(gps_ok)),
        ("encroachments", str(encroachments)),
        ("overdue", str(overdue)),
        ("verdict", verdict),
    ]


def _easter(year: int) -> datetime.date:
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


def _advent(year: int) -> datetime.date:
    day = datetime.date(year, 11, 27)
    while day.weekday() != 6:
        day += datetime.timedelta(days=1)
    return day


def _ics_sha(events: list[tuple[str, datetime.date]]) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//P90//gov-np-liturgical-feast-cal-ics//EN",
    ]
    for name, day in events:
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{name.lower()}-{day.isoformat()}@p90.local",
                f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
                f"SUMMARY:{name}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return hashlib.sha256(("\r\n".join(lines) + "\r\n").encode("ascii")).hexdigest()[:12]


def _solve_liturgical_feast_cal_ics(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    offsets = _params(pairs, "Offsets")
    _need(offsets, ("year", "ash", "pent"))
    year = _int(offsets["year"], "year")
    if year < 1900 or year > 2200:
        raise CardError("year must run from 1900 to 2200")
    if _int(offsets["ash"], "ash") != -46 or _int(offsets["pent"], "pent") != 49:
        raise CardError("Offsets must read ash=-46 and pent=49")
    names = [chunk.strip() for chunk in _one(pairs, "Feasts").split(";") if chunk.strip()]
    if set(names) != {"Easter", "AshWednesday", "Pentecost", "Advent"} or len(names) != 4:
        raise CardError("Feasts must list Easter, AshWednesday, Pentecost and Advent once")
    easter = _easter(year)
    events = [
        ("Easter", easter),
        ("AshWednesday", easter + datetime.timedelta(days=-46)),
        ("Pentecost", easter + datetime.timedelta(days=49)),
        ("Advent", _advent(year)),
    ]
    return _head(pairs) + [
        ("year", str(year)),
        ("easter", easter.isoformat()),
        ("ash", events[1][1].isoformat()),
        ("pentecost", events[2][1].isoformat()),
        ("advent", events[3][1].isoformat()),
        ("events", str(len(events))),
        ("ics_sha", _ics_sha(events)),
        ("verdict", "ICS_OK"),
    ]


def _minutes(text: str, label: str) -> int:
    parts = text.split(":")
    if len(parts) != 2:
        raise CardError(f"{label} must look like HH:MM")
    hour = _int(parts[0], label)
    minute = _int(parts[1], label)
    if not 0 <= hour < 24 or not 0 <= minute < 60:
        raise CardError(f"{label} must be a real clock time")
    return hour * 60 + minute


def _solve_livestream_tech_mute_log(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    shift = _params(pairs, "Shift")
    _need(shift, ("start", "end"))
    shift_start = _minutes(shift["start"], "shift start")
    shift_end = _minutes(shift["end"], "shift end")
    if shift_end <= shift_start:
        raise CardError("Shift end must be after start")
    seen: set[str] = set()
    roles: list[str] = []
    spans: list[tuple[str, str, int, int]] = []
    mute_ids: list[str] = []
    for cue, role, start_text, end_text, mute in _recs(pairs, "Cues", 5):
        if cue in seen:
            raise CardError("Cues must use one id per volunteer")
        seen.add(cue)
        if role not in {"sound", "camera", "slides"}:
            raise CardError("a Cue role must be sound, camera or slides")
        start = _minutes(start_text, "cue start")
        end = _minutes(end_text, "cue end")
        if end <= start or start < shift_start or end > shift_end:
            raise CardError("a Cue span must sit inside the Shift and end after it starts")
        if mute not in {"yes", "no"}:
            raise CardError("a Cue mute flag must be yes or no")
        if role not in roles:
            roles.append(role)
        spans.append((cue, role, start, end))
        if mute == "yes":
            mute_ids.append(cue)
    overlaps = 0
    for left in range(len(spans)):
        for right in range(left + 1, len(spans)):
            if spans[left][1] == spans[right][1] and spans[left][2] < spans[right][3] and spans[right][2] < spans[left][3]:
                overlaps += 1
    verdict = "OVERLAP" if overlaps else ("MUTE" if mute_ids else "CLEAR")
    return _head(pairs) + [
        ("volunteers", str(len(spans))),
        ("roles", str(len(roles))),
        ("overlaps", str(overlaps)),
        ("mute_segments", str(len(mute_ids))),
        ("mute_ids", _joined(mute_ids)),
        ("verdict", verdict),
    ]


def _solve_lybunt_sybunt_retention(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    years = _params(pairs, "Years")
    _need(years, ("ty", "ly", "py"))
    for key in ("ty", "ly", "py"):
        _int(years[key], key)
    seen: set[str] = set()
    counts = {"retained": 0, "new": 0, "reactivated": 0, "lybunt": 0, "sybunt": 0, "inactive": 0}
    ly_total = 0
    ty_total = 0
    rows = _recs(pairs, "Donors", 4)
    for donor, ly_text, ty_text, py_text in rows:
        if donor in seen:
            raise CardError("Donors must use one id per donor")
        seen.add(donor)
        ly = _int(ly_text, "a last-year gift")
        ty = _int(ty_text, "a this-year gift")
        py = _int(py_text, "a prior-year gift")
        if ly < 0 or ty < 0 or py < 0:
            raise CardError("donor gift amounts must be zero or above")
        ly_total += ly
        ty_total += ty
        if ly > 0 and ty > 0:
            counts["retained"] += 1
        elif ly == 0 and py == 0 and ty > 0:
            counts["new"] += 1
        elif ly == 0 and py > 0 and ty > 0:
            counts["reactivated"] += 1
        elif ly > 0 and ty == 0:
            counts["lybunt"] += 1
        elif ly == 0 and py > 0 and ty == 0:
            counts["sybunt"] += 1
        else:
            counts["inactive"] += 1
    denominator = counts["retained"] + counts["lybunt"]
    retention = Decimal(counts["retained"]) * 100 / Decimal(denominator) if denominator else Decimal(0)
    verdict = "RETAINED" if retention >= 50 else "ATTRITION"
    return _head(pairs) + [
        ("donors", str(len(rows))),
        ("retained", str(counts["retained"])),
        ("new", str(counts["new"])),
        ("reactivated", str(counts["reactivated"])),
        ("lybunt", str(counts["lybunt"])),
        ("sybunt", str(counts["sybunt"])),
        ("inactive", str(counts["inactive"])),
        ("ly_total", str(ly_total)),
        ("ty_total", str(ty_total)),
        ("retention_pct", _s(retention, 1)),
        ("verdict", verdict),
    ]


def _solve_majorgift_portfolio_bal(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    limits = _params(pairs, "Limits")
    _need(limits, ("cap", "touch"))
    cap = _int(limits["cap"], "cap")
    touch = _int(limits["touch"], "touch")
    if cap <= 0 or touch <= 0:
        raise CardError("Limits must hold positive cap and touch values")
    seen: set[str] = set()
    portfolios: dict[str, int] = {}
    stalled = 0
    bad_moves = 0
    for prospect, officer, prior, stage, days_text in _recs(pairs, "Prospects", 5):
        if prospect in seen:
            raise CardError("Prospects must use one id per prospect")
        seen.add(prospect)
        if prior not in STAGES or stage not in STAGES:
            raise CardError("a Prospect stage must be identify, cultivate, solicit or steward")
        prior_index = STAGES.index(prior)
        stage_index = STAGES.index(stage)
        if stage_index != prior_index and stage_index != prior_index + 1:
            bad_moves += 1
        days = _int(days_text, "a prospect touch day count")
        if days < 0:
            raise CardError("a prospect touch count must be zero or above")
        stalled += 1 if days > touch else 0
        portfolios[officer] = portfolios.get(officer, 0) + 1
    max_portfolio = max(portfolios.values()) if portfolios else 0
    over_cap = sum(1 for size in portfolios.values() if size > cap)
    verdict = "ALERT" if over_cap or stalled or bad_moves else "BALANCED"
    return _head(pairs) + [
        ("prospects", str(len(seen))),
        ("officers", str(len(portfolios))),
        ("max_portfolio", str(max_portfolio)),
        ("over_cap", str(over_cap)),
        ("stalled", str(stalled)),
        ("bad_moves", str(bad_moves)),
        ("verdict", verdict),
    ]


def _solve_matching_gift_reconcile(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    terms = _params(pairs, "Terms")
    _need(terms, ("min", "max", "fee"))
    try:
        minimum = Decimal(terms["min"])
        maximum = Decimal(terms["max"])
        fee_rate = Decimal(terms["fee"])
    except InvalidOperation as exc:
        raise CardError("Terms must hold decimal min, max and fee values") from exc
    if minimum < 0 or maximum < minimum or fee_rate < 0:
        raise CardError("Terms must hold a sane min, max and fee")
    seen: set[str] = set()
    paid_match = 0
    pending_match = 0
    fee_total = 0
    out_of_bounds = 0
    unmatched = 0
    for claim, employee_text, match_text, status in _recs(pairs, "Claims", 4):
        if claim in seen:
            raise CardError("Claims must use one id per claim")
        seen.add(claim)
        employee = _int(employee_text, "an employee gift")
        match = _int(match_text, "a corporate match")
        if employee < 0 or match < 0:
            raise CardError("claim amounts must be zero or above")
        if status not in {"paid", "pending", "unmatched"}:
            raise CardError("a Claim status must be paid, pending or unmatched")
        if Decimal(match) < Decimal(employee) * minimum or Decimal(match) > Decimal(employee) * maximum:
            out_of_bounds += 1
        fee = int(_q(Decimal(match) * fee_rate / 100, 0))
        if status == "paid":
            paid_match += match
            fee_total += fee
        elif status == "pending":
            pending_match += match
        else:
            unmatched += 1
    verdict = "TIE" if out_of_bounds == 0 and unmatched == 0 else "REVIEW"
    return _head(pairs) + [
        ("claims", str(len(seen))),
        ("paid_match", str(paid_match)),
        ("pending_match", str(pending_match)),
        ("fee", str(fee_total)),
        ("net", str(paid_match - fee_total)),
        ("out_of_bounds", str(out_of_bounds)),
        ("unmatched", str(unmatched)),
        ("verdict", verdict),
    ]


def _solve_meals_on_wheels_route_diet(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    route = _params(pairs, "Route")
    _need(route, ("cap", "hot", "cold"))
    cap = _int(route["cap"], "cap")
    hot_cap = _int(route["hot"], "hot")
    cold_cap = _int(route["cold"], "cold")
    if cap <= 0 or hot_cap <= 0 or cold_cap <= 0:
        raise CardError("Route caps must be above zero")
    seen: set[str] = set()
    totals: dict[str, int] = {}
    hot: dict[str, int] = {}
    cold: dict[str, int] = {}
    diet_tagged = 0
    for client, route_id, temp, diet in _recs(pairs, "Clients", 4):
        if client in seen:
            raise CardError("Clients must use one id per client")
        seen.add(client)
        if temp not in {"hot", "cold"}:
            raise CardError("a Client temperature must be hot or cold")
        if diet not in DIETS:
            raise CardError("a Client diet must be none, veg, low, salt or diab")
        totals[route_id] = totals.get(route_id, 0) + 1
        if temp == "hot":
            hot[route_id] = hot.get(route_id, 0) + 1
        else:
            cold[route_id] = cold.get(route_id, 0) + 1
        if diet != "none":
            diet_tagged += 1
    cap_ok = all(
        totals[key] <= cap and hot.get(key, 0) <= hot_cap and cold.get(key, 0) <= cold_cap for key in totals
    )
    verdict = "ROUTED" if cap_ok else "OVERFLOW"
    return _head(pairs) + [
        ("clients", str(len(seen))),
        ("routes", str(len(totals))),
        ("max_route", str(max(totals.values()) if totals else 0)),
        ("hot_load", str(max(hot.values()) if hot else 0)),
        ("cold_load", str(max(cold.values()) if cold else 0)),
        ("diet_tagged", str(diet_tagged)),
        ("diet_ok", "yes"),
        ("verdict", verdict),
    ]


def _solve_mentor_foster_contact_qa(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    match = _params(pairs, "Match")
    _need(match, ("days", "gender"))
    days_limit = _int(match["days"], "days")
    if days_limit <= 0 or match["gender"] != "same":
        raise CardError("Match must read a positive days value and gender=same")
    seen: set[str] = set()
    gender_bad = 0
    clearance_bad = 0
    contact_bad = 0
    rows = _recs(pairs, "Pairs", 6)
    for pair_id, mentor_gender, youth_gender, clearance, days_text, in_person_text in rows:
        if pair_id in seen:
            raise CardError("Pairs must use one id per match")
        seen.add(pair_id)
        if mentor_gender not in {"M", "F"} or youth_gender not in {"M", "F"}:
            raise CardError("a Pair gender must be M or F")
        if clearance not in {"yes", "no"}:
            raise CardError("a Pair clearance must be yes or no")
        days = _int(days_text, "a pair contact day count")
        in_person = _int(in_person_text, "an in-person contact count")
        if days < 0 or in_person < 0:
            raise CardError("pair contact counts must be zero or above")
        gender_bad += 1 if mentor_gender != youth_gender else 0
        clearance_bad += 1 if clearance != "yes" else 0
        contact_bad += 1 if days > days_limit or in_person < 1 else 0
    verdict = "COMPLIANT" if gender_bad == 0 and clearance_bad == 0 and contact_bad == 0 else "HOLD"
    return _head(pairs) + [
        ("pairs", str(len(rows))),
        ("active", str(len(rows))),
        ("gender_bad", str(gender_bad)),
        ("clearance_bad", str(clearance_bad)),
        ("contact_bad", str(contact_bad)),
        ("verdict", verdict),
    ]


def _solve_missions_trip_support_chk(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    trip = _params(pairs, "Trip")
    _need(trip, ("cost", "return"))
    cost = _int(trip["cost"], "cost")
    return_day = _date(trip["return"], "return")
    if cost <= 0:
        raise CardError("Trip cost must be above zero")
    limit = _add_months(return_day, 6)
    seen: set[str] = set()
    funded = 0
    shortfall = 0
    passport_bad = 0
    release_bad = 0
    for traveler, raised_text, release, passport_text in _recs(pairs, "Travelers", 4):
        if traveler in seen:
            raise CardError("Travelers must use one id per traveler")
        seen.add(traveler)
        raised = _int(raised_text, "a raised amount")
        if raised < 0:
            raise CardError("a raised amount must be zero or above")
        if release not in {"yes", "no"}:
            raise CardError("a Traveler release must be yes or no")
        passport = _date(passport_text, "a passport expiry")
        funded += 1 if raised >= cost else 0
        shortfall += max(cost - raised, 0)
        passport_bad += 1 if passport <= limit else 0
        release_bad += 1 if release != "yes" else 0
    verdict = "READY" if funded == len(seen) and passport_bad == 0 and release_bad == 0 else "HOLD"
    return _head(pairs) + [
        ("travelers", str(len(seen))),
        ("funded", str(funded)),
        ("shortfall", str(shortfall)),
        ("passport_bad", str(passport_bad)),
        ("release_bad", str(release_bad)),
        ("verdict", verdict),
    ]


def _dup_extras(values: list[str]) -> int:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return sum(count - 1 for count in counts.values() if count > 1)


def _solve_mutual_aid_dup_cap_audit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    aid = _params(pairs, "Aid")
    _need(aid, ("cap", "days"))
    cap = _int(aid["cap"], "cap")
    days = _int(aid["days"], "days")
    if cap <= 0 or days <= 0:
        raise CardError("Aid cap and days must be above zero")
    seen: set[str] = set()
    addresses: list[str] = []
    handles: list[str] = []
    phones: list[str] = []
    groups: dict[str, list[tuple[datetime.date, int, str]]] = {}
    total = 0
    for grant, address, handle, phone, date_text, amount_text in _recs(pairs, "Grants", 6):
        if grant in seen:
            raise CardError("Grants must use one id per grant")
        seen.add(grant)
        day = _date(date_text, "a grant date")
        amount = _int(amount_text, "a grant amount")
        if amount <= 0:
            raise CardError("a grant amount must be above zero")
        addresses.append(address)
        handles.append(handle)
        phones.append(phone)
        groups.setdefault(address, []).append((day, amount, grant))
        total += amount
    over_cap: set[str] = set()
    for rows in groups.values():
        ordered = sorted(rows)
        for index, (day, _amount, grant) in enumerate(ordered):
            window = sum(amount for other_day, amount, _gid in ordered[: index + 1] if (day - other_day).days <= days)
            if window > cap:
                over_cap.add(grant)
    verdict = "CLEAN" if _dup_extras(addresses) == 0 and _dup_extras(handles) == 0 and _dup_extras(phones) == 0 and not over_cap else "REVIEW"
    return _head(pairs) + [
        ("grants", str(len(seen))),
        ("dup_handle", str(_dup_extras(handles))),
        ("dup_address", str(_dup_extras(addresses))),
        ("dup_phone", str(_dup_extras(phones))),
        ("over_cap", str(len(over_cap))),
        ("total_paid", str(total)),
        ("verdict", verdict),
    ]


def _solve_neighborhood_watch_patrol(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    watch = _params(pairs, "Watch")
    _need(watch, ("sectors", "pair"))
    sectors = _int(watch["sectors"], "sectors")
    pair_size = _int(watch["pair"], "pair")
    if sectors <= 0 or pair_size <= 0:
        raise CardError("Watch sectors and pair must be above zero")
    seen: set[str] = set()
    pair_bad = 0
    sector_hours: dict[int, int] = {}
    incidents = 0
    categories: list[str] = []
    for shift, members_text, sector_text, hours_text, incident in _recs(pairs, "Shifts", 5):
        if shift in seen:
            raise CardError("Shifts must use one id per shift")
        seen.add(shift)
        members = [chunk for chunk in members_text.split(",") if chunk]
        if len(members) != pair_size:
            pair_bad += 1
        sector = _int(sector_text, "a patrol sector")
        if not 1 <= sector <= sectors:
            raise CardError("a Shifts sector must run from 1 to sectors")
        hours = _int(hours_text, "patrol hours")
        if hours < 0:
            raise CardError("patrol hours must be zero or above")
        if incident not in PATROL_KINDS:
            raise CardError("a Shifts incident must be none, theft, suspicious or hazard")
        sector_hours[sector] = sector_hours.get(sector, 0) + hours
        if incident != "none":
            incidents += 1
            if incident not in categories:
                categories.append(incident)
    covered = sum(1 for hours in sector_hours.values() if hours > 0)
    uncovered = sectors - covered
    verdict = "COVERED" if pair_bad == 0 and uncovered == 0 else "GAP"
    return _head(pairs) + [
        ("shifts", str(len(seen))),
        ("pair_bad", str(pair_bad)),
        ("sectors_covered", str(covered)),
        ("uncovered", str(uncovered)),
        ("incidents", str(incidents)),
        ("categories", _joined(categories)),
        ("verdict", verdict),
    ]


def _solve_noncash_gift_accept_chk(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    accept = _params(pairs, "Accept")
    _need(accept, ("phase", "liquid", "board"))
    if accept["phase"] != "yes" or accept["liquid"] != "yes" or accept["board"] != "yes":
        raise CardError("Accept must read phase=yes, liquid=yes and board=yes")
    seen: set[str] = set()
    accepted = 0
    phase_bad = 0
    liquid_bad = 0
    board_bad = 0
    flags_8283 = 0
    flags_8282 = 0
    for asset, kind, value_text, screen, board, sold3y in _recs(pairs, "Assets", 6):
        if asset in seen:
            raise CardError("Assets must use one id per asset")
        seen.add(asset)
        if kind not in {"stock", "crypto", "realty"}:
            raise CardError("an Asset kind must be stock, crypto or realty")
        value = _int(value_text, "an asset value")
        if value < 0:
            raise CardError("an asset value must be zero or above")
        if screen not in {"yes", "no"} or board not in {"yes", "no"} or sold3y not in {"yes", "no"}:
            raise CardError("an Asset screen, board and sold3y flag must be yes or no")
        if kind == "realty" and screen != "yes":
            phase_bad += 1
        if kind in {"stock", "crypto"} and screen != "yes":
            liquid_bad += 1
        if board != "yes":
            board_bad += 1
        if screen == "yes" and board == "yes":
            accepted += 1
        if value > 5000:
            flags_8283 += 1
            if sold3y == "yes":
                flags_8282 += 1
    rejected = len(seen) - accepted
    verdict = "ACCEPT" if rejected == 0 else "REJECT"
    return _head(pairs) + [
        ("assets", str(len(seen))),
        ("accepted", str(accepted)),
        ("rejected", str(rejected)),
        ("phase_bad", str(phase_bad)),
        ("liquid_bad", str(liquid_bad)),
        ("board_bad", str(board_bad)),
        ("f8283", str(flags_8283)),
        ("f8282", str(flags_8282)),
        ("verdict", verdict),
    ]


def _solve_p2p_fundraise_fee_tieout(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    gateway = _params(pairs, "Gateway")
    _need(gateway, ("fee", "cover"))
    fee_rate = _int(gateway["fee"], "fee")
    if fee_rate < 0 or gateway["cover"] != "yes":
        raise CardError("Gateway must read a non-negative fee and cover=yes")
    seen: set[str] = set()
    gross = 0
    fees = 0
    covered_fee = 0
    teams: dict[str, int] = {}
    for donation, team, amount_text, cover in _recs(pairs, "Donations", 4):
        if donation in seen:
            raise CardError("Donations must use one id per donation")
        seen.add(donation)
        amount = _int(amount_text, "a donation amount")
        if amount <= 0:
            raise CardError("a donation amount must be above zero")
        if cover not in {"yes", "no"}:
            raise CardError("a Donation cover flag must be yes or no")
        fee = int(_q(Decimal(amount) * fee_rate / 100, 0))
        gross += amount
        fees += fee
        if cover == "yes":
            covered_fee += fee
        teams[team] = teams.get(team, 0) + amount
    top_team, top_total = sorted(teams.items(), key=lambda item: (-item[1], item[0]))[0]
    net = gross - fees + covered_fee
    verdict = "TIE" if net - (gross - fees) == covered_fee else "DIFF"
    return _head(pairs) + [
        ("donations", str(len(seen))),
        ("gross", str(gross)),
        ("fees", str(fees)),
        ("covered_fee", str(covered_fee)),
        ("net", str(net)),
        ("teams", str(len(teams))),
        ("top_team", top_team),
        ("top_total", str(top_total)),
        ("verdict", verdict),
    ]


def _solve_parish_census_sacrament(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    census = _params(pairs, "Census")
    _need(census, ("env", "link"))
    if census["env"] != "uniq" or census["link"] != "yes":
        raise CardError("Census must read env=uniq and link=yes")
    seen: set[str] = set()
    envelopes: list[str] = []
    orphan = 0
    linked = 0
    for household, head, spouse, child, envelope, sacrament in _recs(pairs, "Households", 6):
        if household in seen:
            raise CardError("Households must use one id per household")
        seen.add(household)
        if not head or not child or not envelope:
            raise CardError("a Household needs a head, child and envelope")
        if spouse != "NONE" and not spouse:
            raise CardError("a Household spouse must be a name or NONE")
        _int(envelope, "an envelope number")
        if sacrament not in {"yes", "no"}:
            raise CardError("a Household sacrament link must be yes or no")
        envelopes.append(envelope)
        linked += 1 if sacrament == "yes" else 0
        orphan += 1 if sacrament == "no" else 0
    unique = len(set(envelopes))
    verdict = "CLEAN" if unique == len(envelopes) and orphan == 0 else "FIX"
    return _head(pairs) + [
        ("households", str(len(seen))),
        ("envelopes", str(unique)),
        ("dup_env", str(len(envelopes) - unique)),
        ("orphan_sacraments", str(orphan)),
        ("linked", str(linked)),
        ("verdict", verdict),
    ]


def _solve_pastoral_care_visit_sla(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    care = _params(pairs, "Care")
    _need(care, ("urgent", "routine"))
    urgent_sla = _int(care["urgent"], "urgent")
    routine_sla = _int(care["routine"], "routine")
    if urgent_sla < 0 or routine_sla < 0:
        raise CardError("Care SLA days must be zero or above")
    seen: set[str] = set()
    urgent = 0
    routine = 0
    zones: set[str] = set()
    overdue_ids: list[str] = []
    for request, urgency, zone, tier, days_text in _recs(pairs, "Requests", 5):
        if request in seen:
            raise CardError("Requests must use one id per request")
        seen.add(request)
        if urgency not in {"urgent", "routine"}:
            raise CardError("a Request urgency must be urgent or routine")
        if tier not in {"elder", "deacon"}:
            raise CardError("a Request tier must be elder or deacon")
        days = _int(days_text, "a visit day count")
        if days < 0:
            raise CardError("a visit day count must be zero or above")
        zones.add(zone)
        limit = urgent_sla if urgency == "urgent" else routine_sla
        if urgency == "urgent":
            urgent += 1
        else:
            routine += 1
        if days > limit:
            overdue_ids.append(request)
    verdict = "ONTIME" if not overdue_ids else "OVERDUE"
    return _head(pairs) + [
        ("requests", str(len(seen))),
        ("urgent", str(urgent)),
        ("routine", str(routine)),
        ("overdue", str(len(overdue_ids))),
        ("overdue_ids", _joined(overdue_ids)),
        ("zones", str(len(zones))),
        ("verdict", verdict),
    ]


def _valid_date(text: str) -> bool:
    try:
        datetime.date.fromisoformat(text)
        return True
    except (TypeError, ValueError):
        return False


def _solve_petition_sig_validity(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    petition = _params(pairs, "Petition")
    _need(petition, ("district", "need"))
    district = _int(petition["district"], "district")
    need = _int(petition["need"], "need")
    if district < 0 or need < 0:
        raise CardError("Petition district and need must be zero or above")
    seen: set[str] = set()
    names_seen: set[str] = set()
    out_district = 0
    missing_date = 0
    illegible = 0
    valid = 0
    rows = _recs(pairs, "Signers", 5)
    for signature, name, district_text, date_text, legible in rows:
        if signature in seen:
            raise CardError("Signers must use one id per signature")
        seen.add(signature)
        if legible not in {"valid", "bad"}:
            raise CardError("a Signers legible flag must be valid or bad")
        in_district = _int(district_text, "a signer district") == district
        has_date = _valid_date(date_text)
        first = name not in names_seen
        if not first:
            pass
        names_seen.add(name)
        if not in_district:
            out_district += 1
        if not has_date:
            missing_date += 1
        if legible != "valid":
            illegible += 1
        if first and in_district and has_date and legible == "valid":
            valid += 1
    duplicates = len(rows) - len(names_seen)
    verdict = "CERTIFY" if valid >= need else "SHORT"
    return _head(pairs) + [
        ("signatures", str(len(rows))),
        ("valid", str(valid)),
        ("duplicates", str(duplicates)),
        ("out_district", str(out_district)),
        ("missing_date", str(missing_date)),
        ("illegible", str(illegible)),
        ("verdict", verdict),
    ]


def _solve_precinct_cleanup_kit_bom(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    kit = _params(pairs, "Kit")
    _need(kit, ("gloves", "bags", "sapling", "mulch", "water", "buffer"))
    gloves_per = _int(kit["gloves"], "gloves")
    bags_per = _int(kit["bags"], "bags")
    sapling_per = _int(kit["sapling"], "sapling")
    mulch_per = _int(kit["mulch"], "mulch")
    water_per = _int(kit["water"], "water")
    buffer = _int(kit["buffer"], "buffer")
    if min(gloves_per, bags_per, sapling_per, mulch_per, water_per) < 0 or buffer < 0:
        raise CardError("Kit counts and buffer must be zero or above")
    seen: set[str] = set()
    volunteers = 0
    effective = 0
    for ward, count_text in _recs(pairs, "Wards", 2):
        if ward in seen:
            raise CardError("Wards must use one id per ward")
        seen.add(ward)
        count = _int(count_text, "a ward volunteer count")
        if count < 0:
            raise CardError("a ward volunteer count must be zero or above")
        volunteers += count
        effective += int((Decimal(count) * (100 + buffer) / 100).to_integral_value(rounding=ROUND_CEILING))
    return _head(pairs) + [
        ("wards", str(len(seen))),
        ("volunteers", str(volunteers)),
        ("effective", str(effective)),
        ("gloves", str(effective * gloves_per)),
        ("bags", str(effective * bags_per)),
        ("saplings", str(effective * sapling_per)),
        ("mulch", str(effective * mulch_per)),
        ("water", str(effective * water_per)),
        ("verdict", "READY" if effective > 0 else "EMPTY"),
    ]


SOLVERS = {
    "gov-np-impact-report-990-parity": _solve_impact_report_990_parity,
    "gov-np-inkind-8283-threshold": _solve_inkind_8283_threshold,
    "gov-np-irc4958-excess-benefit": _solve_irc4958_excess_benefit,
    "gov-np-landtrust-parcel-steward": _solve_landtrust_parcel_steward,
    "gov-np-liturgical-feast-cal-ics": _solve_liturgical_feast_cal_ics,
    "gov-np-livestream-tech-mute-log": _solve_livestream_tech_mute_log,
    "gov-np-lybunt-sybunt-retention": _solve_lybunt_sybunt_retention,
    "gov-np-majorgift-portfolio-bal": _solve_majorgift_portfolio_bal,
    "gov-np-matching-gift-reconcile": _solve_matching_gift_reconcile,
    "gov-np-meals-on-wheels-route-diet": _solve_meals_on_wheels_route_diet,
    "gov-np-mentor-foster-contact-qa": _solve_mentor_foster_contact_qa,
    "gov-np-missions-trip-support-chk": _solve_missions_trip_support_chk,
    "gov-np-mutual-aid-dup-cap-audit": _solve_mutual_aid_dup_cap_audit,
    "gov-np-neighborhood-watch-patrol": _solve_neighborhood_watch_patrol,
    "gov-np-noncash-gift-accept-chk": _solve_noncash_gift_accept_chk,
    "gov-np-p2p-fundraise-fee-tieout": _solve_p2p_fundraise_fee_tieout,
    "gov-np-parish-census-sacrament": _solve_parish_census_sacrament,
    "gov-np-pastoral-care-visit-sla": _solve_pastoral_care_visit_sla,
    "gov-np-petition-sig-validity": _solve_petition_sig_validity,
    "gov-np-precinct-cleanup-kit-bom": _solve_precinct_cleanup_kit_bom,
}


TOP_KEYS = {"task_id", "lines"}

ECHO = {
    "gov-np-impact-report-990-parity": ("entity", "date"),
    "gov-np-inkind-8283-threshold": ("entity", "date"),
    "gov-np-irc4958-excess-benefit": ("entity", "date"),
    "gov-np-landtrust-parcel-steward": ("entity", "date"),
    "gov-np-liturgical-feast-cal-ics": ("entity", "date"),
    "gov-np-livestream-tech-mute-log": ("entity", "date", "mute_ids"),
    "gov-np-lybunt-sybunt-retention": ("entity", "date"),
    "gov-np-majorgift-portfolio-bal": ("entity", "date"),
    "gov-np-matching-gift-reconcile": ("entity", "date"),
    "gov-np-meals-on-wheels-route-diet": ("entity", "date"),
    "gov-np-mentor-foster-contact-qa": ("entity", "date"),
    "gov-np-missions-trip-support-chk": ("entity", "date"),
    "gov-np-mutual-aid-dup-cap-audit": ("entity", "date"),
    "gov-np-neighborhood-watch-patrol": ("entity", "date", "categories"),
    "gov-np-noncash-gift-accept-chk": ("entity", "date"),
    "gov-np-p2p-fundraise-fee-tieout": ("entity", "date", "top_team"),
    "gov-np-parish-census-sacrament": ("entity", "date"),
    "gov-np-pastoral-care-visit-sla": ("entity", "date", "overdue_ids"),
    "gov-np-petition-sig-validity": ("entity", "date"),
    "gov-np-precinct-cleanup-kit-bom": ("entity", "date"),
}

TOKEN_LABELS = {"mute_ids", "categories", "overdue_ids"}

GRADE_FIELDS = {
    "gov-np-impact-report-990-parity": ("entity", "date", "copy_rev", "form_rev", "rev_diff", "copy_net", "form_net", "net_diff", "prog_pct", "mgmt_pct", "fund_pct", "verdict"),
    "gov-np-inkind-8283-threshold": ("entity", "date", "gifts", "section_a", "section_b", "ack_bad", "appr_missing", "verdict"),
    "gov-np-irc4958-excess-benefit": ("entity", "date", "contracts", "approved", "surveyed", "undocumented", "benefit_total", "verdict"),
    "gov-np-landtrust-parcel-steward": ("entity", "date", "parcels", "inspected_ytd", "gps_ok", "encroachments", "overdue", "verdict"),
    "gov-np-liturgical-feast-cal-ics": ("entity", "date", "year", "easter", "ash", "pentecost", "advent", "events", "ics_sha", "verdict"),
    "gov-np-livestream-tech-mute-log": ("entity", "date", "volunteers", "roles", "overlaps", "mute_segments", "mute_ids", "verdict"),
    "gov-np-lybunt-sybunt-retention": ("entity", "date", "donors", "retained", "new", "reactivated", "lybunt", "sybunt", "inactive", "ly_total", "ty_total", "retention_pct", "verdict"),
    "gov-np-majorgift-portfolio-bal": ("entity", "date", "prospects", "officers", "max_portfolio", "over_cap", "stalled", "bad_moves", "verdict"),
    "gov-np-matching-gift-reconcile": ("entity", "date", "claims", "paid_match", "pending_match", "fee", "net", "out_of_bounds", "unmatched", "verdict"),
    "gov-np-meals-on-wheels-route-diet": ("entity", "date", "clients", "routes", "max_route", "hot_load", "cold_load", "diet_tagged", "diet_ok", "verdict"),
    "gov-np-mentor-foster-contact-qa": ("entity", "date", "pairs", "active", "gender_bad", "clearance_bad", "contact_bad", "verdict"),
    "gov-np-missions-trip-support-chk": ("entity", "date", "travelers", "funded", "shortfall", "passport_bad", "release_bad", "verdict"),
    "gov-np-mutual-aid-dup-cap-audit": ("entity", "date", "grants", "dup_handle", "dup_address", "dup_phone", "over_cap", "total_paid", "verdict"),
    "gov-np-neighborhood-watch-patrol": ("entity", "date", "shifts", "pair_bad", "sectors_covered", "uncovered", "incidents", "categories", "verdict"),
    "gov-np-noncash-gift-accept-chk": ("entity", "date", "assets", "accepted", "rejected", "phase_bad", "liquid_bad", "board_bad", "f8283", "f8282", "verdict"),
    "gov-np-p2p-fundraise-fee-tieout": ("entity", "date", "donations", "gross", "fees", "covered_fee", "net", "teams", "top_team", "top_total", "verdict"),
    "gov-np-parish-census-sacrament": ("entity", "date", "households", "envelopes", "dup_env", "orphan_sacraments", "linked", "verdict"),
    "gov-np-pastoral-care-visit-sla": ("entity", "date", "requests", "urgent", "routine", "overdue", "overdue_ids", "zones", "verdict"),
    "gov-np-petition-sig-validity": ("entity", "date", "signatures", "valid", "duplicates", "out_district", "missing_date", "illegible", "verdict"),
    "gov-np-precinct-cleanup-kit-bom": ("entity", "date", "wards", "volunteers", "effective", "gloves", "bags", "saplings", "mulch", "water", "verdict"),
}


class _Card:
    __slots__ = ("task_id", "pairs", "text")

    def __init__(self, task_id: str, pairs: list[tuple[str, str]], text: str) -> None:
        self.task_id = task_id
        self.pairs = pairs
        self.text = text


def _parse_candidate(text: str) -> tuple[_Card | None, list[str]]:
    raw = (text or "").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with task_id and lines."]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Output one raw JSON object with task_id and lines."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object with task_id and lines."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: Output must have exactly two keys: task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    raw_lines = data["lines"]
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 16:
        return None, ["FIX: lines must be an array of 2 to 16 strings."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}"]
    return _Card(task_id, pairs, "\n".join(raw_lines)), []


def _parse_source(text: object) -> tuple[_Card | None, list[str]]:
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: The brief is missing."]
    try:
        data = json.loads(text)
    except ValueError:
        return None, ["FIX: The brief is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The brief must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: The brief must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: The brief task_id is not supported."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError as exc:
        return None, [f"FIX: The brief is invalid. {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"])), []


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _diff_rows(want: list[tuple[str, str]], got: _Card) -> list[str]:
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    fixes: list[str] = []
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif got_value != value:
            fixes.append(f"FIX: lines[{index}] has the wrong value for {label}.")
    return fixes


def _ground(source: _Card, got: _Card, task_id: str) -> list[str]:
    wanted = set(ECHO[task_id])
    fixes: list[str] = []
    for index, (label, value) in enumerate(got.pairs):
        key = _label_key(label)
        if key not in wanted or value.strip().upper() == "NONE":
            continue
        tokens = value.split() if key in TOKEN_LABELS else [value]
        for token in tokens:
            if not token or token.upper() == "NONE":
                continue
            if token not in source.text:
                fixes.append(f"FIX: lines[{index}] must copy the {key} value from the brief verbatim.")
                break
    return fixes


def _answer_signature(task_id: str) -> frozenset[str]:
    return frozenset(_label_key(label) for label in GRADE_FIELDS[task_id])


def check_runtime(input_text: str, output: str) -> list[str]:
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the brief task_id."]
    got = frozenset(_label_key(label) for label, _ in card.pairs)
    if got != _answer_signature(source.task_id):
        for other in TASK_IDS:
            if other != source.task_id and got == _answer_signature(other):
                return [f"FIX: copied lines match {other} keys, set task_id to {other}"]
        return ["FIX: lines must hold one answer row per brief key."]
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
    if _cue(source.pairs) != CUES[source.task_id]:
        return ["FIX: The brief Task line does not match its task_id. Copy the brief rows exactly."]
    try:
        want = SOLVERS[source.task_id](source.pairs)
    except (CardError, InvalidOperation):
        return ["FIX: The brief rows could not be solved. Copy the brief rows exactly."]
    fixes = _ground(source, card, source.task_id)
    if fixes:
        return fixes
    return _diff_rows(want, card)


def _value(got: _Card, label: str) -> str | None:
    key = _label_key(label)
    for name, value in got.pairs:
        if _label_key(name) == key:
            return value
    return None


def _int_value(got: _Card, label: str) -> int | None:
    value = _value(got, label)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _dec_value(got: _Card, label: str) -> Decimal | None:
    value = _value(got, label)
    if value is None:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _tokens(value: str | None) -> list[str]:
    if value is None or value.strip().upper() == "NONE":
        return []
    return value.split()


def _diff_fields(got: _Card, exp: dict[str, str]) -> list[str]:
    fields = GRADE_FIELDS.get(got.task_id, ())
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    fixes: list[str] = []
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and exp[label] != got_value:
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _tie(fixes: list[str], ok: bool, message: str) -> list[str]:
    if not fixes and not ok:
        fixes.append(message)
    return fixes


def _grade_impact(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    copy_rev, form_rev, rev_diff = _int_value(got, "copy_rev"), _int_value(got, "form_rev"), _int_value(got, "rev_diff")
    copy_net, form_net, net_diff = _int_value(got, "copy_net"), _int_value(got, "form_net"), _int_value(got, "net_diff")
    prog, mgmt, fund = _int_value(got, "prog_pct"), _int_value(got, "mgmt_pct"), _int_value(got, "fund_pct")
    ok = None not in (copy_rev, form_rev, rev_diff, copy_net, form_net, net_diff, prog, mgmt, fund)
    ok = ok and rev_diff == copy_rev - form_rev and net_diff == copy_net - form_net and prog + mgmt + fund == 100
    return _tie(fixes, ok, "FAIL: the report deltas and functional percentages must tie.")


def _grade_inkind(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    gifts, a, b = _int_value(got, "gifts"), _int_value(got, "section_a"), _int_value(got, "section_b")
    ack, appr = _int_value(got, "ack_bad"), _int_value(got, "appr_missing")
    ok = None not in (gifts, a, b, ack, appr) and a + b <= gifts and ack <= gifts and appr <= b
    return _tie(fixes, ok, "FAIL: the 8283 sections and acknowledgment failures must fit the gift count.")


def _grade_4958(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    n, approved = _int_value(got, "contracts"), _int_value(got, "approved")
    surveyed, undocumented = _int_value(got, "surveyed"), _int_value(got, "undocumented")
    ok = None not in (n, approved, surveyed, undocumented) and approved <= n and surveyed <= n and undocumented <= n
    return _tie(fixes, ok, "FAIL: the 4958 approval, survey and undocumented counts must fit the contracts.")


def _grade_landtrust(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    n, inspected = _int_value(got, "parcels"), _int_value(got, "inspected_ytd")
    gps, encroach, overdue = _int_value(got, "gps_ok"), _int_value(got, "encroachments"), _int_value(got, "overdue")
    ok = None not in (n, inspected, gps, encroach, overdue) and inspected <= n and gps <= n and overdue <= encroach
    return _tie(fixes, ok, "FAIL: parcel inspections, GPS coverage and overdue cures must fit the parcel count.")


def _grade_liturgical(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    events, sha = _int_value(got, "events"), _value(got, "ics_sha")
    easter, ash = _value(got, "easter"), _value(got, "ash")
    pent, advent = _value(got, "pentecost"), _value(got, "advent")
    ok = events == 4 and sha is not None and len(sha) == 12
    try:
        e, a, p, v = (_date(easter, "easter"), _date(ash, "ash"), _date(pent, "pentecost"), _date(advent, "advent"))
        ok = ok and a == e + datetime.timedelta(days=-46) and p == e + datetime.timedelta(days=49)
        ok = ok and v.weekday() == 6 and ((v.month == 11 and v.day >= 27) or (v.month == 12 and v.day <= 3))
    except (CardError, TypeError):
        ok = False
    return _tie(fixes, ok, "FAIL: the movable feasts must keep the Easter offsets and the Advent Sunday rule.")


def _grade_livestream(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    volunteers, roles = _int_value(got, "volunteers"), _int_value(got, "roles")
    overlaps, mute = _int_value(got, "overlaps"), _int_value(got, "mute_segments")
    ids = _tokens(_value(got, "mute_ids"))
    ok = None not in (volunteers, roles, overlaps, mute) and mute == len(ids) and roles <= volunteers
    return _tie(fixes, ok, "FAIL: mute segments must match the listed cue ids and roles must fit the volunteers.")


def _grade_cohorts(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    donors = _int_value(got, "donors")
    counts = [_int_value(got, key) for key in ("retained", "new", "reactivated", "lybunt", "sybunt", "inactive")]
    retention = _dec_value(got, "retention_pct")
    ok = donors is not None and all(value is not None and value >= 0 for value in counts) and retention is not None
    ok = ok and sum(value for value in counts if value is not None) == donors and 0 <= retention <= 100
    return _tie(fixes, ok, "FAIL: the donor cohorts must partition the donors and retention must run from 0 to 100.")


def _grade_portfolio(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    prospects, officers = _int_value(got, "prospects"), _int_value(got, "officers")
    maximum, over = _int_value(got, "max_portfolio"), _int_value(got, "over_cap")
    stalled, moves = _int_value(got, "stalled"), _int_value(got, "bad_moves")
    ok = None not in (prospects, officers, maximum, over, stalled, moves)
    ok = ok and officers <= prospects and maximum <= prospects and over <= officers and stalled <= prospects and moves <= prospects
    return _tie(fixes, ok, "FAIL: the portfolio counts and alerts must fit the prospect count.")


def _grade_matching(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    claims, paid = _int_value(got, "claims"), _int_value(got, "paid_match")
    pending, fee, net = _int_value(got, "pending_match"), _int_value(got, "fee"), _int_value(got, "net")
    out, unmatched = _int_value(got, "out_of_bounds"), _int_value(got, "unmatched")
    ok = None not in (claims, paid, pending, fee, net, out, unmatched)
    ok = ok and net == paid - fee and out <= claims and unmatched <= claims
    return _tie(fixes, ok, "FAIL: the matching gift net must tie paid match minus fee and the counts must fit the claims.")


def _grade_meals(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    clients, routes = _int_value(got, "clients"), _int_value(got, "routes")
    maximum, hot, cold = _int_value(got, "max_route"), _int_value(got, "hot_load"), _int_value(got, "cold_load")
    tagged = _int_value(got, "diet_tagged")
    ok = None not in (clients, routes, maximum, hot, cold, tagged)
    ok = ok and routes <= clients and maximum <= clients and hot <= maximum and cold <= maximum and tagged <= clients
    return _tie(fixes, ok, "FAIL: the route loads and diet tags must fit the client count.")


def _grade_mentor(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    pairs, active = _int_value(got, "pairs"), _int_value(got, "active")
    gender, clearance = _int_value(got, "gender_bad"), _int_value(got, "clearance_bad")
    contact = _int_value(got, "contact_bad")
    ok = None not in (pairs, active, gender, clearance, contact)
    ok = ok and active == pairs and gender <= pairs and clearance <= pairs and contact <= pairs
    return _tie(fixes, ok, "FAIL: the mentor compliance failures must fit the pair count.")


def _grade_missions(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    travelers, funded = _int_value(got, "travelers"), _int_value(got, "funded")
    shortfall, passport = _int_value(got, "shortfall"), _int_value(got, "passport_bad")
    release = _int_value(got, "release_bad")
    ok = None not in (travelers, funded, shortfall, passport, release)
    ok = ok and funded <= travelers and shortfall >= 0 and passport <= travelers and release <= travelers
    return _tie(fixes, ok, "FAIL: the mission funding and document failures must fit the traveler count.")


def _grade_mutual(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    grants = _int_value(got, "grants")
    dups = [_int_value(got, key) for key in ("dup_handle", "dup_address", "dup_phone", "over_cap")]
    total = _int_value(got, "total_paid")
    ok = grants is not None and all(value is not None and 0 <= value <= grants for value in dups) and total is not None and total >= 0
    return _tie(fixes, ok, "FAIL: the duplicate and cap counts must fit the grant count.")


def _grade_patrol(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    shifts, pair_bad = _int_value(got, "shifts"), _int_value(got, "pair_bad")
    covered, uncovered = _int_value(got, "sectors_covered"), _int_value(got, "uncovered")
    incidents = _int_value(got, "incidents")
    categories = _tokens(_value(got, "categories"))
    ok = None not in (shifts, pair_bad, covered, uncovered, incidents)
    ok = ok and pair_bad <= shifts and incidents <= shifts and incidents == len(categories) and covered + uncovered >= 1
    return _tie(fixes, ok, "FAIL: patrol pairs, sector coverage and incident categories must tie to the shifts.")


def _grade_noncash(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    assets, accepted, rejected = _int_value(got, "assets"), _int_value(got, "accepted"), _int_value(got, "rejected")
    phase, liquid, board = _int_value(got, "phase_bad"), _int_value(got, "liquid_bad"), _int_value(got, "board_bad")
    f83, f82 = _int_value(got, "f8283"), _int_value(got, "f8282")
    ok = None not in (assets, accepted, rejected, phase, liquid, board, f83, f82)
    ok = ok and accepted + rejected == assets and board <= assets and f83 <= assets and f82 <= f83
    return _tie(fixes, ok, "FAIL: the gift decisions and 8282/8283 flags must fit the asset count.")


def _grade_p2p(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    gross, fees, covered = _int_value(got, "gross"), _int_value(got, "fees"), _int_value(got, "covered_fee")
    net, teams = _int_value(got, "net"), _int_value(got, "teams")
    top = _int_value(got, "top_total")
    ok = None not in (gross, fees, covered, net, teams, top)
    ok = ok and net == gross - fees + covered and 0 <= covered <= fees and teams >= 1 and top <= gross
    return _tie(fixes, ok, "FAIL: the peer-to-peer net must tie gross minus fees plus donor-covered fees.")


def _grade_parish(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    households, envelopes = _int_value(got, "households"), _int_value(got, "envelopes")
    dup, orphan, linked = _int_value(got, "dup_env"), _int_value(got, "orphan_sacraments"), _int_value(got, "linked")
    ok = None not in (households, envelopes, dup, orphan, linked)
    ok = ok and envelopes <= households and dup == households - envelopes and linked + orphan == households
    return _tie(fixes, ok, "FAIL: parish envelopes and sacrament links must tie to the household count.")


def _grade_pastoral(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    requests, urgent = _int_value(got, "requests"), _int_value(got, "urgent")
    routine, overdue = _int_value(got, "routine"), _int_value(got, "overdue")
    ids, zones = _tokens(_value(got, "overdue_ids")), _int_value(got, "zones")
    ok = None not in (requests, urgent, routine, overdue, zones)
    ok = ok and urgent + routine == requests and overdue == len(ids) and zones >= 1
    return _tie(fixes, ok, "FAIL: the pastoral SLA counts must tie to the request count and listed ids.")


def _grade_petition(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    signatures, valid = _int_value(got, "signatures"), _int_value(got, "valid")
    duplicates, out = _int_value(got, "duplicates"), _int_value(got, "out_district")
    missing, illegible = _int_value(got, "missing_date"), _int_value(got, "illegible")
    ok = None not in (signatures, valid, duplicates, out, missing, illegible)
    ok = ok and valid <= signatures and duplicates <= signatures and out <= signatures and missing <= signatures and illegible <= signatures
    return _tie(fixes, ok, "FAIL: the petition validity flags must fit the signature count.")


def _grade_cleanup(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    wards, volunteers = _int_value(got, "wards"), _int_value(got, "volunteers")
    effective = _int_value(got, "effective")
    supplies = [_int_value(got, key) for key in ("gloves", "bags", "saplings", "mulch", "water")]
    ok = None not in (wards, volunteers, effective) and effective >= volunteers
    ok = ok and all(value is not None and value >= effective for value in supplies)
    return _tie(fixes, ok, "FAIL: the precinct kit totals must cover the buffered volunteer count.")


GRADERS = {
    "gov-np-impact-report-990-parity": _grade_impact,
    "gov-np-inkind-8283-threshold": _grade_inkind,
    "gov-np-irc4958-excess-benefit": _grade_4958,
    "gov-np-landtrust-parcel-steward": _grade_landtrust,
    "gov-np-liturgical-feast-cal-ics": _grade_liturgical,
    "gov-np-livestream-tech-mute-log": _grade_livestream,
    "gov-np-lybunt-sybunt-retention": _grade_cohorts,
    "gov-np-majorgift-portfolio-bal": _grade_portfolio,
    "gov-np-matching-gift-reconcile": _grade_matching,
    "gov-np-meals-on-wheels-route-diet": _grade_meals,
    "gov-np-mentor-foster-contact-qa": _grade_mentor,
    "gov-np-missions-trip-support-chk": _grade_missions,
    "gov-np-mutual-aid-dup-cap-audit": _grade_mutual,
    "gov-np-neighborhood-watch-patrol": _grade_patrol,
    "gov-np-noncash-gift-accept-chk": _grade_noncash,
    "gov-np-p2p-fundraise-fee-tieout": _grade_p2p,
    "gov-np-parish-census-sacrament": _grade_parish,
    "gov-np-pastoral-care-visit-sla": _grade_pastoral,
    "gov-np-petition-sig-validity": _grade_petition,
    "gov-np-precinct-cleanup-kit-bom": _grade_cleanup,
}


def _expected_rows(case: dict) -> tuple[list[tuple[str, str]] | None, dict[str, str], list[str]]:
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return None, {}, ["FAIL: the case has no expected card."]
    task_id = expected.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, {}, ["FAIL: the expected card task_id is not supported."]
    try:
        pairs = _parse_lines(expected.get("lines"))
    except CardError:
        return None, {}, ["FAIL: the expected card lines are invalid."]
    return pairs, dict(pairs), []


def check_grade(case: dict, output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    rows, exp, fixes = _expected_rows(case)
    if rows is None:
        return fixes
    if case["expected"].get("task_id") != card.task_id:
        return ["FAIL: task_id does not match the expected card."]
    return GRADERS[card.task_id](card, exp)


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
    except (OSError, ValueError) as exc:
        print(f"FIX: cannot read the case or output file: {exc}", file=sys.stderr)
        return 1
    fixes = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    if fixes:
        for line in fixes:
            print(line, file=sys.stderr)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
