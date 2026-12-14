#!/usr/bin/env python3
"""Deterministic two-layer checker for the HR posting, leave, LOA and hiring-loop card skill.

The model copies one four-line HR brief into a two-key JSON card: task_id and
lines. This renderer reads that card with a prefix-tolerant parser, routes it by
its cue and its unique parameter and record keys, dispatches to one of twenty
dedicated Decimal and date solvers, and prints one canonical compact JSON object
whose rows are the grounded answer.

The twenty solvers cover:
1.  Washington EPOA pay-range and benefits-summary posting lint
2.  bereavement, jury-duty and voting leave paid-hours audit
3.  safe-time and crime-victim leave statutory day grant
4.  organ and bone-marrow donor paid-day mandate
5.  school-visitation leave yearly and monthly hour caps
6.  state mini-FMLA coverage for small employers
7.  USERRA military differential pay
8.  volunteer firefighter and EMS protected absence
9.  unpaid LOA equity vesting pause and date shift
10. LOA return-to-work fitness and access gate
11. interview panel cross-team balance
12. scorecard feedback SLA latency in business hours
13. competency question bank coverage assignment
14. interview recording retention purge dates
15. reference call booking across time zones
16. interview loop reschedule swap
17. pre-debrief scorecard completeness hold
18. shadow pairing with calibrated leads
19. campus superday room and panel grid
20. blinded take-home grading assignment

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
    "hr-jd-wa-epoa-benefits-lint",
    "hr-leave-bereavement-jury-vote",
    "hr-leave-domestic-violence-safe",
    "hr-leave-organ-bone-donor-pay",
    "hr-leave-school-activities-ca",
    "hr-leave-state-unpaid-small-org",
    "hr-leave-userra-differential",
    "hr-leave-volunteer-ff-ems-protect",
    "hr-loa-equity-vesting-pause",
    "hr-loa-return-to-work-fitness",
    "hr-loop-panel-cross-team-check",
    "hr-loop-panel-feedback-latency",
    "hr-loop-question-bank-assign",
    "hr-loop-recording-purge-calc",
    "hr-loop-reference-slot-book",
    "hr-loop-reschedule-cascade-fix",
    "hr-loop-scorecard-pre-debrief",
    "hr-loop-shadow-pairing-rules",
    "hr-loop-superday-room-pack",
    "hr-loop-takehome-blind-assign",
)

CUES: dict[str, str] = {
    TASK_IDS[0]: "WA EPOA benefits lint",
    TASK_IDS[1]: "Bereavement jury vote",
    TASK_IDS[2]: "Safe time grant",
    TASK_IDS[3]: "Donor leave paid",
    TASK_IDS[4]: "School visit caps",
    TASK_IDS[5]: "Small org FMLA",
    TASK_IDS[6]: "USERRA pay differential",
    TASK_IDS[7]: "Responder dispatch protect",
    TASK_IDS[8]: "LOA vesting shift",
    TASK_IDS[9]: "Return to work gate",
    TASK_IDS[10]: "Panel cross team",
    TASK_IDS[11]: "Scorecard SLA latency",
    TASK_IDS[12]: "Question bank assign",
    TASK_IDS[13]: "Recording purge due",
    TASK_IDS[14]: "Reference call booking",
    TASK_IDS[15]: "Loop reschedule swap",
    TASK_IDS[16]: "Debrief scorecard hold",
    TASK_IDS[17]: "Shadow pairing caps",
    TASK_IDS[18]: "Superday room grid",
    TASK_IDS[19]: "Blind takehome grading",
}

PARAM_KEY: dict[str, str] = {
    TASK_IDS[0]: "wapost",
    TASK_IDS[1]: "civic",
    TASK_IDS[2]: "safe",
    TASK_IDS[3]: "donor",
    TASK_IDS[4]: "school",
    TASK_IDS[5]: "small",
    TASK_IDS[6]: "les",
    TASK_IDS[7]: "dispatch",
    TASK_IDS[8]: "loavest",
    TASK_IDS[9]: "rtw",
    TASK_IDS[10]: "panelbal",
    TASK_IDS[11]: "latency",
    TASK_IDS[12]: "qbank",
    TASK_IDS[13]: "purge",
    TASK_IDS[14]: "refbook",
    TASK_IDS[15]: "reswap",
    TASK_IDS[16]: "debrief",
    TASK_IDS[17]: "shadow",
    TASK_IDS[18]: "superday",
    TASK_IDS[19]: "blindgrade",
}

RECORD_KEY: dict[str, str] = {
    TASK_IDS[0]: "jdrows",
    TASK_IDS[1]: "claims",
    TASK_IDS[2]: "safes",
    TASK_IDS[3]: "donors",
    TASK_IDS[4]: "visits",
    TASK_IDS[5]: "sites",
    TASK_IDS[6]: "stubs",
    TASK_IDS[7]: "calls",
    TASK_IDS[8]: "grants",
    TASK_IDS[9]: "cases",
    TASK_IDS[10]: "panel",
    TASK_IDS[11]: "cards",
    TASK_IDS[12]: "bank",
    TASK_IDS[13]: "recs",
    TASK_IDS[14]: "refs",
    TASK_IDS[15]: "loop",
    TASK_IDS[16]: "slots",
    TASK_IDS[17]: "roster",
    TASK_IDS[18]: "grid",
    TASK_IDS[19]: "zips",
}

CARD_KEYS = frozenset({"task_id", "lines"})
GENERIC_TAGS = frozenset({"task", "task_id", "entity", "date", "release_date", "start_date"})
KNOWN_TAGS = GENERIC_TAGS | frozenset(PARAM_KEY.values()) | frozenset(RECORD_KEY.values())

LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*:\s*(.*)$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*=\s*(.*)$")
BULLET_RE = re.compile(r"^[-*\u2022]\s+")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STAMP_RE = re.compile(r"^(\d{2})(\d{2})-(\d{2})$")
ENTITY_PIPE_RE = re.compile(
    r"^(?P<name>.*?)\s*\|\s*(?:(?:date|release\s+date|start\s+date)\s*[:=]\s*)?(?P<date>\d{4}-\d{2}-\d{2})\s*$",
    re.I,
)

FREE_MAIL = frozenset({"gmail.com", "yahoo.com", "outlook.com"})
STATE_JURY_DAYS = {"CA": 5, "NY": 3, "IL": 5, "OR": 5}
STATE_BEREAVE_DAYS = {"CA": 5, "IL": 3, "OR": 3, "NY": 0}
STATE_SAFE_HOURS = {"CA": 40, "NY": 20, "IL": 96, "WA": 40, "OR": 40, "CO": 40}
STATE_DONOR_DAYS = {
    "CA": {"organ": 30, "marrow": 5},
    "NY": {"organ": 30, "marrow": 5},
    "IL": {"organ": 30, "marrow": 5},
    "MN": {"organ": 5, "marrow": 5},
    "OR": {"organ": 5, "marrow": 5},
}
STATE_SCHOOL_CAPS = {"CA": (40, 8), "IL": (8, 8), "NC": (4, 4), "DC": (16, 16)}
STATE_MINI_THRESHOLD = {"OR": 1, "CO": 1, "ME": 15, "VT": 10, "DC": 1, "RI": 30}
RETENTION_DAYS = {"eu": 30, "us": 365, "ca": 730}
WORK_START = 9
WORK_END = 17


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _cued(text: str) -> str | None:
    key = _norm(text)
    if not key:
        return None
    for task_id in TASK_IDS:
        if _norm(CUES[task_id]) == key or _norm(task_id) == key:
            return task_id
    return None


def _dec(text: str, label: str = "value") -> Decimal:
    try:
        value = Decimal(str(text).strip())
    except (InvalidOperation, ValueError, AttributeError):
        _fail("FIX: the " + label + " field must be a number.")
    if not value.is_finite():
        _fail("FIX: the " + label + " field must be a finite number.")
    return value


def _whole(text: str, low: int = 0, label: str = "value") -> int:
    raw = str(text).strip()
    if not re.fullmatch(r"-?\d+", raw):
        _fail("FIX: the " + label + " field must be a whole number.")
    number = int(raw, 10)
    if number < low:
        _fail("FIX: the " + label + " field sits below its allowed floor.")
    return number


def _date(text: str, label: str = "date") -> dt.date:
    raw = str(text).strip()
    if not DATE_RE.match(raw):
        _fail("FIX: the " + label + " field must be written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        _fail("FIX: the " + label + " field must be a real calendar date.")


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _pair_key(line: str) -> str | None:
    match = PAIR_RE.match(line)
    return _norm(match.group(1)) if match is not None else None


def _top_label(line: str) -> bool:
    if ":" in line:
        head = _norm(line.split(":", 1)[0])
        return head in KNOWN_TAGS
    key = _pair_key(line)
    return key is not None and key in KNOWN_TAGS


def _is_continuation(line: str, previous: str) -> bool:
    if line[0] in ";,":
        return True
    if previous.rstrip().endswith((";", ",")) and not _top_label(line):
        return True
    key = _pair_key(line)
    return key is not None and key not in KNOWN_TAGS


class Brief:
    """One parsed brief: identity, optional cue and the parameter and record lines."""

    __slots__ = ("cue", "entity", "date", "records")

    def __init__(self) -> None:
        self.cue: str | None = None
        self.entity: str | None = None
        self.date: str | None = None
        self.records: list[tuple[str, str]] = []


def _clean_date(text: str) -> str:
    return re.sub(r"^(?:date|release\s+date|start\s+date)\s*[:=]\s*", "", text.strip(), flags=re.I).strip()


def _split_entity(line: str, brief: Brief) -> bool:
    if ":" in line:
        head = _norm(line.split(":", 1)[0])
        if head in KNOWN_TAGS and head not in GENERIC_TAGS:
            return False
    match = ENTITY_PIPE_RE.match(line)
    if match is None:
        return False
    name = re.sub(r"^(?:entity)\s*[:=]\s*", "", match.group("name").strip(), flags=re.I).strip()
    if name:
        brief.entity = name
    brief.date = match.group("date")
    return True


def parse_lines(raw_lines: Any) -> Brief:
    """Parse copied card lines with bullets, wrapping and optional prefixes tolerated."""
    if isinstance(raw_lines, str):
        raw_lines = [raw_lines]
    if not isinstance(raw_lines, list):
        _fail("FIX: lines must be an array of strings.")
    expanded: list[str] = []
    for item in raw_lines:
        if not isinstance(item, str):
            _fail("FIX: every lines entry must be a string.")
        text = item.replace("\r\n", "\n").replace("\r", "\n")
        expanded.extend(text.split("\n"))
    clean: list[str] = []
    for raw in expanded:
        line = BULLET_RE.sub("", raw.strip())
        if not line:
            continue
        if "<" in line or ">" in line:
            _fail("FIX: copy real data lines from the brief, never angle-bracket placeholders.")
        if clean and _is_continuation(line, clean[-1]):
            clean[-1] = clean[-1].rstrip().rstrip(";,") + "; " + line.lstrip(";, ").strip()
            continue
        clean.append(line)
    brief = Brief()
    for line in clean:
        if _split_entity(line, brief):
            continue
        labelled = LABEL_RE.match(line)
        paired = PAIR_RE.match(line) if labelled is None else None
        if labelled is not None:
            tag = _norm(labelled.group(1))
            rest = labelled.group(2).strip()
        elif paired is not None:
            tag = _norm(paired.group(1))
            rest = paired.group(2).strip()
        else:
            if _cued(line) is not None:
                brief.cue = line
            continue
        if tag in {"task", "task_id"}:
            brief.cue = rest
        elif tag == "entity":
            if _split_entity(rest, brief):
                continue
            brief.entity = rest
        elif tag in {"date", "release_date", "start_date"}:
            brief.date = _clean_date(rest)
        else:
            brief.records.append((tag, rest))
    return brief


def _find(brief: Brief, tag: str) -> str:
    found = [rest for name, rest in brief.records if name == _norm(tag)]
    if not found:
        _fail("FIX: the card must copy the " + tag.upper() + " line.")
    if len(found) > 1:
        _fail("FIX: the card carries the " + tag.upper() + " line more than once.")
    return found[0]


def _identity(brief: Brief) -> tuple[str, dt.date]:
    if not brief.entity or not brief.entity.strip():
        _fail("FIX: the Entity line must carry the organization name.")
    if not brief.date:
        _fail("FIX: the Date line must carry an ISO date.")
    return brief.entity.strip(), _date(brief.date)


def signature(brief: Brief) -> set[str]:
    return {name for name, _ in brief.records if name not in GENERIC_TAGS}


def required_keys(task_id: str) -> frozenset[str]:
    return frozenset({_norm(PARAM_KEY[task_id]), _norm(RECORD_KEY[task_id])})


def _route(task_id: str, brief: Brief) -> None:
    keys = signature(brief)
    cued = _cued(brief.cue) if brief.cue else None
    if brief.cue and cued is None:
        _fail("FIX: the Task cue does not match any task in the table.")
    if task_id in SOLVERS and required_keys(task_id) <= keys:
        if cued is not None and cued != task_id:
            _fail("FIX: set task_id to " + cued)
        return
    foreign = {
        other
        for tag in keys
        for other in TASK_IDS
        if other != task_id and tag in {_norm(PARAM_KEY[other]), _norm(RECORD_KEY[other])}
    }
    if len(foreign) == 1:
        _fail("FIX: set task_id to " + next(iter(foreign)))
    matches = [other for other in TASK_IDS if required_keys(other) <= keys]
    if len(matches) == 1:
        _fail("FIX: set task_id to " + matches[0])
    owners = [
        other
        for other in TASK_IDS
        if any(tag in {_norm(PARAM_KEY[other]), _norm(RECORD_KEY[other])} for tag in keys)
    ]
    if len(owners) == 1 and owners[0] != task_id:
        _fail("FIX: set task_id to " + owners[0])
    if cued is not None and required_keys(cued) <= keys:
        _fail("FIX: set task_id to " + cued)
    _fail("FIX: the copied lines do not match this task_id.")


def parse_params(brief: Brief, task_id: str) -> dict[str, str]:
    rest = _find(brief, PARAM_KEY[task_id])
    pairs: dict[str, str] = {}
    for chunk in rest.split(";"):
        item = chunk.strip()
        if not item:
            continue
        if "=" not in item:
            _fail("FIX: the parameter line must use key=value fields.")
        key, _, value = item.partition("=")
        if not key.strip() or not value.strip():
            _fail("FIX: every parameter field must carry a key and a value.")
        pairs[_norm(key)] = value.strip()
    if not pairs:
        _fail("FIX: the parameter line must carry key=value fields.")
    return pairs


def parse_rows(brief: Brief, task_id: str) -> list[list[str]]:
    rest = _find(brief, RECORD_KEY[task_id])
    chunks = [chunk.strip() for chunk in rest.split(";") if chunk.strip()]
    if not chunks:
        _fail("FIX: the record line must carry semicolon-separated rows.")
    rows: list[list[str]] = []
    seen: set[str] = set()
    for chunk in chunks:
        cells = [cell.strip() for cell in chunk.split("|")]
        if not cells or not cells[0]:
            _fail("FIX: every record row must carry its identifier.")
        if cells[0] in seen:
            _fail("FIX: every record identifier must be unique.")
        seen.add(cells[0])
        rows.append(cells)
    return rows


def _need(row: list[str], width: int) -> None:
    if len(row) != width:
        _fail("FIX: every record row must carry the exact field count of the brief.")


def _flag(text: str, label: str = "flag") -> int:
    value = _whole(text, 0, label)
    if value > 1:
        _fail("FIX: the " + label + " field must be zero or one.")
    return value


def _biz_hours(start: dt.datetime, end: dt.datetime) -> Decimal:
    if end <= start:
        return Decimal(0)
    total = Decimal(0)
    day = start.date()
    while day <= end.date():
        if day.weekday() < 5:
            lo = max(start, dt.datetime.combine(day, dt.time(WORK_START)))
            hi = min(end, dt.datetime.combine(day, dt.time(WORK_END)))
            if hi > lo:
                total += Decimal((hi - lo).total_seconds()) / Decimal(3600)
        day += dt.timedelta(days=1)
    return total


def _business_days_after(start: dt.date, end: dt.date) -> int:
    if end <= start:
        return 0
    count = 0
    day = start + dt.timedelta(days=1)
    while day <= end:
        if day.weekday() < 5:
            count += 1
        day += dt.timedelta(days=1)
    return count


def _nth_business(start: dt.date, n: int) -> dt.date:
    day = start
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    added = 0
    while added < n:
        day += dt.timedelta(days=1)
        if day.weekday() < 5:
            added += 1
    return day


def _stamp(text: str, year: int) -> dt.datetime:
    match = STAMP_RE.match(text.strip())
    if match is None:
        _fail("FIX: every time stamp must be written MMDD-HH.")
    month, day, hour = (int(part) for part in match.groups())
    try:
        return dt.datetime(year, month, day, hour)
    except ValueError:
        _fail("FIX: every time stamp must be a real date and hour.")


def _brief_task(brief: Brief) -> str:
    cued = _cued(brief.cue) if brief.cue else None
    keys = signature(brief)
    if cued is not None and required_keys(cued) <= keys:
        return cued
    matches = [task_id for task_id in TASK_IDS if required_keys(task_id) <= keys]
    if len(matches) == 1:
        return matches[0]
    _fail("FIX: the brief does not identify one task.")


# ==== shared core begin ====


def _solve_wa_epoa(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    low = _whole(params.get("min", ""), 1, "minimum")
    high = _whole(params.get("max", ""), 1, "maximum")
    floor = _whole(params.get("floor", ""), 0, "floor")
    bonus_required = _flag(params.get("bonus", ""), "bonus")
    if high < low:
        _fail("FIX: the salary maximum must not sit below the minimum.")
    out: list[str] = []
    passing = 0
    for row in rows:
        _need(row, 5)
        listing, med, k401, pto, bonus = row
        flags = (_flag(med, "medical"), _flag(k401, "401k"), _flag(pto, "pto"), _flag(bonus, "bonus row"))
        ok = low <= high and low >= floor and flags[0] == 1 and flags[1] == 1 and flags[2] == 1
        if bonus_required == 1:
            ok = ok and flags[3] == 1
        passing += 1 if ok else 0
        out.append(listing + ": " + ("pass" if ok else "fail"))
    mid = (Decimal(low) + Decimal(high)) / Decimal(2)
    out.extend(
        [
            "Mid: " + _s(mid),
            "Spread: " + _s(Decimal(high - low)),
            "Passing: " + str(passing),
            "Verdict: " + ("PASS" if passing == len(rows) else "FIX"),
        ]
    )
    return out


def _solve_civic(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    vote_hours = _whole(params.get("vote", ""), 0, "vote")
    jury_days = _whole(params.get("jury", ""), 0, "jury")
    bereave_days = _whole(params.get("bereave", ""), 0, "bereave")
    cap = _whole(params.get("cap", ""), 0, "cap")
    out: list[str] = []
    paid_total = Decimal(0)
    short_total = Decimal(0)
    for row in rows:
        _need(row, 5)
        claim, state, kind, hours_text, bank_text = row
        state = state.upper()
        hours = _dec(hours_text, "hours")
        bank = _dec(bank_text, "paid bank")
        if hours < 0 or bank < 0:
            _fail("FIX: claimed hours and paid hours must not be negative.")
        if kind == "vote":
            entitlement = Decimal(vote_hours) if state in {"CA", "NY"} else Decimal(0)
        elif kind == "jury":
            entitlement = Decimal(STATE_JURY_DAYS.get(state, jury_days)) * Decimal(8)
        elif kind == "bereave":
            entitlement = Decimal(STATE_BEREAVE_DAYS.get(state, bereave_days)) * Decimal(8)
        else:
            _fail("FIX: every claim type must be vote, jury or bereave.")
        granted = min(hours, entitlement)
        paid = min(granted, max(Decimal(0), Decimal(cap) - bank))
        short = hours - granted
        paid_total += paid
        short_total += short
        out.append(
            claim
            + ": g="
            + _s(granted, 1)
            + " p="
            + _s(paid, 1)
            + " s="
            + _s(short, 1)
        )
    out.extend(
        [
            "Paid: " + _s(paid_total, 1),
            "Short: " + _s(short_total, 1),
            "Verdict: " + ("PASS" if short_total == 0 else "FIX"),
        ]
    )
    return out


def _solve_safe(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    notice = _whole(params.get("notice", ""), 0, "notice")
    docmin = _whole(params.get("docmin", ""), 0, "docmin")
    out: list[str] = []
    granted_total = Decimal(0)
    holds = 0
    for row in rows:
        _need(row, 5)
        request, state, hours_text, doc_text, notice_text = row
        state = state.upper()
        if state not in STATE_SAFE_HOURS:
            _fail("FIX: every safe-time state must be one of the covered states.")
        hours = _dec(hours_text, "hours")
        if hours <= 0:
            _fail("FIX: every safe-time request must carry positive hours.")
        doc = _flag(doc_text, "documentation")
        noticed = _whole(notice_text, 0, "notice days")
        granted = min(hours, Decimal(STATE_SAFE_HOURS[state]))
        hold = hours > Decimal(docmin) and (doc == 0 or noticed < notice)
        if hold:
            granted = Decimal(0)
            holds += 1
        granted_total += granted
        out.append(request + ": g=" + _s(granted, 1) + " h=" + ("yes" if hold else "no"))
    out.extend(["Granted: " + _s(granted_total, 1), "Holds: " + str(holds), "Verdict: " + ("PASS" if holds == 0 else "FIX")])
    return out


def _solve_donor(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    organ = _whole(params.get("organ", ""), 0, "organ")
    marrow = _whole(params.get("marrow", ""), 0, "marrow")
    deduct = _flag(params.get("deduct", ""), "deduct")
    out: list[str] = []
    paid_total = Decimal(0)
    pto_hits = 0
    for row in rows:
        _need(row, 5)
        donor, state, kind, days_text, pto_text = row
        state = state.upper()
        days = _dec(days_text, "days")
        if days <= 0:
            _fail("FIX: every donor request must carry positive days.")
        pto = _flag(pto_text, "pto")
        table = STATE_DONOR_DAYS.get(state)
        if table is None:
            entitlement = Decimal(organ if kind == "organ" else marrow)
        else:
            entitlement = Decimal(table.get(kind, 0))
        paid = min(days, entitlement)
        violation = deduct == 0 and pto == 1 and paid > 0
        pto_hits += 1 if violation else 0
        paid_total += paid
        out.append(donor + ": p=" + _s(paid, 1) + " v=" + ("yes" if violation else "no"))
    out.extend(["Paid: " + _s(paid_total, 1), "PtoHits: " + str(pto_hits), "Verdict: " + ("PASS" if pto_hits == 0 else "FIX")])
    return out


def _solve_school(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    year_cap = _whole(params.get("yr", ""), 1, "year")
    month_cap = _whole(params.get("mo", ""), 1, "month")
    advance = _whole(params.get("adv", ""), 0, "advance")
    used_year: dict[str, Decimal] = {}
    used_month: dict[tuple[str, int], Decimal] = {}
    out: list[str] = []
    granted_total = Decimal(0)
    holds = 0
    for row in rows:
        _need(row, 5)
        visit, state, month_text, hours_text, notice_text = row
        state = state.upper()
        month = _whole(month_text, 1, "month")
        if month > 12:
            _fail("FIX: every visit month must sit between one and twelve.")
        hours = _dec(hours_text, "hours")
        noticed = _whole(notice_text, 0, "notice")
        if hours <= 0:
            _fail("FIX: every visit request must carry positive hours.")
        cap_year, cap_month = STATE_SCHOOL_CAPS.get(state, (year_cap, month_cap))
        late = noticed < advance
        granted = Decimal(0)
        if not late:
            left_month = Decimal(cap_month) - used_month.get((state, month), Decimal(0))
            left_year = Decimal(cap_year) - used_year.get(state, Decimal(0))
            granted = min(hours, max(Decimal(0), left_month), max(Decimal(0), left_year))
            used_month[(state, month)] = used_month.get((state, month), Decimal(0)) + granted
            used_year[state] = used_year.get(state, Decimal(0)) + granted
        else:
            holds += 1
        granted_total += granted
        out.append(visit + ": g=" + _s(granted, 1) + " n=" + ("late" if late else "ok"))
    out.extend(["Granted: " + _s(granted_total, 1), "Holds: " + str(holds), "Verdict: " + ("PASS" if holds == 0 else "FIX")])
    return out


def _solve_small(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    fed = _whole(params.get("fed", ""), 1, "federal")
    tenure = _whole(params.get("tenure", ""), 0, "tenure")
    hours_needed = _whole(params.get("hours", ""), 0, "hours")
    out: list[str] = []
    covered = 0
    eligible = 0
    bad_cover = 0
    for row in rows:
        _need(row, 5)
        site, state, head_text, tenure_text, hours_text = row
        state = state.upper()
        head = _whole(head_text, 1, "headcount")
        months = _whole(tenure_text, 0, "tenure")
        worked = _whole(hours_text, 0, "hours")
        threshold = STATE_MINI_THRESHOLD.get(state)
        if threshold is None:
            _fail("FIX: every site state must have a mini-FMLA threshold.")
        mini = threshold <= head < fed
        ok = mini and months >= tenure and worked >= hours_needed
        covered += 1 if mini else 0
        eligible += 1 if ok else 0
        bad_cover += 1 if (mini and not ok) else 0
        out.append(site + ": mini=" + ("yes" if mini else "no") + " elig=" + ("yes" if ok else "no"))
    out.extend(["Covered: " + str(covered), "Eligible: " + str(eligible), "Verdict: " + ("PASS" if bad_cover == 0 else "FIX")])
    return out


def _solve_userra(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    days = _whole(params.get("days", ""), 1, "days")
    floor = _dec(params.get("floor", ""), "floor")
    pto = _flag(params.get("pto", ""), "pto")
    out: list[str] = []
    diff_total = Decimal(0)
    zero_count = 0
    for row in rows:
        _need(row, 4)
        stub, base_text, les_text, days_text = row
        base = _dec(base_text, "base")
        les = _dec(les_text, "les")
        worked = _whole(days_text, 0, "worked")
        if base <= 0 or les < 0 or worked > days:
            _fail("FIX: every LES stub must carry a base pay, an LES pay and valid worked days.")
        raw = (base - les) * Decimal(worked) / Decimal(days)
        diff = max(floor, raw)
        zero_count += 1 if diff == 0 else 0
        diff_total += diff
        out.append(stub + ": d=" + _s(diff) + " keep=" + ("yes" if pto == 1 else "no"))
    out.extend(["Diff: " + _s(diff_total), "Zero: " + str(zero_count), "Verdict: " + ("PASS" if pto == 1 else "FIX")])
    return out


def _solve_responder(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    cap = _whole(params.get("cap", ""), 1, "cap")
    paid = _flag(params.get("paid", ""), "paid")
    points = _whole(params.get("points", ""), 0, "points")
    out: list[str] = []
    protected = 0
    point_total = 0
    emergency_miss = 0
    for row in rows:
        _need(row, 5)
        call, kind, emergency_text, hours_text, before_text = row
        emergency = _flag(emergency_text, "emergency")
        hours = _dec(hours_text, "hours")
        before = _whole(before_text, 0, "points before")
        if kind not in {"fire", "ems", "mutual"}:
            _fail("FIX: every dispatch type must be fire, ems or mutual.")
        if hours < 0:
            _fail("FIX: dispatch hours must not be negative.")
        protect = kind in {"fire", "ems"} and emergency == 1 and hours <= Decimal(cap)
        after = 0 if protect else before + points
        protected += 1 if protect else 0
        point_total += after
        if emergency == 1 and kind in {"fire", "ems"} and not protect:
            emergency_miss += 1
        wage = "paid" if protect and paid == 1 else "unpaid"
        out.append(call + ": p=" + ("yes" if protect else "no") + " pts=" + str(after) + " w=" + wage)
    out.extend(
        [
            "Protected: " + str(protected),
            "Points: " + str(point_total),
            "Verdict: " + ("PASS" if emergency_miss == 0 else "FIX"),
        ]
    )
    return out


def _solve_loa_vest(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    days = _whole(params.get("days", ""), 0, "days")
    threshold = _whole(params.get("thr", ""), 0, "threshold")
    excess = max(0, days - threshold)
    out: list[str] = []
    share_total = 0
    for row in rows:
        _need(row, 3)
        grant, vest_text, shares_text = row
        vest = _date(vest_text, "vest")
        shares = _whole(shares_text, 1, "shares")
        shifted = vest + dt.timedelta(days=excess)
        share_total += shares
        out.append(grant + ": " + shifted.isoformat() + " " + str(shares))
    out.extend(["Excess: " + str(excess), "Shares: " + str(share_total), "Verdict: PASS"])
    return out


def _solve_rtw(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    lead = _whole(params.get("lead", ""), 0, "lead")
    it_ready = _flag(params.get("it", ""), "it")
    out: list[str] = []
    due = 0
    holds = 0
    for row in rows:
        _need(row, 4)
        case, return_text, release_text, badge_text = row
        returned = _date(return_text, "return")
        release = _flag(release_text, "release")
        badge = _flag(badge_text, "badge")
        window = _business_days_after(as_of, returned)
        is_due = window <= lead
        hold = release == 0
        due += 1 if is_due else 0
        holds += 1 if (is_due and hold) else 0
        access = "ok" if (badge == 1 and it_ready == 1) else "wait"
        out.append(
            case + ": d=" + str(window) + " hold=" + ("yes" if hold else "no") + " it=" + access
        )
    out.extend(["Due: " + str(due), "Holds: " + str(holds), "Verdict: " + ("PASS" if holds == 0 else "FIX")])
    return out


def _solve_panel(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    hiring_min = _whole(params.get("hiring", ""), 0, "hiring")
    cross_min = _whole(params.get("cross", ""), 0, "cross")
    focus_min = _whole(params.get("focus", ""), 0, "focus")
    focus_count: dict[str, int] = {}
    hiring = 0
    cross = 0
    out: list[str] = []
    for row in rows:
        _need(row, 3)
        person, dept, focus = row
        dept = dept.lower()
        if dept not in {"hire", "cross"}:
            _fail("FIX: every panel department must be hire or cross.")
        hiring += 1 if dept == "hire" else 0
        cross += 1 if dept == "cross" else 0
        focus_count[focus] = focus_count.get(focus, 0) + 1
        out.append(person + ": " + ("ok" if focus_count[focus] == 1 else "dup"))
    dupes = sum(count - 1 for count in focus_count.values())
    distinct = len(focus_count)
    ok = hiring >= hiring_min and cross >= cross_min and dupes == 0 and distinct >= focus_min
    out.extend(["Hiring: " + str(hiring), "Cross: " + str(cross), "Dupes: " + str(dupes), "Verdict: " + ("PASS" if ok else "FIX")])
    return out


def _solve_latency(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    warn = _dec(params.get("warn", ""), "warn")
    escalation = _dec(params.get("esc", ""), "esc")
    if escalation < warn:
        _fail("FIX: the escalation limit must not sit below the warning limit.")
    out: list[str] = []
    warned = 0
    escalated = 0
    for row in rows:
        _need(row, 3)
        card, panel_text, submit_text = row
        panel = _stamp(panel_text, as_of.year)
        submit = _stamp(submit_text, as_of.year)
        if submit < panel:
            _fail("FIX: a scorecard cannot be submitted before its panel ends.")
        hours = _biz_hours(panel, submit)
        if hours >= escalation:
            bucket = "esc"
            escalated += 1
        elif hours >= warn:
            bucket = "warn"
            warned += 1
        else:
            bucket = "ok"
        out.append(card + ": " + _s(hours, 1) + " " + bucket)
    out.extend(
        [
            "Warn: " + str(warned),
            "Esc: " + str(escalated),
            "Verdict: " + ("PASS" if escalated == 0 else "FIX"),
        ]
    )
    return out


def _solve_bank(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    stages = _whole(params.get("stages", ""), 1, "stages")
    comps = _whole(params.get("comps", ""), 1, "comps")
    used_stage: set[int] = set()
    covered: set[str] = set()
    out: list[str] = []
    seen: set[str] = set()
    for row in rows:
        _need(row, 3)
        question, comp, stage_text = row
        if question in seen:
            _fail("FIX: every question identifier must be unique.")
        seen.add(question)
        stage = _whole(stage_text, 1, "stage")
        if stage > stages:
            _fail("FIX: every question stage must exist in the loop.")
        use = stage not in used_stage and comp not in covered
        if use:
            used_stage.add(stage)
            covered.add(comp)
        out.append(question + ": " + ("use" if use else "skip"))
    ok = len(covered) == comps and len(used_stage) == stages
    out.extend(
        [
            "Covered: " + str(len(covered)),
            "Stages: " + str(len(used_stage)),
            "Verdict: " + ("PASS" if ok else "FIX"),
        ]
    )
    return out


def _solve_purge(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    days = {
        "eu": _whole(params.get("eu", ""), 0, "eu"),
        "us": _whole(params.get("us", ""), 0, "us"),
        "ca": _whole(params.get("ca", ""), 0, "ca"),
    }
    out: list[str] = []
    overdue = 0
    for row in rows:
        _need(row, 4)
        rec, region, interview_text, consent_text = row
        region = region.lower()
        if region not in days:
            _fail("FIX: every recording region must be eu, us or ca.")
        interview = _date(interview_text, "interview")
        consent = _flag(consent_text, "consent")
        due = as_of if consent == 0 else interview + dt.timedelta(days=days[region])
        late = due <= as_of
        overdue += 1 if late else 0
        out.append(rec + ": " + due.isoformat() + " over=" + ("yes" if late else "no"))
    out.extend(["Overdue: " + str(overdue), "Verdict: " + ("PASS" if overdue == 0 else "FIX")])
    return out


def _solve_refbook(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    window = _whole(params.get("win", ""), 0, "window")
    start = _whole(params.get("start", ""), 0, "start")
    end = _whole(params.get("end", ""), 1, "end")
    if end <= start or end > 24:
        _fail("FIX: the booking window must sit inside one day.")
    if not 2 <= len(rows) <= 3:
        _fail("FIX: a reference plan needs two or three calls.")
    parsed: list[tuple[int, str, int, int]] = []
    for row in rows:
        _need(row, 4)
        ref, tz_text, offset_text, rank_text = row
        tz = int(tz_text, 10)
        offset = _whole(offset_text, 0, "day offset")
        rank = _whole(rank_text, 1, "rank")
        if not -12 <= tz <= 12:
            _fail("FIX: every reference time zone must sit between minus twelve and twelve.")
        parsed.append((rank, ref, tz, offset))
    parsed.sort()
    out: list[str] = []
    weekend = 0
    overflow = 0
    for index, (rank, ref, tz, offset) in enumerate(parsed):
        day = _nth_business(as_of, offset)
        if day.weekday() >= 5:
            weekend += 1
        minute = start * 60 + 15 * index
        if minute + 15 > end * 60:
            overflow += 1
            minute = end * 60 - 15
        local = dt.datetime.combine(day, dt.time(minute // 60, minute % 60))
        utc = local - dt.timedelta(hours=tz)
        out.append(ref + ": " + utc.strftime("%Y-%m-%d %H:%M"))
    ok = len(rows) in {2, 3} and weekend == 0 and overflow == 0 and all(offset <= window for _, _, _, offset in parsed)
    out.extend(
        [
            "Calls: " + str(len(rows)),
            "Weekend: " + str(weekend),
            "Verdict: " + ("PASS" if ok else "FIX"),
        ]
    )
    return out


def _solve_reswap(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    cancel = params.get("cancel", "").strip()
    alt = params.get("alt", "").strip()
    tag = params.get("tag", "").strip()
    if not cancel or not alt or not tag:
        _fail("FIX: the reschedule line must name the cancel, the alternate and the tag.")
    slots: list[tuple[str, str, str]] = []
    for row in rows:
        _need(row, 3)
        slot, interviewer, slot_tag = row
        slots.append((slot, interviewer, slot_tag))
    cancelled = [item for item in slots if item[1] == cancel]
    if len(cancelled) != 1:
        _fail("FIX: the cancelled interviewer must hold exactly one loop slot.")
    if cancelled[0][2] != tag:
        _fail("FIX: the alternate competency must match the cancelled slot tag.")
    if any(interviewer == alt for _, interviewer, _ in slots):
        _fail("FIX: the alternate cannot already hold a loop slot.")
    out: list[str] = []
    swapped = 0
    assigned: list[str] = []
    for slot, interviewer, slot_tag in slots:
        placed = alt if interviewer == cancel else interviewer
        swapped += 1 if interviewer == cancel else 0
        assigned.append(placed)
        out.append(slot + ": " + placed)
    double = len(assigned) - len(set(assigned))
    out.extend(
        [
            "Swapped: " + str(swapped),
            "Double: " + str(double),
            "Verdict: " + ("PASS" if swapped == 1 and double == 0 else "FIX"),
        ]
    )
    return out


def _solve_debrief(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    required = _flag(params.get("req", ""), "required")
    peek = _flag(params.get("peek", ""), "peek")
    out: list[str] = []
    done = 0
    missing = 0
    for row in rows:
        _need(row, 3)
        slot, status, card_text = row
        if status not in {"done", "pending"}:
            _fail("FIX: every slot status must be done or pending.")
        card = _flag(card_text, "scorecard")
        if status == "pending":
            state = "pending"
        elif card == 1 or required == 0:
            state = "ready"
            done += 1
        else:
            state = "hold"
            done += 1
            missing += 1
        out.append(slot + ": " + state)
    verdict = "HOLD" if missing > 0 else "PASS"
    if peek == 1:
        verdict = "FIX"
    out.extend(["Done: " + str(done), "Missing: " + str(missing), "Verdict: " + verdict])
    return out


def _solve_shadow(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    cap = _whole(params.get("cap", ""), 1, "cap")
    calibrated_min = _whole(params.get("calib", ""), 1, "calibrated")
    roster: list[tuple[str, str, int, int]] = []
    for row in rows:
        _need(row, 4)
        person, role, calib_text, load_text = row
        role = role.lower()
        if role not in {"lead", "trainee"}:
            _fail("FIX: every roster role must be lead or trainee.")
        profile = (_flag(calib_text, "calibrated"), _whole(load_text, 0, "load"))
        roster.append((person, role, profile[0], profile[1]))
    leads = [item for item in roster if item[1] == "lead" and item[2] == 1]
    loads = {item[0]: item[3] for item in leads}
    pairs: dict[str, str | None] = {}
    for person, role, calib, load in roster:
        if role != "trainee":
            continue
        chosen: str | None = None
        for lead, _, _, _ in leads:
            if lead != person and loads.get(lead, cap) < cap:
                chosen = lead
                loads[lead] = loads.get(lead, 0) + 1
                break
        pairs[person] = chosen
    out: list[str] = []
    for person, role, calib, load in roster:
        if role == "lead":
            out.append(person + ": lead=" + str(loads.get(person, load)))
        else:
            out.append(person + ": " + ("pair=" + pairs[person] if pairs.get(person) else "pair=none"))
    paired = sum(1 for value in pairs.values() if value is not None)
    unpaired = len(pairs) - paired
    ok = len(leads) >= calibrated_min and unpaired == 0 and all(load <= cap for load in loads.values())
    out.extend(["Pairs: " + str(paired), "Unpaired: " + str(unpaired), "Verdict: " + ("PASS" if ok else "FIX")])
    return out


def _solve_superday(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    rooms = _whole(params.get("rooms", ""), 1, "rooms")
    panels = _whole(params.get("panels", ""), 1, "panels")
    slots = _whole(params.get("slots", ""), 1, "slots")
    if rooms != panels:
        _fail("FIX: every room must host exactly one panel.")
    out: list[str] = []
    collisions = 0
    missing = 0
    orders: dict[str, list[int]] = {}
    for row in rows:
        _need(row, 1 + slots)
        candidate = row[0]
        order = [_whole(cell, 1, "panel") for cell in row[1:]]
        if any(panel > panels for panel in order):
            _fail("FIX: every candidate panel must exist in the room grid.")
        orders[candidate] = order
    for slot in range(1, slots + 1):
        taken: dict[int, list[str]] = {}
        for candidate, order in orders.items():
            room = order[slot - 1]
            taken.setdefault(room, []).append(candidate)
        for room in range(1, rooms + 1):
            occupants = taken.get(room, [])
            if not occupants:
                missing += 1
                out.append("S" + str(slot) + "R" + str(room) + ": EMPTY")
            elif len(occupants) == 1:
                out.append("S" + str(slot) + "R" + str(room) + ": " + occupants[0])
            else:
                collisions += len(occupants) - 1
                out.append("S" + str(slot) + "R" + str(room) + ": " + "+".join(occupants))
    for candidate, order in orders.items():
        if sorted(order) != list(range(1, panels + 1)):
            missing += 1
    out.extend(
        [
            "Collisions: " + str(collisions),
            "Missing: " + str(missing),
            "Verdict: " + ("PASS" if collisions == 0 and missing == 0 else "FIX"),
        ]
    )
    return out


def _solve_blind(params: dict[str, str], rows: list[list[str]], as_of: dt.date) -> list[str]:
    pool = _whole(params.get("pool", ""), 1, "pool")
    per = _whole(params.get("per", ""), 1, "per")
    out: list[str] = []
    leaks = 0
    for index, row in enumerate(rows, start=1):
        _need(row, 3)
        zip_id, slug, domain = row
        leak = "-" in slug or domain.strip().lower() in FREE_MAIL
        leaks += 1 if leak else 0
        first = 1 + (index - 1) % pool
        second = 1 + index % pool
        graders = "G" + str(first) + ",G" + str(second)
        out.append(zip_id + ": SUB-" + str(index).zfill(2) + " " + graders + " leak=" + ("yes" if leak else "no"))
    out.extend(
        [
            "Leaks: " + str(leaks),
            "Assigned: " + str(per * len(rows)),
            "Verdict: " + ("PASS" if leaks == 0 and per == 2 else "FIX"),
        ]
    )
    return out


SOLVERS: dict[str, Any] = {
    TASK_IDS[0]: _solve_wa_epoa,
    TASK_IDS[1]: _solve_civic,
    TASK_IDS[2]: _solve_safe,
    TASK_IDS[3]: _solve_donor,
    TASK_IDS[4]: _solve_school,
    TASK_IDS[5]: _solve_small,
    TASK_IDS[6]: _solve_userra,
    TASK_IDS[7]: _solve_responder,
    TASK_IDS[8]: _solve_loa_vest,
    TASK_IDS[9]: _solve_rtw,
    TASK_IDS[10]: _solve_panel,
    TASK_IDS[11]: _solve_latency,
    TASK_IDS[12]: _solve_bank,
    TASK_IDS[13]: _solve_purge,
    TASK_IDS[14]: _solve_refbook,
    TASK_IDS[15]: _solve_reswap,
    TASK_IDS[16]: _solve_debrief,
    TASK_IDS[17]: _solve_shadow,
    TASK_IDS[18]: _solve_superday,
    TASK_IDS[19]: _solve_blind,
}


def _proof(task_id: str, entity: str, as_of: dt.date, params: dict[str, str], rows: list[list[str]], lines: list[str]) -> str:
    payload = {
        "task_id": task_id,
        "entity": entity,
        "date": as_of.isoformat(),
        "params": params,
        "records": rows,
        "lines": lines,
    }
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def build_result(task_id: str, brief: Brief) -> dict[str, Any]:
    entity, as_of = _identity(brief)
    params = parse_params(brief, task_id)
    rows = parse_rows(brief, task_id)
    lines = ["Entity: " + entity, "Date: " + as_of.isoformat()]
    try:
        lines.extend(SOLVERS[task_id](params, rows, as_of))
    except CardError:
        raise
    except (ValueError, KeyError, ArithmeticError, InvalidOperation):
        _fail("FIX: the copied lines do not satisfy this task rule.")
    if len(lines) + 1 > 16:
        _fail("FIX: the result carries more rows than the card allows.")
    digest = _proof(task_id, entity, as_of, params, rows, lines)
    lines.append("Proof: " + digest)
    return {"task_id": task_id, "lines": lines}



# ==== checker layer ====


def derive(input_text: str) -> tuple[dict[str, Any], Brief]:
    """Recompute the answer card from the brief alone. Never reads expected output."""
    text = input_text or ""
    if text.strip().startswith("{"):
        try:
            card = json.loads(text)
        except json.JSONDecodeError:
            _fail("FIX: the brief must be one four-line card.")
        if not isinstance(card, dict) or "lines" not in card:
            _fail("FIX: the brief must carry the four copied lines.")
        brief = parse_lines(card.get("lines"))
    else:
        brief = parse_lines(text.splitlines())
    _identity(brief)
    task_id = _brief_task(brief)
    return build_result(task_id, brief), brief


def _parse_output(output: str) -> tuple[tuple[str, dict[str, str], list[str]], list[str]]:
    if not output.strip():
        return ("", {}, []), ["FIX: the output is empty; print the whole card again."]
    try:
        card = json.loads(output)
    except json.JSONDecodeError:
        return ("", {}, []), ["FIX: the output must be one JSON object."]
    if not isinstance(card, dict):
        return ("", {}, []), ["FIX: the output must be one JSON object."]
    if set(card) != CARD_KEYS:
        return ("", {}, []), ["FIX: use exactly two keys: task_id and lines."]
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return ("", {}, []), ["FIX: task_id must be one of the twenty listed task IDs."]
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        return ("", {}, []), ["FIX: lines must be an array of strings."]
    if not 2 <= len(lines) <= 16:
        return ("", {}, []), ["FIX: lines must hold between 2 and 16 rows."]
    rows: dict[str, str] = {}
    for line in lines:
        match = LABEL_RE.match(line.strip())
        if match is None:
            return ("", {}, []), ["FIX: every output row must be written Label: value."]
        label = _norm(match.group(1))
        if label in rows:
            return ("", {}, []), ["FIX: every output row label must appear once."]
        rows[label] = match.group(2).strip()
    for label in ("entity", "date", "proof"):
        if label not in rows:
            return ("", {}, []), ["FIX: the Entity, Date and Proof rows are required."]
    return (task_id, rows, lines), []


def _labels(lines: list[str]) -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in lines:
        match = LABEL_RE.match(line.strip())
        if match is not None:
            rows[_norm(match.group(1))] = match.group(2).strip()
    return rows


def _record_ids(brief: Brief, task_id: str) -> list[str]:
    return [row[0] for row in parse_rows(brief, task_id)]


def _token_in(token: str, text: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(token) + r"(?![A-Za-z0-9])", text) is not None


def check_runtime(input_text: str, output: str) -> list[str]:
    try:
        expected, brief = derive(input_text)
    except CardError as exc:
        return [str(exc)]
    parsed, fixes = _parse_output(output)
    if fixes:
        return fixes
    task_id, rows, lines = parsed
    if task_id != expected["task_id"]:
        return ["FIX: the task_id does not match the brief."]
    want = _labels(expected["lines"])
    if rows.get("entity") != want["entity"]:
        return ["FIX: the Entity row must copy the brief name exactly."]
    if rows.get("date") != want["date"]:
        return ["FIX: the Date row must copy the brief date exactly."]
    for record in _record_ids(brief, expected["task_id"]):
        if not _token_in(record, "\n".join(lines)):
            return ["FIX: every brief record ID must appear in the answer rows."]
    if lines != expected["lines"]:
        return ["FIX: the result rows do not match the brief's recomputed rule."]
    return []


def _v(rows: dict[str, str], key: str) -> str:
    return rows[_norm(key)]


def _num(rows: dict[str, str], key: str) -> Decimal:
    return Decimal(_v(rows, key))


def _count(rows: dict[str, str], key: str) -> int:
    return int(_v(rows, key))


def _grade_wa() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        low = Decimal(_whole(params.get("min", "")))
        high = Decimal(_whole(params.get("max", "")))
        if _num(rows, "mid") != _q((low + high) / 2):
            return ["FAIL: the midpoint does not follow the posted range."]
        if _num(rows, "spread") != high - low:
            return ["FAIL: the spread does not follow the posted range."]
        passing = sum(1 for row in data if _v(rows, row[0]) == "pass")
        if _count(rows, "passing") != passing:
            return ["FAIL: the passing count does not follow the row verdicts."]
        if _v(rows, "verdict") != ("PASS" if passing == len(data) else "FIX"):
            return ["FAIL: the verdict does not follow the passing count."]
        return []
    return grade


def _grade_civic() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        short = Decimal(0)
        for row in data:
            value = _v(rows, row[0])
            granted = Decimal(value.split("g=")[1].split(" ")[0])
            paid_hours = Decimal(value.split("p=")[1].split(" ")[0])
            short_hours = Decimal(value.split("s=")[1].split(" ")[0])
            if paid_hours > granted or granted + short_hours != Decimal(row[3]):
                return ["FAIL: a claim's granted, paid and short hours do not tie out."]
            short += short_hours
        if _num(rows, "short") != short:
            return ["FAIL: the shortfall total does not follow the claim rows."]
        if _v(rows, "verdict") != ("PASS" if short == 0 else "FIX"):
            return ["FAIL: the verdict does not follow the shortfall."]
        return []
    return grade


def _grade_safe() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        total = Decimal(0)
        holds = 0
        for row in data:
            value = _v(rows, row[0])
            granted = Decimal(value.split("g=")[1].split(" ")[0])
            hold = value.split("h=")[1] == "yes"
            total += granted
            holds += 1 if hold else 0
        if _num(rows, "granted") != total:
            return ["FAIL: the granted total does not follow the request rows."]
        if _count(rows, "holds") != holds:
            return ["FAIL: the hold count does not follow the request rows."]
        return []
    return grade


def _grade_donor() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        total = Decimal(0)
        hits = 0
        for row in data:
            value = _v(rows, row[0])
            total += Decimal(value.split("p=")[1].split(" ")[0])
            hits += 1 if value.split("v=")[1] == "yes" else 0
        if _num(rows, "paid") != total:
            return ["FAIL: the paid-day total does not follow the donor rows."]
        if _count(rows, "ptohits") != hits:
            return ["FAIL: the PTO hit count does not follow the donor rows."]
        return []
    return grade


def _grade_school() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        total = Decimal(0)
        holds = 0
        for row in data:
            value = _v(rows, row[0])
            total += Decimal(value.split("g=")[1].split(" ")[0])
            holds += 1 if value.split("n=")[1] == "late" else 0
        if _num(rows, "granted") != total:
            return ["FAIL: the granted total does not follow the visit rows."]
        if _count(rows, "holds") != holds:
            return ["FAIL: the hold count does not follow the visit rows."]
        return []
    return grade


def _grade_small() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        covered = sum(1 for row in data if _v(rows, row[0]).split(" ")[0] == "mini=yes")
        eligible = sum(1 for row in data if _v(rows, row[0]).split(" ")[1] == "elig=yes")
        if _count(rows, "covered") != covered:
            return ["FAIL: the covered count does not follow the site rows."]
        if _count(rows, "eligible") != eligible:
            return ["FAIL: the eligible count does not follow the site rows."]
        return []
    return grade


def _grade_userra() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        total = sum(Decimal(_v(rows, row[0]).split("d=")[1].split(" ")[0]) for row in data)
        zero = sum(1 for row in data if Decimal(_v(rows, row[0]).split("d=")[1].split(" ")[0]) == 0)
        if _num(rows, "diff") != total:
            return ["FAIL: the differential total does not follow the stub rows."]
        if _count(rows, "zero") != zero:
            return ["FAIL: the zero count does not follow the stub rows."]
        return []
    return grade


def _grade_responder() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        protected = sum(1 for row in data if _v(rows, row[0]).split("p=")[1].split(" ")[0] == "yes")
        total = sum(int(_v(rows, row[0]).split("pts=")[1].split(" ")[0]) for row in data)
        if _count(rows, "protected") != protected:
            return ["FAIL: the protected count does not follow the dispatch rows."]
        if _count(rows, "points") != total:
            return ["FAIL: the points total does not follow the dispatch rows."]
        return []
    return grade


def _grade_loa() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        excess = max(0, _whole(params.get("days", "")) - _whole(params.get("thr", "")))
        if _count(rows, "excess") != excess:
            return ["FAIL: the excess days do not follow the LOA and threshold."]
        shares = sum(int(row[2]) for row in data)
        if _count(rows, "shares") != shares:
            return ["FAIL: the share total does not follow the grant rows."]
        for row in data:
            shifted = _date(row[1]) + dt.timedelta(days=excess)
            if not _v(rows, row[0]).startswith(shifted.isoformat() + " "):
                return ["FAIL: a vest date does not carry the excess day shift."]
        return []
    return grade


def _grade_rtw() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        due = 0
        holds = 0
        for row in data:
            window = _business_days_after(as_of, _date(row[1]))
            is_due = window <= _whole(params.get("lead", ""))
            due += 1 if is_due else 0
            holds += 1 if (is_due and row[2] == "0") else 0
            value = _v(rows, row[0])
            if int(value.split("d=")[1].split(" ")[0]) != window:
                return ["FAIL: a return window does not follow the business days."]
        if _count(rows, "due") != due:
            return ["FAIL: the due count does not follow the return windows."]
        if _count(rows, "holds") != holds:
            return ["FAIL: the hold count does not follow the release flags."]
        return []
    return grade


def _grade_panel() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        hiring = sum(1 for row in data if row[1].lower() == "hire")
        cross = sum(1 for row in data if row[1].lower() == "cross")
        focus: dict[str, int] = {}
        for row in data:
            focus[row[2]] = focus.get(row[2], 0) + 1
        dupes = sum(value - 1 for value in focus.values())
        if _count(rows, "hiring") != hiring or _count(rows, "cross") != cross:
            return ["FAIL: the department counts do not follow the panel rows."]
        if _count(rows, "dupes") != dupes:
            return ["FAIL: the duplicate count does not follow the focus areas."]
        ok = hiring >= _whole(params.get("hiring", "")) and cross >= _whole(params.get("cross", ""))
        ok = ok and dupes == 0 and len(focus) >= _whole(params.get("focus", ""))
        if _v(rows, "verdict") != ("PASS" if ok else "FIX"):
            return ["FAIL: the verdict does not follow the panel balance."]
        return []
    return grade


def _grade_latency() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        warn = _dec(params.get("warn", ""))
        esc = _dec(params.get("esc", ""))
        warned = 0
        escalated = 0
        for row in data:
            hours = _biz_hours(_stamp(row[1], as_of.year), _stamp(row[2], as_of.year))
            if hours >= esc:
                escalated += 1
            elif hours >= warn:
                warned += 1
            if Decimal(_v(rows, row[0]).split(" ")[0]) != _q(hours, 1):
                return ["FAIL: an elapsed business-hour value does not tie out."]
        if _count(rows, "warn") != warned or _count(rows, "esc") != escalated:
            return ["FAIL: the latency buckets do not follow the submission times."]
        return []
    return grade


def _grade_bank() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        used_stage: set[int] = set()
        covered: set[str] = set()
        for row in data:
            stage = int(row[2])
            use = stage not in used_stage and row[1] not in covered
            if use:
                used_stage.add(stage)
                covered.add(row[1])
            if _v(rows, row[0]) != ("use" if use else "skip"):
                return ["FAIL: a question assignment does not follow the coverage rule."]
        if _count(rows, "covered") != len(covered) or _count(rows, "stages") != len(used_stage):
            return ["FAIL: the coverage and stage totals do not tie out."]
        return []
    return grade


def _grade_purge() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        overdue = 0
        for row in data:
            days = _whole(params.get(row[1].lower(), ""))
            due = as_of if row[3] == "0" else _date(row[2]) + dt.timedelta(days=days)
            late = due <= as_of
            overdue += 1 if late else 0
            if not _v(rows, row[0]).startswith(due.isoformat() + " "):
                return ["FAIL: a purge date does not follow the retention rule."]
        if _count(rows, "overdue") != overdue:
            return ["FAIL: the overdue count does not follow the purge dates."]
        return []
    return grade


def _grade_refbook() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        if _count(rows, "calls") != len(data):
            return ["FAIL: the call count does not follow the reference rows."]
        parsed = sorted((int(row[3]), row[0], int(row[1]), int(row[2])) for row in data)
        start = _whole(params.get("start", ""))
        for index, (_, ref, tz, offset) in enumerate(parsed):
            minute = start * 60 + 15 * index
            local = dt.datetime.combine(_nth_business(as_of, offset), dt.time(minute // 60, minute % 60))
            utc = local - dt.timedelta(hours=tz)
            if _v(rows, ref) != utc.strftime("%Y-%m-%d %H:%M"):
                return ["FAIL: a booked call time does not follow the time zone rule."]
        weekend = sum(1 for _, _, _, offset in parsed if _nth_business(as_of, offset).weekday() >= 5)
        if _count(rows, "weekend") != weekend:
            return ["FAIL: the weekend count does not follow the booked days."]
        return []
    return grade


def _grade_reswap() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        cancel = params.get("cancel", "")
        alt = params.get("alt", "")
        assigned = []
        swapped = 0
        for row in data:
            placed = alt if row[1] == cancel else row[1]
            if placed != row[1]:
                swapped += 1
            assigned.append(placed)
            if _v(rows, row[0]) != placed:
                return ["FAIL: a loop slot does not carry the replacement assignment."]
        if _count(rows, "swapped") != swapped:
            return ["FAIL: the swap count does not follow the loop rows."]
        if _count(rows, "double") != len(assigned) - len(set(assigned)):
            return ["FAIL: the double-book count does not follow the assignments."]
        return []
    return grade


def _grade_debrief() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        done = sum(1 for row in data if row[1] == "done")
        missing = sum(1 for row in data if row[1] == "done" and row[2] == "0")
        if _count(rows, "done") != done or _count(rows, "missing") != missing:
            return ["FAIL: the done and missing counts do not follow the slot rows."]
        if _v(rows, "verdict") != ("HOLD" if missing else "PASS"):
            return ["FAIL: the verdict does not follow the missing scorecards."]
        return []
    return grade


def _grade_shadow() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        leads = [row[0] for row in data if row[1].lower() == "lead" and row[2] == "1"]
        trainees = [row[0] for row in data if row[1].lower() == "trainee"]
        pairs = sum(1 for trainee in trainees if _v(rows, trainee).startswith("pair=") and _v(rows, trainee) != "pair=none")
        if _count(rows, "pairs") != pairs or _count(rows, "unpaired") != len(trainees) - pairs:
            return ["FAIL: the pair counts do not follow the roster."]
        cap = _whole(params.get("cap", ""))
        lead_rows = [(row[0], int(row[3])) for row in data if row[1].lower() == "lead" and row[2] == "1"]
        loads = {lead: load for lead, load in lead_rows}
        for trainee in trainees:
            for lead, _ in lead_rows:
                if lead != trainee and loads.get(lead, cap) < cap:
                    loads[lead] = loads.get(lead, 0) + 1
                    break
        for lead, _ in lead_rows:
            if _v(rows, lead) != "lead=" + str(loads.get(lead, 0)):
                return ["FAIL: a lead row does not carry the final shadow load."]
        ok = len(leads) >= _whole(params.get("calib", ""))
        ok = ok and len(trainees) == pairs and all(load <= cap for load in loads.values())
        if _v(rows, "verdict") != ("PASS" if ok else "FIX"):
            return ["FAIL: the verdict does not follow the lead capacity."]
        for trainee in trainees:
            value = _v(rows, trainee)
            if value.startswith("pair=") and value != "pair=none" and value.split("=", 1)[1] == trainee:
                return ["FAIL: no trainee may shadow itself."]
        return []
    return grade


def _grade_superday() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        slots = _whole(params.get("slots", ""))
        rooms = _whole(params.get("rooms", ""))
        collisions = 0
        missing = 0
        for slot in range(1, slots + 1):
            seen: dict[int, int] = {}
            for row in data:
                seen[int(row[slot])] = seen.get(int(row[slot]), 0) + 1
            collisions += sum(value - 1 for value in seen.values())
            missing += rooms - len(seen)
            for room in range(1, rooms + 1):
                if _v(rows, "S" + str(slot) + "R" + str(room)) == "EMPTY" and room in seen:
                    return ["FAIL: a filled room is marked empty."]
        for row in data:
            if sorted(int(cell) for cell in row[1:]) != list(range(1, _whole(params.get("panels", "")) + 1)):
                missing += 1
        if _count(rows, "collisions") != collisions or _count(rows, "missing") != missing:
            return ["FAIL: the grid counts do not follow the panel orders."]
        return []
    return grade


def _grade_blind() -> Any:
    def grade(rows: dict[str, str], params: dict[str, str], data: list[list[str]], as_of: dt.date) -> list[str]:
        leaks = sum(1 for row in data if "-" in row[1] or row[2].strip().lower() in FREE_MAIL)
        if _count(rows, "leaks") != leaks:
            return ["FAIL: the leak count does not follow the zip slug flags."]
        if _count(rows, "assigned") != _whole(params.get("per", "")) * len(data):
            return ["FAIL: the assignment total does not follow the grader count."]
        if _whole(params.get("per", "")) != 2:
            return ["FAIL: every submission needs exactly two graders."]
        for index, row in enumerate(data, start=1):
            value = _v(rows, row[0])
            if "SUB-" + str(index).zfill(2) not in value:
                return ["FAIL: a blinded submission ID does not follow the row order."]
            graders = value.split(" ")[1].split(",")
            if len(graders) != 2 or graders[0] == graders[1]:
                return ["FAIL: every blinded submission needs two distinct graders."]
        return []
    return grade


GRADERS: dict[str, Any] = {
    TASK_IDS[0]: _grade_wa(),
    TASK_IDS[1]: _grade_civic(),
    TASK_IDS[2]: _grade_safe(),
    TASK_IDS[3]: _grade_donor(),
    TASK_IDS[4]: _grade_school(),
    TASK_IDS[5]: _grade_small(),
    TASK_IDS[6]: _grade_userra(),
    TASK_IDS[7]: _grade_responder(),
    TASK_IDS[8]: _grade_loa(),
    TASK_IDS[9]: _grade_rtw(),
    TASK_IDS[10]: _grade_panel(),
    TASK_IDS[11]: _grade_latency(),
    TASK_IDS[12]: _grade_bank(),
    TASK_IDS[13]: _grade_purge(),
    TASK_IDS[14]: _grade_refbook(),
    TASK_IDS[15]: _grade_reswap(),
    TASK_IDS[16]: _grade_debrief(),
    TASK_IDS[17]: _grade_shadow(),
    TASK_IDS[18]: _grade_superday(),
    TASK_IDS[19]: _grade_blind(),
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
    if card.get("task_id") != expected.get("task_id") or card.get("lines") != expected.get("lines"):
        return ["FAIL: the output does not match the expected card."]
    try:
        derived, brief = derive(text)
    except CardError as exc:
        return [str(exc)]
    if derived != expected:
        return ["FAIL: the expected card does not tie out to the brief."]
    task_id = derived["task_id"]
    rows = _labels(expected["lines"])
    params = parse_params(brief, task_id)
    data = parse_rows(brief, task_id)
    return GRADERS[task_id](rows, params, data, _identity(brief)[1])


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
    except CardError as exc:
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
