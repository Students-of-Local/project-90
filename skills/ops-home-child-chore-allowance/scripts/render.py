#!/usr/bin/env python3
"""Deterministic renderer for ops-home-child-chore-allowance."""
from __future__ import annotations
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "ops-home-child-chore-allowance": "ops-home-child-chore-allowance",
  "ops-home-college-dorm-checklist": "ops-home-college-dorm-checklist",
  "ops-home-commute-ev-vs-gas-cost": "ops-home-commute-ev-vs-gas-cost",
  "ops-home-coupon-unit-stack-calc": "ops-home-coupon-unit-stack-calc",
  "ops-home-credit-freeze-status-log": "ops-home-credit-freeze-status-log",
  "ops-home-solar-battery-backup-hr": "ops-home-solar-battery-backup-hr",
  "ops-home-sourdough-baker-pct": "ops-home-sourdough-baker-pct",
  "ops-home-split-household-bills": "ops-home-split-household-bills",
  "ops-home-storage-bin-qr-index": "ops-home-storage-bin-qr-index",
  "ops-home-subscription-annual-audit": "ops-home-subscription-annual-audit",
  "ops-home-wedding-guest-seating": "ops-home-wedding-guest-seating",
  "ops-home-yard-fertilizer-spreader": "ops-home-yard-fertilizer-spreader",
  "pack-list-weather-days": "pack-list-weather-days",
  "pantry-freezer-inventory": "pantry-freezer-inventory",
  "passport-doc-expiry": "passport-doc-expiry",
  "vehicle-service-log": "vehicle-service-log"
}
REQ_FIELDS = {
  "ops-home-child-chore-allowance": [
    "spend_pct",
    "save_pct",
    "give_pct"
  ],
  "ops-home-college-dorm-checklist": [
    "roommates",
    "max_watts"
  ],
  "ops-home-commute-ev-vs-gas-cost": [
    "daily_miles_x10",
    "days",
    "kwh_cents",
    "ev_mi_x10",
    "eff_pct",
    "gas_cents",
    "mpg_x10"
  ],
  "ops-home-coupon-unit-stack-calc": [
    "tax_bps"
  ],
  "ops-home-credit-freeze-status-log": [
    "records"
  ],
  "ops-home-solar-battery-backup-hr": [
    "load_watts",
    "battery_wh",
    "dod_pct",
    "inv_pct"
  ],
  "ops-home-sourdough-baker-pct": [
    "flour_g",
    "water_g",
    "levain_flour_g",
    "levain_water_g",
    "salt_g"
  ],
  "ops-home-split-household-bills": [
    "bills",
    "ratios"
  ],
  "ops-home-storage-bin-qr-index": [
    "bins"
  ],
  "ops-home-subscription-annual-audit": [
    "charges"
  ],
  "ops-home-wedding-guest-seating": [
    "guests",
    "tables"
  ],
  "ops-home-yard-fertilizer-spreader": [
    "sqft",
    "n_pct",
    "target_n",
    "bag_lbs"
  ],
  "pack-list-weather-days": [
    "days",
    "weather"
  ],
  "pantry-freezer-inventory": [
    "as_of"
  ],
  "passport-doc-expiry": [
    "today",
    "docs"
  ],
  "vehicle-service-log": [
    "records"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-home-child-chore-allowance": [
    "chores",
    "chores_csv",
    "give_pct",
    "save_pct",
    "spend_pct"
  ],
  "ops-home-college-dorm-checklist": [
    "items",
    "items_csv",
    "max_watts",
    "roommates"
  ],
  "ops-home-commute-ev-vs-gas-cost": [
    "daily_miles_x10",
    "days",
    "eff_pct",
    "ev_mi_x10",
    "gas_cents",
    "kwh_cents",
    "mpg_x10"
  ],
  "ops-home-coupon-unit-stack-calc": [
    "items",
    "items_csv",
    "tax_bps"
  ],
  "ops-home-credit-freeze-status-log": [
    "notes",
    "pin",
    "records"
  ],
  "ops-home-solar-battery-backup-hr": [
    "battery_wh",
    "dod_pct",
    "inv_pct",
    "load_watts"
  ],
  "ops-home-sourdough-baker-pct": [
    "flour_g",
    "levain_flour_g",
    "levain_water_g",
    "salt_g",
    "water_g"
  ],
  "ops-home-split-household-bills": [
    "bills",
    "bills_csv",
    "ratios"
  ],
  "ops-home-storage-bin-qr-index": [
    "bins",
    "bins_csv"
  ],
  "ops-home-subscription-annual-audit": [
    "charges",
    "charges_csv"
  ],
  "ops-home-wedding-guest-seating": [
    "avoid",
    "guests",
    "pairs",
    "tables"
  ],
  "ops-home-yard-fertilizer-spreader": [
    "bag_lbs",
    "n_pct",
    "p_max_lbs",
    "p_pct",
    "sqft",
    "target_n"
  ],
  "pack-list-weather-days": [
    "activities",
    "days",
    "weather"
  ],
  "pantry-freezer-inventory": [
    "as_of",
    "inventory_csv",
    "items"
  ],
  "passport-doc-expiry": [
    "docs",
    "today"
  ],
  "vehicle-service-log": [
    "brake_interval",
    "oil_interval",
    "records",
    "tire_interval"
  ]
}.items()}
CSV_MODES = {
  "ops-home-child-chore-allowance": [
    "chores",
    "chores_csv"
  ],
  "ops-home-college-dorm-checklist": [
    "items",
    "items_csv"
  ],
  "ops-home-coupon-unit-stack-calc": [
    "items",
    "items_csv"
  ],
  "ops-home-split-household-bills": [
    "bills",
    "bills_csv"
  ],
  "ops-home-storage-bin-qr-index": [
    "bins",
    "bins_csv"
  ],
  "ops-home-subscription-annual-audit": [
    "charges",
    "charges_csv"
  ],
  "pantry-freezer-inventory": [
    "items",
    "inventory_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if tid == "ops-home-credit-freeze-status-log":
        return None
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None or payload[k] == "")]
        if cf in payload:
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf if cf in req else jf)
        elif jf not in payload or payload[jf] is None or payload[jf] == "":
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None or payload[k] == ""]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_chore(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"spend_pct", "save_pct", "give_pct", "chores", "chores_csv"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("spend_pct", "save_pct", "give_pct"):
            if d.get(k) is None:
                missing.append(k)
        if d.get("chores") is None and d.get("chores_csv") is None:
            missing.append("chores")
        if missing:
            return u.need(tid, sorted(missing))
        sp = u.int_in(d.get("spend_pct"), 0, 100)
        sv = u.int_in(d.get("save_pct"), 0, 100)
        gv = u.int_in(d.get("give_pct"), 0, 100)
        if sp is None or sv is None or gv is None or sp + sv + gv != 100:
            return u.inv(tid, "bad_input")
        rows = []
        cv = d.get("chores_csv")
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_input")
            raw = u.parse_csv(cv, ("child", "points", "rate_cents"), 50)
            if raw is None:
                return u.inv(tid, "bad_input")
            if not raw:
                return u.need(tid, ["chores"])
            for r in raw:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "bad_input")
                c = u.str_id(r[0], 80)
                p = u.csv_int(r[1], 0, 100000)
                rate = u.csv_int(r[2], 0, 100000)
                if c is None or p is None or rate is None:
                    return u.inv(tid, "bad_input")
                rows.append((c, p, rate))
        else:
            jv = d.get("chores")
            if not isinstance(jv, list):
                return u.inv(tid, "bad_input")
            if not jv:
                return u.need(tid, ["chores"])
            for r in jv:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                c = u.str_id(r.get("child"), 80)
                p = u.int_in(r.get("points"), 0, 100000)
                rate = u.int_in(r.get("rate_cents"), 0, 100000)
                if c is None or p is None or rate is None:
                    return u.inv(tid, "bad_input")
                rows.append((c, p, rate))
        earned = {}
        for c, p, rate in rows:
            earned[c] = earned.get(c, 0) + p * rate
        out = []
        for c in sorted(earned):
            e = earned[c]
            spend = u.div_he(e * sp, 100)
            rem = e - spend
            save = u.div_he(e * sv, 100)
            if save > rem:
                save = rem
            give = e - spend - save
            out.append({"child": c, "earned_cents": e, "spend_cents": spend, "save_cents": save, "give_cents": give})
        return {"task_id": tid, "status": "valid", "children": out, "total_earned_cents": sum(earned.values())}

    def fn_render_dorm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"roommates", "max_watts", "items", "items_csv"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("roommates", "max_watts"):
            if d.get(k) is None:
                missing.append(k)
        if d.get("items") is None and d.get("items_csv") is None:
            missing.append("items")
        if missing:
            return u.need(tid, sorted(missing))
        room = u.int_in(d.get("roommates"), 1, 50)
        maxw = u.int_in(d.get("max_watts"), 1, 5000)
        if room is None or maxw is None:
            return u.inv(tid, "bad_input")
        rows = []
        cv = d.get("items_csv")
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_input")
            raw = u.parse_csv(cv, ("item", "watts", "price_cents", "shared"), 50)
            if raw is None:
                return u.inv(tid, "bad_input")
            if not raw:
                return u.need(tid, ["items"])
            for r in raw:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                item = u.str_id(r[0], 80)
                watts = u.csv_int(r[1], 0, 10000)
                price = u.csv_int(r[2], 0, 100000000)
                shared = u.csv_bool(r[3])
                if item is None or watts is None or price is None or shared is None:
                    return u.inv(tid, "bad_input")
                rows.append((item, watts, price, shared))
        else:
            jv = d.get("items")
            if not isinstance(jv, list):
                return u.inv(tid, "bad_input")
            if not jv:
                return u.need(tid, ["items"])
            for r in jv:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                item = u.str_id(r.get("item"), 80)
                watts = u.int_in(r.get("watts"), 0, 10000)
                price = u.int_in(r.get("price_cents"), 0, 100000000)
                shared = r.get("shared")
                if not isinstance(shared, bool):
                    return u.inv(tid, "bad_input")
                if item is None or watts is None or price is None:
                    return u.inv(tid, "bad_input")
                rows.append((item, watts, price, shared))
        seen = set()
        out = []
        total = 0
        shared_total = 0
        for item, watts, price, shared in rows:
            key = item.lower()
            if key in seen:
                return u.inv(tid, "bad_input")
            seen.add(key)
            if watts > maxw:
                return u.inv(tid, "bad_input")
            if shared:
                per = u.div_he(price, room)
                rem = price - per * room
                shared_total += price
            else:
                per = 0
                rem = 0
            total += price
            out.append({"item": item, "watts": watts, "price_cents": price, "shared": shared, "per_roommate_cents": per, "remainder_cents": rem})
        out.sort(key=lambda x: x["item"].lower())
        return {"task_id": tid, "status": "valid", "items": out, "total_cents": total, "shared_total_cents": shared_total}

    def fn_render_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"daily_miles_x10", "days", "kwh_cents", "ev_mi_x10", "eff_pct", "gas_cents", "mpg_x10"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("daily_miles_x10", "days", "kwh_cents", "ev_mi_x10", "eff_pct", "gas_cents", "mpg_x10") if d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        dm = u.int_in(d.get("daily_miles_x10"), 1, 100000)
        days = u.int_in(d.get("days"), 1, 366)
        kwh = u.int_in(d.get("kwh_cents"), 1, 1000)
        evmi = u.int_in(d.get("ev_mi_x10"), 1, 1000)
        eff = u.int_in(d.get("eff_pct"), 1, 100)
        gas = u.int_in(d.get("gas_cents"), 1, 5000)
        mpg = u.int_in(d.get("mpg_x10"), 1, 2000)
        if None in (dm, days, kwh, evmi, eff, gas, mpg):
            return u.inv(tid, "bad_input")
        total_miles_x10 = dm * days
        ev_annual = u.div_he(dm * days * 100 * kwh, evmi * eff)
        gas_annual = u.div_he(dm * days * gas, mpg)
        ev_per_mile = u.div_he(ev_annual * 1000, total_miles_x10)
        gas_per_mile = u.div_he(gas_annual * 1000, total_miles_x10)
        return {"task_id": tid, "status": "valid", "ev_annual_cents": ev_annual, "gas_annual_cents": gas_annual, "savings_cents": gas_annual - ev_annual, "ev_cost_per_mile_cents_x100": ev_per_mile, "gas_cost_per_mile_cents_x100": gas_per_mile, "total_miles_x10": total_miles_x10}

    def fn_render_coupon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"tax_bps", "items", "items_csv"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("tax_bps") is None:
            missing.append("tax_bps")
        if d.get("items") is None and d.get("items_csv") is None:
            missing.append("items")
        if missing:
            return u.need(tid, sorted(missing))
        tax_bps = u.int_in(d.get("tax_bps"), 0, 2000)
        if tax_bps is None:
            return u.inv(tid, "bad_input")
        rows = []
        cv = d.get("items_csv")
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_input")
            raw = u.parse_csv(cv, ("item", "unit_cents", "qty", "taxable", "bogo", "mfr_cents", "store_pct"), 50)
            if raw is None:
                return u.inv(tid, "bad_input")
            if not raw:
                return u.need(tid, ["items"])
            for r in raw:
                if not isinstance(r, list) or len(r) != 7:
                    return u.inv(tid, "bad_input")
                item = u.str_id(r[0], 80)
                unit = u.csv_int(r[1], 1, 10000000)
                qty = u.csv_int(r[2], 1, 100)
                taxable = u.csv_bool(r[3])
                bogo = u.csv_bool(r[4])
                mfr = u.csv_int(r[5], 0, 10000000)
                spct = u.csv_int(r[6], 0, 100)
                if item is None or unit is None or qty is None or taxable is None or bogo is None or mfr is None or spct is None:
                    return u.inv(tid, "bad_input")
                rows.append((unit, qty, taxable, bogo, mfr, spct))
        else:
            jv = d.get("items")
            if not isinstance(jv, list):
                return u.inv(tid, "bad_input")
            if not jv:
                return u.need(tid, ["items"])
            for r in jv:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                item = u.str_id(r.get("item"), 80)
                unit = u.int_in(r.get("unit_cents"), 1, 10000000)
                qty = u.int_in(r.get("qty"), 1, 100)
                taxable = r.get("taxable")
                bogo = r.get("bogo")
                mfr = u.int_in(r.get("mfr_cents"), 0, 10000000)
                spct = u.int_in(r.get("store_pct"), 0, 100)
                if not isinstance(taxable, bool) or not isinstance(bogo, bool):
                    return u.inv(tid, "bad_input")
                if item is None or unit is None or qty is None or mfr is None or spct is None:
                    return u.inv(tid, "bad_input")
                rows.append((unit, qty, taxable, bogo, mfr, spct))
        subtotal = 0
        taxable_base = 0
        for unit, qty, taxable, bogo, mfr, spct in rows:
            paid_qty = qty - (qty // 2 if bogo else 0)
            gross = unit * paid_qty
            after_mfr = gross - mfr
            if after_mfr < 0:
                after_mfr = 0
            line_total = after_mfr - u.div_he(after_mfr * spct, 100)
            subtotal += line_total
            if taxable:
                taxable_base += line_total
        tax = u.div_he(taxable_base * tax_bps, 10000)
        return {"task_id": tid, "status": "valid", "subtotal_cents": subtotal, "taxable_base_cents": taxable_base, "tax_cents": tax, "total_cents": subtotal + tax, "line_count": len(rows)}

    def fn_render_credit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"records", "notes", "pin"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        if d.get("pin") not in (None, ""):
            return u.inv(tid, "pin_forbidden")
        notes = d.get("notes")
        if notes is not None:
            if not isinstance(notes, str):
                return u.inv(tid, "bad_input")
            low = notes.lower()
            if "pin" in low and any("0" <= ch <= "9" for ch in notes):
                return u.inv(tid, "pin_forbidden")
            if u.digits(notes) and 4 <= len(notes) <= 8:
                return u.inv(tid, "pin_forbidden")
        if d.get("records") is None or d.get("records") == "":
            return u.need(tid, ["records"])
        recs = d.get("records")
        if not isinstance(recs, list):
            return u.inv(tid, "bad_input")
        if not recs:
            return u.need(tid, ["records"])
        bureaus = ("Equifax", "Experian", "TransUnion", "Innovis")
        covered = set()
        seen_pairs = set()
        members = set()
        for r in recs:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            for k in r:
                if not isinstance(k, str):
                    return u.inv(tid, "bad_input")
                if "pin" in k.lower():
                    return u.inv(tid, "pin_forbidden")
                if k not in {"m", "b", "s"}:
                    return u.inv(tid, "bad_input")
            m = u.str_id(r.get("m"), 80)
            b = r.get("b")
            s = r.get("s")
            if m is None:
                return u.inv(tid, "bad_input")
            if not isinstance(b, str) or b not in bureaus:
                return u.inv(tid, "bad_input")
            if not isinstance(s, str) or s not in ("FROZEN", "UNFROZEN"):
                return u.inv(tid, "bad_input")
            for v in r.values():
                if isinstance(v, str) and u.digits(v) and 4 <= len(v) <= 8:
                    return u.inv(tid, "pin_forbidden")
            pair = m + "|" + b
            if pair in seen_pairs:
                return u.inv(tid, "bad_input")
            seen_pairs.add(pair)
            members.add(m)
            if s == "FROZEN":
                covered.add(pair)
        missing = []
        for m in sorted(members):
            for b in bureaus:
                if (m + "|" + b) not in covered:
                    missing.append(m + ":" + b)
        if missing:
            return u.need(tid, sorted(missing))
        return {"task_id": tid, "status": "valid", "members": sorted(members), "bureaus": 4, "record_count": len(recs)}

    RENDER_FNS = {
        "ops-home-child-chore-allowance": fn_render_chore,
        "ops-home-college-dorm-checklist": fn_render_dorm,
        "ops-home-commute-ev-vs-gas-cost": fn_render_ev,
        "ops-home-coupon-unit-stack-calc": fn_render_coupon,
        "ops-home-credit-freeze-status-log": fn_render_credit,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_solar(tid, d, u):
        req = ("load_watts", "battery_wh", "dod_pct", "inv_pct")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, sorted(set(miss)))
        lw = u.int_in(d["load_watts"], 1, 100000)
        bw = u.int_in(d["battery_wh"], 1, 10000000)
        dod = u.int_in(d["dod_pct"], 1, 100)
        inv = u.int_in(d["inv_pct"], 1, 100)
        if lw is None or bw is None or dod is None or inv is None:
            return u.inv(tid, "bad_input")
        q = u.div_he(bw * dod * inv, 10 * lw)
        return {"task_id": tid, "status": "valid", "runtime_hours_x1000": q,
                "runtime_hours": "%d.%03d" % (q // 1000, q % 1000)}

    def fn_render_bakers(tid, d, u):
        req = ("flour_g", "water_g", "levain_flour_g", "levain_water_g", "salt_g")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, sorted(set(miss)))
        fg = u.int_in(d["flour_g"], 0, 10000000)
        wg = u.int_in(d["water_g"], 0, 10000000)
        lfg = u.int_in(d["levain_flour_g"], 0, 10000000)
        lwg = u.int_in(d["levain_water_g"], 0, 10000000)
        sg = u.int_in(d["salt_g"], 0, 1000000)
        if fg is None or wg is None or lfg is None or lwg is None or sg is None:
            return u.inv(tid, "bad_input")
        total_flour = fg + lfg
        if total_flour <= 0:
            return u.inv(tid, "bad_input")
        hyd = u.div_he((wg + lwg) * 1000, total_flour)
        salt = u.div_he(sg * 1000, total_flour)
        inoc = u.div_he((lfg + lwg) * 1000, total_flour)
        return {"task_id": tid, "status": "valid", "hydration_pct_x10": hyd,
                "salt_pct_x10": salt, "inoculation_pct_x10": inoc}

    def fn_render_bills(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["bills", "ratios"])
        has_j = "bills" in d and d["bills"] is not None and not (isinstance(d["bills"], str) and d["bills"] == "")
        has_c = "bills_csv" in d and d["bills_csv"] is not None and not (isinstance(d["bills_csv"], str) and d["bills_csv"] == "")
        miss = []
        if not has_j and not has_c:
            miss.append("bills")
        rv = d.get("ratios")
        if rv is None or (isinstance(rv, str) and rv == ""):
            miss.append("ratios")
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(rv, dict) or len(rv) == 0:
            return u.inv(tid, "bad_input")
        weights = {}
        for k, v in rv.items():
            name = u.str_id(k, cap=80)
            w = u.int_in(v, 1, 1000000)
            if name is None or w is None or name in weights:
                return u.inv(tid, "bad_input")
            weights[name] = w
        rows = []
        if has_c:
            raw = d["bills_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("label", "cents", "payer", "shared"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if len(r) != 4:
                    return u.inv(tid, "bad_input")
                lab = u.str_id(r[0], cap=80)
                cents = u.csv_int(r[1], 0, 100000000)
                payer = u.str_id(r[2], cap=80)
                sh = u.csv_bool(r[3])
                if lab is None or cents is None or payer is None or sh is None:
                    return u.inv(tid, "bad_input")
                if payer not in weights:
                    return u.inv(tid, "bad_input")
                if sh:
                    rows.append((lab, cents, payer))
        else:
            raw = d["bills"]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                lab = u.str_id(it.get("label"), cap=80)
                cents = u.int_in(it.get("cents"), 0, 100000000)
                payer = u.str_id(it.get("payer"), cap=80)
                sh = it.get("shared")
                if lab is None or cents is None or payer is None or not isinstance(sh, bool):
                    return u.inv(tid, "bad_input")
                if payer not in weights:
                    return u.inv(tid, "bad_input")
                if sh:
                    rows.append((lab, cents, payer))
        if len(rows) == 0:
            return u.inv(tid, "bad_input")
        names = sorted(weights)
        wsum = sum(weights[n] for n in names)
        bal = {n: 0 for n in names}
        total = 0
        for lab, cents, payer in rows:
            total += cents
            bal[payer] += cents
            rems = {}
            shares = {}
            for n in names:
                shares[n] = cents * weights[n] // wsum
                rems[n] = cents * weights[n] % wsum
            leftover = cents - sum(shares[n] for n in names)
            order = sorted(names, key=lambda n: (-rems[n], n))
            for i in range(leftover):
                shares[order[i]] += 1
            for n in names:
                bal[n] -= shares[n]
        debtors = [[n, -bal[n]] for n in names if bal[n] < 0]
        creditors = [[n, bal[n]] for n in names if bal[n] > 0]
        transfers = []
        i = 0
        j = 0
        while i < len(debtors) and j < len(creditors):
            amt = debtors[i][1] if debtors[i][1] < creditors[j][1] else creditors[j][1]
            if amt > 0:
                transfers.append({"from": debtors[i][0], "to": creditors[j][0], "cents": amt})
            debtors[i][1] -= amt
            creditors[j][1] -= amt
            if debtors[i][1] == 0:
                i += 1
            if creditors[j][1] == 0:
                j += 1
        return {"task_id": tid, "status": "valid", "total_active_cents": total,
                "transfers": transfers, "balances": {n: bal[n] for n in names}}

    def fn_render_bins(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["bins"])
        bj = d.get("bins")
        bc = d.get("bins_csv")
        ok_j = "bins" in d and bj is not None and not (isinstance(bj, str) and bj == "")
        ok_c = "bins_csv" in d and bc is not None and not (isinstance(bc, str) and bc == "")
        if not ok_j and not ok_c:
            return u.need(tid, ["bins"])
        rows = []
        if ok_c:
            if not isinstance(bc, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(bc, ("loc", "tote", "item"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if len(r) != 3:
                    return u.inv(tid, "bad_input")
                loc = u.str_id(r[0], cap=16)
                tote = u.str_id(r[1], cap=32)
                item = u.str_id(r[2], cap=80)
                if loc is None or tote is None or item is None:
                    return u.inv(tid, "bad_input")
                rows.append((loc, tote, item))
        else:
            if not isinstance(bj, list):
                return u.inv(tid, "bad_input")
            for it in bj:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                loc = u.str_id(it.get("loc"), cap=16)
                tote = u.str_id(it.get("tote"), cap=32)
                item = u.str_id(it.get("item"), cap=80)
                if loc is None or tote is None or item is None:
                    return u.inv(tid, "bad_input")
                rows.append((loc, tote, item))
        if len(rows) == 0:
            return u.inv(tid, "bad_input")
        groups = {}
        for loc, tote, item in rows:
            lc = loc.strip().upper()
            if len(lc) < 2 or not lc[:3].isalpha():
                return u.inv(tid, "bad_input")
            key = (lc, tote.strip())
            if key not in groups:
                groups[key] = []
            groups[key].append(item)
        keys = sorted(groups, key=lambda k: (k[0][:3], k[0], k[1]))
        seq = {}
        item_bin = {}
        labels = []
        for key in keys:
            lc, tote = key
            pref = lc[:3]
            seq[pref] = seq.get(pref, 0) + 1
            bid = "%s-%02d" % (pref, seq[pref])
            uniq = sorted(set(groups[key]))
            for it in uniq:
                if it in item_bin and item_bin[it] != bid:
                    return u.inv(tid, "bad_input")
                item_bin[it] = bid
            labels.append("%s | %s | %s | %d" % (bid, lc, tote, len(uniq)))
        index = {it: item_bin[it] for it in sorted(item_bin)}
        return {"task_id": tid, "status": "valid", "labels": labels, "index": index, "bin_count": len(labels)}

    def fn_render_subs(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["charges"])
        cj = d.get("charges")
        cc = d.get("charges_csv")
        ok_j = "charges" in d and cj is not None and not (isinstance(cj, str) and cj == "")
        ok_c = "charges_csv" in d and cc is not None and not (isinstance(cc, str) and cc == "")
        if not ok_j and not ok_c:
            return u.need(tid, ["charges"])
        mult = {"weekly": 52, "monthly": 12, "quarterly": 4, "yearly": 1}
        cats = ("streaming", "cloud", "other")
        rows = []
        if ok_c:
            if not isinstance(cc, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(cc, ("name", "cents", "cycle", "category"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if len(r) != 4:
                    return u.inv(tid, "bad_input")
                nm = u.str_id(r[0], cap=80)
                cents = u.csv_int(r[1], 0, 100000000)
                cyc = u.str_id(r[2], cap=20)
                cat = u.str_id(r[3], cap=20)
                if nm is None or cents is None or cyc is None or cyc not in mult or cat is None or cat not in cats:
                    return u.inv(tid, "bad_input")
                rows.append((nm, cents, cyc, cat))
        else:
            if not isinstance(cj, list):
                return u.inv(tid, "bad_input")
            for it in cj:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                nm = u.str_id(it.get("name"), cap=80)
                cents = u.int_in(it.get("cents"), 0, 100000000)
                cyc = u.str_id(it.get("cycle"), cap=20)
                cat = u.str_id(it.get("category"), cap=20)
                if nm is None or cents is None or cyc is None or cyc not in mult or cat is None or cat not in cats:
                    return u.inv(tid, "bad_input")
                rows.append((nm, cents, cyc, cat))
        if len(rows) == 0:
            return u.inv(tid, "bad_input")
        total = 0
        counts = {"streaming": 0, "cloud": 0}
        for nm, cents, cyc, cat in rows:
            total += cents * mult[cyc]
            if cat in counts:
                counts[cat] += 1
        dups = sorted([c for c in ("streaming", "cloud") if counts[c] >= 2])
        return {"task_id": tid, "status": "valid", "total_annual_cents": total,
                "charge_count": len(rows), "duplicate_categories": dups}

    RENDER_FNS = {
        "ops-home-solar-battery-backup-hr": fn_render_solar,
        "ops-home-sourdough-baker-pct": fn_render_bakers,
        "ops-home-split-household-bills": fn_render_bills,
        "ops-home-storage-bin-qr-index": fn_render_bins,
        "ops-home-subscription-annual-audit": fn_render_subs,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_wedding(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in ("guests", "tables") if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("guests", "tables", "pairs", "avoid") for k in d):
            return u.inv(tid, "bad_input")
        guests, tables = d["guests"], d["tables"]
        if not isinstance(guests, list) or not isinstance(tables, list):
            return u.inv(tid, "bad_input")
        if not guests or len(guests) > 100 or len(tables) > 100:
            return u.inv(tid, "bad_input")
        gids = []
        for g in guests:
            v = u.str_id(g, 80)
            if v is None or v in gids:
                return u.inv(tid, "bad_input")
            gids.append(v)
        tinfo = []
        tids = set()
        for t in tables:
            if not isinstance(t, dict):
                return u.inv(tid, "bad_input")
            ti = u.str_id(t.get("id"), 80)
            cap = u.int_in(t.get("cap"), 1, 1000)
            if ti is None or cap is None or ti in tids:
                return u.inv(tid, "bad_input")
            tids.add(ti)
            tinfo.append((ti, cap))
        parent = {g: g for g in gids}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def link(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        gset = set(gids)
        for key in ("pairs", "avoid"):
            items = d.get(key, [])
            if not isinstance(items, list) or len(items) > 100:
                return u.inv(tid, "bad_input")
            for x in items:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_input")
                a, b = u.str_id(x.get("a"), 80), u.str_id(x.get("b"), 80)
                if a is None or b is None or a not in gset or b not in gset:
                    return u.inv(tid, "bad_input")
        for x in d.get("pairs", []):
            a, b = u.str_id(x.get("a"), 80), u.str_id(x.get("b"), 80)
            link(a, b)
        avoid_set = set()
        for x in d.get("avoid", []):
            a, b = u.str_id(x.get("a"), 80), u.str_id(x.get("b"), 80)
            avoid_set.add(frozenset((a, b)))
        groups = {}
        for g in gids:
            groups.setdefault(find(g), []).append(g)
        glist = sorted((sorted(v) for v in groups.values()), key=lambda z: z[0])
        rem = {ti: cap for ti, cap in tinfo}
        seat = {}
        order = [ti for ti, _ in tinfo]
        for grp in glist:
            for i in range(len(grp)):
                for j in range(i + 1, len(grp)):
                    if frozenset((grp[i], grp[j])) in avoid_set:
                        return u.inv(tid, "bad_input")
            placed = False
            for ti in order:
                if rem[ti] < len(grp):
                    continue
                bad = False
                for g in grp:
                    for og, ot in seat.items():
                        if ot == ti and frozenset((g, og)) in avoid_set:
                            bad = True
                            break
                    if bad:
                        break
                if not bad:
                    for g in grp:
                        seat[g] = ti
                    rem[ti] -= len(grp)
                    placed = True
                    break
            if not placed:
                return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid",
                "seating": [{"guest": g, "table": seat[g]} for g in sorted(seat)]}

    def fn_render_fert(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in ("sqft", "n_pct", "target_n", "bag_lbs") if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("sqft", "n_pct", "target_n", "bag_lbs", "p_pct", "p_max_lbs") for k in d):
            return u.inv(tid, "bad_input")
        sqft = u.int_in(d.get("sqft"), 1, 1000000)
        n_pct = u.int_in(d.get("n_pct"), 1, 100)
        tgt = u.int_in(d.get("target_n"), 1, 1000)
        bag = u.int_in(d.get("bag_lbs"), 1, 10000)
        ppct = u.int_in(d.get("p_pct", 0), 0, 100)
        if None in (sqft, n_pct, tgt, bag, ppct):
            return u.inv(tid, "bad_input")
        pmax = None
        if "p_max_lbs" in d and d["p_max_lbs"] is not None:
            pmax = u.int_in(d["p_max_lbs"], 0, 1000000)
            if pmax is None:
                return u.inv(tid, "bad_input")
        lbs = u.div_he(sqft * tgt * 100, 1000 * n_pct)
        bags = (lbs + bag - 1) // bag if lbs > 0 else 0
        p_app = u.div_he(lbs * ppct, 100)
        if pmax is not None and p_app > pmax:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "product_lbs": lbs,
                "bags": bags, "p_applied_lbs": p_app}

    def fn_render_pack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in ("days", "weather") if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("days", "weather", "activities") for k in d):
            return u.inv(tid, "bad_input")
        days = u.int_in(d.get("days"), 1, 60)
        if days is None:
            return u.inv(tid, "bad_input")
        weather = d.get("weather")
        if not isinstance(weather, str) or weather not in ("cold", "mild", "hot"):
            return u.inv(tid, "bad_input")
        acts = d.get("activities", [])
        if not isinstance(acts, list) or len(acts) > 10:
            return u.inv(tid, "bad_input")
        actset = set()
        for a in acts:
            if not isinstance(a, str) or a not in ("hike", "beach", "formal", "gym"):
                return u.inv(tid, "bad_input")
            actset.add(a)
        nights = days - 1
        items = {"shirts": days, "socks": days, "underwear": days,
                 "pajamas": max(1, nights), "daily_meds": days}
        if weather == "cold":
            items["jacket"] = 1
        if weather == "hot":
            items["sunscreen"] = 1
        gear = {"hike": "boots", "beach": "swimsuit", "formal": "formal_outfit", "gym": "gym_clothes"}
        for a in actset:
            items[gear[a]] = 1
        out = [{"item": k, "qty": items[k]} for k in sorted(items)]
        return {"task_id": tid, "status": "valid", "nights": nights, "items": out}

    def fn_render_pantry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "as_of" not in d:
            return u.need(tid, ["as_of"])
        if any(k not in ("as_of", "items", "inventory_csv") for k in d):
            return u.inv(tid, "bad_input")
        has_j, has_c = "items" in d, "inventory_csv" in d
        if not has_j and not has_c:
            return u.need(tid, ["items", "inventory_csv"])
        if has_j == has_c:
            return u.inv(tid, "bad_input")
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_input")
        recs = []
        if has_j:
            rows = d.get("items")
            if not isinstance(rows, list) or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, dict) or any(k not in ("item", "zone", "use_by", "qty") for k in r):
                    return u.inv(tid, "bad_input")
                name = u.str_id(r.get("item"), 80)
                zone = r.get("zone")
                dt = u.parse_date(r.get("use_by"))
                qty = u.int_in(r.get("qty"), 0, 1000)
                if name is None or not isinstance(zone, str) or zone not in ("pantry", "freezer") \
                        or dt is None or qty is None:
                    return u.inv(tid, "bad_input")
                recs.append((name, zone, dt, qty))
        else:
            raw = d.get("inventory_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("item", "zone", "use_by", "qty"), 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                name = u.str_id(r[0], 80)
                zone = r[1]
                dt = u.parse_date(r[2])
                qty = u.csv_int(r[3], 0, 1000)
                if name is None or zone not in ("pantry", "freezer") or dt is None or qty is None:
                    return u.inv(tid, "bad_input")
                recs.append((name, zone, dt, qty))
        names = set()
        for name, _, _, _ in recs:
            if name in names:
                return u.inv(tid, "bad_input")
            names.add(name)
        recs.sort(key=lambda z: (z[2], z[0]))
        out = []
        ztot = {}
        for name, zone, dt, qty in recs:
            out.append({"item": name, "zone": zone, "use_by": dt.isoformat(),
                        "qty": qty, "expired": dt < as_of})
            ztot[zone] = ztot.get(zone, 0) + qty
        return {"task_id": tid, "status": "valid", "items": out,
                "zone_totals": [{"zone": z, "qty": ztot[z]} for z in sorted(ztot)]}

    def fn_render_docs(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in ("today", "docs") if f not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in ("today", "docs") for k in d):
            return u.inv(tid, "bad_input")
        today = u.parse_date(d.get("today"))
        docs = d.get("docs")
        if today is None or not isinstance(docs, list) or len(docs) > 100:
            return u.inv(tid, "bad_input")
        parsed = []
        seen = set()
        for x in docs:
            if not isinstance(x, dict) or any(k not in ("doc", "kind", "expires") for k in x):
                return u.inv(tid, "bad_input")
            name = u.str_id(x.get("doc"), 80)
            kind = x.get("kind")
            exp = u.parse_date(x.get("expires"))
            if name is None or not isinstance(kind, str) or kind not in ("passport", "license", "id") \
                    or exp is None or name in seen:
                return u.inv(tid, "bad_input")
            seen.add(name)
            parsed.append((name, kind, exp))

        def mdays(y, m):
            if m == 2:
                return 29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28
            return 30 if m in (4, 6, 9, 11) else 31

        cy, cm = today.year, today.month + 6
        if cm > 12:
            cy += 1
            cm -= 12
        if cy > 9999:
            return u.inv(tid, "bad_input")
        cutoff = datetime.date(cy, cm, min(today.day, mdays(cy, cm)))
        out = []
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz//doc-expiry//EN"]
        for name, kind, exp in sorted(parsed):
            renew = exp <= cutoff
            out.append({"doc": name, "expires": exp.isoformat(), "renew": renew})
            if renew:
                ry, rm = exp.year, exp.month - 6
                if rm <= 0:
                    ry -= 1
                    rm += 12
                if ry < 1:
                    return u.inv(tid, "bad_input")
                rem = datetime.date(ry, rm, min(exp.day, mdays(ry, rm)))
                dt = "%04d%02d%02d" % (rem.year, rem.month, rem.day)
                lines.extend(["BEGIN:VEVENT", "UID:" + name + "-renew@blitz",
                              "DTSTART;VALUE=DATE:" + dt, "SUMMARY:Renew " + kind + " " + name,
                              "END:VEVENT"])
        lines.append("END:VCALENDAR")
        return {"task_id": tid, "status": "valid", "cutoff": cutoff.isoformat(),
                "docs": out, "ics": "\r\n".join(lines) + "\r\n"}

    RENDER_FNS = {
        "ops-home-wedding-guest-seating": fn_render_wedding,
        "ops-home-yard-fertilizer-spreader": fn_render_fert,
        "pack-list-weather-days": fn_render_pack,
        "pantry-freezer-inventory": fn_render_pantry,
        "passport-doc-expiry": fn_render_docs,
    }
    return RENDER_FNS


def _init_b3():
    SERVICES = ("oil", "tire", "brake")

    DEFAULT_INTERVALS = {"oil": 5000, "tire": 10000, "brake": 20000}

    def fn_render_vehicle_service_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "records" not in d or d.get("records") is None:
            return u.need(tid, ["records"])
        raw = d.get("records")
        if not isinstance(raw, list):
            return u.inv(tid, "bad_records")
        if len(raw) == 0:
            return u.need(tid, ["records"])
        if len(raw) > 20:
            return u.inv(tid, "too_many_records")
        intervals = {}
        for svc in SERVICES:
            key = svc + "_interval"
            if key in d and d.get(key) is not None:
                v = u.int_in(d.get(key), 100, 100000)
                if v is None:
                    return u.inv(tid, "bad_interval")
                intervals[svc] = v
            else:
                intervals[svc] = DEFAULT_INTERVALS[svc]
        rows = []
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_record")
            if "date" not in item or "odo" not in item or "cost" not in item or "svc" not in item:
                return u.inv(tid, "bad_record")
            dt = u.parse_date(item.get("date"))
            odo = u.int_in(item.get("odo"), 0, 2000000)
            cost = u.int_in(item.get("cost"), 0, 100000000)
            svc = item.get("svc")
            if dt is None or odo is None or cost is None:
                return u.inv(tid, "bad_record")
            if not isinstance(svc, str) or svc not in SERVICES:
                return u.inv(tid, "bad_service")
            rows.append((dt, odo, cost, svc))
        rows.sort(key=lambda r: (r[0], r[1]))
        for i in range(1, len(rows)):
            if rows[i][0] == rows[i - 1][0]:
                return u.inv(tid, "duplicate_date")
        for i in range(1, len(rows)):
            if rows[i][1] <= rows[i - 1][1]:
                return u.inv(tid, "odometer_not_monotonic")
        total = 0
        last_by = {}
        log = []
        for dt, odo, cost, svc in rows:
            total += cost
            last_by[svc] = odo
            log.append({
                "date": dt.isoformat(),
                "odo": odo,
                "cost": cost,
                "svc": svc,
            })
        n = len(rows)
        due = {}
        for svc in SERVICES:
            if svc in last_by:
                due[svc] = last_by[svc] + intervals[svc]
            else:
                due[svc] = None
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": n,
            "first_date": rows[0][0].isoformat(),
            "last_date": rows[-1][0].isoformat(),
            "latest_odometer": rows[-1][1],
            "total_cost_cents": total,
            "avg_cost_cents": u.div_he(total, n),
            "oil_due": due["oil"],
            "tire_due": due["tire"],
            "brake_due": due["brake"],
            "log": log,
        }

    RENDER_FNS = {"vehicle-service-log": fn_render_vehicle_service_log}
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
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
