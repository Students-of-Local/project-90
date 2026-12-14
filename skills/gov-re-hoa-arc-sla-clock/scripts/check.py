#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-re-hoa-arc-sla-clock skill.

Runtime reads only case["input"], parses the four-line brief itself, recomputes
every answer line, grounds entity, date and record ids, verifies the proof
digest and checks domain invariants. It never reads expected or a case id and
its FIX lines name a rule, never an answer value. Grade runs runtime, requires
the exact expected card, and dispatches to twenty dedicated per-task graders.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

TASK_IDS = (
    "gov-re-hoa-arc-sla-clock",
    "gov-re-hoa-pct-element-dues",
    "gov-re-hoa-reserve-pct-funded",
    "gov-re-hoa-violation-fine-cap",
    "gov-re-holdover-rent-perdiem",
    "gov-re-homestead-ag-exemption",
    "gov-re-hud-mfg-home-affidavit",
    "gov-re-hud1-alta-settlement-tie",
    "gov-re-hvac-roof-capex-amort",
    "gov-re-income-approach-proforma",
    "gov-re-key-fob-turnover-custody",
    "gov-re-land-subdivision-yield",
    "gov-re-late-fee-grace-cap-audit",
    "gov-re-lead-pipe-ust-disclosure",
    "gov-re-lease-option-rofo-ics",
    "gov-re-lien-waiver-draw-audit",
    "gov-re-lihtc-ami-rent-limit",
    "gov-re-loc-burndown-schedule",
    "gov-re-lockbox-showing-reconcile",
    "gov-re-mls-dom-price-timeline",
)

CUES = {
    "gov-re-hoa-arc-sla-clock": "ARC deemed approval",
    "gov-re-hoa-pct-element-dues": "Condo percent dues",
    "gov-re-hoa-reserve-pct-funded": "Reserve percent funded",
    "gov-re-hoa-violation-fine-cap": "HOA fine cap",
    "gov-re-holdover-rent-perdiem": "Holdover daily rent",
    "gov-re-homestead-ag-exemption": "Homestead ag exemption",
    "gov-re-hud-mfg-home-affidavit": "HUD affidavit audit",
    "gov-re-hud1-alta-settlement-tie": "ALTA settlement tie",
    "gov-re-hvac-roof-capex-amort": "CAPEX CAM amort",
    "gov-re-income-approach-proforma": "NOI cap value",
    "gov-re-key-fob-turnover-custody": "Fob rekey gate",
    "gov-re-land-subdivision-yield": "Lot yield acreage",
    "gov-re-late-fee-grace-cap-audit": "Late fee grace cap",
    "gov-re-lead-pipe-ust-disclosure": "Lead line UST gate",
    "gov-re-lease-option-rofo-ics": "Option notice ICS",
    "gov-re-lien-waiver-draw-audit": "Lien waiver draw",
    "gov-re-lihtc-ami-rent-limit": "LIHTC rent limit",
    "gov-re-loc-burndown-schedule": "LOC burndown floor",
    "gov-re-lockbox-showing-reconcile": "Lockbox showing audit",
    "gov-re-mls-dom-price-timeline": "MLS DOM timeline",
}

PARAM_KEYS = {
    "gov-re-hoa-arc-sla-clock": "arc_rule",
    "gov-re-hoa-pct-element-dues": "dues_budget",
    "gov-re-hoa-reserve-pct-funded": "reserve_cash",
    "gov-re-hoa-violation-fine-cap": "fine_rule",
    "gov-re-holdover-rent-perdiem": "hold_pct",
    "gov-re-homestead-ag-exemption": "exempt_rule",
    "gov-re-hud-mfg-home-affidavit": "hud_rule",
    "gov-re-hud1-alta-settlement-tie": "alta_rule",
    "gov-re-hvac-roof-capex-amort": "capex_terms",
    "gov-re-income-approach-proforma": "noi_rule",
    "gov-re-key-fob-turnover-custody": "key_rule",
    "gov-re-land-subdivision-yield": "land_rule",
    "gov-re-late-fee-grace-cap-audit": "late_rule",
    "gov-re-lead-pipe-ust-disclosure": "env_rule",
    "gov-re-lease-option-rofo-ics": "ics_rule",
    "gov-re-lien-waiver-draw-audit": "lien_rule",
    "gov-re-lihtc-ami-rent-limit": "lihtc_rule",
    "gov-re-loc-burndown-schedule": "loc_rule",
    "gov-re-lockbox-showing-reconcile": "lock_slots",
    "gov-re-mls-dom-price-timeline": "mls_rule",
}

RECORD_KEYS = {
    "gov-re-hoa-arc-sla-clock": "arc_apps",
    "gov-re-hoa-pct-element-dues": "dues_units",
    "gov-re-hoa-reserve-pct-funded": "reserve_items",
    "gov-re-hoa-violation-fine-cap": "fine_violations",
    "gov-re-holdover-rent-perdiem": "hold_rows",
    "gov-re-homestead-ag-exemption": "exempt_parcels",
    "gov-re-hud-mfg-home-affidavit": "hud_rows",
    "gov-re-hud1-alta-settlement-tie": "alta_cols",
    "gov-re-hvac-roof-capex-amort": "capex_items",
    "gov-re-income-approach-proforma": "noi_leases",
    "gov-re-key-fob-turnover-custody": "key_rows",
    "gov-re-land-subdivision-yield": "land_costs",
    "gov-re-late-fee-grace-cap-audit": "late_rows",
    "gov-re-lead-pipe-ust-disclosure": "env_rows",
    "gov-re-lease-option-rofo-ics": "ics_leases",
    "gov-re-lien-waiver-draw-audit": "lien_subs",
    "gov-re-lihtc-ami-rent-limit": "lihtc_units",
    "gov-re-loc-burndown-schedule": "loc_reviews",
    "gov-re-lockbox-showing-reconcile": "lock_opens",
    "gov-re-mls-dom-price-timeline": "mls_events",
}

SIGNATURES = {frozenset((PARAM_KEYS[tid], RECORD_KEYS[tid])): tid for tid in TASK_IDS}
CUE_TO_TASK = {cue.casefold(): tid for tid, cue in CUES.items()}
TASK_ID_SET = set(TASK_IDS)

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)[:=][ ]*(.+)$")
PIPE_DATE_RE = re.compile(r"^(.*?)\s*\|\s*Date:\s*(\d{4}-\d{2}-\d{2})$", re.I)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MD_RE = re.compile(r"^\d{2}-\d{2}$")
MDY_RE = re.compile(r"^\d{2}-\d{2}-\d{4}$")
TIME_RE = re.compile(r"^\d{2}:\d{2}$")
ID_TOKEN_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]{1,9}$")
BULLET_RE = re.compile(r"^(?:- |\* |\u2022 )")
SKIP_IDS = {"yes", "no", "none", "closed", "open", "lead", "res", "ag", "active", "elim"}


class CardError(Exception):
    """A task brief that cannot be checked as printed."""


def _dec(text: str, label: str) -> Decimal:
    try:
        value = Decimal(str(text).strip())
    except (InvalidOperation, AttributeError) as exc:
        raise CardError(f"{label} must be a number") from exc
    if not value.is_finite():
        raise CardError(f"{label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    try:
        return int(str(text).strip())
    except (TypeError, ValueError) as exc:
        raise CardError(f"{label} must be an integer") from exc


def _q(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), f".{places}f")


def _date(text: str) -> datetime.date:
    if not DATE_RE.match(text):
        raise CardError("dates must look like 2027-01-31")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError as exc:
        raise CardError("dates must be real calendar dates") from exc


def _md(text: str, year: int) -> datetime.date:
    if not MD_RE.match(text):
        raise CardError("short dates must look like 01-31")
    try:
        return datetime.date(year, int(text[:2]), int(text[3:]))
    except ValueError as exc:
        raise CardError("short dates must be real calendar dates") from exc


def _mdy(text: str) -> datetime.date:
    if not MDY_RE.match(text):
        raise CardError("full short dates must look like 04-02-1978")
    try:
        return datetime.date(int(text[6:]), int(text[:2]), int(text[3:5]))
    except ValueError as exc:
        raise CardError("full short dates must be real calendar dates") from exc


def _d(value: datetime.date) -> str:
    return value.isoformat()


def _money(value: Decimal) -> str:
    return _s(value, 2)


def _pct(value: Decimal) -> str:
    return _s(value, 4)


def _row_parts(row: str, count: int, label: str) -> list[str]:
    parts = row.split()
    if len(parts) != count:
        raise CardError(f"each {label} row needs {count} fields")
    return parts


def _unique(ids: list[str], label: str) -> None:
    if len(set(ids)) != len(ids):
        raise CardError(f"each {label} id must be unique")


def _params(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise CardError("the parameter row must look like key=value; key=value")
        key, value = part.split("=", 1)
        key, value = key.strip(), value.strip()
        if not key or not value:
            raise CardError("the parameter row has an empty key or value")
        if key in out:
            raise CardError(f"the parameter row repeats {key}")
        out[key] = value
    if len(out) < 2:
        raise CardError("the parameter row needs at least two key=value pairs")
    return out


def _rows(text: str) -> list[str]:
    rows = [row.strip() for row in text.split(";") if row.strip()]
    if len(rows) != 3:
        raise CardError("the record row needs exactly three semicolon rows")
    return rows


def _need(params: dict[str, str], key: str) -> str:
    if key not in params:
        raise CardError(f"the parameter row needs {key}=...")
    return params[key]


def _bool(value: str, label: str) -> bool:
    low = value.strip().casefold()
    if low in {"yes", "y", "true", "1"}:
        return True
    if low in {"no", "n", "false", "0"}:
        return False
    raise CardError(f"{label} must be yes or no")


def _want_arc(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity
    days = _int(_need(params, "days"), "days")
    near = _int(_need(params, "near"), "near")
    if days <= 0 or near < 0:
        raise CardError("days must be positive and near must be nonnegative")
    apps: list[tuple[str, datetime.date, int, datetime.date, int]] = []
    for row in rows:
        rid, submitted, pause = _row_parts(row, 3, "application")
        pause_days = _int(pause, "pause")
        if pause_days < 0:
            raise CardError("pause days must be nonnegative")
        sub = _date(submitted)
        deadline = sub + datetime.timedelta(days=days + pause_days)
        apps.append((rid, sub, pause_days, deadline, (deadline - asof).days))
    _unique([app[0] for app in apps], "application")
    deadlines = "; ".join(f"{a[0]} {_d(a[3])}" for a in apps)
    statuses = []
    for app in apps:
        left = app[4]
        statuses.append(f"{app[0]} {'DEEMED' if left < 0 else 'NEAR' if left <= near else 'OPEN'}")
    live = [app for app in apps if app[4] >= 0]
    if live:
        nearest = min(live, key=lambda a: (a[4], a[0]))
        nearest_id, left = nearest[0], nearest[4]
    else:
        nearest_id, left = "NONE", -1
    return [
        f"arc_deadlines: {deadlines}",
        f"arc_status: {'; '.join(statuses)}",
        f"arc_nearest: {nearest_id}",
        f"arc_days_left: {left}",
        f"arc_passed: {sum(1 for app in apps if app[4] < 0)}",
    ]


def _want_dues(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    annual = _dec(_need(params, "annual"), "annual")
    reserve_pct = _dec(_need(params, "reserve_pct"), "reserve_pct")
    if annual <= 0 or not 0 <= reserve_pct <= 100:
        raise CardError("annual must be positive and reserve_pct must be 0 to 100")
    units: list[tuple[str, Decimal]] = []
    for row in rows:
        unit, pct = _row_parts(row, 2, "unit")
        share = _dec(pct, "pct")
        if share < 0:
            raise CardError("unit percentages must be nonnegative")
        units.append((unit, share))
    _unique([u[0] for u in units], "unit")
    total_pct = sum((u[1] for u in units), Decimal(0))
    dues = "; ".join(f"{u[0]} {_money(annual * u[1] / 100)}" for u in units)
    return [
        f"pct_sum: {_pct(total_pct)}",
        f"dues_total: {_money(annual)}",
        f"reserve_total: {_money(annual * reserve_pct / 100)}",
        f"unit_dues: {dues}",
        f"verdict: {'PASS' if total_pct == Decimal('100') else 'FAIL'}",
    ]


def _want_reserve(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    balance = _dec(_need(params, "balance"), "balance")
    weak = _dec(_need(params, "weak"), "weak")
    if balance < 0 or weak < 0:
        raise CardError("balance and weak must be nonnegative")
    items: list[tuple[str, Decimal]] = []
    with localcontext() as ctx:
        ctx.prec = 40
        total = Decimal(0)
        for row in rows:
            name, age, life, cost = _row_parts(row, 4, "component")
            age_n, life_n, cost_n = _int(age, "age"), _int(life, "life"), _dec(cost, "cost")
            if age_n < 0 or life_n <= 0 or cost_n < 0:
                raise CardError("component age must be nonnegative, life positive, cost nonnegative")
            ratio = min(Decimal(1), Decimal(age_n) / Decimal(life_n))
            ffb = ratio * cost_n
            total += ffb
            items.append((name, ffb))
    _unique([i[0] for i in items], "component")
    funded = Decimal(0) if total == 0 else balance * 100 / total
    below = [i[0] for i in items if (Decimal(0) if total == 0 else i[1] * 100 / total) < weak]
    return [
        f"ffb_rows: {'; '.join(f'{i[0]} {_money(i[1])}' for i in items)}",
        f"ffb_total: {_money(total)}",
        f"funded_pct: {_s(funded, 2)}",
        f"status: {'WEAK' if funded < weak else 'OK'}",
        f"below: {' '.join(below) if below else 'NONE'}",
    ]


def _want_fine(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    cap = _dec(_need(params, "cap"), "cap")
    max_days = _int(_need(params, "max_days"), "max_days")
    if cap <= 0 or max_days <= 0:
        raise CardError("cap and max_days must be positive")
    amounts: list[tuple[str, Decimal]] = []
    blocked: list[str] = []
    capped: list[str] = []
    for row in rows:
        vid, _notice, hearing, rate, days = _row_parts(row, 5, "violation")
        rate_n, days_n = _dec(rate, "rate"), _int(days, "days")
        if rate_n < 0 or days_n < 0:
            raise CardError("violation rate and days must be nonnegative")
        if not _bool(hearing, "hearing"):
            blocked.append(vid)
            amounts.append((vid, Decimal(0)))
            continue
        if rate_n > cap:
            capped.append(vid)
        amounts.append((vid, min(rate_n, cap) * min(days_n, max_days)))
    _unique([a[0] for a in amounts], "violation")
    total = sum((a[1] for a in amounts), Decimal(0))
    return [
        f"fine_rows: {'; '.join(f'{a[0]} {_money(a[1])}' for a in amounts)}",
        f"fine_total: {_money(total)}",
        f"blocked: {' '.join(blocked) if blocked else 'NONE'}",
        f"cap_hits: {len(capped)}",
    ]


def _want_holdover(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity
    mult = _dec(_need(params, "mult"), "mult")
    year = _int(_need(params, "year"), "year")
    if mult < 1 or year <= 0:
        raise CardError("mult must be at least 1 and year positive")
    items: list[tuple[str, int, Decimal, Decimal]] = []
    for row in rows:
        tid, end, move, rent = _row_parts(row, 4, "holdover")
        end_d, move_d = _md(end, asof.year), _md(move, asof.year)
        rent_n = _dec(rent, "rent")
        if rent_n < 0 or move_d < end_d:
            raise CardError("rent must be nonnegative and move-out must follow lease end")
        held = (move_d - end_d).days
        daily = rent_n * mult / Decimal(year)
        items.append((tid, held, daily, daily * held))
    _unique([i[0] for i in items], "holdover")
    total = sum((i[3] for i in items), Decimal(0))
    longest = min(items, key=lambda i: (-i[1], i[0]))[0]
    return [
        f"hold_days: {'; '.join(f'{i[0]} {i[1]}' for i in items)}",
        f"per_diem: {'; '.join(f'{i[0]} {_money(i[2])}' for i in items)}",
        f"hold_bill: {'; '.join(f'{i[0]} {_money(i[3])}' for i in items)}",
        f"hold_total: {_money(total)}",
        f"longest: {longest}",
    ]


def _want_exempt(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity
    cutoff = _date(_need(params, "cutoff"))
    age_min = _int(_need(params, "age"), "age")
    acres_min = _dec(_need(params, "acres"), "acres")
    if age_min < 0 or acres_min < 0:
        raise CardError("age and acres limits must be nonnegative")
    flags: list[tuple[str, str]] = []
    acres_total = Decimal(0)
    for row in rows:
        pid, occupancy, age, acres, use = _row_parts(row, 5, "parcel")
        occ = _md(occupancy, asof.year)
        age_n, acres_n = _int(age, "age"), _dec(acres, "acres")
        if age_n < 0 or acres_n < 0:
            raise CardError("owner age and ag acres must be nonnegative")
        if use.casefold() not in {"res", "ag"}:
            raise CardError("parcel use must be res or ag")
        acres_total += acres_n
        codes = ""
        if occ <= cutoff:
            codes += "H"
        if age_n >= age_min:
            codes += "S"
        if use.casefold() == "ag" and acres_n >= acres_min:
            codes += "A"
        flags.append((pid, codes or "NONE"))
    _unique([f[0] for f in flags], "parcel")
    return [
        f"exempt_rows: {'; '.join(f'{f[0]} {f[1]}' for f in flags)}",
        f"homestead_count: {sum(1 for f in flags if 'H' in f[1])}",
        f"senior_count: {sum(1 for f in flags if 'S' in f[1])}",
        f"ag_acres: {_money(acres_total)}",
        f"verdict: {'PASS' if all(f[1] != 'NONE' for f in flags) else 'FAIL'}",
    ]


def _want_hud(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    cutoff = _date(_need(params, "cutoff"))
    title_req = _need(params, "title").casefold()
    if title_req not in {"elim", "active"}:
        raise CardError("title must be elim or active")
    verdicts: list[tuple[str, str]] = []
    pre: list[str] = []
    mismatch: list[str] = []
    active: list[str] = []
    for row in rows:
        hid, mfg, plate, label, title = _row_parts(row, 5, "home")
        made = _mdy(mfg)
        title_low = title.casefold()
        if title_low not in {"elim", "active"}:
            raise CardError("title must be elim or active")
        if made <= cutoff:
            pre.append(hid)
        if plate != label:
            mismatch.append(hid)
        if title_low == "active":
            active.append(hid)
        ok = made > cutoff and plate == label and title_low == title_req
        verdicts.append((hid, "PASS" if ok else "FAIL"))
    _unique([v[0] for v in verdicts], "home")
    return [
        f"hud_rows: {'; '.join(f'{v[0]} {v[1]}' for v in verdicts)}",
        f"pre1976: {' '.join(pre) if pre else 'NONE'}",
        f"serial_mismatch: {' '.join(mismatch) if mismatch else 'NONE'}",
        f"title_active: {' '.join(active) if active else 'NONE'}",
        f"verdict: {'PASS' if all(v[1] == 'PASS' for v in verdicts) else 'FAIL'}",
    ]


def _want_alta(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    tol = _dec(_need(params, "tol"), "tol")
    escrow_req = _int(_need(params, "escrow"), "escrow")
    if tol < 0 or escrow_req not in {0, 1}:
        raise CardError("tol must be nonnegative and escrow must be 0 or 1")
    cols: dict[str, tuple[Decimal, Decimal]] = {}
    for row in rows:
        col, debit, credit = _row_parts(row, 3, "column")
        if col not in {"B", "S", "E"}:
            raise CardError("ALTA columns must be B, S or E")
        if col in cols:
            raise CardError("each ALTA column must appear once")
        cols[col] = (_dec(debit, "debit"), _dec(credit, "credit"))
    if set(cols) != {"B", "S", "E"}:
        raise CardError("the ALTA row needs B, S and E columns")
    b_net = cols["B"][0] - cols["B"][1]
    s_net = cols["S"][0] - cols["S"][1]
    e_net = cols["E"][0] - cols["E"][1]
    tie = s_net - cols["E"][0]
    ok = abs(b_net) <= tol and abs(e_net) <= tol and (escrow_req == 0 or abs(tie) <= tol)
    return [
        f"borrower_net: {_money(b_net)}",
        f"seller_net: {_money(s_net)}",
        f"escrow_net: {_money(e_net)}",
        f"tie_cents: {int(_q(tie, 2) * 100)}",
        f"verdict: {'PASS' if ok else 'FAIL'}",
    ]


def _want_capex(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    rate = _dec(_need(params, "rate"), "rate")
    share = _dec(_need(params, "share"), "share")
    if rate < 0 or not 0 <= share <= 1:
        raise CardError("rate must be nonnegative and share between 0 and 1")
    items: list[tuple[str, Decimal]] = []
    lives = 0
    with localcontext() as ctx:
        ctx.prec = 50
        for row in rows:
            name, cost, life = _row_parts(row, 3, "capital item")
            cost_n, life_n = _dec(cost, "cost"), _int(life, "life")
            if cost_n < 0 or life_n <= 0:
                raise CardError("capital cost must be nonnegative and life positive")
            lives += life_n
            if rate == 0:
                payment = cost_n / Decimal(life_n)
            else:
                factor = Decimal(1) - (Decimal(1) + rate) ** Decimal(-life_n)
                payment = cost_n * rate / factor
            items.append((name, payment))
    _unique([i[0] for i in items], "capital item")
    total = sum((i[1] for i in items), Decimal(0))
    return [
        f"amort_rows: {'; '.join(f'{i[0]} {_money(i[1])}' for i in items)}",
        f"total_payment: {_money(total)}",
        f"tenant_share: {_money(total * share)}",
        f"life_span: {lives}",
    ]


def _want_noi(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    vac = _dec(_need(params, "vac"), "vac")
    other = _dec(_need(params, "other"), "other")
    opex = _dec(_need(params, "opex"), "opex")
    cap = _dec(_need(params, "cap"), "cap")
    if not 0 <= vac <= 100 or other < 0 or opex < 0 or cap <= 0:
        raise CardError("vac must be 0 to 100, other and opex nonnegative, cap positive")
    pgi = Decimal(0)
    occupied = 0
    ids: list[str] = []
    for row in rows:
        lid, rent, occ = _row_parts(row, 3, "lease")
        ids.append(lid)
        rent_n = _dec(rent, "rent")
        if rent_n < 0:
            raise CardError("rent must be nonnegative")
        pgi += rent_n * 12
        if _bool(occ, "occupied"):
            occupied += 1
    egi = pgi * (1 - vac / 100) + other
    noi = egi - opex
    value = noi / (cap / 100)
    return [
        f"pgi: {_money(pgi)}",
        f"egi: {_money(egi)}",
        f"noi: {_money(noi)}",
        f"value: {_money(value)}",
        f"occupied: {occupied}",
        f"lease_ids: {' '.join(ids)}",
    ]


def _want_key(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    fobs = _int(_need(params, "fobs"), "fobs")
    keys = _int(_need(params, "keys"), "keys")
    rekey = _int(_need(params, "rekey"), "rekey")
    if min(fobs, keys, rekey) < 0:
        raise CardError("fob, key and rekey requirements must be nonnegative")
    fob_fail: list[str] = []
    rekey_fail: list[str] = []
    key_fail: list[str] = []
    units: list[str] = []
    cleared = 0
    for row in rows:
        unit, active, done, new_keys = _row_parts(row, 4, "unit")
        units.append(unit)
        active_n, new_n = _int(active, "active fobs"), _int(new_keys, "new keys")
        done_b = _bool(done, "rekey")
        bad = False
        if active_n > fobs:
            fob_fail.append(unit)
            bad = True
        if done_b != bool(rekey):
            rekey_fail.append(unit)
            bad = True
        if new_n != keys:
            key_fail.append(unit)
            bad = True
        if not bad:
            cleared += 1
    return [
        f"fob_fail: {' '.join(fob_fail) if fob_fail else 'NONE'}",
        f"rekey_fail: {' '.join(rekey_fail) if rekey_fail else 'NONE'}",
        f"key_fail: {' '.join(key_fail) if key_fail else 'NONE'}",
        f"cleared: {cleared}",
        f"verdict: {'PASS' if cleared == len(rows) else 'FAIL'}",
        f"key_units: {' '.join(units)}",
    ]


def _want_land(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    gross = _dec(_need(params, "gross"), "gross")
    wet = _dec(_need(params, "wet"), "wet")
    row_pct = _dec(_need(params, "row"), "row")
    det_pct = _dec(_need(params, "det"), "det")
    lot = _int(_need(params, "lot"), "lot")
    if gross <= 0 or wet < 0 or wet >= gross or not 0 <= row_pct <= 100 or not 0 <= det_pct <= 100 or lot <= 0:
        raise CardError("gross must exceed wetlands, percentages 0 to 100, lot positive")
    net = gross - wet - gross * row_pct / 100 - gross * det_pct / 100
    if net <= 0:
        raise CardError("net acreage must be positive")
    buildable = int((net * Decimal(43560)).to_integral_value(rounding=ROUND_CEILING))
    lots = buildable // lot
    if lots <= 0:
        raise CardError("the tract must yield at least one lot")
    cost = Decimal(0)
    items: list[str] = []
    for row in rows:
        item, amount = _row_parts(row, 2, "land cost")
        items.append(item)
        amount_n = _dec(amount, "cost")
        if amount_n < 0:
            raise CardError("land costs must be nonnegative")
        cost += amount_n
    return [
        f"net_acres: {_money(net)}",
        f"buildable_sqft: {buildable}",
        f"lots: {lots}",
        f"leftover_sqft: {buildable - lots * lot}",
        f"lot_basis: {_money(cost / lots)}",
        f"cost_items: {' '.join(items)}",
    ]


def _want_late(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity
    grace = _int(_need(params, "grace"), "grace")
    cap = _dec(_need(params, "cap"), "cap")
    pct = _dec(_need(params, "pct"), "pct")
    if grace < 0 or cap < 0 or pct < 0:
        raise CardError("grace, cap and pct must be nonnegative")
    excess_rows: list[tuple[str, Decimal]] = []
    invalid: list[str] = []
    over: list[str] = []
    for row in rows:
        iid, due, paid, rent, fee = _row_parts(row, 5, "invoice")
        due_d, paid_d = _md(due, asof.year), _md(paid, asof.year)
        rent_n, fee_n = _dec(rent, "rent"), _dec(fee, "fee")
        if rent_n <= 0 or fee_n < 0:
            raise CardError("rent must be positive and fee nonnegative")
        allowed = paid_d > due_d + datetime.timedelta(days=grace)
        max_fee = min(cap, rent_n * pct / 100)
        if not allowed:
            if fee_n > 0:
                invalid.append(iid)
            excess = fee_n
        else:
            if fee_n > max_fee:
                over.append(iid)
            excess = max(Decimal(0), fee_n - max_fee)
        excess_rows.append((iid, excess))
    _unique([e[0] for e in excess_rows], "invoice")
    total = sum((e[1] for e in excess_rows), Decimal(0))
    return [
        f"excess_rows: {'; '.join(f'{e[0]} {_money(e[1])}' for e in excess_rows)}",
        f"assessed_invalid: {' '.join(invalid) if invalid else 'NONE'}",
        f"cap_exceeded: {' '.join(over) if over else 'NONE'}",
        f"excess_total: {_money(total)}",
        f"verdict: {'PASS' if total == 0 else 'FAIL'}",
    ]


def _want_env(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    lead_ids = set(filter(None, _need(params, "lead").split()))
    ust_ids = set(filter(None, _need(params, "ust").split()))
    lead_hits: list[str] = []
    ust_open: list[str] = []
    gates: list[tuple[str, str]] = []
    for row in rows:
        pid, lead, ust = _row_parts(row, 3, "parcel")
        lead_low, ust_low = lead.casefold(), ust.casefold()
        if lead_low not in {"lead", "none"} or ust_low not in {"closed", "open", "none"}:
            raise CardError("parcel statuses must be lead/none and closed/open/none")
        if pid in lead_ids:
            lead_hits.append(pid)
        if pid in ust_ids and ust_low != "closed":
            ust_open.append(pid)
        ok = pid not in lead_ids and (pid not in ust_ids or ust_low == "closed")
        gates.append((pid, "PASS" if ok else "FAIL"))
    _unique([g[0] for g in gates], "parcel")
    return [
        f"lead_hits: {' '.join(lead_hits) if lead_hits else 'NONE'}",
        f"ust_open: {' '.join(ust_open) if ust_open else 'NONE'}",
        f"gate_rows: {'; '.join(f'{g[0]} {g[1]}' for g in gates)}",
        f"verdict: {'PASS' if all(g[1] == 'PASS' for g in gates) else 'FAIL'}",
    ]


def _want_ics(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity
    days = _int(_need(params, "days"), "days")
    version = _need(params, "ver")
    if days < 0 or not version.isdigit():
        raise CardError("notice days and version must be nonnegative integers")
    events: list[str] = ["BEGIN:VCALENDAR", f"VERSION:{version}.0"]
    seen: list[str] = []
    for row in rows:
        lid, expiry, option = _row_parts(row, 3, "lease")
        exp_d, opt_d = _md(expiry, asof.year), _md(option, asof.year)
        if opt_d > exp_d:
            raise CardError("an option date must not follow expiration")
        notice = opt_d - datetime.timedelta(days=days)
        events.extend(
            [
                "DTSTART;VALUE=DATE:" + notice.strftime("%Y%m%d"),
                f"SUMMARY:Option notice {lid}",
                "DTSTART;VALUE=DATE:" + exp_d.strftime("%Y%m%d"),
                f"SUMMARY:Lease expiry {lid}",
            ]
        )
        seen.append(lid)
    _unique(seen, "lease")
    events.append("END:VCALENDAR")
    return events


def _want_lien(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    tol = _dec(_need(params, "tol"), "tol")
    prior_req = _int(_need(params, "prior"), "prior")
    if tol < 0 or prior_req not in {0, 1}:
        raise CardError("tol must be nonnegative and prior must be 0 or 1")
    fails: list[str] = []
    gaps: list[tuple[str, Decimal]] = []
    draw = waiver = Decimal(0)
    for row in rows:
        sub, prior, uncond, current, cond = _row_parts(row, 5, "subcontractor")
        prior_n = _dec(prior, "prior")
        current_n, cond_n = _dec(current, "current"), _dec(cond, "conditional")
        if min(prior_n, current_n, cond_n) < 0:
            raise CardError("draw amounts must be nonnegative")
        if prior_req == 1 and prior_n > 0 and not _bool(uncond, "unconditional waiver"):
            fails.append(sub)
        gaps.append((sub, current_n - cond_n))
        draw += current_n
        waiver += cond_n
    _unique([g[0] for g in gaps], "subcontractor")
    ok = not fails and all(abs(g[1]) <= tol for g in gaps)
    return [
        f"uncond_fail: {' '.join(fails) if fails else 'NONE'}",
        f"draw_gap: {'; '.join(f'{g[0]} {_money(g[1])}' for g in gaps)}",
        f"draw_total: {_money(draw)}",
        f"waiver_total: {_money(waiver)}",
        f"verdict: {'PASS' if ok else 'FAIL'}",
    ]


def _want_lihtc(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    ami = _dec(_need(params, "ami"), "ami")
    util = _dec(_need(params, "util"), "util")
    burden = _dec(_need(params, "burden"), "burden")
    if ami <= 0 or util < 0 or burden <= 0:
        raise CardError("ami and burden must be positive, util nonnegative")
    limits: list[tuple[str, Decimal]] = []
    over: list[str] = []
    with localcontext() as ctx:
        ctx.prec = 40
        for row in rows:
            unit, br, tier, rent = _row_parts(row, 4, "unit")
            br_n = _int(br, "bedrooms")
            tier_n, rent_n = _dec(tier, "tier"), _dec(rent, "rent")
            if br_n < 0 or not 0 < tier_n <= 1 or rent_n < 0:
                raise CardError("bedrooms nonnegative, tier above 0 and up to 1, rent nonnegative")
            persons = max(1, int((Decimal("1.5") * br_n).to_integral_value(rounding=ROUND_CEILING)))
            limit = max(Decimal(0), ami * tier_n * persons / 12 * burden / 100 - util)
            limits.append((unit, limit))
            if rent_n > limit:
                over.append(unit)
    _unique([l[0] for l in limits], "unit")
    top = max((l[1] for l in limits), default=Decimal(0))
    return [
        f"rent_limits: {'; '.join(f'{l[0]} {_money(l[1])}' for l in limits)}",
        f"over_limit: {' '.join(over) if over else 'NONE'}",
        f"max_rent: {_money(top)}",
        f"verdict: {'PASS' if not over else 'FAIL'}",
    ]


def _want_loc(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    amount = _dec(_need(params, "amount"), "amount")
    floor = _dec(_need(params, "floor"), "floor")
    if amount <= 0 or floor < 0 or floor > amount:
        raise CardError("amount must be positive and floor between 0 and amount")
    balance = amount
    balances: list[tuple[str, Decimal]] = []
    blocked: list[str] = []
    hits: list[str] = []
    for row in rows:
        rdate, defaults, pct = _row_parts(row, 3, "review")
        _date(rdate)
        defaults_n, pct_n = _int(defaults, "defaults"), _dec(pct, "pct")
        if defaults_n < 0 or not 0 <= pct_n <= 100:
            raise CardError("defaults nonnegative and pct 0 to 100")
        if defaults_n > 0:
            blocked.append(rdate)
        else:
            target = balance - amount * pct_n / 100
            if target <= floor:
                hits.append(rdate)
                balance = floor
            else:
                balance = target
        balances.append((rdate, balance))
    return [
        f"loc_balance: {'; '.join(f'{b[0]} {_money(b[1])}' for b in balances)}",
        f"blocked: {' '.join(blocked) if blocked else 'NONE'}",
        f"floor_hit: {' '.join(hits) if hits else 'NONE'}",
        f"final_balance: {_money(balance)}",
    ]


def _minutes(text: str) -> int:
    if not TIME_RE.match(text):
        raise CardError("times must look like 09:30")
    hour, minute = int(text[:2]), int(text[3:])
    if hour > 23 or minute > 59:
        raise CardError("times must be real clock times")
    return hour * 60 + minute


def _want_lock(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity, asof
    tol = _int(_need(params, "tol"), "tol")
    if tol < 0:
        raise CardError("slot tolerance must be nonnegative")
    slots: list[tuple[int, int, str]] = []
    for part in _need(params, "slots").split(","):
        part = part.strip()
        if not part:
            continue
        window, agent = _row_parts(part, 2, "slot")
        if "-" not in window:
            raise CardError("each slot needs start-end")
        start, end = window.split("-", 1)
        slots.append((_minutes(start), _minutes(end), agent))
    if not slots:
        raise CardError("the slot row needs at least one approved window")
    outcomes: list[tuple[str, str, str]] = []
    unscheduled: list[str] = []
    off: list[str] = []
    for row in rows:
        at, agent = _row_parts(row, 2, "open")
        minute = _minutes(at)
        agent_slots = [s for s in slots if s[2] == agent]
        if not agent_slots:
            unscheduled.append(at)
            outcomes.append((at, agent, "UNSCHEDULED"))
        elif any(start - tol <= minute <= end + tol for start, end, _ in agent_slots):
            outcomes.append((at, agent, "OK"))
        else:
            off.append(at)
            outcomes.append((at, agent, "OFF"))
    return [
        f"lock_rows: {'; '.join(f'{o[0]} {o[1]} {o[2]}' for o in outcomes)}",
        f"unscheduled: {' '.join(unscheduled) if unscheduled else 'NONE'}",
        f"off_window: {' '.join(off) if off else 'NONE'}",
        f"verdict: {'PASS' if not unscheduled and not off else 'FAIL'}",
    ]


def _want_mls(params: dict[str, str], rows: list[str], entity: str, asof: datetime.date) -> list[str]:
    del entity
    reset = _int(_need(params, "reset"), "reset")
    list_price = _dec(_need(params, "list"), "list")
    sale = _dec(_need(params, "sale"), "sale")
    if reset <= 0 or list_price <= 0 or sale < 0:
        raise CardError("reset and list must be positive, sale nonnegative")
    events: list[tuple[datetime.date, str]] = []
    for row in rows:
        mday, status = _row_parts(row, 2, "event")
        if status not in {"A", "T", "W", "P"}:
            raise CardError("event status must be A, T, W or P")
        events.append((_md(mday, asof.year), status))
    events.sort()
    for idx in range(1, len(events)):
        if events[idx][0] <= events[idx - 1][0]:
            raise CardError("event dates must be strictly increasing")
    if events[-1][0] > asof:
        raise CardError("the as-of date must follow every event")
    cdom = 0
    runs: list[tuple[datetime.date, datetime.date]] = []
    reset_seen = False
    prev_active_end: datetime.date | None = None
    for idx, (start, status) in enumerate(events):
        end = events[idx + 1][0] if idx + 1 < len(events) else asof
        if status != "A":
            continue
        if prev_active_end is not None and (start - prev_active_end).days >= reset:
            reset_seen = True
        length = (end - start).days
        if length < 0:
            raise CardError("event spans must not be negative")
        cdom += length
        runs.append((start, end))
        prev_active_end = end
    if runs:
        last_start, last_end = runs[-1]
        dom = (last_end - last_start).days if reset_seen else cdom
    else:
        dom = 0
    return [
        f"dom: {dom}",
        f"cdom: {cdom}",
        f"pct_cut: {_s((sale / list_price - 1) * 100, 2)}",
        f"reset: {'YES' if reset_seen else 'NO'}",
    ]


WANTS = {
    "gov-re-hoa-arc-sla-clock": _want_arc,
    "gov-re-hoa-pct-element-dues": _want_dues,
    "gov-re-hoa-reserve-pct-funded": _want_reserve,
    "gov-re-hoa-violation-fine-cap": _want_fine,
    "gov-re-holdover-rent-perdiem": _want_holdover,
    "gov-re-homestead-ag-exemption": _want_exempt,
    "gov-re-hud-mfg-home-affidavit": _want_hud,
    "gov-re-hud1-alta-settlement-tie": _want_alta,
    "gov-re-hvac-roof-capex-amort": _want_capex,
    "gov-re-income-approach-proforma": _want_noi,
    "gov-re-key-fob-turnover-custody": _want_key,
    "gov-re-land-subdivision-yield": _want_land,
    "gov-re-late-fee-grace-cap-audit": _want_late,
    "gov-re-lead-pipe-ust-disclosure": _want_env,
    "gov-re-lease-option-rofo-ics": _want_ics,
    "gov-re-lien-waiver-draw-audit": _want_lien,
    "gov-re-lihtc-ami-rent-limit": _want_lihtc,
    "gov-re-loc-burndown-schedule": _want_loc,
    "gov-re-lockbox-showing-reconcile": _want_lock,
    "gov-re-mls-dom-price-timeline": _want_mls,
}


class _Source:
    __slots__ = ("task_id", "entity", "asof", "params", "rows", "raw", "ids")

    def __init__(self, task_id: str, entity: str, asof: datetime.date, params: dict[str, str], rows: list[str], raw: str) -> None:
        self.task_id = task_id
        self.entity = entity
        self.asof = asof
        self.params = params
        self.rows = rows
        self.raw = raw
        self.ids = [tok for row in rows for tok in [row.split()[0]] if ID_TOKEN_RE.match(tok) and tok.casefold() not in SKIP_IDS]


def _key_value(text: str) -> tuple[str, str] | None:
    match = LINE_RE.match(text)
    if match is None:
        return None
    return match.group(1).strip(), match.group(2).strip()


def _parse_source(text: Any) -> _Source:
    if not isinstance(text, str) or not text.strip():
        raise CardError("the input card is missing")
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise CardError("the input card must be one JSON object") from exc
    if not isinstance(data, dict) or set(data) != {"task_id", "lines"}:
        raise CardError("the input card must have exactly two keys: task_id and lines")
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in TASK_ID_SET:
        raise CardError("task_id must be one of the twenty supported task ids")
    lines = data["lines"]
    if not isinstance(lines, list) or len(lines) != 4:
        raise CardError("the lines array must hold exactly four brief lines")
    pairs: list[tuple[str, str]] = []
    task_line: str | None = None
    pipe_entity: tuple[str, str] | None = None
    for raw in lines:
        if not isinstance(raw, str):
            raise CardError("every brief line must be a string")
        entry = BULLET_RE.sub("", raw.strip())
        if not entry:
            raise CardError("every brief line must not be empty")
        if "<" in entry or ">" in entry:
            raise CardError("angle-bracket placeholders must be replaced with real values")
        if not entry.isascii():
            raise CardError("every brief line must be ASCII")
        parsed = _key_value(entry)
        if parsed is not None:
            key, value = parsed
            if key == "Task":
                task_line = value
            else:
                pairs.append((key, value))
            continue
        if pipe_entity is None:
            match = PIPE_DATE_RE.match(entry)
            if match is not None:
                pipe_entity = (match.group(1).strip(), match.group(2).strip())
    if task_line is not None:
        folded = task_line.casefold()
        if folded in CUE_TO_TASK and CUE_TO_TASK[folded] != task_id:
            raise CardError(f"set task_id to {CUE_TO_TASK[folded]}")
        if task_line in TASK_ID_SET and task_line != task_id:
            raise CardError(f"set task_id to {task_line}")
    names = {name for name, _ in pairs}
    param_key, record_key = PARAM_KEYS[task_id], RECORD_KEYS[task_id]
    if param_key not in names or record_key not in names:
        other = SIGNATURES.get(frozenset(name for name in names if name in set(PARAM_KEYS.values()) | set(RECORD_KEYS.values())))
        if other is not None and other != task_id:
            raise CardError(f"set task_id to {other}")
        missing = [key for key in (param_key, record_key) if key not in names]
        raise CardError("the brief is missing its " + " and ".join(missing) + " row")
    values = dict(pairs)
    if "Entity" in values:
        match = PIPE_DATE_RE.match(values["Entity"])
        if match is None:
            raise CardError("the Entity line must read name | Date: 2027-01-31")
        entity, date_text = match.group(1).strip(), match.group(2).strip()
    elif pipe_entity is not None:
        entity, date_text = pipe_entity
    else:
        raise CardError("the brief is missing its Entity line")
    if not entity:
        raise CardError("the entity name must not be empty")
    asof = _date(date_text)
    if entity not in text or date_text not in text:
        raise CardError("entity and date must be copied from the input card")
    return _Source(task_id, entity, asof, _params(values[param_key]), _rows(values[record_key]), text)


class _Candidate:
    __slots__ = ("task_id", "lines", "proof")

    def __init__(self, task_id: str, lines: list[str], proof: str) -> None:
        self.task_id = task_id
        self.lines = lines
        self.proof = proof


def _parse_candidate(text: str) -> _Candidate:
    raw = (text or "").strip()
    if not raw:
        raise CardError("the output is empty")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise CardError("the output must be one JSON object") from exc
    if not isinstance(data, dict) or set(data) != {"task_id", "lines", "proof"}:
        raise CardError("the output must have exactly task_id, lines and proof")
    task_id, lines, proof = data["task_id"], data["lines"], data["proof"]
    if not isinstance(task_id, str) or task_id not in TASK_ID_SET:
        raise CardError("task_id must be one of the twenty supported task ids")
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16 or not all(isinstance(line, str) and line.isascii() for line in lines):
        raise CardError("lines must be an array of 2 to 16 ASCII strings")
    if not isinstance(proof, str) or not proof:
        raise CardError("proof must be a nonempty digest")
    return _Candidate(task_id, lines, proof)


def _digest(task_id: str, lines: list[str]) -> str:
    blob = json.dumps({"task_id": task_id, "lines": lines}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(blob.encode("ascii")).hexdigest()[:16]


def _label_of(line: str) -> str:
    head = line.split(":", 1)[0]
    return head if re.match(r"^[A-Za-z][A-Za-z0-9 _-]*$", head) else "line"


def _invariant_problem(source: _Source, answer: list[str]) -> str | None:
    task_id = source.task_id
    joined = "\n".join(answer)
    for rid in source.ids:
        if rid not in source.raw or rid not in joined:
            return "a record id was not copied verbatim into the answer"
    try:
        if task_id == "gov-re-hoa-arc-sla-clock":
            days = _int(source.params["days"], "days")
            near = _int(source.params["near"], "near")
            for row, line in zip(source.rows, [a for a in answer if a.startswith("arc_deadlines: ")][0][len("arc_deadlines: "):].split("; ")):
                rid, submitted, pause = _row_parts(row, 3, "application")
                deadline = _date(line.split()[1])
                if deadline != _date(submitted) + datetime.timedelta(days=days + _int(pause, "pause")):
                    return "an ARC deadline does not equal submission plus review days plus pauses"
            declared = int([a for a in answer if a.startswith("arc_passed: ")][0].split(": ")[1])
            if declared < 0 or declared > 3:
                return "the ARC deemed count is outside the record range"
            if near < 0:
                return "the near-window rule is negative"
        elif task_id == "gov-re-hoa-pct-element-dues":
            total = Decimal([a for a in answer if a.startswith("pct_sum: ")][0].split(": ")[1])
            verdict = [a for a in answer if a.startswith("verdict: ")][0].split(": ")[1]
            if (total == Decimal("100")) != (verdict == "PASS"):
                return "the ownership percentage verdict disagrees with its exact sum"
        elif task_id == "gov-re-hoa-reserve-pct-funded":
            ffb = Decimal([a for a in answer if a.startswith("ffb_total: ")][0].split(": ")[1])
            balance = Decimal(source.params["balance"])
            funded = Decimal([a for a in answer if a.startswith("funded_pct: ")][0].split(": ")[1])
            if ffb > 0 and abs(balance * 100 / ffb - funded) > Decimal("0.01"):
                return "the funded percentage does not equal cash over fully funded balance"
        elif task_id == "gov-re-hoa-violation-fine-cap":
            total = Decimal([a for a in answer if a.startswith("fine_total: ")][0].split(": ")[1])
            paid = sum(Decimal(part.split()[1]) for part in [a for a in answer if a.startswith("fine_rows: ")][0][len("fine_rows: "):].split("; "))
            if total != paid:
                return "the fine ledger total does not equal its accrual rows"
        elif task_id == "gov-re-holdover-rent-perdiem":
            total = Decimal([a for a in answer if a.startswith("hold_total: ")][0].split(": ")[1])
            bills = sum(Decimal(part.split()[1]) for part in [a for a in answer if a.startswith("hold_bill: ")][0][len("hold_bill: "):].split("; "))
            if abs(total - bills) > Decimal("0.01"):
                return "the holdover total does not equal its daily billing rows"
        elif task_id == "gov-re-homestead-ag-exemption":
            rows = [a for a in answer if a.startswith("exempt_rows: ")][0][len("exempt_rows: "):].split("; ")
            if sum(1 for part in rows if "H" in part.split()[1]) != int([a for a in answer if a.startswith("homestead_count: ")][0].split(": ")[1]):
                return "the homestead count does not match the exemption codes"
        elif task_id == "gov-re-hud-mfg-home-affidavit":
            if "pre1976" not in joined and "hud_rows" not in joined:
                return "the HUD audit is missing its date or label rows"
        elif task_id == "gov-re-hud1-alta-settlement-tie":
            seller = Decimal([a for a in answer if a.startswith("seller_net: ")][0].split(": ")[1])
            tie = Decimal([a for a in answer if a.startswith("tie_cents: ")][0].split(": ")[1])
            escrow_row = next(row for row in source.rows if row.split()[0] == "E")
            escrow_funding = Decimal(escrow_row.split()[1])
            if int(tie) != int(_q(seller * 100, 0)) - int(_q(escrow_funding * 100, 0)):
                return "the escrow tie does not equal seller net less escrow funding"
        elif task_id == "gov-re-hvac-roof-capex-amort":
            share = Decimal(source.params["share"])
            total = Decimal([a for a in answer if a.startswith("total_payment: ")][0].split(": ")[1])
            tenant = Decimal([a for a in answer if a.startswith("tenant_share: ")][0].split(": ")[1])
            if abs(total * share - tenant) > Decimal("0.01"):
                return "the tenant CAM share does not equal its lease share of amortization"
        elif task_id == "gov-re-income-approach-proforma":
            egi = Decimal([a for a in answer if a.startswith("egi: ")][0].split(": ")[1])
            noi = Decimal([a for a in answer if a.startswith("noi: ")][0].split(": ")[1])
            opex = Decimal(source.params["opex"])
            if abs((egi - opex) - noi) > Decimal("0.01"):
                return "NOI does not equal effective gross income less operating expenses"
        elif task_id == "gov-re-key-fob-turnover-custody":
            cleared = int([a for a in answer if a.startswith("cleared: ")][0].split(": ")[1])
            if not 0 <= cleared <= 3:
                return "the cleared unit count is outside the record range"
        elif task_id == "gov-re-land-subdivision-yield":
            buildable = int([a for a in answer if a.startswith("buildable_sqft: ")][0].split(": ")[1])
            lots = int([a for a in answer if a.startswith("lots: ")][0].split(": ")[1])
            leftover = int([a for a in answer if a.startswith("leftover_sqft: ")][0].split(": ")[1])
            lot = int(source.params["lot"])
            if lots * lot + leftover != buildable or not 0 <= leftover < lot:
                return "lot yield does not partition the buildable square footage"
        elif task_id == "gov-re-late-fee-grace-cap-audit":
            total = Decimal([a for a in answer if a.startswith("excess_total: ")][0].split(": ")[1])
            rows = [a for a in answer if a.startswith("excess_rows: ")][0][len("excess_rows: "):].split("; ")
            if abs(total - sum(Decimal(part.split()[1]) for part in rows)) > Decimal("0.01"):
                return "the excess fee total does not equal its invoice rows"
        elif task_id == "gov-re-lead-pipe-ust-disclosure":
            verdict = [a for a in answer if a.startswith("verdict: ")][0].split(": ")[1]
            lead = [a for a in answer if a.startswith("lead_hits: ")][0].split(": ")[1]
            ust = [a for a in answer if a.startswith("ust_open: ")][0].split(": ")[1]
            if verdict == "PASS" and (lead != "NONE" or ust != "NONE"):
                return "a passing disclosure gate still reports a lead or tank hit"
        elif task_id == "gov-re-lease-option-rofo-ics":
            if answer[0] != "BEGIN:VCALENDAR" or answer[-1] != "END:VCALENDAR":
                return "the calendar body is not wrapped in VCALENDAR"
            if sum(1 for line in answer if line.startswith("DTSTART;VALUE=DATE:")) != 6:
                return "the calendar does not carry one notice and one expiry date per lease"
        elif task_id == "gov-re-lien-waiver-draw-audit":
            draw = Decimal([a for a in answer if a.startswith("draw_total: ")][0].split(": ")[1])
            waiver = Decimal([a for a in answer if a.startswith("waiver_total: ")][0].split(": ")[1])
            if abs(draw - waiver) > Decimal("0.01") and [a for a in answer if a.startswith("verdict: ")][0].endswith("PASS"):
                return "a passing draw audit ties unequal draw and waiver totals"
        elif task_id == "gov-re-lihtc-ami-rent-limit":
            limits = [Decimal(part.split()[1]) for part in [a for a in answer if a.startswith("rent_limits: ")][0][len("rent_limits: "):].split("; ")]
            top = Decimal([a for a in answer if a.startswith("max_rent: ")][0].split(": ")[1])
            if limits and max(limits) != top:
                return "the maximum rent limit is not the largest unit limit"
        elif task_id == "gov-re-loc-burndown-schedule":
            balances = [Decimal(part.split()[1]) for part in [a for a in answer if a.startswith("loc_balance: ")][0][len("loc_balance: "):].split("; ")]
            floor = Decimal(source.params["floor"])
            if any(balance < floor for balance in balances):
                return "an LOC balance fell below its contractual floor"
            if balances != sorted(balances, reverse=True):
                return "the LOC balances are not nonincreasing"
        elif task_id == "gov-re-lockbox-showing-reconcile":
            verdict = [a for a in answer if a.startswith("verdict: ")][0].split(": ")[1]
            off = [a for a in answer if a.startswith("off_window: ")][0].split(": ")[1]
            uns = [a for a in answer if a.startswith("unscheduled: ")][0].split(": ")[1]
            if verdict == "PASS" and (off != "NONE" or uns != "NONE"):
                return "a passing showing audit still reports an off-window or unscheduled open"
        elif task_id == "gov-re-mls-dom-price-timeline":
            dom = int([a for a in answer if a.startswith("dom: ")][0].split(": ")[1])
            cdom = int([a for a in answer if a.startswith("cdom: ")][0].split(": ")[1])
            if not 0 <= dom <= cdom:
                return "current DOM exceeds cumulative DOM"
    except (KeyError, IndexError, ValueError, InvalidOperation):
        return "an answer row is missing or malformed for its invariant"
    return None


def check_runtime(input_text: str, output: str) -> list[str]:
    try:
        source = _parse_source(input_text)
    except CardError as exc:
        return [f"FIX: The input card is invalid: {exc}."]
    try:
        candidate = _parse_candidate(output)
    except CardError as exc:
        return [f"FIX: {exc}."]
    if candidate.task_id != source.task_id:
        return ["FIX: task_id must equal the input card task_id."]
    if candidate.proof != _digest(candidate.task_id, candidate.lines):
        return ["FIX: proof must be the digest of this task_id and lines."]
    try:
        want = WANTS[source.task_id](source.params, source.rows, source.entity, source.asof)
    except CardError as exc:
        return [f"FIX: The input card is invalid: {exc}."]
    if len(candidate.lines) != len(want):
        return [f"FIX: the answer needs {len(want)} rows, not {len(candidate.lines)}."]
    for index, (got, expected) in enumerate(zip(candidate.lines, want)):
        if got != expected:
            return [f"FIX: lines[{index}] does not satisfy the {_label_of(expected)} rule."]
    problem = _invariant_problem(source, candidate.lines)
    if problem is not None:
        return [f"FIX: {problem}."]
    return []


def _rows_equal(got: list[str], expected: list[str]) -> list[str]:
    if got == expected:
        return []
    return ["FAIL: answer lines do not equal the expected card."]


def _source_of(case: dict[str, Any]) -> _Source:
    return _parse_source(str(case.get("input", "")))


def _expected_lines(case: dict[str, Any]) -> list[str]:
    expected = case.get("expected")
    if not isinstance(expected, dict) or not isinstance(expected.get("lines"), list):
        raise CardError("the case expected card is missing")
    return [str(line) for line in expected["lines"]]


def _grade_arc(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-hoa-arc-sla-clock":
        return fixes + ["FAIL: task_id does not match the ARC grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_dues(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-hoa-pct-element-dues":
        return fixes + ["FAIL: task_id does not match the dues grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_reserve(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-hoa-reserve-pct-funded":
        return fixes + ["FAIL: task_id does not match the reserve grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_fine(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-hoa-violation-fine-cap":
        return fixes + ["FAIL: task_id does not match the fine-cap grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_holdover(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-holdover-rent-perdiem":
        return fixes + ["FAIL: task_id does not match the holdover grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_exempt(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-homestead-ag-exemption":
        return fixes + ["FAIL: task_id does not match the exemption grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_hud(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-hud-mfg-home-affidavit":
        return fixes + ["FAIL: task_id does not match the HUD grader."]
    return fixes


def _grade_alta(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-hud1-alta-settlement-tie":
        return fixes + ["FAIL: task_id does not match the ALTA grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_capex(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-hvac-roof-capex-amort":
        return fixes + ["FAIL: task_id does not match the CAPEX grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_noi(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-income-approach-proforma":
        return fixes + ["FAIL: task_id does not match the NOI grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_key(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-key-fob-turnover-custody":
        return fixes + ["FAIL: task_id does not match the key grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_land(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-land-subdivision-yield":
        return fixes + ["FAIL: task_id does not match the land grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_late(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-late-fee-grace-cap-audit":
        return fixes + ["FAIL: task_id does not match the late-fee grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_env(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-lead-pipe-ust-disclosure":
        return fixes + ["FAIL: task_id does not match the environmental grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_ics(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-lease-option-rofo-ics":
        return fixes + ["FAIL: task_id does not match the ICS grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_lien(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-lien-waiver-draw-audit":
        return fixes + ["FAIL: task_id does not match the lien grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_lihtc(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-lihtc-ami-rent-limit":
        return fixes + ["FAIL: task_id does not match the LIHTC grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_loc(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-loc-burndown-schedule":
        return fixes + ["FAIL: task_id does not match the LOC grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_lock(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-lockbox-showing-reconcile":
        return fixes + ["FAIL: task_id does not match the lockbox grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


def _grade_mls(case: dict[str, Any], got: list[str]) -> list[str]:
    source = _source_of(case)
    fixes = _rows_equal(got, _expected_lines(case))
    if source.task_id != "gov-re-mls-dom-price-timeline":
        return fixes + ["FAIL: task_id does not match the MLS grader."]
    problem = _invariant_problem(source, got)
    return fixes + ([f"FAIL: {problem}."] if problem else [])


GRADERS = {
    "gov-re-hoa-arc-sla-clock": _grade_arc,
    "gov-re-hoa-pct-element-dues": _grade_dues,
    "gov-re-hoa-reserve-pct-funded": _grade_reserve,
    "gov-re-hoa-violation-fine-cap": _grade_fine,
    "gov-re-holdover-rent-perdiem": _grade_holdover,
    "gov-re-homestead-ag-exemption": _grade_exempt,
    "gov-re-hud-mfg-home-affidavit": _grade_hud,
    "gov-re-hud1-alta-settlement-tie": _grade_alta,
    "gov-re-hvac-roof-capex-amort": _grade_capex,
    "gov-re-income-approach-proforma": _grade_noi,
    "gov-re-key-fob-turnover-custody": _grade_key,
    "gov-re-land-subdivision-yield": _grade_land,
    "gov-re-late-fee-grace-cap-audit": _grade_late,
    "gov-re-lead-pipe-ust-disclosure": _grade_env,
    "gov-re-lease-option-rofo-ics": _grade_ics,
    "gov-re-lien-waiver-draw-audit": _grade_lien,
    "gov-re-lihtc-ami-rent-limit": _grade_lihtc,
    "gov-re-loc-burndown-schedule": _grade_loc,
    "gov-re-lockbox-showing-reconcile": _grade_lock,
    "gov-re-mls-dom-price-timeline": _grade_mls,
}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    try:
        candidate = _parse_candidate(output)
    except CardError as exc:
        return [f"FAIL: {exc}."]
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != candidate.task_id:
        return ["FAIL: task_id does not match the expected card."]
    if expected.get("proof") != _digest(candidate.task_id, _expected_lines(case)):
        return ["FAIL: the expected card proof is stale."]
    try:
        return GRADERS[candidate.task_id](case, candidate.lines)
    except (CardError, KeyError, IndexError, ValueError, InvalidOperation) as exc:
        return [f"FAIL: the grader could not evaluate this case: {exc}."]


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
    except Exception:  # a malformed card still gets a FIX line, never a traceback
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
