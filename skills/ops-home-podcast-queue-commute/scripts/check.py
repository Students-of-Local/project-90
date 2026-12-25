#!/usr/bin/env python3
"""Clean-room independent verifier for ops-home-podcast-queue-commute."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "ops-home-podcast-queue-commute": "ops-home-podcast-queue-commute",
  "ops-home-pool-chemistry-dose": "ops-home-pool-chemistry-dose",
  "ops-home-rain-barrel-drip-timer": "ops-home-rain-barrel-drip-timer",
  "ops-home-recipe-servings-scale": "ops-home-recipe-servings-scale",
  "ops-home-rv-weight-payload-check": "ops-home-rv-weight-payload-check",
  "ops-home-school-calendar-merge": "ops-home-school-calendar-merge",
  "ops-home-soil-compost-cn-ratio": "ops-home-soil-compost-cn-ratio",
  "ops-home-water-softener-salt-log": "ops-home-water-softener-salt-log",
  "pet-vet-vaccine-ics": "pet-vet-vaccine-ics",
  "recurring-chores-ics": "recurring-chores-ics",
  "state-income-tax-prep": "state-income-tax-prep",
  "student-loan-plan-compare": "student-loan-plan-compare",
  "subscription-audit": "subscription-audit",
  "tax-form-intake-validate": "tax-form-intake-validate",
  "todo-prioritize": "todo-prioritize",
  "travel-itinerary-json": "travel-itinerary-json",
  "trial-expiry-cancel-ics": "trial-expiry-cancel-ics",
  "us-1040-tax-worksheet": "us-1040-tax-worksheet",
  "us-tax-authority-rule-refresh": "us-tax-authority-rule-refresh",
  "warranty-register": "warranty-register"
}
REQ_FIELDS = {
  "ops-home-podcast-queue-commute": [
    "comm_min",
    "ep_min",
    "spd_pct"
  ],
  "ops-home-pool-chemistry-dose": [
    "gallons",
    "cur_ppm",
    "tgt_ppm"
  ],
  "ops-home-rain-barrel-drip-timer": [
    "emit_gph",
    "area_sf",
    "tgt_gal"
  ],
  "ops-home-recipe-servings-scale": [
    "base_srv",
    "tgt_srv",
    "base_g"
  ],
  "ops-home-rv-weight-payload-check": [
    "pay_cap",
    "tongue_lb",
    "gear_lb"
  ],
  "ops-home-school-calendar-merge": [
    "events"
  ],
  "ops-home-soil-compost-cn-ratio": [
    "brown_lb",
    "green_lb",
    "tgt_ratio"
  ],
  "ops-home-water-softener-salt-log": [
    "grain_cap",
    "hard_gpg",
    "day_gal"
  ],
  "pet-vet-vaccine-ics": [
    "pet_name",
    "as_of_date",
    "records"
  ],
  "recurring-chores-ics": [
    "start_date",
    "weeks",
    "assignees",
    "chores"
  ],
  "state-income-tax-prep": [
    "taxable_usd",
    "rate_bps",
    "withheld_usd"
  ],
  "student-loan-plan-compare": [
    "bal_usd",
    "apr_bps",
    "agi_usd"
  ],
  "subscription-audit": [
    "subs_n",
    "mo_cents",
    "unused_n"
  ],
  "tax-form-intake-validate": [
    "wages_usd",
    "fed_wh",
    "forms_n"
  ],
  "todo-prioritize": [
    "tasks_n",
    "urg_imp",
    "delegate_n"
  ],
  "travel-itinerary-json": [
    "legs_n",
    "nights_n",
    "gaps_n"
  ],
  "trial-expiry-cancel-ics": [
    "as_of_date",
    "trials"
  ],
  "us-1040-tax-worksheet": [
    "gross_usd",
    "ded_usd",
    "cred_usd"
  ],
  "us-tax-authority-rule-refresh": [
    "rules_n",
    "updated_n",
    "stale_n"
  ],
  "warranty-register": [
    "term_mo",
    "used_mo",
    "item_usd"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-home-podcast-queue-commute": [
    "comm_min",
    "ep_min",
    "spd_pct"
  ],
  "ops-home-pool-chemistry-dose": [
    "cur_ppm",
    "gallons",
    "tgt_ppm"
  ],
  "ops-home-rain-barrel-drip-timer": [
    "area_sf",
    "emit_gph",
    "tgt_gal"
  ],
  "ops-home-recipe-servings-scale": [
    "base_g",
    "base_srv",
    "tgt_srv"
  ],
  "ops-home-rv-weight-payload-check": [
    "gear_lb",
    "pay_cap",
    "tongue_lb"
  ],
  "ops-home-school-calendar-merge": [
    "events"
  ],
  "ops-home-soil-compost-cn-ratio": [
    "brown_lb",
    "green_lb",
    "tgt_ratio"
  ],
  "ops-home-water-softener-salt-log": [
    "day_gal",
    "grain_cap",
    "hard_gpg"
  ],
  "pet-vet-vaccine-ics": [
    "as_of_date",
    "pet_name",
    "records"
  ],
  "recurring-chores-ics": [
    "assignees",
    "chores",
    "start_date",
    "weeks"
  ],
  "state-income-tax-prep": [
    "rate_bps",
    "taxable_usd",
    "withheld_usd"
  ],
  "student-loan-plan-compare": [
    "agi_usd",
    "apr_bps",
    "bal_usd"
  ],
  "subscription-audit": [
    "mo_cents",
    "subs_n",
    "unused_n"
  ],
  "tax-form-intake-validate": [
    "fed_wh",
    "forms_n",
    "wages_usd"
  ],
  "todo-prioritize": [
    "delegate_n",
    "tasks_n",
    "urg_imp"
  ],
  "travel-itinerary-json": [
    "gaps_n",
    "legs_n",
    "nights_n"
  ],
  "trial-expiry-cancel-ics": [
    "as_of_date",
    "trials"
  ],
  "us-1040-tax-worksheet": [
    "cred_usd",
    "ded_usd",
    "gross_usd"
  ],
  "us-tax-authority-rule-refresh": [
    "rules_n",
    "stale_n",
    "updated_n"
  ],
  "warranty-register": [
    "item_usd",
    "term_mo",
    "used_mo"
  ]
}.items()}
CSV_MODES = {}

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
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        "pod_cm": "ops-home-podcast-queue-commute",
        "pol_ch": "ops-home-pool-chemistry-dose",
        "drp_tm": "ops-home-rain-barrel-drip-timer",
        "rcp_sc": "ops-home-recipe-servings-scale",
        "rv_wt": "ops-home-rv-weight-payload-check",
    }

    def fn_check_pc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["comm_min"], 5, 600)
        e = u.int_in(d["ep_min"], 1, 1000)
        s = u.int_in(d["spd_pct"], 50, 300)
        if any(x is None for x in (c, e, s)):
            return u.inv(tid, "bad_input")
        dur = rhe(e * 100, s)
        return {
            "task_id": tid,
            "status": "valid",
            "play_min": dur,
            "slack_min": c - dur,
            "fits_trip": not (dur > c),
        }

    def fn_check_pl(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gallons"], 500, 100000)
        c = u.int_in(d["cur_ppm"], 0, 50)
        t = u.int_in(d["tgt_ppm"], 0, 50)
        if any(x is None for x in (g, c, t)):
            return u.inv(tid, "bad_input")
        gap = max(0, t - c)
        wt = rhe(g * gap * 38, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "need_ppm": gap,
            "dose_g": wt,
            "needs_dose": gap != 0,
        }

    def fn_check_dt(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["emit_gph"], 1, 500)
        a = u.int_in(d["area_sf"], 4, 10000)
        t = u.int_in(d["tgt_gal"], 1, 5000)
        if any(x is None for x in (e, a, t)):
            return u.inv(tid, "bad_input")
        mins = rhe(t * 60, e)
        return {
            "task_id": tid,
            "status": "valid",
            "run_min": mins,
            "long_run": mins >= 121,
        }

    def fn_check_rs(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_srv"], 1, 100)
        t = u.int_in(d["tgt_srv"], 1, 500)
        g = u.int_in(d["base_g"], 1, 50000)
        if any(x is None for x in (b, t, g)):
            return u.inv(tid, "bad_input")
        wt = rhe(g * t, b)
        return {
            "task_id": tid,
            "status": "valid",
            "scaled_g": wt,
            "scaled_up": b < t,
        }

    def fn_check_rv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["pay_cap"], 500, 10000)
        t = u.int_in(d["tongue_lb"], 0, 4000)
        g = u.int_in(d["gear_lb"], 0, 8000)
        if any(x is None for x in (c, t, g)):
            return u.inv(tid, "bad_input")
        tot = t + g
        return {
            "task_id": tid,
            "status": "valid",
            "used_lb": tot,
            "rem_lb": c - tot,
            "safe_load": not (tot > c),
        }

    CHECK_FNS = {
        "ops-home-podcast-queue-commute": fn_check_pc,
        "ops-home-pool-chemistry-dose": fn_check_pl,
        "ops-home-rain-barrel-drip-timer": fn_check_dt,
        "ops-home-recipe-servings-scale": fn_check_rs,
        "ops-home-rv-weight-payload-check": fn_check_rv,
    }
    return CHECK_FNS


def _init_b1():
    from datetime import timedelta

    ROUTES = {
        "sch_cl": "ops-home-school-calendar-merge",
        "cmp_cn": "ops-home-soil-compost-cn-ratio",
        "slt_lg": "ops-home-water-softener-salt-log",
        "pet_vx": "pet-vet-vaccine-ics",
        "chr_rt": "recurring-chores-ics",
    }

    def fn_check_sc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["events"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.strip().split(";") if x.strip()]
        if len(items) < 1 or len(items) > 30:
            return u.inv(tid, "bad_input")
        date_map = {}
        dedup = {}
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 3 or not cols[0] or not cols[2]:
                return u.inv(tid, "bad_input")
            dt = u.parse_date(cols[1])
            if dt is None:
                return u.inv(tid, "bad_input")
            iso = dt.isoformat()
            if iso not in date_map:
                date_map[iso] = set()
            date_map[iso].add(cols[0])
            dedup[(iso, cols[2])] = True
        clashes = sorted(k for k, v in date_map.items() if len(v) > 1)
        ordered = sorted(dedup.keys())
        out_lns = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//SCHOOL-MERGE//EN"]
        for idx, (iso, ttl) in enumerate(ordered, 1):
            out_lns.extend([
                "BEGIN:VEVENT",
                "UID:sch-" + str(idx),
                "DTSTART;VALUE=DATE:" + iso.replace("-", ""),
                "SUMMARY:" + ttl,
                "END:VEVENT",
            ])
        out_lns.append("END:VCALENDAR")
        out = {
            "task_id": tid,
            "status": "valid",
            "input_n": len(items),
            "merged_n": len(ordered),
            "conflict_n": len(clashes),
            "conflict_dates": clashes,
            "conflict_free": len(clashes) == 0,
            "ics_text": "\n".join(out_lns),
        }
        return out

    def fn_check_cm(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["brown_lb"], 1, 5000)
        g = u.int_in(d["green_lb"], 1, 5000)
        t = u.int_in(d["tgt_ratio"], 20, 45)
        if any(x is None for x in (b, g, t)):
            return u.inv(tid, "bad_input")
        rat = rhe(60 * b + 20 * g, b + g)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_ratio": rat,
            "balanced": not (abs(rat - t) > 5),
        }

    def fn_check_sl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["grain_cap"], 10000, 120000)
        h = u.int_in(d["hard_gpg"], 1, 100)
        g = u.int_in(d["day_gal"], 20, 2000)
        if any(x is None for x in (c, h, g)):
            return u.inv(tid, "bad_input")
        use = h * g
        days, _ = divmod(c, use)
        return {
            "task_id": tid,
            "status": "valid",
            "day_grains": use,
            "regen_days": days,
            "short_cycle": not (days >= 7),
        }

    def fn_check_pv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        pn = u.str_id(d["pet_name"], 32)
        ref = u.parse_date(d["as_of_date"])
        txt = d["records"]
        if pn is None or ref is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.strip().split(";") if x.strip()]
        if len(recs) < 1 or len(recs) > 20:
            return u.inv(tid, "bad_input")
        ov = 0
        s30 = 0
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//PET-VET//EN"]
        for idx, rec in enumerate(recs, 1):
            cols = [c.strip() for c in rec.split("|")]
            if len(cols) != 3 or not cols[0] or not u.digits(cols[2]):
                return u.inv(tid, "bad_input")
            ld = u.parse_date(cols[1])
            days = int(cols[2])
            if ld is None or days < 7 or days > 1095:
                return u.inv(tid, "bad_input")
            nxt = ld + timedelta(days=days)
            rem = (nxt - ref).days
            if rem < 0:
                ov += 1
            elif rem <= 30:
                s30 += 1
            lines.extend([
                "BEGIN:VEVENT",
                "UID:pet-" + str(idx),
                "DTSTART;VALUE=DATE:" + nxt.isoformat().replace("-", ""),
                "SUMMARY:" + pn + " " + cols[0] + " Due",
                "END:VEVENT",
            ])
        lines.append("END:VCALENDAR")
        out = {
            "task_id": tid,
            "status": "valid",
            "shots_n": len(recs),
            "overdue_n": ov,
            "due_30d": s30,
            "all_current": ov == 0,
            "ics_text": "\n".join(lines),
        }
        return out

    def fn_check_cr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        start = u.parse_date(d["start_date"])
        w = u.int_in(d["weeks"], 1, 12)
        ar = d["assignees"]
        cr = d["chores"]
        if start is None or w is None or type(ar) is not str or type(cr) is not str:
            return u.inv(tid, "bad_input")
        for s in (ar, cr):
            for ch in s:
                if ord(ch) < 32 or ord(ch) >= 127:
                    return u.inv(tid, "bad_input")
        ppl = [p.strip() for p in ar.split("|") if p.strip()]
        chs = [c.strip() for c in cr.split("|") if c.strip()]
        if len(ppl) < 1 or len(ppl) > 12 or len(chs) < 1 or len(chs) > 12 or len(set(ppl)) != len(ppl):
            return u.inv(tid, "bad_input")
        cnts = [0] * len(ppl)
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//CHORES//EN"]
        seq = 0
        for wk in range(w):
            ymd = (start + timedelta(days=7 * wk)).isoformat().replace("-", "")
            for idx, chore in enumerate(chs):
                seq += 1
                pi = (wk + idx) % len(ppl)
                cnts[pi] += 1
                lines.extend([
                    "BEGIN:VEVENT",
                    "UID:chr-" + str(seq),
                    "DTSTART;VALUE=DATE:" + ymd,
                    "SUMMARY:" + chore + " - " + ppl[pi],
                    "END:VEVENT",
                ])
        lines.append("END:VCALENDAR")
        lo, hi = min(cnts), max(cnts)
        out = {
            "task_id": tid,
            "status": "valid",
            "events_n": seq,
            "min_load": lo,
            "max_load": hi,
            "balanced": (hi - lo) <= 1,
            "ics_text": "\n".join(lines),
        }
        return out

    CHECK_FNS = {
        "ops-home-school-calendar-merge": fn_check_sc,
        "ops-home-soil-compost-cn-ratio": fn_check_cm,
        "ops-home-water-softener-salt-log": fn_check_sl,
        "pet-vet-vaccine-ics": fn_check_pv,
        "recurring-chores-ics": fn_check_cr,
    }
    return CHECK_FNS


def _init_b2():
    from datetime import timedelta

    ROUTES = {
        "tdo_pr": "todo-prioritize",
        "trv_it": "travel-itinerary-json",
        "trl_ex": "trial-expiry-cancel-ics",
        "war_rg": "warranty-register",
        "st_tx": "state-income-tax-prep",
    }

    def fn_check_tp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tasks_n"], 1, 500)
        p = u.int_in(d["urg_imp"], 0, 500)
        g = u.int_in(d["delegate_n"], 0, 500)
        if any(x is None for x in (t, p, g)) or (p + g) > t:
            return u.inv(tid, "bad_input")
        bps = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "do_now_bps": bps,
            "overloaded": p >= 6,
        }

    def fn_check_ti(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["legs_n"], 1, 50)
        n = u.int_in(d["nights_n"], 0, 120)
        g = u.int_in(d["gaps_n"], 0, 50)
        if any(x is None for x in (l, n, g)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_segs": l + n,
            "itinerary_ok": not (g > 0),
        }

    def fn_check_te(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        ref = u.parse_date(d["as_of_date"])
        txt = d["trials"]
        if ref is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.strip().split(";") if x.strip()]
        if len(items) < 1 or len(items) > 20:
            return u.inv(tid, "bad_input")
        tot_yr = 0
        urg = 0
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//TRIAL-CANCEL//EN"]
        for idx, it in enumerate(items, 1):
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 4 or not cols[0] or not u.digits(cols[2]) or not u.digits(cols[3]):
                return u.inv(tid, "bad_input")
            sd = u.parse_date(cols[1])
            dur, price = int(cols[2]), int(cols[3])
            if sd is None or dur < 3 or dur > 180 or price < 1 or price > 5000:
                return u.inv(tid, "bad_input")
            end_d = sd + timedelta(days=dur)
            alert_d = end_d - timedelta(days=2)
            tot_yr += 12 * price
            if alert_d <= ref <= end_d:
                urg += 1
            lines.extend([
                "BEGIN:VEVENT",
                "UID:trl-" + str(idx),
                "DTSTART;VALUE=DATE:" + alert_d.isoformat().replace("-", ""),
                "SUMMARY:Cancel " + cols[0] + " Trial",
                "END:VEVENT",
            ])
        lines.append("END:VCALENDAR")
        out = {
            "task_id": tid,
            "status": "valid",
            "trials_n": len(items),
            "annual_usd": tot_yr,
            "urgent_n": urg,
            "cancel_now": urg > 0,
            "ics_text": "\n".join(lines),
        }
        return out

    def fn_check_wr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["term_mo"], 1, 240)
        m = u.int_in(d["used_mo"], 0, 240)
        v = u.int_in(d["item_usd"], 10, 500000)
        if any(x is None for x in (t, m, v)) or m > t:
            return u.inv(tid, "bad_input")
        left = t - m
        bps = rhe(left * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_mo": left,
            "rem_bps": bps,
            "active": left != 0,
        }

    def fn_check_sx(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["taxable_usd"], 0, 5000000)
        r = u.int_in(d["rate_bps"], 0, 1500)
        w = u.int_in(d["withheld_usd"], 0, 2000000)
        if any(v is None for v in (x, r, w)):
            return u.inv(tid, "bad_input")
        due = rhe(x * r, 10000)
        bal = due - w
        return {
            "task_id": tid,
            "status": "valid",
            "tax_due": due,
            "net_owed": bal,
            "refund_due": w > due,
        }

    CHECK_FNS = {
        "todo-prioritize": fn_check_tp,
        "travel-itinerary-json": fn_check_ti,
        "trial-expiry-cancel-ics": fn_check_te,
        "warranty-register": fn_check_wr,
        "state-income-tax-prep": fn_check_sx,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "ln_cmp": "student-loan-plan-compare",
        "sub_ad": "subscription-audit",
        "tx_in": "tax-form-intake-validate",
        "f1040": "us-1040-tax-worksheet",
        "tx_rl": "us-tax-authority-rule-refresh",
    }

    def fn_check_lc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bal_usd"], 100, 1000000)
        r = u.int_in(d["apr_bps"], 0, 2000)
        a = u.int_in(d["agi_usd"], 0, 2000000)
        if any(x is None for x in (b, r, a)):
            return u.inv(tid, "bad_input")
        intr = rhe(b * r, 10000)
        cap = rhe(max(0, a - 22500) * 1000, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "yr_int": intr,
            "idr_cap": cap,
            "idr_lower": intr > cap,
        }

    def fn_check_sa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["subs_n"], 1, 200)
        m = u.int_in(d["mo_cents"], 100, 5000000)
        n = u.int_in(d["unused_n"], 0, 200)
        if any(x is None for x in (s, m, n)) or n > s:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "yr_cents": 12 * m,
            "active_n": s - n,
            "has_waste": n != 0,
        }

    def fn_check_tx(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wages_usd"], 1, 10000000)
        f = u.int_in(d["fed_wh"], 0, 5000000)
        n = u.int_in(d["forms_n"], 1, 100)
        if any(x is None for x in (w, f, n)) or f > w:
            return u.inv(tid, "bad_input")
        bps = rhe(f * 10000, w)
        return {
            "task_id": tid,
            "status": "valid",
            "wh_bps": bps,
            "intake_ok": not (bps > 4500),
        }

    def fn_check_f4(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gross_usd"], 0, 10000000)
        x = u.int_in(d["ded_usd"], 0, 5000000)
        c = u.int_in(d["cred_usd"], 0, 1000000)
        if any(v is None for v in (g, x, c)):
            return u.inv(tid, "bad_input")
        tx = max(0, g - x)
        raw = rhe(tx * 2200, 10000)
        net = max(0, raw - c)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_usd": tx,
            "net_tax": net,
            "zero_tax": not (net > 0),
        }

    def fn_check_tr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rules_n"], 1, 5000)
        p = u.int_in(d["updated_n"], 0, 5000)
        s = u.int_in(d["stale_n"], 0, 5000)
        if any(x is None for x in (r, p, s)) or p > r or s > r:
            return u.inv(tid, "bad_input")
        ok_n = r - s
        bps = rhe(ok_n * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "fresh_n": ok_n,
            "fresh_bps": bps,
            "rules_current": not (s > 0),
        }

    CHECK_FNS = {
        "student-loan-plan-compare": fn_check_lc,
        "subscription-audit": fn_check_sa,
        "tax-form-intake-validate": fn_check_tx,
        "us-1040-tax-worksheet": fn_check_f4,
        "us-tax-authority-rule-refresh": fn_check_tr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Commute minutes + playback speed + episode queue to exact-fit playlist": "ops-home-podcast-queue-commute",
  "Pool gallons + FC/pH/TA/CYA water test JSON to exact chemical gram doses": "ops-home-pool-chemistry-dose",
  "Garden bed GPH emitters + target weekly inches to timer runtime table": "ops-home-rain-barrel-drip-timer",
  "Structured recipe JSON + target servings to scaled metric grams & mL": "ops-home-recipe-servings-scale",
  "Tow vehicle payload/GVWR/GCWR + trailer tongue & gear lbs to safety QA": "ops-home-rv-weight-payload-check",
  "Multiple school district schedules & family dates to conflict-free .ics": "ops-home-school-calendar-merge",
  "Yard/kitchen compost input lbs + C:N table to target 30:1 mix ratio": "ops-home-soil-compost-cn-ratio",
  "Water hardness GPG, daily gallons & resin capacity to salt-refill date": "ops-home-water-softener-salt-log",
  "Vet clinic invoice/records text to pet vaccine & heartworm .ics pack": "pet-vet-vaccine-ics",
  "Household chore rules & assignees to balanced rotating .ics schedule": "recurring-chores-ics",
  "State tax inputs (e.g. PA-40 classes) to verified state return JSON": "state-income-tax-prep",
  "Federal student loan list + AGI to Standard vs IDR 10/20-yr cost table": "student-loan-plan-compare",
  "Transaction list to recurring subscription summary": "subscription-audit",
  "Raw W-2/1099/1098-T text to sanity-checked tax intake JSON": "tax-form-intake-validate",
  "Brain-dump tasks to Eisenhower priority JSON": "todo-prioritize",
  "Flight & hotel confirmations to unified itinerary": "travel-itinerary-json",
  "Free-trial signup emails to 48-hour-prior cancel-reminder .ics pack": "trial-expiry-cancel-ics",
  "W-2/1099/1098-T facts to verified US Form 1040 & schedules JSON": "us-1040-tax-worksheet",
  "Official tax codes, corrections and instructions to a dated rule set for each authority": "us-tax-authority-rule-refresh",
  "Purchase receipt + terms to warranty record": "warranty-register"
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
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
