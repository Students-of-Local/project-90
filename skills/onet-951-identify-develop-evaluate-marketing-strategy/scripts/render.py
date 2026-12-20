#!/usr/bin/env python3
"""Deterministic renderer for onet-951-identify-develop-evaluate-marketing-strategy."""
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
import sys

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

    def fn_render_mk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["spend_usd"], 100, 100000000)
        ld = u.int_in(d["leads_n"], 1, 10000000)
        cv = u.int_in(d["conv_n"], 0, 10000000)
        if None in (sp, ld, cv) or cv > ld:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "cpl_c": u.div_he(sp * 100, ld),
            "conv_bps": u.div_he(cv * 10000, ld),
        }

    def fn_render_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dv = u.int_in(d["dev_usd"], 100, 100000000)
        um = u.int_in(d["unit_margin"], 1, 1000000)
        eu = u.int_in(d["est_units"], 1, 10000000)
        if None in (dv, um, eu):
            return u.inv(tid, "bad_input")
        be = (dv + um - 1) // um
        net = um * eu - dv
        return {
            "task_id": tid,
            "status": "valid",
            "breakeven_units": be,
            "proj_net_usd": net,
            "profitable": net > 0,
        }

    def fn_render_gp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mx = u.int_in(d["miles_x10"], 10, 2000)
        cm = u.int_in(d["cutoff_min"], 10, 10000)
        if None in (mx, cm):
            return u.inv(tid, "bad_input")
        pace_s = u.div_he(cm * 60 * 10, mx)
        return {
            "task_id": tid,
            "status": "valid",
            "req_pace_sec": pace_s,
            "sub_15min_mi": pace_s <= 900,
        }

    def fn_render_ar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        e1 = u.int_in(d["end1_pts"], 0, 60)
        e2 = u.int_in(d["end2_pts"], 0, 60)
        xc = u.int_in(d["x_cnt"], 0, 12)
        if None in (e1, e2, xc) or (xc * 10) > (e1 + e2):
            return u.inv(tid, "bad_input")
        tot = e1 + e2
        return {
            "task_id": tid,
            "status": "valid",
            "running_total": tot,
            "avg_arrow_x10": u.div_he(tot * 10, 12),
        }

    def fn_render_bk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fs = u.int_in(d["frame_stk"], 400, 750)
        fr = u.int_in(d["frame_rch"], 300, 500)
        sp = u.int_in(d["spacer_mm"], 0, 60)
        sm = u.int_in(d["stem_mm"], 40, 150)
        if None in (fs, fr, sp, sm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "bar_y_mm": fs + sp,
            "bar_x_mm": fr + sm,
            "spacer_safe": sp <= 40,
        }

    RENDER_FNS = {
        "onet-951-identify-develop-evaluate-marketing-strategy": fn_render_mk,
        "onet-952-evaluate-financial-aspects-product-development": fn_render_pf,
        "gpx-race-aid-cutoffs": fn_render_gp,
        "ops-fit-archery-round-score-qa": fn_render_ar,
        "ops-fit-bike-fit-stack-reach": fn_render_bk,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "crb_ld": "ops-fit-carbo-load-3day-plan",
        "hik_nm": "ops-fit-hike-naismith-time-est",
        "fld_sl": "ops-fit-intramural-field-slot",
        "krv_hr": "ops-fit-karvonen-hr-zones-calc",
        "mar_tp": "ops-fit-marathon-taper-volume",
    }

    def fn_render_cb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mk = u.int_in(d["mass_kg"], 35, 160)
        gk = u.int_in(d["g_per_kg"], 5, 14)
        md = u.int_in(d["meals_day"], 2, 8)
        if None in (mk, gk, md):
            return u.inv(tid, "bad_input")
        day_g = mk * gk
        return {
            "task_id": tid,
            "status": "valid",
            "daily_carb_g": day_g,
            "three_day_g": day_g * 3,
            "per_meal_g": u.div_he(day_g, md),
        }

    def fn_render_hk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dk = u.int_in(d["dist_km_x10"], 10, 1000)
        gm = u.int_in(d["gain_m"], 0, 5000)
        if None in (dk, gm):
            return u.inv(tid, "bad_input")
        # Naismith: 12 min/km + 1 min per 10m climb
        base_min = u.div_he(dk * 12, 10)
        climb_min = u.div_he(gm, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "flat_min": base_min,
            "climb_min": climb_min,
            "total_min": base_min + climb_min,
        }

    def fn_render_fl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["teams_n"], 2, 64)
        fn = u.int_in(d["fields_n"], 1, 20)
        sd = u.int_in(d["slots_day"], 1, 16)
        if None in (tn, fn, sd):
            return u.inv(tid, "bad_input")
        games_wk = tn // 2
        cap = fn * sd
        return {
            "task_id": tid,
            "status": "valid",
            "games_per_round": games_wk,
            "daily_cap": cap,
            "fits_one_day": games_wk <= cap,
        }

    def fn_render_kr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["rest_hr"], 35, 100)
        mh = u.int_in(d["max_hr"], 120, 220)
        pc = u.int_in(d["pct_hrr"], 50, 100)
        if None in (rh, mh, pc) or rh >= mh:
            return u.inv(tid, "bad_input")
        hrr = mh - rh
        tgt = rh + u.div_he(hrr * pc, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "hrr_bpm": hrr,
            "target_bpm": tgt,
        }

    def fn_render_mt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pm = u.int_in(d["peak_mi"], 20, 150)
        w1 = u.int_in(d["wk1_pct"], 50, 100)
        w2 = u.int_in(d["wk2_pct"], 30, 90)
        w3 = u.int_in(d["wk3_pct"], 15, 70)
        if None in (pm, w1, w2, w3):
            return u.inv(tid, "bad_input")
        m1 = u.div_he(pm * w1, 100)
        m2 = u.div_he(pm * w2, 100)
        m3 = u.div_he(pm * w3, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "wk1_mi": m1,
            "wk2_mi": m2,
            "wk3_mi": m3,
            "monotone_down": w1 > w2 > w3,
        }

    RENDER_FNS = {
        "ops-fit-carbo-load-3day-plan": fn_render_cb,
        "ops-fit-hike-naismith-time-est": fn_render_hk,
        "ops-fit-intramural-field-slot": fn_render_fl,
        "ops-fit-karvonen-hr-zones-calc": fn_render_kr,
        "ops-fit-marathon-taper-volume": fn_render_mt,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pkb_ld": "ops-fit-pickleball-ladder-pairs",
        "row_2k": "ops-fit-rowing-2k-500m-split",
        "snc_ol": "ops-fit-sinclair-olympic-total",
        "ski_dn": "ops-fit-ski-din-binding-table",
        "swt_na": "ops-fit-sweat-rate-sodium-loss",
    }

    def fn_render_pb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["players_n"], 4, 128)
        cn = u.int_in(d["courts_n"], 1, 32)
        if None in (pn, cn):
            return u.inv(tid, "bad_input")
        active = min(pn // 4, cn) * 4
        return {
            "task_id": tid,
            "status": "valid",
            "active_players": active,
            "byes_n": pn - active,
            "full_courts": active // 4,
        }

    def fn_render_rw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        s2 = u.int_in(d["sec_2k"], 300, 900)
        kc = u.int_in(d["kcal_hr"], 300, 2000)
        if None in (s2, kc):
            return u.inv(tid, "bad_input")
        sp500_x10 = u.div_he(s2 * 10, 4)
        return {
            "task_id": tid,
            "status": "valid",
            "split_500_x10": sp500_x10,
            "race_kcal": u.div_he(kc * s2, 3600),
            "sub_7min": s2 < 420,
        }

    def fn_render_sn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["snatch_kg"], 20, 250)
        cj = u.int_in(d["cj_kg"], 25, 300)
        cf = u.int_in(d["coeff_x1000"], 1000, 2500)
        if None in (sn, cj, cf):
            return u.inv(tid, "bad_input")
        tot = sn + cj
        return {
            "task_id": tid,
            "status": "valid",
            "olympic_total_kg": tot,
            "sinclair_x10": u.div_he(tot * cf, 100),
        }

    def fn_render_sk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wt = u.int_in(d["wt_kg"], 20, 150)
        bt = u.int_in(d["boot_mm"], 200, 380)
        st = u.int_in(d["skier_type"], 1, 3)
        if None in (wt, bt, st):
            return u.inv(tid, "bad_input")
        base_x10 = u.div_he(wt * 8, 10) + (st - 1) * 15
        adj_x10 = base_x10 - (5 if bt >= 310 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "din_x10": adj_x10,
            "high_din": adj_x10 >= 80,
        }

    def fn_render_sw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lm = u.int_in(d["loss_ml"], 100, 10000)
        im = u.int_in(d["intake_ml"], 0, 10000)
        dm = u.int_in(d["dur_min"], 15, 600)
        if None in (lm, im, dm):
            return u.inv(tid, "bad_input")
        tot_sweat = lm + im
        ml_hr = u.div_he(tot_sweat * 60, dm)
        # ~900 mg Na+ per liter sweat
        na_mg_hr = u.div_he(ml_hr * 900, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "sweat_ml_hr": ml_hr,
            "na_mg_hr": na_mg_hr,
            "heavy_sweater": ml_hr >= 1200,
        }

    RENDER_FNS = {
        "ops-fit-pickleball-ladder-pairs": fn_render_pb,
        "ops-fit-rowing-2k-500m-split": fn_render_rw,
        "ops-fit-sinclair-olympic-total": fn_render_sn,
        "ops-fit-ski-din-binding-table": fn_render_sk,
        "ops-fit-sweat-rate-sodium-loss": fn_render_sw,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "swm_cs": "ops-fit-swim-css-pace-zones",
        "vln_ex": "std-vlan-8021q-range-expand",
        "vtt_sy": "std-vtt-srt-subtitles-sync",
        "clf_lg": "std-w3c-clf-access-log-parse",
        "web_mf": "std-web-manifest-w3c-lint",
    }

    def fn_render_cs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["trial_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split(","):
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            ak, av = seg.split("=", 1)
            if not ak or not av or ak in kv:
                return u.inv(tid, "bad_input")
            kv[ak] = av
        if set(kv.keys()) != {"pool", "t400", "t200"} or kv["pool"] not in ("25m", "50m", "25yd"):
            return u.inv(tid, "bad_input")
        t4 = u.csv_int(kv["t400"], 200, 1200)
        t2 = u.csv_int(kv["t200"], 90, 600)
        if t4 is None or t2 is None or t4 - t2 < 80:
            return u.inv(tid, "bad_input")
        diff = t4 - t2
        css_100 = u.div_he(diff, 2)
        spd = u.div_he(20000, diff)
        return {
            "task_id": tid,
            "status": "valid",
            "pool": kv["pool"],
            "css_100_sec": css_100,
            "css_1500_sec": css_100 * 15,
            "speed_cm_s": spd,
            "zones_100_sec": [css_100 + 12, css_100 + 6, css_100, css_100 - 3, css_100 - 7],
        }

    def fn_render_vl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lo = u.int_in(d["vid_lo"], 1, 4094)
        hi = u.int_in(d["vid_hi"], 1, 4094)
        if None in (lo, hi) or lo > hi:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "vlan_count": hi - lo + 1,
            "uses_extended": hi >= 1006,
        }

    def fn_render_vt(tid, d, u):
        def parse_ts(tok, sep):
            if len(tok) != 12 or tok[2] != ":" or tok[5] != ":" or tok[8] != sep:
                return None
            hh, mm, ss, ms = tok[0:2], tok[3:5], tok[6:8], tok[9:12]
            if not (u.digits(hh) and u.digits(mm) and u.digits(ss) and u.digits(ms)):
                return None
            h, m, sc, ml = int(hh), int(mm), int(ss), int(ms)
            if m >= 60 or sc >= 60:
                return None
            return ((h * 3600) + (m * 60) + sc) * 1000 + ml

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["sub_txt"]
        sh = u.int_in(d["shift_ms"], -60000, 60000)
        if sh is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.strip().split("|")]
        if len(lines) < 3:
            return u.inv(tid, "bad_input")
        cues = []
        if lines[0] == "WEBVTT":
            src_fmt, dst_fmt, sep = "vtt", "srt", "."
            idx = 1
            while idx < len(lines):
                if idx + 1 >= len(lines):
                    return u.inv(tid, "bad_input")
                tline, text = lines[idx], lines[idx + 1]
                if " --> " not in tline or not text:
                    return u.inv(tid, "bad_input")
                a, b = tline.split(" --> ", 1)
                t1, t2 = parse_ts(a.strip(), sep), parse_ts(b.strip(), sep)
                if t1 is None or t2 is None or t2 <= t1:
                    return u.inv(tid, "bad_input")
                cues.append((t1, t2))
                idx += 2
        else:
            src_fmt, dst_fmt, sep = "srt", "vtt", ","
            if len(lines) % 3 != 0:
                return u.inv(tid, "bad_input")
            for idx in range(0, len(lines), 3):
                num = u.csv_int(lines[idx], 1, 100000)
                if num != (idx // 3) + 1:
                    return u.inv(tid, "bad_input")
                tline, text = lines[idx + 1], lines[idx + 2]
                if " --> " not in tline or not text:
                    return u.inv(tid, "bad_input")
                a, b = tline.split(" --> ", 1)
                t1, t2 = parse_ts(a.strip(), sep), parse_ts(b.strip(), sep)
                if t1 is None or t2 is None or t2 <= t1:
                    return u.inv(tid, "bad_input")
                cues.append((t1, t2))
        if not (1 <= len(cues) <= 20):
            return u.inv(tid, "bad_input")
        clamped = 0
        shifted = []
        for t1, t2 in cues:
            s1 = t1 + sh
            s2 = t2 + sh
            if s1 < 0:
                clamped += 1
                s1 = 0
            if s2 <= s1:
                s2 = s1 + 1
            shifted.append((s1, s2))
        ovl = sum(1 for i in range(1, len(shifted)) if shifted[i][0] < shifted[i - 1][1])
        return {
            "task_id": tid,
            "status": "valid",
            "src_fmt": src_fmt,
            "dst_fmt": dst_fmt,
            "cue_count": len(shifted),
            "overlap_count": ovl,
            "clamped_count": clamped,
            "first_start_ms": shifted[0][0],
            "last_end_ms": shifted[-1][1],
            "sync_clean": ovl == 0 and clamped == 0,
        }

    def fn_render_cl(tid, d, u):
        months = {"Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04", "May": "05", "Jun": "06", "Jul": "07", "Aug": "08", "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"}
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["log_lines"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.strip().split("|") if ln.strip()]
        if not (1 <= len(lines) <= 20):
            return u.inv(tid, "bad_input")
        e4 = e5 = tot_b = 0
        first_ts = ""
        for ln in lines:
            lb = ln.find("[")
            rb = ln.find("]", lb + 1)
            q1 = ln.find("'", rb + 1)
            q2 = ln.find("'", q1 + 1)
            if min(lb, rb, q1, q2) < 0:
                return u.inv(tid, "bad_input")
            head = ln[:lb].strip().split()
            if len(head) != 3:
                return u.inv(tid, "bad_input")
            octs = head[0].split(".")
            if len(octs) != 4 or any(u.csv_int(o, 0, 255) is None for o in octs):
                return u.inv(tid, "bad_input")
            ts = ln[lb + 1:rb].strip()
            if len(ts) != 26 or ts[2] != "/" or ts[6] != "/" or ts[11] != ":" or ts[14] != ":" or ts[17] != ":" or ts[20:] != " +0000":
                return u.inv(tid, "bad_input")
            mon = months.get(ts[3:6])
            if mon is None:
                return u.inv(tid, "bad_input")
            iso_d = ts[7:11] + "-" + mon + "-" + ts[0:2]
            if u.parse_date(iso_d) is None:
                return u.inv(tid, "bad_input")
            hh, mm, ss = u.csv_int(ts[12:14], 0, 23), u.csv_int(ts[15:17], 0, 59), u.csv_int(ts[18:20], 0, 59)
            if None in (hh, mm, ss):
                return u.inv(tid, "bad_input")
            if not first_ts:
                first_ts = f"{iso_d}T{ts[12:20]}Z"
            req_p = ln[q1 + 1:q2].split()
            if len(req_p) != 3 or req_p[0] not in ("GET", "POST", "PUT", "DELETE", "HEAD"):
                return u.inv(tid, "bad_input")
            tail = ln[q2 + 1:].strip().split()
            if len(tail) != 2:
                return u.inv(tid, "bad_input")
            st = u.csv_int(tail[0], 100, 599)
            bc = 0 if tail[1] == "-" else u.csv_int(tail[1], 0, 100000000)
            if st is None or bc is None:
                return u.inv(tid, "bad_input")
            if 400 <= st <= 499:
                e4 += 1
            elif 500 <= st <= 599:
                e5 += 1
            tot_b += bc
        ebps = u.div_he(e5 * 10000, len(lines))
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(lines),
            "err_4xx": e4,
            "err_5xx": e5,
            "total_bytes": tot_b,
            "first_ts_rfc3339": first_ts,
            "err_5xx_bps": ebps,
            "slo_met": ebps <= 100,
        }

    def fn_render_wm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["manifest_kv"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            ak, av = seg.split("=", 1)
            ak, av = ak.strip(), av.strip()
            if not ak or not av or ak in kv:
                return u.inv(tid, "bad_input")
            kv[ak] = av
        allow_k = {"name", "short_name", "start_url", "scope", "display", "icons", "theme_color", "bg_color"}
        if not kv or not set(kv.keys()).issubset(allow_k):
            return u.inv(tid, "bad_input")
        disp = kv.get("display", "browser")
        if disp not in ("standalone", "fullscreen", "minimal-ui", "browser"):
            return u.inv(tid, "bad_input")
        surl = kv.get("start_url", "")
        scp = kv.get("scope", "/")
        scope_ok = surl.startswith("/") and scp.startswith("/") and surl.startswith(scp)
        has_name = bool(kv.get("name") or kv.get("short_name"))
        icons_s = kv.get("icons", "")
        icon_n = 0
        h192 = False
        h512 = False
        if icons_s:
            for ic in icons_s.split(","):
                if ":" not in ic or "x" not in ic:
                    return u.inv(tid, "bad_input")
                dim, fmt = ic.split(":", 1)
                if fmt not in ("png", "webp", "svg"):
                    return u.inv(tid, "bad_input")
                wh = dim.split("x")
                if len(wh) != 2:
                    return u.inv(tid, "bad_input")
                w = u.csv_int(wh[0], 16, 2048)
                h = u.csv_int(wh[1], 16, 2048)
                if w is None or h is None:
                    return u.inv(tid, "bad_input")
                icon_n += 1
                if w == h and w >= 192:
                    h192 = True
                if w == h and w >= 512:
                    h512 = True
        disp_ok = disp in ("standalone", "fullscreen", "minimal-ui")
        return {
            "task_id": tid,
            "status": "valid",
            "icon_count": icon_n,
            "has_192": h192,
            "has_512": h512,
            "display_ok": disp_ok,
            "scope_ok": scope_ok,
            "installable": has_name and disp_ok and scope_ok and h192 and h512,
        }

    RENDER_FNS = {
        "ops-fit-swim-css-pace-zones": fn_render_cs,
        "std-vlan-8021q-range-expand": fn_render_vl,
        "std-vtt-srt-subtitles-sync": fn_render_vt,
        "std-w3c-clf-access-log-parse": fn_render_cl,
        "std-web-manifest-w3c-lint": fn_render_wm,
    }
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
