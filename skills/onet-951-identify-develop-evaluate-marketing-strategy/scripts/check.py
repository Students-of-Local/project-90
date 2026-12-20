#!/usr/bin/env python3
"""Clean-room independent verifier for onet-951-identify-develop-evaluate-marketing-strategy."""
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
  "gpx-race-aid-cutoffs": "gpx-race-aid-cutoffs",
  "onet-951-identify-develop-evaluate-marketing-strategy": "onet-951-identify-develop-evaluate-marketing-strategy",
  "onet-952-evaluate-financial-aspects-product-development": "onet-952-evaluate-financial-aspects-product-development",
  "ops-fit-archery-round-score-qa": "ops-fit-archery-round-score-qa",
  "ops-fit-bike-fit-stack-reach": "ops-fit-bike-fit-stack-reach",
  "ops-fit-carbo-load-3day-plan": "ops-fit-carbo-load-3day-plan",
  "ops-fit-hike-naismith-time-est": "ops-fit-hike-naismith-time-est",
  "ops-fit-intramural-field-slot": "ops-fit-intramural-field-slot",
  "ops-fit-karvonen-hr-zones-calc": "ops-fit-karvonen-hr-zones-calc",
  "ops-fit-marathon-taper-volume": "ops-fit-marathon-taper-volume",
  "ops-fit-pickleball-ladder-pairs": "ops-fit-pickleball-ladder-pairs",
  "ops-fit-rowing-2k-500m-split": "ops-fit-rowing-2k-500m-split",
  "ops-fit-sinclair-olympic-total": "ops-fit-sinclair-olympic-total",
  "ops-fit-ski-din-binding-table": "ops-fit-ski-din-binding-table",
  "ops-fit-sweat-rate-sodium-loss": "ops-fit-sweat-rate-sodium-loss",
  "ops-fit-swim-css-pace-zones": "ops-fit-swim-css-pace-zones",
  "std-vlan-8021q-range-expand": "std-vlan-8021q-range-expand",
  "std-vtt-srt-subtitles-sync": "std-vtt-srt-subtitles-sync",
  "std-w3c-clf-access-log-parse": "std-w3c-clf-access-log-parse",
  "std-web-manifest-w3c-lint": "std-web-manifest-w3c-lint"
}
REQ_FIELDS = {
  "gpx-race-aid-cutoffs": [
    "miles_x10",
    "cutoff_min"
  ],
  "onet-951-identify-develop-evaluate-marketing-strategy": [
    "spend_usd",
    "leads_n",
    "conv_n"
  ],
  "onet-952-evaluate-financial-aspects-product-development": [
    "dev_usd",
    "unit_margin",
    "est_units"
  ],
  "ops-fit-archery-round-score-qa": [
    "end1_pts",
    "end2_pts",
    "x_cnt"
  ],
  "ops-fit-bike-fit-stack-reach": [
    "frame_stk",
    "frame_rch",
    "spacer_mm",
    "stem_mm"
  ],
  "ops-fit-carbo-load-3day-plan": [
    "mass_kg",
    "g_per_kg",
    "meals_day"
  ],
  "ops-fit-hike-naismith-time-est": [
    "dist_km_x10",
    "gain_m"
  ],
  "ops-fit-intramural-field-slot": [
    "teams_n",
    "fields_n",
    "slots_day"
  ],
  "ops-fit-karvonen-hr-zones-calc": [
    "rest_hr",
    "max_hr",
    "pct_hrr"
  ],
  "ops-fit-marathon-taper-volume": [
    "peak_mi",
    "wk1_pct",
    "wk2_pct",
    "wk3_pct"
  ],
  "ops-fit-pickleball-ladder-pairs": [
    "players_n",
    "courts_n"
  ],
  "ops-fit-rowing-2k-500m-split": [
    "sec_2k",
    "kcal_hr"
  ],
  "ops-fit-sinclair-olympic-total": [
    "snatch_kg",
    "cj_kg",
    "coeff_x1000"
  ],
  "ops-fit-ski-din-binding-table": [
    "wt_kg",
    "boot_mm",
    "skier_type"
  ],
  "ops-fit-sweat-rate-sodium-loss": [
    "loss_ml",
    "intake_ml",
    "dur_min"
  ],
  "ops-fit-swim-css-pace-zones": [
    "trial_spec"
  ],
  "std-vlan-8021q-range-expand": [
    "vid_lo",
    "vid_hi"
  ],
  "std-vtt-srt-subtitles-sync": [
    "sub_txt",
    "shift_ms"
  ],
  "std-w3c-clf-access-log-parse": [
    "log_lines"
  ],
  "std-web-manifest-w3c-lint": [
    "manifest_kv"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gpx-race-aid-cutoffs": [
    "cutoff_min",
    "miles_x10"
  ],
  "onet-951-identify-develop-evaluate-marketing-strategy": [
    "conv_n",
    "leads_n",
    "spend_usd"
  ],
  "onet-952-evaluate-financial-aspects-product-development": [
    "dev_usd",
    "est_units",
    "unit_margin"
  ],
  "ops-fit-archery-round-score-qa": [
    "end1_pts",
    "end2_pts",
    "x_cnt"
  ],
  "ops-fit-bike-fit-stack-reach": [
    "frame_rch",
    "frame_stk",
    "spacer_mm",
    "stem_mm"
  ],
  "ops-fit-carbo-load-3day-plan": [
    "g_per_kg",
    "mass_kg",
    "meals_day"
  ],
  "ops-fit-hike-naismith-time-est": [
    "dist_km_x10",
    "gain_m"
  ],
  "ops-fit-intramural-field-slot": [
    "fields_n",
    "slots_day",
    "teams_n"
  ],
  "ops-fit-karvonen-hr-zones-calc": [
    "max_hr",
    "pct_hrr",
    "rest_hr"
  ],
  "ops-fit-marathon-taper-volume": [
    "peak_mi",
    "wk1_pct",
    "wk2_pct",
    "wk3_pct"
  ],
  "ops-fit-pickleball-ladder-pairs": [
    "courts_n",
    "players_n"
  ],
  "ops-fit-rowing-2k-500m-split": [
    "kcal_hr",
    "sec_2k"
  ],
  "ops-fit-sinclair-olympic-total": [
    "cj_kg",
    "coeff_x1000",
    "snatch_kg"
  ],
  "ops-fit-ski-din-binding-table": [
    "boot_mm",
    "skier_type",
    "wt_kg"
  ],
  "ops-fit-sweat-rate-sodium-loss": [
    "dur_min",
    "intake_ml",
    "loss_ml"
  ],
  "ops-fit-swim-css-pace-zones": [
    "trial_spec"
  ],
  "std-vlan-8021q-range-expand": [
    "vid_hi",
    "vid_lo"
  ],
  "std-vtt-srt-subtitles-sync": [
    "shift_ms",
    "sub_txt"
  ],
  "std-w3c-clf-access-log-parse": [
    "log_lines"
  ],
  "std-web-manifest-w3c-lint": [
    "manifest_kv"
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
        "mkt_st": "onet-951-identify-develop-evaluate-marketing-strategy",
        "prd_fn": "onet-952-evaluate-financial-aspects-product-development",
        "gpx_co": "gpx-race-aid-cutoffs",
        "arc_sc": "ops-fit-archery-round-score-qa",
        "bik_ft": "ops-fit-bike-fit-stack-reach",
    }

    def fn_check_mk(tid, d, u):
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
        s = u.int_in(d["spend_usd"], 100, 100000000)
        l = u.int_in(d["leads_n"], 1, 10000000)
        c = u.int_in(d["conv_n"], 0, 10000000)
        if any(x is None for x in (s, l, c)) or c > l:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "cpl_c": rhe(s * 100, l),
            "conv_bps": rhe(c * 10000, l),
        }

    def fn_check_pf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dv = u.int_in(d["dev_usd"], 100, 100000000)
        m = u.int_in(d["unit_margin"], 1, 1000000)
        e = u.int_in(d["est_units"], 1, 10000000)
        if any(x is None for x in (dv, m, e)):
            return u.inv(tid, "bad_input")
        q, rem = divmod(dv, m)
        nt = m * e - dv
        return {
            "task_id": tid,
            "status": "valid",
            "breakeven_units": q + (1 if rem else 0),
            "proj_net_usd": nt,
            "profitable": nt > 0,
        }

    def fn_check_gp(tid, d, u):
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
        m = u.int_in(d["miles_x10"], 10, 2000)
        c = u.int_in(d["cutoff_min"], 10, 10000)
        if m is None or c is None:
            return u.inv(tid, "bad_input")
        ps = rhe(c * 600, m)
        return {
            "task_id": tid,
            "status": "valid",
            "req_pace_sec": ps,
            "sub_15min_mi": ps <= 900,
        }

    def fn_check_ar(tid, d, u):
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
        a = u.int_in(d["end1_pts"], 0, 60)
        b = u.int_in(d["end2_pts"], 0, 60)
        x = u.int_in(d["x_cnt"], 0, 12)
        if any(v is None for v in (a, b, x)) or 10 * x > a + b:
            return u.inv(tid, "bad_input")
        sm = a + b
        return {
            "task_id": tid,
            "status": "valid",
            "running_total": sm,
            "avg_arrow_x10": rhe(sm * 10, 12),
        }

    def fn_check_bk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["frame_stk"], 400, 750)
        rc = u.int_in(d["frame_rch"], 300, 500)
        sp = u.int_in(d["spacer_mm"], 0, 60)
        sm = u.int_in(d["stem_mm"], 40, 150)
        if any(x is None for x in (st, rc, sp, sm)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "bar_y_mm": st + sp,
            "bar_x_mm": rc + sm,
            "spacer_safe": sp <= 40,
        }

    CHECK_FNS = {
        "onet-951-identify-develop-evaluate-marketing-strategy": fn_check_mk,
        "onet-952-evaluate-financial-aspects-product-development": fn_check_pf,
        "gpx-race-aid-cutoffs": fn_check_gp,
        "ops-fit-archery-round-score-qa": fn_check_ar,
        "ops-fit-bike-fit-stack-reach": fn_check_bk,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "crb_ld": "ops-fit-carbo-load-3day-plan",
        "hik_nm": "ops-fit-hike-naismith-time-est",
        "fld_sl": "ops-fit-intramural-field-slot",
        "krv_hr": "ops-fit-karvonen-hr-zones-calc",
        "mar_tp": "ops-fit-marathon-taper-volume",
    }

    def fn_check_cb(tid, d, u):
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
        m = u.int_in(d["mass_kg"], 35, 160)
        g = u.int_in(d["g_per_kg"], 5, 14)
        ml = u.int_in(d["meals_day"], 2, 8)
        if any(x is None for x in (m, g, ml)):
            return u.inv(tid, "bad_input")
        dg = m * g
        return {
            "task_id": tid,
            "status": "valid",
            "daily_carb_g": dg,
            "three_day_g": 3 * dg,
            "per_meal_g": rhe(dg, ml),
        }

    def fn_check_hk(tid, d, u):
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
        k = u.int_in(d["dist_km_x10"], 10, 1000)
        g = u.int_in(d["gain_m"], 0, 5000)
        if k is None or g is None:
            return u.inv(tid, "bad_input")
        fm = rhe(k * 12, 10)
        cm = rhe(g, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "flat_min": fm,
            "climb_min": cm,
            "total_min": fm + cm,
        }

    def fn_check_fl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["teams_n"], 2, 64)
        f = u.int_in(d["fields_n"], 1, 20)
        s = u.int_in(d["slots_day"], 1, 16)
        if any(x is None for x in (t, f, s)):
            return u.inv(tid, "bad_input")
        gm = t // 2
        cp = f * s
        return {
            "task_id": tid,
            "status": "valid",
            "games_per_round": gm,
            "daily_cap": cp,
            "fits_one_day": gm <= cp,
        }

    def fn_check_kr(tid, d, u):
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
        r = u.int_in(d["rest_hr"], 35, 100)
        m = u.int_in(d["max_hr"], 120, 220)
        p = u.int_in(d["pct_hrr"], 50, 100)
        if any(x is None for x in (r, m, p)) or r >= m:
            return u.inv(tid, "bad_input")
        res = m - r
        return {
            "task_id": tid,
            "status": "valid",
            "hrr_bpm": res,
            "target_bpm": r + rhe(res * p, 100),
        }

    def fn_check_mt(tid, d, u):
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
        p = u.int_in(d["peak_mi"], 20, 150)
        a = u.int_in(d["wk1_pct"], 50, 100)
        b = u.int_in(d["wk2_pct"], 30, 90)
        c = u.int_in(d["wk3_pct"], 15, 70)
        if any(x is None for x in (p, a, b, c)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "wk1_mi": rhe(p * a, 100),
            "wk2_mi": rhe(p * b, 100),
            "wk3_mi": rhe(p * c, 100),
            "monotone_down": (a > b) and (b > c),
        }

    CHECK_FNS = {
        "ops-fit-carbo-load-3day-plan": fn_check_cb,
        "ops-fit-hike-naismith-time-est": fn_check_hk,
        "ops-fit-intramural-field-slot": fn_check_fl,
        "ops-fit-karvonen-hr-zones-calc": fn_check_kr,
        "ops-fit-marathon-taper-volume": fn_check_mt,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pkb_ld": "ops-fit-pickleball-ladder-pairs",
        "row_2k": "ops-fit-rowing-2k-500m-split",
        "snc_ol": "ops-fit-sinclair-olympic-total",
        "ski_dn": "ops-fit-ski-din-binding-table",
        "swt_na": "ops-fit-sweat-rate-sodium-loss",
    }

    def fn_check_pb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["players_n"], 4, 128)
        c = u.int_in(d["courts_n"], 1, 32)
        if p is None or c is None:
            return u.inv(tid, "bad_input")
        ct = p // 4
        used = ct if ct <= c else c
        act = used * 4
        return {
            "task_id": tid,
            "status": "valid",
            "active_players": act,
            "byes_n": p - act,
            "full_courts": used,
        }

    def fn_check_rw(tid, d, u):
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
        s = u.int_in(d["sec_2k"], 300, 900)
        k = u.int_in(d["kcal_hr"], 300, 2000)
        if s is None or k is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "split_500_x10": rhe(s * 10, 4),
            "race_kcal": rhe(k * s, 3600),
            "sub_7min": s < 420,
        }

    def fn_check_sn(tid, d, u):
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
        s = u.int_in(d["snatch_kg"], 20, 250)
        c = u.int_in(d["cj_kg"], 25, 300)
        k = u.int_in(d["coeff_x1000"], 1000, 2500)
        if any(x is None for x in (s, c, k)):
            return u.inv(tid, "bad_input")
        sm = s + c
        return {
            "task_id": tid,
            "status": "valid",
            "olympic_total_kg": sm,
            "sinclair_x10": rhe(sm * k, 100),
        }

    def fn_check_sk(tid, d, u):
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
        w = u.int_in(d["wt_kg"], 20, 150)
        b = u.int_in(d["boot_mm"], 200, 380)
        t = u.int_in(d["skier_type"], 1, 3)
        if any(x is None for x in (w, b, t)):
            return u.inv(tid, "bad_input")
        dn = rhe(w * 8, 10) + 15 * (t - 1) - (5 if b >= 310 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "din_x10": dn,
            "high_din": dn >= 80,
        }

    def fn_check_sw(tid, d, u):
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
        l = u.int_in(d["loss_ml"], 100, 10000)
        i = u.int_in(d["intake_ml"], 0, 10000)
        m = u.int_in(d["dur_min"], 15, 600)
        if any(x is None for x in (l, i, m)):
            return u.inv(tid, "bad_input")
        rate = rhe((l + i) * 60, m)
        return {
            "task_id": tid,
            "status": "valid",
            "sweat_ml_hr": rate,
            "na_mg_hr": rhe(rate * 900, 1000),
            "heavy_sweater": rate >= 1200,
        }

    CHECK_FNS = {
        "ops-fit-pickleball-ladder-pairs": fn_check_pb,
        "ops-fit-rowing-2k-500m-split": fn_check_rw,
        "ops-fit-sinclair-olympic-total": fn_check_sn,
        "ops-fit-ski-din-binding-table": fn_check_sk,
        "ops-fit-sweat-rate-sodium-loss": fn_check_sw,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "swm_cs": "ops-fit-swim-css-pace-zones",
        "vln_ex": "std-vlan-8021q-range-expand",
        "vtt_sy": "std-vtt-srt-subtitles-sync",
        "clf_lg": "std-w3c-clf-access-log-parse",
        "web_mf": "std-web-manifest-w3c-lint",
    }

    def fn_check_cs(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["trial_spec"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        cfg = {}
        for item in txt.strip().split(","):
            ep = item.find("=")
            if ep <= 0 or ep == len(item) - 1:
                return u.inv(tid, "bad_input")
            k, v = item[:ep], item[ep + 1:]
            if k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        if len(cfg) != 3 or not {"pool", "t400", "t200"}.issubset(cfg) or cfg["pool"] not in {"25m", "50m", "25yd"}:
            return u.inv(tid, "bad_input")
        a = u.csv_int(cfg["t400"], 200, 1200)
        b = u.csv_int(cfg["t200"], 90, 600)
        if a is None or b is None or (a - b) < 80:
            return u.inv(tid, "bad_input")
        dt = a - b
        p = rhe(dt, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "pool": cfg["pool"],
            "css_100_sec": p,
            "css_1500_sec": 15 * p,
            "speed_cm_s": rhe(20000, dt),
            "zones_100_sec": [p + 12, p + 6, p, p - 3, p - 7],
        }

    def fn_check_vl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["vid_lo"], 1, 4094)
        b = u.int_in(d["vid_hi"], 1, 4094)
        if a is None or b is None or a > b:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "vlan_count": (b - a) + 1,
            "uses_extended": b > 1005,
        }

    def fn_check_vt(tid, d, u):
        def to_ms(s, sep):
            if len(s) != 12 or s[2] != ":" or s[5] != ":" or s[8] != sep:
                return None
            p = (s[0:2], s[3:5], s[6:8], s[9:12])
            if not all(u.digits(x) for x in p):
                return None
            hh, mm, ss, ms = int(p[0]), int(p[1]), int(p[2]), int(p[3])
            if mm > 59 or ss > 59:
                return None
            return ((hh * 60 + mm) * 60 + ss) * 1000 + ms

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        off = u.int_in(d["shift_ms"], -60000, 60000)
        txt = d["sub_txt"]
        if off is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        rows = [r.strip() for r in txt.strip().split("|")]
        if len(rows) < 3:
            return u.inv(tid, "bad_input")
        spans = []
        if rows[0] == "WEBVTT":
            sf, df, sep = "vtt", "srt", "."
            i = 1
            while i < len(rows):
                if i + 1 >= len(rows):
                    return u.inv(tid, "bad_input")
                parts = rows[i].split(" --> ")
                if len(parts) != 2 or not rows[i + 1]:
                    return u.inv(tid, "bad_input")
                s1, s2 = to_ms(parts[0].strip(), sep), to_ms(parts[1].strip(), sep)
                if s1 is None or s2 is None or s2 <= s1:
                    return u.inv(tid, "bad_input")
                spans.append((s1, s2))
                i += 2
        else:
            sf, df, sep = "srt", "vtt", ","
            if len(rows) % 3 != 0:
                return u.inv(tid, "bad_input")
            k = 0
            while k < len(rows):
                idx = u.csv_int(rows[k], 1, 100000)
                if idx != (k // 3) + 1:
                    return u.inv(tid, "bad_input")
                parts = rows[k + 1].split(" --> ")
                if len(parts) != 2 or not rows[k + 2]:
                    return u.inv(tid, "bad_input")
                s1, s2 = to_ms(parts[0].strip(), sep), to_ms(parts[1].strip(), sep)
                if s1 is None or s2 is None or s2 <= s1:
                    return u.inv(tid, "bad_input")
                spans.append((s1, s2))
                k += 3
        if len(spans) < 1 or len(spans) > 20:
            return u.inv(tid, "bad_input")
        clp = 0
        adj = []
        for a, b in spans:
            na = a + off
            nb = b + off
            if na < 0:
                clp += 1
                na = 0
            if nb <= na:
                nb = na + 1
            adj.append((na, nb))
        ov = 0
        for j in range(1, len(adj)):
            if adj[j][0] < adj[j - 1][1]:
                ov += 1
        return {
            "task_id": tid,
            "status": "valid",
            "src_fmt": sf,
            "dst_fmt": df,
            "cue_count": len(adj),
            "overlap_count": ov,
            "clamped_count": clp,
            "first_start_ms": adj[0][0],
            "last_end_ms": adj[-1][1],
            "sync_clean": (ov + clp) == 0,
        }

    def fn_check_cl(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        m_map = {"Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04", "May": "05", "Jun": "06", "Jul": "07", "Aug": "08", "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"}
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["log_lines"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        recs = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(recs) < 1 or len(recs) > 20:
            return u.inv(tid, "bad_input")
        c4 = c5 = bsum = 0
        ts0 = ""
        for row in recs:
            i1 = row.find("[")
            i2 = row.find("]", i1 + 1)
            a1 = row.find("'", i2 + 1)
            a2 = row.find("'", a1 + 1)
            if i1 < 0 or i2 < 0 or a1 < 0 or a2 < 0:
                return u.inv(tid, "bad_input")
            pre = row[:i1].strip().split()
            if len(pre) != 3:
                return u.inv(tid, "bad_input")
            ip_p = pre[0].split(".")
            if len(ip_p) != 4:
                return u.inv(tid, "bad_input")
            for oc in ip_p:
                if u.csv_int(oc, 0, 255) is None:
                    return u.inv(tid, "bad_input")
            tstr = row[i1 + 1:i2].strip()
            if len(tstr) != 26 or tstr[20:] != " +0000" or tstr[2] != "/" or tstr[6] != "/" or tstr[11] != ":" or tstr[14] != ":" or tstr[17] != ":":
                return u.inv(tid, "bad_input")
            mm = m_map.get(tstr[3:6])
            if mm is None:
                return u.inv(tid, "bad_input")
            d_iso = tstr[7:11] + "-" + mm + "-" + tstr[0:2]
            if u.parse_date(d_iso) is None:
                return u.inv(tid, "bad_input")
            if None in (u.csv_int(tstr[12:14], 0, 23), u.csv_int(tstr[15:17], 0, 59), u.csv_int(tstr[18:20], 0, 59)):
                return u.inv(tid, "bad_input")
            if not ts0:
                ts0 = d_iso + "T" + tstr[12:20] + "Z"
            rq = row[a1 + 1:a2].split()
            if len(rq) != 3 or rq[0] not in {"GET", "POST", "PUT", "DELETE", "HEAD"}:
                return u.inv(tid, "bad_input")
            post = row[a2 + 1:].strip().split()
            if len(post) != 2:
                return u.inv(tid, "bad_input")
            code = u.csv_int(post[0], 100, 599)
            sz = 0 if post[1] == "-" else u.csv_int(post[1], 0, 100000000)
            if code is None or sz is None:
                return u.inv(tid, "bad_input")
            if 400 <= code < 500:
                c4 += 1
            elif code >= 500:
                c5 += 1
            bsum += sz
        rate = rhe(c5 * 10000, len(recs))
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(recs),
            "err_4xx": c4,
            "err_5xx": c5,
            "total_bytes": bsum,
            "first_ts_rfc3339": ts0,
            "err_5xx_bps": rate,
            "slo_met": rate <= 100,
        }

    def fn_check_wm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["manifest_kv"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        m = {}
        for seg in txt.strip().split("|"):
            ep = seg.find("=")
            if ep <= 0 or ep == len(seg) - 1:
                return u.inv(tid, "bad_input")
            k, v = seg[:ep].strip(), seg[ep + 1:].strip()
            if not k or not v or k in m:
                return u.inv(tid, "bad_input")
            m[k] = v
        valid_k = {"name", "short_name", "start_url", "scope", "display", "icons", "theme_color", "bg_color"}
        if not m or not set(m).issubset(valid_k):
            return u.inv(tid, "bad_input")
        dp = m.get("display", "browser")
        if dp not in {"standalone", "fullscreen", "minimal-ui", "browser"}:
            return u.inv(tid, "bad_input")
        su = m.get("start_url", "")
        sc = m.get("scope", "/")
        sc_ok = su[:1] == "/" and sc[:1] == "/" and su.startswith(sc)
        nm_ok = ("name" in m) or ("short_name" in m)
        ic_cnt = 0
        f192 = False
        f512 = False
        if "icons" in m:
            for item in m["icons"].split(","):
                cp = item.find(":")
                if cp <= 0 or cp == len(item) - 1:
                    return u.inv(tid, "bad_input")
                sz, ext = item[:cp], item[cp + 1:]
                if ext not in {"png", "webp", "svg"}:
                    return u.inv(tid, "bad_input")
                xp = sz.find("x")
                if xp <= 0 or xp == len(sz) - 1:
                    return u.inv(tid, "bad_input")
                w = u.csv_int(sz[:xp], 16, 2048)
                h = u.csv_int(sz[xp + 1:], 16, 2048)
                if w is None or h is None:
                    return u.inv(tid, "bad_input")
                ic_cnt += 1
                if w == h and w >= 192:
                    f192 = True
                if w == h and w >= 512:
                    f512 = True
        dp_ok = dp != "browser"
        return {
            "task_id": tid,
            "status": "valid",
            "icon_count": ic_cnt,
            "has_192": f192,
            "has_512": f512,
            "display_ok": dp_ok,
            "scope_ok": sc_ok,
            "installable": nm_ok and dp_ok and sc_ok and f192 and f512,
        }

    CHECK_FNS = {
        "ops-fit-swim-css-pace-zones": fn_check_cs,
        "std-vlan-8021q-range-expand": fn_check_vl,
        "std-vtt-srt-subtitles-sync": fn_check_vt,
        "std-w3c-clf-access-log-parse": fn_check_cl,
        "std-web-manifest-w3c-lint": fn_check_wm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Ultra/marathon aid-station miles + cutoff times to required pace band": "gpx-race-aid-cutoffs",
  "Identify, develop, or evaluate marketing strategy": "onet-951-identify-develop-evaluate-marketing-strategy",
  "Evaluate the financial aspects of product development": "onet-952-evaluate-financial-aspects-product-development",
  "Archery end-by-end arrow scores (X/10..M) to running total & X-count QA": "ops-fit-archery-round-score-qa",
  "Bike frame stack/reach + stem/spacer specs to handlebar XY delta JSON": "ops-fit-bike-fit-stack-reach",
  "Athlete mass kg + 10g/kg carb target to 3-day marathon carb-load grid": "ops-fit-carbo-load-3day-plan",
  "Trail distance mi, gain ft & sunrise/sunset times to turnaround clock": "ops-fit-hike-naismith-time-est",
  "League teams, field light hours & blackouts to balanced turf schedule": "ops-fit-intramural-field-slot",
  "Resting HR + max/LTHR BPM to 5-zone Karvonen %HRR contiguous BPM table": "ops-fit-karvonen-hr-zones-calc",
  "Peak mileage + 3-week taper % rules to daily race-countdown schedule": "ops-fit-marathon-taper-volume",
  "Doubles pickleball/padel player list + courts to zero-repeat mixer grid": "ops-fit-pickleball-ladder-pairs",
  "Concept2 2K/5K target time & watts to exact 500m split & kcal/hr table": "ops-fit-rowing-2k-500m-split",
  "Snatch + clean-and-jerk kg + bodyweight to Sinclair coefficient & rank": "ops-fit-sinclair-olympic-total",
  "Skier weight, height, age, boot sole mm & skier type to ISO 11088 DIN": "ops-fit-ski-din-binding-table",
  "Pre/post workout weigh-in, fluid mL & duration to L/hr sweat & Na+ plan": "ops-fit-sweat-rate-sodium-loss",
  "400m + 200m swim time-trial seconds to CSS pace & 100m zone table": "ops-fit-swim-css-pace-zones",
  "IEEE 802.1Q VLAN list expression parser & range compressor": "std-vlan-8021q-range-expand",
  "WebVTT <-> SubRip .srt converter, ms offset shifter & overlap check": "std-vtt-srt-subtitles-sync",
  "Apache/Nginx Common & Combined HTTP access log to RFC 3339 JSONL": "std-w3c-clf-access-log-parse",
  "W3C Web App Manifest validator (icons, scope, display & start_url)": "std-web-manifest-w3c-lint"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
