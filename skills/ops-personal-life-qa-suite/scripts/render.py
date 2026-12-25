#!/usr/bin/env python3
"""Deterministic renderer for ops-personal-life-qa-suite."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TITLE_TO_TASK = {
    "Parent hands-free voice log transcript to timestamped feed/sleep CSV": "ops-omni-spoken-baby-feeding-log",
    "Voice note on pet medication/weight to exact dose mg & vet-log CSV": "ops-omni-spoken-pet-med-dose-log",
    "Post-run voice recap transcript to lap distances, split sec & RPE CSV": "ops-omni-spoken-run-lap-splits",
    "Gym set-by-set voice dictation to normalized lb/kg tonnage & RPE CSV": "ops-omni-spoken-lift-rpe-session",
    "Spoken meal diary transcript + USDA food table to calorie & macro CSV": "ops-omni-spoken-macro-meal-log",
    "Spoken pool/aquarium test dictation to pH, alkalinity & ppm log CSV": "ops-omni-spoken-water-chemistry",
    "Gas-pump voice memo to monotonic odometer, gallons*price==total CSV": "ops-omni-spoken-car-fuel-fillup",
    "Business trip voice expense recap to category-coded reimbursement CSV": "ops-omni-spoken-expense-reimburse",
    "Post-call consultant voice memo to 0.1h (6-min) rounded billing CSV": "ops-omni-spoken-client-timebill",
    "Move-in/out rental walkthrough dictation to room defect severity CSV": "ops-omni-spoken-property-walkthru",
    "Contractor punch-list voice walk transcript to trade & priority CSV": "ops-omni-spoken-home-inspect-punch",
    "Receiving dock damaged-freight voice note to SKU, qty & claim JSON": "ops-omni-spoken-warehouse-damage",
    "Market-farm harvest voice tally to crop, crate count & block weight CSV": "ops-omni-spoken-farm-harvest-log",
    "Factual voice intake memo (non-diagnostic) to med list & timeline JSON": "ops-omni-spoken-clinical-intake",
    "Teacher end-of-day voice note + roster CSV to factual parent-note CSV": "ops-omni-spoken-classroom-log",
    "Band rehearsal voice notes to song BPM, key & bar-number fix JSON": "ops-omni-spoken-music-rehearsal",
    "Voice memo rescheduling existing meetings + .ics to calendar diff JSON": "ops-omni-spoken-calendar-move",
    "Evening voice journal transcript to boolean & numeric habit tracker CSV": "ops-omni-spoken-habit-checkin",
    "Morning voice memo transcript to bedtime, wake time & net hours JSON": "ops-omni-spoken-sleep-log",
    "Pre-trip voice memo + existing packing JSON to add/remove item patch": "ops-omni-spoken-travel-pack-edit",
}
KNOWN_TASKS = set(TITLE_TO_TASK.values())


def _json_loads_strict(raw: str) -> Any:
    def hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("dup_key")
            out[k] = v
        return out

    def const(x: str) -> Any:
        raise ValueError("bad_const")

    return json.loads(raw, object_pairs_hook=hook, parse_constant=const)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_str(v: Any) -> bool:
    return type(v) is str


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _digits_only(s: str) -> bool:
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)


def _parse_date(s: str) -> tuple[int, int, int] | None:
    if not _is_str(s) or len(s) != 10:
        return None
    if s[4] != "-" or s[7] != "-":
        return None
    y, m, d = s[0:4], s[5:7], s[8:10]
    if not (_digits_only(y) and _digits_only(m) and _digits_only(d)):
        return None
    yi, mi, di = int(y), int(m), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12 or di < 1 or di > 31:
        return None
    if mi in (4, 6, 9, 11) and di > 30:
        return None
    if mi == 2:
        leap = (yi % 4 == 0 and (yi % 100 != 0 or yi % 400 == 0))
        if di > (29 if leap else 28):
            return None
    return (yi, mi, di)


def _parse_hhmm(s: str) -> int | None:
    if not _is_str(s) or len(s) != 5 or s[2] != ":":
        return None
    hh, mm = s[0:2], s[3:5]
    if not (_digits_only(hh) and _digits_only(mm)):
        return None
    h, m = int(hh), int(mm)
    if h < 0 or h > 23 or m < 0 or m > 59:
        return None
    return h * 60 + m


def _split_pipe(item: str, expected: int) -> list[str] | None:
    parts = item.split("|")
    if len(parts) != expected:
        return None
    if any(p == "" for p in parts):
        return None
    return parts


def _half_even_div(numer: int, denom: int) -> int:
    # denom > 0
    q = numer // denom
    r = numer % denom
    doubled = r * 2
    if doubled < denom:
        return q
    if doubled > denom:
        return q + 1
    # exactly half: round to even
    if q % 2 == 0:
        return q
    return q + 1


def _ceil_to_6(minutes: int) -> int:
    if minutes <= 0:
        return 0
    return ((minutes + 5) // 6) * 6


def _bad(task_id: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": code}


def _need(task_id: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": task_id, "status": "needs_more_data", "missing": sorted(missing)}


def _require_str(fields: dict[str, Any], key: str) -> str | None:
    v = fields.get(key)
    if not _is_str(v) or v.strip() == "":
        return None
    return v


def _require_int(fields: dict[str, Any], key: str, lo: int, hi: int) -> int | None:
    v = fields.get(key)
    if not _is_int(v) or v < lo or v > hi:
        return None
    return v


def _require_bool(fields: dict[str, Any], key: str) -> bool | None:
    v = fields.get(key)
    if not _is_bool(v):
        return None
    return v


def _common_missing(fields: dict[str, Any], keys: list[str]) -> list[str]:
    miss: list[str] = []
    for k in keys:
        if k not in fields:
            miss.append(k)
    return miss

# ---- workflow handlers ----

def _wf_baby(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["baby_name", "log_date", "feeds", "diaper_count"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    baby = _require_str(fields, "baby_name")
    log_date = _require_str(fields, "log_date")
    feeds_raw = _require_str(fields, "feeds")
    diapers = _require_int(fields, "diaper_count", 0, 50)
    if baby is None or log_date is None or feeds_raw is None or diapers is None:
        return _bad(task_id)
    if _parse_date(log_date) is None:
        return _bad(task_id)
    items = [x for x in feeds_raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows: list[dict[str, Any]] = []
    total_ml = 0
    last_min = -1
    for it in items:
        parts = _split_pipe(it, 3)
        if parts is None:
            return _bad(task_id)
        tm, ml_s, kind = parts
        tmin = _parse_hhmm(tm)
        if tmin is None or kind not in ("formula", "breast", "solid"):
            return _bad(task_id)
        if tmin < last_min:
            return _bad(task_id)
        if not _digits_only(ml_s):
            return _bad(task_id)
        ml = int(ml_s)
        if ml < 0 or ml > 500:
            return _bad(task_id)
        rows.append({"time": tm, "ml": ml, "kind": kind})
        total_ml += ml
        last_min = tmin
    return {
        "task_id": task_id,
        "status": "valid",
        "baby_name": baby,
        "log_date": log_date,
        "feed_count": len(rows),
        "total_ml": total_ml,
        "diaper_count": diapers,
        "rows": rows,
    }


def _wf_pet(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["pet_name", "weight_kg_x10", "dose_mg_per_kg_x10", "doses_per_day", "med_name"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    pet = _require_str(fields, "pet_name")
    w = _require_int(fields, "weight_kg_x10", 1, 2000)
    dose_rate = _require_int(fields, "dose_mg_per_kg_x10", 1, 5000)
    dper = _require_int(fields, "doses_per_day", 1, 6)
    med = _require_str(fields, "med_name")
    if pet is None or w is None or dose_rate is None or dper is None or med is None:
        return _bad(task_id)
    # dose_mg_x100 = weight_kg_x10 * dose_mg_per_kg_x10 (units: (kg*10)*(mg/kg*10)=mg*100)
    dose_mg_x100 = w * dose_rate
    daily_mg_x100 = dose_mg_x100 * dper
    return {
        "task_id": task_id,
        "status": "valid",
        "pet_name": pet,
        "med_name": med,
        "dose_mg_x100": dose_mg_x100,
        "doses_per_day": dper,
        "daily_mg_x100": daily_mg_x100,
    }


def _wf_run(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["runner_name", "run_date", "laps", "rpe"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    runner = _require_str(fields, "runner_name")
    run_date = _require_str(fields, "run_date")
    laps_raw = _require_str(fields, "laps")
    rpe = _require_int(fields, "rpe", 1, 10)
    if runner is None or run_date is None or laps_raw is None or rpe is None:
        return _bad(task_id)
    if _parse_date(run_date) is None:
        return _bad(task_id)
    items = [x for x in laps_raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    total_m = 0
    total_sec = 0
    for it in items:
        parts = _split_pipe(it, 2)
        if parts is None:
            return _bad(task_id)
        m_s, sec_s = parts
        if not (_digits_only(m_s) and _digits_only(sec_s)):
            return _bad(task_id)
        meters = int(m_s)
        secs = int(sec_s)
        if meters < 100 or meters > 10000 or secs < 10 or secs > 7200:
            return _bad(task_id)
        rows.append({"meters": meters, "seconds": secs})
        total_m += meters
        total_sec += secs
    pace_sec_per_km = _half_even_div(total_sec * 1000, total_m)
    return {
        "task_id": task_id,
        "status": "valid",
        "runner_name": runner,
        "run_date": run_date,
        "lap_count": len(rows),
        "total_meters": total_m,
        "total_seconds": total_sec,
        "pace_sec_per_km": pace_sec_per_km,
        "rpe": rpe,
    }


def _wf_lift(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["athlete_name", "session_date", "sets", "bodyweight_lb"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    athlete = _require_str(fields, "athlete_name")
    sdate = _require_str(fields, "session_date")
    sets_raw = _require_str(fields, "sets")
    bw = _require_int(fields, "bodyweight_lb", 50, 500)
    if athlete is None or sdate is None or sets_raw is None or bw is None:
        return _bad(task_id)
    if _parse_date(sdate) is None:
        return _bad(task_id)
    items = [x for x in sets_raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    total_tonnage_lb = 0
    total_reps = 0
    for it in items:
        parts = _split_pipe(it, 4)
        if parts is None:
            return _bad(task_id)
        lift, weight_s, reps_s, rpe_s = parts
        if lift not in ("squat", "bench", "deadlift", "press", "row"):
            return _bad(task_id)
        if not (_digits_only(weight_s) and _digits_only(reps_s) and _digits_only(rpe_s)):
            return _bad(task_id)
        weight = int(weight_s)
        reps = int(reps_s)
        rpe = int(rpe_s)
        if weight < 1 or weight > 1500 or reps < 1 or reps > 50 or rpe < 1 or rpe > 10:
            return _bad(task_id)
        tonnage = weight * reps
        rows.append({"lift": lift, "weight_lb": weight, "reps": reps, "rpe": rpe, "tonnage_lb": tonnage})
        total_tonnage_lb += tonnage
        total_reps += reps
    # tonnage per bodyweight in lb/lb scaled x100 for integer
    tonnage_xbw_x100 = _half_even_div(total_tonnage_lb * 100, bw)
    return {
        "task_id": task_id,
        "status": "valid",
        "athlete_name": athlete,
        "session_date": sdate,
        "set_count": len(rows),
        "total_reps": total_reps,
        "total_tonnage_lb": total_tonnage_lb,
        "tonnage_xbw_x100": tonnage_xbw_x100,
        "sets": rows,
    }

def _wf_macro(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["person_name", "meal_date", "items", "calorie_target"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    person = _require_str(fields, "person_name")
    mdate = _require_str(fields, "meal_date")
    items_raw = _require_str(fields, "items")
    target = _require_int(fields, "calorie_target", 800, 6000)
    if person is None or mdate is None or items_raw is None or target is None:
        return _bad(task_id)
    if _parse_date(mdate) is None:
        return _bad(task_id)
    items = [x for x in items_raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    cal = prot = carb = fat = 0
    for it in items:
        parts = _split_pipe(it, 5)
        if parts is None:
            return _bad(task_id)
        name, cal_s, p_s, c_s, f_s = parts
        if not (_digits_only(cal_s) and _digits_only(p_s) and _digits_only(c_s) and _digits_only(f_s)):
            return _bad(task_id)
        cals = int(cal_s); p = int(p_s); cb = int(c_s); ft = int(f_s)
        if cals < 0 or cals > 3000 or p < 0 or p > 400 or cb < 0 or cb > 500 or ft < 0 or ft > 300:
            return _bad(task_id)
        rows.append({"item": name, "calories": cals, "protein_g": p, "carbs_g": cb, "fat_g": ft})
        cal += cals; prot += p; carb += cb; fat += ft
    delta = cal - target
    return {
        "task_id": task_id,
        "status": "valid",
        "person_name": person,
        "meal_date": mdate,
        "item_count": len(rows),
        "calories_total": cal,
        "protein_g_total": prot,
        "carbs_g_total": carb,
        "fat_g_total": fat,
        "calorie_target": target,
        "calorie_delta": delta,
        "rows": rows,
    }


def _wf_water(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["site_name", "sample_date", "ph_x100", "alkalinity_ppm", "chlorine_ppm_x10", "volume_gal"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    site = _require_str(fields, "site_name")
    sdate = _require_str(fields, "sample_date")
    ph = _require_int(fields, "ph_x100", 0, 1400)
    alk = _require_int(fields, "alkalinity_ppm", 0, 500)
    chl = _require_int(fields, "chlorine_ppm_x10", 0, 200)
    vol = _require_int(fields, "volume_gal", 1, 100000)
    if site is None or sdate is None or ph is None or alk is None or chl is None or vol is None:
        return _bad(task_id)
    if _parse_date(sdate) is None:
        return _bad(task_id)
    ph_ok = 700 <= ph <= 780
    alk_ok = 80 <= alk <= 120
    chl_ok = 10 <= chl <= 40
    # soda ash dose oz per 10k gal to raise alkalinity by 10 ppm: 24 oz (approx) -> use fixed rule
    # dose_oz_x10 = ((target_alk - alk) * 24 * volume_gal) / 1000 when below range else 0
    if alk < 80:
        dose_oz_x10 = _half_even_div((80 - alk) * 24 * vol, 10000)
    else:
        dose_oz_x10 = 0
    return {
        "task_id": task_id,
        "status": "valid",
        "site_name": site,
        "sample_date": sdate,
        "ph_x100": ph,
        "alkalinity_ppm": alk,
        "chlorine_ppm_x10": chl,
        "ph_in_range": ph_ok,
        "alkalinity_in_range": alk_ok,
        "chlorine_in_range": chl_ok,
        "soda_ash_dose_oz_x10": dose_oz_x10,
    }


def _wf_fuel(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["vehicle_id", "fill_date", "odometer_mi", "gallons_x1000", "price_cents_per_gal"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    vid = _require_str(fields, "vehicle_id")
    fdate = _require_str(fields, "fill_date")
    odo = _require_int(fields, "odometer_mi", 0, 999999)
    gal = _require_int(fields, "gallons_x1000", 1, 200000)
    price = _require_int(fields, "price_cents_per_gal", 1, 2000)
    if vid is None or fdate is None or odo is None or gal is None or price is None:
        return _bad(task_id)
    if _parse_date(fdate) is None:
        return _bad(task_id)
    # total cents = gallons_x1000 * price_cents_per_gal / 1000 (half-even)
    total_cents = _half_even_div(gal * price, 1000)
    return {
        "task_id": task_id,
        "status": "valid",
        "vehicle_id": vid,
        "fill_date": fdate,
        "odometer_mi": odo,
        "gallons_x1000": gal,
        "price_cents_per_gal": price,
        "total_cents": total_cents,
    }


def _wf_expense(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["employee_name", "trip_id", "expenses", "currency"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    emp = _require_str(fields, "employee_name")
    trip = _require_str(fields, "trip_id")
    raw = _require_str(fields, "expenses")
    cur = _require_str(fields, "currency")
    if emp is None or trip is None or raw is None or cur is None:
        return _bad(task_id)
    if cur not in ("USD", "EUR", "GBP", "CAD"):
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    total = 0
    by_cat: dict[str, int] = {}
    for it in items:
        parts = _split_pipe(it, 3)
        if parts is None:
            return _bad(task_id)
        cat, amt_s, note = parts
        if cat not in ("meals", "lodging", "transport", "supplies", "other"):
            return _bad(task_id)
        if not _digits_only(amt_s):
            return _bad(task_id)
        amt = int(amt_s)
        if amt < 1 or amt > 500000:
            return _bad(task_id)
        rows.append({"category": cat, "amount_cents": amt, "note": note})
        total += amt
        by_cat[cat] = by_cat.get(cat, 0) + amt
    cat_rows = [{"category": k, "amount_cents": v} for k, v in sorted(by_cat.items())]
    return {
        "task_id": task_id,
        "status": "valid",
        "employee_name": emp,
        "trip_id": trip,
        "currency": cur,
        "line_count": len(rows),
        "total_cents": total,
        "category_totals": cat_rows,
        "rows": rows,
    }

def _wf_timebill(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["consultant_name", "bill_date", "entries", "hourly_rate_cents"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    name = _require_str(fields, "consultant_name")
    bdate = _require_str(fields, "bill_date")
    raw = _require_str(fields, "entries")
    rate = _require_int(fields, "hourly_rate_cents", 1000, 200000)
    if name is None or bdate is None or raw is None or rate is None:
        return _bad(task_id)
    if _parse_date(bdate) is None:
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    total_actual = 0
    total_billable = 0
    total_cents = 0
    for it in items:
        parts = _split_pipe(it, 2)
        if parts is None:
            return _bad(task_id)
        task, min_s = parts
        if not _digits_only(min_s):
            return _bad(task_id)
        minutes = int(min_s)
        if minutes < 1 or minutes > 600:
            return _bad(task_id)
        billable = _ceil_to_6(minutes)
        # amount = rate * billable / 60 (half-even)
        amount = _half_even_div(rate * billable, 60)
        rows.append({"task": task, "minutes": minutes, "billable_minutes": billable, "amount_cents": amount})
        total_actual += minutes
        total_billable += billable
        total_cents += amount
    return {
        "task_id": task_id,
        "status": "valid",
        "consultant_name": name,
        "bill_date": bdate,
        "entry_count": len(rows),
        "total_actual_minutes": total_actual,
        "total_billable_minutes": total_billable,
        "hourly_rate_cents": rate,
        "total_cents": total_cents,
        "rows": rows,
    }


def _wf_property(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["property_id", "inspection_date", "rooms", "inspector_name"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    prop = _require_str(fields, "property_id")
    idate = _require_str(fields, "inspection_date")
    raw = _require_str(fields, "rooms")
    insp = _require_str(fields, "inspector_name")
    if prop is None or idate is None or raw is None or insp is None:
        return _bad(task_id)
    if _parse_date(idate) is None:
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    sev_sum = 0
    high = 0
    for it in items:
        parts = _split_pipe(it, 3)
        if parts is None:
            return _bad(task_id)
        room, issue, sev_s = parts
        if not _digits_only(sev_s):
            return _bad(task_id)
        sev = int(sev_s)
        if sev < 1 or sev > 5:
            return _bad(task_id)
        rows.append({"room": room, "issue": issue, "severity": sev})
        sev_sum += sev
        if sev >= 4:
            high += 1
    rows_sorted = sorted(rows, key=lambda r: (-r["severity"], r["room"], r["issue"]))
    avg_x10 = _half_even_div(sev_sum * 10, len(rows))
    return {
        "task_id": task_id,
        "status": "valid",
        "property_id": prop,
        "inspection_date": idate,
        "inspector_name": insp,
        "room_count": len(rows_sorted),
        "high_severity_count": high,
        "avg_severity_x10": avg_x10,
        "rooms": rows_sorted,
    }


def _wf_punch(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["project_id", "walk_date", "items", "contractor_name"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    proj = _require_str(fields, "project_id")
    wdate = _require_str(fields, "walk_date")
    raw = _require_str(fields, "items")
    contr = _require_str(fields, "contractor_name")
    if proj is None or wdate is None or raw is None or contr is None:
        return _bad(task_id)
    if _parse_date(wdate) is None:
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    open_count = 0
    for it in items:
        parts = _split_pipe(it, 4)
        if parts is None:
            return _bad(task_id)
        area, trade, pri_s, status = parts
        if not _digits_only(pri_s):
            return _bad(task_id)
        pri = int(pri_s)
        if pri < 1 or pri > 5:
            return _bad(task_id)
        if status not in ("open", "done"):
            return _bad(task_id)
        if trade not in ("electrical", "plumbing", "paint", "carpentry", "hvac", "general"):
            return _bad(task_id)
        rows.append({"area": area, "trade": trade, "priority": pri, "status": status})
        if status == "open":
            open_count += 1
    rows_sorted = sorted(rows, key=lambda r: (-r["priority"], r["trade"], r["area"], r["status"]))
    return {
        "task_id": task_id,
        "status": "valid",
        "project_id": proj,
        "walk_date": wdate,
        "contractor_name": contr,
        "item_count": len(rows_sorted),
        "open_count": open_count,
        "items": rows_sorted,
    }


def _wf_warehouse(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["shipment_id", "received_date", "damages", "receiver_name"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    sid = _require_str(fields, "shipment_id")
    rdate = _require_str(fields, "received_date")
    raw = _require_str(fields, "damages")
    recv = _require_str(fields, "receiver_name")
    if sid is None or rdate is None or raw is None or recv is None:
        return _bad(task_id)
    if _parse_date(rdate) is None:
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    total_qty = 0
    total_claim = 0
    for it in items:
        parts = _split_pipe(it, 3)
        if parts is None:
            return _bad(task_id)
        sku, qty_s, claim_s = parts
        if not (_digits_only(qty_s) and _digits_only(claim_s)):
            return _bad(task_id)
        qty = int(qty_s)
        claim = int(claim_s)
        if qty < 1 or qty > 10000 or claim < 0 or claim > 10000000:
            return _bad(task_id)
        rows.append({"sku": sku, "qty": qty, "claim_cents": claim})
        total_qty += qty
        total_claim += claim
    rows_sorted = sorted(rows, key=lambda r: (r["sku"], r["qty"], r["claim_cents"]))
    return {
        "task_id": task_id,
        "status": "valid",
        "shipment_id": sid,
        "received_date": rdate,
        "receiver_name": recv,
        "line_count": len(rows_sorted),
        "total_qty": total_qty,
        "total_claim_cents": total_claim,
        "damages": rows_sorted,
    }

def _wf_harvest(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["farm_name", "harvest_date", "lots", "picker_count"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    farm = _require_str(fields, "farm_name")
    hdate = _require_str(fields, "harvest_date")
    raw = _require_str(fields, "lots")
    pickers = _require_int(fields, "picker_count", 1, 200)
    if farm is None or hdate is None or raw is None or pickers is None:
        return _bad(task_id)
    if _parse_date(hdate) is None:
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    total_crates = 0
    total_weight = 0
    for it in items:
        parts = _split_pipe(it, 3)
        if parts is None:
            return _bad(task_id)
        crop, crates_s, weight_s = parts
        if not (_digits_only(crates_s) and _digits_only(weight_s)):
            return _bad(task_id)
        crates = int(crates_s)
        weight = int(weight_s)
        if crates < 1 or crates > 5000 or weight < 1 or weight > 200000:
            return _bad(task_id)
        rows.append({"crop": crop, "crates": crates, "weight_lb": weight})
        total_crates += crates
        total_weight += weight
    crates_per_picker_x10 = _half_even_div(total_crates * 10, pickers)
    rows_sorted = sorted(rows, key=lambda r: (r["crop"], -r["weight_lb"]))
    return {
        "task_id": task_id,
        "status": "valid",
        "farm_name": farm,
        "harvest_date": hdate,
        "picker_count": pickers,
        "lot_count": len(rows_sorted),
        "total_crates": total_crates,
        "total_weight_lb": total_weight,
        "crates_per_picker_x10": crates_per_picker_x10,
        "lots": rows_sorted,
    }


def _wf_clinical(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["patient_id", "intake_date", "meds", "symptom_onset_date", "reporter_name"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    pid = _require_str(fields, "patient_id")
    idate = _require_str(fields, "intake_date")
    meds_raw = _require_str(fields, "meds")
    onset = _require_str(fields, "symptom_onset_date")
    reporter = _require_str(fields, "reporter_name")
    if pid is None or idate is None or meds_raw is None or onset is None or reporter is None:
        return _bad(task_id)
    if _parse_date(idate) is None or _parse_date(onset) is None:
        return _bad(task_id)
    items = [x for x in meds_raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    for it in items:
        parts = _split_pipe(it, 3)
        if parts is None:
            return _bad(task_id)
        med, dose_mg_s, freq_s = parts
        if not (_digits_only(dose_mg_s) and _digits_only(freq_s)):
            return _bad(task_id)
        dose = int(dose_mg_s)
        freq = int(freq_s)
        if dose < 1 or dose > 5000 or freq < 1 or freq > 24:
            return _bad(task_id)
        rows.append({"med_name": med, "dose_mg": dose, "times_per_day": freq})
    rows_sorted = sorted(rows, key=lambda r: (r["med_name"].lower(), r["dose_mg"]))
    return {
        "task_id": task_id,
        "status": "valid",
        "patient_id": pid,
        "intake_date": idate,
        "symptom_onset_date": onset,
        "reporter_name": reporter,
        "med_count": len(rows_sorted),
        "meds": rows_sorted,
    }


def _wf_classroom(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["teacher_name", "class_date", "roster", "absent_count", "behavior_note_flag"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    teacher = _require_str(fields, "teacher_name")
    cdate = _require_str(fields, "class_date")
    roster_raw = _require_str(fields, "roster")
    absent = _require_int(fields, "absent_count", 0, 200)
    flag = _require_bool(fields, "behavior_note_flag")
    if teacher is None or cdate is None or roster_raw is None or absent is None or flag is None:
        return _bad(task_id)
    if _parse_date(cdate) is None:
        return _bad(task_id)
    items = [x for x in roster_raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    present = 0
    for it in items:
        parts = _split_pipe(it, 2)
        if parts is None:
            return _bad(task_id)
        student, status = parts
        if status not in ("present", "absent", "tardy"):
            return _bad(task_id)
        rows.append({"student": student, "status": status})
        if status == "present":
            present += 1
    rows_sorted = sorted(rows, key=lambda r: (r["student"].lower(), r["status"]))
    return {
        "task_id": task_id,
        "status": "valid",
        "teacher_name": teacher,
        "class_date": cdate,
        "roster_count": len(rows_sorted),
        "present_count": present,
        "absent_count": absent,
        "behavior_note_flag": flag,
        "roster": rows_sorted,
    }


def _wf_music(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["band_name", "rehearsal_date", "songs", "minutes_rehearsed"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    band = _require_str(fields, "band_name")
    rdate = _require_str(fields, "rehearsal_date")
    raw = _require_str(fields, "songs")
    minutes = _require_int(fields, "minutes_rehearsed", 1, 600)
    if band is None or rdate is None or raw is None or minutes is None:
        return _bad(task_id)
    if _parse_date(rdate) is None:
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    bpm_sum = 0
    for it in items:
        parts = _split_pipe(it, 3)
        if parts is None:
            return _bad(task_id)
        song, bpm_s, key = parts
        if not _digits_only(bpm_s):
            return _bad(task_id)
        bpm = int(bpm_s)
        if bpm < 40 or bpm > 240:
            return _bad(task_id)
        if key not in ("C", "G", "D", "A", "E", "F", "Bb", "Eb", "Am", "Em", "Dm"):
            return _bad(task_id)
        rows.append({"song": song, "bpm": bpm, "key": key})
        bpm_sum += bpm
    avg_bpm = _half_even_div(bpm_sum, len(rows))
    rows_sorted = sorted(rows, key=lambda r: (r["song"].lower(), r["bpm"]))
    return {
        "task_id": task_id,
        "status": "valid",
        "band_name": band,
        "rehearsal_date": rdate,
        "song_count": len(rows_sorted),
        "minutes_rehearsed": minutes,
        "avg_bpm": avg_bpm,
        "songs": rows_sorted,
    }

def _wf_calendar(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["owner_name", "request_date", "moves", "timezone"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    owner = _require_str(fields, "owner_name")
    rdate = _require_str(fields, "request_date")
    raw = _require_str(fields, "moves")
    tz = _require_str(fields, "timezone")
    if owner is None or rdate is None or raw is None or tz is None:
        return _bad(task_id)
    if _parse_date(rdate) is None:
        return _bad(task_id)
    if tz not in ("UTC", "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles"):
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    for it in items:
        parts = _split_pipe(it, 4)
        if parts is None:
            return _bad(task_id)
        meeting, from_t, to_t, day = parts
        fmin = _parse_hhmm(from_t)
        tmin = _parse_hhmm(to_t)
        if fmin is None or tmin is None:
            return _bad(task_id)
        if _parse_date(day) is None:
            return _bad(task_id)
        delta = tmin - fmin
        rows.append({"meeting": meeting, "from_time": from_t, "to_time": to_t, "day": day, "delta_minutes": delta})
    rows_sorted = sorted(rows, key=lambda r: (r["day"], r["to_time"], r["meeting"]))
    return {
        "task_id": task_id,
        "status": "valid",
        "owner_name": owner,
        "request_date": rdate,
        "timezone": tz,
        "move_count": len(rows_sorted),
        "moves": rows_sorted,
    }


def _wf_habit(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["user_name", "checkin_date", "habits", "sleep_hours_x10", "mood_score"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    user = _require_str(fields, "user_name")
    cdate = _require_str(fields, "checkin_date")
    raw = _require_str(fields, "habits")
    sleep_x10 = _require_int(fields, "sleep_hours_x10", 0, 240)
    mood = _require_int(fields, "mood_score", 1, 5)
    if user is None or cdate is None or raw is None or sleep_x10 is None or mood is None:
        return _bad(task_id)
    if _parse_date(cdate) is None:
        return _bad(task_id)
    items = [x for x in raw.split(";") if x != ""]
    if not items:
        return _bad(task_id)
    rows = []
    done_count = 0
    for it in items:
        parts = _split_pipe(it, 2)
        if parts is None:
            return _bad(task_id)
        habit, val = parts
        if val not in ("true", "false"):
            return _bad(task_id)
        done = val == "true"
        rows.append({"habit": habit, "done": done})
        if done:
            done_count += 1
    rows_sorted = sorted(rows, key=lambda r: r["habit"].lower())
    score_x100 = _half_even_div(done_count * 10000, len(rows_sorted))  # percent x100
    return {
        "task_id": task_id,
        "status": "valid",
        "user_name": user,
        "checkin_date": cdate,
        "habit_count": len(rows_sorted),
        "done_count": done_count,
        "completion_pct_x100": score_x100,
        "sleep_hours_x10": sleep_x10,
        "mood_score": mood,
        "habits": rows_sorted,
    }


def _wf_sleep(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["user_name", "log_date", "bedtime_hhmm", "wake_hhmm", "awakenings"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    user = _require_str(fields, "user_name")
    ldate = _require_str(fields, "log_date")
    bed = _require_str(fields, "bedtime_hhmm")
    wake = _require_str(fields, "wake_hhmm")
    aw = _require_int(fields, "awakenings", 0, 20)
    if user is None or ldate is None or bed is None or wake is None or aw is None:
        return _bad(task_id)
    if _parse_date(ldate) is None:
        return _bad(task_id)
    bmin = _parse_hhmm(bed)
    wmin = _parse_hhmm(wake)
    if bmin is None or wmin is None:
        return _bad(task_id)
    # if wake is <= bed assume crossed midnight
    if wmin <= bmin:
        duration = (24 * 60 - bmin) + wmin
    else:
        duration = wmin - bmin
    net = duration - (aw * 10)
    if net < 0:
        net = 0
    return {
        "task_id": task_id,
        "status": "valid",
        "user_name": user,
        "log_date": ldate,
        "bedtime_hhmm": bed,
        "wake_hhmm": wake,
        "awakenings": aw,
        "gross_minutes": duration,
        "net_sleep_minutes": net,
    }


def _wf_travel(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["traveler_name", "trip_date", "base_items", "add_items", "remove_items"]
    miss = _common_missing(fields, req)
    if miss:
        return _need(task_id, miss)
    traveler = _require_str(fields, "traveler_name")
    tdate = _require_str(fields, "trip_date")
    base_raw = _require_str(fields, "base_items")
    add_raw = _require_str(fields, "add_items")
    rem_raw = _require_str(fields, "remove_items")
    if traveler is None or tdate is None or base_raw is None or add_raw is None or rem_raw is None:
        return _bad(task_id)
    if _parse_date(tdate) is None:
        return _bad(task_id)
    base = [x for x in base_raw.split("|") if x != ""]
    adds = [x for x in add_raw.split("|") if x != ""]
    rems = [x for x in rem_raw.split("|") if x != ""]
    if not base:
        return _bad(task_id)
    # normalize: case-sensitive strings but trimmed not allowed by input (we keep as-is)
    base_set = []
    seen = set()
    for x in base:
        if x not in seen:
            seen.add(x)
            base_set.append(x)
    remove_set = set(rems)
    final = [x for x in base_set if x not in remove_set]
    final_seen = set(final)
    for x in adds:
        if x not in final_seen and x not in remove_set:
            final_seen.add(x)
            final.append(x)
        elif x not in final_seen and x in remove_set:
            # explicit remove wins over add
            pass
    final_sorted = sorted(final, key=lambda s: s.lower())
    return {
        "task_id": task_id,
        "status": "valid",
        "traveler_name": traveler,
        "trip_date": tdate,
        "base_count": len(base_set),
        "add_count": len(adds),
        "remove_count": len(rems),
        "final_count": len(final_sorted),
        "final_items": final_sorted,
    }


HANDLERS = {
    "ops-omni-spoken-baby-feeding-log": _wf_baby,
    "ops-omni-spoken-pet-med-dose-log": _wf_pet,
    "ops-omni-spoken-run-lap-splits": _wf_run,
    "ops-omni-spoken-lift-rpe-session": _wf_lift,
    "ops-omni-spoken-macro-meal-log": _wf_macro,
    "ops-omni-spoken-water-chemistry": _wf_water,
    "ops-omni-spoken-car-fuel-fillup": _wf_fuel,
    "ops-omni-spoken-expense-reimburse": _wf_expense,
    "ops-omni-spoken-client-timebill": _wf_timebill,
    "ops-omni-spoken-property-walkthru": _wf_property,
    "ops-omni-spoken-home-inspect-punch": _wf_punch,
    "ops-omni-spoken-warehouse-damage": _wf_warehouse,
    "ops-omni-spoken-farm-harvest-log": _wf_harvest,
    "ops-omni-spoken-clinical-intake": _wf_clinical,
    "ops-omni-spoken-classroom-log": _wf_classroom,
    "ops-omni-spoken-music-rehearsal": _wf_music,
    "ops-omni-spoken-calendar-move": _wf_calendar,
    "ops-omni-spoken-habit-checkin": _wf_habit,
    "ops-omni-spoken-sleep-log": _wf_sleep,
    "ops-omni-spoken-travel-pack-edit": _wf_travel,
}


def render(text: str) -> str:
    obj = _json_loads_strict(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("bad_envelope")
    wf = obj["workflow"]
    if not _is_str(wf) or wf not in HANDLERS:
        raise ValueError("unknown_workflow")
    payload = obj["fields"]
    if payload is None:
        # treat null as missing everything
        payload = {}
    if type(payload) is not dict:
        out = {"task_id": wf, "status": "invalid", "error": "bad_shape"}
        return json.dumps(out, separators=(",", ":"), sort_keys=True)
    # reject unknown keys? check per workflow known keys
    # determine missing/extra by handler logic; handlers will catch
    out = HANDLERS[wf](wf, payload)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
