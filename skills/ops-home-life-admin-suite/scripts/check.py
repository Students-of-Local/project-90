#!/usr/bin/env python3
"""Independent checker for ops-home-life-admin-suite."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_TO_WF = {
    "Monthly utility bills CSV (kWh/therms/CCF) to rate-jump & usage YoY audit": "ops-home-utility-kwh-trend-audit",
    "Appliance purchase & extended-warranty CSV to active coverage-expiry JSON": "ops-home-warranty-claim-dossier",
    "Home/auto/umbrella policies CSV to deductible exposure & renewal .ics": "ops-home-insurance-policy-gap",
    "Vehicle tire tread-depth (32nds) & rotation CSV to wear-delta alerts": "ops-home-vehicle-tire-rotate-log",
    "Batch-cooked pot ingredients + container count to per-portion macro CSV": "ops-home-meal-prep-macro-split",
    "Store item sizes (oz/lb/g/ct) & prices CSV to $/100g & $/oz value rank": "ops-home-grocery-unit-price-rank",
    "Prescription fill-date, day-supply & refills CSV to T-7d refill .ics": "ops-home-medication-refill-ics",
    "Home filter dimensions & change intervals CSV to .ics & annual order": "ops-home-hvac-filter-interval-ics",
    "Deep-freezer inventory CSV + shelf-life months to FIFO eat-first queue": "ops-home-freezer-fifo-rotation",
    "Wardrobe garment care-label CSV to color/temp/cycle load-batch rules": "ops-home-laundry-care-sort-rules",
    "Houseplant inventory CSV (species, cadence days) to grouped care .ics": "ops-home-houseplant-water-ics",
    "Insurance EOB allowed-cents vs medical provider bill CSV to mismatch audit": "ops-home-medical-eob-bill-check",
    "Family clothing sizes, allergies & past gift log CSV to no-repeat matrix": "ops-home-gift-size-preference-db",
    "Household vital-documents inventory CSV to missing & expired scan audit": "ops-home-important-docs-vault-qa",
    "Weekly meal recipes + ingredient labels + allergen list to safe menu CSV": "ops-home-pantry-allergen-filter",
    "Travel loyalty points CSV (last activity, expiry rules) to .ics alerts": "ops-home-airline-miles-expiry-ics",
    "Seasonal property shutdown rules & valves CSV to ordered shutoff steps": "ops-home-snowbird-winterize-list",
    "Tax-year deductible receipts CSV to IRS schedule bucket & cent tie-out": "ops-home-tax-receipt-folder-sort",
    "Personal book & tool loan log CSV to >30-day overdue borrower digest": "ops-home-book-lending-tracker",
    "Pantry spices & baking staples CSV to potency-expired restock list": "ops-home-kitchen-spice-expiry",
}
WF_SET = set(TITLE_TO_WF.values())

REQUIRED = {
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
ALLOWED = {k: set(v) for k, v in REQUIRED.items()}


def _load_json(text: str) -> Any:
    def _reject_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError("duplicate key")
            obj[k] = v
        return obj
    def _reject_const(x: str) -> Any:
        raise ValueError("bad const")
    return json.loads(text, object_pairs_hook=_reject_dups, parse_constant=_reject_const)


def _is_num(v: Any) -> bool:
    return type(v) is int


def _text_ok(v: Any, limit: int = 120) -> str | None:
    if type(v) is not str:
        return None
    t = v.strip()
    if not t or len(t) > limit:
        return None
    for ch in t:
        o = ord(ch)
        if o < 32 or o == 127 or unicodedata.category(ch) in ("Cc", "Cf"):
            return None
    return t


def _digits(s: str) -> bool:
    return len(s) > 0 and all("0" <= c <= "9" for c in s)


def _date_tuple(v: Any) -> tuple[int, int, int] | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    ys, ms, ds = v[0:4], v[5:7], v[8:10]
    if not (_digits(ys) and _digits(ms) and _digits(ds)):
        return None
    y, m, d = int(ys), int(ms), int(ds)
    if y < 1900 or y > 2100 or m < 1 or m > 12 or d < 1 or d > 31:
        return None
    if d > _mon_days(y, m):
        return None
    return (y, m, d)


def _mon_days(y: int, m: int) -> int:
    if m == 2:
        leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
        return 29 if leap else 28
    if m in (4, 6, 9, 11):
        return 30
    return 31


def _date_ord(d: tuple[int,int,int]) -> int:
    y, m, day = d
    y2 = y - (1 if m <= 2 else 0)
    era = (y2 if y2 >= 0 else y2 - 399) // 400
    yoe = y2 - era * 400
    mp = m + (12 if m <= 2 else 0)
    doy = (153 * (mp - 3) + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _ord_to_dateval(n: int) -> tuple[int,int,int]:
    z = n + 719468
    era = (z // 146097) if z >= 0 else -((-z + 146096) // 146097)
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    year = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + 3 if mp < 10 else mp - 9
    year = year + (1 if month <= 2 else 0)
    return (year, month, day)


def _fmt(d: tuple[int,int,int]) -> str:
    return f"{d[0]:04d}-{d[1]:02d}-{d[2]:02d}"


def _plus_days(d: tuple[int,int,int], n: int) -> tuple[int,int,int]:
    return _ord_to_dateval(_date_ord(d) + n)


def _days_diff(a: tuple[int,int,int], b: tuple[int,int,int]) -> int:
    return _date_ord(b) - _date_ord(a)


def _plus_months(d: tuple[int,int,int], months: int) -> tuple[int,int,int]:
    y, m, day = d
    total = y * 12 + (m - 1) + months
    ny = total // 12
    nm = total % 12 + 1
    nd = min(day, _mon_days(ny, nm))
    return (ny, nm, nd)


def _half_even(n: int, d: int) -> int:
    if d == 0:
        raise ValueError("div0")
    negative = (n < 0) ^ (d < 0)
    an, ad = abs(n), abs(d)
    q = an // ad
    r = an % ad
    twice = r * 2
    if twice > ad or (twice == ad and (q % 2 == 1)):
        q += 1
    return -q if negative else q


def _split_items(s: str) -> list[str]:
    return s.split("|")


def _err(task_id: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": code}


def _need(task_id: str, missing: list[str]) -> dict[str, Any]:
    miss = sorted(missing)
    return {"task_id": task_id, "status": "needs_more_data", "missing": miss}


def _precheck(task_id: str, fields: Any) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if fields is None:
        return _need(task_id, list(REQUIRED[task_id])), {}
    if type(fields) is not dict:
        return _err(task_id, "bad_shape"), {}
    if set(fields.keys()) - ALLOWED[task_id]:
        return _err(task_id, "bad_shape"), {}
    miss = [k for k in REQUIRED[task_id] if k not in fields]
    if miss:
        return _need(task_id, miss), {}
    return None, fields


def _expect_text(fields: dict[str, Any], k: str, lim: int = 120) -> str | None:
    return _text_ok(fields.get(k), lim)


def _expect_int(fields: dict[str, Any], k: str, lo: int, hi: int) -> int | None:
    v = fields.get(k)
    if not _is_num(v) or v < lo or v > hi:
        return None
    return v


def _expect_date(fields: dict[str, Any], k: str) -> tuple[int,int,int] | None:
    return _date_tuple(fields.get(k))


def _wf_utility(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    account = _expect_text(f, "account", 40)
    service = _expect_text(f, "service", 20)
    prev_kwh = _expect_int(f, "prev_kwh", 0, 1000000)
    curr_kwh = _expect_int(f, "curr_kwh", 0, 1000000)
    prev_cost = _expect_int(f, "prev_cost_cents", 0, 100000000)
    curr_cost = _expect_int(f, "curr_cost_cents", 0, 100000000)
    if account is None or service not in ("electric","gas","water"):
        return _err(task_id)
    if None in (prev_kwh, curr_kwh, prev_cost, curr_cost) or prev_kwh <= 0:
        return _err(task_id)
    kwh_delta = curr_kwh - prev_kwh
    cost_delta = curr_cost - prev_cost
    prev_rate = _half_even(prev_cost * 1000, prev_kwh)
    curr_rate = _half_even(curr_cost * 1000, curr_kwh) if curr_kwh > 0 else 0
    jump = curr_rate - prev_rate
    yoy = _half_even(kwh_delta * 10000, prev_kwh)
    alert = jump >= 50 or yoy >= 1500
    return {"task_id":task_id,"status":"valid","account":account,"service":service,"kwh_delta":kwh_delta,"cost_delta_cents":cost_delta,"prev_rate_mills":prev_rate,"curr_rate_mills":curr_rate,"rate_jump_mills":jump,"yoy_pct_bps":yoy,"jump_alert":alert}


def _wf_warranty(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    item = _expect_text(f, "item", 80)
    purchase = _expect_date(f, "purchase_date")
    wm = _expect_int(f, "warranty_months", 0, 240)
    em = _expect_int(f, "extended_months", 0, 240)
    cw = _expect_int(f, "claim_window_days", 0, 3650)
    today = _expect_date(f, "today")
    if item is None or None in (purchase, wm, em, cw, today):
        return _err(task_id)
    expiry = _plus_months(purchase, wm + em)
    days_left = _days_diff(today, expiry)
    window_end = _plus_days(purchase, cw)
    return {"task_id":task_id,"status":"valid","item":item,"expiry_date":_fmt(expiry),"days_left":days_left,"active":days_left >= 0,"claim_window_open":_days_diff(today, window_end) >= 0}


def _wf_insurance(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    policy_id = _expect_text(f, "policy_id", 40)
    ptype = _expect_text(f, "policy_type", 20)
    deductible = _expect_int(f, "deductible_cents", 0, 100000000)
    coverage = _expect_int(f, "coverage_limit_cents", 1, 100000000000)
    premium = _expect_int(f, "annual_premium_cents", 0, 100000000)
    renewal = _expect_date(f, "renewal_date")
    today = _expect_date(f, "today")
    if policy_id is None or ptype not in ("home","auto","umbrella"):
        return _err(task_id)
    if None in (deductible, coverage, premium, renewal, today) or deductible > coverage:
        return _err(task_id)
    exposure = coverage - deductible
    return {"task_id":task_id,"status":"valid","policy_id":policy_id,"policy_type":ptype,"exposure_cents":exposure,"exposure_pct_bps":_half_even(exposure*10000, coverage),"renewal_days":_days_diff(today, renewal),"premium_per_10k_cents":_half_even(premium*1000000, coverage),"renewal_soon":0 <= _days_diff(today, renewal) <= 30}


def _wf_tire(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    vehicle = _expect_text(f, "vehicle", 60)
    miles = _expect_int(f, "miles", 0, 10000000)
    fl = _expect_int(f, "fl_tread_32nds", 0, 32)
    fr = _expect_int(f, "fr_tread_32nds", 0, 32)
    rl = _expect_int(f, "rl_tread_32nds", 0, 32)
    rr = _expect_int(f, "rr_tread_32nds", 0, 32)
    last = _expect_int(f, "last_rotate_miles", 0, 10000000)
    interval = _expect_int(f, "rotate_interval_miles", 1, 100000)
    if vehicle is None or None in (miles, fl, fr, rl, rr, last, interval) or last > miles:
        return _err(task_id)
    vals = [fl, fr, rl, rr]
    since = miles - last
    until = interval - since
    return {"task_id":task_id,"status":"valid","vehicle":vehicle,"min_tread_32nds":min(vals),"avg_tread_32nds":_half_even(sum(vals),4),"wear_delta_32nds":max(vals)-min(vals),"miles_since_rotate":since,"miles_until_rotate":until,"rotate_due":until <= 0,"replace_due":min(vals) <= 4}


def _wf_meal(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    dish = _expect_text(f, "dish", 80)
    servings = _expect_int(f, "servings", 1, 1000)
    cal = _expect_int(f, "total_calories", 0, 1000000)
    protein = _expect_int(f, "total_protein_g", 0, 100000)
    carbs = _expect_int(f, "total_carbs_g", 0, 100000)
    fat = _expect_int(f, "total_fat_g", 0, 100000)
    if dish is None or None in (servings, cal, protein, carbs, fat):
        return _err(task_id)
    return {"task_id":task_id,"status":"valid","dish":dish,"per_serving_calories":_half_even(cal,servings),"per_serving_protein_g":_half_even(protein,servings),"per_serving_carbs_g":_half_even(carbs,servings),"per_serving_fat_g":_half_even(fat,servings),"macro_calories_check":protein*4+carbs*4+fat*9}


def _wf_grocery(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    basket = _expect_text(f, "basket", 80)
    items_raw = _expect_text(f, "items", 2000)
    if basket is None or items_raw is None:
        return _err(task_id)
    rows = _split_items(items_raw)
    if len(rows) < 1 or len(rows) > 20:
        return _err(task_id)
    parsed = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _err(task_id)
        name = parts[0].strip()
        pack_s = parts[1].strip()
        price_s = parts[2].strip()
        if not name or len(name) > 60 or any(ord(c) < 32 for c in name):
            return _err(task_id)
        if not _digits(pack_s) or not _digits(price_s):
            return _err(task_id)
        pack_g = int(pack_s)
        price_cents = int(price_s)
        if pack_g < 1 or pack_g > 100000 or price_cents < 0 or price_cents > 10000000:
            return _err(task_id)
        k = name.lower()
        if k in seen:
            return _err(task_id)
        seen.add(k)
        per_100g = _half_even(price_cents * 100, pack_g)
        mills_oz = _half_even(price_cents * 283495, pack_g * 10)
        parsed.append({"name":name,"per_100g":per_100g,"mills_oz":mills_oz})
    ranked = sorted(parsed, key=lambda x: (x["per_100g"], x["name"].lower()))
    cheap = ranked[0]
    pricey = ranked[-1]
    return {"task_id":task_id,"status":"valid","basket":basket,"cheapest_name":cheap["name"],"cheapest_unit_cents_per_100g":cheap["per_100g"],"cheapest_unit_mills_per_oz":cheap["mills_oz"],"priciest_name":pricey["name"],"priciest_unit_cents_per_100g":pricey["per_100g"],"priciest_unit_mills_per_oz":pricey["mills_oz"],"item_count":len(ranked),"ranked_names":[x["name"] for x in ranked]}


def _wf_med(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    patient = _expect_text(f, "patient", 60)
    med = _expect_text(f, "medication", 80)
    fill = _expect_date(f, "fill_date")
    day_supply = _expect_int(f, "day_supply", 1, 365)
    refills = _expect_int(f, "refills_remaining", 0, 99)
    today = _expect_date(f, "today")
    if patient is None or med is None or None in (fill, day_supply, refills, today):
        return _err(task_id)
    runout = _plus_days(fill, day_supply)
    next_refill = _plus_days(runout, -7)
    days_until = _days_diff(today, runout)
    left_after = (refills - 1) if refills > 0 else 0
    alert = (today >= next_refill) and (refills > 0) and (today <= runout)
    ics = "BEGIN:VEVENT|SUMMARY:Refill " + med + "|DTSTART:" + _fmt(next_refill).replace("-","") + "|DTEND:" + _fmt(runout).replace("-","") + "|END:VEVENT"
    return {"task_id":task_id,"status":"valid","patient":patient,"medication":med,"runout_date":_fmt(runout),"next_refill_date":_fmt(next_refill),"days_until_runout":days_until,"refills_left_after_next":left_after,"refill_alert":alert,"ics_event":ics}


def _wf_hvac(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    system_id = _expect_text(f, "system_id", 40)
    filter_size = _expect_text(f, "filter_size", 40)
    last = _expect_date(f, "last_changed_date")
    interval = _expect_int(f, "interval_days", 1, 365)
    today = _expect_date(f, "today")
    unit_cost = _expect_int(f, "unit_cost_cents", 0, 100000)
    if system_id is None or filter_size is None or None in (last, interval, today, unit_cost):
        return _err(task_id)
    next_change = _plus_days(last, interval)
    days_until = _days_diff(today, next_change)
    annual = _half_even(365, interval)
    if annual < 1:
        annual = 1
    ics = "BEGIN:VEVENT|SUMMARY:Change filter " + system_id + " " + filter_size + "|DTSTART:" + _fmt(next_change).replace("-","") + "|RRULE:FREQ=DAILY;INTERVAL=" + str(interval) + "|END:VEVENT"
    return {"task_id":task_id,"status":"valid","system_id":system_id,"filter_size":filter_size,"next_change_date":_fmt(next_change),"days_until_change":days_until,"overdue":days_until < 0,"annual_replacements":annual,"annual_cost_cents":annual*unit_cost,"ics_event":ics}


def _wf_freezer(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    freezer = _expect_text(f, "freezer", 60)
    as_of = _expect_date(f, "as_of_date")
    items_raw = _expect_text(f, "items", 3000)
    if freezer is None or as_of is None or items_raw is None:
        return _err(task_id)
    rows = _split_items(items_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _err(task_id)
    parsed = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 4:
            return _err(task_id)
        name = parts[0].strip()
        qty_s = parts[1].strip()
        frozen_s = parts[2].strip()
        shelf_s = parts[3].strip()
        if not name or len(name) > 60 or any(ord(c) < 32 for c in name):
            return _err(task_id)
        if not _digits(qty_s) or not _digits(shelf_s):
            return _err(task_id)
        qty = int(qty_s); shelf = int(shelf_s)
        frozen = _date_tuple(frozen_s)
        if qty < 1 or qty > 999 or shelf < 1 or shelf > 3650 or frozen is None:
            return _err(task_id)
        k = name.lower()
        if k in seen:
            return _err(task_id)
        seen.add(k)
        exp = _plus_days(frozen, shelf)
        left = _days_diff(as_of, exp)
        parsed.append({"name":name,"days_left":left})
    expired = sorted([p["name"] for p in parsed if p["days_left"] < 0], key=lambda x: x.lower())
    non_exp = sorted([p for p in parsed if p["days_left"] >= 0], key=lambda x: (x["days_left"], x["name"].lower()))
    return {"task_id":task_id,"status":"valid","freezer":freezer,"item_count":len(parsed),"expired_names":expired,"eat_first_names":[p["name"] for p in non_exp[:3]],"expired_count":len(expired)}


def _wf_laundry(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    load_label = _expect_text(f, "load_label", 60)
    items_raw = _expect_text(f, "items", 3000)
    if load_label is None or items_raw is None:
        return _err(task_id)
    rows = _split_items(items_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _err(task_id)
    parsed = []
    for row in rows:
        parts = row.split(":")
        if len(parts) != 4:
            return _err(task_id)
        garment = parts[0].strip()
        color = parts[1].strip().lower()
        temp = parts[2].strip().lower()
        cycle = parts[3].strip().lower()
        if not garment or len(garment) > 60:
            return _err(task_id)
        if color not in ("white","light","dark") or temp not in ("cold","warm","hot") or cycle not in ("delicate","normal","heavy"):
            return _err(task_id)
        parsed.append((garment,color,temp,cycle))
    colors = [p[1] for p in parsed]
    temps = [p[2] for p in parsed]
    cycles = [p[3] for p in parsed]
    mixed = len(set(colors)) > 1
    sort_color = "dark" if "dark" in colors else ("light" if "light" in colors else "white")
    sort_temp = "cold" if "cold" in temps else ("warm" if "warm" in temps else "hot")
    sort_cycle = "delicate" if "delicate" in cycles else ("normal" if "normal" in cycles else "heavy")
    warnings = []
    if mixed:
        warnings.append("separate" + "-colors")
    if "white" in colors and "dark" in colors:
        warnings.append("bleed" + "-risk")
    if "delicate" in cycles and "heavy" in cycles:
        warnings.append("cycle" + "-conflict")
    return {"task_id":task_id,"status":"valid","load_label":load_label,"item_count":len(parsed),"sort_color":sort_color,"sort_temp":sort_temp,"sort_cycle":sort_cycle,"mixed_colors":mixed,"warnings":sorted(set(warnings))}


def _wf_plants(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    room = _expect_text(f, "room", 60)
    today = _expect_date(f, "today")
    plants_raw = _expect_text(f, "plants", 3000)
    if room is None or today is None or plants_raw is None:
        return _err(task_id)
    rows = _split_items(plants_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _err(task_id)
    parsed = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _err(task_id)
        name = parts[0].strip()
        cad_s = parts[1].strip()
        last_s = parts[2].strip()
        if not name or len(name) > 60 or not _digits(cad_s):
            return _err(task_id)
        cad = int(cad_s)
        last = _date_tuple(last_s)
        if cad < 1 or cad > 365 or last is None:
            return _err(task_id)
        k = name.lower()
        if k in seen:
            return _err(task_id)
        seen.add(k)
        due = _plus_days(last, cad)
        parsed.append({"name":name,"cad":cad,"due":due})
    by_due = sorted(parsed, key=lambda x: (_date_ord(x["due"]), x["name"].lower()))
    overdue = sorted([p["name"] for p in parsed if _days_diff(today, p["due"]) < 0], key=lambda x: x.lower())
    events = []
    for p in sorted(parsed, key=lambda x: x["name"].lower()):
        ds = _fmt(p["due"]).replace("-", "")
        events.append("BEGIN:VEVENT|SUMMARY:Water " + p["name"] + "|DTSTART:" + ds + "|RRULE:FREQ=DAILY;INTERVAL=" + str(p["cad"]) + "|END:VEVENT")
    return {"task_id":task_id,"status":"valid","room":room,"plant_count":len(parsed),"next_due_name":by_due[0]["name"],"next_due_date":_fmt(by_due[0]["due"]),"overdue_names":overdue,"ics_events":events}


def _wf_eob(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    claim_id = _expect_text(f, "claim_id", 60)
    allowed = _expect_int(f, "eob_allowed_cents", 0, 100000000)
    billed = _expect_int(f, "provider_billed_cents", 0, 100000000)
    paid = _expect_int(f, "patient_paid_cents", 0, 100000000)
    adjustments = _expect_int(f, "adjustments_cents", 0, 100000000)
    if claim_id is None or None in (allowed, billed, paid, adjustments):
        return _err(task_id)
    billed_minus_allowed = billed - allowed
    expected_patient = allowed - adjustments
    if expected_patient < 0:
        expected_patient = 0
    overpay = paid - expected_patient if paid > expected_patient else 0
    underpay = expected_patient - paid if expected_patient > paid else 0
    mismatch = (overpay != 0) or (underpay != 0) or (billed < allowed)
    return {"task_id":task_id,"status":"valid","claim_id":claim_id,"billed_minus_allowed_cents":billed_minus_allowed,"expected_patient_cents":expected_patient,"overpay_cents":overpay,"underpay_cents":underpay,"mismatch":mismatch}


def _wf_gift(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    recipient = _expect_text(f, "recipient", 60)
    occasion = _expect_text(f, "occasion", 60)
    top = _expect_text(f, "size_top", 20)
    bottom = _expect_text(f, "size_bottom", 20)
    allergies = _expect_text(f, "allergies", 200)
    prior = _expect_text(f, "prior_gifts", 500)
    if None in (recipient, occasion, top, bottom, allergies, prior):
        return _err(task_id)
    prior_items = [] if prior == "none" else [p.strip() for p in _split_items(prior) if p.strip()]
    for p in prior_items:
        if len(p) > 60:
            return _err(task_id)
    flags = [] if allergies.lower() == "none" else sorted({a.strip().lower() for a in allergies.split(",") if a.strip()})
    for a in flags:
        if len(a) > 40:
            return _err(task_id)
    deduped = []
    seen = set()
    for p in prior_items:
        k = p.lower()
        if k not in seen:
            seen.add(k); deduped.append(p)
    repeat_risk = len(deduped) != len(prior_items)
    note = "size " + top + "/" + bottom + "; avoid " + (",".join(flags) if flags else "none")
    return {"task_id":task_id,"status":"valid","recipient":recipient,"occasion":occasion,"size_profile":top+"/"+bottom,"allergy_flags":flags,"prior_gift_count":len(prior_items),"repeat_risk":repeat_risk,"suggestion_note":note}


def _wf_docs(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    household = _expect_text(f, "household", 60)
    today = _expect_date(f, "today")
    docs_raw = _expect_text(f, "docs", 3000)
    if household is None or today is None or docs_raw is None:
        return _err(task_id)
    rows = _split_items(docs_raw)
    if len(rows) < 1 or len(rows) > 40:
        return _err(task_id)
    missing = []
    expired = []
    stale = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 4:
            return _err(task_id)
        name = parts[0].strip()
        present = parts[1].strip().lower()
        reviewed = _date_tuple(parts[2].strip())
        exp_s = parts[3].strip()
        if not name or len(name) > 60 or present not in ("yes","no") or reviewed is None:
            return _err(task_id)
        k = name.lower()
        if k in seen:
            return _err(task_id)
        seen.add(k)
        if present == "no":
            missing.append(name)
            continue
        if exp_s.lower() != "na":
            exp = _date_tuple(exp_s)
            if exp is None:
                return _err(task_id)
            if _days_diff(today, exp) < 0:
                expired.append(name)
        if _days_diff(reviewed, today) > 365:
            stale.append(name)
    missing = sorted(missing, key=lambda x: x.lower())
    expired = sorted(expired, key=lambda x: x.lower())
    stale = sorted(stale, key=lambda x: x.lower())
    return {"task_id":task_id,"status":"valid","household":household,"doc_count":len(rows),"missing_names":missing,"expired_names":expired,"stale_names":stale,"action_count":len(missing)+len(expired)+len(stale)}


def _wf_pantry(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    menu_date = _expect_date(f, "menu_date")
    allergens_raw = _expect_text(f, "allergens", 200)
    recipes_raw = _expect_text(f, "recipes", 4000)
    if menu_date is None or allergens_raw is None or recipes_raw is None:
        return _err(task_id)
    allergen_list = [] if allergens_raw.lower() == "none" else [a.strip().lower() for a in allergens_raw.split("|") if a.strip()]
    for a in allergen_list:
        if len(a) > 40:
            return _err(task_id)
    aset = set(allergen_list)
    rows = _split_items(recipes_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _err(task_id)
    safe = []
    unsafe = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 2:
            return _err(task_id)
        name = parts[0].strip()
        ings_raw = parts[1].strip()
        if not name or len(name) > 60:
            return _err(task_id)
        k = name.lower()
        if k in seen:
            return _err(task_id)
        seen.add(k)
        ings = [i.strip().lower() for i in ings_raw.split(";") if i.strip()]
        if not ings:
            return _err(task_id)
        hit = any(
            (lambda toks_a, toks_i: bool(toks_a) and any(
                all(ti == ta or ti == ta + "s" or ti == ta + "es" for ta, ti in zip(toks_a, toks_i[k : k + len(toks_a)]))
                for k in range(len(toks_i) - len(toks_a) + 1)
            ))(
                "".join(ch if ch.isalnum() else " " for ch in a).split(),
                "".join(ch if ch.isalnum() else " " for ch in i).split(),
            )
            for a in aset
            for i in ings
        )
        (unsafe if hit else safe).append(name)
    safe = sorted(safe, key=lambda x: x.lower())
    unsafe = sorted(unsafe, key=lambda x: x.lower())
    return {"task_id":task_id,"status":"valid","menu_date":_fmt(menu_date),"recipe_count":len(rows),"safe_recipes":safe,"unsafe_recipes":unsafe,"unsafe_count":len(unsafe)}


def _wf_miles(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    account = _expect_text(f, "account", 60)
    program = _expect_text(f, "program", 60)
    miles = _expect_int(f, "miles_balance", 0, 100000000)
    last = _expect_date(f, "last_activity_date")
    exp_months = _expect_int(f, "expiry_months", 1, 120)
    today = _expect_date(f, "today")
    if account is None or program is None or None in (miles, last, exp_months, today):
        return _err(task_id)
    expiry = _plus_months(last, exp_months)
    days_until = _days_diff(today, expiry)
    if days_until < 0:
        status = "expired"
    elif days_until <= 30:
        status = "expiring_soon"
    else:
        status = "active"
    ics = "BEGIN:VEVENT|SUMMARY:Miles expiry " + program + "|DTSTART:" + _fmt(expiry).replace("-","") + "|END:VEVENT"
    return {"task_id":task_id,"status":"valid","account":account,"program":program,"expiry_date":_fmt(expiry),"days_until_expiry":days_until,"expiry_status":status,"ics_event":ics}


def _wf_winterize(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    prop = _expect_text(f, "property_name", 80)
    depart = _expect_date(f, "depart_date")
    steps_raw = _expect_text(f, "steps", 3000)
    if prop is None or depart is None or steps_raw is None:
        return _err(task_id)
    rows = _split_items(steps_raw)
    if len(rows) < 1 or len(rows) > 30:
        return _err(task_id)
    parsed = []
    seen_orders = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _err(task_id)
        order_s = parts[0].strip(); task = parts[1].strip(); done = parts[2].strip().lower()
        if not _digits(order_s) or not task or len(task) > 80:
            return _err(task_id)
        order = int(order_s)
        if order < 1 or order > 999 or done not in ("yes","no") or order in seen_orders:
            return _err(task_id)
        seen_orders.add(order)
        parsed.append((order, task, done == "yes"))
    parsed_sorted = sorted(parsed, key=lambda x: x[0])
    pending = [str(p[0]) + ":" + p[1] for p in parsed_sorted if not p[2]]
    next_step = pending[0] if pending else "none"
    checklist = [str(p[0]) + ":" + p[1] + ":" + ("yes" if p[2] else "no") for p in parsed_sorted]
    return {"task_id":task_id,"status":"valid","property_name":prop,"depart_date":_fmt(depart),"step_count":len(parsed_sorted),"pending_steps":pending,"next_step":next_step,"all_done":len(pending)==0,"checklist":checklist}


def _wf_tax(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    tax_year = _expect_int(f, "tax_year", 2000, 2100)
    receipts_raw = _expect_text(f, "receipts", 4000)
    if tax_year is None or receipts_raw is None:
        return _err(task_id)
    rows = _split_items(receipts_raw)
    if len(rows) < 1 or len(rows) > 50:
        return _err(task_id)
    totals = {"medical":0,"charity":0,"home_office":0,"supplies":0,"other":0}
    total = 0
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _err(task_id)
        vendor = parts[0].strip(); amount_s = parts[1].strip(); cat = parts[2].strip().lower()
        if not vendor or len(vendor) > 60 or not _digits(amount_s) or cat not in totals:
            return _err(task_id)
        amount = int(amount_s)
        if amount < 0 or amount > 100000000:
            return _err(task_id)
        totals[cat] += amount
        total += amount
    largest = sorted(totals.items(), key=lambda x: (-x[1], x[0]))[0][0]
    audit_flag = total >= 500000 or totals["charity"] >= 250000
    return {"task_id":task_id,"status":"valid","tax_year":tax_year,"receipt_count":len(rows),"total_cents":total,"by_category_cents":{k:totals[k] for k in sorted(totals.keys())},"largest_category":largest,"audit_flag":audit_flag}


def _wf_loans(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    owner = _expect_text(f, "owner", 60)
    today = _expect_date(f, "today")
    loans_raw = _expect_text(f, "loans", 4000)
    if owner is None or today is None or loans_raw is None:
        return _err(task_id)
    rows = _split_items(loans_raw)
    if len(rows) < 1 or len(rows) > 50:
        return _err(task_id)
    overdue = []
    active = 0
    for row in rows:
        parts = row.split(":")
        if len(parts) != 4:
            return _err(task_id)
        item = parts[0].strip(); borrower = parts[1].strip(); loan_date = _date_tuple(parts[2].strip()); returned = parts[3].strip().lower()
        if not item or not borrower or len(item) > 60 or len(borrower) > 60 or loan_date is None or returned not in ("yes","no"):
            return _err(task_id)
        if returned == "no":
            active += 1
            days_out = _days_diff(loan_date, today)
            if days_out > 30:
                overdue.append(item + ":" + borrower + ":" + str(days_out))
    overdue_sorted = sorted(overdue, key=lambda x: x.lower())
    return {"task_id":task_id,"status":"valid","owner":owner,"loan_count":len(rows),"overdue_items":overdue_sorted,"overdue_count":len(overdue_sorted),"active_count":active}


def _wf_spices(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pantry = _expect_text(f, "pantry", 60)
    today = _expect_date(f, "today")
    spices_raw = _expect_text(f, "spices", 4000)
    if pantry is None or today is None or spices_raw is None:
        return _err(task_id)
    rows = _split_items(spices_raw)
    if len(rows) < 1 or len(rows) > 60:
        return _err(task_id)
    expired = []
    fresh = []
    seen = set()
    for row in rows:
        parts = row.split(":")
        if len(parts) != 3:
            return _err(task_id)
        name = parts[0].strip(); opened = _date_tuple(parts[1].strip()); shelf_s = parts[2].strip()
        if not name or len(name) > 60 or opened is None or not _digits(shelf_s):
            return _err(task_id)
        shelf_months = int(shelf_s)
        if shelf_months < 1 or shelf_months > 120:
            return _err(task_id)
        k = name.lower()
        if k in seen:
            return _err(task_id)
        seen.add(k)
        exp = _plus_months(opened, shelf_months)
        if _days_diff(today, exp) < 0:
            expired.append(name)
        else:
            fresh.append(name)
    return {"task_id":task_id,"status":"valid","pantry":pantry,"spice_count":len(rows),"expired_names":sorted(expired,key=lambda x:x.lower()),"fresh_names":sorted(fresh,key=lambda x:x.lower()),"restock_count":len(expired)}


VERIFIERS = {
    "ops-home-utility-kwh-trend-audit": _wf_utility,
    "ops-home-warranty-claim-dossier": _wf_warranty,
    "ops-home-insurance-policy-gap": _wf_insurance,
    "ops-home-vehicle-tire-rotate-log": _wf_tire,
    "ops-home-meal-prep-macro-split": _wf_meal,
    "ops-home-grocery-unit-price-rank": _wf_grocery,
    "ops-home-medication-refill-ics": _wf_med,
    "ops-home-hvac-filter-interval-ics": _wf_hvac,
    "ops-home-freezer-fifo-rotation": _wf_freezer,
    "ops-home-laundry-care-sort-rules": _wf_laundry,
    "ops-home-houseplant-water-ics": _wf_plants,
    "ops-home-medical-eob-bill-check": _wf_eob,
    "ops-home-gift-size-preference-db": _wf_gift,
    "ops-home-important-docs-vault-qa": _wf_docs,
    "ops-home-pantry-allergen-filter": _wf_pantry,
    "ops-home-airline-miles-expiry-ics": _wf_miles,
    "ops-home-snowbird-winterize-list": _wf_winterize,
    "ops-home-tax-receipt-folder-sort": _wf_tax,
    "ops-home-book-lending-tracker": _wf_loans,
    "ops-home-kitchen-spice-expiry": _wf_spices,
}


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"), sort_keys=True)


def _parse_memo(text: str) -> tuple[str | None, Any]:
    # returns (workflow, fields) or (None, None) on parse failure
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    title = None
    for line in lines:
        s = line.strip()
        if not s:
            continue
        low = s.lower()
        for prefix in ("subject:", "ticket:", "memo -", "work request:", "example intake:"):
            if low.startswith(prefix):
                title = s[len(prefix):].strip()
                break
        if title is not None:
            break
        # also accept plain first line as title
        title = s
        break
    if title is None:
        return None, None
    wf = TITLE_TO_WF.get(title)
    if wf is None:
        # try to match if title contains known title
        for t, w in TITLE_TO_WF.items():
            if t == title:
                wf = w
                break
    if wf is None:
        return None, None

    # detect special payload forms
    saw_no_details = False
    saw_empty = False
    raw_payload = None
    fields: dict[str, Any] = {}
    for line in lines:
        if not line.startswith("- "):
            st = line.strip()
            if st == "(no details provided)":
                saw_no_details = True
            elif st == "(empty submission)":
                saw_empty = True
            elif st.lower().startswith("raw payload note:"):
                raw_payload = st[len("Raw payload note:"):].strip()
            continue
        # parse bullet - key: value
        body = line[2:]
        if ":" not in body:
            return wf, "__BAD_BULLET__"
        k, v = body.split(":", 1)
        key = k.strip()
        val_s = v.strip()
        if not key:
            return wf, "__BAD_BULLET__"
        # parse value
        if val_s == "(no details provided)":
            val = None
        else:
            try:
                val = _load_json(val_s)
            except Exception:
                # try as raw string if quoted weirdly; but spec says values are JSON tokens or quoted strings
                return wf, "__BAD_VALUE__"
        if key in fields:
            return wf, "__DUP_KEY__"
        fields[key] = val

    if raw_payload is not None:
        try:
            return wf, _load_json(raw_payload)
        except Exception:
            return wf, "__BAD_VALUE__"
    if saw_no_details and not fields:
        return wf, None
    if saw_empty and not fields:
        return wf, {}
    return wf, fields


def _validate_extraction(memo_text: str, out_obj: Any) -> list[str]:
    errs: list[str] = []
    if type(out_obj) is not dict:
        return ["FIX: output must be a JSON object with workflow and fields."]
    if set(out_obj.keys()) != {"workflow", "fields"}:
        return ["FIX: output must contain exactly the keys workflow and fields."]
    wf = out_obj.get("workflow")
    fields = out_obj.get("fields")
    if type(wf) is not str or wf not in WF_SET:
        return ["FIX: workflow must match the exact workflow slug for the title row in SKILL.md."]
    memo_wf, memo_fields = _parse_memo(memo_text)
    if memo_wf is None:
        return ["FIX: could not read the title row from the input."]
    if memo_wf != wf:
        return ["FIX: workflow does not match the title row in the input."]
    if memo_fields == "__BAD_BULLET__" or memo_fields == "__BAD_VALUE__" or memo_fields == "__DUP_KEY__":
        return ["FIX: an input bullet could not be parsed; check key/value formatting."]
    # compare fields
    if not _json_equal(fields, memo_fields):
        # be specific but non-leaking
        if type(memo_fields) is dict and type(fields) is dict:
            mk = list(memo_fields.keys())
            fk = list(fields.keys())
            if mk != fk:
                return ["FIX: extracted fields must include every input bullet key in order with exact names."]
            for k in mk:
                if not _json_equal(memo_fields[k], fields[k]):
                    return ["FIX: a field value does not match the input bullet verbatim. Copy quoted strings containing '|'/':'/',' intact as ONE string (never drop/swap digits or characters); keep unquoted integers as JSON numbers and ALREADY-QUOTED numeric strings as strings. Compact single-line JSON only."]
        return ["FIX: extracted fields do not match the input bullets."]
    return []


def _json_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        if isinstance(a, bool) or isinstance(b, bool):
            return type(a) is type(b) and a == b
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_json_equal(a[k], b[k]) for k in a.keys())
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(_json_equal(x, y) for x, y in zip(a, b))
    return a == b


def _compute_expected(task_id: str, fields: Any) -> dict[str, Any]:
    err, f = _precheck(task_id, fields)
    if err is not None:
        return err
    return VERIFIERS[task_id](task_id, f)


def _is_rendered_output(obj: Any) -> bool:
    if type(obj) is not dict:
        return False
    if "task_id" not in obj or "status" not in obj:
        return False
    if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
        return False
    # rendered outputs have task_id not workflow
    if "workflow" in obj:
        return False
    return True


def _grade_check(case: dict[str, Any], output_text: str) -> list[str]:
    # Accept either raw extraction JSON or already-rendered output.
    try:
        out_obj = _load_json(output_text)
    except Exception:
        return ["FIX: output is not valid JSON."]

    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: case expected value is malformed."]

    # If output is already a rendered result, just compare to expected.
    if _is_rendered_output(out_obj):
        if _json_equal(out_obj, expected):
            return []
        return ["FIX: rendered output does not match the expected result. Copy every explicit '- key: value' bullet verbatim (unquoted integers as JSON numbers, ALREADY-QUOTED numeric strings STAY strings, quoted strings intact as ONE string, omit only absent keys). Compact single-line JSON only."]

    # Otherwise treat as extraction envelope and validate against memo.
    memo = case.get("input", "")
    if type(memo) is not str:
        return ["FIX: case input is malformed."]
    extraction_errs = _validate_extraction(memo, out_obj)
    if extraction_errs:
        return extraction_errs

    wf = out_obj["workflow"]
    fields = out_obj["fields"]
    computed = _compute_expected(wf, fields)
    if not _json_equal(computed, expected):
        return ["FIX: computed result does not match the expected result."]
    return []


def _runtime_check(case: dict[str, Any], output_text: str) -> list[str]:
    try:
        out_obj = _load_json(output_text)
    except Exception:
        return ["FIX: output is not valid JSON."]
    memo = case.get("input", "") if isinstance(case, dict) else (case if isinstance(case, str) else "")
    if not isinstance(memo, str):
        memo = ""
    if _is_rendered_output(out_obj):
        # accept if matches case expected when provided
        expected = case.get("expected") if isinstance(case, dict) else None
        if isinstance(expected, dict) and _json_equal(out_obj, expected):
            return []
        # otherwise verify by recomputing from memo when available
        if memo:
            wf, fields = _parse_memo(memo)
            if wf is not None and wf in WF_SET and memo != "":
                computed = _compute_expected(wf, fields)
                if _json_equal(out_obj, computed):
                    return []
        return ["FIX: rendered output does not match the expected result. Copy every explicit '- key: value' bullet verbatim (unquoted integers as JSON numbers, ALREADY-QUOTED numeric strings STAY strings, quoted strings intact as ONE string, omit only absent keys). Compact single-line JSON only."]
    if not memo:
        return ["FIX: missing input for runtime check."]
    return _validate_extraction(memo, out_obj)


def check_runtime(case: dict[str, Any], output_text: str) -> list[str]:
    return _runtime_check(case, output_text)


def check_grade(case: dict[str, Any], output_text: str) -> list[str]:
    return _grade_check(case, output_text)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["runtime", "grade"], default="runtime")
    ap.add_argument("pos_mode", nargs="?", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    mode = args.pos_mode or args.mode
    case = _load_json(Path(args.case).read_text(encoding="utf-8"))
    output_text = Path(args.output).read_text(encoding="utf-8").strip()
    if mode == "runtime":
        errs = _runtime_check(case, output_text)
    else:
        errs = _grade_check(case, output_text)
    if errs:
        for e in errs:
            print(e)
        sys.exit(1)
    print("PASS")
    sys.exit(0)


if __name__ == "__main__":
    main()
