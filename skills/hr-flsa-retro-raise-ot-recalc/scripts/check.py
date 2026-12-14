#!/usr/bin/env python3
"""Deterministic two-layer checker for the hr-flsa-retro-raise-ot-recalc skill.

Runtime reads only the brief and the rendered result, recomputes every field
from the brief, and compares case-sensitively with rule-only FIX lines.
Grade runs runtime, compares the hidden expected result, then applies one
dedicated domain grader per task.
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

TASK_IDS: tuple[str, ...] = (
    "hr-flsa-retro-raise-ot-recalc",
    "hr-flsa-rsu-income-ot-exclude",
    "hr-flsa-salaried-nonexempt-ot",
    "hr-flsa-sca-fringe-cash-equiv",
    "hr-flsa-service-charge-vs-tip",
    "hr-flsa-shift-diff-reg-rate",
    "hr-flsa-shift-premium-cutoff",
    "hr-flsa-tipped-credit-shortfall",
    "hr-flsa-tipped-dual-job-split",
    "hr-flsa-workweek-change-overlap",
    "hr-fmla-1250h-75mile-gate",
    "hr-fmla-12mo-7yr-rehire-lookback",
    "hr-fmla-15d-cert-7d-cure-clock",
    "hr-fmla-5day-notice-slas",
    "hr-fmla-airline-flight-crew-hrs",
    "hr-fmla-bonus-attendance-eval",
    "hr-fmla-holiday-week-counting",
    "hr-fmla-intermittent-fraction",
    "hr-fmla-key-employee-top10pct",
    "hr-fmla-military-26wk-caregiver",
)

CUE: dict[str, str] = {
    "hr-flsa-retro-raise-ot-recalc": "retro raise OT recalc",
    "hr-flsa-rsu-income-ot-exclude": "RSU income OT exclude",
    "hr-flsa-salaried-nonexempt-ot": "salaried non-exempt OT",
    "hr-flsa-sca-fringe-cash-equiv": "SCA fringe cash equiv",
    "hr-flsa-service-charge-vs-tip": "service charge vs tip",
    "hr-flsa-shift-diff-reg-rate": "shift diff regular rate",
    "hr-flsa-shift-premium-cutoff": "shift premium cutoff",
    "hr-flsa-tipped-credit-shortfall": "tip credit shortfall",
    "hr-flsa-tipped-dual-job-split": "tipped dual job split",
    "hr-flsa-workweek-change-overlap": "workweek change overlap",
    "hr-fmla-1250h-75mile-gate": "FMLA 1250 hour gate",
    "hr-fmla-12mo-7yr-rehire-lookback": "FMLA rehire lookback",
    "hr-fmla-15d-cert-7d-cure-clock": "cert 15 day cure",
    "hr-fmla-5day-notice-slas": "FMLA notice SLA",
    "hr-fmla-airline-flight-crew-hrs": "flight crew 504 hours",
    "hr-fmla-bonus-attendance-eval": "FMLA bonus parity",
    "hr-fmla-holiday-week-counting": "FMLA holiday week count",
    "hr-fmla-intermittent-fraction": "FMLA intermittent fraction",
    "hr-fmla-key-employee-top10pct": "FMLA key employee 10",
    "hr-fmla-military-26wk-caregiver": "military caregiver 26 weeks",
}

PARAM_LABEL: dict[str, str] = {
    "hr-flsa-retro-raise-ot-recalc": "Rates",
    "hr-flsa-rsu-income-ot-exclude": "Grant",
    "hr-flsa-salaried-nonexempt-ot": "Salary",
    "hr-flsa-sca-fringe-cash-equiv": "Fringe",
    "hr-flsa-service-charge-vs-tip": "Ledger",
    "hr-flsa-shift-diff-reg-rate": "Shifts",
    "hr-flsa-shift-premium-cutoff": "Premia",
    "hr-flsa-tipped-credit-shortfall": "Credit",
    "hr-flsa-tipped-dual-job-split": "Jobs",
    "hr-flsa-workweek-change-overlap": "Wwchange",
    "hr-fmla-1250h-75mile-gate": "Gate",
    "hr-fmla-12mo-7yr-rehire-lookback": "Rehire",
    "hr-fmla-15d-cert-7d-cure-clock": "Clocks",
    "hr-fmla-5day-notice-slas": "Sla",
    "hr-fmla-airline-flight-crew-hrs": "Crew",
    "hr-fmla-bonus-attendance-eval": "Policy",
    "hr-fmla-holiday-week-counting": "Leave",
    "hr-fmla-intermittent-fraction": "Schedule",
    "hr-fmla-key-employee-top10pct": "Site",
    "hr-fmla-military-26wk-caregiver": "Caps",
}

RECORD_LABEL: dict[str, str] = {
    "hr-flsa-retro-raise-ot-recalc": "Timecards",
    "hr-flsa-rsu-income-ot-exclude": "Vestings",
    "hr-flsa-salaried-nonexempt-ot": "Weeks",
    "hr-flsa-sca-fringe-cash-equiv": "Sites",
    "hr-flsa-service-charge-vs-tip": "Sales",
    "hr-flsa-shift-diff-reg-rate": "Diffs",
    "hr-flsa-shift-premium-cutoff": "Punches",
    "hr-flsa-tipped-credit-shortfall": "Wages",
    "hr-flsa-tipped-dual-job-split": "Jobcodes",
    "hr-flsa-workweek-change-overlap": "Spans",
    "hr-fmla-1250h-75mile-gate": "Facilities",
    "hr-fmla-12mo-7yr-rehire-lookback": "Tenures",
    "hr-fmla-15d-cert-7d-cure-clock": "Timeline",
    "hr-fmla-5day-notice-slas": "Notices",
    "hr-fmla-airline-flight-crew-hrs": "Rotations",
    "hr-fmla-bonus-attendance-eval": "Staff",
    "hr-fmla-holiday-week-counting": "Weekrows",
    "hr-fmla-intermittent-fraction": "Spells",
    "hr-fmla-key-employee-top10pct": "Peers",
    "hr-fmla-military-26wk-caregiver": "Leaves",
}

PARAM_KEYS: dict[str, tuple[str, ...]] = {
    "hr-flsa-retro-raise-ot-recalc": ("old", "new"),
    "hr-flsa-rsu-income-ot-exclude": ("hourly", "ot", "discount"),
    "hr-flsa-salaried-nonexempt-ot": ("annual", "basis", "scheduled"),
    "hr-flsa-sca-fringe-cash-equiv": ("rate",),
    "hr-flsa-service-charge-vs-tip": ("wage", "hours"),
    "hr-flsa-shift-diff-reg-rate": ("base", "diff"),
    "hr-flsa-shift-premium-cutoff": ("day", "swing", "grave"),
    "hr-flsa-tipped-credit-shortfall": ("minwage", "cash", "cap"),
    "hr-flsa-tipped-dual-job-split": ("min", "cash", "cap"),
    "hr-flsa-workweek-change-overlap": ("oldstart", "newstart", "effective"),
    "hr-fmla-1250h-75mile-gate": ("months", "hours", "radius"),
    "hr-fmla-12mo-7yr-rehire-lookback": ("rehire", "lookback"),
    "hr-fmla-15d-cert-7d-cure-clock": ("returndays", "curedays"),
    "hr-fmla-5day-notice-slas": ("sla", "unit"),
    "hr-fmla-airline-flight-crew-hrs": ("guarantee", "threshold", "pct"),
    "hr-fmla-bonus-attendance-eval": ("bonus", "allowed"),
    "hr-fmla-holiday-week-counting": ("weeks", "weekcap", "holidays"),
    "hr-fmla-intermittent-fraction": ("week", "capweeks"),
    "hr-fmla-key-employee-top10pct": ("mysalary", "headcount", "radius"),
    "hr-fmla-military-26wk-caregiver": ("carecap", "exigcap"),
}

RECORD_KEYS: dict[str, tuple[str, ...]] = {
    "hr-flsa-retro-raise-ot-recalc": ("reg", "ot"),
    "hr-flsa-rsu-income-ot-exclude": ("shares", "price"),
    "hr-flsa-salaried-nonexempt-ot": ("hours",),
    "hr-flsa-sca-fringe-cash-equiv": ("hours", "cash"),
    "hr-flsa-service-charge-vs-tip": ("charges", "tips"),
    "hr-flsa-shift-diff-reg-rate": ("hours", "night"),
    "hr-flsa-shift-premium-cutoff": ("start", "end"),
    "hr-flsa-tipped-credit-shortfall": ("hours", "tips"),
    "hr-flsa-tipped-dual-job-split": ("hrs", "tip"),
    "hr-flsa-workweek-change-overlap": ("hours",),
    "hr-fmla-1250h-75mile-gate": ("emp", "dist"),
    "hr-fmla-12mo-7yr-rehire-lookback": ("f", "t"),
    "hr-fmla-15d-cert-7d-cure-clock": ("date",),
    "hr-fmla-5day-notice-slas": ("q", "s"),
    "hr-fmla-airline-flight-crew-hrs": ("hours",),
    "hr-fmla-bonus-attendance-eval": ("leave", "absence"),
    "hr-fmla-holiday-week-counting": ("holiday", "hours"),
    "hr-fmla-intermittent-fraction": ("used",),
    "hr-fmla-key-employee-top10pct": ("pay",),
    "hr-fmla-military-26wk-caregiver": ("span", "weeks"),
}

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_IN_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/-]*?)\s*[:=]\s*(.+)$")
TOKEN_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)=([^\s;|]+)$")
BULLET_RE = re.compile(r"^(?:[-*+]|\u2022)\s+")
CARD_KEYS = {"task_id", "lines"}


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


CUE_NORM = {_norm(cue): tid for tid, cue in CUE.items()}
PARAM_LABEL_N = {tid: _norm(label) for tid, label in PARAM_LABEL.items()}
RECORD_LABEL_N = {tid: _norm(label) for tid, label in RECORD_LABEL.items()}
ALL_KEYS = {tid: frozenset(PARAM_KEYS[tid]) | frozenset(RECORD_KEYS[tid]) for tid in TASK_IDS}


# --- parsing helpers ---


def _money(value: str, label: str) -> int:
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        _fail(f"FIX: {label} must be a money amount.")
    if amount < 0 or amount > Decimal("100000000"):
        _fail(f"FIX: {label} must be a non-negative money amount.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _int(value: str, label: str, low: int = 0, high: int | None = 1000000) -> int:
    text = str(value).strip()
    if not re.fullmatch(r"-?\d+", text):
        _fail(f"FIX: {label} must be a whole number.")
    number = int(text, 10)
    if number < low or (high is not None and number > high):
        _fail(f"FIX: {label} is outside its allowed range.")
    return number


def _date(value: str, label: str) -> dt.date:
    text = str(value).strip()
    if DATE_RE.match(text) is None:
        _fail(f"FIX: {label} must be a real date written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        _fail(f"FIX: {label} must be a real date written YYYY-MM-DD.")


def _minutes(value: str, label: str) -> int:
    match = TIME_RE.match(str(value).strip())
    if match is None:
        _fail(f"FIX: {label} must be a clock time written HH:MM.")
    return int(match.group(1)) * 60 + int(match.group(2))


def _round_div(numerator: Decimal, denominator: Decimal) -> int:
    if denominator <= 0:
        _fail("FIX: a divisor in the brief must be positive.")
    return int((numerator / denominator).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _pairs(segment: str) -> dict[str, str] | None:
    tokens = segment.split()
    if not tokens:
        return None
    out: dict[str, str] = {}
    for token in tokens:
        match = TOKEN_RE.match(token)
        if match is None:
            return None
        out[match.group(1).lower()] = match.group(2)
    return out


def _row(segment: str) -> dict[str, object] | None:
    segment = segment.strip()
    if not segment:
        return None
    tokens = segment.split()
    ident = ""
    if tokens and "=" not in tokens[0]:
        ident = tokens.pop(0)
    pairs = _pairs(" ".join(tokens))
    if not pairs:
        return None
    return {"id": ident, "pairs": pairs}


def _split_entity(rest: str) -> tuple[str, dt.date]:
    parts = [part.strip() for part in rest.split("|") if part.strip()]
    if not parts:
        _fail("FIX: the Entity line must carry the entity name and a date.")
    name = parts[0]
    if ":" in name and not parts[1:]:
        _fail("FIX: the Entity line must carry the entity name and a date.")
    date: dt.date | None = None
    for part in parts[1:]:
        head, sep, tail = part.partition(":")
        if sep and head.strip().lower() in {"date", "as of", "effective"}:
            date = _date(tail.strip(), "the Entity date")
        elif DATE_RE.match(part):
            date = _date(part, "the Entity date")
        elif date is None and sep == "":
            _fail("FIX: the Entity line must end with one YYYY-MM-DD date.")
    if date is None:
        _fail("FIX: the Entity line must carry a date written YYYY-MM-DD.")
    return name, date


def _parse_brief(lines: list[str]) -> dict[str, object]:
    task_token = ""
    entity: str | None = None
    date: dt.date | None = None
    data: list[tuple[str, list[dict[str, object]]]] = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("FIX: every line must be a string.")
        if "<" in raw or ">" in raw:
            _fail("FIX: copy real brief lines, never angle-bracket placeholders.")
        line = BULLET_RE.sub("", raw.strip()).strip()
        if not line:
            continue
        label = ""
        rest = line
        match = LABEL_RE.match(line)
        if match is not None:
            label = _norm(match.group(1))
            rest = match.group(2).strip()
        if label in {"task", "task_id"}:
            task_token = rest
            continue
        if label in {"entity", "name"}:
            entity, date = _split_entity(rest)
            continue
        if match is None and "|" in line and DATE_IN_RE.search(line):
            entity, date = _split_entity(line)
            continue
        if match is None:
            if _norm(line) in CUE_NORM:
                task_token = line
            continue
        segments = [seg for seg in (_row(part) for part in re.split(r"[;|]", rest)) if seg]
        if not segments:
            _fail("FIX: each data line must carry key=value fields.")
        data.append((label, segments))
    if entity is None or date is None:
        _fail("FIX: the card must copy the Entity line with a name and a date.")
    if not data:
        _fail("FIX: the card must copy the parameter line and the three record rows.")
    return {"task_token": task_token, "entity": entity, "date": date, "data": data}


def _resolve_task(parsed: dict[str, object]) -> str:
    data = parsed["data"]
    assert isinstance(data, list)
    all_keys: set[str] = set()
    labels: set[str] = set()
    for label, segments in data:
        if label:
            labels.add(str(label))
        for segment in segments:
            pairs = segment["pairs"]
            assert isinstance(pairs, dict)
            all_keys.update(pairs)
    matches = [
        tid
        for tid in TASK_IDS
        if all_keys == set(ALL_KEYS[tid])
        and (not labels or labels <= {PARAM_LABEL_N[tid], RECORD_LABEL_N[tid]})
    ]
    token = str(parsed["task_token"]).strip()
    wanted = ""
    if token:
        wanted = token if token in TASK_IDS else CUE_NORM.get(_norm(token), "")
    if wanted and wanted in matches:
        return wanted
    if len(matches) == 1:
        other = matches[0]
        if wanted and wanted != other:
            _fail(f"FIX: set task_id to {other}")
        return other
    if wanted:
        _fail("FIX: the copied line keys do not belong to this task_id.")
    _fail("FIX: the copied line keys do not match any single task.")


def _collect(parsed: dict[str, object], task_id: str) -> tuple[dict[str, str], list[dict[str, object]]]:
    data = parsed["data"]
    assert isinstance(data, list)
    param_label = PARAM_LABEL_N[task_id]
    record_label = RECORD_LABEL_N[task_id]
    param_keys = set(PARAM_KEYS[task_id])
    record_keys = set(RECORD_KEYS[task_id])
    params: dict[str, str] = {}
    rows: list[dict[str, object]] = []
    for label, segments in data:
        keys = {key for segment in segments for key in segment["pairs"]}
        if label == param_label or (label == "" and keys <= param_keys):
            for segment in segments:
                ident = segment["id"]
                if ident:
                    _fail("FIX: the parameter line must not carry a row label.")
                params.update(segment["pairs"])
        elif label == record_label or (label == "" and keys <= record_keys):
            rows.extend(segments)
        else:
            _fail("FIX: a data line label does not belong to this task.")
    if set(params) != param_keys:
        missing = "FIX: the parameter line must carry every key for this task."
        _fail(missing)
    if len(rows) != 3:
        _fail("FIX: the record line must carry exactly three rows.")
    for row in rows:
        pairs = row["pairs"]
        assert isinstance(pairs, dict)
        if set(pairs) != record_keys:
            _fail("FIX: every record row must carry every key for this task.")
    return params, rows


def _basis(task_id: str, params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in params.items():
        out[f"{PARAM_LABEL[task_id]}.{key}"] = str(value)
    for index, row in enumerate(rows, 1):
        ident = str(row["id"])
        if ident:
            out[f"{RECORD_LABEL[task_id]}.{index}.id"] = ident
        pairs = row["pairs"]
        assert isinstance(pairs, dict)
        for key, value in pairs.items():
            out[f"{RECORD_LABEL[task_id]}.{index}.{key}"] = str(value)
    return out


def _p(params: dict[str, str], key: str) -> str:
    value = params.get(key)
    if value is None or value == "":
        _fail(f"FIX: the {PARAM_LABEL_BY_KEY.get(key, key)} field must be copied from the brief.")
    return value


PARAM_LABEL_BY_KEY: dict[str, str] = {}
for _tid in TASK_IDS:
    for _key in PARAM_KEYS[_tid]:
        PARAM_LABEL_BY_KEY.setdefault(_key, f"{PARAM_LABEL[_tid]}.{_key}")


def _r(row: dict[str, object], key: str) -> str:
    pairs = row["pairs"]
    assert isinstance(pairs, dict)
    value = pairs.get(key)
    if value is None or value == "":
        _fail(f"FIX: the {RECORD_LABEL_BY_KEY.get(key, key)} field must be copied from the brief.")
    return str(value)


RECORD_LABEL_BY_KEY: dict[str, str] = {}
for _tid in TASK_IDS:
    for _key in RECORD_KEYS[_tid]:
        RECORD_LABEL_BY_KEY.setdefault(_key, f"{RECORD_LABEL[_tid]}.{_key}")


def _row_id(row: dict[str, object]) -> str:
    return str(row["id"])


# --- solvers ---


def _solve_retro(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    old = _money(_p(params, "old"), "the old rate")
    new = _money(_p(params, "new"), "the new rate")
    if new <= old:
        _fail("FIX: the new rate must exceed the old rate.")
    delta = new - old
    reg = sum(_int(_r(row, "reg"), "the regular hours", 0, 168) for row in rows)
    ot = sum(_int(_r(row, "ot"), "the overtime hours", 0, 168) for row in rows)
    base = delta * reg
    overtime = _round_div(Decimal(delta * ot), Decimal(2))
    total = base + overtime
    return {
        "old_rate_cents": old,
        "new_rate_cents": new,
        "delta_cents": delta,
        "periods": len(rows),
        "reg_hours": reg,
        "ot_hours": ot,
        "retro_base_cents": base,
        "retro_ot_cents": overtime,
        "total_cents": total,
        "balanced": total == base + overtime,
    }


def _solve_rsu(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    hourly = _money(_p(params, "hourly"), "the hourly rate")
    ot_hours = _int(_p(params, "ot"), "the overtime hours", 0, 168)
    discount = _int(_p(params, "discount"), "the ESPP discount", 0, 100)
    shares = 0
    vest = 0
    for row in rows:
        count = _int(_r(row, "shares"), "the share count", 0, 1000000)
        shares += count
        vest += count * _money(_r(row, "price"), "the share price")
    espp = _round_div(Decimal(vest * discount), Decimal(100))
    premium = _round_div(Decimal(hourly * ot_hours), Decimal(2))
    return {
        "hourly_cents": hourly,
        "ot_hours": ot_hours,
        "discount_pct": discount,
        "shares_total": shares,
        "vest_cents": vest,
        "espp_discount_cents": espp,
        "excluded_cents": vest + espp,
        "regular_rate_cents": hourly,
        "ot_premium_cents": premium,
        "includable_cents": 0,
        "excluded_from_rate": True,
    }


def _solve_salaried(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    annual = _money(_p(params, "annual"), "the annual salary")
    basis = _p(params, "basis").strip().lower()
    if basis not in {"fixed", "all"}:
        _fail("FIX: the salary basis must be fixed or all.")
    scheduled = _int(_p(params, "scheduled"), "the scheduled hours", 1, 168)
    weekly = _round_div(Decimal(annual), Decimal(52))
    hours = [_int(_r(row, "hours"), "the weekly hours", 0, 168) for row in rows]
    total_hours = sum(hours)
    if total_hours <= 0:
        _fail("FIX: the weekly hours must be positive.")
    if basis == "fixed":
        rate = _round_div(Decimal(weekly), Decimal(scheduled))
        ot_hours = sum(max(0, value - 40) for value in hours)
        premium = sum(_round_div(Decimal(rate * max(0, value - 40)), Decimal(2)) for value in hours)
    else:
        rate = _round_div(Decimal(weekly * len(rows)), Decimal(total_hours))
        ot_hours = 0
        premium = 0
        for value in hours:
            if value > 40:
                week_rate = _round_div(Decimal(weekly), Decimal(value))
                ot_hours += value - 40
                premium += _round_div(Decimal(week_rate * (value - 40)), Decimal(2))
    return {
        "annual_cents": annual,
        "weekly_cents": weekly,
        "salary_basis": basis,
        "scheduled_hours": scheduled,
        "hours_total": total_hours,
        "ot_hours": ot_hours,
        "rate_cents": rate,
        "ot_premium_cents": premium,
        "salary_owed_cents": weekly * len(rows),
    }


def _solve_sca(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    rate = _money(_p(params, "rate"), "the health and welfare rate")
    required = 0
    cash = 0
    shortfall = 0
    for row in rows:
        hours = _int(_r(row, "hours"), "the hours", 0, 168)
        paid = _money(_r(row, "cash"), "the cash equivalent")
        owed = rate * hours
        required += owed
        cash += paid
        shortfall += max(0, owed - paid)
    return {
        "rate_cents": rate,
        "required_cents": required,
        "cash_cents": cash,
        "shortfall_cents": shortfall,
        "compliant": shortfall == 0,
        "weeks": len(rows),
    }


def _solve_service(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    wage = _money(_p(params, "wage"), "the cash wage")
    hours = _int(_p(params, "hours"), "the hours", 1, 168)
    tips = 0
    charges = 0
    for row in rows:
        tips += _money(_r(row, "tips"), "the tips")
        charges += _money(_r(row, "charges"), "the service charges")
    base = wage * hours
    regular = _round_div(Decimal(base + tips), Decimal(hours))
    return {
        "wage_cents": wage,
        "hours": hours,
        "base_cents": base,
        "tip_cents": tips,
        "charge_cents": charges,
        "includable_cents": tips,
        "excluded_cents": charges,
        "regular_rate_cents": regular,
        "service_charge_is_tip": False,
    }


def _solve_shift_diff(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    base = _money(_p(params, "base"), "the base rate")
    diff = _money(_p(params, "diff"), "the shift differential")
    hours = 0
    night = 0
    straight = 0
    for row in rows:
        week_hours = _int(_r(row, "hours"), "the hours", 0, 168)
        night_hours = _int(_r(row, "night"), "the night hours", 0, 168)
        if night_hours > week_hours:
            _fail("FIX: the night hours cannot exceed the total hours.")
        hours += week_hours
        night += night_hours
        straight += base * week_hours + diff * night_hours
    if hours <= 0:
        _fail("FIX: the total hours must be positive.")
    rate = _round_div(Decimal(straight), Decimal(hours))
    ot_hours = sum(max(0, _int(_r(row, "hours"), "the hours", 0, 168) - 40) for row in rows)
    premium = _round_div(Decimal(rate * ot_hours), Decimal(2))
    return {
        "base_cents": base,
        "diff_cents": diff,
        "hours": hours,
        "night_hours": night,
        "straight_cents": straight,
        "regular_rate_cents": rate,
        "ot_hours": ot_hours,
        "ot_premium_cents": premium,
    }


def _overlap(start: int, end: int, low: int, high: int) -> int:
    return max(0, min(end, high) - max(start, low))


def _solve_shift_cutoff(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    day_rate = _money(_p(params, "day"), "the day rate")
    swing_rate = _money(_p(params, "swing"), "the swing differential")
    grave_rate = _money(_p(params, "grave"), "the graveyard differential")
    total = 0
    swing = 0
    grave = 0
    for row in rows:
        start = _minutes(_r(row, "start"), "the punch start")
        end = _minutes(_r(row, "end"), "the punch end")
        if end <= start:
            end += 1440
        length = end - start
        if length > 720:
            _fail("FIX: a punch cannot exceed twelve hours.")
        swing_here = _overlap(start, end, 1080, 1320)
        grave_here = _overlap(start, end, 1320, 1800) + _overlap(start, end, 0, 360)
        swing += swing_here
        grave += grave_here
        total += length
    if swing + grave > total:
        _fail("FIX: the split minutes cannot exceed the worked minutes.")
    day = total - swing - grave
    pay = (
        Decimal(day_rate * day)
        + Decimal(swing_rate * swing)
        + Decimal(grave_rate * grave)
    )
    pay_cents = int((pay / Decimal(60)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return {
        "day_rate_cents": day_rate,
        "swing_cents": swing_rate,
        "grave_cents": grave_rate,
        "total_minutes": total,
        "day_minutes": day,
        "swing_minutes": swing,
        "grave_minutes": grave,
        "pay_cents": pay_cents,
    }


def _solve_tip_credit(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    minwage = _money(_p(params, "minwage"), "the minimum wage")
    cash = _money(_p(params, "cash"), "the cash wage")
    cap = _money(_p(params, "cap"), "the tip credit cap")
    credit = min(cap, max(0, minwage - cash))
    required = 0
    paid = 0
    hours_total = 0
    tips_total = 0
    for row in rows:
        hours = _int(_r(row, "hours"), "the hours", 0, 168)
        tips = _money(_r(row, "tips"), "the tips")
        hours_total += hours
        tips_total += tips
        required += minwage * hours
        paid += cash * hours + tips
    shortfall = max(0, required - paid)
    return {
        "minwage_cents": minwage,
        "cash_cents": cash,
        "cap_cents": cap,
        "credit_cents": credit,
        "hours_total": hours_total,
        "tips_cents": tips_total,
        "required_cents": required,
        "paid_cents": paid,
        "shortfall_cents": shortfall,
        "compliant": shortfall == 0,
    }


def _solve_dual_job(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    minrate = _money(_p(params, "min"), "the minimum rate")
    cashwage = _money(_p(params, "cash"), "the cash wage")
    maxcredit = _money(_p(params, "cap"), "the maximum tip credit")
    credit = min(maxcredit, max(0, minrate - cashwage))
    tipped = 0
    prep = 0
    tips = 0
    for row in rows:
        job = _row_id(row).lower()
        hours = _int(_r(row, "hrs"), "the hours", 0, 168)
        tips += _money(_r(row, "tip"), "the gratuity")
        if job in {"server", "bartender"}:
            tipped += hours
        elif job == "prep":
            prep += hours
        else:
            _fail("FIX: each job code must be server, bartender or prep.")
    topup = max(0, minrate - cashwage) * prep
    tips_shortfall = max(0, credit * tipped - tips)
    shortfall = topup + tips_shortfall
    return {
        "minrate_cents": minrate,
        "cashwage_cents": cashwage,
        "maxcredit_cents": maxcredit,
        "credit_cents": credit,
        "tipped_hours": tipped,
        "prep_hours": prep,
        "tips_cents": tips,
        "prep_topup_cents": topup,
        "tips_shortfall_cents": tips_shortfall,
        "shortfall_cents": shortfall,
        "compliant": shortfall == 0,
    }


def _solve_workweek(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    oldstart = _p(params, "oldstart").strip().lower()
    newstart = _p(params, "newstart").strip().lower()
    if oldstart not in WEEKDAYS or newstart not in WEEKDAYS:
        _fail("FIX: the workweek start days must be mon through sun.")
    if oldstart == newstart:
        _fail("FIX: the two workweek start days must differ.")
    effective = _date(_p(params, "effective"), "the effective date").isoformat()
    by_id: dict[str, int] = {}
    for row in rows:
        ident = _row_id(row).lower()
        if ident not in {"pre", "overlap", "post"}:
            _fail("FIX: each span must be pre, overlap or post.")
        by_id[ident] = _int(_r(row, "hours"), "the span hours", 0, 168)
    if set(by_id) != {"pre", "overlap", "post"}:
        _fail("FIX: the spans must carry pre, overlap and post once each.")
    old_hours = by_id["pre"]
    new_hours = by_id["overlap"] + by_id["post"]
    old_ot = max(0, old_hours - 40)
    new_ot = max(0, new_hours - 40)
    double_ot = max(0, by_id["pre"] + by_id["overlap"] - 40) + max(0, by_id["overlap"] + by_id["post"] - 40)
    return {
        "oldstart": oldstart,
        "newstart": newstart,
        "effective": effective,
        "pre_hours": by_id["pre"],
        "overlap_hours": by_id["overlap"],
        "post_hours": by_id["post"],
        "old_hours": old_hours,
        "new_hours": new_hours,
        "old_ot": old_ot,
        "new_ot": new_ot,
        "total_ot": old_ot + new_ot,
        "double_count_ot": double_ot,
        "compliant": old_ot + new_ot <= double_ot,
    }


def _solve_fmla_gate(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    months = _int(_p(params, "months"), "the service months", 0, 1200)
    hours = _int(_p(params, "hours"), "the service hours", 0, 100000)
    radius = _int(_p(params, "radius"), "the radius", 1, 500)
    within = 0
    for row in rows:
        count = _int(_r(row, "emp"), "the employee count", 0, 1000000)
        distance = _int(_r(row, "dist"), "the distance", 0, 5000)
        if distance <= radius:
            within += count
    tenure_ok = months >= 12
    hours_ok = hours >= 1250
    worksite_ok = within >= 50
    return {
        "months": months,
        "hours": hours,
        "radius": radius,
        "employees_within": within,
        "sites_count": len(rows),
        "tenure_ok": tenure_ok,
        "hours_ok": hours_ok,
        "worksite_ok": worksite_ok,
        "eligible": tenure_ok and hours_ok and worksite_ok,
    }


def _shift_years(value: dt.date, years: int) -> dt.date:
    try:
        return value.replace(year=value.year - years)
    except ValueError:
        return value.replace(month=2, day=28, year=value.year - years)


def _months_between(start: dt.date, end: dt.date) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(0, months)


def _solve_rehire(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    rehire = _date(_p(params, "rehire"), "the rehire date")
    lookback = _int(_p(params, "lookback"), "the lookback years", 1, 40)
    cutoff = _shift_years(rehire, lookback)
    span_months = []
    for row in rows:
        start = _date(_r(row, "f"), "the span start")
        end = _date(_r(row, "t"), "the span end")
        if end <= start:
            _fail("FIX: every span must end after it starts.")
        if end > rehire:
            _fail("FIX: every prior span must end before the rehire date.")
        start = max(start, cutoff)
        span_months.append(_months_between(start, end))
    total = sum(span_months)
    return {
        "rehire": rehire.isoformat(),
        "lookback_years": lookback,
        "cutoff": cutoff.isoformat(),
        "span_months": span_months,
        "total_months": total,
        "eligible": total >= 12,
    }


def _solve_cert_clock(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    returndays = _int(_p(params, "returndays"), "the return days", 1, 60)
    curedays = _int(_p(params, "curedays"), "the cure days", 1, 60)
    events: dict[str, dt.date] = {}
    for row in rows:
        event = _row_id(row).lower()
        if event not in {"req", "inc", "cure"}:
            _fail("FIX: each timeline event must be req, inc or cure.")
        if event in events:
            _fail("FIX: each timeline event must appear once.")
        events[event] = _date(_r(row, "date"), "the event date")
    if set(events) != {"req", "inc", "cure"}:
        _fail("FIX: the timeline must carry req, inc and cure.")
    if events["inc"] < events["req"] or events["cure"] < events["inc"]:
        _fail("FIX: the timeline events must be in order.")
    cert_due = events["req"] + dt.timedelta(days=returndays)
    cure_due = events["inc"] + dt.timedelta(days=curedays)
    used = (events["cure"] - events["inc"]).days
    return {
        "request": events["req"].isoformat(),
        "return_days": returndays,
        "cert_due": cert_due.isoformat(),
        "incomplete": events["inc"].isoformat(),
        "cure_days": curedays,
        "cure_due": cure_due.isoformat(),
        "cure_sent": events["cure"].isoformat(),
        "cure_days_used": used,
        "status": "on_time" if events["cure"] <= cure_due else "late",
        "valid": events["cure"] <= cure_due,
    }


def _business_days(start: dt.date, end: dt.date) -> int:
    if end <= start:
        return 0
    count = 0
    cursor = start + dt.timedelta(days=1)
    while cursor <= end:
        if cursor.weekday() < 5:
            count += 1
        cursor += dt.timedelta(days=1)
    return count


def _solve_notice_sla(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    sla = _int(_p(params, "sla"), "the SLA days", 1, 30)
    unit = _p(params, "unit").strip().lower()
    if unit not in {"business", "calendar"}:
        _fail("FIX: the SLA unit must be business or calendar.")
    days = []
    for row in rows:
        asked = _date(_r(row, "q"), "the request date")
        sent = _date(_r(row, "s"), "the notice date")
        if sent < asked:
            _fail("FIX: a notice cannot be sent before the request.")
        if unit == "business":
            days.append(_business_days(asked, sent))
        else:
            days.append((sent - asked).days)
    late = sum(1 for value in days if value > sla)
    return {
        "sla_days": sla,
        "unit": unit,
        "business_days": days,
        "max_days": max(days),
        "late_count": late,
        "compliant": late == 0,
    }


def _solve_crew(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    guarantee = _int(_p(params, "guarantee"), "the monthly guarantee", 1, 400)
    threshold = _int(_p(params, "threshold"), "the hours threshold", 1, 2000)
    pct = _int(_p(params, "pct"), "the guarantee percent", 1, 100)
    floor_tenths = _round_div(Decimal(guarantee * pct * 10), Decimal(100))
    total = 0
    met = 0
    for row in rows:
        hours = _int(_r(row, "hours"), "the monthly hours", 0, 400)
        total += hours
        if hours * 10 >= floor_tenths:
            met += 1
    hours_ok = total >= threshold
    return {
        "guarantee_hours": guarantee,
        "threshold_hours": threshold,
        "pct": pct,
        "floor_tenths": floor_tenths,
        "total_hours": total,
        "months_met": met,
        "hours_ok": hours_ok,
        "eligible": hours_ok and met == len(rows),
    }


def _solve_bonus(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    bonus = _money(_p(params, "bonus"), "the bonus")
    allowed = _int(_p(params, "allowed"), "the allowed absences", 0, 365)
    eligible = []
    for row in rows:
        leave = _int(_r(row, "leave"), "the protected leave hours", 0, 100000)
        absence = _int(_r(row, "absence"), "the unprotected absences", 0, 365)
        ident = _row_id(row)
        if not ident:
            _fail("FIX: each staff row needs an employee id.")
        del leave
        if absence <= allowed:
            eligible.append(ident)
    return {
        "bonus_cents": bonus,
        "allowed_absence": allowed,
        "staff_count": len(rows),
        "eligible_count": len(eligible),
        "eligible": eligible,
        "payout_cents": bonus * len(eligible),
        "parity_ok": True,
    }


def _solve_holiday(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    weeks = _int(_p(params, "weeks"), "the leave weeks", 1, 52)
    weekcap = _int(_p(params, "weekcap"), "the week capacity", 1, 168)
    holidays = _int(_p(params, "holidays"), "the holidays", 0, 52)
    holiday_weeks = 0
    day_math = 0
    for row in rows:
        holiday = _int(_r(row, "holiday"), "the holiday flag", 0, 1)
        hours = _int(_r(row, "hours"), "the week hours", 0, 168)
        holiday_weeks += holiday
        day_math += hours
    charged = weeks * weekcap
    return {
        "weeks": weeks,
        "weekcap": weekcap,
        "holidays": holidays,
        "holiday_weeks": holiday_weeks,
        "charged_hours": charged,
        "day_math_hours": day_math,
        "gap_hours": max(0, charged - day_math),
        "whole_week_rule": True,
    }


def _solve_intermittent(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    week_hours = _int(_p(params, "week"), "the scheduled week", 1, 168)
    cap_weeks = _int(_p(params, "capweeks"), "the cap weeks", 1, 52)
    fractions = []
    total = 0
    for row in rows:
        used = _int(_r(row, "used"), "the used hours", 0, 168)
        if used > week_hours:
            _fail("FIX: used hours cannot exceed the scheduled week.")
        bp = _round_div(Decimal(used * 10000), Decimal(week_hours))
        fractions.append(bp)
        total += bp
    capacity = cap_weeks * 10000
    return {
        "week_hours": week_hours,
        "cap_weeks": cap_weeks,
        "fractions_bp": fractions,
        "total_bp": total,
        "capacity_bp": capacity,
        "remaining_bp": max(0, capacity - total),
        "weeks_used_hundredths": _round_div(Decimal(total), Decimal(100)),
        "within_cap": total <= capacity,
    }


def _solve_key_employee(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    salary = _money(_p(params, "mysalary"), "the employee salary")
    headcount = _int(_p(params, "headcount"), "the headcount", 1, 1000000)
    radius = _int(_p(params, "radius"), "the radius", 0, 5000)
    above = 0
    for row in rows:
        pay = _money(_r(row, "pay"), "the peer salary")
        if pay > salary:
            above += 1
    rank = above + 1
    top_n = (headcount + 9) // 10
    within = radius <= 75
    key = within and rank <= top_n
    return {
        "my_salary_cents": salary,
        "headcount": headcount,
        "radius": radius,
        "top_n": top_n,
        "rank": rank,
        "within_75": within,
        "key_employee": key,
        "reinstatement_required": not key,
    }


def _solve_military(params: dict[str, str], rows: list[dict[str, object]]) -> dict[str, object]:
    carecap = _int(_p(params, "carecap"), "the caregiver cap", 1, 52)
    exigcap = _int(_p(params, "exigcap"), "the exigency cap", 1, 52)
    care = 0
    exig = 0
    for row in rows:
        span = _r(row, "span").strip().lower()
        weeks = _int(_r(row, "weeks"), "the leave weeks", 0, 52)
        if span == "caregiver":
            care += weeks
        elif span == "exigency":
            exig += weeks
        else:
            _fail("FIX: each span must be caregiver or exigency.")
    return {
        "care_cap": carecap,
        "exig_cap": exigcap,
        "caregiver_weeks": care,
        "exigency_weeks": exig,
        "caregiver_remaining": max(0, carecap - care),
        "exigency_remaining": max(0, exigcap - exig),
        "combined_weeks": care + exig,
        "compliant": care <= carecap and exig <= exigcap,
    }


SOLVERS = {
    TASK_IDS[0]: _solve_retro,
    TASK_IDS[1]: _solve_rsu,
    TASK_IDS[2]: _solve_salaried,
    TASK_IDS[3]: _solve_sca,
    TASK_IDS[4]: _solve_service,
    TASK_IDS[5]: _solve_shift_diff,
    TASK_IDS[6]: _solve_shift_cutoff,
    TASK_IDS[7]: _solve_tip_credit,
    TASK_IDS[8]: _solve_dual_job,
    TASK_IDS[9]: _solve_workweek,
    TASK_IDS[10]: _solve_fmla_gate,
    TASK_IDS[11]: _solve_rehire,
    TASK_IDS[12]: _solve_cert_clock,
    TASK_IDS[13]: _solve_notice_sla,
    TASK_IDS[14]: _solve_crew,
    TASK_IDS[15]: _solve_bonus,
    TASK_IDS[16]: _solve_holiday,
    TASK_IDS[17]: _solve_intermittent,
    TASK_IDS[18]: _solve_key_employee,
    TASK_IDS[19]: _solve_military,
}


def build_result(task_id: str, params: dict[str, str], rows: list[dict[str, object]], entity: str, date: dt.date) -> dict[str, object]:
    body = SOLVERS[task_id](params, rows)
    body["task_id"] = task_id
    body["entity"] = entity
    body["date"] = date.isoformat()
    body["basis"] = _basis(task_id, params, rows)
    return body


# --- checker layer ---


def _loads(text: str) -> dict[str, object] | None:
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        value = json.loads(text, parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)))
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


def proof_digest(result: dict[str, object]) -> str:
    payload = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def _recompute(input_text: str) -> dict[str, object]:
    parsed = _parse_brief(input_text.splitlines())
    task_id = _resolve_task(parsed)
    params, rows = _collect(parsed, task_id)
    entity = parsed["entity"]
    date = parsed["date"]
    assert isinstance(entity, str) and isinstance(date, dt.date)
    result = build_result(task_id, params, rows, entity, date)
    result["proof"] = proof_digest(result)
    return result


def _type_name(value: object) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if value is None:
        return "null"
    return "value"


def _compare(expected: object, actual: object, path: str, errors: list[str]) -> None:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            errors.append(f"FIX: {path} must be a JSON object.")
            return
        if any(key not in actual for key in expected):
            errors.append(f"FIX: {path} is missing a required field.")
        if any(key not in expected for key in actual):
            errors.append(f"FIX: {path} carries an unexpected field.")
        for key in expected:
            if key in actual:
                _compare(expected[key], actual[key], f"{path}.{key}", errors)
        return
    if isinstance(expected, list):
        if not isinstance(actual, list):
            errors.append(f"FIX: {path} must be a JSON array.")
            return
        if len(expected) != len(actual):
            errors.append(f"FIX: {path} must hold the right number of entries.")
        for index, item in enumerate(expected):
            if index < len(actual):
                _compare(item, actual[index], f"{path}[{index}]", errors)
        return
    if isinstance(expected, bool):
        if not isinstance(actual, bool) or actual != expected:
            errors.append(f"FIX: {path} must equal the recomputed value.")
        return
    if isinstance(expected, int):
        if not isinstance(actual, int) or isinstance(actual, bool) or actual != expected:
            errors.append(f"FIX: {path} must equal the recomputed value.")
        return
    if isinstance(expected, str):
        if not isinstance(actual, str) or actual != expected:
            errors.append(f"FIX: {path} must equal the copied or recomputed string.")
        return
    if actual != expected:
        errors.append(f"FIX: {path} must equal the recomputed value.")


def check_runtime(output: str, input_text: str | None = None) -> list[str]:
    data = _loads(output)
    if data is None:
        return ["FIX: output must be one complete valid JSON object."]
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return ["FIX: output must contain one supported task_id."]
    if not isinstance(input_text, str) or not input_text.strip():
        return ["FIX: runtime needs the copied brief."]
    try:
        expected = _recompute(input_text)
    except CardError as exc:
        return [str(exc)]
    errors: list[str] = []
    _compare(expected, data, "output", errors)
    return errors


def _case_parts(case: dict[str, object]) -> tuple[str, dict[str, str], list[dict[str, object]]]:
    text = case.get("input")
    if not isinstance(text, str):
        raise CardError("FIX: the case input is missing.")
    parsed = _parse_brief(text.splitlines())
    task_id = _resolve_task(parsed)
    params, rows = _collect(parsed, task_id)
    return task_id, params, rows


def _check(errors: list[str], condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def _grade_retro(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    tid, params, rows = _case_parts(case)
    del tid
    delta = int(data.get("delta_cents", 0))
    _check(errors, delta == int(data.get("new_rate_cents", 0)) - int(data.get("old_rate_cents", 0)), "FIX: delta_cents must equal new minus old.")
    _check(errors, data.get("balanced") is True, "FIX: the back pay must balance.")
    _check(errors, int(data.get("total_cents", -1)) == int(data.get("retro_base_cents", 0)) + int(data.get("retro_ot_cents", 0)), "FIX: total_cents must equal retro base plus retro OT.")
    reg = sum(int(row["pairs"]["reg"]) for row in rows)
    ot = sum(int(row["pairs"]["ot"]) for row in rows)
    _check(errors, data.get("reg_hours") == reg and data.get("ot_hours") == ot, "FIX: the hour totals must sum the timecards.")
    _check(errors, data.get("retro_ot_cents") == _round_div(Decimal(delta * ot), Decimal(2)), "FIX: the retro OT premium must use half the rate delta.")


def _grade_rsu(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("includable_cents") == 0, "FIX: equity income must be excluded from the regular rate.")
    _check(errors, data.get("excluded_from_rate") is True, "FIX: the exclusion flag must be true.")
    _check(errors, int(data.get("excluded_cents", -1)) == int(data.get("vest_cents", 0)) + int(data.get("espp_discount_cents", 0)), "FIX: excluded_cents must add the vest value and the ESPP discount.")
    _check(errors, data.get("regular_rate_cents") == data.get("hourly_cents"), "FIX: the regular rate must stay the hourly cash rate.")
    _check(errors, data.get("ot_premium_cents") == _round_div(Decimal(int(data.get("hourly_cents", 0)) * int(data.get("ot_hours", 0))), Decimal(2)), "FIX: the OT premium must use the hourly rate only.")


def _grade_salaried(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    tid, params, rows = _case_parts(case)
    del tid
    hours = [int(row["pairs"]["hours"]) for row in rows]
    basis = str(data.get("salary_basis"))
    _check(errors, basis in {"fixed", "all"}, "FIX: salary_basis must be fixed or all.")
    _check(errors, data.get("weekly_cents") == _round_div(Decimal(int(data.get("annual_cents", 0))), Decimal(52)), "FIX: the weekly salary must divide the annual salary by fifty-two.")
    _check(errors, data.get("hours_total") == sum(hours), "FIX: hours_total must sum the weeks.")
    if basis == "fixed":
        _check(errors, data.get("ot_hours") == sum(max(0, value - 40) for value in hours), "FIX: overtime hours must count each hour over forty.")
        _check(errors, data.get("ot_premium_cents") == sum(_round_div(Decimal(int(data.get("rate_cents", 0)) * max(0, value - 40)), Decimal(2)) for value in hours), "FIX: the OT premium must use the fixed weekly rate.")
    else:
        _check(errors, data.get("ot_premium_cents", 0) > 0, "FIX: an all-hours week over forty must owe a premium.")


def _grade_sca(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("required_cents") == int(data.get("rate_cents", 0)) * sum(int(row["pairs"]["hours"]) for row in _case_parts(case)[2]), "FIX: the fringe owed must use the rate times hours.")
    _check(errors, data.get("shortfall_cents") == max(0, int(data.get("required_cents", 0)) - int(data.get("cash_cents", 0))), "FIX: the shortfall must subtract cash from the required fringe.")
    _check(errors, data.get("compliant") is (data.get("shortfall_cents") == 0), "FIX: compliance must follow the shortfall.")


def _grade_service(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("service_charge_is_tip") is False, "FIX: a service charge is not a tip.")
    _check(errors, data.get("excluded_cents") == data.get("charge_cents"), "FIX: service charges must be excluded.")
    _check(errors, data.get("includable_cents") == data.get("tip_cents"), "FIX: tips must be includable.")
    hours = int(data.get("hours", 0))
    _check(errors, hours > 0 and data.get("regular_rate_cents") == _round_div(Decimal(int(data.get("base_cents", 0)) + int(data.get("tip_cents", 0))), Decimal(hours)), "FIX: the regular rate must add tips to base pay and divide by hours.")


def _grade_shift_diff(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    hours = sum(int(row["pairs"]["hours"]) for row in _case_parts(case)[2])
    _check(errors, data.get("hours") == hours, "FIX: hours must sum the week rows.")
    _check(errors, data.get("regular_rate_cents") == _round_div(Decimal(int(data.get("straight_cents", 0))), Decimal(max(1, hours))), "FIX: the regular rate must divide straight pay by hours.")
    _check(errors, data.get("ot_premium_cents") == _round_div(Decimal(int(data.get("regular_rate_cents", 0)) * int(data.get("ot_hours", 0))), Decimal(2)), "FIX: the OT premium must use the loaded regular rate.")
    _check(errors, data.get("night_hours", 0) <= hours, "FIX: night hours cannot exceed total hours.")


def _grade_shift_cutoff(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, int(data.get("total_minutes", -1)) == int(data.get("day_minutes", 0)) + int(data.get("swing_minutes", 0)) + int(data.get("grave_minutes", 0)), "FIX: the split minutes must add up to the worked minutes.")
    _check(errors, all(int(data.get(key, -1)) >= 0 for key in ("day_minutes", "swing_minutes", "grave_minutes")), "FIX: split minutes cannot be negative.")
    _check(errors, int(data.get("pay_cents", -1)) >= 0, "FIX: pay must be non-negative.")
    _check(errors, data.get("total_minutes", 0) > 0, "FIX: the punches must cover worked minutes.")


def _grade_tip_credit(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("credit_cents") == min(int(data.get("cap_cents", 0)), max(0, int(data.get("minwage_cents", 0)) - int(data.get("cash_cents", 0)))), "FIX: the credit must be capped by the wage gap and the cap.")
    _check(errors, data.get("required_cents") == int(data.get("minwage_cents", 0)) * int(data.get("hours_total", 0)), "FIX: the required pay must be minimum wage times hours.")
    _check(errors, data.get("shortfall_cents") == max(0, int(data.get("required_cents", 0)) - int(data.get("paid_cents", 0))), "FIX: the shortfall must subtract paid from required.")
    _check(errors, data.get("compliant") is (data.get("shortfall_cents") == 0), "FIX: compliance must follow the shortfall.")


def _grade_dual_job(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("credit_cents") == min(int(data.get("maxcredit_cents", 0)), max(0, int(data.get("minrate_cents", 0)) - int(data.get("cashwage_cents", 0)))), "FIX: the tip credit must stay inside the cap.")
    _check(errors, data.get("prep_topup_cents") == max(0, int(data.get("minrate_cents", 0)) - int(data.get("cashwage_cents", 0))) * int(data.get("prep_hours", 0)), "FIX: prep hours must be topped up to the minimum rate.")
    _check(errors, data.get("tips_shortfall_cents") == max(0, int(data.get("credit_cents", 0)) * int(data.get("tipped_hours", 0)) - int(data.get("tips_cents", 0))), "FIX: the tip credit must be covered by gratuities.")
    _check(errors, data.get("shortfall_cents") == int(data.get("prep_topup_cents", 0)) + int(data.get("tips_shortfall_cents", 0)), "FIX: the shortfall must add both gaps.")


def _grade_workweek(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("new_hours") == int(data.get("overlap_hours", 0)) + int(data.get("post_hours", 0)), "FIX: the new workweek must take the overlap once.")
    _check(errors, data.get("old_hours") == data.get("pre_hours"), "FIX: the old workweek must stop before the overlap.")
    _check(errors, data.get("total_ot") == int(data.get("old_ot", 0)) + int(data.get("new_ot", 0)), "FIX: total OT must add both workweeks.")
    _check(errors, data.get("double_count_ot", -1) >= data.get("total_ot", 0), "FIX: the compliant allocation cannot exceed the double count.")


def _grade_fmla_gate(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    within = sum(int(row["pairs"]["emp"]) for row in _case_parts(case)[2] if int(row["pairs"]["dist"]) <= int(data.get("radius", 0)))
    _check(errors, data.get("employees_within") == within, "FIX: employees_within must count only sites inside the radius.")
    _check(errors, data.get("tenure_ok") is (int(data.get("months", 0)) >= 12), "FIX: the tenure gate must use twelve months.")
    _check(errors, data.get("hours_ok") is (int(data.get("hours", 0)) >= 1250), "FIX: the hours gate must use 1250 hours.")
    _check(errors, data.get("worksite_ok") is (within >= 50), "FIX: the worksite gate must use fifty employees.")
    _check(errors, data.get("eligible") is bool(data.get("tenure_ok") and data.get("hours_ok") and data.get("worksite_ok")), "FIX: eligibility must require all three gates.")


def _grade_rehire(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    months = data.get("span_months")
    _check(errors, isinstance(months, list) and len(months) == 3, "FIX: span_months must hold one value per span.")
    _check(errors, isinstance(months, list) and data.get("total_months") == sum(months), "FIX: total_months must sum the spans.")
    _check(errors, data.get("eligible") is (int(data.get("total_months", 0)) >= 12), "FIX: eligibility must use twelve countable months.")
    _check(errors, data.get("cutoff") == _shift_years(_date(str(data.get("rehire")), "rehire"), int(data.get("lookback_years", 0))).isoformat(), "FIX: the cutoff must move the rehire date back by the lookback.")


def _grade_cert_clock(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("cert_due") == (_date(str(data.get("request")), "request") + dt.timedelta(days=int(data.get("return_days", 0)))).isoformat(), "FIX: the certification due date must add the return days.")
    _check(errors, data.get("cure_due") == (_date(str(data.get("incomplete")), "incomplete") + dt.timedelta(days=int(data.get("cure_days", 0)))).isoformat(), "FIX: the cure due date must add the cure days.")
    _check(errors, data.get("valid") is (data.get("status") == "on_time"), "FIX: validity must follow the cure status.")


def _grade_notice(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    unit = data.get("unit")
    _check(errors, unit in {"business", "calendar"}, "FIX: the SLA unit must be business or calendar.")
    _check(errors, data.get("max_days") == max(data.get("business_days") or [0]), "FIX: max_days must take the largest elapsed count.")
    _check(errors, data.get("compliant") is (data.get("late_count") == 0), "FIX: compliance must follow the late count.")


def _grade_crew(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("floor_tenths") == _round_div(Decimal(int(data.get("guarantee_hours", 0)) * int(data.get("pct", 0)) * 10), Decimal(100)), "FIX: the monthly floor must use the guarantee and percent.")
    hours = [int(row["pairs"]["hours"]) for row in _case_parts(case)[2]]
    _check(errors, data.get("total_hours") == sum(hours), "FIX: total_hours must sum the months.")
    _check(errors, data.get("months_met") == sum(1 for value in hours if value * 10 >= int(data.get("floor_tenths", 0))), "FIX: months_met must count months at or above the floor.")
    _check(errors, data.get("eligible") is (data.get("hours_ok") is True and data.get("months_met") == 3), "FIX: eligibility must require the hour threshold and every month.")


def _grade_bonus(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    eligible = data.get("eligible")
    _check(errors, isinstance(eligible, list) and data.get("eligible_count") == len(eligible), "FIX: eligible_count must count the eligible list.")
    _check(errors, data.get("payout_cents") == int(data.get("bonus_cents", 0)) * len(eligible or []), "FIX: the payout must multiply the bonus by the eligible count.")
    _check(errors, data.get("parity_ok") is True, "FIX: protected leave must not count against attendance.")
    _check(errors, data.get("staff_count") == len(_case_parts(case)[2]), "FIX: staff_count must match the staff rows.")


def _grade_holiday(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("whole_week_rule") is True, "FIX: a holiday week must charge whole weeks.")
    _check(errors, data.get("charged_hours") == int(data.get("weeks", 0)) * int(data.get("weekcap", 0)), "FIX: charged_hours must use whole weeks.")
    _check(errors, data.get("day_math_hours") == sum(int(row["pairs"]["hours"]) for row in _case_parts(case)[2]), "FIX: day_math_hours must sum the copied week hours.")
    _check(errors, data.get("gap_hours") == max(0, int(data.get("charged_hours", 0)) - int(data.get("day_math_hours", 0))), "FIX: the gap must subtract day math from whole weeks.")


def _grade_intermittent(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    fractions = data.get("fractions_bp")
    _check(errors, isinstance(fractions, list) and len(fractions) == 3, "FIX: fractions_bp must hold one value per spell.")
    _check(errors, isinstance(fractions, list) and data.get("total_bp") == sum(fractions), "FIX: total_bp must sum the weekly fractions.")
    _check(errors, data.get("capacity_bp") == int(data.get("cap_weeks", 0)) * 10000, "FIX: capacity_bp must scale the cap in weeks.")
    _check(errors, data.get("within_cap") is (int(data.get("total_bp", 0)) <= int(data.get("capacity_bp", 0))), "FIX: within_cap must follow the totals.")


def _grade_key_employee(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("top_n") == (int(data.get("headcount", 0)) + 9) // 10, "FIX: top_n must take the top ten percent.")
    _check(errors, data.get("within_75") is (int(data.get("radius", 0)) <= 75), "FIX: the radius gate must use seventy-five miles.")
    _check(errors, data.get("key_employee") is (data.get("within_75") is True and int(data.get("rank", 0)) <= int(data.get("top_n", 0))), "FIX: key status must require the radius and the top ten percent.")
    _check(errors, data.get("reinstatement_required") is (data.get("key_employee") is not True), "FIX: reinstatement relief must be the inverse of key status.")


def _grade_military(case: dict[str, object], data: dict[str, object], errors: list[str]) -> None:
    _check(errors, data.get("combined_weeks") == int(data.get("caregiver_weeks", 0)) + int(data.get("exigency_weeks", 0)), "FIX: the combined weeks must add both leave types.")
    _check(errors, data.get("caregiver_remaining") == max(0, int(data.get("care_cap", 0)) - int(data.get("caregiver_weeks", 0))), "FIX: the caregiver remainder must subtract from its cap.")
    _check(errors, data.get("exigency_remaining") == max(0, int(data.get("exig_cap", 0)) - int(data.get("exigency_weeks", 0))), "FIX: the exigency remainder must subtract from its cap.")
    _check(errors, data.get("compliant") is (int(data.get("caregiver_weeks", 0)) <= int(data.get("care_cap", 0)) and int(data.get("exigency_weeks", 0)) <= int(data.get("exig_cap", 0))), "FIX: compliance must follow both caps.")


GRADERS = {
    TASK_IDS[0]: _grade_retro,
    TASK_IDS[1]: _grade_rsu,
    TASK_IDS[2]: _grade_salaried,
    TASK_IDS[3]: _grade_sca,
    TASK_IDS[4]: _grade_service,
    TASK_IDS[5]: _grade_shift_diff,
    TASK_IDS[6]: _grade_shift_cutoff,
    TASK_IDS[7]: _grade_tip_credit,
    TASK_IDS[8]: _grade_dual_job,
    TASK_IDS[9]: _grade_workweek,
    TASK_IDS[10]: _grade_fmla_gate,
    TASK_IDS[11]: _grade_rehire,
    TASK_IDS[12]: _grade_cert_clock,
    TASK_IDS[13]: _grade_notice,
    TASK_IDS[14]: _grade_crew,
    TASK_IDS[15]: _grade_bonus,
    TASK_IDS[16]: _grade_holiday,
    TASK_IDS[17]: _grade_intermittent,
    TASK_IDS[18]: _grade_key_employee,
    TASK_IDS[19]: _grade_military,
}


def check_grade(case: dict[str, object], output: str) -> list[str]:
    task_id = case.get("task_id")
    if task_id not in GRADERS:
        return ["FIX: the case task_id is not supported."]
    data = _loads(output)
    if data is None:
        return ["FIX: output must be one complete valid JSON object."]
    input_text = case.get("input")
    errors = check_runtime(output, input_text if isinstance(input_text, str) else None)
    if errors:
        return errors
    if data.get("task_id") != task_id:
        return ["FIX: task_id does not match the case."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: the case expected card is missing."]
    _compare(expected, data, "output", errors)
    try:
        GRADERS[str(task_id)](case, data, errors)
    except (CardError, ValueError, KeyError, TypeError, ArithmeticError):
        errors.append("FIX: the case brief does not satisfy this task's rule.")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase is None:
        print("FIX: choose the runtime or grade phase.")
        return 1
    if phase == "grade" and not args.case:
        print("FIX: the grade phase needs a case file.")
        return 1
    case: dict[str, object] = {}
    if args.case:
        try:
            loaded = json.loads(Path(args.case).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print("FIX: the case file could not be read as JSON.")
            return 1
        if not isinstance(loaded, dict):
            print("FIX: the case file must contain a JSON object.")
            return 1
        case = loaded
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the output file could not be read.")
        return 1
    if phase == "runtime":
        input_text = case.get("input") if isinstance(case.get("input"), str) else None
        issues = check_runtime(output, input_text)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
