#!/usr/bin/env python3
"""Clean-room independent verifier for ops-home-child-chore-allowance."""
from __future__ import annotations
import re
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
    def fn_check_chore(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"spend_pct", "save_pct", "give_pct", "chores", "chores_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        miss = []
        for k in ("spend_pct", "save_pct", "give_pct"):
            if k not in d or d[k] is None:
                miss.append(k)
        if d.get("chores") is None and d.get("chores_csv") is None:
            miss.append("chores")
        if miss:
            return u.need(tid, sorted(miss))
        a = u.int_in(d["spend_pct"], 0, 100)
        b = u.int_in(d["save_pct"], 0, 100)
        c = u.int_in(d["give_pct"], 0, 100)
        if a is None or b is None or c is None or a + b + c != 100:
            return u.inv(tid, "bad_input")
        tuples = []
        if d.get("chores_csv") is not None:
            raw = d["chores_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("child", "points", "rate_cents"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if len(parsed) == 0:
                return u.need(tid, ["chores"])
            for row in parsed:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_input")
                child = u.str_id(row[0], 80)
                pts = u.csv_int(row[1], 0, 100000)
                rate = u.csv_int(row[2], 0, 100000)
                if child is None or pts is None or rate is None:
                    return u.inv(tid, "bad_input")
                tuples.append((child, pts, rate))
        else:
            arr = d.get("chores")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            if len(arr) == 0:
                return u.need(tid, ["chores"])
            for row in arr:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                child = u.str_id(row.get("child"), 80)
                pts = u.int_in(row.get("points"), 0, 100000)
                rate = u.int_in(row.get("rate_cents"), 0, 100000)
                if child is None or pts is None or rate is None:
                    return u.inv(tid, "bad_input")
                tuples.append((child, pts, rate))
        totals = {}
        for child, pts, rate in tuples:
            totals[child] = totals.get(child, 0) + pts * rate
        result = []
        for child in sorted(totals):
            total = totals[child]
            spend = u.div_he(total * a, 100)
            left = total - spend
            save = u.div_he(total * b, 100)
            if save > left:
                save = left
            give = total - spend - save
            result.append({"child": child, "earned_cents": total, "spend_cents": spend, "save_cents": save, "give_cents": give})
        return {"task_id": tid, "status": "valid", "children": result, "total_earned_cents": sum(totals.values())}

    def fn_check_dorm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"roommates", "max_watts", "items", "items_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        miss = []
        for k in ("roommates", "max_watts"):
            if k not in d or d[k] is None:
                miss.append(k)
        if d.get("items") is None and d.get("items_csv") is None:
            miss.append("items")
        if miss:
            return u.need(tid, sorted(miss))
        room = u.int_in(d["roommates"], 1, 50)
        maxw = u.int_in(d["max_watts"], 1, 5000)
        if room is None or maxw is None:
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("items_csv") is not None:
            raw = d["items_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("item", "watts", "price_cents", "shared"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if len(parsed) == 0:
                return u.need(tid, ["items"])
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                item = u.str_id(row[0], 80)
                watts = u.csv_int(row[1], 0, 10000)
                price = u.csv_int(row[2], 0, 100000000)
                shared = u.csv_bool(row[3])
                if item is None or watts is None or price is None or shared is None:
                    return u.inv(tid, "bad_input")
                rows.append((item, watts, price, shared))
        else:
            arr = d.get("items")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            if len(arr) == 0:
                return u.need(tid, ["items"])
            for row in arr:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                item = u.str_id(row.get("item"), 80)
                watts = u.int_in(row.get("watts"), 0, 10000)
                price = u.int_in(row.get("price_cents"), 0, 100000000)
                shared = row.get("shared")
                if not isinstance(shared, bool):
                    return u.inv(tid, "bad_input")
                if item is None or watts is None or price is None:
                    return u.inv(tid, "bad_input")
                rows.append((item, watts, price, shared))
        names = set()
        result = []
        total = 0
        shared_total = 0
        for item, watts, price, shared in rows:
            key = item.lower()
            if key in names:
                return u.inv(tid, "bad_input")
            names.add(key)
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
            result.append({"item": item, "watts": watts, "price_cents": price, "shared": shared, "per_roommate_cents": per, "remainder_cents": rem})
        result.sort(key=lambda x: x["item"].lower())
        return {"task_id": tid, "status": "valid", "items": result, "total_cents": total, "shared_total_cents": shared_total}

    def fn_check_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("daily_miles_x10", "days", "kwh_cents", "ev_mi_x10", "eff_pct", "gas_cents", "mpg_x10")
        if any((not isinstance(k, str)) or k not in keys for k in d):
            return u.inv(tid, "bad_input")
        miss = []
        for k in keys:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        dm = u.int_in(d["daily_miles_x10"], 1, 100000)
        days = u.int_in(d["days"], 1, 366)
        kwh = u.int_in(d["kwh_cents"], 1, 1000)
        evmi = u.int_in(d["ev_mi_x10"], 1, 1000)
        eff = u.int_in(d["eff_pct"], 1, 100)
        gas = u.int_in(d["gas_cents"], 1, 5000)
        mpg = u.int_in(d["mpg_x10"], 1, 2000)
        if dm is None or days is None or kwh is None or evmi is None or eff is None or gas is None or mpg is None:
            return u.inv(tid, "bad_input")
        tm = dm * days
        ev_a = u.div_he(dm * days * 100 * kwh, evmi * eff)
        gas_a = u.div_he(dm * days * gas, mpg)
        return {"task_id": tid, "status": "valid", "ev_annual_cents": ev_a, "gas_annual_cents": gas_a, "savings_cents": gas_a - ev_a, "ev_cost_per_mile_cents_x100": u.div_he(ev_a * 1000, tm), "gas_cost_per_mile_cents_x100": u.div_he(gas_a * 1000, tm), "total_miles_x10": tm}

    def fn_check_coupon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"tax_bps", "items", "items_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        miss = []
        if d.get("tax_bps") is None:
            miss.append("tax_bps")
        if d.get("items") is None and d.get("items_csv") is None:
            miss.append("items")
        if miss:
            return u.need(tid, sorted(miss))
        tax_bps = u.int_in(d["tax_bps"], 0, 2000)
        if tax_bps is None:
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("items_csv") is not None:
            raw = d["items_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("item", "unit_cents", "qty", "taxable", "bogo", "mfr_cents", "store_pct"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if len(parsed) == 0:
                return u.need(tid, ["items"])
            for row in parsed:
                if not isinstance(row, list) or len(row) != 7:
                    return u.inv(tid, "bad_input")
                item = u.str_id(row[0], 80)
                unit = u.csv_int(row[1], 1, 10000000)
                qty = u.csv_int(row[2], 1, 100)
                taxable = u.csv_bool(row[3])
                bogo = u.csv_bool(row[4])
                mfr = u.csv_int(row[5], 0, 10000000)
                spct = u.csv_int(row[6], 0, 100)
                if item is None or unit is None or qty is None or taxable is None or bogo is None or mfr is None or spct is None:
                    return u.inv(tid, "bad_input")
                rows.append((unit, qty, taxable, bogo, mfr, spct))
        else:
            arr = d.get("items")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            if len(arr) == 0:
                return u.need(tid, ["items"])
            for row in arr:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                item = u.str_id(row.get("item"), 80)
                unit = u.int_in(row.get("unit_cents"), 1, 10000000)
                qty = u.int_in(row.get("qty"), 1, 100)
                taxable = row.get("taxable")
                bogo = row.get("bogo")
                mfr = u.int_in(row.get("mfr_cents"), 0, 10000000)
                spct = u.int_in(row.get("store_pct"), 0, 100)
                if not isinstance(taxable, bool) or not isinstance(bogo, bool):
                    return u.inv(tid, "bad_input")
                if item is None or unit is None or qty is None or mfr is None or spct is None:
                    return u.inv(tid, "bad_input")
                rows.append((unit, qty, taxable, bogo, mfr, spct))
        subtotal = 0
        taxable_base = 0
        for unit, qty, taxable, bogo, mfr, spct in rows:
            paid_qty = qty // 2 if bogo else qty
            if bogo:
                paid_qty = qty - qty // 2
            gross = unit * paid_qty
            after_mfr = gross - mfr if gross > mfr else 0
            line_total = after_mfr - u.div_he(after_mfr * spct, 100)
            subtotal += line_total
            if taxable:
                taxable_base += line_total
        tax = u.div_he(taxable_base * tax_bps, 10000)
        return {"task_id": tid, "status": "valid", "subtotal_cents": subtotal, "taxable_base_cents": taxable_base, "tax_cents": tax, "total_cents": subtotal + tax, "line_count": len(rows)}

    def fn_check_credit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"records", "notes", "pin"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        if d.get("pin") is not None and d.get("pin") != "":
            return u.inv(tid, "pin_forbidden")
        notes = d.get("notes")
        if notes is not None:
            if not isinstance(notes, str):
                return u.inv(tid, "bad_input")
            if "pin" in notes.lower() and any(ch in "0123456789" for ch in notes):
                return u.inv(tid, "pin_forbidden")
            if u.digits(notes) and len(notes) >= 4 and len(notes) <= 8:
                return u.inv(tid, "pin_forbidden")
        recs = d.get("records")
        if recs is None or recs == "":
            return u.need(tid, ["records"])
        if not isinstance(recs, list):
            return u.inv(tid, "bad_input")
        if len(recs) == 0:
            return u.need(tid, ["records"])
        bureaus = ("Equifax", "Experian", "TransUnion", "Innovis")
        frozen = set()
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
                frozen.add(pair)
        missing = []
        for m in sorted(members):
            for b in bureaus:
                if (m + "|" + b) not in frozen:
                    missing.append(m + ":" + b)
        if missing:
            return u.need(tid, sorted(missing))
        return {"task_id": tid, "status": "valid", "members": sorted(members), "bureaus": 4, "record_count": len(recs)}

    CHECK_FNS = {
        "ops-home-child-chore-allowance": fn_check_chore,
        "ops-home-college-dorm-checklist": fn_check_dorm,
        "ops-home-commute-ev-vs-gas-cost": fn_check_ev,
        "ops-home-coupon-unit-stack-calc": fn_check_coupon,
        "ops-home-credit-freeze-status-log": fn_check_credit,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_solar(tid, d, u):
        req = ("load_watts", "battery_wh", "dod_pct", "inv_pct")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        missing = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                missing.append(k)
        if missing:
            return u.need(tid, sorted(set(missing)))
        load = u.int_in(d["load_watts"], 1, 100000)
        batt = u.int_in(d["battery_wh"], 1, 10000000)
        dodp = u.int_in(d["dod_pct"], 1, 100)
        eff = u.int_in(d["inv_pct"], 1, 100)
        if load is None or batt is None or dodp is None or eff is None:
            return u.inv(tid, "bad_input")
        val = u.div_he(batt * dodp * eff, 10 * load)
        txt = "%d.%03d" % (val // 1000, val % 1000)
        return {"task_id": tid, "status": "valid", "runtime_hours_x1000": val, "runtime_hours": txt}

    def fn_check_bakers(tid, d, u):
        req = ("flour_g", "water_g", "levain_flour_g", "levain_water_g", "salt_g")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = []
        for k in req:
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                miss.append(k)
        if miss:
            return u.need(tid, sorted(set(miss)))
        vals = []
        for k, hi in (("flour_g", 10000000), ("water_g", 10000000), ("levain_flour_g", 10000000),
                      ("levain_water_g", 10000000), ("salt_g", 1000000)):
            v = u.int_in(d[k], 0, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        fg, wg, lfg, lwg, sg = vals
        tf = fg + lfg
        if tf <= 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid",
                "hydration_pct_x10": u.div_he((wg + lwg) * 1000, tf),
                "salt_pct_x10": u.div_he(sg * 1000, tf),
                "inoculation_pct_x10": u.div_he((lfg + lwg) * 1000, tf)}

    def fn_check_bills(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["bills", "ratios"])
        bj = d.get("bills")
        bc = d.get("bills_csv")
        ok_j = "bills" in d and bj is not None and not (isinstance(bj, str) and bj == "")
        ok_c = "bills_csv" in d and bc is not None and not (isinstance(bc, str) and bc == "")
        missing = []
        if not ok_j and not ok_c:
            missing.append("bills")
        rat = d.get("ratios")
        if rat is None or (isinstance(rat, str) and rat == ""):
            missing.append("ratios")
        if missing:
            return u.need(tid, sorted(missing))
        if not isinstance(rat, dict) or not rat:
            return u.inv(tid, "bad_input")
        wts = {}
        for key in rat:
            nm = u.str_id(key, cap=80)
            w = u.int_in(rat[key], 1, 1000000)
            if nm is None or w is None or nm in wts:
                return u.inv(tid, "bad_input")
            wts[nm] = w
        active = []
        if ok_c:
            if not isinstance(bc, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(bc, ("label", "cents", "payer", "shared"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_input")
            for row in table:
                if len(row) != 4:
                    return u.inv(tid, "bad_input")
                a = u.str_id(row[0], cap=80)
                b = u.csv_int(row[1], 0, 100000000)
                c = u.str_id(row[2], cap=80)
                s = u.csv_bool(row[3])
                if a is None or b is None or c is None or s is None or c not in wts:
                    return u.inv(tid, "bad_input")
                if s:
                    active.append((a, b, c))
        else:
            if not isinstance(bj, list):
                return u.inv(tid, "bad_input")
            for rec in bj:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                a = u.str_id(rec.get("label"), cap=80)
                b = u.int_in(rec.get("cents"), 0, 100000000)
                c = u.str_id(rec.get("payer"), cap=80)
                s = rec.get("shared")
                if a is None or b is None or c is None or not isinstance(s, bool) or c not in wts:
                    return u.inv(tid, "bad_input")
                if s:
                    active.append((a, b, c))
        if not active:
            return u.inv(tid, "bad_input")
        people = sorted(wts)
        tw = sum(wts[p] for p in people)
        balances = {p: 0 for p in people}
        total = 0
        for a, b, c in active:
            total += b
            balances[c] += b
            rem = {p: (b * wts[p]) % tw for p in people}
            part = {p: (b * wts[p]) // tw for p in people}
            diff = b - sum(part[p] for p in people)
            ranked = sorted(people, key=lambda p: (-rem[p], p))
            for t in range(diff):
                part[ranked[t]] += 1
            for p in people:
                balances[p] -= part[p]
        owe = [[p, -balances[p]] for p in people if balances[p] < 0]
        due = [[p, balances[p]] for p in people if balances[p] > 0]
        out = []
        x = 0
        y = 0
        while x < len(owe) and y < len(due):
            m = min(owe[x][1], due[y][1])
            if m:
                out.append({"from": owe[x][0], "to": due[y][0], "cents": m})
            owe[x][1] -= m
            due[y][1] -= m
            if owe[x][1] == 0:
                x += 1
            if due[y][1] == 0:
                y += 1
        return {"task_id": tid, "status": "valid", "total_active_cents": total,
                "transfers": out, "balances": {p: balances[p] for p in people}}

    def fn_check_bins(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["bins"])
        bj = d.get("bins")
        bc = d.get("bins_csv")
        ok_j = "bins" in d and bj is not None and not (isinstance(bj, str) and bj == "")
        ok_c = "bins_csv" in d and bc is not None and not (isinstance(bc, str) and bc == "")
        if not ok_j and not ok_c:
            return u.need(tid, ["bins"])
        recs = []
        if ok_c:
            if not isinstance(bc, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(bc, ("loc", "tote", "item"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_input")
            for row in table:
                if len(row) != 3:
                    return u.inv(tid, "bad_input")
                a = u.str_id(row[0], cap=16)
                b = u.str_id(row[1], cap=32)
                c = u.str_id(row[2], cap=80)
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_input")
                recs.append((a, b, c))
        else:
            if not isinstance(bj, list):
                return u.inv(tid, "bad_input")
            for rec in bj:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                a = u.str_id(rec.get("loc"), cap=16)
                b = u.str_id(rec.get("tote"), cap=32)
                c = u.str_id(rec.get("item"), cap=80)
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_input")
                recs.append((a, b, c))
        if not recs:
            return u.inv(tid, "bad_input")
        buckets = {}
        for a, b, c in recs:
            loc = a.strip().upper()
            if len(loc) < 2 or not loc[:3].isalpha():
                return u.inv(tid, "bad_input")
            k = (loc, b.strip())
            if k not in buckets:
                buckets[k] = []
            buckets[k].append(c)
        ordered = sorted(buckets, key=lambda k: (k[0][:3], k[0], k[1]))
        counters = {}
        rev = {}
        labels = []
        for k in ordered:
            loc, tote = k
            p = loc[:3]
            counters[p] = counters.get(p, 0) + 1
            code = "%s-%02d" % (p, counters[p])
            items = sorted(set(buckets[k]))
            for it in items:
                if it in rev and rev[it] != code:
                    return u.inv(tid, "bad_input")
                rev[it] = code
            labels.append("%s | %s | %s | %d" % (code, loc, tote, len(items)))
        idx = {it: rev[it] for it in sorted(rev)}
        return {"task_id": tid, "status": "valid", "labels": labels, "index": idx, "bin_count": len(labels)}

    def fn_check_subs(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["charges"])
        cj = d.get("charges")
        cc = d.get("charges_csv")
        ok_j = "charges" in d and cj is not None and not (isinstance(cj, str) and cj == "")
        ok_c = "charges_csv" in d and cc is not None and not (isinstance(cc, str) and cc == "")
        if not ok_j and not ok_c:
            return u.need(tid, ["charges"])
        cycles = {"weekly": 52, "monthly": 12, "quarterly": 4, "yearly": 1}
        allowed_cats = ("streaming", "cloud", "other")
        recs = []
        if ok_c:
            if not isinstance(cc, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(cc, ("name", "cents", "cycle", "category"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_input")
            for row in table:
                if len(row) != 4:
                    return u.inv(tid, "bad_input")
                a = u.str_id(row[0], cap=80)
                b = u.csv_int(row[1], 0, 100000000)
                c = u.str_id(row[2], cap=20)
                e = u.str_id(row[3], cap=20)
                if a is None or b is None or c is None or c not in cycles or e is None or e not in allowed_cats:
                    return u.inv(tid, "bad_input")
                recs.append((a, b, c, e))
        else:
            if not isinstance(cj, list):
                return u.inv(tid, "bad_input")
            for rec in cj:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                a = u.str_id(rec.get("name"), cap=80)
                b = u.int_in(rec.get("cents"), 0, 100000000)
                c = u.str_id(rec.get("cycle"), cap=20)
                e = u.str_id(rec.get("category"), cap=20)
                if a is None or b is None or c is None or c not in cycles or e is None or e not in allowed_cats:
                    return u.inv(tid, "bad_input")
                recs.append((a, b, c, e))
        if not recs:
            return u.inv(tid, "bad_input")
        annual = 0
        sc = 0
        ccnt = 0
        for a, b, c, e in recs:
            annual += b * cycles[c]
            if e == "streaming":
                sc += 1
            elif e == "cloud":
                ccnt += 1
        dups = []
        if ccnt >= 2:
            dups.append("cloud")
        if sc >= 2:
            dups.append("streaming")
        return {"task_id": tid, "status": "valid", "total_annual_cents": annual,
                "charge_count": len(recs), "duplicate_categories": dups}

    CHECK_FNS = {
        "ops-home-solar-battery-backup-hr": fn_check_solar,
        "ops-home-sourdough-baker-pct": fn_check_bakers,
        "ops-home-split-household-bills": fn_check_bills,
        "ops-home-storage-bin-qr-index": fn_check_bins,
        "ops-home-subscription-annual-audit": fn_check_subs,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_wedding(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("guests", "tables") if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if not set(d.keys()).issubset({"guests", "tables", "pairs", "avoid"}):
            return u.inv(tid, "bad_input")
        raw_guests, raw_tables = d["guests"], d["tables"]
        if (
            type(raw_guests) is not list
            or type(raw_tables) is not list
            or not (1 <= len(raw_guests) <= 100)
            or len(raw_tables) > 100
        ):
            return u.inv(tid, "bad_input")
        guest_order = []
        guest_set = set()
        for g in raw_guests:
            gid = u.str_id(g, 80)
            if gid is None or gid in guest_set:
                return u.inv(tid, "bad_input")
            guest_set.add(gid)
            guest_order.append(gid)
        cap_by_table = {}
        table_order = []
        for tbl in raw_tables:
            if type(tbl) is not dict:
                return u.inv(tid, "bad_input")
            tname = u.str_id(tbl.get("id"), 80)
            tcap = u.int_in(tbl.get("cap"), 1, 1000)
            if tname is None or tcap is None or tname in cap_by_table:
                return u.inv(tid, "bad_input")
            cap_by_table[tname] = tcap
            table_order.append(tname)
        adj_together = {g: set() for g in guest_order}
        avoid_adj = {g: set() for g in guest_order}
        for key, target in (("pairs", adj_together), ("avoid", avoid_adj)):
            edges = d.get(key, [])
            if type(edges) is not list or len(edges) > 100:
                return u.inv(tid, "bad_input")
            for edge in edges:
                if type(edge) is not dict:
                    return u.inv(tid, "bad_input")
                u_g = u.str_id(edge.get("a"), 80)
                v_g = u.str_id(edge.get("b"), 80)
                if u_g is None or v_g is None or u_g not in guest_set or v_g not in guest_set:
                    return u.inv(tid, "bad_input")
                target[u_g].add(v_g)
                target[v_g].add(u_g)
        visited = set()
        clusters = []
        for g in guest_order:
            if g in visited:
                continue
            stack = [g]
            comp = []
            visited.add(g)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for nxt in adj_together[cur]:
                    if nxt not in visited:
                        visited.add(nxt)
                        stack.append(nxt)
            comp.sort()
            clusters.append(comp)
        clusters.sort(key=lambda grp: grp[0])
        occupants = {t: [] for t in table_order}
        assignment = {}
        for comp in clusters:
            comp_set = set(comp)
            for member in comp:
                if any(other in avoid_adj[member] and other != member for other in comp_set):
                    return u.inv(tid, "bad_input")
            chosen_table = None
            for tname in table_order:
                if cap_by_table[tname] - len(occupants[tname]) < len(comp):
                    continue
                if any(
                    seated in avoid_adj[member]
                    for member in comp
                    for seated in occupants[tname]
                ):
                    continue
                chosen_table = tname
                break
            if chosen_table is None:
                return u.inv(tid, "bad_input")
            occupants[chosen_table].extend(comp)
            for member in comp:
                assignment[member] = chosen_table
        return {
            "task_id": tid,
            "status": "valid",
            "seating": [{"guest": g, "table": assignment[g]} for g in sorted(assignment)],
        }

    def fn_check_fert(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("sqft", "n_pct", "target_n", "bag_lbs") if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if not set(d.keys()).issubset({"sqft", "n_pct", "target_n", "bag_lbs", "p_pct", "p_max_lbs"}):
            return u.inv(tid, "bad_input")
        area = u.int_in(d["sqft"], 1, 1000000)
        n_ratio = u.int_in(d["n_pct"], 1, 100)
        n_target = u.int_in(d["target_n"], 1, 1000)
        bag_wt = u.int_in(d["bag_lbs"], 1, 10000)
        p_ratio = u.int_in(d.get("p_pct", 0), 0, 100)
        if any(v is None for v in (area, n_ratio, n_target, bag_wt, p_ratio)):
            return u.inv(tid, "bad_input")
        p_cap = None
        if "p_max_lbs" in d and d["p_max_lbs"] is not None:
            p_cap = u.int_in(d["p_max_lbs"], 0, 1000000)
            if p_cap is None:
                return u.inv(tid, "bad_input")
        total_prod = u.div_he(area * n_target * 100, 1000 * n_ratio)
        bag_count = 0 if total_prod == 0 else -(-total_prod // bag_wt)
        p_lbs = u.div_he(total_prod * p_ratio, 100)
        if p_cap is not None and p_lbs > p_cap:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "product_lbs": total_prod,
            "bags": bag_count,
            "p_applied_lbs": p_lbs,
        }

    def fn_check_pack(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("days", "weather") if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if not set(d.keys()).issubset({"days", "weather", "activities"}):
            return u.inv(tid, "bad_input")
        trip_days = u.int_in(d["days"], 1, 60)
        climate = d["weather"]
        raw_acts = d.get("activities", [])
        if (
            trip_days is None
            or type(climate) is not str
            or climate not in frozenset(("cold", "mild", "hot"))
            or type(raw_acts) is not list
            or len(raw_acts) > 10
        ):
            return u.inv(tid, "bad_input")
        gear_map = {
            "hike": "boots",
            "beach": "swimsuit",
            "formal": "formal_outfit",
            "gym": "gym_clothes",
        }
        chosen_gear = set()
        for act in raw_acts:
            if type(act) is not str or act not in gear_map:
                return u.inv(tid, "bad_input")
            chosen_gear.add(gear_map[act])
        trip_nights = trip_days - 1
        kit = {
            "daily_meds": trip_days,
            "pajamas": trip_nights if trip_nights >= 1 else 1,
            "shirts": trip_days,
            "socks": trip_days,
            "underwear": trip_days,
        }
        if climate == "cold":
            kit["jacket"] = 1
        elif climate == "hot":
            kit["sunscreen"] = 1
        for gname in chosen_gear:
            kit[gname] = 1
        return {
            "task_id": tid,
            "status": "valid",
            "nights": trip_nights,
            "items": [{"item": k, "qty": kit[k]} for k in sorted(kit)],
        }

    def fn_check_pantry(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "as_of" not in d:
            return u.need(tid, ["as_of"])
        if not set(d.keys()).issubset({"as_of", "items", "inventory_csv"}):
            return u.inv(tid, "bad_input")
        use_json = "items" in d
        use_csv = "inventory_csv" in d
        if not use_json and not use_csv:
            return u.need(tid, ["items", "inventory_csv"])
        if use_json and use_csv:
            return u.inv(tid, "bad_input")
        ref_date = u.parse_date(d["as_of"])
        if ref_date is None:
            return u.inv(tid, "bad_input")
        valid_zones = frozenset(("pantry", "freezer"))
        by_name = {}
        if use_json:
            jrows = d["items"]
            if type(jrows) is not list or len(jrows) > 50:
                return u.inv(tid, "bad_input")
            for entry in jrows:
                if type(entry) is not dict or not set(entry.keys()).issubset({"item", "zone", "use_by", "qty"}):
                    return u.inv(tid, "bad_input")
                iname = u.str_id(entry.get("item"), 80)
                zname = entry.get("zone")
                udate = u.parse_date(entry.get("use_by"))
                qval = u.int_in(entry.get("qty"), 0, 1000)
                if (
                    iname is None
                    or type(zname) is not str
                    or zname not in valid_zones
                    or udate is None
                    or qval is None
                    or iname in by_name
                ):
                    return u.inv(tid, "bad_input")
                by_name[iname] = (udate, zname, qval)
        else:
            blob = d["inventory_csv"]
            if type(blob) is not str:
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(blob, ("item", "zone", "use_by", "qty"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 4:
                    return u.inv(tid, "bad_input")
                iname = u.str_id(cols[0], 80)
                zname = cols[1]
                udate = u.parse_date(cols[2])
                qval = u.csv_int(cols[3], 0, 1000)
                if (
                    iname is None
                    or zname not in valid_zones
                    or udate is None
                    or qval is None
                    or iname in by_name
                ):
                    return u.inv(tid, "bad_input")
                by_name[iname] = (udate, zname, qval)
        sorted_entries = sorted(by_name.items(), key=lambda kv: (kv[1][0], kv[0]))
        rendered = []
        zone_sums = {}
        for iname, (udate, zname, qval) in sorted_entries:
            rendered.append({
                "item": iname,
                "zone": zname,
                "use_by": udate.isoformat(),
                "qty": qval,
                "expired": udate < ref_date,
            })
            zone_sums[zname] = zone_sums.get(zname, 0) + qval
        return {
            "task_id": tid,
            "status": "valid",
            "items": rendered,
            "zone_totals": [{"zone": z, "qty": zone_sums[z]} for z in sorted(zone_sums)],
        }

    def fn_check_docs(tid, d, u):
        import calendar as _cal
        import datetime as _dt
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("today", "docs") if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if not set(d.keys()).issubset({"today", "docs"}):
            return u.inv(tid, "bad_input")
        cur_dt = u.parse_date(d["today"])
        raw_docs = d["docs"]
        if cur_dt is None or type(raw_docs) is not list or len(raw_docs) > 100:
            return u.inv(tid, "bad_input")
        valid_kinds = frozenset(("passport", "license", "id"))
        doc_map = {}
        for obj in raw_docs:
            if type(obj) is not dict or not set(obj.keys()).issubset({"doc", "kind", "expires"}):
                return u.inv(tid, "bad_input")
            dname = u.str_id(obj.get("doc"), 80)
            dkind = obj.get("kind")
            edate = u.parse_date(obj.get("expires"))
            if (
                dname is None
                or type(dkind) is not str
                or dkind not in valid_kinds
                or edate is None
                or dname in doc_map
            ):
                return u.inv(tid, "bad_input")
            doc_map[dname] = (dkind, edate)

        def shift_months(dt_val, delta):
            total_m = dt_val.year * 12 + (dt_val.month - 1) + delta
            yr, mo0 = divmod(total_m, 12)
            mo = mo0 + 1
            if yr < 1 or yr > 9999:
                return None
            return _dt.date(yr, mo, min(dt_val.day, _cal.monthrange(yr, mo)[1]))

        horizon = shift_months(cur_dt, 6)
        if horizon is None:
            return u.inv(tid, "bad_input")
        doc_out = []
        ics_rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz//doc-expiry//EN"]
        for dname in sorted(doc_map):
            dkind, edate = doc_map[dname]
            needs_renew = edate <= horizon
            doc_out.append({"doc": dname, "expires": edate.isoformat(), "renew": needs_renew})
            if needs_renew:
                remind_dt = shift_months(edate, -6)
                if remind_dt is None:
                    return u.inv(tid, "bad_input")
                stamp = f"{remind_dt.year:04d}{remind_dt.month:02d}{remind_dt.day:02d}"
                ics_rows.extend((
                    "BEGIN:VEVENT",
                    f"UID:{dname}-renew@blitz",
                    f"DTSTART;VALUE=DATE:{stamp}",
                    f"SUMMARY:Renew {dkind} {dname}",
                    "END:VEVENT",
                ))
        ics_rows.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "cutoff": horizon.isoformat(),
            "docs": doc_out,
            "ics": "\r\n".join(ics_rows) + "\r\n",
        }

    CHECK_FNS = {
        "ops-home-wedding-guest-seating": fn_check_wedding,
        "ops-home-yard-fertilizer-spreader": fn_check_fert,
        "pack-list-weather-days": fn_check_pack,
        "pantry-freezer-inventory": fn_check_pantry,
        "passport-doc-expiry": fn_check_docs,
    }
    return CHECK_FNS


def _init_b3():
    SERVICES = ("oil", "tire", "brake")

    DEFAULT_INTERVALS = {"oil": 5000, "tire": 10000, "brake": 20000}

    def fn_check_vehicle_service_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if not ("records" in d):
            return u.need(tid, ["records"])
        if d["records"] is None:
            return u.need(tid, ["records"])
        recs = d["records"]
        if type(recs) is not list:
            return u.inv(tid, "bad_records")
        if not recs:
            return u.need(tid, ["records"])
        if len(recs) > 20:
            return u.inv(tid, "too_many_records")
        iv = {"oil": 5000, "tire": 10000, "brake": 20000}
        for name in ("oil", "tire", "brake"):
            k = name + "_interval"
            if k in d and d[k] is not None:
                x = u.int_in(d[k], 100, 100000)
                if x is None:
                    return u.inv(tid, "bad_interval")
                iv[name] = x
        parsed = []
        for rec in recs:
            if type(rec) is not dict:
                return u.inv(tid, "bad_record")
            for needed in ("date", "odo", "cost", "svc"):
                if needed not in rec:
                    return u.inv(tid, "bad_record")
            a = u.parse_date(rec["date"])
            b = u.int_in(rec["odo"], 0, 2000000)
            c = u.int_in(rec["cost"], 0, 100000000)
            s = rec["svc"]
            if a is None or b is None or c is None:
                return u.inv(tid, "bad_record")
            if type(s) is not str or s not in ("oil", "tire", "brake"):
                return u.inv(tid, "bad_service")
            parsed.append((a, b, c, s))
        parsed.sort(key=lambda x: (x[0], x[1]))
        for j in range(1, len(parsed)):
            if parsed[j - 1][0] == parsed[j][0]:
                return u.inv(tid, "duplicate_date")
        for j in range(1, len(parsed)):
            if parsed[j][1] <= parsed[j - 1][1]:
                return u.inv(tid, "odometer_not_monotonic")
        sum_cost = sum(x[2] for x in parsed)
        oil_last = None
        tire_last = None
        brake_last = None
        out_log = []
        for a, b, c, s in parsed:
            out_log.append({"date": a.isoformat(), "odo": b, "cost": c, "svc": s})
            if s == "oil":
                oil_last = b
            elif s == "tire":
                tire_last = b
            else:
                brake_last = b
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": len(parsed),
            "first_date": parsed[0][0].isoformat(),
            "last_date": parsed[-1][0].isoformat(),
            "latest_odometer": parsed[-1][1],
            "total_cost_cents": sum_cost,
            "avg_cost_cents": u.div_he(sum_cost, len(parsed)),
            "oil_due": None if oil_last is None else oil_last + iv["oil"],
            "tire_due": None if tire_last is None else tire_last + iv["tire"],
            "brake_due": None if brake_last is None else brake_last + iv["brake"],
            "log": out_log,
        }

    CHECK_FNS = {"vehicle-service-log": fn_check_vehicle_service_log}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Weekly kids chore completion CSV + point rates to spend/save/give split": "ops-home-child-chore-allowance",
  "Dorm room rules + roommate item claims CSV to zero-dup move-in buy list": "ops-home-college-dorm-checklist",
  "Daily commute miles, off-peak $/kWh, EV mi/kWh & gas $/gal to cost diff": "ops-home-commute-ev-vs-gas-cost",
  "Grocery basket CSV + BOGO/percent coupons + tax rate to checkout total": "ops-home-coupon-unit-stack-calc",
  "Household Equifax/Experian/TransUnion/Innovis log (no PINs) to status QA": "ops-home-credit-freeze-status-log",
  "Critical circuit watts + battery kWh usable capacity to runtime hours": "ops-home-solar-battery-backup-hr",
  "Bread dough ingredient grams (flour/water/levain/salt) to baker's %": "ops-home-sourdough-baker-pct",
  "Shared household utility/rent CSV + split ratios to penny settle-up": "ops-home-split-household-bills",
  "Attic/garage storage tote contents CSV to bin-ID label & item index": "ops-home-storage-bin-qr-index",
  "Bank/card recurring charge CSV to annualized spend & duplicate-tier list": "ops-home-subscription-annual-audit",
  "Confirmed RSVP guests + table caps + pair constraints to valid seat map": "ops-home-wedding-guest-seating",
  "Lawn sqft, bag N-P-K % & target lb-N/1000sqft to exact lbs & bags math": "ops-home-yard-fertilizer-spreader",
  "Trip days, weather & activities to quantity-verified packing checklist": "pack-list-weather-days",
  "Home freezer/pantry CSV to eat-first expiry queue & meal-match list": "pantry-freezer-inventory",
  "Family ID/passport/license dates to 6-month travel-rule renewal .ics": "passport-doc-expiry",
  "Car repair receipts + odometer readings to service-due schedule JSON": "vehicle-service-log"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
