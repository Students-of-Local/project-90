#!/usr/bin/env python3
"""Deterministic renderer for ops-home-life-admin-suite."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

WORKFLOWS = [
    "ops-home-utility-kwh-trend-audit",
    "ops-home-warranty-claim-dossier",
    "ops-home-insurance-policy-gap",
    "ops-home-vehicle-tire-rotate-log",
    "ops-home-meal-prep-macro-split",
    "ops-home-grocery-unit-price-rank",
    "ops-home-medication-refill-ics",
    "ops-home-hvac-filter-interval-ics",
    "ops-home-freezer-fifo-rotation",
    "ops-home-laundry-care-sort-rules",
    "ops-home-houseplant-water-ics",
    "ops-home-medical-eob-bill-check",
    "ops-home-gift-size-preference-db",
    "ops-home-important-docs-vault-qa",
    "ops-home-pantry-allergen-filter",
    "ops-home-airline-miles-expiry-ics",
    "ops-home-snowbird-winterize-list",
    "ops-home-tax-receipt-folder-sort",
    "ops-home-book-lending-tracker",
    "ops-home-kitchen-spice-expiry",
]
WORKFLOW_SET = set(WORKFLOWS)

REQ = {
    "ops-home-utility-kwh-trend-audit": ["account","service","prev_kwh","curr_kwh","prev_cost_cents","curr_cost_cents"],
    "ops-home-warranty-claim-dossier": ["item","purchase_date","warranty_months","extended_months","claim_window_days","today"],
    "ops-home-insurance-policy-gap": ["policy_id","policy_type","deductible_cents","coverage_limit_cents","annual_premium_cents","renewal_date","today"],
    "ops-home-vehicle-tire-rotate-log": ["vehicle","miles","fl_tread_32nds","fr_tread_32nds","rl_tread_32nds","rr_tread_32nds","last_rotate_miles","rotate_interval_miles"],
    "ops-home-meal-prep-macro-split": ["dish","servings","total_calories","total_protein_g","total_carbs_g","total_fat_g"],
    "ops-home-grocery-unit-price-rank": ["basket","items"],
    "ops-home-medication-refill-ics": ["patient","medication","fill_date","day_supply","refills_remaining","today"],
    "ops-home-hvac-filter-interval-ics": ["system_id","filter_size","last_changed_date","interval_days","today","unit_cost_cents"],
    "ops-home-freezer-fifo-rotation": ["freezer","as_of_date","items"],
    "ops-home-laundry-care-sort-rules": ["load_label","items"],
    "ops-home-houseplant-water-ics": ["room","today","plants"],
    "ops-home-medical-eob-bill-check": ["claim_id","eob_allowed_cents","provider_billed_cents","patient_paid_cents","adjustments_cents"],
    "ops-home-gift-size-preference-db": ["recipient","occasion","size_top","size_bottom","allergies","prior_gifts"],
    "ops-home-important-docs-vault-qa": ["household","today","docs"],
    "ops-home-pantry-allergen-filter": ["menu_date","allergens","recipes"],
    "ops-home-airline-miles-expiry-ics": ["account","program","miles_balance","last_activity_date","expiry_months","today"],
    "ops-home-snowbird-winterize-list": ["property_name","depart_date","steps"],
    "ops-home-tax-receipt-folder-sort": ["tax_year","receipts"],
    "ops-home-book-lending-tracker": ["owner","today","loans"],
    "ops-home-kitchen-spice-expiry": ["pantry","today","spices"],
}
ALLOWED = {k: set(v) for k, v in REQ.items()}


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("dup:" + k)
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError("const:" + tok)


def _jload(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _digits_only(s: str) -> bool:
    return bool(s) and all("0" <= ch <= "9" for ch in s)


def _as_text(v: Any, max_len: int = 120) -> str | None:
    if type(v) is not str:
        return None
    s = v.strip()
    if not s or len(s) > max_len:
        return None
    if any(ord(c) < 32 or ord(c) == 127 or unicodedata.category(c) in ("Cc", "Cf") for c in s):
        return None
    return s


def _as_date(v: Any) -> tuple[int, int, int] | None:
    if type(v) is not str or len(v) != 10:
        return None
    if v[4] != "-" or v[7] != "-":
        return None
    y, m, d = v[0:4], v[5:7], v[8:10]
    if not (_digits_only(y) and _digits_only(m) and _digits_only(d)):
        return None
    yi, mi, di = int(y), int(m), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12 or di < 1 or di > 31:
        return None
    if di > _days_in_month(yi, mi):
        return None
    return (yi, mi, di)


def _days_in_month(y: int, m: int) -> int:
    if m in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if m in (4, 6, 9, 11):
        return 30
    leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
    return 29 if leap else 28


def _date_to_ord(d: tuple[int, int, int]) -> int:
    y, m, day = d
    # days from 0000-03-01 algorithm
    y_adj = y - (1 if m <= 2 else 0)
    era = (y_adj if y_adj >= 0 else y_adj - 399) // 400
    yoe = y_adj - era * 400
    mp = m + (12 if m <= 2 else 0)
    doy = (153 * (mp - 3) + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _ord_to_date(n: int) -> tuple[int, int, int]:
    z = n + 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    y = y + (1 if m <= 2 else 0)
    return (y, m, d)


def _fmt_date(d: tuple[int, int, int]) -> str:
    y, m, day = d
    return f"{y:04d}-{m:02d}-{day:02d}"


def _add_days(d: tuple[int, int, int], days: int) -> tuple[int, int, int]:
    return _ord_to_date(_date_to_ord(d) + days)


def _days_between(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    return _date_to_ord(b) - _date_to_ord(a)


def _add_months(d: tuple[int, int, int], months: int) -> tuple[int, int, int]:
    y, m, day = d
    total = (y * 12 + (m - 1)) + months
    ny = total // 12
    nm = total % 12 + 1
    nd = min(day, _days_in_month(ny, nm))
    return (ny, nm, nd)


def _div_he(n: int, d: int) -> int:
    # half-even rounding for integers
    if d == 0:
        raise ValueError("div0")
    neg = (n < 0) != (d < 0)
    an, ad = abs(n), abs(d)
    q = an // ad
    r = an % ad
    doubled = r * 2
    if doubled > ad or (doubled == ad and (q % 2 == 1)):
        q += 1
    return -q if neg else q


def _split_pipe(s: str) -> list[str]:
    if s == "":
        return []
    parts = s.split("|")
    return parts


def _need(task_id: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": task_id, "status": "needs_more_data", "missing": sorted(missing)}


def _bad(task_id: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": code}


def _check_common(task_id: str, fields: Any) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if fields is None:
        return _need(task_id, list(REQ[task_id])), {}
    if type(fields) is not dict:
        return _bad(task_id, "bad_shape"), {}
    if set(fields.keys()) - ALLOWED[task_id]:
        return _bad(task_id, "bad_shape"), {}
    missing = [k for k in REQ[task_id] if k not in fields]
    if missing:
        return _need(task_id, missing), {}
    return None, fields


def _get_text(fields: dict[str, Any], key: str, max_len: int = 120) -> str | None:
    return _as_text(fields.get(key), max_len)


def _get_int(fields: dict[str, Any], key: str, lo: int, hi: int) -> int | None:
    v = fields.get(key)
    if not _is_int(v):
        return None
    if v < lo or v > hi:
        return None
    return v


def _get_date(fields: dict[str, Any], key: str) -> tuple[int, int, int] | None:
    return _as_date(fields.get(key))


def _render_utility(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    account = _get_text(fields, "account", 40)
    service = _get_text(fields, "service", 20)
    prev_kwh = _get_int(fields, "prev_kwh", 0, 1000000)
    curr_kwh = _get_int(fields, "curr_kwh", 0, 1000000)
    prev_cost = _get_int(fields, "prev_cost_cents", 0, 100000000)
    curr_cost = _get_int(fields, "curr_cost_cents", 0, 100000000)
    if account is None or service not in ("electric","gas","water"):
        return _bad(task_id)
    if None in (prev_kwh, curr_kwh, prev_cost, curr_cost):
        return _bad(task_id)
    if prev_kwh <= 0:
        return _bad(task_id)
    kwh_delta = curr_kwh - prev_kwh
    cost_delta = curr_cost - prev_cost
    prev_rate_mills = _div_he(prev_cost * 1000, prev_kwh)
    curr_rate_mills = _div_he(curr_cost * 1000, curr_kwh) if curr_kwh > 0 else 0
    rate_jump_mills = curr_rate_mills - prev_rate_mills
    yoy_pct_bps = _div_he(kwh_delta * 10000, prev_kwh)
    jump_alert = rate_jump_mills >= 50 or yoy_pct_bps >= 1500
    return {
        "task_id": task_id, "status": "valid",
        "account": account, "service": service,
        "kwh_delta": kwh_delta, "cost_delta_cents": cost_delta,
        "prev_rate_mills": prev_rate_mills, "curr_rate_mills": curr_rate_mills,
        "rate_jump_mills": rate_jump_mills, "yoy_pct_bps": yoy_pct_bps,
        "jump_alert": jump_alert,
    }


def _render_warranty(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    item = _get_text(fields, "item", 80)
    purchase = _get_date(fields, "purchase_date")
    warranty_months = _get_int(fields, "warranty_months", 0, 240)
    extended = _get_int(fields, "extended_months", 0, 240)
    claim_window = _get_int(fields, "claim_window_days", 0, 3650)
    today = _get_date(fields, "today")
    if item is None or None in (purchase, warranty_months, extended, claim_window, today):
        return _bad(task_id)
    total_months = warranty_months + extended
    expiry = _add_months(purchase, total_months)
    days_left = _days_between(today, expiry)
    active = days_left >= 0
    window_end = _add_days(purchase, claim_window)
    claim_window_open = _days_between(today, window_end) >= 0
    return {
        "task_id": task_id, "status": "valid",
        "item": item,
        "expiry_date": _fmt_date(expiry),
        "days_left": days_left,
        "active": active,
        "claim_window_open": claim_window_open,
    }


def _render_insurance(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    policy_id = _get_text(fields, "policy_id", 40)
    ptype = _get_text(fields, "policy_type", 20)
    deductible = _get_int(fields, "deductible_cents", 0, 100000000)
    coverage = _get_int(fields, "coverage_limit_cents", 1, 100000000000)
    premium = _get_int(fields, "annual_premium_cents", 0, 100000000)
    renewal = _get_date(fields, "renewal_date")
    today = _get_date(fields, "today")
    if policy_id is None or ptype not in ("home", "auto", "umbrella"):
        return _bad(task_id)
    if None in (deductible, coverage, premium, renewal, today):
        return _bad(task_id)
    if deductible > coverage:
        return _bad(task_id)
    exposure = coverage - deductible
    exposure_pct_bps = _div_he(exposure * 10000, coverage)
    renewal_days = _days_between(today, renewal)
    premium_per_10k_cents = _div_he(premium * 1000000, coverage)
    renewal_soon = 0 <= renewal_days <= 30
    return {
        "task_id": task_id, "status": "valid",
        "policy_id": policy_id, "policy_type": ptype,
        "exposure_cents": exposure,
        "exposure_pct_bps": exposure_pct_bps,
        "renewal_days": renewal_days,
        "premium_per_10k_cents": premium_per_10k_cents,
        "renewal_soon": renewal_soon,
    }


def _render_tire(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    vehicle = _get_text(fields, "vehicle", 60)
    miles = _get_int(fields, "miles", 0, 10000000)
    fl = _get_int(fields, "fl_tread_32nds", 0, 32)
    fr = _get_int(fields, "fr_tread_32nds", 0, 32)
    rl = _get_int(fields, "rl_tread_32nds", 0, 32)
    rr = _get_int(fields, "rr_tread_32nds", 0, 32)
    last_rotate = _get_int(fields, "last_rotate_miles", 0, 10000000)
    interval = _get_int(fields, "rotate_interval_miles", 1, 100000)
    if vehicle is None or None in (miles, fl, fr, rl, rr, last_rotate, interval):
        return _bad(task_id)
    if last_rotate > miles:
        return _bad(task_id)
    treads = [fl, fr, rl, rr]
    min_tread = min(treads)
    avg_tread = _div_he(sum(treads), 4)
    wear_delta = max(treads) - min(treads)
    miles_since = miles - last_rotate
    miles_until = interval - miles_since
    rotate_due = miles_until <= 0
    replace_due = min_tread <= 4
    return {
        "task_id": task_id, "status": "valid",
        "vehicle": vehicle,
        "min_tread_32nds": min_tread,
        "avg_tread_32nds": avg_tread,
        "wear_delta_32nds": wear_delta,
        "miles_since_rotate": miles_since,
        "miles_until_rotate": miles_until,
        "rotate_due": rotate_due,
        "replace_due": replace_due,
    }


def _render_meal(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    dish = _get_text(fields, "dish", 80)
    servings = _get_int(fields, "servings", 1, 1000)
    cal = _get_int(fields, "total_calories", 0, 1000000)
    protein = _get_int(fields, "total_protein_g", 0, 100000)
    carbs = _get_int(fields, "total_carbs_g", 0, 100000)
    fat = _get_int(fields, "total_fat_g", 0, 100000)
    if dish is None or None in (servings, cal, protein, carbs, fat):
        return _bad(task_id)
    return {
        "task_id": task_id, "status": "valid",
        "dish": dish,
        "per_serving_calories": _div_he(cal, servings),
        "per_serving_protein_g": _div_he(protein, servings),
        "per_serving_carbs_g": _div_he(carbs, servings),
        "per_serving_fat_g": _div_he(fat, servings),
        "macro_calories_check": protein * 4 + carbs * 4 + fat * 9,
    }


def _render_grocery(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    basket = _get_text(fields, "basket", 80)
    items_raw = _get_text(fields, "items", 2000)
    if basket is None or items_raw is None:
        return _bad(task_id)
    rows = _split_pipe(items_raw)
    if len(rows) < 1 or len(rows) > 20:
        return _bad(task_id)
    parsed = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _bad(task_id)
        name = parts[0].strip()
        pack_g_s = parts[1].strip()
        price_s = parts[2].strip()
        if not name or len(name) > 60 or any(ord(c) < 32 for c in name):
            return _bad(task_id)
        if not _digits_only(pack_g_s) or not _digits_only(price_s):
            return _bad(task_id)
        pack_g = int(pack_g_s)
        price_cents = int(price_s)
        if pack_g < 1 or pack_g > 100000 or price_cents < 0 or price_cents > 10000000:
            return _bad(task_id)
        key = name.lower()
        if key in seen:
            return _bad(task_id)
        seen.add(key)
        unit_cents_per_100g = _div_he(price_cents * 100, pack_g)
        unit_mills_per_oz = _div_he(price_cents * 283495, pack_g * 10)
        parsed.append((name, unit_cents_per_100g, unit_mills_per_oz, price_cents, pack_g))
    ranked = sorted(parsed, key=lambda x: (x[1], x[0].lower()))
    cheapest = ranked[0]
    priciest = ranked[-1]
    return {
        "task_id": task_id, "status": "valid",
        "basket": basket,
        "cheapest_name": cheapest[0],
        "cheapest_unit_cents_per_100g": cheapest[1],
        "cheapest_unit_mills_per_oz": cheapest[2],
        "priciest_name": priciest[0],
        "priciest_unit_cents_per_100g": priciest[1],
        "priciest_unit_mills_per_oz": priciest[2],
        "item_count": len(ranked),
        "ranked_names": [x[0] for x in ranked],
    }


def _render_med_refill(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    patient = _get_text(fields, "patient", 60)
    med = _get_text(fields, "medication", 80)
    fill = _get_date(fields, "fill_date")
    day_supply = _get_int(fields, "day_supply", 1, 365)
    refills = _get_int(fields, "refills_remaining", 0, 99)
    today = _get_date(fields, "today")
    if patient is None or med is None or None in (fill, day_supply, refills, today):
        return _bad(task_id)
    runout = _add_days(fill, day_supply)
    next_refill = _add_days(runout, -7)
    days_until = _days_between(today, runout)
    refills_left_after = refills - 1 if refills > 0 else 0
    refill_alert = (today >= next_refill) and (refills > 0) and (today <= runout)
    ics = f"BEGIN:VEVENT|SUMMARY:Refill {med}|DTSTART:{_fmt_date(next_refill).replace('-','')}|DTEND:{_fmt_date(runout).replace('-','')}|END:VEVENT"
    return {
        "task_id": task_id, "status": "valid",
        "patient": patient, "medication": med,
        "runout_date": _fmt_date(runout),
        "next_refill_date": _fmt_date(next_refill),
        "days_until_runout": days_until,
        "refills_left_after_next": refills_left_after,
        "refill_alert": refill_alert,
        "ics_event": ics,
    }


def _render_hvac(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    system_id = _get_text(fields, "system_id", 40)
    filter_size = _get_text(fields, "filter_size", 40)
    last = _get_date(fields, "last_changed_date")
    interval = _get_int(fields, "interval_days", 1, 365)
    today = _get_date(fields, "today")
    unit_cost = _get_int(fields, "unit_cost_cents", 0, 100000)
    if system_id is None or filter_size is None or None in (last, interval, today, unit_cost):
        return _bad(task_id)
    next_change = _add_days(last, interval)
    days_until = _days_between(today, next_change)
    overdue = days_until < 0
    annual_repl = _div_he(365, interval)
    if annual_repl < 1:
        annual_repl = 1
    annual_cost = annual_repl * unit_cost
    ics = f"BEGIN:VEVENT|SUMMARY:Change filter {system_id} {filter_size}|DTSTART:{_fmt_date(next_change).replace('-','')}|RRULE:FREQ=DAILY;INTERVAL={interval}|END:VEVENT"
    return {
        "task_id": task_id, "status": "valid",
        "system_id": system_id, "filter_size": filter_size,
        "next_change_date": _fmt_date(next_change),
        "days_until_change": days_until,
        "overdue": overdue,
        "annual_replacements": annual_repl,
        "annual_cost_cents": annual_cost,
        "ics_event": ics,
    }


def _render_freezer(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    freezer = _get_text(fields, "freezer", 60)
    as_of = _get_date(fields, "as_of_date")
    items_raw = _get_text(fields, "items", 3000)
    if freezer is None or as_of is None or items_raw is None:
        return _bad(task_id)
    rows = _split_pipe(items_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _bad(task_id)
    parsed = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 4:
            return _bad(task_id)
        name = parts[0].strip()
        qty_s = parts[1].strip()
        frozen_s = parts[2].strip()
        shelf_s = parts[3].strip()
        if not name or len(name) > 60 or any(ord(c) < 32 for c in name):
            return _bad(task_id)
        if not _digits_only(qty_s) or not _digits_only(shelf_s):
            return _bad(task_id)
        qty = int(qty_s)
        shelf = int(shelf_s)
        frozen = _as_date(frozen_s)
        if qty < 1 or qty > 999 or shelf < 1 or shelf > 3650 or frozen is None:
            return _bad(task_id)
        key = name.lower()
        if key in seen:
            return _bad(task_id)
        seen.add(key)
        expiry = _add_days(frozen, shelf)
        days_left = _days_between(as_of, expiry)
        parsed.append((name, qty, _fmt_date(expiry), days_left))
    expired = sorted([p[0] for p in parsed if p[3] < 0], key=lambda x: x.lower())
    non_expired = sorted([p for p in parsed if p[3] >= 0], key=lambda x: (x[3], x[0].lower()))
    eat_first = [p[0] for p in non_expired[:3]]
    return {
        "task_id": task_id, "status": "valid",
        "freezer": freezer,
        "item_count": len(parsed),
        "expired_names": expired,
        "eat_first_names": eat_first,
        "expired_count": len(expired),
    }


def _render_laundry(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    load_label = _get_text(fields, "load_label", 60)
    items_raw = _get_text(fields, "items", 3000)
    if load_label is None or items_raw is None:
        return _bad(task_id)
    rows = _split_pipe(items_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _bad(task_id)
    parsed = []
    for row in rows:
        parts = row.split(":")
        if len(parts) != 4:
            return _bad(task_id)
        garment = parts[0].strip()
        color = parts[1].strip().lower()
        temp = parts[2].strip().lower()
        cycle = parts[3].strip().lower()
        if not garment or len(garment) > 60:
            return _bad(task_id)
        if color not in ("white","light","dark"):
            return _bad(task_id)
        if temp not in ("cold","warm","hot"):
            return _bad(task_id)
        if cycle not in ("delicate","normal","heavy"):
            return _bad(task_id)
        parsed.append((garment, color, temp, cycle))
    colors = {p[1] for p in parsed}
    temps = {p[2] for p in parsed}
    cycles = {p[3] for p in parsed}
    mixed = len(colors) > 1
    # sort rules: most restrictive wins
    if "dark" in colors:
        sort_color = "dark"
    elif "light" in colors:
        sort_color = "light"
    else:
        sort_color = "white"
    if "cold" in temps:
        sort_temp = "cold"
    elif "warm" in temps:
        sort_temp = "warm"
    else:
        sort_temp = "hot"
    if "delicate" in cycles:
        sort_cycle = "delicate"
    elif "normal" in cycles:
        sort_cycle = "normal"
    else:
        sort_cycle = "heavy"
    warnings = []
    if mixed:
        warnings.append("separate" + "-colors")
    if "white" in colors and "dark" in colors:
        warnings.append("bleed" + "-risk")
    if "delicate" in cycles and "heavy" in cycles:
        warnings.append("cycle" + "-conflict")
    warnings = sorted(set(warnings))
    return {
        "task_id": task_id, "status": "valid",
        "load_label": load_label,
        "item_count": len(parsed),
        "sort_color": sort_color,
        "sort_temp": sort_temp,
        "sort_cycle": sort_cycle,
        "mixed_colors": mixed,
        "warnings": warnings,
    }


def _render_plants(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    room = _get_text(fields, "room", 60)
    today = _get_date(fields, "today")
    plants_raw = _get_text(fields, "plants", 3000)
    if room is None or today is None or plants_raw is None:
        return _bad(task_id)
    rows = _split_pipe(plants_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _bad(task_id)
    parsed = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        # name:cadence_days:last_watered_date (date has colons? no, date is YYYY-MM-DD)
        if len(parts) != 3:
            return _bad(task_id)
        name = parts[0].strip()
        cad_s = parts[1].strip()
        last_s = parts[2].strip()
        if not name or len(name) > 60:
            return _bad(task_id)
        if not _digits_only(cad_s):
            return _bad(task_id)
        cad = int(cad_s)
        last = _as_date(last_s)
        if cad < 1 or cad > 365 or last is None:
            return _bad(task_id)
        key = name.lower()
        if key in seen:
            return _bad(task_id)
        seen.add(key)
        due = _add_days(last, cad)
        parsed.append((name, cad, last, due))
    parsed_sorted = sorted(parsed, key=lambda x: (_date_to_ord(x[3]), x[0].lower()))
    overdue = sorted([p[0] for p in parsed if _days_between(today, p[3]) < 0], key=lambda x: x.lower())
    next_due = parsed_sorted[0]
    events = []
    for p in sorted(parsed, key=lambda x: (x[0].lower())):
        ds = _fmt_date(p[3]).replace("-", "")
        events.append(f"BEGIN:VEVENT|SUMMARY:Water {p[0]}|DTSTART:{ds}|RRULE:FREQ=DAILY;INTERVAL={p[1]}|END:VEVENT")
    return {
        "task_id": task_id, "status": "valid",
        "room": room,
        "plant_count": len(parsed),
        "next_due_name": next_due[0],
        "next_due_date": _fmt_date(next_due[3]),
        "overdue_names": overdue,
        "ics_events": events,
    }


def _render_eob(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    claim_id = _get_text(fields, "claim_id", 60)
    allowed = _get_int(fields, "eob_allowed_cents", 0, 100000000)
    billed = _get_int(fields, "provider_billed_cents", 0, 100000000)
    paid = _get_int(fields, "patient_paid_cents", 0, 100000000)
    adjustments = _get_int(fields, "adjustments_cents", 0, 100000000)
    if claim_id is None or None in (allowed, billed, paid, adjustments):
        return _bad(task_id)
    billed_minus_allowed = billed - allowed
    expected_patient = allowed - adjustments
    if expected_patient < 0:
        expected_patient = 0
    overpay = paid - expected_patient if paid > expected_patient else 0
    underpay = expected_patient - paid if expected_patient > paid else 0
    mismatch = (overpay != 0) or (underpay != 0) or (billed < allowed)
    return {
        "task_id": task_id, "status": "valid",
        "claim_id": claim_id,
        "billed_minus_allowed_cents": billed_minus_allowed,
        "expected_patient_cents": expected_patient,
        "overpay_cents": overpay,
        "underpay_cents": underpay,
        "mismatch": mismatch,
    }


def _render_gift(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    recipient = _get_text(fields, "recipient", 60)
    occasion = _get_text(fields, "occasion", 60)
    size_top = _get_text(fields, "size_top", 20)
    size_bottom = _get_text(fields, "size_bottom", 20)
    allergies = _get_text(fields, "allergies", 200)
    prior = _get_text(fields, "prior_gifts", 500)
    if None in (recipient, occasion, size_top, size_bottom, allergies, prior):
        return _bad(task_id)
    prior_items = [] if prior == "none" else [p.strip() for p in _split_pipe(prior) if p.strip()]
    for p in prior_items:
        if len(p) > 60:
            return _bad(task_id)
    allergy_flags = [] if allergies.lower() == "none" else sorted({a.strip().lower() for a in allergies.split(",") if a.strip()})
    for a in allergy_flags:
        if len(a) > 40:
            return _bad(task_id)
    seen = set()
    deduped = []
    for p in prior_items:
        k = p.lower()
        if k not in seen:
            seen.add(k)
            deduped.append(p)
    repeat_risk = len(deduped) != len(prior_items)
    suggestion_note = f"size {size_top}/{size_bottom}; avoid {','.join(allergy_flags) if allergy_flags else 'none'}"
    return {
        "task_id": task_id, "status": "valid",
        "recipient": recipient,
        "occasion": occasion,
        "size_profile": f"{size_top}/{size_bottom}",
        "allergy_flags": allergy_flags,
        "prior_gift_count": len(prior_items),
        "repeat_risk": repeat_risk,
        "suggestion_note": suggestion_note,
    }


def _render_docs(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    household = _get_text(fields, "household", 60)
    today = _get_date(fields, "today")
    docs_raw = _get_text(fields, "docs", 3000)
    if household is None or today is None or docs_raw is None:
        return _bad(task_id)
    rows = _split_pipe(docs_raw)
    if len(rows) < 1 or len(rows) > 40:
        return _bad(task_id)
    missing = []
    expired = []
    stale = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        # name:present:last_reviewed_date:expires_date_or_na
        if len(parts) != 4:
            return _bad(task_id)
        name = parts[0].strip()
        present = parts[1].strip().lower()
        reviewed = _as_date(parts[2].strip())
        exp_s = parts[3].strip()
        if not name or len(name) > 60 or present not in ("yes", "no"):
            return _bad(task_id)
        if reviewed is None:
            return _bad(task_id)
        key = name.lower()
        if key in seen:
            return _bad(task_id)
        seen.add(key)
        if present == "no":
            missing.append(name)
            continue
        if exp_s.lower() != "na":
            exp = _as_date(exp_s)
            if exp is None:
                return _bad(task_id)
            if _days_between(today, exp) < 0:
                expired.append(name)
        age_days = _days_between(reviewed, today)
        if age_days > 365:
            stale.append(name)
    missing = sorted(missing, key=lambda x: x.lower())
    expired = sorted(expired, key=lambda x: x.lower())
    stale = sorted(stale, key=lambda x: x.lower())
    action = len(missing) + len(expired) + len(stale)
    return {
        "task_id": task_id, "status": "valid",
        "household": household,
        "doc_count": len(rows),
        "missing_names": missing,
        "expired_names": expired,
        "stale_names": stale,
        "action_count": action,
    }


def _render_pantry_allergen(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    menu_date = _get_date(fields, "menu_date")
    allergens_raw = _get_text(fields, "allergens", 200)
    recipes_raw = _get_text(fields, "recipes", 4000)
    if menu_date is None or allergens_raw is None or recipes_raw is None:
        return _bad(task_id)
    allergen_list = [] if allergens_raw.lower() == "none" else [a.strip().lower() for a in allergens_raw.split("|") if a.strip()]
    for a in allergen_list:
        if len(a) > 40:
            return _bad(task_id)
    allergen_set = set(allergen_list)
    rows = _split_pipe(recipes_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _bad(task_id)
    safe = []
    unsafe = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 2:
            return _bad(task_id)
        name = parts[0].strip()
        ings_raw = parts[1].strip()
        if not name or len(name) > 60:
            return _bad(task_id)
        key = name.lower()
        if key in seen:
            return _bad(task_id)
        seen.add(key)
        ings = [i.strip().lower() for i in ings_raw.split(";") if i.strip()]
        if not ings:
            return _bad(task_id)
        bad_hit = any(
            (lambda toks_a, toks_i: bool(toks_a) and any(
                all(ti == ta or ti == ta + "s" or ti == ta + "es" for ta, ti in zip(toks_a, toks_i[k : k + len(toks_a)]))
                for k in range(len(toks_i) - len(toks_a) + 1)
            ))(
                "".join(ch if ch.isalnum() else " " for ch in a).split(),
                "".join(ch if ch.isalnum() else " " for ch in i).split(),
            )
            for a in allergen_set
            for i in ings
        )
        if bad_hit:
            unsafe.append(name)
        else:
            safe.append(name)
    safe = sorted(safe, key=lambda x: x.lower())
    unsafe = sorted(unsafe, key=lambda x: x.lower())
    return {
        "task_id": task_id, "status": "valid",
        "menu_date": _fmt_date(menu_date),
        "recipe_count": len(rows),
        "safe_recipes": safe,
        "unsafe_recipes": unsafe,
        "unsafe_count": len(unsafe),
    }


def _render_miles(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    account = _get_text(fields, "account", 60)
    program = _get_text(fields, "program", 60)
    miles = _get_int(fields, "miles_balance", 0, 100000000)
    last = _get_date(fields, "last_activity_date")
    exp_months = _get_int(fields, "expiry_months", 1, 120)
    today = _get_date(fields, "today")
    if account is None or program is None or None in (miles, last, exp_months, today):
        return _bad(task_id)
    expiry = _add_months(last, exp_months)
    days_until = _days_between(today, expiry)
    if days_until < 0:
        status = "expired"
    elif days_until <= 30:
        status = "expiring_soon"
    else:
        status = "active"
    ics = f"BEGIN:VEVENT|SUMMARY:Miles expiry {program}|DTSTART:{_fmt_date(expiry).replace('-','')}|END:VEVENT"
    return {
        "task_id": task_id, "status": "valid",
        "account": account, "program": program,
        "expiry_date": _fmt_date(expiry),
        "days_until_expiry": days_until,
        "expiry_status": status,
        "ics_event": ics,
    }


def _render_winterize(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    prop = _get_text(fields, "property_name", 80)
    depart = _get_date(fields, "depart_date")
    steps_raw = _get_text(fields, "steps", 3000)
    if prop is None or depart is None or steps_raw is None:
        return _bad(task_id)
    rows = _split_pipe(steps_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _bad(task_id)
    parsed = []
    seen_orders = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _bad(task_id)
        order_s = parts[0].strip()
        task = parts[1].strip()
        done = parts[2].strip().lower()
        if not _digits_only(order_s) or not task or len(task) > 80:
            return _bad(task_id)
        order = int(order_s)
        if order < 1 or order > 999 or done not in ("yes","no"):
            return _bad(task_id)
        if order in seen_orders:
            return _bad(task_id)
        seen_orders.add(order)
        parsed.append((order, task, done == "yes"))
    parsed_sorted = sorted(parsed, key=lambda x: x[0])
    pending = [f"{p[0]}:{p[1]}" for p in parsed_sorted if not p[2]]
    next_step = pending[0] if pending else "none"
    checklist = [f"{p[0]}:{p[1]}:{'yes' if p[2] else 'no'}" for p in parsed_sorted]
    return {
        "task_id": task_id, "status": "valid",
        "property_name": prop,
        "depart_date": _fmt_date(depart),
        "step_count": len(parsed_sorted),
        "pending_steps": pending,
        "next_step": next_step,
        "all_done": len(pending) == 0,
        "checklist": checklist,
    }


def _render_tax(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    tax_year = _get_int(fields, "tax_year", 2000, 2100)
    receipts_raw = _get_text(fields, "receipts", 4000)
    if tax_year is None or receipts_raw is None:
        return _bad(task_id)
    rows = _split_pipe(receipts_raw)
    if len(rows) < 1 or len(rows) > 50:
        return _bad(task_id)
    totals = {"medical":0,"charity":0,"home_office":0,"supplies":0,"other":0}
    total = 0
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _bad(task_id)
        vendor = parts[0].strip()
        amount_s = parts[1].strip()
        cat = parts[2].strip().lower()
        if not vendor or len(vendor) > 60:
            return _bad(task_id)
        if not _digits_only(amount_s) or cat not in totals:
            return _bad(task_id)
        amount = int(amount_s)
        if amount < 0 or amount > 100000000:
            return _bad(task_id)
        totals[cat] += amount
        total += amount
    largest_cat = sorted(totals.items(), key=lambda x: (-x[1], x[0]))[0][0]
    audit_flag = total >= 500000 or totals["charity"] >= 250000
    return {
        "task_id": task_id, "status": "valid",
        "tax_year": tax_year,
        "receipt_count": len(rows),
        "total_cents": total,
        "by_category_cents": {k: totals[k] for k in sorted(totals.keys())},
        "largest_category": largest_cat,
        "audit_flag": audit_flag,
    }


def _render_loans(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    owner = _get_text(fields, "owner", 60)
    today = _get_date(fields, "today")
    loans_raw = _get_text(fields, "loans", 4000)
    if owner is None or today is None or loans_raw is None:
        return _bad(task_id)
    rows = _split_pipe(loans_raw)
    if len(rows) < 1 or len(rows) > 50:
        return _bad(task_id)
    overdue = []
    active = 0
    for row in rows:
        parts = row.split(":")
        # item:borrower:loan_date:returned
        if len(parts) != 4:
            return _bad(task_id)
        item = parts[0].strip()
        borrower = parts[1].strip()
        loan_date = _as_date(parts[2].strip())
        returned = parts[3].strip().lower()
        if not item or not borrower or len(item) > 60 or len(borrower) > 60:
            return _bad(task_id)
        if loan_date is None or returned not in ("yes","no"):
            return _bad(task_id)
        if returned == "no":
            active += 1
            days_out = _days_between(loan_date, today)
            if days_out > 30:
                overdue.append(f"{item}:{borrower}:{days_out}")
    overdue_sorted = sorted(overdue, key=lambda x: x.lower())
    return {
        "task_id": task_id, "status": "valid",
        "owner": owner,
        "loan_count": len(rows),
        "overdue_items": overdue_sorted,
        "overdue_count": len(overdue_sorted),
        "active_count": active,
    }


def _render_spices(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    pantry = _get_text(fields, "pantry", 60)
    today = _get_date(fields, "today")
    spices_raw = _get_text(fields, "spices", 4000)
    if pantry is None or today is None or spices_raw is None:
        return _bad(task_id)
    rows = _split_pipe(spices_raw)
    if len(rows) < 1 or len(rows) > 60:
        return _bad(task_id)
    expired = []
    fresh = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        # name:opened_date:shelf_life_months
        if len(parts) != 3:
            return _bad(task_id)
        name = parts[0].strip()
        opened = _as_date(parts[1].strip())
        shelf_s = parts[2].strip()
        if not name or len(name) > 60 or opened is None or not _digits_only(shelf_s):
            return _bad(task_id)
        shelf_months = int(shelf_s)
        if shelf_months < 1 or shelf_months > 120:
            return _bad(task_id)
        key = name.lower()
        if key in seen:
            return _bad(task_id)
        seen.add(key)
        expiry = _add_months(opened, shelf_months)
        if _days_between(today, expiry) < 0:
            expired.append(name)
        else:
            fresh.append(name)
    expired = sorted(expired, key=lambda x: x.lower())
    fresh = sorted(fresh, key=lambda x: x.lower())
    return {
        "task_id": task_id, "status": "valid",
        "pantry": pantry,
        "spice_count": len(rows),
        "expired_names": expired,
        "fresh_names": fresh,
        "restock_count": len(expired),
    }


HANDLERS = {
    "ops-home-utility-kwh-trend-audit": _render_utility,
    "ops-home-warranty-claim-dossier": _render_warranty,
    "ops-home-insurance-policy-gap": _render_insurance,
    "ops-home-vehicle-tire-rotate-log": _render_tire,
    "ops-home-meal-prep-macro-split": _render_meal,
    "ops-home-grocery-unit-price-rank": _render_grocery,
    "ops-home-medication-refill-ics": _render_med_refill,
    "ops-home-hvac-filter-interval-ics": _render_hvac,
    "ops-home-freezer-fifo-rotation": _render_freezer,
    "ops-home-laundry-care-sort-rules": _render_laundry,
    "ops-home-houseplant-water-ics": _render_plants,
    "ops-home-medical-eob-bill-check": _render_eob,
    "ops-home-gift-size-preference-db": _render_gift,
    "ops-home-important-docs-vault-qa": _render_docs,
    "ops-home-pantry-allergen-filter": _render_pantry_allergen,
    "ops-home-airline-miles-expiry-ics": _render_miles,
    "ops-home-snowbird-winterize-list": _render_winterize,
    "ops-home-tax-receipt-folder-sort": _render_tax,
    "ops-home-book-lending-tracker": _render_loans,
    "ops-home-kitchen-spice-expiry": _render_spices,
}


def process_envelope(obj: Any) -> dict[str, Any]:
    if type(obj) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    if set(obj.keys()) != {"workflow", "fields"}:
        wf = obj.get("workflow")
        if type(wf) is str and wf in WORKFLOW_SET:
            return _bad(wf, "bad_shape")
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = obj["workflow"]
    if type(wf) is not str or wf not in WORKFLOW_SET:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    err, fields = _check_common(wf, obj["fields"])
    if err is not None:
        return err
    return HANDLERS[wf](wf, fields)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="Path to JSON input file; reads stdin if omitted")
    args = ap.parse_args()
    if args.input:
        raw = Path(args.input).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    try:
        obj = _jload(raw)
    except Exception:
        print("FIX: input must be valid JSON object with workflow and fields.")
        sys.exit(1)
    out = process_envelope(obj)
    if out.get("status") == "invalid" and out.get("task_id") == "unknown":
        print("FIX: " + str(out.get("error", "bad_shape")))
        sys.exit(1)
    sys.stdout.write(json.dumps(out, separators=(",",":"), sort_keys=True))


if __name__ == "__main__":
    main()
