#!/usr/bin/env python3
"""Deterministic two-layer checker for the hr-timecard-24h-sleep-exclusion skill.

Runtime reads only the 4-line brief and the rendered card, recomputes every
result line and the proof digest, and compares case-sensitively with static
rule-only FIX lines. Grade runs runtime, compares the hidden expected card,
then applies one dedicated domain grader per task.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS: tuple[str, ...] = (
    "hr-timecard-24h-sleep-exclusion",
    "hr-timecard-auto-meal-override",
    "hr-timecard-biometric-bipa-gate",
    "hr-timecard-ca-day-of-rest-7th",
    "hr-timecard-ca-meal-penalty",
    "hr-timecard-ca-reporting-time",
    "hr-timecard-ca-rest-recovery",
    "hr-timecard-ca-split-shift",
    "hr-timecard-chicago-fair-work",
    "hr-timecard-co-compson-breaks",
    "hr-timecard-donning-doffing-gap",
    "hr-timecard-eu-48h-17wk-avg",
    "hr-timecard-eu-daily-weekly-rest",
    "hr-timecard-il-odrita-rest-day",
    "hr-timecard-ma-sunday-blue-law",
    "hr-timecard-midday-travel-pay",
    "hr-timecard-missed-punch-sla",
    "hr-timecard-nv-8h-daily-meal",
    "hr-timecard-ny-callin-pay-floor",
    "hr-timecard-ny-sec162-meals",
)

CUE: dict[str, str] = {
    "hr-timecard-24h-sleep-exclusion": "sleep time exclusion",
    "hr-timecard-auto-meal-override": "meal override audit",
    "hr-timecard-biometric-bipa-gate": "biometric consent gate",
    "hr-timecard-ca-day-of-rest-7th": "seventh day rest",
    "hr-timecard-ca-meal-penalty": "meal premium penalty",
    "hr-timecard-ca-reporting-time": "reporting time floor",
    "hr-timecard-ca-rest-recovery": "rest recovery premium",
    "hr-timecard-ca-split-shift": "split shift premium",
    "hr-timecard-chicago-fair-work": "chicago schedule premiums",
    "hr-timecard-co-compson-breaks": "comps meal rest",
    "hr-timecard-donning-doffing-gap": "donning doffing gap",
    "hr-timecard-eu-48h-17wk-avg": "eu 48 hour average",
    "hr-timecard-eu-daily-weekly-rest": "eu rest gap proof",
    "hr-timecard-il-odrita-rest-day": "odrisa rest day",
    "hr-timecard-ma-sunday-blue-law": "sunday blue law",
    "hr-timecard-midday-travel-pay": "midday travel pay",
    "hr-timecard-missed-punch-sla": "missed punch queue",
    "hr-timecard-nv-8h-daily-meal": "nevada meal rest",
    "hr-timecard-ny-callin-pay-floor": "call in pay floor",
    "hr-timecard-ny-sec162-meals": "ny meal window",
}

PARAM_LABEL: dict[str, str] = {
    "hr-timecard-24h-sleep-exclusion": "Sleepcfg",
    "hr-timecard-auto-meal-override": "Mealrule",
    "hr-timecard-biometric-bipa-gate": "Consent",
    "hr-timecard-ca-day-of-rest-7th": "Restrule",
    "hr-timecard-ca-meal-penalty": "Mealpay",
    "hr-timecard-ca-reporting-time": "Report",
    "hr-timecard-ca-rest-recovery": "Restpay",
    "hr-timecard-ca-split-shift": "Splitpay",
    "hr-timecard-chicago-fair-work": "Fwwrule",
    "hr-timecard-co-compson-breaks": "Compsrule",
    "hr-timecard-donning-doffing-gap": "Gaprule",
    "hr-timecard-eu-48h-17wk-avg": "Eucap",
    "hr-timecard-eu-daily-weekly-rest": "Restgap",
    "hr-timecard-il-odrita-rest-day": "Odr",
    "hr-timecard-ma-sunday-blue-law": "Bluelaw",
    "hr-timecard-midday-travel-pay": "Travel",
    "hr-timecard-missed-punch-sla": "Punchsla",
    "hr-timecard-nv-8h-daily-meal": "Nvrule",
    "hr-timecard-ny-callin-pay-floor": "Callin",
    "hr-timecard-ny-sec162-meals": "Ny162",
}

RECORD_LABEL: dict[str, str] = {
    "hr-timecard-24h-sleep-exclusion": "Shifts",
    "hr-timecard-auto-meal-override": "Badge",
    "hr-timecard-biometric-bipa-gate": "Roster",
    "hr-timecard-ca-day-of-rest-7th": "Patterns",
    "hr-timecard-ca-meal-penalty": "Punches",
    "hr-timecard-ca-reporting-time": "Shortshifts",
    "hr-timecard-ca-rest-recovery": "Shiftrests",
    "hr-timecard-ca-split-shift": "Gaps",
    "hr-timecard-chicago-fair-work": "Changes",
    "hr-timecard-co-compson-breaks": "Compshifts",
    "hr-timecard-donning-doffing-gap": "Gateclock",
    "hr-timecard-eu-48h-17wk-avg": "Workers",
    "hr-timecard-eu-daily-weekly-rest": "Restrows",
    "hr-timecard-il-odrita-rest-day": "Weekly",
    "hr-timecard-ma-sunday-blue-law": "Sundays",
    "hr-timecard-midday-travel-pay": "Legs",
    "hr-timecard-missed-punch-sla": "Punchrows",
    "hr-timecard-nv-8h-daily-meal": "Nvshifts",
    "hr-timecard-ny-callin-pay-floor": "Callins",
    "hr-timecard-ny-sec162-meals": "Meals",
}

PARAM_KEYS: dict[str, tuple[str, str]] = {
    "hr-timecard-24h-sleep-exclusion": ("rate", "agree"),
    "hr-timecard-auto-meal-override": ("rate", "deduct"),
    "hr-timecard-biometric-bipa-gate": ("months", "cure"),
    "hr-timecard-ca-day-of-rest-7th": ("cap", "span"),
    "hr-timecard-ca-meal-penalty": ("rate", "waive"),
    "hr-timecard-ca-reporting-time": ("rate", "cap"),
    "hr-timecard-ca-rest-recovery": ("rate", "heat"),
    "hr-timecard-ca-split-shift": ("min", "rate"),
    "hr-timecard-chicago-fair-work": ("rate", "notice"),
    "hr-timecard-co-compson-breaks": ("rate", "mealat"),
    "hr-timecard-donning-doffing-gap": ("rate", "tol"),
    "hr-timecard-eu-48h-17wk-avg": ("cap", "excl"),
    "hr-timecard-eu-daily-weekly-rest": ("daily", "weekly"),
    "hr-timecard-il-odrita-rest-day": ("rest", "meal"),
    "hr-timecard-ma-sunday-blue-law": ("state", "rate"),
    "hr-timecard-midday-travel-pay": ("rate", "mini"),
    "hr-timecard-missed-punch-sla": ("zombie", "allow"),
    "hr-timecard-nv-8h-daily-meal": ("meal", "block"),
    "hr-timecard-ny-callin-pay-floor": ("order", "rate"),
    "hr-timecard-ny-sec162-meals": ("industry", "req"),
}

ROW_FIELDS: dict[str, tuple[str, ...]] = {
    "hr-timecard-24h-sleep-exclusion": ("start", "interrupted"),
    "hr-timecard-auto-meal-override": ("activity", "signed"),
    "hr-timecard-biometric-bipa-gate": ("release", "enrolled"),
    "hr-timecard-ca-day-of-rest-7th": ("pattern", "hours", "exempt"),
    "hr-timecard-ca-meal-penalty": ("worked", "meal1", "len1", "meal2"),
    "hr-timecard-ca-reporting-time": ("sched", "worked", "voluntary"),
    "hr-timecard-ca-rest-recovery": ("worked", "rests", "heatidx"),
    "hr-timecard-ca-split-shift": ("gap", "hours"),
    "hr-timecard-chicago-fair-work": ("notice", "shift", "rest", "cancel"),
    "hr-timecard-co-compson-breaks": ("worked", "meal", "rests"),
    "hr-timecard-donning-doffing-gap": ("gatein", "clockin", "clockout", "gateout"),
    "hr-timecard-eu-48h-17wk-avg": ("hours", "weeks", "optout"),
    "hr-timecard-eu-daily-weekly-rest": ("daily", "weekly"),
    "hr-timecard-il-odrita-rest-day": ("rest", "worked", "meal"),
    "hr-timecard-ma-sunday-blue-law": ("sunday", "holiday", "coded"),
    "hr-timecard-midday-travel-pay": ("minutes", "kind"),
    "hr-timecard-missed-punch-sla": ("clockin", "clockout", "code"),
    "hr-timecard-nv-8h-daily-meal": ("worked", "meal", "rests"),
    "hr-timecard-ny-callin-pay-floor": ("sched", "worked"),
    "hr-timecard-ny-sec162-meals": ("start", "minutes"),
}

SIGNATURE: dict[frozenset[str], str] = {frozenset(keys): tid for tid, keys in PARAM_KEYS.items()}

CUE_NORM: dict[str, str] = {re.sub(r"[^a-z0-9]+", "_", cue.lower()).strip("_"): tid for tid, cue in CUE.items()}

LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/]*?)\s*[:=]\s*(.*)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_ANY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
BULLET_RE = re.compile(r"^(?:[-*]|\d+[.)])\s+")
PAIR_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(\S+)$")
HEX_RE = re.compile(r"^[0-9a-f]{16}$")

TASK_LABELS = {"task", "task_id", "taskid", "cue"}
ENTITY_LABELS = {"entity", "name", "org", "organization", "employer"}
DATE_LABELS = {"date", "as_of", "asof", "release_date", "effective", "effective_date"}


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


# --- parsing helpers ---


def _money(value: str, label: str) -> Decimal:
    text = value.strip().replace("$", "").replace(",", "")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        _fail(f"FIX: {label} must be a money amount.")
    if amount < 0 or amount > Decimal("100000"):
        _fail(f"FIX: {label} must be a non-negative money amount.")
    return amount


def _rate_cents(value: str, label: str) -> int:
    return int((_money(value, label) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _dec(value: str, label: str, low: str = "0", high: str = "100000") -> Decimal:
    text = value.strip()
    try:
        number = Decimal(text)
    except InvalidOperation:
        _fail(f"FIX: {label} must be a number.")
    if number < Decimal(low) or number > Decimal(high):
        _fail(f"FIX: {label} is outside its allowed range.")
    return number


def _int(value: str, label: str, low: int = 0, high: int = 1000000) -> int:
    text = value.strip()
    if not re.fullmatch(r"-?\d+", text):
        _fail(f"FIX: {label} must be a whole number.")
    number = int(text, 10)
    if number < low or number > high:
        _fail(f"FIX: {label} is outside its allowed range.")
    return number


def _clock(value: str, label: str) -> int:
    match = TIME_RE.match(value.strip())
    if match is None:
        _fail(f"FIX: {label} must be a clock time written HH:MM.")
    return int(match.group(1)) * 60 + int(match.group(2))


def _date(value: str, label: str) -> dt.date:
    text = value.strip()
    if DATE_RE.match(text) is None:
        _fail(f"FIX: {label} must be a real date written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        _fail(f"FIX: {label} must be a real date written YYYY-MM-DD.")


def _flag(value: str, label: str) -> int:
    text = value.strip().upper()
    if text in {"1", "Y", "YES", "T", "TRUE"}:
        return 1
    if text in {"0", "N", "NO", "F", "FALSE"}:
        return 0
    _fail(f"FIX: {label} must be 0 or 1.")


def _token(value: str, label: str, allowed: tuple[str, ...]) -> str:
    text = value.strip().upper()
    if text not in allowed:
        _fail(f"FIX: {label} must be one of the listed codes.")
    return text


def _cents(hourly_cents: int, minutes: int) -> int:
    return int((Decimal(hourly_cents) * minutes / 60).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _money_str(cents: int) -> str:
    return str(int(cents))


def _hours_str(hours: Decimal) -> str:
    return str(hours.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _month_len(year: int, month: int) -> int:
    first = dt.date(year, month, 1)
    nxt = dt.date(year + 1, 1, 1) if month == 12 else dt.date(year, month + 1, 1)
    return (nxt - first).days


def _add_months(day: dt.date, months: int) -> dt.date:
    year = day.year + (day.month - 1 + months) // 12
    month = (day.month - 1 + months) % 12 + 1
    return dt.date(year, month, min(day.day, _month_len(year, month)))


# --- brief parsing ---


def _split_entity(rest: str) -> tuple[str | None, dt.date | None]:
    parts = [part.strip() for part in rest.split("|")]
    name = parts[0].strip()
    stamp: dt.date | None = None
    for part in parts[1:]:
        if not part:
            continue
        inner = LABEL_RE.match(part)
        if inner is not None and _norm(inner.group(1)) in DATE_LABELS:
            stamp = _date(inner.group(2), "the Entity date")
        elif inner is not None and _norm(inner.group(1)) in ENTITY_LABELS:
            name = inner.group(2).strip() or name
        elif DATE_RE.match(part):
            stamp = _date(part, "the Entity date")
        else:
            _fail("FIX: the Entity line must carry one name and one date.")
    return (name or None), stamp


def _clean_lines(lines: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("FIX: every line must be a string.")
        text = raw.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
        if "<" in text or ">" in text:
            _fail("FIX: copy real brief lines, never angle-bracket placeholders.")
        text = BULLET_RE.sub("", text.strip()).strip()
        if not text:
            continue
        if text.endswith(":") and LABEL_RE.match(text) is None:
            continue
        if text.endswith(":") and LABEL_RE.match(text) is not None:
            head, _, tail = text.partition(":")
            if not tail.strip():
                continue
        if cleaned and LABEL_RE.match(text) is None:
            previous = cleaned[-1]
            if PAIR_RE.match(text) is not None or previous.endswith(";") or previous.endswith(","):
                cleaned[-1] = previous + " " + text
                continue
        cleaned.append(text)
    return cleaned


def _parse_brief(lines: list[str]) -> dict[str, object]:
    task_token = ""
    entity: str | None = None
    stamp: dt.date | None = None
    data: list[tuple[str, str]] = []
    for line in _clean_lines(lines):
        match = LABEL_RE.match(line)
        if match is None:
            if "|" in line and DATE_ANY_RE.search(line):
                name, found = _split_entity(line)
                entity = entity or name
                stamp = stamp or found
                continue
            if _norm(line) in CUE_NORM or line.strip() in TASK_IDS:
                task_token = line.strip()
            continue
        label = _norm(match.group(1))
        rest = match.group(2).strip()
        if label in TASK_LABELS:
            task_token = rest
            continue
        if label in ENTITY_LABELS:
            name, found = _split_entity(rest) if rest else (None, None)
            entity = entity or name
            stamp = stamp or found
            continue
        if label in DATE_LABELS:
            stamp = stamp or _date(rest, "the Entity date")
            continue
        data.append((label, rest))
    if entity is None or stamp is None:
        _fail("FIX: the card must copy one entity and one date.")
    if not data:
        _fail("FIX: the card must copy the parameter line and the record rows.")
    return {"task_token": task_token, "entity": entity, "date": stamp, "data": data}


def _pairs(segment: str) -> dict[str, str] | None:
    tokens = [tok for tok in re.split(r"[;,\s]+", segment.strip()) if tok]
    out: dict[str, str] = {}
    for token in tokens:
        match = PAIR_RE.match(token)
        if match is None:
            return None
        out[match.group(1).lower()] = match.group(2)
    return out


def _rows(segment: str) -> list[dict[str, object]] | None:
    rows: list[dict[str, object]] = []
    for part in segment.split(";"):
        part = part.strip()
        if not part:
            continue
        fields = [piece.strip() for piece in part.split("|")]
        if len(fields) < 2 or not fields[0]:
            return None
        rows.append({"id": fields[0], "fields": fields[1:]})
    return rows or None


def _resolve(parsed: dict[str, object]) -> tuple[str, dict[str, str], list[dict[str, object]]]:
    data = parsed["data"]
    assert isinstance(data, list)
    key_sets: list[set[str]] = []
    params: dict[str, str] = {}
    rows: list[dict[str, object]] = []
    shape = -1
    mismatched_shape = False
    for label, rest in data:
        pairs = _pairs(rest)
        if pairs is not None and pairs:
            key_sets.append(set(pairs))
            params.update(pairs)
            continue
        found = _rows(rest)
        if found is None:
            _fail("FIX: each data line must carry key=value fields or pipe rows.")
        width = len(found[0]["fields"])
        if any(len(row["fields"]) != width for row in found):
            mismatched_shape = True
        shape = width
        rows.extend(found)
    if mismatched_shape or len(rows) != 3:
        _fail("FIX: the record line must carry three rows of equal width.")
    if len(key_sets) != 1:
        _fail("FIX: the parameter line must carry one key=value group.")
    match_tid = SIGNATURE.get(frozenset(params))
    token = str(parsed["task_token"]).strip()
    wanted = token if token in TASK_IDS else CUE_NORM.get(_norm(token), "")
    if match_tid is None or len(ROW_FIELDS[match_tid]) != shape:
        if wanted:
            _fail("FIX: the copied line keys do not match the task_id fields.")
        _fail("FIX: the copied line keys must match one task signature exactly.")
    if wanted and wanted != match_tid:
        _fail(f"FIX: set task_id to {match_tid}")
    keys = PARAM_KEYS[match_tid]
    if set(params) != set(keys):
        _fail("FIX: the parameter line must carry every listed key.")
    ordered = {key: params[key] for key in keys}
    return match_tid, ordered, rows


# --- solvers ---


def _solve_sleep_exclusion(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Sleepcfg rate")
    agree = _flag(params["agree"], "the Sleepcfg agree")
    restored = 0
    unpaid = 0
    lawful = 0
    breaches = 0
    for index, row in enumerate(rows, 1):
        _clock(str(row["fields"][0]), f"row {index} start")
        interrupt = _int(str(row["fields"][1]), f"row {index} interrupted minutes", 0, 480)
        qualifies = interrupt <= 180
        if agree == 0:
            restored += 480
            breaches += 1
        elif qualifies:
            restored += interrupt
            unpaid += 480
            lawful += 1
        else:
            restored += 480
            breaches += 1
    return {
        "Restored": str(restored),
        "Unpaid": str(unpaid),
        "Pay": _money_str(_cents(rate, restored)),
        "Lawful": str(lawful),
        "Verdict": "PASS" if breaches == 0 else "FAIL",
    }


def _solve_meal_override(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Mealrule rate")
    deduct = _int(params["deduct"], "the Mealrule deduct", 0, 120)
    exposed = 0
    flags = 0
    for index, row in enumerate(rows, 1):
        activity = _int(str(row["fields"][0]), f"row {index} activity minutes", 0, 1440)
        signed = _flag(str(row["fields"][1]), f"row {index} signed")
        if activity > 0 and signed == 0:
            exposed += deduct
            flags += 1
    return {
        "Exposed": str(exposed),
        "Flags": str(flags),
        "Cost": _money_str(_cents(rate, exposed)),
        "Verdict": "PASS" if flags == 0 else "FAIL",
    }


def _solve_bipa_gate(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    months = _int(params["months"], "the Consent months", 1, 240)
    cure = _int(params["cure"], "the Consent cure", 0, 365)
    as_of = stamp
    unsigned = 0
    lapsed = 0
    valid = 0
    for index, row in enumerate(rows, 1):
        release = _date(str(row["fields"][0]), f"row {index} release")
        enrolled = _date(str(row["fields"][1]), f"row {index} enrolled")
        if release > enrolled + dt.timedelta(days=cure):
            unsigned += 1
        elif _add_months(enrolled, months) < as_of:
            lapsed += 1
        else:
            valid += 1
    return {
        "Unsigned": str(unsigned),
        "Lapsed": str(lapsed),
        "Valid": str(valid),
        "Verdict": "PASS" if unsigned == 0 and lapsed == 0 else "FAIL",
    }


def _solve_rest_seventh(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    cap = _dec(params["cap"], "the Restrule cap")
    span = _int(params["span"], "the Restrule span", 7, 7)
    breach = 0
    exempt = 0
    hours = Decimal("0")
    for index, row in enumerate(rows, 1):
        pattern = str(row["fields"][0]).strip()
        if len(pattern) != span or set(pattern) - {"0", "1"}:
            _fail(f"FIX: row {index} pattern must be {span} digits of 0 or 1.")
        weekly = _dec(str(row["fields"][1]), f"row {index} weekly hours")
        waived = _flag(str(row["fields"][2]), f"row {index} exempt")
        hours += weekly
        seven = pattern == "1" * span
        if seven and weekly > cap:
            if waived:
                exempt += 1
            else:
                breach += 1
    return {
        "Breach": str(breach),
        "Exempt": str(exempt),
        "Hours": _hours_str(hours),
        "Verdict": "PASS" if breach == 0 else "FAIL",
    }


def _solve_meal_penalty(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Mealpay rate")
    waive = _flag(params["waive"], "the Mealpay waive")
    violations = 0
    worked_total = 0
    for index, row in enumerate(rows, 1):
        worked = _int(str(row["fields"][0]), f"row {index} worked minutes", 0, 1440)
        meal1 = _int(str(row["fields"][1]), f"row {index} first meal start", 0, 1440)
        length = _int(str(row["fields"][2]), f"row {index} first meal length", 0, 240)
        meal2 = _int(str(row["fields"][3]), f"row {index} second meal start", 0, 1440)
        worked_total += worked
        if meal1 > 300 or length < 30:
            violations += 1
        if worked > 600:
            if meal2 == 0:
                if not (waive == 1 and worked <= 720):
                    violations += 1
            elif meal2 > 600:
                violations += 1
    return {
        "Violations": str(violations),
        "Penalty": _money_str(violations * rate),
        "Hours": str(worked_total),
        "Verdict": "PASS" if violations == 0 else "FAIL",
    }


def _solve_reporting(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Report rate")
    cap = _int(params["cap"], "the Report cap", 2, 4)
    floor_total = 0
    shifts = 0
    for index, row in enumerate(rows, 1):
        sched = _int(str(row["fields"][0]), f"row {index} scheduled minutes", 0, 1440)
        worked = _int(str(row["fields"][1]), f"row {index} worked minutes", 0, 1440)
        voluntary = _flag(str(row["fields"][2]), f"row {index} voluntary")
        if worked >= sched or voluntary == 1:
            continue
        floor = int((Decimal(sched) / 2).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        floor = max(120, min(floor, cap * 60))
        due = max(0, floor - worked)
        if due > 0:
            floor_total += due
            shifts += 1
    return {
        "Floor": str(floor_total),
        "Due": _money_str(_cents(rate, floor_total)),
        "Shifts": str(shifts),
        "Verdict": "PASS" if shifts == 0 else "FAIL",
    }


def _solve_rest_recovery(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Restpay rate")
    heat = _int(params["heat"], "the Restpay heat", 0, 130)
    required_total = 0
    missed_total = 0
    for index, row in enumerate(rows, 1):
        worked = _int(str(row["fields"][0]), f"row {index} worked minutes", 0, 1440)
        taken = _int(str(row["fields"][1]), f"row {index} rests taken", 0, 12)
        heatidx = _int(str(row["fields"][2]), f"row {index} heat index", 0, 130)
        if worked <= 210:
            base = 0
        elif worked <= 360:
            base = 1
        elif worked <= 600:
            base = 2
        elif worked <= 840:
            base = 3
        else:
            base = 4
        extra = worked // 240 if heatidx >= heat else 0
        required = base + extra
        required_total += required
        missed_total += max(0, required - taken)
    return {
        "Required": str(required_total),
        "Missed": str(missed_total),
        "Premium": _money_str(missed_total * rate),
        "Verdict": "PASS" if missed_total == 0 else "FAIL",
    }


def _solve_split_shift(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    minimum = _rate_cents(params["min"], "the Splitpay min")
    rate = _rate_cents(params["rate"], "the Splitpay rate")
    splits = 0
    premium = 0
    gapmax = 0
    for index, row in enumerate(rows, 1):
        gap = _int(str(row["fields"][0]), f"row {index} gap minutes", 0, 1440)
        hours = _dec(str(row["fields"][1]), f"row {index} hours worked")
        gapmax = max(gapmax, gap)
        if gap <= 60:
            continue
        offset = (Decimal(rate - minimum) * hours).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        extra = max(Decimal("0"), Decimal(minimum) - offset)
        premium += int(extra)
        splits += 1
    return {
        "Splits": str(splits),
        "Premium": _money_str(premium),
        "Gapmax": str(gapmax),
        "Verdict": "PASS" if splits == 0 else "FAIL",
    }


def _solve_chicago_fww(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Fwwrule rate")
    notice = _int(params["notice"], "the Fwwrule notice", 1, 28)
    premiums = 0
    pay = 0
    restfail = 0
    for index, row in enumerate(rows, 1):
        days = _int(str(row["fields"][0]), f"row {index} notice days", 0, 60)
        shift = _dec(str(row["fields"][1]), f"row {index} shift hours")
        rest = _dec(str(row["fields"][2]), f"row {index} rest hours")
        cancelled = _flag(str(row["fields"][3]), f"row {index} cancelled")
        component = 0
        if cancelled == 1:
            component = int((Decimal(rate) * shift / 2).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        elif days < notice:
            component = rate
        if rest < 10:
            component += int((Decimal(rate) * shift / 4).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            restfail += 1
        if component:
            premiums += 1
            pay += component
    return {
        "Premiums": str(premiums),
        "Pay": _money_str(pay),
        "Restfail": str(restfail),
        "Verdict": "PASS" if premiums == 0 else "FAIL",
    }


def _solve_comps(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Compsrule rate")
    mealat = _dec(params["mealat"], "the Compsrule mealat", "1", "12")
    missed_total = 0
    meals = 0
    penalty = 0
    for index, row in enumerate(rows, 1):
        worked = _dec(str(row["fields"][0]), f"row {index} worked hours")
        meal = _int(str(row["fields"][1]), f"row {index} meal minutes", 0, 240)
        rests = _int(str(row["fields"][2]), f"row {index} rests taken", 0, 12)
        worked_min = int((worked * 60).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if worked_min > mealat * 60 and meal < 30:
            meals += 1
            penalty += rate
        required = worked_min // 240
        missed = max(0, required - rests)
        missed_total += missed
        penalty += _cents(rate, missed * 10)
    return {
        "Missed": str(missed_total),
        "Meals": str(meals),
        "Penalty": _money_str(penalty),
        "Verdict": "PASS" if missed_total == 0 and meals == 0 else "FAIL",
    }


def _solve_donning(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Gaprule rate")
    tol = _int(params["tol"], "the Gaprule tol", 0, 60)
    minutes = 0
    shifts = 0
    for index, row in enumerate(rows, 1):
        gatein = _clock(str(row["fields"][0]), f"row {index} gate entry")
        clockin = _clock(str(row["fields"][1]), f"row {index} clock entry")
        clockout = _clock(str(row["fields"][2]), f"row {index} clock exit")
        gateout = _clock(str(row["fields"][3]), f"row {index} gate exit")
        delta = (clockin - gatein) + (gateout - clockout)
        if delta < 0:
            _fail(f"FIX: row {index} clocks must run gate first and gate last.")
        if delta > tol:
            minutes += delta
            shifts += 1
    return {
        "Minutes": str(minutes),
        "Paid": _money_str(_cents(rate, minutes)),
        "Shifts": str(shifts),
        "Verdict": "PASS" if shifts == 0 else "FAIL",
    }


def _solve_eu48(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    cap = _dec(params["cap"], "the Eucap cap", "1", "168")
    excl = _dec(params["excl"], "the Eucap excl")
    breach = 0
    optout = 0
    avgmax = Decimal("0")
    for index, row in enumerate(rows, 1):
        hours = _dec(str(row["fields"][0]), f"row {index} hours")
        weeks = _int(str(row["fields"][1]), f"row {index} weeks", 1, 52)
        opted = _flag(str(row["fields"][2]), f"row {index} optout")
        avg = (max(Decimal("0"), hours - excl) / weeks).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        avgmax = max(avgmax, avg)
        if opted:
            optout += 1
        elif avg > cap:
            breach += 1
    return {
        "Breach": str(breach),
        "Avgmax": str(avgmax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "Optout": str(optout),
        "Verdict": "PASS" if breach == 0 else "FAIL",
    }


def _solve_eu_rest(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    daily = _dec(params["daily"], "the Restgap daily", "1", "24")
    weekly = _dec(params["weekly"], "the Restgap weekly", "1", "72")
    dailyfail = 0
    weeklyfail = 0
    short = 0
    for index, row in enumerate(rows, 1):
        daily_gap = _dec(str(row["fields"][0]), f"row {index} daily rest")
        weekly_gap = _dec(str(row["fields"][1]), f"row {index} weekly rest")
        if daily_gap < daily:
            dailyfail += 1
            short += int(((daily - daily_gap) * 60).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if weekly_gap < weekly:
            weeklyfail += 1
            short += int(((weekly - weekly_gap) * 60).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return {
        "Dailyfail": str(dailyfail),
        "Weeklyfail": str(weeklyfail),
        "Short": str(short),
        "Verdict": "PASS" if dailyfail == 0 and weeklyfail == 0 else "FAIL",
    }


def _solve_odrisa(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rest = _dec(params["rest"], "the Odr rest", "1", "72")
    mealat = _dec(params["meal"], "the Odr meal", "1", "12")
    restfail = 0
    mealfail = 0
    meals = 0
    for index, row in enumerate(rows, 1):
        gap = _dec(str(row["fields"][0]), f"row {index} rest hours")
        worked = _dec(str(row["fields"][1]), f"row {index} worked hours")
        meal = _int(str(row["fields"][2]), f"row {index} meal minutes", 0, 240)
        if gap < rest:
            restfail += 1
        if worked >= mealat:
            required = 1 + int((worked - mealat) / Decimal("4.5"))
            meals += required
            if meal < 20 * required:
                mealfail += 1
    return {
        "Restfail": str(restfail),
        "Mealfail": str(mealfail),
        "Meals": str(meals),
        "Verdict": "PASS" if restfail == 0 and mealfail == 0 else "FAIL",
    }


def _solve_blue_law(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    state = _token(params["state"], "the Bluelaw state", ("RI", "MA"))
    rate = _rate_cents(params["rate"], "the Bluelaw rate")
    premium = 0
    uncoded = 0
    hours = Decimal("0")
    for index, row in enumerate(rows, 1):
        sunday = _dec(str(row["fields"][0]), f"row {index} sunday hours")
        holiday = _dec(str(row["fields"][1]), f"row {index} holiday hours")
        coded = _flag(str(row["fields"][2]), f"row {index} premium coded")
        total = sunday + holiday
        hours += total
        if state == "RI":
            premium += int((Decimal(rate) * total / 2).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            if total > 0 and coded == 0:
                uncoded += 1
        else:
            if total > 0 and coded == 1:
                uncoded += 1
    return {
        "Premium": _money_str(premium),
        "Uncoded": str(uncoded),
        "Hours": _hours_str(hours),
        "Verdict": "PASS" if uncoded == 0 else "FAIL",
    }


def _solve_travel(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    rate = _rate_cents(params["rate"], "the Travel rate")
    mini = _int(params["mini"], "the Travel mini", 0, 240)
    minutes = 0
    legs = 0
    for index, row in enumerate(rows, 1):
        span = _int(str(row["fields"][0]), f"row {index} minutes", 0, 1440)
        kind = _token(str(row["fields"][1]), f"row {index} kind", ("H", "J", "T"))
        if kind in {"J", "T"} and span > mini:
            minutes += span
            legs += 1
    return {
        "Minutes": str(minutes),
        "Paid": _money_str(_cents(rate, minutes)),
        "Legs": str(legs),
        "Verdict": "PASS" if legs == 0 else "FAIL",
    }


def _solve_punch_sla(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    zombie = _dec(params["zombie"], "the Punchsla zombie", "1", "48")
    allow = _flag(params["allow"], "the Punchsla allow")
    unpaired = 0
    zombies = 0
    overrides = 0
    for index, row in enumerate(rows, 1):
        clockin = str(row["fields"][0]).strip()
        clockout = str(row["fields"][1]).strip()
        code = _token(str(row["fields"][2]), f"row {index} override code", ("N", "A", "U"))
        if clockin.lower() in {"x", "-"} or clockout.lower() in {"x", "-"}:
            unpaired += 1
            continue
        span = _clock(clockout, f"row {index} clock exit") - _clock(clockin, f"row {index} clock entry")
        if span < 0:
            span += 1440
        if Decimal(span) > zombie * 60:
            zombies += 1
        if code == "U" and allow == 0:
            overrides += 1
    blocked = unpaired + zombies + overrides
    return {
        "Unpaired": str(unpaired),
        "Zombie": str(zombies),
        "Override": str(overrides),
        "Blocked": str(blocked),
        "Verdict": "PASS" if blocked == 0 else "FAIL",
    }


def _solve_nv_meal(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    meal = _int(params["meal"], "the Nvrule meal", 0, 120)
    block = _int(params["block"], "the Nvrule block", 60, 480)
    mealfail = 0
    missed_total = 0
    required_total = 0
    for index, row in enumerate(rows, 1):
        worked = _int(str(row["fields"][0]), f"row {index} worked minutes", 0, 1440)
        meal_min = _int(str(row["fields"][1]), f"row {index} meal minutes", 0, 240)
        rests = _int(str(row["fields"][2]), f"row {index} rests taken", 0, 12)
        if worked >= 480 and meal_min < meal:
            mealfail += 1
        required = worked // block
        if worked % block > block // 2:
            required += 1
        required_total += required
        missed_total += max(0, required - rests)
    return {
        "Mealfail": str(mealfail),
        "Missed": str(missed_total),
        "Required": str(required_total),
        "Verdict": "PASS" if mealfail == 0 and missed_total == 0 else "FAIL",
    }


def _solve_callin(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    order = _token(params["order"], "the Callin order", ("HOSP", "MISC"))
    rate = _rate_cents(params["rate"], "the Callin rate")
    floor = 3 if order == "HOSP" else 4
    short = Decimal("0")
    shifts = 0
    for index, row in enumerate(rows, 1):
        _dec(str(row["fields"][0]), f"row {index} scheduled hours", "0", "24")
        worked = _dec(str(row["fields"][1]), f"row {index} worked hours", "0", "24")
        gap = Decimal(floor) - worked
        if gap > 0:
            short += gap
            shifts += 1
    return {
        "Short": _hours_str(short),
        "Due": _money_str(int((Decimal(rate) * short).quantize(Decimal("1"), rounding=ROUND_HALF_UP))),
        "Shifts": str(shifts),
        "Verdict": "PASS" if shifts == 0 else "FAIL",
    }


def _solve_ny162(params: dict[str, str], rows: list[dict[str, object]], stamp: dt.date) -> dict[str, str]:
    industry = _token(params["industry"], "the Ny162 industry", ("FACT", "MERC", "NIGHT"))
    need = _int(params["req"], "the Ny162 req", 1, 120)
    windowfail = 0
    shortfail = 0
    required_total = 0
    for index, row in enumerate(rows, 1):
        start = _clock(str(row["fields"][0]), f"row {index} meal start")
        minutes = _int(str(row["fields"][1]), f"row {index} meal minutes", 0, 120)
        required_total += need
        if industry == "FACT":
            inside = 11 * 60 <= start <= 14 * 60
        elif industry == "MERC":
            inside = 11 * 60 <= start <= 19 * 60
        else:
            inside = start >= 13 * 60 or start <= 6 * 60
        if not inside:
            windowfail += 1
        if minutes < need:
            shortfail += 1
    return {
        "Windowfail": str(windowfail),
        "Shortfail": str(shortfail),
        "Required": str(required_total),
        "Verdict": "PASS" if windowfail == 0 and shortfail == 0 else "FAIL",
    }


SOLVERS = {
    "hr-timecard-24h-sleep-exclusion": _solve_sleep_exclusion,
    "hr-timecard-auto-meal-override": _solve_meal_override,
    "hr-timecard-biometric-bipa-gate": _solve_bipa_gate,
    "hr-timecard-ca-day-of-rest-7th": _solve_rest_seventh,
    "hr-timecard-ca-meal-penalty": _solve_meal_penalty,
    "hr-timecard-ca-reporting-time": _solve_reporting,
    "hr-timecard-ca-rest-recovery": _solve_rest_recovery,
    "hr-timecard-ca-split-shift": _solve_split_shift,
    "hr-timecard-chicago-fair-work": _solve_chicago_fww,
    "hr-timecard-co-compson-breaks": _solve_comps,
    "hr-timecard-donning-doffing-gap": _solve_donning,
    "hr-timecard-eu-48h-17wk-avg": _solve_eu48,
    "hr-timecard-eu-daily-weekly-rest": _solve_eu_rest,
    "hr-timecard-il-odrita-rest-day": _solve_odrisa,
    "hr-timecard-ma-sunday-blue-law": _solve_blue_law,
    "hr-timecard-midday-travel-pay": _solve_travel,
    "hr-timecard-missed-punch-sla": _solve_punch_sla,
    "hr-timecard-nv-8h-daily-meal": _solve_nv_meal,
    "hr-timecard-ny-callin-pay-floor": _solve_callin,
    "hr-timecard-ny-sec162-meals": _solve_ny162,
}


# --- result card ---


def proof_digest(task_id: str, entity: str, stamp: dt.date, params: dict[str, str], rows: list[dict[str, object]], values: dict[str, str]) -> str:
    payload = {
        "task_id": task_id,
        "entity": entity,
        "date": stamp.isoformat(),
        "params": {key: params[key] for key in sorted(params)},
        "rows": [[str(row["id"]), *[str(item) for item in row["fields"]]] for row in rows],
        "values": {key: values[key] for key in sorted(values)},
    }
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def build_result(task_id: str, entity: str, stamp: dt.date, params: dict[str, str], rows: list[dict[str, object]], values: dict[str, str]) -> dict[str, object]:
    lines = [f"Entity: {entity}", f"Date: {stamp.isoformat()}"]
    lines.extend(f"{label}: {value}" for label, value in values.items())
    lines.append("Rows: " + ",".join(str(row["id"]) for row in rows))
    lines.append(f"Proof: {proof_digest(task_id, entity, stamp, params, rows, values)}")
    return {"task_id": task_id, "lines": lines}


def _bad_constant(_token: str) -> None:
    raise CardError("FIX: the reply must hold plain JSON numbers.")


def read_card(text: str) -> dict[str, object]:
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else ""
        if raw.rstrip().endswith("```"):
            raw = raw.rstrip()[:-3]
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        _fail("FIX: the reply must be one JSON object with task_id and lines.")
    try:
        card = json.loads(raw[start : end + 1], parse_constant=_bad_constant)
    except (json.JSONDecodeError, ValueError, CardError):
        _fail("FIX: the reply must be one JSON object with task_id and lines.")
    if not isinstance(card, dict):
        _fail("FIX: the reply must be one JSON object with task_id and lines.")
    return card


def render_card(card: dict[str, object]) -> dict[str, object]:
    if not isinstance(card, dict):
        _fail("FIX: the card must be one JSON object.")
    extra = sorted(set(card) - {"task_id", "lines"})
    if extra:
        _fail("FIX: the card must hold only task_id and lines.")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or not task_id.strip():
        _fail("FIX: task_id must be one task id from the cue table.")
    if not isinstance(lines, list) or not (2 <= len(lines) <= 16):
        _fail("FIX: lines must hold the four copied brief lines.")
    for line in lines:
        if not isinstance(line, str) or "\n" in line or "\r" in line or not line.isascii():
            _fail("FIX: every entry of lines must be one plain ASCII line.")
    parsed = _parse_brief([str(line) for line in lines])
    signature, params, rows = _resolve(parsed)
    if task_id not in TASK_IDS:
        _fail("FIX: task_id must be one task id from the cue table.")
    if task_id != signature:
        _fail(f"FIX: set task_id to {signature}")
    entity = str(parsed["entity"])
    stamp = parsed["date"]
    assert isinstance(stamp, dt.date)
    values = SOLVERS[signature](params, rows, stamp)
    return build_result(signature, entity, stamp, params, rows, values)

# === CHECKER LAYER ===


def _load_card(text: str) -> tuple[dict[str, object] | None, str]:
    try:
        card = read_card(text)
    except CardError as exc:
        return None, str(exc)
    return card, ""


def _shape_fault(card: object) -> str:
    if not isinstance(card, dict):
        return "FIX: the card must hold only task_id and lines."
    if set(card) - {"task_id", "lines"}:
        return "FIX: the card must hold only task_id and lines."
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or not task_id.strip():
        return "FIX: task_id must be one task id from the cue table."
    lines = card.get("lines")
    if not isinstance(lines, list) or not (2 <= len(lines) <= 16):
        return "FIX: lines must hold the four copied brief lines."
    for line in lines:
        if not isinstance(line, str) or "\n" in line or "\r" in line or not line.isascii():
            return "FIX: every entry of lines must be one plain ASCII line."
    return ""


def check_runtime(output: str, brief: str) -> list[str]:
    """Recompute from the brief alone and compare the card. Never reads an expected answer."""
    card, fault = _load_card(output)
    if card is None:
        return [fault]
    fault = _shape_fault(card)
    if fault:
        return [fault]
    try:
        parsed = _parse_brief(brief.splitlines())
        signature, params, rows = _resolve(parsed)
    except CardError as exc:
        return [str(exc)]
    if card.get("task_id") != signature:
        return ["FIX: task_id must carry the task id the brief points to."]
    entity = str(parsed["entity"])
    stamp = parsed["date"]
    assert isinstance(stamp, dt.date)
    recomputed = build_result(signature, entity, stamp, params, rows, SOLVERS[signature](params, rows, stamp))
    lines = card.get("lines")
    assert isinstance(lines, list)
    expected_lines = recomputed["lines"]
    assert isinstance(expected_lines, list)
    if len(lines) != len(expected_lines):
        return ["FIX: lines must carry the recomputed result rows in order."]
    for index, (got, want) in enumerate(zip(lines, expected_lines), 1):
        if got != want:
            return [f"FIX: line {index} of lines must carry the recomputed value."]
    text = "\n".join(str(line) for line in lines)
    for needle in (entity, stamp.isoformat(), *[str(row["id"]) for row in rows]):
        if needle not in text:
            return ["FIX: lines must carry the copied entity, date and row ids from the brief."]
    return []


def _labeled(card: dict[str, object]) -> dict[str, str]:
    out: dict[str, str] = {}
    lines = card.get("lines")
    if not isinstance(lines, list):
        return out
    for line in lines:
        if isinstance(line, str) and ": " in line:
            head, _, tail = line.partition(": ")
            out[head.strip()] = tail.strip()
    return out


def _brief(case: dict[str, object]) -> tuple[str, dt.date, str, dict[str, str], list[dict[str, object]]]:
    raw = case.get("input")
    if not isinstance(raw, str):
        _fail("FIX: the case must carry one brief.")
    parsed = _parse_brief(raw.splitlines())
    signature, params, rows = _resolve(parsed)
    stamp = parsed["date"]
    if not isinstance(stamp, dt.date):
        _fail("FIX: the case must carry one brief.")
    return str(parsed["entity"]), stamp, signature, params, rows


def _tie(problems: list[str], seen: dict[str, str], label: str, value: object) -> None:
    if seen.get(label) != str(value):
        problems.append(f"FIX: the {label} row must tie to the brief.")


def _tie_hours(problems: list[str], seen: dict[str, str], label: str, value: Decimal) -> None:
    _tie(problems, seen, label, _hours_str(value))


# --- twenty domain graders ---


def _grade_sleep_exclusion(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Sleepcfg rate")
    agree = _flag(params["agree"], "the Sleepcfg agree")
    table = []
    for row in rows:
        interrupt = _int(str(row["fields"][1]), "interrupted minutes", 0, 480)
        lawful = agree == 1 and interrupt <= 180
        table.append((interrupt, lawful))
    restored = sum(n if lawful else 480 for n, lawful in table) if agree == 1 else 1440
    unpaid = sum(480 for _n, lawful in table if lawful)
    lawful_count = sum(1 for _n, lawful in table if lawful)
    fails = sum(1 for _n, lawful in table if not lawful)
    problems: list[str] = []
    _tie(problems, seen, "Restored", restored)
    _tie(problems, seen, "Unpaid", unpaid)
    _tie(problems, seen, "Pay", _cents(rate, restored))
    _tie(problems, seen, "Lawful", lawful_count)
    _tie(problems, seen, "Verdict", "PASS" if fails == 0 else "FAIL")
    interrupts = sum(n for n, lawful in table if lawful)
    if restored + unpaid != 1440 + interrupts:
        problems.append("FIX: the Restored and Unpaid rows must tie to the sleep windows.")
    if entity not in str(case.get("input")) or stamp.isoformat() not in str(case.get("input")):
        problems.append("FIX: the card entity and date must tie to the brief.")
    return problems


def _grade_meal_override(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Mealrule rate")
    deduct = _int(params["deduct"], "the Mealrule deduct", 0, 120)
    flagged = [row for row in rows if _int(str(row["fields"][0]), "activity", 0, 1440) > 0 and _flag(str(row["fields"][1]), "signed") == 0]
    exposed = deduct * len(flagged)
    problems: list[str] = []
    _tie(problems, seen, "Exposed", exposed)
    _tie(problems, seen, "Flags", len(flagged))
    _tie(problems, seen, "Cost", _cents(rate, exposed))
    _tie(problems, seen, "Verdict", "PASS" if not flagged else "FAIL")
    return problems


def _grade_bipa_gate(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    months = _int(params["months"], "the Consent months", 1, 240)
    cure = _int(params["cure"], "the Consent cure", 0, 365)
    needs = unsigned = lapsed = 0
    for row in rows:
        release = _date(str(row["fields"][0]), "release")
        enrolled = _date(str(row["fields"][1]), "enrolled")
        needs += 1
        if release.toordinal() - enrolled.toordinal() > cure:
            unsigned += 1
        elif _add_months(enrolled, months).toordinal() < stamp.toordinal():
            lapsed += 1
    valid = needs - unsigned - lapsed
    problems: list[str] = []
    _tie(problems, seen, "Unsigned", unsigned)
    _tie(problems, seen, "Lapsed", lapsed)
    _tie(problems, seen, "Valid", valid)
    _tie(problems, seen, "Verdict", "PASS" if unsigned == 0 and lapsed == 0 else "FAIL")
    if unsigned + lapsed + valid != 3:
        problems.append("FIX: the roster rows must account for every employee once.")
    return problems


def _grade_rest_seventh(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    cap = _dec(params["cap"], "the Restrule cap")
    breach = exempt = 0
    total = Decimal("0")
    for row in rows:
        pattern = str(row["fields"][0]).strip()
        weekly = _dec(str(row["fields"][1]), "weekly hours")
        waived = _flag(str(row["fields"][2]), "exempt")
        total += weekly
        if pattern == "1111111" and weekly > cap:
            if waived:
                exempt += 1
            else:
                breach += 1
    problems: list[str] = []
    _tie(problems, seen, "Breach", breach)
    _tie(problems, seen, "Exempt", exempt)
    _tie_hours(problems, seen, "Hours", total)
    _tie(problems, seen, "Verdict", "PASS" if breach == 0 else "FAIL")
    return problems


def _grade_meal_penalty(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Mealpay rate")
    waive = _flag(params["waive"], "the Mealpay waive")
    violations = 0
    minutes = 0
    for row in rows:
        worked, first, length, second = (int(str(row["fields"][i])) for i in range(4))
        minutes += worked
        if not (first <= 300 and length >= 30):
            violations += 1
        if worked > 600:
            if second == 0 and not (waive == 1 and worked <= 720):
                violations += 1
            elif second > 600:
                violations += 1
    problems: list[str] = []
    _tie(problems, seen, "Violations", violations)
    _tie(problems, seen, "Penalty", violations * rate)
    _tie(problems, seen, "Hours", minutes)
    _tie(problems, seen, "Verdict", "PASS" if violations == 0 else "FAIL")
    return problems


def _grade_reporting(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Report rate")
    cap = _int(params["cap"], "the Report cap", 2, 4)
    due_total = 0
    shifts = 0
    for row in rows:
        sched = int(str(row["fields"][0]))
        worked = int(str(row["fields"][1]))
        voluntary = _flag(str(row["fields"][2]), "voluntary")
        if worked >= sched or voluntary == 1:
            continue
        floor = (sched + 1) // 2
        floor = min(max(floor, 120), cap * 60)
        due = floor - worked
        if due > 0:
            due_total += due
            shifts += 1
    problems: list[str] = []
    _tie(problems, seen, "Floor", due_total)
    _tie(problems, seen, "Due", _cents(rate, due_total))
    _tie(problems, seen, "Shifts", shifts)
    _tie(problems, seen, "Verdict", "PASS" if shifts == 0 else "FAIL")
    return problems


def _grade_rest_recovery(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Restpay rate")
    heat = _int(params["heat"], "the Restpay heat", 0, 130)
    required_total = missed_total = 0
    for row in rows:
        worked = int(str(row["fields"][0]))
        taken = int(str(row["fields"][1]))
        heatidx = int(str(row["fields"][2]))
        blocks = [210, 360, 600, 840]
        base = sum(1 for edge in blocks if worked > edge)
        base = 4 if base >= 4 else base
        extra = int(worked / 240) if heatidx >= heat else 0
        required_total += base + extra
        missed_total += max(0, base + extra - taken)
    problems: list[str] = []
    _tie(problems, seen, "Required", required_total)
    _tie(problems, seen, "Missed", missed_total)
    _tie(problems, seen, "Premium", missed_total * rate)
    _tie(problems, seen, "Verdict", "PASS" if missed_total == 0 else "FAIL")
    return problems


def _grade_split_shift(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    minimum = _rate_cents(params["min"], "the Splitpay min")
    rate = _rate_cents(params["rate"], "the Splitpay rate")
    premium = 0
    splits = 0
    widest = 0
    for row in rows:
        gap = int(str(row["fields"][0]))
        hours = _dec(str(row["fields"][1]), "hours")
        widest = max(widest, gap)
        if gap > 60:
            splits += 1
            owed = Decimal(minimum) - Decimal(rate - minimum) * hours
            premium += int(owed) if owed > 0 else 0
    problems: list[str] = []
    _tie(problems, seen, "Splits", splits)
    _tie(problems, seen, "Premium", premium)
    _tie(problems, seen, "Gapmax", widest)
    _tie(problems, seen, "Verdict", "PASS" if splits == 0 else "FAIL")
    return problems


def _grade_chicago_fww(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Fwwrule rate")
    notice = _int(params["notice"], "the Fwwrule notice", 1, 28)
    premiums = pay = restfail = 0
    for row in rows:
        days = int(str(row["fields"][0]))
        shift = _dec(str(row["fields"][1]), "shift hours")
        rest = _dec(str(row["fields"][2]), "rest hours")
        cancelled = _flag(str(row["fields"][3]), "cancelled")
        part = 0
        if cancelled == 1:
            part = _cents(rate, int(shift * 30))
        elif days < notice:
            part = rate
        if rest < 10:
            part += _cents(rate, int(shift * 15))
            restfail += 1
        if part:
            premiums += 1
            pay += part
    problems: list[str] = []
    _tie(problems, seen, "Premiums", premiums)
    _tie(problems, seen, "Pay", pay)
    _tie(problems, seen, "Restfail", restfail)
    _tie(problems, seen, "Verdict", "PASS" if premiums == 0 else "FAIL")
    return problems


def _grade_comps(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Compsrule rate")
    mealat = _dec(params["mealat"], "the Compsrule mealat", "1", "12")
    missed = meals = penalty = 0
    for row in rows:
        worked = _dec(str(row["fields"][0]), "worked hours")
        meal = int(str(row["fields"][1]))
        rests = int(str(row["fields"][2]))
        if worked * 60 > mealat * 60 and meal < 30:
            meals += 1
            penalty += rate
        blocks = int(worked * 60 / 240)
        missed += max(0, blocks - rests)
        penalty += _cents(rate, max(0, blocks - rests) * 10)
    problems: list[str] = []
    _tie(problems, seen, "Missed", missed)
    _tie(problems, seen, "Meals", meals)
    _tie(problems, seen, "Penalty", penalty)
    _tie(problems, seen, "Verdict", "PASS" if missed == 0 and meals == 0 else "FAIL")
    return problems


def _grade_donning(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Gaprule rate")
    tol = _int(params["tol"], "the Gaprule tol", 0, 60)
    minutes = shifts = 0
    for row in rows:
        a, b, c, d = (_clock(str(row["fields"][i]), "clock") for i in range(4))
        delta = (b - a) + (d - c)
        if delta > tol:
            minutes += delta
            shifts += 1
    problems: list[str] = []
    _tie(problems, seen, "Minutes", minutes)
    _tie(problems, seen, "Paid", _cents(rate, minutes))
    _tie(problems, seen, "Shifts", shifts)
    _tie(problems, seen, "Verdict", "PASS" if shifts == 0 else "FAIL")
    if minutes > 1440:
        problems.append("FIX: the Minutes row must stay inside one day.")
    return problems


def _grade_eu48(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    cap = _dec(params["cap"], "the Eucap cap", "1", "168")
    excl = _dec(params["excl"], "the Eucap excl")
    breach = optout = 0
    top = Decimal("0")
    for row in rows:
        hours = _dec(str(row["fields"][0]), "hours")
        weeks = int(str(row["fields"][1]))
        opted = _flag(str(row["fields"][2]), "optout")
        avg = ((hours - excl).quantize(Decimal("0.01")) / weeks).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if avg < 0:
            avg = Decimal("0.00")
        top = max(top, avg)
        if opted == 1:
            optout += 1
        elif avg > cap:
            breach += 1
    problems: list[str] = []
    _tie(problems, seen, "Breach", breach)
    _tie(problems, seen, "Avgmax", top.quantize(Decimal("0.01")))
    _tie(problems, seen, "Optout", optout)
    _tie(problems, seen, "Verdict", "PASS" if breach == 0 else "FAIL")
    return problems


def _grade_eu_rest(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    daily = _dec(params["daily"], "the Restgap daily", "1", "24")
    weekly = _dec(params["weekly"], "the Restgap weekly", "1", "72")
    dailyfail = weeklyfail = short = 0
    for row in rows:
        d = _dec(str(row["fields"][0]), "daily rest")
        w = _dec(str(row["fields"][1]), "weekly rest")
        if d < daily:
            dailyfail += 1
            short += int((daily - d) * 60)
        if w < weekly:
            weeklyfail += 1
            short += int((weekly - w) * 60)
    problems: list[str] = []
    _tie(problems, seen, "Dailyfail", dailyfail)
    _tie(problems, seen, "Weeklyfail", weeklyfail)
    _tie(problems, seen, "Short", short)
    _tie(problems, seen, "Verdict", "PASS" if dailyfail == 0 and weeklyfail == 0 else "FAIL")
    return problems


def _grade_odrisa(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rest = _dec(params["rest"], "the Odr rest", "1", "72")
    mealat = _dec(params["meal"], "the Odr meal", "1", "12")
    restfail = mealfail = meals = 0
    for row in rows:
        gap = _dec(str(row["fields"][0]), "rest hours")
        worked = _dec(str(row["fields"][1]), "worked hours")
        meal = int(str(row["fields"][2]))
        if gap < rest:
            restfail += 1
        if worked >= mealat:
            count = 0
            span = worked - mealat
            while span >= 0:
                count += 1
                span -= Decimal("4.5")
            meals += count
            if meal < 20 * count:
                mealfail += 1
    problems: list[str] = []
    _tie(problems, seen, "Restfail", restfail)
    _tie(problems, seen, "Mealfail", mealfail)
    _tie(problems, seen, "Meals", meals)
    _tie(problems, seen, "Verdict", "PASS" if restfail == 0 and mealfail == 0 else "FAIL")
    return problems


def _grade_blue_law(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    state = _token(params["state"], "state", ("RI", "MA"))
    rate = _rate_cents(params["rate"], "the Bluelaw rate")
    premium = uncoded = 0
    total_hours = Decimal("0")
    for row in rows:
        sunday = _dec(str(row["fields"][0]), "sunday hours")
        holiday = _dec(str(row["fields"][1]), "holiday hours")
        coded = _flag(str(row["fields"][2]), "coded")
        span = sunday + holiday
        total_hours += span
        if state == "RI":
            premium += _cents(rate, int(span * 30))
            uncoded += 1 if span > 0 and coded == 0 else 0
        else:
            uncoded += 1 if span > 0 and coded == 1 else 0
    problems: list[str] = []
    _tie(problems, seen, "Premium", premium)
    _tie(problems, seen, "Uncoded", uncoded)
    _tie_hours(problems, seen, "Hours", total_hours)
    _tie(problems, seen, "Verdict", "PASS" if uncoded == 0 else "FAIL")
    return problems


def _grade_travel(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    rate = _rate_cents(params["rate"], "the Travel rate")
    mini = _int(params["mini"], "the Travel mini", 0, 240)
    minutes = legs = 0
    for row in rows:
        span = int(str(row["fields"][0]))
        kind = _token(str(row["fields"][1]), "kind", ("H", "J", "T"))
        if kind != "H" and span > mini:
            minutes += span
            legs += 1
    problems: list[str] = []
    _tie(problems, seen, "Minutes", minutes)
    _tie(problems, seen, "Paid", _cents(rate, minutes))
    _tie(problems, seen, "Legs", legs)
    _tie(problems, seen, "Verdict", "PASS" if legs == 0 else "FAIL")
    return problems


def _grade_punch_sla(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    zombie = _dec(params["zombie"], "the Punchsla zombie", "1", "48")
    allow = _flag(params["allow"], "the Punchsla allow")
    unpaired = zombie_rows = overrides = 0
    for row in rows:
        start = str(row["fields"][0]).strip().lower()
        end = str(row["fields"][1]).strip().lower()
        code = _token(str(row["fields"][2]), "code", ("N", "A", "U"))
        if start in {"x", "-"} or end in {"x", "-"}:
            unpaired += 1
            continue
        span = (_clock(end, "clock") - _clock(start, "clock")) % 1440
        if Decimal(span) > zombie * 60:
            zombie_rows += 1
        if code == "U" and allow == 0:
            overrides += 1
    blocked = unpaired + zombie_rows + overrides
    problems: list[str] = []
    _tie(problems, seen, "Unpaired", unpaired)
    _tie(problems, seen, "Zombie", zombie_rows)
    _tie(problems, seen, "Override", overrides)
    _tie(problems, seen, "Blocked", blocked)
    _tie(problems, seen, "Verdict", "PASS" if blocked == 0 else "FAIL")
    if blocked > 3:
        problems.append("FIX: the Blocked row must not exceed one finding per row.")
    return problems


def _grade_nv_meal(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    meal = _int(params["meal"], "the Nvrule meal", 0, 120)
    block = _int(params["block"], "the Nvrule block", 60, 480)
    mealfail = missed = required = 0
    for row in rows:
        worked = int(str(row["fields"][0]))
        meal_min = int(str(row["fields"][1]))
        rests = int(str(row["fields"][2]))
        if worked >= 480 and meal_min < meal:
            mealfail += 1
        blocks = worked // block
        if (worked - blocks * block) * 2 > block:
            blocks += 1
        required += blocks
        missed += max(0, blocks - rests)
    problems: list[str] = []
    _tie(problems, seen, "Mealfail", mealfail)
    _tie(problems, seen, "Missed", missed)
    _tie(problems, seen, "Required", required)
    _tie(problems, seen, "Verdict", "PASS" if mealfail == 0 and missed == 0 else "FAIL")
    return problems


def _grade_callin(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    order = _token(params["order"], "order", ("HOSP", "MISC"))
    rate = _rate_cents(params["rate"], "the Callin rate")
    floor = Decimal(3 if order == "HOSP" else 4)
    short = Decimal("0")
    shifts = 0
    for row in rows:
        worked = _dec(str(row["fields"][1]), "worked hours", "0", "24")
        gap = floor - worked
        if gap > 0:
            short += gap
            shifts += 1
    problems: list[str] = []
    _tie_hours(problems, seen, "Short", short)
    _tie(problems, seen, "Due", int((Decimal(rate) * short).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
    _tie(problems, seen, "Shifts", shifts)
    _tie(problems, seen, "Verdict", "PASS" if shifts == 0 else "FAIL")
    return problems


def _grade_ny162(case, card):
    entity, stamp, tid, params, rows = _brief(case)
    seen = _labeled(card)
    industry = _token(params["industry"], "industry", ("FACT", "MERC", "NIGHT"))
    need = _int(params["req"], "the Ny162 req", 1, 120)
    windowfail = shortfail = required = 0
    for row in rows:
        start = _clock(str(row["fields"][0]), "meal start")
        minutes = int(str(row["fields"][1]))
        required += need
        if industry == "FACT":
            inside = 660 <= start <= 840
        elif industry == "MERC":
            inside = 660 <= start <= 1140
        else:
            inside = start >= 780 or start <= 360
        windowfail += 0 if inside else 1
        shortfail += 0 if minutes >= need else 1
    problems: list[str] = []
    _tie(problems, seen, "Windowfail", windowfail)
    _tie(problems, seen, "Shortfail", shortfail)
    _tie(problems, seen, "Required", required)
    _tie(problems, seen, "Verdict", "PASS" if windowfail == 0 and shortfail == 0 else "FAIL")
    return problems


GRADERS = {
    "hr-timecard-24h-sleep-exclusion": _grade_sleep_exclusion,
    "hr-timecard-auto-meal-override": _grade_meal_override,
    "hr-timecard-biometric-bipa-gate": _grade_bipa_gate,
    "hr-timecard-ca-day-of-rest-7th": _grade_rest_seventh,
    "hr-timecard-ca-meal-penalty": _grade_meal_penalty,
    "hr-timecard-ca-reporting-time": _grade_reporting,
    "hr-timecard-ca-rest-recovery": _grade_rest_recovery,
    "hr-timecard-ca-split-shift": _grade_split_shift,
    "hr-timecard-chicago-fair-work": _grade_chicago_fww,
    "hr-timecard-co-compson-breaks": _grade_comps,
    "hr-timecard-donning-doffing-gap": _grade_donning,
    "hr-timecard-eu-48h-17wk-avg": _grade_eu48,
    "hr-timecard-eu-daily-weekly-rest": _grade_eu_rest,
    "hr-timecard-il-odrita-rest-day": _grade_odrisa,
    "hr-timecard-ma-sunday-blue-law": _grade_blue_law,
    "hr-timecard-midday-travel-pay": _grade_travel,
    "hr-timecard-missed-punch-sla": _grade_punch_sla,
    "hr-timecard-nv-8h-daily-meal": _grade_nv_meal,
    "hr-timecard-ny-callin-pay-floor": _grade_callin,
    "hr-timecard-ny-sec162-meals": _grade_ny162,
}


def check_grade(case: dict[str, object], output: str) -> list[str]:
    problems = check_runtime(output, str(case.get("input", "")))
    if problems:
        return problems
    card, fault = _load_card(output)
    if card is None:
        return [fault]
    expected = case.get("expected")
    if json.dumps(card, sort_keys=True, ensure_ascii=True) != json.dumps(expected, sort_keys=True, ensure_ascii=True):
        return ["FIX: the card must equal the graded answer."]
    grader = GRADERS.get(str(card.get("task_id")))
    if grader is None:
        return ["FIX: task_id must be one task id from the cue table."]
    try:
        return grader(case, card)
    except CardError as exc:
        return [str(exc)]


# === CHECK CLI ===


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check one rendered timecard card")
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True, help="Path to the case JSON")
    parser.add_argument("--output", required=True, help="Path to the candidate output")
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        print("FIX: pass the phase positionally or with --mode.")
        return 2
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    text = Path(args.output).read_text(encoding="utf-8")
    if phase == "runtime":
        problems = check_runtime(text, str(case.get("input", "")))
    else:
        problems = check_grade(case, text)
    if problems:
        print("\n".join(problems))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
