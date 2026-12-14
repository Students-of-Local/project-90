#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-re property card skill.

Layer 1 (runtime) reads only the case input brief, parses it independently,
recomputes the entity, the date and every grounded result row with Decimal
math, and compares the candidate card against that recomputation with
rule-only FIX lines. It never reads expected output or a case id, and it never
names an expected task id.

Layer 2 (grade) runs layer 1, requires the candidate card to equal the case
expected card, proves the expected card still ties out to the brief, and then
runs one dedicated grader per task that proves the domain tie-outs again.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "gov-re-1031-exchange-boot-dates",
    "gov-re-ada-accessible-ratio",
    "gov-re-addendum-pet-storage-parity",
    "gov-re-afterhours-hvac-billing",
    "gov-re-agency-holdover-protect",
    "gov-re-agent-license-ce-roster",
    "gov-re-ansi-z765-gla-split",
    "gov-re-appraisal-comps-grid",
    "gov-re-appraisal-gap-clause-math",
    "gov-re-ar-delinquency-aging",
    "gov-re-arm-rate-reset-caps",
    "gov-re-asc842-straightline-rent",
    "gov-re-bad-debt-collections-sync",
    "gov-re-baseyear-expense-stop",
    "gov-re-broker-commission-split",
    "gov-re-broker-emd-3day-audit",
    "gov-re-brrrr-refi-cashout-calc",
    "gov-re-cam-grossup-occupancy",
    "gov-re-cam-yearend-trueup-stmt",
    "gov-re-capex-vs-repair-2500",
)

CUES: dict[str, str] = {
    TASK_IDS[0]: "1031 exchange boot math",
    TASK_IDS[1]: "ADA accessible unit ratio",
    TASK_IDS[2]: "Addendum fee parity audit",
    TASK_IDS[3]: "After-hours HVAC billing",
    TASK_IDS[4]: "Listing holdover protection",
    TASK_IDS[5]: "Agent license CE roster",
    TASK_IDS[6]: "ANSI Z765 GLA split",
    TASK_IDS[7]: "Appraisal comps adjustment",
    TASK_IDS[8]: "Appraisal gap cash clause",
    TASK_IDS[9]: "AR delinquency aging buckets",
    TASK_IDS[10]: "ARM rate reset caps",
    TASK_IDS[11]: "ASC 842 straight-line rent",
    TASK_IDS[12]: "Bad debt collections sync",
    TASK_IDS[13]: "Base year expense stop",
    TASK_IDS[14]: "Broker commission split",
    TASK_IDS[15]: "Earnest money 3-day audit",
    TASK_IDS[16]: "BRRRR refi cash-out",
    TASK_IDS[17]: "CAM 95 percent gross-up",
    TASK_IDS[18]: "CAM year-end true-up",
    TASK_IDS[19]: "2500 dollar capex split",
}

PARAM_LABEL: dict[str, str] = {
    TASK_IDS[0]: "Exchange",
    TASK_IDS[1]: "Rates",
    TASK_IDS[2]: "Addenda",
    TASK_IDS[3]: "Hvac",
    TASK_IDS[4]: "Holdover",
    TASK_IDS[5]: "Ce",
    TASK_IDS[6]: "Measure",
    TASK_IDS[7]: "Subject",
    TASK_IDS[8]: "Deal",
    TASK_IDS[9]: "Buckets",
    TASK_IDS[10]: "Arm",
    TASK_IDS[11]: "Lease",
    TASK_IDS[12]: "Ledger",
    TASK_IDS[13]: "Stop",
    TASK_IDS[14]: "Commission",
    TASK_IDS[15]: "Trust",
    TASK_IDS[16]: "Brrrr",
    TASK_IDS[17]: "Grossup",
    TASK_IDS[18]: "Trueup",
    TASK_IDS[19]: "Irs",
}

ROWS_LABEL: dict[str, str] = {
    TASK_IDS[0]: "Docs",
    TASK_IDS[1]: "Houses",
    TASK_IDS[2]: "Fees",
    TASK_IDS[3]: "Sessions",
    TASK_IDS[4]: "Prospects",
    TASK_IDS[5]: "Agents",
    TASK_IDS[6]: "Rooms",
    TASK_IDS[7]: "Comps",
    TASK_IDS[8]: "Funds",
    TASK_IDS[9]: "Charges",
    TASK_IDS[10]: "Resets",
    TASK_IDS[11]: "Abate",
    TASK_IDS[12]: "Accounts",
    TASK_IDS[13]: "Bills",
    TASK_IDS[14]: "Checks",
    TASK_IDS[15]: "Deposits",
    TASK_IDS[16]: "Costs",
    TASK_IDS[17]: "Opex",
    TASK_IDS[18]: "Actual",
    TASK_IDS[19]: "Items",
}

PARAM_KEYS: dict[str, tuple[str, ...]] = {
    TASK_IDS[0]: ("sale", "equity", "debt", "price", "loan"),
    TASK_IDS[1]: ("mobility", "sensory"),
    TASK_IDS[2]: ("tolerance",),
    TASK_IDS[3]: ("min", "rate"),
    TASK_IDS[4]: ("expires", "days", "showings"),
    TASK_IDS[5]: ("core", "ethics", "elective", "window"),
    TASK_IDS[6]: ("min",),
    TASK_IDS[7]: ("price",),
    TASK_IDS[8]: ("price", "appraisal", "ltv", "cap"),
    TASK_IDS[9]: ("b1", "b2", "b3"),
    TASK_IDS[10]: ("index", "margin", "floor", "pcap", "lcap"),
    TASK_IDS[11]: ("months", "base", "bump"),
    TASK_IDS[12]: ("tolerance",),
    TASK_IDS[13]: ("cap", "share"),
    TASK_IDS[14]: ("gross", "referral", "royalty", "split", "flat"),
    TASK_IDS[15]: ("limit",),
    TASK_IDS[16]: ("arv", "ltv", "dscr", "rent", "rate"),
    TASK_IDS[17]: ("occupancy", "target", "share"),
    TASK_IDS[18]: ("share", "estimate", "months"),
    TASK_IDS[19]: ("ceiling", "count"),
}

ECHO_IDS = frozenset({TASK_IDS[2], TASK_IDS[4], TASK_IDS[5], TASK_IDS[7], TASK_IDS[12], TASK_IDS[15]})


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


SIGNATURES: dict[str, frozenset[str]] = {
    task: frozenset(
        {_norm(PARAM_LABEL[task]), _norm(ROWS_LABEL[task]), *(k for k in PARAM_KEYS[task])}
    )
    for task in TASK_IDS
}

CUE_TASKS: dict[str, str] = {_norm(cue): task for task, cue in CUES.items()}
BULLET_RE = re.compile(r"^[-*\u2022+]\s+")
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*[:=]\s*(.*)$")
ENTITY_LABEL_RE = re.compile(r"^(?i:entity)\s*[:=]\s*(.*)$")
TAIL_DATE_RE = re.compile(r"^(?i:date|as of)\s*[:=]\s*(.+)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
PAIR_SPLIT_RE = re.compile(r"\s*[:=]\s*")
PAIR_TOKEN_RE = re.compile(r"^[A-Za-z][A-Za-z0-9 _/.-]*\s*[:=]\s*[^\s;]+$")

VAN_TABLE: tuple[tuple[int, int], ...] = (
    (25, 1),
    (50, 2),
    (75, 3),
    (100, 4),
    (150, 5),
    (200, 6),
    (300, 7),
    (400, 8),
    (500, 9),
    (1000, 20),
)


class CardFault(Exception):
    """A rule-only card fault."""


def _fault(message: str) -> None:
    raise CardFault(message)


def _dec(text: str) -> Decimal:
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError):
        _fault("FIX: a copied value is not a number.")
    if not value.is_finite():
        _fault("FIX: a copied value is not a finite number.")
    return value


def _whole(text: str, low: int = 0) -> int:
    if not re.fullmatch(r"-?\d+", text.strip()):
        _fault("FIX: a copied count is not a whole number.")
    number = int(text, 10)
    if number < low:
        _fault("FIX: a copied count is below its allowed floor.")
    return number


def _signed(text: str) -> int:
    if not re.fullmatch(r"-?\d+", text.strip()):
        _fault("FIX: a copied adjustment is not a whole number.")
    return int(text, 10)


def _date(text: str) -> dt.date:
    raw = text.strip()
    if not DATE_RE.match(raw):
        _fault("FIX: every date must be written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        _fault("FIX: a copied date is not a real calendar date.")


def _hhmm(text: str) -> int:
    match = HHMM_RE.match(text.strip())
    if match is None:
        _fault("FIX: every time must be written HH:MM.")
    return int(match.group(1), 10) * 60 + int(match.group(2), 10)


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _cents_in(text: str) -> int:
    return int(_q(_dec(text) * 100, 0))


def _money(cents: int) -> str:
    return format((Decimal(cents) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _out_cents(text: str) -> int:
    return int(_q(_dec(text) * 100, 0))


def _eighth(value: Decimal) -> Decimal:
    return _q(value * 8, 0) / 8


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        _fault("FIX: a percentage needs a non-zero total.")
    return part * 100 / whole


def parse_brief(text: str) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        _fault("FIX: the card must copy the Entity line.")
    brief: dict[str, Any] = {
        "cue": "",
        "entity": "",
        "date": None,
        "sections": {},
    }
    for raw in text.splitlines():
        line = BULLET_RE.sub("", raw.strip())
        if not line:
            continue
        if not line.isascii():
            _fault("FIX: every copied line must be plain ASCII.")
        if "<" in line or ">" in line:
            _fault("FIX: copy real data lines from the brief, never angle-bracket placeholders.")
        lowered = line.lower()
        if lowered.startswith("task:") or lowered.startswith("task="):
            cue = line.split(":", 1)[1] if ":" in line else line.split("=", 1)[1]
            if not cue.strip():
                _fault("FIX: the Task line must carry its cue.")
            brief["cue"] = cue.strip()
            continue
        if "|" in line:
            head, tail = line.split("|", 1)
            date_match = TAIL_DATE_RE.match(tail.strip())
            if date_match is not None:
                name = head.strip()
                named = ENTITY_LABEL_RE.match(name)
                if named is not None:
                    name = named.group(1).strip()
                if not name:
                    _fault("FIX: the Entity line must carry the entity name.")
                brief["entity"] = name
                brief["date"] = _date(date_match.group(1).strip())
                continue
        match = LABEL_RE.match(line)
        if match is None:
            continue
        label = match.group(1).strip()
        value = match.group(2).strip()
        if not value:
            continue
        key = _norm(label)
        if key in {"entity", "date", "as_of"}:
            continue
        brief["sections"][key] = {"label": label, "value": value}
    if not brief["entity"]:
        _fault("FIX: the card must copy the Entity line.")
    if brief["date"] is None:
        _fault("FIX: the Entity line must carry the Date.")
    return brief


def signature(brief: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    for key, section in brief["sections"].items():
        keys.add(key)
        tokens = [token.strip() for token in section["value"].split(";") if token.strip()]
        if tokens and all(PAIR_TOKEN_RE.match(token) for token in tokens):
            for token in tokens:
                keys.add(_norm(PAIR_SPLIT_RE.split(token, maxsplit=1)[0]))
    return keys


def resolve_task(brief: dict[str, Any]) -> str:
    keys = signature(brief)
    matched = [task for task in TASK_IDS if SIGNATURES[task] <= keys]
    cue = _norm(brief["cue"]) if brief["cue"] else ""
    if cue:
        cued = [task for task in matched if _norm(CUES[task]) == cue]
        if len(cued) == 1:
            return cued[0]
        if len(matched) == 1:
            return matched[0]
        _fault("FIX: the first copied line must carry a known Task cue.")
    if len(matched) == 1:
        return matched[0]
    _fault("FIX: the first copied line must carry a known Task cue.")


def _section(brief: dict[str, Any], label: str) -> str:
    section = brief["sections"].get(_norm(label))
    if section is None:
        _fault("FIX: the copied brief is missing its " + label + " line.")
    return section["value"]


def _pairs(brief: dict[str, Any], label: str) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for token in _section(brief, label).split(";"):
        token = token.strip()
        if not token:
            continue
        parts = PAIR_SPLIT_RE.split(token, maxsplit=1)
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            _fault("FIX: the " + label + " line must carry key=value fields.")
        pairs[_norm(parts[0])] = parts[1].strip()
    if not pairs:
        _fault("FIX: the " + label + " line must carry key=value fields.")
    return pairs


def _get(pairs: dict[str, str], key: str) -> str:
    value = pairs.get(key)
    if value is None or not value.strip():
        _fault("FIX: the " + key.upper() + " field must be copied from the brief.")
    return value.strip()


def _rows(brief: dict[str, Any], label: str) -> list[list[str]]:
    chunks = [chunk.strip() for chunk in _section(brief, label).split(";") if chunk.strip()]
    if not chunks:
        _fault("FIX: the " + label + " line must carry semicolon-separated rows.")
    rows = [chunk.split() for chunk in chunks]
    if any(not row for row in rows):
        _fault("FIX: every " + label + " row must carry its fields.")
    return rows


def _width(rows: list[list[str]], width: int, label: str) -> None:
    for row in rows:
        if len(row) != width:
            _fault("FIX: every " + label + " row must carry exactly " + str(width) + " fields.")


def _ids(rows: list[list[str]], label: str) -> None:
    seen: set[str] = set()
    for row in rows:
        if row[0] in seen:
            _fault("FIX: every " + label + " identifier must be unique.")
        seen.add(row[0])


# --- independent row recomputation ---


def rows_exchange(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[0]])
    sale = _date(_get(params, "sale"))
    equity = _cents_in(_get(params, "equity"))
    debt = _cents_in(_get(params, "debt"))
    price = _cents_in(_get(params, "price"))
    loan = _cents_in(_get(params, "loan"))
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[0]])
    _width(rows, 2, "Docs")
    _ids(rows, "Docs")
    docs = 0
    for _, amount in rows:
        docs += _cents_in(amount)
    if loan > price:
        _fault("FIX: the replacement loan must not exceed the replacement price.")
    cash = max(0, equity - (price - loan))
    mortgage = max(0, debt - loan)
    verdict = "PASS" if docs == price and cash == 0 and mortgage == 0 else "FAIL"
    return [
        "Id_deadline: " + (sale + dt.timedelta(days=45)).isoformat(),
        "Close_deadline: " + (sale + dt.timedelta(days=180)).isoformat(),
        "Docs_total: " + _money(docs),
        "Cash_boot: " + _money(cash),
        "Mortgage_boot: " + _money(mortgage),
        "Total_boot: " + _money(cash + mortgage),
        "Verdict: " + verdict,
    ]


def _van_required(stalls: int) -> int:
    if stalls <= 0:
        return 0
    for limit, count in VAN_TABLE:
        if stalls <= limit:
            return count
    return 20 + (stalls - 1000 + 99) // 100


def _ceil_pct(total: int, pct: Decimal) -> int:
    value = Decimal(total) * pct / 100
    result = int(_q(value, 0))
    if Decimal(result) < value:
        result += 1
    return result


def rows_ada(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[1]])
    mobility = _dec(_get(params, "mobility"))
    sensory = _dec(_get(params, "sensory"))
    if not 0 < mobility <= 100 or not 0 < sensory <= 100:
        _fault("FIX: the accessibility percentages must be between 0 and 100.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[1]])
    _width(rows, 6, "Houses")
    _ids(rows, "Houses")
    units = stalls = have_typea = have_sensory = have_van = 0
    for _, unit_text, stall_text, typea_text, sensory_text, van_text in rows:
        units += _whole(unit_text)
        stalls += _whole(stall_text)
        have_typea += _whole(typea_text)
        have_sensory += _whole(sensory_text)
        have_van += _whole(van_text)
    if units <= 0 or stalls <= 0:
        _fault("FIX: the schedule must carry positive units and parking stalls.")
    req_typea = _ceil_pct(units, mobility)
    req_sensory = _ceil_pct(units, sensory)
    req_van = _van_required(stalls)
    verdict = "PASS" if have_typea >= req_typea and have_sensory >= req_sensory and have_van >= req_van else "FAIL"
    return [
        "Units: " + str(units),
        "Parking: " + str(stalls),
        "Mobility_req: " + str(req_typea),
        "Mobility_have: " + str(have_typea),
        "Sensory_req: " + str(req_sensory),
        "Sensory_have: " + str(have_sensory),
        "Van_req: " + str(req_van),
        "Van_have: " + str(have_van),
        "Verdict: " + verdict,
    ]


def rows_addendum(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[2]])
    tolerance = _whole(_get(params, "tolerance"))
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[2]])
    _width(rows, 3, "Fees")
    _ids(rows, "Fees")
    statuses: list[str] = []
    delta_total = 0
    short = 0
    for name, addendum_text, ledger_text in rows:
        delta = _cents_in(ledger_text) - _cents_in(addendum_text)
        delta_total += delta
        if abs(delta) <= tolerance:
            statuses.append(name + ": match")
        elif delta < 0:
            statuses.append(name + ": short")
            short += 1
        else:
            statuses.append(name + ": over")
    verdict = "PASS" if short == 0 and abs(delta_total) <= tolerance * len(rows) else "FAIL"
    return [*statuses, "Delta_cents: " + str(delta_total), "Verdict: " + verdict]


def rows_hvac(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[3]])
    increment = _whole(_get(params, "min"), 1)
    rate = _dec(_get(params, "rate"))
    if rate < 0:
        _fault("FIX: the HVAC hourly rate must not be negative.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[3]])
    _width(rows, 3, "Sessions")
    lines: list[str] = []
    total_minutes = 0
    total_hours = 0
    billed = Decimal(0)
    for index, (day_text, start_text, end_text) in enumerate(rows, start=1):
        day = _date(day_text)
        start = _hhmm(start_text)
        end = _hhmm(end_text)
        if end <= start:
            _fault("FIX: every session must end after it starts.")
        if day.weekday() >= 5:
            outside = end - start
        else:
            outside = max(0, min(end, 8 * 60) - start) + max(0, end - max(start, 18 * 60))
        blocks = 0
        if outside > 0:
            blocks = -(-outside // (increment * 60))
        hours = Decimal(blocks * increment)
        amount = _q(hours * rate, 2)
        total_minutes += outside
        total_hours += blocks * increment
        billed += amount
        lines.append("S" + str(index) + ": " + _s(hours) + " " + _s(amount))
    billed = _q(billed, 2)
    return [
        *lines,
        "Minutes: " + str(total_minutes),
        "Hours: " + _s(Decimal(total_hours)),
        "Billed: " + _s(billed),
        "Verdict: " + ("PASS" if billed == _q(Decimal(total_hours) * rate, 2) else "FAIL"),
    ]


def rows_holdover(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[4]])
    expires = _date(_get(params, "expires"))
    days = _whole(_get(params, "days"), 1)
    threshold = _whole(_get(params, "showings"), 1)
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[4]])
    _width(rows, 3, "Prospects")
    _ids(rows, "Prospects")
    statuses: list[str] = []
    protected = 0
    for name, shown_text, count_text in rows:
        ok = _date(shown_text) <= expires and _whole(count_text) >= threshold
        if ok:
            protected += 1
        statuses.append(name + ": " + ("yes" if ok else "no"))
    return [
        "Protected_through: " + (expires + dt.timedelta(days=days)).isoformat(),
        *statuses,
        "Protected: " + str(protected),
        "Verdict: PASS",
    ]


def rows_ce(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[5]])
    core = _whole(_get(params, "core"))
    ethics = _whole(_get(params, "ethics"))
    elective = _whole(_get(params, "elective"))
    window = _whole(_get(params, "window"))
    assert brief["date"] is not None
    cutoff = brief["date"] + dt.timedelta(days=window)
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[5]])
    _width(rows, 5, "Agents")
    _ids(rows, "Agents")
    statuses: list[str] = []
    short = 0
    alerts = 0
    for name, expiry_text, core_text, ethics_text, elective_text in rows:
        deficit = (
            max(0, core - _whole(core_text))
            + max(0, ethics - _whole(ethics_text))
            + max(0, elective - _whole(elective_text))
        )
        alert = _date(expiry_text) <= cutoff
        short += 1 if deficit else 0
        alerts += 1 if alert else 0
        statuses.append(name + ": " + str(deficit) + " " + ("alert" if alert else "ok"))
    return [
        *statuses,
        "Short: " + str(short),
        "Alerts: " + str(alerts),
        "Verdict: " + ("PASS" if short == 0 and alerts == 0 else "FAIL"),
    ]


def rows_gla(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[6]])
    minimum = _dec(_get(params, "min"))
    if minimum <= 0:
        _fault("FIX: the ceiling minimum must be positive.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[6]])
    _width(rows, 4, "Rooms")
    _ids(rows, "Rooms")
    above = below = 0
    for _, area_text, level, height_text in rows:
        area = _whole(area_text, 1)
        if level.lower() in {"main", "upper"} and _dec(height_text) >= minimum:
            above += area
        else:
            below += area
    total = above + below
    return [
        "Above: " + str(above),
        "Below: " + str(below),
        "Total: " + str(total),
        "Rooms: " + str(len(rows)),
        "Verdict: " + ("PASS" if above > 0 and total == sum(_whole(row[1], 1) for row in rows) else "FAIL"),
    ]


def rows_comps(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[7]])
    subject = _cents_in(_get(params, "price"))
    if subject <= 0:
        _fault("FIX: the subject price must be positive.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[7]])
    _width(rows, 6, "Comps")
    _ids(rows, "Comps")
    if not 3 <= len(rows) <= 6:
        _fault("FIX: the grid must carry three through six comparables.")
    lines: list[str] = []
    ok = True
    for name, sale_text, *adjustments in rows:
        sale = _cents_in(sale_text)
        values = [_signed(item) for item in adjustments]
        net = sum(values) * 100_000
        gross = sum(abs(item) for item in values) * 100_000
        net_pct = _pct(Decimal(net), Decimal(subject))
        gross_pct = _pct(Decimal(gross), Decimal(subject))
        if abs(net_pct) > 15 or gross_pct > 25:
            ok = False
        lines.append(name + ": net=" + _s(net_pct) + " gross=" + _s(gross_pct) + " adj=" + _money(sale + net))
    return [*lines, "Comps: " + str(len(rows)), "Verdict: " + ("PASS" if ok else "FAIL")]


def rows_gap(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[8]])
    price = _cents_in(_get(params, "price"))
    appraisal = _cents_in(_get(params, "appraisal"))
    ltv = _dec(_get(params, "ltv"))
    cap = _dec(_get(params, "cap"))
    if price <= 0 or appraisal <= 0 or not 0 < ltv <= 100 or not 0 <= cap <= 100:
        _fault("FIX: the price, appraisal, LTV and gap cap must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[8]])
    _width(rows, 2, "Funds")
    _ids(rows, "Funds")
    funds = sum(_cents_in(amount) for _, amount in rows)
    loan = int(_q(Decimal(appraisal) * ltv / 100, 0))
    gap = max(0, price - appraisal)
    gap_cap = int(_q(Decimal(price) * cap / 100, 0))
    buyer_gap = min(gap, gap_cap)
    cash_needed = price - loan
    shortfall = max(0, cash_needed - funds)
    return [
        "Loan: " + _money(loan),
        "Gap: " + _money(gap),
        "Gap_cap: " + _money(gap_cap),
        "Buyer_gap: " + _money(buyer_gap),
        "Cash_needed: " + _money(cash_needed),
        "Funds: " + _money(funds),
        "Shortfall: " + _money(shortfall),
        "Verdict: " + ("PASS" if gap <= gap_cap and shortfall == 0 else "FAIL"),
    ]


def rows_aging(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[9]])
    b1 = _whole(_get(params, "b1"), 1)
    b2 = _whole(_get(params, "b2"), 1)
    b3 = _whole(_get(params, "b3"), 1)
    if not b1 < b2 < b3:
        _fault("FIX: the aging bucket limits must increase.")
    assert brief["date"] is not None
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[9]])
    _width(rows, 3, "Charges")
    _ids(rows, "Charges")
    buckets = [0, 0, 0, 0]
    total = 0
    for _, amount_text, due_text in rows:
        amount = _whole(amount_text, 1)
        days = (brief["date"] - _date(due_text)).days
        if days < 0:
            _fault("FIX: every charge due date must fall on or before the cutoff.")
        buckets[0 if days <= b1 else 1 if days <= b2 else 2 if days <= b3 else 3] += amount
        total += amount
    return [
        "B1_cents: " + str(buckets[0]),
        "B2_cents: " + str(buckets[1]),
        "B3_cents: " + str(buckets[2]),
        "B4_cents: " + str(buckets[3]),
        "Total_cents: " + str(total),
        "Verdict: " + ("PASS" if sum(buckets) == total else "FAIL"),
    ]


def rows_arm(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[10]])
    index = _dec(_get(params, "index"))
    margin = _dec(_get(params, "margin"))
    floor = _dec(_get(params, "floor"))
    periodic = _dec(_get(params, "pcap"))
    lifetime = _dec(_get(params, "lcap"))
    if index < 0 or margin < 0 or floor < 0 or periodic <= 0 or lifetime <= 0:
        _fault("FIX: the ARM terms must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[10]])
    _width(rows, 2, "Resets")
    fully = _eighth(index + margin)
    initial = _dec(rows[0][1])
    prior = initial
    lines: list[str] = []
    binds = "none"
    for index_no, (_, prior_text) in enumerate(rows, start=1):
        if _dec(prior_text) != prior:
            _fault("FIX: every reset row must carry the chained prior rate.")
        rate = fully
        if rate > prior + periodic:
            rate = prior + periodic
            binds = "periodic"
        if rate > initial + lifetime:
            rate = initial + lifetime
            binds = "lifetime"
        if rate < floor:
            rate = floor
            binds = "floor"
        rate = _q(rate, 4)
        lines.append("R" + str(index_no) + ": " + _s(rate, 3))
        prior = rate
    verdict = "PASS" if fully >= floor and fully <= initial + lifetime else "FAIL"
    return [*lines, "Fully_indexed: " + _s(fully, 3), "Binds: " + binds, "Verdict: " + verdict]


def rows_asc842(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[11]])
    months = _whole(_get(params, "months"), 1)
    base = _cents_in(_get(params, "base"))
    bump = _dec(_get(params, "bump"))
    if base <= 0 or bump < 0:
        _fault("FIX: the base rent must be positive and the bump non-negative.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[11]])
    _width(rows, 2, "Abate")
    _ids(rows, "Abate")
    abated: set[int] = set()
    for start_text, count_text in rows:
        start = _whole(start_text, 1)
        count = _whole(count_text)
        for month in range(start, min(months, start + count - 1) + 1):
            if 1 <= month <= months:
                abated.add(month)
    total = 0
    for month in range(1, months + 1):
        if month in abated:
            continue
        years = (month - 1) // 12
        total += int(_q(Decimal(base) * (Decimal(1) + bump / 100) ** years, 0))
    straight = int(_q(Decimal(total) / months, 0))
    residual = total - straight * months
    return [
        "Term: " + str(months),
        "Cash: " + _money(total),
        "Straightline: " + _money(straight),
        "Abated: " + str(len(abated)),
        "Deferred: " + _money(residual),
        "Verdict: " + ("PASS" if abs(Decimal(residual)) <= months else "FAIL"),
    ]


def rows_collections(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[12]])
    tolerance = _whole(_get(params, "tolerance"))
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[12]])
    _width(rows, 4, "Accounts")
    _ids(rows, "Accounts")
    lines: list[str] = []
    delta_total = 0
    paid_total = 0
    bad = 0
    for name, written_text, placed_text, paid_text in rows:
        written = _whole(written_text)
        placed = _whole(placed_text)
        paid = _whole(paid_text)
        delta = placed - written
        delta_total += delta
        paid_total += paid
        if paid > written:
            bad += 1
        if abs(delta) <= tolerance and paid <= written:
            lines.append(name + ": match")
        else:
            lines.append(name + ": delta")
    verdict = "PASS" if bad == 0 and all(line.endswith("match") for line in lines) else "FAIL"
    return [*lines, "Delta_cents: " + str(delta_total), "Paid_cents: " + str(paid_total), "Verdict: " + verdict]


def rows_stop(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[13]])
    cap = _dec(_get(params, "cap"))
    share = _dec(_get(params, "share"))
    if cap < 0 or not 0 < share <= 100:
        _fault("FIX: the cap and share must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[13]])
    _width(rows, 4, "Bills")
    _ids(rows, "Bills")
    base_total = 0
    allowed_total = 0
    for _, prior_text, current_text, kind in rows:
        prior = _cents_in(prior_text)
        current = _cents_in(current_text)
        base_total += prior
        if kind.lower() == "c":
            allowed_total += min(current, int(_q(Decimal(prior) * (Decimal(1) + cap / 100), 0)))
        elif kind.lower() == "f":
            allowed_total += current
        else:
            _fault("FIX: every bill kind must be c or f.")
    excess = max(0, allowed_total - base_total)
    tenant = int(_q(Decimal(excess) * share / 100, 0))
    return [
        "Base: " + _money(base_total),
        "Allowed: " + _money(allowed_total),
        "Excess: " + _money(excess),
        "Tenant: " + _money(tenant),
        "Verdict: PASS",
    ]


def rows_commission(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[14]])
    gross = _cents_in(_get(params, "gross"))
    referral = _dec(_get(params, "referral"))
    royalty = _dec(_get(params, "royalty"))
    split = _dec(_get(params, "split"))
    flat = _cents_in(_get(params, "flat"))
    if gross <= 0 or not 0 <= referral <= 100 or not 0 <= royalty <= 100 or not 0 < split <= 100:
        _fault("FIX: the commission percentages must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[14]])
    _width(rows, 2, "Checks")
    _ids(rows, "Checks")
    checks = sum(_cents_in(amount) for _, amount in rows)
    referral_cut = int(_q(Decimal(gross) * referral / 100, 0))
    royalty_cut = int(_q(Decimal(gross - referral_cut) * royalty / 100, 0))
    split_cut = int(_q(Decimal(gross - referral_cut - royalty_cut) * (100 - split) / 100, 0))
    agent = gross - referral_cut - royalty_cut - split_cut
    net = agent - flat
    return [
        "Gross: " + _money(gross),
        "Referral_cut: " + _money(referral_cut),
        "Royalty_cut: " + _money(royalty_cut),
        "Split_cut: " + _money(split_cut),
        "Agent: " + _money(agent),
        "Net: " + _money(net),
        "Verdict: " + ("PASS" if checks == gross and net >= 0 else "FAIL"),
    ]


def _business_days(start: dt.date, end: dt.date) -> int:
    days = 0
    cursor = start
    while cursor < end:
        cursor += dt.timedelta(days=1)
        if cursor.weekday() < 5:
            days += 1
    return days


def rows_emd(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[15]])
    limit = _whole(_get(params, "limit"), 1)
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[15]])
    _width(rows, 3, "Deposits")
    _ids(rows, "Deposits")
    lines: list[str] = []
    late = 0
    for name, binding_text, receipt_text in rows:
        binding = _date(binding_text)
        receipt = _date(receipt_text)
        if receipt < binding:
            _fault("FIX: every deposit receipt must fall on or after the binding date.")
        days = _business_days(binding, receipt)
        ok = days <= limit
        late += 0 if ok else 1
        lines.append(name + ": " + str(days) + " " + ("ok" if ok else "late"))
    return [*lines, "Late: " + str(late), "Verdict: " + ("PASS" if late == 0 else "FAIL")]


def _present_value(payment: Decimal, monthly_rate: Decimal, months: int) -> Decimal:
    if monthly_rate == 0:
        return payment * months
    factor = (Decimal(1) + monthly_rate) ** months
    return payment * (factor - 1) / (factor * monthly_rate)


def _amort_payment(loan: int, rate: Decimal, months: int) -> Decimal:
    monthly = rate / 1200
    if monthly == 0:
        return Decimal(loan) / months
    factor = (Decimal(1) + monthly) ** months
    return Decimal(loan) * monthly * factor / (factor - 1)


def rows_brrrr(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[16]])
    arv = _cents_in(_get(params, "arv"))
    ltv = _dec(_get(params, "ltv"))
    dscr = _dec(_get(params, "dscr"))
    rent = _cents_in(_get(params, "rent"))
    rate = _dec(_get(params, "rate"))
    if arv <= 0 or not 0 < ltv <= 100 or dscr <= 0 or rent <= 0 or rate < 0:
        _fault("FIX: the refinance terms must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[16]])
    _width(rows, 2, "Costs")
    _ids(rows, "Costs")
    all_in = sum(_cents_in(amount) for _, amount in rows)
    arv_loan = int((Decimal(arv) * ltv / 100).to_integral_value(rounding=ROUND_FLOOR))
    payment_cap = Decimal(rent) / (dscr / 100)
    dscr_loan = int(_present_value(payment_cap, rate / 1200, 360).to_integral_value(rounding=ROUND_FLOOR))
    loan = min(arv_loan, dscr_loan)
    payment = _amort_payment(loan, rate, 360)
    cash_out = max(0, loan - all_in)
    cash_left = max(0, all_in - loan)
    annual_cf = (Decimal(rent) - payment) * 12
    coc = annual_cf * 100 / cash_left if cash_left > 0 else Decimal(0)
    return [
        "Arv_loan: " + _money(arv_loan),
        "Dscr_loan: " + _money(dscr_loan),
        "Loan: " + _money(loan),
        "Payment: " + _money(int(_q(payment, 0))),
        "Cash_out: " + _money(cash_out),
        "Cash_left: " + _money(cash_left),
        "Coc: " + _s(coc),
        "Verdict: " + ("PASS" if loan <= arv_loan and payment <= payment_cap else "FAIL"),
    ]


def rows_grossup(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[17]])
    occupancy = _dec(_get(params, "occupancy"))
    target = _dec(_get(params, "target"))
    share = _dec(_get(params, "share"))
    if not 0 < occupancy <= 100 or not 0 < target <= 100 or occupancy > target or not 0 < share <= 100:
        _fault("FIX: the occupancy, target and share must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[17]])
    _width(rows, 3, "Opex")
    _ids(rows, "Opex")
    variable = fixed = 0
    for _, amount_text, kind in rows:
        amount = _cents_in(amount_text)
        if kind.lower() == "v":
            variable += int(_q(Decimal(amount) * target / occupancy, 0))
        elif kind.lower() == "f":
            fixed += amount
        else:
            _fault("FIX: every expense kind must be v or f.")
    pool = variable + fixed
    tenant = int(_q(Decimal(pool) * share / 100, 0))
    return [
        "Variable: " + _money(variable),
        "Fixed: " + _money(fixed),
        "Pool: " + _money(pool),
        "Tenant: " + _money(tenant),
        "Verdict: PASS",
    ]


def rows_trueup(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[18]])
    share = _dec(_get(params, "share"))
    estimate = _cents_in(_get(params, "estimate"))
    months = _whole(_get(params, "months"), 1)
    if not 0 < share <= 100 or estimate < 0:
        _fault("FIX: the share and monthly estimate must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[18]])
    _width(rows, 2, "Actual")
    _ids(rows, "Actual")
    recoverable = sum(_whole(amount) for _, amount in rows)
    due = int(_q(Decimal(recoverable) * share / 100, 0))
    paid = estimate * months
    return [
        "Recoverable: " + _money(recoverable),
        "Due: " + _money(due),
        "Paid: " + _money(paid),
        "Balance: " + _money(due - paid),
        "Verdict: PASS",
    ]


def rows_capex(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[19]])
    ceiling = _cents_in(_get(params, "ceiling"))
    count = _whole(_get(params, "count"), 1)
    if ceiling <= 0:
        _fault("FIX: the safe-harbor ceiling must be positive.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[19]])
    _width(rows, 2, "Items")
    _ids(rows, "Items")
    if len(rows) != count:
        _fault("FIX: the invoice row count must equal the declared count.")
    repair = capex = capex_items = 0
    for _, cost_text in rows:
        cost = _cents_in(cost_text)
        if cost > ceiling:
            capex += cost
            capex_items += 1
        else:
            repair += cost
    return [
        "Repair: " + _money(repair),
        "Capex: " + _money(capex),
        "Total: " + _money(repair + capex),
        "Capex_items: " + str(capex_items),
        "Verdict: " + ("PASS" if repair + capex == sum(_cents_in(row[1]) for row in rows) else "FAIL"),
    ]


ROWS: dict[str, Any] = {
    TASK_IDS[0]: rows_exchange,
    TASK_IDS[1]: rows_ada,
    TASK_IDS[2]: rows_addendum,
    TASK_IDS[3]: rows_hvac,
    TASK_IDS[4]: rows_holdover,
    TASK_IDS[5]: rows_ce,
    TASK_IDS[6]: rows_gla,
    TASK_IDS[7]: rows_comps,
    TASK_IDS[8]: rows_gap,
    TASK_IDS[9]: rows_aging,
    TASK_IDS[10]: rows_arm,
    TASK_IDS[11]: rows_asc842,
    TASK_IDS[12]: rows_collections,
    TASK_IDS[13]: rows_stop,
    TASK_IDS[14]: rows_commission,
    TASK_IDS[15]: rows_emd,
    TASK_IDS[16]: rows_brrrr,
    TASK_IDS[17]: rows_grossup,
    TASK_IDS[18]: rows_trueup,
    TASK_IDS[19]: rows_capex,
}


def expected_card(text: str) -> tuple[str, list[str]]:
    brief = parse_brief(text)
    task = resolve_task(brief)
    assert brief["date"] is not None
    lines = ["Entity: " + str(brief["entity"]), "Date: " + brief["date"].isoformat(), *ROWS[task](brief)]
    grounding(brief, task, lines)
    return task, lines


def grounding(brief: dict[str, Any], task: str, lines: list[str]) -> None:
    if task not in ECHO_IDS:
        return
    blob = "\n".join(lines)
    for row in _rows(brief, ROWS_LABEL[task]):
        token = row[0]
        if not re.search(r"(?<![A-Za-z0-9])" + re.escape(token) + r"(?![A-Za-z0-9])", blob):
            _fault("FIX: the result rows must carry every copied record identifier.")


def card_digest(task_id: str, lines: list[str]) -> str:
    digest = hashlib.sha256()
    digest.update(task_id.encode("utf-8"))
    digest.update(b"\n")
    digest.update("\n".join(lines).encode("utf-8"))
    return digest.hexdigest()[:16]


def parse_output(output: str) -> tuple[str, list[str], dict[str, str]]:
    if not output.strip():
        _fault("FIX: the output is empty; print the whole card again.")
    try:
        card = json.loads(output)
    except json.JSONDecodeError:
        _fault("FIX: the output must be one JSON object.")
    if not isinstance(card, dict):
        _fault("FIX: the output must be one JSON object.")
    if not set(card) <= {"task_id", "lines", "proof"}:
        _fault("FIX: use only the task_id and lines keys.")
    if "task_id" not in card or "lines" not in card:
        _fault("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or task_id not in ROWS:
        _fault("FIX: task_id must be one of the twenty listed task IDs.")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, str) for line in lines):
        _fault("FIX: lines must be a non-empty array of strings.")
    if len(lines) < 2 or len(lines) > 16:
        _fault("FIX: lines must hold between 2 and 16 rows.")
    if "proof" in card and card["proof"] != card_digest(task_id, lines):
        _fault("FIX: the proof digest does not match the card it travels with.")
    rows: dict[str, str] = {}
    for line in lines:
        match = LABEL_RE.match(line.strip())
        if match is None:
            _fault("FIX: every output row must be written Label: value.")
        key = _norm(match.group(1))
        if key in rows:
            _fault("FIX: every output row label must appear once.")
        rows[key] = match.group(2).strip()
    if "entity" not in rows or "date" not in rows:
        _fault("FIX: copy the Entity line and the Date row from the brief.")
    return task_id, lines, rows


def check_runtime(text: str, output: str) -> list[str]:
    try:
        task, expected = expected_card(text)
    except CardFault as exc:
        return [str(exc)]
    try:
        task_id, lines, rows = parse_output(output)
    except CardFault as exc:
        return [str(exc)]
    if task_id != task:
        return ["FIX: task_id does not match the Task cue."]
    brief = parse_brief(text)
    assert brief["date"] is not None
    if rows.get("entity") != brief["entity"]:
        return ["FIX: the Entity row does not copy the brief entity."]
    if rows.get("date") != brief["date"].isoformat():
        return ["FIX: the Date row does not copy the brief date."]
    expected_rows: dict[str, tuple[str, str]] = {}
    for line in expected:
        match = LABEL_RE.match(line)
        assert match is not None
        expected_rows[_norm(match.group(1))] = (match.group(1).strip(), match.group(2).strip())
    if set(rows) != set(expected_rows):
        return ["FIX: the result row labels do not match the rule's rows."]
    for key, (label, value) in expected_rows.items():
        if rows[key] != value:
            return ["FIX: the " + label + " row does not tie out to the brief."]
    if list(lines) != expected:
        return ["FIX: the result rows do not match the rule's rows."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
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
    if card.get("task_id") != expected.get("task_id"):
        return ["FAIL: task_id does not match the expected card."]
    if list(card.get("lines") or []) != list(expected["lines"]):
        return ["FAIL: the output rows do not match the expected card."]
    task, recomputed = expected_card(str(case.get("input", "")))
    if task != expected.get("task_id") or recomputed != expected["lines"]:
        return ["FAIL: the expected card does not tie out to the brief."]
    _, lines, rows = parse_output(output)
    return GRADERS[task](rows, parse_brief(str(case.get("input", ""))), lines)


def _grade_exchange(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[0]])
    sale = _date(_get(params, "sale"))
    if rows["id_deadline"] != (sale + dt.timedelta(days=45)).isoformat():
        return ["FAIL: the identification deadline is not sale plus 45 days."]
    if rows["close_deadline"] != (sale + dt.timedelta(days=180)).isoformat():
        return ["FAIL: the closing deadline is not sale plus 180 days."]
    cash, mortgage = _out_cents(rows["cash_boot"]), _out_cents(rows["mortgage_boot"])
    total = _out_cents(rows["total_boot"])
    if cash + mortgage != total:
        return ["FAIL: cash and mortgage boot do not sum to total boot."]
    if cash != max(0, _cents_in(_get(params, "equity")) - (_cents_in(_get(params, "price")) - _cents_in(_get(params, "loan")))):
        return ["FAIL: cash boot does not follow equity less reinvested equity."]
    if mortgage != max(0, _cents_in(_get(params, "debt")) - _cents_in(_get(params, "loan"))):
        return ["FAIL: mortgage boot does not follow debt relieved less new loan."]
    return []


def _grade_ada(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    units, stalls = int(rows["units"]), int(rows["parking"])
    if int(rows["mobility_req"]) != _ceil_pct(units, Decimal(5)):
        return ["FAIL: the mobility unit minimum does not follow the 5 percent rule."]
    if int(rows["sensory_req"]) != _ceil_pct(units, Decimal(2)):
        return ["FAIL: the sensory unit minimum does not follow the 2 percent rule."]
    if int(rows["van_req"]) != _van_required(stalls):
        return ["FAIL: the van stall minimum does not follow the ADA table."]
    ok = int(rows["mobility_have"]) >= int(rows["mobility_req"]) and int(rows["sensory_have"]) >= int(rows["sensory_req"]) and int(rows["van_have"]) >= int(rows["van_req"])
    if rows["verdict"] != ("PASS" if ok else "FAIL"):
        return ["FAIL: the verdict does not follow the accessibility counts."]
    return []


def _grade_addendum(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    tolerance = _whole(_get(_pairs(brief, PARAM_LABEL[TASK_IDS[2]]), "tolerance"))
    delta = 0
    for row in _rows(brief, ROWS_LABEL[TASK_IDS[2]]):
        name, addendum_text, ledger_text = row
        got = _cents_in(ledger_text) - _cents_in(addendum_text)
        delta += got
        want = "match" if abs(got) <= tolerance else "short" if got < 0 else "over"
        if rows.get(_norm(name)) != want:
            return ["FAIL: a fee status does not follow the addendum and ledger amounts."]
    if int(rows["delta_cents"]) != delta:
        return ["FAIL: the delta does not sum the ledger less addendum amounts."]
    return []


def _grade_hvac(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[3]])
    increment = _whole(_get(params, "min"), 1)
    rate = _dec(_get(params, "rate"))
    minutes = int(rows["minutes"])
    hours = _dec(rows["hours"])
    if Decimal(int(hours)) != hours or int(hours) % increment != 0:
        return ["FAIL: billable hours must be whole increments."]
    if hours * rate != _dec(rows["billed"]):
        return ["FAIL: the billed amount does not equal hours times the rate."]
    if minutes < 0:
        return ["FAIL: the overtime minutes must not be negative."]
    return []


def _grade_holdover(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[4]])
    expires = _date(_get(params, "expires"))
    days = _whole(_get(params, "days"), 1)
    if rows["protected_through"] != (expires + dt.timedelta(days=days)).isoformat():
        return ["FAIL: the protection window does not add the holdover days."]
    protected = sum(1 for key, value in rows.items() if value == "yes")
    if protected != int(rows["protected"]):
        return ["FAIL: the protected count does not match the yes rows."]
    return []


def _grade_ce(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[5]])
    core, ethics, elective = _whole(_get(params, "core")), _whole(_get(params, "ethics")), _whole(_get(params, "elective"))
    window = _whole(_get(params, "window"))
    assert brief["date"] is not None
    cutoff = brief["date"] + dt.timedelta(days=window)
    short = alerts = 0
    for name, expiry_text, core_text, ethics_text, elective_text in _rows(brief, ROWS_LABEL[TASK_IDS[5]]):
        deficit = max(0, core - int(core_text)) + max(0, ethics - int(ethics_text)) + max(0, elective - int(elective_text))
        alert = "alert" if _date(expiry_text) <= cutoff else "ok"
        if rows.get(_norm(name)) != str(deficit) + " " + alert:
            return ["FAIL: an agent row does not follow the CE deficit and expiry window."]
        short += 1 if deficit else 0
        alerts += 1 if alert == "alert" else 0
    if int(rows["short"]) != short or int(rows["alerts"]) != alerts:
        return ["FAIL: the short and alert counts do not match the agent rows."]
    return []


def _grade_gla(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    minimum = _dec(_get(_pairs(brief, PARAM_LABEL[TASK_IDS[6]]), "min"))
    above = below = 0
    for _, area_text, level, height_text in _rows(brief, ROWS_LABEL[TASK_IDS[6]]):
        area = int(area_text)
        if level.lower() in {"main", "upper"} and _dec(height_text) >= minimum:
            above += area
        else:
            below += area
    if int(rows["above"]) != above or int(rows["below"]) != below:
        return ["FAIL: the GLA split does not follow the level and ceiling rule."]
    if int(rows["total"]) != above + below:
        return ["FAIL: above and below grade areas do not sum to the total."]
    return []


def _grade_comps(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    subject = _cents_in(_get(_pairs(brief, PARAM_LABEL[TASK_IDS[7]]), "price"))
    ok = True
    for name, sale_text, *adjustments in _rows(brief, ROWS_LABEL[TASK_IDS[7]]):
        values = [_signed(item) for item in adjustments]
        net = sum(values) * 100_000
        gross = sum(abs(item) for item in values) * 100_000
        want = "net=" + _s(_pct(Decimal(net), Decimal(subject))) + " gross=" + _s(_pct(Decimal(gross), Decimal(subject))) + " adj=" + _money(_cents_in(sale_text) + net)
        if rows.get(_norm(name)) != want:
            return ["FAIL: a comparable row does not follow the net, gross and adjusted math."]
        if abs(_pct(Decimal(net), Decimal(subject))) > 15 or _pct(Decimal(gross), Decimal(subject)) > 25:
            ok = False
    if rows["verdict"] != ("PASS" if ok else "FAIL"):
        return ["FAIL: the verdict does not follow the net 15 and gross 25 guidelines."]
    return []


def _grade_gap(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[8]])
    price = _cents_in(_get(params, "price"))
    appraisal = _cents_in(_get(params, "appraisal"))
    loan = int(_q(Decimal(appraisal) * _dec(_get(params, "ltv")) / 100, 0))
    if _out_cents(rows["loan"]) != loan:
        return ["FAIL: the revised loan does not follow the appraisal and LTV."]
    if _out_cents(rows["cash_needed"]) != price - loan:
        return ["FAIL: the cash needed does not equal price less loan."]
    gap = max(0, price - appraisal)
    if _out_cents(rows["gap"]) != gap:
        return ["FAIL: the gap does not equal price less appraisal."]
    if _out_cents(rows["buyer_gap"]) != min(gap, int(_q(Decimal(price) * _dec(_get(params, "cap")) / 100, 0))):
        return ["FAIL: the buyer gap does not respect the contractual cap."]
    return []


def _grade_aging(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[9]])
    limits = [_whole(_get(params, key), 1) for key in ("b1", "b2", "b3")]
    assert brief["date"] is not None
    buckets = [0, 0, 0, 0]
    for _, amount_text, due_text in _rows(brief, ROWS_LABEL[TASK_IDS[9]]):
        days = (brief["date"] - _date(due_text)).days
        index = 0 if days <= limits[0] else 1 if days <= limits[1] else 2 if days <= limits[2] else 3
        buckets[index] += int(amount_text)
    got = [int(rows["b1_cents"]), int(rows["b2_cents"]), int(rows["b3_cents"]), int(rows["b4_cents"])]
    if got != buckets:
        return ["FAIL: the aging buckets do not follow the days past due limits."]
    if sum(got) != int(rows["total_cents"]):
        return ["FAIL: the aging buckets do not sum to the tenant AR total."]
    return []


def _grade_arm(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[10]])
    fully = _eighth(_dec(_get(params, "index")) + _dec(_get(params, "margin")))
    if _dec(rows["fully_indexed"]) != _q(fully, 4):
        return ["FAIL: the fully indexed rate does not round to the nearest eighth."]
    floor = _dec(_get(params, "floor"))
    lifetime_ceiling = _dec(_rows(brief, ROWS_LABEL[TASK_IDS[10]])[0][1]) + _dec(_get(params, "lcap"))
    for key, value in rows.items():
        if key.startswith("r") and key[1:].isdigit():
            rate = _dec(value)
            if rate < floor or rate > lifetime_ceiling:
                return ["FAIL: a reset rate breached the floor or the lifetime cap."]
    return []


def _grade_asc842(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    months = int(rows["term"])
    cash = _out_cents(rows["cash"])
    straight = _out_cents(rows["straightline"])
    if abs(cash - straight * months) > months:
        return ["FAIL: the cash rent does not tie to the straight-line schedule."]
    if int(rows["abated"]) > months:
        return ["FAIL: abated months exceed the lease term."]
    return []


def _grade_collections(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    tolerance = _whole(_get(_pairs(brief, PARAM_LABEL[TASK_IDS[12]]), "tolerance"))
    delta = 0
    bad = 0
    for name, written_text, placed_text, paid_text in _rows(brief, ROWS_LABEL[TASK_IDS[12]]):
        written, placed, paid = int(written_text), int(placed_text), int(paid_text)
        delta += placed - written
        match = abs(placed - written) <= tolerance and paid <= written
        bad += 0 if match else 1
        if rows.get(_norm(name)) != ("match" if match else "delta"):
            return ["FAIL: an account status does not follow the placement parity."]
    if int(rows["delta_cents"]) != delta:
        return ["FAIL: the delta does not sum the placement less write-off balances."]
    if rows["verdict"] != ("PASS" if bad == 0 else "FAIL"):
        return ["FAIL: the verdict does not follow the placement parity."]
    return []


def _grade_stop(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[13]])
    cap = _dec(_get(params, "cap"))
    base = allowed = 0
    for _, prior_text, current_text, kind in _rows(brief, ROWS_LABEL[TASK_IDS[13]]):
        prior, current = _cents_in(prior_text), _cents_in(current_text)
        base += prior
        allowed += min(current, int(_q(Decimal(prior) * (Decimal(1) + cap / 100), 0))) if kind.lower() == "c" else current
    if _out_cents(rows["base"]) != base or _out_cents(rows["allowed"]) != allowed:
        return ["FAIL: the stop totals do not follow the bill ledger and cap."]
    excess = max(0, allowed - base)
    if _out_cents(rows["excess"]) != excess:
        return ["FAIL: the excess does not equal allowed less base year."]
    if _out_cents(rows["tenant"]) != int(_q(Decimal(excess) * _dec(_get(params, "share")) / 100, 0)):
        return ["FAIL: the tenant pass-through does not apply the pro-rata share."]
    return []


def _grade_commission(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[14]])
    gross = _cents_in(_get(params, "gross"))
    referral = int(_q(Decimal(gross) * _dec(_get(params, "referral")) / 100, 0))
    royalty = int(_q(Decimal(gross - referral) * _dec(_get(params, "royalty")) / 100, 0))
    split_cut = int(_q(Decimal(gross - referral - royalty) * (100 - _dec(_get(params, "split"))) / 100, 0))
    agent = gross - referral - royalty - split_cut
    if _out_cents(rows["agent"]) != agent:
        return ["FAIL: the agent share does not follow the commission waterfall."]
    if _out_cents(rows["net"]) != agent - _cents_in(_get(params, "flat")):
        return ["FAIL: the net payout does not subtract the flat fee."]
    return []


def _grade_emd(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    limit = _whole(_get(_pairs(brief, PARAM_LABEL[TASK_IDS[15]]), "limit"), 1)
    late = 0
    for name, binding_text, receipt_text in _rows(brief, ROWS_LABEL[TASK_IDS[15]]):
        days = _business_days(_date(binding_text), _date(receipt_text))
        if rows.get(_norm(name)) != str(days) + " " + ("ok" if days <= limit else "late"):
            return ["FAIL: a deposit row does not follow the business-day count."]
        late += 0 if days <= limit else 1
    if int(rows["late"]) != late:
        return ["FAIL: the late count does not match the deposit rows."]
    return []


def _grade_brrrr(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[16]])
    arv = _cents_in(_get(params, "arv"))
    ltv = _dec(_get(params, "ltv"))
    arv_loan = int((Decimal(arv) * ltv / 100).to_integral_value(rounding=ROUND_FLOOR))
    if _out_cents(rows["arv_loan"]) != arv_loan:
        return ["FAIL: the ARV loan does not follow the refinance LTV."]
    if _out_cents(rows["loan"]) > arv_loan:
        return ["FAIL: the chosen loan exceeds the ARV LTV ceiling."]
    rent = _cents_in(_get(params, "rent"))
    payment = _out_cents(rows["payment"])
    if Decimal(payment) * _dec(_get(params, "dscr")) > Decimal(rent) * 100:
        return ["FAIL: the chosen loan breaches the DSCR floor."]
    all_in = sum(_cents_in(amount) for _, amount in _rows(brief, ROWS_LABEL[TASK_IDS[16]]))
    loan = _out_cents(rows["loan"])
    if _out_cents(rows["cash_out"]) != max(0, loan - all_in) or _out_cents(rows["cash_left"]) != max(0, all_in - loan):
        return ["FAIL: cash out and cash left do not follow loan less all-in cost."]
    return []


def _grade_grossup(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[17]])
    occupancy, target = _dec(_get(params, "occupancy")), _dec(_get(params, "target"))
    variable = fixed = 0
    for _, amount_text, kind in _rows(brief, ROWS_LABEL[TASK_IDS[17]]):
        amount = _cents_in(amount_text)
        if kind.lower() == "v":
            variable += int(_q(Decimal(amount) * target / occupancy, 0))
        else:
            fixed += amount
    if _out_cents(rows["variable"]) != variable or _out_cents(rows["fixed"]) != fixed:
        return ["FAIL: the gross-up split does not follow the occupancy and expense kind."]
    pool = variable + fixed
    if _out_cents(rows["pool"]) != pool:
        return ["FAIL: the CAM pool does not sum the grossed and fixed expenses."]
    if _out_cents(rows["tenant"]) != int(_q(Decimal(pool) * _dec(_get(params, "share")) / 100, 0)):
        return ["FAIL: the tenant share does not apply the pro-rata percent."]
    return []


def _grade_trueup(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[18]])
    recoverable = sum(int(row[1]) for row in _rows(brief, ROWS_LABEL[TASK_IDS[18]]))
    due = int(_q(Decimal(recoverable) * _dec(_get(params, "share")) / 100, 0))
    paid = _cents_in(_get(params, "estimate")) * _whole(_get(params, "months"), 1)
    if _out_cents(rows["recoverable"]) != recoverable or _out_cents(rows["due"]) != due:
        return ["FAIL: the recoverable total and tenant due do not follow the ledger."]
    if _out_cents(rows["paid"]) != paid:
        return ["FAIL: the paid total does not follow the monthly estimate."]
    if _out_cents(rows["balance"]) != due - paid:
        return ["FAIL: the true-up balance does not equal due less paid."]
    return []


def _grade_capex(rows: dict[str, str], brief: dict[str, Any], lines: list[str]) -> list[str]:
    ceiling = _cents_in(_get(_pairs(brief, PARAM_LABEL[TASK_IDS[19]]), "ceiling"))
    repair = capex = items = 0
    for _, cost_text in _rows(brief, ROWS_LABEL[TASK_IDS[19]]):
        cost = _cents_in(cost_text)
        if cost > ceiling:
            capex += cost
            items += 1
        else:
            repair += cost
    if _out_cents(rows["repair"]) != repair or _out_cents(rows["capex"]) != capex:
        return ["FAIL: the repair and capex subtotals do not follow the safe-harbor ceiling."]
    if int(rows["capex_items"]) != items:
        return ["FAIL: the capex item count does not follow the ceiling."]
    if _out_cents(rows["total"]) != repair + capex:
        return ["FAIL: repair and capex subtotals do not sum to the invoice total."]
    return []


GRADERS: dict[str, Any] = {
    TASK_IDS[0]: _grade_exchange,
    TASK_IDS[1]: _grade_ada,
    TASK_IDS[2]: _grade_addendum,
    TASK_IDS[3]: _grade_hvac,
    TASK_IDS[4]: _grade_holdover,
    TASK_IDS[5]: _grade_ce,
    TASK_IDS[6]: _grade_gla,
    TASK_IDS[7]: _grade_comps,
    TASK_IDS[8]: _grade_gap,
    TASK_IDS[9]: _grade_aging,
    TASK_IDS[10]: _grade_arm,
    TASK_IDS[11]: _grade_asc842,
    TASK_IDS[12]: _grade_collections,
    TASK_IDS[13]: _grade_stop,
    TASK_IDS[14]: _grade_commission,
    TASK_IDS[15]: _grade_emd,
    TASK_IDS[16]: _grade_brrrr,
    TASK_IDS[17]: _grade_grossup,
    TASK_IDS[18]: _grade_trueup,
    TASK_IDS[19]: _grade_capex,
}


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
        print("FIX: the checker could not read the case or the output file.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except CardFault as exc:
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
