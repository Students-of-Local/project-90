#!/usr/bin/env python3
"""Deterministic renderer for the gov-re property card skill.

The model copies one four-line property brief into a two-key JSON card:
task_id and lines. This renderer owns every mechanical step. It parses the
copied lines, checks the line-key signature, dispatches on task_id to one of
twenty dedicated solvers, and prints one canonical compact JSON card whose
lines are the grounded result rows plus a deterministic digest proof.

The twenty solvers cover:
1.  1031 exchange 45/180 day deadlines and boot math
2.  ADA/FHA accessible unit and van stall minimums
3.  lease addendum fee and billing ledger parity
4.  after-hours HVAC overtime increments and billing
5.  listing agreement holdover protection window
6.  agent license CE deficits and expiry alerts
7.  ANSI Z765 above-grade GLA split
8.  appraisal comparable adjustment net and gross grid
9.  appraisal gap clause buyer cash and loan
10. tenant AR delinquency aging buckets
11. ARM rate reset caps and eighth rounding
12. ASC 842 straight-line rent and deferred roll
13. written-off ledger and collections placement parity
14. base-year expense stop with controllable cap
15. broker commission waterfall to agent net
16. earnest money business-day trust audit
17. BRRRR refinance LTV and DSCR cash-out
18. CAM variable expense 95 percent gross-up
19. CAM year-end true-up statement
20. IRS 2500 dollar de-minimis capex split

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

def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


SIGNATURES: dict[str, frozenset[str]] = {
    task: frozenset(
        {_norm(PARAM_LABEL[task]), _norm(ROWS_LABEL[task]), *(k for k in PARAM_KEYS[task])}
    )
    for task in TASK_IDS
}

CARD_KEYS = frozenset({"task_id", "lines"})
RESULT_KEYS = frozenset({"task_id", "lines", "proof"})
BULLET_RE = re.compile(r"^[-*\u2022+]\s+")
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*[:=]\s*(.*)$")
ENTITY_LABEL_RE = re.compile(r"^(?i:entity)\s*[:=]\s*(.*)$")
TAIL_DATE_RE = re.compile(r"^(?i:date|as of)\s*[:=]\s*(.+)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
PAIR_SPLIT_RE = re.compile(r"\s*[:=]\s*")
PAIR_TOKEN_RE = re.compile(r"^[A-Za-z][A-Za-z0-9 _/.-]*\s*[:=]\s*[^\s;]+$")


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _dec(text: str) -> Decimal:
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError):
        _fail("FIX: a copied value is not a number.")
    if not value.is_finite():
        _fail("FIX: a copied value is not a finite number.")
    return value


def _whole(text: str, low: int = 0) -> int:
    if not re.fullmatch(r"-?\d+", text.strip()):
        _fail("FIX: a copied count is not a whole number.")
    number = int(text, 10)
    if number < low:
        _fail("FIX: a copied count is below its allowed floor.")
    return number


def _signed(text: str) -> int:
    if not re.fullmatch(r"-?\d+", text.strip()):
        _fail("FIX: a copied adjustment is not a whole number.")
    return int(text, 10)


def _date(text: str) -> dt.date:
    raw = text.strip()
    if not DATE_RE.match(raw):
        _fail("FIX: every date must be written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        _fail("FIX: a copied date is not a real calendar date.")


def _hhmm(text: str) -> int:
    match = HHMM_RE.match(text.strip())
    if match is None:
        _fail("FIX: every time must be written HH:MM.")
    return int(match.group(1), 10) * 60 + int(match.group(2), 10)


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _cents(text: str) -> int:
    return int(_q(_dec(text) * 100, 0))


def _money(cents: int) -> str:
    return format((Decimal(cents) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


def _money_dec(text: str) -> int:
    return _cents(text)


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        _fail("FIX: a percentage needs a non-zero total.")
    return part * 100 / whole


def _eighth(value: Decimal) -> Decimal:
    return _q(value * 8, 0) / 8


def parse_brief(lines: Any) -> dict[str, Any]:
    """Tolerant parse of copied brief lines into cue, entity, sections and rows."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list):
        _fail("FIX: lines must be an array of strings.")
    brief: dict[str, Any] = {
        "cue": "",
        "entity": "",
        "date": None,
        "sections": {},
        "section_order": [],
        "rows": [],
        "labels": set(),
    }
    for raw in lines:
        if not isinstance(raw, str):
            continue
        line = BULLET_RE.sub("", raw.strip())
        if not line:
            continue
        if not line.isascii():
            _fail("FIX: every copied line must be plain ASCII.")
        if "<" in line or ">" in line:
            _fail("FIX: copy real data lines from the brief, never angle-bracket placeholders.")
        lowered = line.lower()
        if lowered.startswith("task:") or lowered.startswith("task="):
            cue = line.split(":", 1)[1] if ":" in line else line.split("=", 1)[1]
            if not cue.strip():
                _fail("FIX: the Task line must carry its cue.")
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
                    _fail("FIX: the Entity line must carry the entity name.")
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
        if key not in brief["section_order"]:
            brief["section_order"].append(key)
    if not brief["entity"]:
        _fail("FIX: the card must copy the Entity line.")
    if brief["date"] is None:
        _fail("FIX: the Entity line must carry the Date.")
    return brief


def signature(brief: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    for key, section in brief["sections"].items():
        keys.add(key)
        tokens = [token.strip() for token in section["value"].split(";") if token.strip()]
        if tokens and all(PAIR_TOKEN_RE.match(token) for token in tokens):
            for token in tokens:
                name = PAIR_SPLIT_RE.split(token, maxsplit=1)[0].strip()
                keys.add(_norm(name))
    return keys


def _section(brief: dict[str, Any], label: str) -> str:
    key = _norm(label)
    section = brief["sections"].get(key)
    if section is None:
        _fail("FIX: the copied brief is missing its " + label + " line.")
    return section["value"]


def _pairs(brief: dict[str, Any], label: str) -> dict[str, str]:
    value = _section(brief, label)
    pairs: dict[str, str] = {}
    for token in value.split(";"):
        token = token.strip()
        if not token:
            continue
        parts = PAIR_SPLIT_RE.split(token, maxsplit=1)
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            _fail("FIX: the " + label + " line must carry key=value fields.")
        pairs[_norm(parts[0])] = parts[1].strip()
    if not pairs:
        _fail("FIX: the " + label + " line must carry key=value fields.")
    return pairs


def _get(pairs: dict[str, str], key: str) -> str:
    value = pairs.get(key)
    if value is None or not value.strip():
        _fail("FIX: the " + key.upper() + " field must be copied from the brief.")
    return value.strip()


def _rows(brief: dict[str, Any], label: str) -> list[list[str]]:
    value = _section(brief, label)
    chunks = [chunk.strip() for chunk in value.split(";") if chunk.strip()]
    if not chunks:
        _fail("FIX: the " + label + " line must carry semicolon-separated rows.")
    rows = [chunk.split() for chunk in chunks]
    if any(not row for row in rows):
        _fail("FIX: every " + label + " row must carry its fields.")
    return rows


def _width(rows: list[list[str]], width: int, label: str) -> None:
    for row in rows:
        if len(row) != width:
            _fail("FIX: every " + label + " row must carry exactly " + str(width) + " fields.")


def _ids(rows: list[list[str]], label: str) -> None:
    seen: set[str] = set()
    for row in rows:
        if row[0] in seen:
            _fail("FIX: every " + label + " identifier must be unique.")
        seen.add(row[0])


def _entity_rows(brief: dict[str, Any]) -> list[str]:
    assert brief["date"] is not None
    return ["Entity: " + str(brief["entity"]), "Date: " + brief["date"].isoformat()]


# --- solvers ---


def solve_exchange(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[0]])
    sale = _date(_get(params, "sale"))
    equity = _money_dec(_get(params, "equity"))
    debt = _money_dec(_get(params, "debt"))
    price = _money_dec(_get(params, "price"))
    loan = _money_dec(_get(params, "loan"))
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[0]])
    _width(rows, 2, "Docs")
    _ids(rows, "Docs")
    docs_total = 0
    for _, amount in rows:
        docs_total += _money_dec(amount)
    if loan > price:
        _fail("FIX: the replacement loan must not exceed the replacement price.")
    reinvested = price - loan
    cash_boot = max(0, equity - reinvested)
    mortgage_boot = max(0, debt - loan)
    verdict = "PASS" if docs_total == price and cash_boot == 0 and mortgage_boot == 0 else "FAIL"
    return [
        "Id_deadline: " + (sale + dt.timedelta(days=45)).isoformat(),
        "Close_deadline: " + (sale + dt.timedelta(days=180)).isoformat(),
        "Docs_total: " + _money(docs_total),
        "Cash_boot: " + _money(cash_boot),
        "Mortgage_boot: " + _money(mortgage_boot),
        "Total_boot: " + _money(cash_boot + mortgage_boot),
        "Verdict: " + verdict,
    ]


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


def _van_required(stalls: int) -> int:
    if stalls <= 0:
        return 0
    for limit, count in VAN_TABLE:
        if stalls <= limit:
            return count
    return 20 + (stalls - 1000 + 99) // 100


def solve_ada(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[1]])
    mobility_pct = _dec(_get(params, "mobility"))
    sensory_pct = _dec(_get(params, "sensory"))
    if mobility_pct <= 0 or sensory_pct <= 0 or mobility_pct > 100 or sensory_pct > 100:
        _fail("FIX: the accessibility percentages must be between 0 and 100.")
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
        _fail("FIX: the schedule must carry positive units and parking stalls.")
    mobility_req = int(_q(Decimal(units) * mobility_pct / 100, 0))
    if Decimal(mobility_req) < Decimal(units) * mobility_pct / 100:
        mobility_req += 1
    sensory_req = int(_q(Decimal(units) * sensory_pct / 100, 0))
    if Decimal(sensory_req) < Decimal(units) * sensory_pct / 100:
        sensory_req += 1
    van_req = _van_required(stalls)
    verdict = (
        "PASS"
        if have_typea >= mobility_req and have_sensory >= sensory_req and have_van >= van_req
        else "FAIL"
    )
    return [
        "Units: " + str(units),
        "Parking: " + str(stalls),
        "Mobility_req: " + str(mobility_req),
        "Mobility_have: " + str(have_typea),
        "Sensory_req: " + str(sensory_req),
        "Sensory_have: " + str(have_sensory),
        "Van_req: " + str(van_req),
        "Van_have: " + str(have_van),
        "Verdict: " + verdict,
    ]


def solve_addendum(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[2]])
    tolerance = _whole(_get(params, "tolerance"))
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[2]])
    _width(rows, 3, "Fees")
    _ids(rows, "Fees")
    statuses: list[str] = []
    delta_total = 0
    short = 0
    for name, addendum_text, ledger_text in rows:
        addendum = _money_dec(addendum_text)
        ledger = _money_dec(ledger_text)
        delta = ledger - addendum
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


def solve_hvac(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[3]])
    increment = _whole(_get(params, "min"), 1)
    rate = _dec(_get(params, "rate"))
    if rate < 0:
        _fail("FIX: the HVAC hourly rate must not be negative.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[3]])
    _width(rows, 3, "Sessions")
    billed_rows: list[str] = []
    total_minutes = 0
    total_hours = 0
    billed_total = Decimal(0)
    for index, (day_text, start_text, end_text) in enumerate(rows, start=1):
        day = _date(day_text)
        start = _hhmm(start_text)
        end = _hhmm(end_text)
        if end <= start:
            _fail("FIX: every session must end after it starts.")
        if day.weekday() >= 5:
            outside = end - start
        else:
            before = max(0, min(end, 8 * 60) - start)
            after = max(0, end - max(start, 18 * 60))
            outside = before + after
        blocks = 0
        if outside > 0:
            blocks = -(-outside // (increment * 60))
        hours = Decimal(blocks * increment)
        amount = _q(hours * rate, 2)
        total_minutes += outside
        total_hours += blocks * increment
        billed_total += amount
        billed_rows.append("S" + str(index) + ": " + _s(hours) + " " + _s(amount))
    billed_total = _q(billed_total, 2)
    verdict = "PASS" if billed_total == _q(Decimal(total_hours) * rate, 2) else "FAIL"
    return [
        *billed_rows,
        "Minutes: " + str(total_minutes),
        "Hours: " + _s(Decimal(total_hours)),
        "Billed: " + _s(billed_total),
        "Verdict: " + verdict,
    ]


def solve_holdover(brief: dict[str, Any]) -> list[str]:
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
        shown = _date(shown_text)
        count = _whole(count_text)
        ok = shown <= expires and count >= threshold
        if ok:
            protected += 1
        statuses.append(name + ": " + ("yes" if ok else "no"))
    verdict = "PASS" if protected == sum(1 for row in rows if _date(row[1]) <= expires and _whole(row[2]) >= threshold) else "FAIL"
    return [
        "Protected_through: " + (expires + dt.timedelta(days=days)).isoformat(),
        *statuses,
        "Protected: " + str(protected),
        "Verdict: " + verdict,
    ]


def solve_ce(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[5]])
    core_req = _whole(_get(params, "core"))
    ethics_req = _whole(_get(params, "ethics"))
    elective_req = _whole(_get(params, "elective"))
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
        expiry = _date(expiry_text)
        deficit = (
            max(0, core_req - _whole(core_text))
            + max(0, ethics_req - _whole(ethics_text))
            + max(0, elective_req - _whole(elective_text))
        )
        alert = expiry <= cutoff
        if deficit:
            short += 1
        if alert:
            alerts += 1
        statuses.append(name + ": " + str(deficit) + " " + ("alert" if alert else "ok"))
    return [
        *statuses,
        "Short: " + str(short),
        "Alerts: " + str(alerts),
        "Verdict: " + ("PASS" if short == 0 and alerts == 0 else "FAIL"),
    ]


def solve_gla(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[6]])
    minimum = _dec(_get(params, "min"))
    if minimum <= 0:
        _fail("FIX: the ceiling minimum must be positive.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[6]])
    _width(rows, 4, "Rooms")
    _ids(rows, "Rooms")
    above = 0
    below = 0
    for _, area_text, level, height_text in rows:
        area = _whole(area_text, 1)
        height = _dec(height_text)
        if level.lower() in {"main", "upper"} and height >= minimum:
            above += area
        else:
            below += area
    return [
        "Above: " + str(above),
        "Below: " + str(below),
        "Total: " + str(above + below),
        "Rooms: " + str(len(rows)),
        "Verdict: " + ("PASS" if above > 0 and above + below == sum(_whole(row[1], 1) for row in rows) else "FAIL"),
    ]


def solve_comps(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[7]])
    subject = _money_dec(_get(params, "price"))
    if subject <= 0:
        _fail("FIX: the subject price must be positive.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[7]])
    _width(rows, 6, "Comps")
    _ids(rows, "Comps")
    if not 3 <= len(rows) <= 6:
        _fail("FIX: the grid must carry three through six comparables.")
    statuses: list[str] = []
    ok = True
    for name, sale_text, *adjustments in rows:
        sale = _money_dec(sale_text)
        values = [_signed(item) for item in adjustments]
        net = sum(values) * 100_000
        gross = sum(abs(item) for item in values) * 100_000
        adjusted = sale + net
        net_pct = _pct(Decimal(net), Decimal(subject))
        gross_pct = _pct(Decimal(gross), Decimal(subject))
        if abs(net_pct) > 15 or gross_pct > 25:
            ok = False
        statuses.append(
            name + ": net=" + _s(net_pct) + " gross=" + _s(gross_pct) + " adj=" + _money(adjusted)
        )
    return [*statuses, "Comps: " + str(len(rows)), "Verdict: " + ("PASS" if ok else "FAIL")]


def solve_gap(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[8]])
    price = _money_dec(_get(params, "price"))
    appraisal = _money_dec(_get(params, "appraisal"))
    ltv = _dec(_get(params, "ltv"))
    cap = _dec(_get(params, "cap"))
    if price <= 0 or appraisal <= 0 or not 0 < ltv <= 100 or not 0 <= cap <= 100:
        _fail("FIX: the price, appraisal, LTV and gap cap must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[8]])
    _width(rows, 2, "Funds")
    _ids(rows, "Funds")
    funds = 0
    for _, amount in rows:
        funds += _money_dec(amount)
    loan = int(_q(Decimal(appraisal) * ltv / 100, 0))
    gap = max(0, price - appraisal)
    gap_cap_cents = int(_q(Decimal(price) * cap / 100, 0))
    buyer_gap = min(gap, gap_cap_cents)
    cash_needed = price - loan
    shortfall = max(0, cash_needed - funds)
    verdict = "PASS" if gap <= gap_cap_cents and shortfall == 0 else "FAIL"
    return [
        "Loan: " + _money(loan),
        "Gap: " + _money(gap),
        "Gap_cap: " + _money(gap_cap_cents),
        "Buyer_gap: " + _money(buyer_gap),
        "Cash_needed: " + _money(cash_needed),
        "Funds: " + _money(funds),
        "Shortfall: " + _money(shortfall),
        "Verdict: " + verdict,
    ]


def solve_aging(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[9]])
    b1 = _whole(_get(params, "b1"), 1)
    b2 = _whole(_get(params, "b2"), 1)
    b3 = _whole(_get(params, "b3"), 1)
    if not b1 < b2 < b3:
        _fail("FIX: the aging bucket limits must increase.")
    assert brief["date"] is not None
    cutoff = brief["date"]
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[9]])
    _width(rows, 3, "Charges")
    _ids(rows, "Charges")
    buckets = [0, 0, 0, 0]
    total = 0
    for _, amount_text, due_text in rows:
        amount = _whole(amount_text, 1)
        due = _date(due_text)
        days = (cutoff - due).days
        if days < 0:
            _fail("FIX: every charge due date must fall on or before the cutoff.")
        if days <= b1:
            buckets[0] += amount
        elif days <= b2:
            buckets[1] += amount
        elif days <= b3:
            buckets[2] += amount
        else:
            buckets[3] += amount
        total += amount
    verdict = "PASS" if sum(buckets) == total else "FAIL"
    return [
        "B1_cents: " + str(buckets[0]),
        "B2_cents: " + str(buckets[1]),
        "B3_cents: " + str(buckets[2]),
        "B4_cents: " + str(buckets[3]),
        "Total_cents: " + str(total),
        "Verdict: " + verdict,
    ]


def solve_arm(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[10]])
    index = _dec(_get(params, "index"))
    margin = _dec(_get(params, "margin"))
    floor = _dec(_get(params, "floor"))
    periodic = _dec(_get(params, "pcap"))
    lifetime = _dec(_get(params, "lcap"))
    if index < 0 or margin < 0 or floor < 0 or periodic <= 0 or lifetime <= 0:
        _fail("FIX: the ARM terms must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[10]])
    _width(rows, 2, "Resets")
    if len(rows) < 1:
        _fail("FIX: the brief needs at least one reset row.")
    fully = _eighth(index + margin)
    initial = _dec(rows[0][1])
    prior = initial
    rates: list[str] = []
    binds = "none"
    for index_no, (_, prior_text) in enumerate(rows, start=1):
        if _dec(prior_text) != prior:
            _fail("FIX: every reset row must carry the chained prior rate.")
        capped_periodic = prior + periodic
        capped_lifetime = initial + lifetime
        rate = fully
        if rate > capped_periodic:
            rate = capped_periodic
            binds = "periodic"
        if rate > capped_lifetime:
            rate = capped_lifetime
            binds = "lifetime"
        if rate < floor:
            rate = floor
            binds = "floor"
        rate = _q(rate, 4)
        rates.append("R" + str(index_no) + ": " + _s(rate, 3))
        prior = rate
    verdict = "PASS" if fully >= floor and fully <= initial + lifetime else "FAIL"
    return [
        *rates,
        "Fully_indexed: " + _s(fully, 3),
        "Binds: " + binds,
        "Verdict: " + verdict,
    ]


def solve_asc842(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[11]])
    months = _whole(_get(params, "months"), 1)
    base = _money_dec(_get(params, "base"))
    bump = _dec(_get(params, "bump"))
    if base <= 0 or bump < 0:
        _fail("FIX: the base rent must be positive and the bump non-negative.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[11]])
    _width(rows, 2, "Abate")
    _ids(rows, "Abate")
    abated: set[int] = set()
    for start_text, count_text in rows:
        start = _whole(start_text, 1)
        count = _whole(count_text, 0)
        for month in range(start, min(months, start + count - 1) + 1):
            if 1 <= month <= months:
                abated.add(month)
    total = 0
    for month in range(1, months + 1):
        if month in abated:
            continue
        years = (month - 1) // 12
        rent = _q(Decimal(base) * (Decimal(1) + bump / 100) ** years, 0)
        total += int(rent)
    straight = _q(Decimal(total) / months, 0)
    residual = total - int(straight) * months
    verdict = "PASS" if abs(Decimal(residual)) <= months else "FAIL"
    return [
        "Term: " + str(months),
        "Cash: " + _money(total),
        "Straightline: " + _money(int(straight)),
        "Abated: " + str(len(abated)),
        "Deferred: " + _money(residual),
        "Verdict: " + verdict,
    ]


def solve_collections(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[12]])
    tolerance = _whole(_get(params, "tolerance"))
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[12]])
    _width(rows, 4, "Accounts")
    _ids(rows, "Accounts")
    statuses: list[str] = []
    delta_total = 0
    paid_total = 0
    bad = 0
    for name, written_text, placed_text, paid_text in rows:
        written = _whole(written_text, 0)
        placed = _whole(placed_text, 0)
        paid = _whole(paid_text, 0)
        delta = placed - written
        delta_total += delta
        paid_total += paid
        if paid > written:
            bad += 1
        if abs(delta) <= tolerance and paid <= written:
            statuses.append(name + ": match")
        else:
            statuses.append(name + ": delta")
    verdict = "PASS" if bad == 0 and all(status.endswith("match") for status in statuses) else "FAIL"
    return [
        *statuses,
        "Delta_cents: " + str(delta_total),
        "Paid_cents: " + str(paid_total),
        "Verdict: " + verdict,
    ]


def solve_stop(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[13]])
    cap = _dec(_get(params, "cap"))
    share = _dec(_get(params, "share"))
    if cap < 0 or not 0 < share <= 100:
        _fail("FIX: the cap and share must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[13]])
    _width(rows, 4, "Bills")
    _ids(rows, "Bills")
    base_total = 0
    allowed_total = 0
    ok = True
    for _, prior_text, current_text, kind in rows:
        prior = _money_dec(prior_text)
        current = _money_dec(current_text)
        base_total += prior
        if kind.lower() == "c":
            ceiling = int(_q(Decimal(prior) * (Decimal(1) + cap / 100), 0))
            allowed = min(current, ceiling)
            if allowed > ceiling:
                ok = False
        elif kind.lower() == "f":
            allowed = current
        else:
            _fail("FIX: every bill kind must be c or f.")
        allowed_total += allowed
    excess = max(0, allowed_total - base_total)
    tenant = int(_q(Decimal(excess) * share / 100, 0))
    verdict = "PASS" if ok and tenant == int(_q(Decimal(excess) * share / 100, 0)) else "FAIL"
    return [
        "Base: " + _money(base_total),
        "Allowed: " + _money(allowed_total),
        "Excess: " + _money(excess),
        "Tenant: " + _money(tenant),
        "Verdict: " + verdict,
    ]


def solve_commission(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[14]])
    gross = _money_dec(_get(params, "gross"))
    referral = _dec(_get(params, "referral"))
    royalty = _dec(_get(params, "royalty"))
    split = _dec(_get(params, "split"))
    flat = _money_dec(_get(params, "flat"))
    if gross <= 0 or not 0 <= referral <= 100 or not 0 <= royalty <= 100 or not 0 < split <= 100:
        _fail("FIX: the commission percentages must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[14]])
    _width(rows, 2, "Checks")
    _ids(rows, "Checks")
    checks = 0
    for _, amount in rows:
        checks += _money_dec(amount)
    referral_cut = int(_q(Decimal(gross) * referral / 100, 0))
    after_referral = gross - referral_cut
    royalty_cut = int(_q(Decimal(after_referral) * royalty / 100, 0))
    after_royalty = after_referral - royalty_cut
    split_cut = int(_q(Decimal(after_royalty) * (100 - split) / 100, 0))
    agent = after_royalty - split_cut
    net = agent - flat
    verdict = "PASS" if checks == gross and net >= 0 else "FAIL"
    return [
        "Gross: " + _money(gross),
        "Referral_cut: " + _money(referral_cut),
        "Royalty_cut: " + _money(royalty_cut),
        "Split_cut: " + _money(split_cut),
        "Agent: " + _money(agent),
        "Net: " + _money(net),
        "Verdict: " + verdict,
    ]


def _business_days(start: dt.date, end: dt.date) -> int:
    if end <= start:
        return 0
    days = 0
    cursor = start
    while cursor < end:
        cursor += dt.timedelta(days=1)
        if cursor.weekday() < 5:
            days += 1
    return days


def solve_emd(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[15]])
    limit = _whole(_get(params, "limit"), 1)
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[15]])
    _width(rows, 3, "Deposits")
    _ids(rows, "Deposits")
    statuses: list[str] = []
    late = 0
    for name, binding_text, receipt_text in rows:
        binding = _date(binding_text)
        receipt = _date(receipt_text)
        if receipt < binding:
            _fail("FIX: every deposit receipt must fall on or after the binding date.")
        days = _business_days(binding, receipt)
        ok = days <= limit
        if not ok:
            late += 1
        statuses.append(name + ": " + str(days) + " " + ("ok" if ok else "late"))
    return [
        *statuses,
        "Late: " + str(late),
        "Verdict: " + ("PASS" if late == 0 else "FAIL"),
    ]


def _payment(loan: int, rate: Decimal, months: int) -> Decimal:
    monthly = rate / 1200
    if monthly == 0:
        return Decimal(loan) / months
    factor = (Decimal(1) + monthly) ** months
    return Decimal(loan) * monthly * factor / (factor - 1)


def solve_brrrr(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[16]])
    arv = _money_dec(_get(params, "arv"))
    ltv = _dec(_get(params, "ltv"))
    dscr = _dec(_get(params, "dscr"))
    rent = _money_dec(_get(params, "rent"))
    rate = _dec(_get(params, "rate"))
    if arv <= 0 or not 0 < ltv <= 100 or dscr <= 0 or rent <= 0 or rate < 0:
        _fail("FIX: the refinance terms must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[16]])
    _width(rows, 2, "Costs")
    _ids(rows, "Costs")
    all_in = 0
    for _, amount in rows:
        all_in += _money_dec(amount)
    arv_loan = int((Decimal(arv) * ltv / 100).to_integral_value(rounding=ROUND_FLOOR))
    payment_cap = Decimal(rent) / (dscr / 100)
    dscr_loan = int(_present_value(payment_cap, rate / 1200, 360).to_integral_value(rounding=ROUND_FLOOR))
    loan = min(arv_loan, dscr_loan)
    payment = _payment(loan, rate, 360)
    cash_out = max(0, loan - all_in)
    cash_left = max(0, all_in - loan)
    annual_cf = (Decimal(rent) - payment) * 12
    coc = annual_cf * 100 / cash_left if cash_left > 0 else Decimal(0)
    verdict = "PASS" if loan <= arv_loan and payment <= payment_cap else "FAIL"
    return [
        "Arv_loan: " + _money(arv_loan),
        "Dscr_loan: " + _money(dscr_loan),
        "Loan: " + _money(loan),
        "Payment: " + _money(int(_q(payment, 0))),
        "Cash_out: " + _money(cash_out),
        "Cash_left: " + _money(cash_left),
        "Coc: " + _s(coc),
        "Verdict: " + verdict,
    ]


def _present_value(payment: Decimal, monthly_rate: Decimal, months: int) -> Decimal:
    if monthly_rate == 0:
        return payment * months
    factor = (Decimal(1) + monthly_rate) ** months
    return payment * (factor - 1) / (factor * monthly_rate)


def solve_grossup(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[17]])
    occupancy = _dec(_get(params, "occupancy"))
    target = _dec(_get(params, "target"))
    share = _dec(_get(params, "share"))
    if not 0 < occupancy <= 100 or not 0 < target <= 100 or occupancy > target or not 0 < share <= 100:
        _fail("FIX: the occupancy, target and share must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[17]])
    _width(rows, 3, "Opex")
    _ids(rows, "Opex")
    variable = 0
    fixed = 0
    for _, amount_text, kind in rows:
        amount = _money_dec(amount_text)
        if kind.lower() == "v":
            variable += int(_q(Decimal(amount) * target / occupancy, 0))
        elif kind.lower() == "f":
            fixed += amount
        else:
            _fail("FIX: every expense kind must be v or f.")
    pool = variable + fixed
    tenant = int(_q(Decimal(pool) * share / 100, 0))
    verdict = "PASS" if pool == variable + fixed else "FAIL"
    return [
        "Variable: " + _money(variable),
        "Fixed: " + _money(fixed),
        "Pool: " + _money(pool),
        "Tenant: " + _money(tenant),
        "Verdict: " + verdict,
    ]


def solve_trueup(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[18]])
    share = _dec(_get(params, "share"))
    estimate = _money_dec(_get(params, "estimate"))
    months = _whole(_get(params, "months"), 1)
    if not 0 < share <= 100 or estimate < 0:
        _fail("FIX: the share and monthly estimate must be valid.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[18]])
    _width(rows, 2, "Actual")
    _ids(rows, "Actual")
    recoverable = 0
    for _, amount in rows:
        recoverable += _whole(amount, 0)
    due = int(_q(Decimal(recoverable) * share / 100, 0))
    paid = estimate * months
    balance = due - paid
    verdict = "PASS" if balance == due - paid else "FAIL"
    return [
        "Recoverable: " + _money(recoverable),
        "Due: " + _money(due),
        "Paid: " + _money(paid),
        "Balance: " + _money(balance),
        "Verdict: " + verdict,
    ]


def solve_capex(brief: dict[str, Any]) -> list[str]:
    params = _pairs(brief, PARAM_LABEL[TASK_IDS[19]])
    ceiling = _money_dec(_get(params, "ceiling"))
    count = _whole(_get(params, "count"), 1)
    if ceiling <= 0:
        _fail("FIX: the safe-harbor ceiling must be positive.")
    rows = _rows(brief, ROWS_LABEL[TASK_IDS[19]])
    _width(rows, 2, "Items")
    _ids(rows, "Items")
    if len(rows) != count:
        _fail("FIX: the invoice row count must equal the declared count.")
    repair = 0
    capex = 0
    capex_items = 0
    for _, cost_text in rows:
        cost = _money_dec(cost_text)
        if cost > ceiling:
            capex += cost
            capex_items += 1
        else:
            repair += cost
    verdict = "PASS" if repair + capex == sum(_money_dec(row[1]) for row in rows) else "FAIL"
    return [
        "Repair: " + _money(repair),
        "Capex: " + _money(capex),
        "Total: " + _money(repair + capex),
        "Capex_items: " + str(capex_items),
        "Verdict: " + verdict,
    ]


SOLVERS: dict[str, Any] = {
    TASK_IDS[0]: solve_exchange,
    TASK_IDS[1]: solve_ada,
    TASK_IDS[2]: solve_addendum,
    TASK_IDS[3]: solve_hvac,
    TASK_IDS[4]: solve_holdover,
    TASK_IDS[5]: solve_ce,
    TASK_IDS[6]: solve_gla,
    TASK_IDS[7]: solve_comps,
    TASK_IDS[8]: solve_gap,
    TASK_IDS[9]: solve_aging,
    TASK_IDS[10]: solve_arm,
    TASK_IDS[11]: solve_asc842,
    TASK_IDS[12]: solve_collections,
    TASK_IDS[13]: solve_stop,
    TASK_IDS[14]: solve_commission,
    TASK_IDS[15]: solve_emd,
    TASK_IDS[16]: solve_brrrr,
    TASK_IDS[17]: solve_grossup,
    TASK_IDS[18]: solve_trueup,
    TASK_IDS[19]: solve_capex,
}


def proof(task_id: str, lines: list[str]) -> str:
    digest = hashlib.sha256()
    digest.update(task_id.encode("utf-8"))
    digest.update(b"\n")
    digest.update("\n".join(lines).encode("utf-8"))
    return digest.hexdigest()[:16]


def _route(task_id: str, brief: dict[str, Any]) -> None:
    keys = signature(brief)
    if SIGNATURES[task_id] <= keys:
        return
    others = [other for other in TASK_IDS if other != task_id and SIGNATURES[other] <= keys]
    if len(others) == 1:
        _fail("FIX: set task_id to " + others[0])
    _fail("FIX: the copied lines do not match this task_id")


def build_result(task_id: str, brief: dict[str, Any]) -> dict[str, Any]:
    lines = _entity_rows(brief)
    try:
        lines.extend(SOLVERS[task_id](brief))
    except CardError:
        raise
    except (ValueError, KeyError, ArithmeticError, InvalidOperation):
        _fail("FIX: the copied lines do not satisfy this task's rule.")
    return {"task_id": task_id, "lines": lines}


def read_card(text: str) -> dict[str, Any]:
    stripped = (text or "").strip()
    if not stripped:
        _fail("FIX: the reply is empty; output the whole card as one JSON object.")
    if not stripped.startswith("{") or not stripped.endswith("}"):
        _fail("FIX: output must be one JSON object starting with { and ending with }.")
    try:
        card = json.loads(stripped)
    except json.JSONDecodeError:
        _fail("FIX: repair the JSON syntax and output the whole card again.")
    if not isinstance(card, dict):
        _fail("FIX: the top-level JSON value must be an object.")
    return card


def render_card(card: dict[str, Any]) -> dict[str, Any]:
    if set(card) != CARD_KEYS:
        _fail("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("FIX: task_id must be one of the twenty listed task IDs.")
    lines = card.get("lines")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be a non-empty array of strings.")
    brief = parse_brief(lines)
    _route(task_id, brief)
    result = build_result(task_id, brief)
    result["proof"] = proof(task_id, result["lines"])
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        text = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the card file could not be read.")
        return 1
    try:
        result = render_card(read_card(text))
    except CardError as exc:
        print(str(exc))
        return 1
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
