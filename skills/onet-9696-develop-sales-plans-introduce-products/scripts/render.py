#!/usr/bin/env python3
"""Deterministic renderer for onet-9696-develop-sales-plans-introduce-products."""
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
  "onet-9222-maintain-databases-mailing-lists-telephone": "onet-9222-maintain-databases-mailing-lists-telephone",
  "onet-9226-develop-prepare-coordinate-grant-applications": "onet-9226-develop-prepare-coordinate-grant-applications",
  "onet-9229-develop-conduct-coordinate-health-needs": "onet-9229-develop-conduct-coordinate-health-needs",
  "onet-9696-develop-sales-plans-introduce-products": "onet-9696-develop-sales-plans-introduce-products",
  "onet-9697-identify-resale-opportunities-support-them": "onet-9697-identify-resale-opportunities-support-them",
  "onet-9698-document-account-generate-reports-keep": "onet-9698-document-account-generate-reports-keep",
  "onet-9700-maintain-sales-forecasting-reports": "onet-9700-maintain-sales-forecasting-reports",
  "onet-9702-report-about-prospective-firms-credit": "onet-9702-report-about-prospective-firms-credit",
  "sales-funnel-velocity-calc": "sales-funnel-velocity-calc",
  "sales-order-to-crm-sync": "sales-order-to-crm-sync",
  "sales-sdr-cadence-tz-check": "sales-sdr-cadence-tz-check",
  "std-thermocouple-its90-nist-poly": "std-thermocouple-its90-nist-poly",
  "std-topojson-arc-quantize-decode": "std-topojson-arc-quantize-decode",
  "std-tz-boundary-solar-noon-calc": "std-tz-boundary-solar-noon-calc",
  "std-unlocode-port-airport-parse": "std-unlocode-port-airport-parse",
  "std-us-fips-county-state-map": "std-us-fips-county-state-map",
  "std-utm-ups-to-wgs84-latlon": "std-utm-ups-to-wgs84-latlon",
  "std-wind-vector-u-v-speed-dir": "std-wind-vector-u-v-speed-dir",
  "std-wkt-topology-ring-repair": "std-wkt-topology-ring-repair",
  "thermal-heatsink-budget": "thermal-heatsink-budget"
}
REQ_FIELDS = {
  "onet-9222-maintain-databases-mailing-lists-telephone": [
    "recs_n",
    "valid_n",
    "bounced_n"
  ],
  "onet-9226-develop-prepare-coordinate-grant-applications": [
    "apps_n",
    "funded_n",
    "ask_kusd"
  ],
  "onet-9229-develop-conduct-coordinate-health-needs": [
    "sent_n",
    "resp_n",
    "need_n"
  ],
  "onet-9696-develop-sales-plans-introduce-products": [
    "markets_n",
    "budg_kusd",
    "tgt_kusd"
  ],
  "onet-9697-identify-resale-opportunities-support-them": [
    "leads_n",
    "qual_n",
    "avg_usd"
  ],
  "onet-9698-document-account-generate-reports-keep": [
    "accts_n",
    "logged_n",
    "stale_n"
  ],
  "onet-9700-maintain-sales-forecasting-reports": [
    "pipe_kusd",
    "win_bps",
    "quota_kusd"
  ],
  "onet-9702-report-about-prospective-firms-credit": [
    "score_val",
    "limit_usd",
    "delinq_n"
  ],
  "sales-funnel-velocity-calc": [
    "opps_n",
    "win_bps",
    "acv_usd"
  ],
  "sales-order-to-crm-sync": [
    "fields_n",
    "matched_n",
    "acv_usd"
  ],
  "sales-sdr-cadence-tz-check": [
    "steps_n",
    "send_hr",
    "tz_off"
  ],
  "std-thermocouple-its90-nist-poly": [
    "meas_uv",
    "cjc_dc",
    "sens_uv"
  ],
  "std-topojson-arc-quantize-decode": [
    "arcs_n",
    "pts_n",
    "scale_inv"
  ],
  "std-tz-boundary-solar-noon-calc": [
    "lon_deg",
    "tz_hr",
    "eqt_min"
  ],
  "std-unlocode-port-airport-parse": [
    "codes_n",
    "valid_n",
    "ports_n"
  ],
  "std-us-fips-county-state-map": [
    "rows_n",
    "state_ok",
    "cnty_ok"
  ],
  "std-utm-ups-to-wgs84-latlon": [
    "zone_n",
    "east_m",
    "north_m"
  ],
  "std-wind-vector-u-v-speed-dir": [
    "u_cms",
    "v_cms",
    "gust_cms"
  ],
  "std-wkt-topology-ring-repair": [
    "rings_n",
    "closed_n",
    "cw_n"
  ],
  "thermal-heatsink-budget": [
    "power_mw",
    "tj_max_c",
    "amb_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-9222-maintain-databases-mailing-lists-telephone": [
    "bounced_n",
    "recs_n",
    "valid_n"
  ],
  "onet-9226-develop-prepare-coordinate-grant-applications": [
    "apps_n",
    "ask_kusd",
    "funded_n"
  ],
  "onet-9229-develop-conduct-coordinate-health-needs": [
    "need_n",
    "resp_n",
    "sent_n"
  ],
  "onet-9696-develop-sales-plans-introduce-products": [
    "budg_kusd",
    "markets_n",
    "tgt_kusd"
  ],
  "onet-9697-identify-resale-opportunities-support-them": [
    "avg_usd",
    "leads_n",
    "qual_n"
  ],
  "onet-9698-document-account-generate-reports-keep": [
    "accts_n",
    "logged_n",
    "stale_n"
  ],
  "onet-9700-maintain-sales-forecasting-reports": [
    "pipe_kusd",
    "quota_kusd",
    "win_bps"
  ],
  "onet-9702-report-about-prospective-firms-credit": [
    "delinq_n",
    "limit_usd",
    "score_val"
  ],
  "sales-funnel-velocity-calc": [
    "acv_usd",
    "opps_n",
    "win_bps"
  ],
  "sales-order-to-crm-sync": [
    "acv_usd",
    "fields_n",
    "matched_n"
  ],
  "sales-sdr-cadence-tz-check": [
    "send_hr",
    "steps_n",
    "tz_off"
  ],
  "std-thermocouple-its90-nist-poly": [
    "cjc_dc",
    "meas_uv",
    "sens_uv"
  ],
  "std-topojson-arc-quantize-decode": [
    "arcs_n",
    "pts_n",
    "scale_inv"
  ],
  "std-tz-boundary-solar-noon-calc": [
    "eqt_min",
    "lon_deg",
    "tz_hr"
  ],
  "std-unlocode-port-airport-parse": [
    "codes_n",
    "ports_n",
    "valid_n"
  ],
  "std-us-fips-county-state-map": [
    "cnty_ok",
    "rows_n",
    "state_ok"
  ],
  "std-utm-ups-to-wgs84-latlon": [
    "east_m",
    "north_m",
    "zone_n"
  ],
  "std-wind-vector-u-v-speed-dir": [
    "gust_cms",
    "u_cms",
    "v_cms"
  ],
  "std-wkt-topology-ring-repair": [
    "closed_n",
    "cw_n",
    "rings_n"
  ],
  "thermal-heatsink-budget": [
    "amb_c",
    "power_mw",
    "tj_max_c"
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

    def fn_render_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mk = u.int_in(d["markets_n"], 1, 200)
        bg = u.int_in(d["budg_kusd"], 1, 500000)
        tg = u.int_in(d["tgt_kusd"], 1, 2000000)
        if None in (mk, bg, tg):
            return u.inv(tid, "bad_input")
        rb = u.div_he(tg * 10000, bg)
        return {
            "task_id": tid,
            "status": "valid",
            "roi_bps": rb,
            "per_mkt": u.div_he(tg, mk),
            "strong_roi": rb >= 30000,
        }

    def fn_render_ro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["leads_n"], 1, 10000)
        ql = u.int_in(d["qual_n"], 0, 10000)
        av = u.int_in(d["avg_usd"], 100, 1000000)
        if None in (ld, ql, av) or ql > ld:
            return u.inv(tid, "bad_input")
        pp = ql * av
        return {
            "task_id": tid,
            "status": "valid",
            "qual_bps": u.div_he(ql * 10000, ld),
            "pipe_usd": pp,
            "healthy_pipe": pp >= 50000,
        }

    def fn_render_ar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["accts_n"], 1, 50000)
        lg = u.int_in(d["logged_n"], 0, 50000)
        st = u.int_in(d["stale_n"], 0, 50000)
        if None in (ac, lg, st) or lg > ac or st > ac:
            return u.inv(tid, "bad_input")
        ul = ac - lg
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": ul,
            "log_bps": u.div_he(lg * 10000, ac),
            "crm_clean": ul == 0 and st == 0,
        }

    def fn_render_sf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pp = u.int_in(d["pipe_kusd"], 1, 5000000)
        wb = u.int_in(d["win_bps"], 0, 10000)
        qt = u.int_in(d["quota_kusd"], 1, 5000000)
        if None in (pp, wb, qt):
            return u.inv(tid, "bad_input")
        wt = u.div_he(pp * wb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "wt_kusd": wt,
            "gap_kusd": qt - wt,
            "covers_quota": wt >= qt,
        }

    def fn_render_cr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["score_val"], 300, 850)
        lm = u.int_in(d["limit_usd"], 1000, 10000000)
        dq = u.int_in(d["delinq_n"], 0, 50)
        if None in (sc, lm, dq):
            return u.inv(tid, "bad_input")
        lr = sc >= 700 and dq == 0
        ap = lm if lr else u.div_he(lm, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "approved_usd": ap,
            "low_risk": lr,
        }

    RENDER_FNS = {
        "onet-9696-develop-sales-plans-introduce-products": fn_render_sp,
        "onet-9697-identify-resale-opportunities-support-them": fn_render_ro,
        "onet-9698-document-account-generate-reports-keep": fn_render_ar,
        "onet-9700-maintain-sales-forecasting-reports": fn_render_sf,
        "onet-9702-report-about-prospective-firms-credit": fn_render_cr,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_fv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["opps_n"], 1, 5000)
        wb = u.int_in(d["win_bps"], 0, 10000)
        ac = u.int_in(d["acv_usd"], 100, 5000000)
        if None in (op, wb, ac):
            return u.inv(tid, "bad_input")
        ex = u.div_he(op * wb * ac, 10000)
        dy = u.div_he(ex, 30)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_usd": ex,
            "daily_30": dy,
            "high_vel": dy >= 5000,
        }

    def fn_render_oc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["fields_n"], 1, 200)
        mn = u.int_in(d["matched_n"], 0, 200)
        ac = u.int_in(d["acv_usd"], 0, 10000000)
        if None in (fn, mn, ac) or mn > fn:
            return u.inv(tid, "bad_input")
        gp = fn - mn
        return {
            "task_id": tid,
            "status": "valid",
            "gaps_n": gp,
            "sync_ok": gp == 0 and ac >= 100,
        }

    def fn_render_st(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["steps_n"], 1, 50)
        sh = u.int_in(d["send_hr"], 0, 23)
        tz = u.int_in(d["tz_off"], -12, 14)
        if None in (sn, sh, tz):
            return u.inv(tid, "bad_input")
        lh = (sh + tz) % 24
        return {
            "task_id": tid,
            "status": "valid",
            "local_hr": lh,
            "biz_hours": 8 <= lh <= 17,
        }

    def fn_render_tc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mv = u.int_in(d["meas_uv"], -10000, 60000)
        cj = u.int_in(d["cjc_dc"], -400, 1000)
        sv = u.int_in(d["sens_uv"], 10, 100)
        if None in (mv, cj, sv):
            return u.inv(tid, "bad_input")
        dd = u.div_he(mv * 10, sv)
        tp = cj + dd
        return {
            "task_id": tid,
            "status": "valid",
            "delta_dc": dd,
            "tip_dc": tp,
            "hot_tip": tp >= 1000,
        }

    def fn_render_ta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        an = u.int_in(d["arcs_n"], 1, 100000)
        pn = u.int_in(d["pts_n"], 2, 10000000)
        si = u.int_in(d["scale_inv"], 100, 1000000)
        if None in (an, pn, si) or pn < an * 2:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "avg_pts": u.div_he(pn, an),
            "high_res": si >= 10000,
        }

    RENDER_FNS = {
        "sales-funnel-velocity-calc": fn_render_fv,
        "sales-order-to-crm-sync": fn_render_oc,
        "sales-sdr-cadence-tz-check": fn_render_st,
        "std-thermocouple-its90-nist-poly": fn_render_tc,
        "std-topojson-arc-quantize-decode": fn_render_ta,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_sn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lon_deg"], -180, 180)
        tz = u.int_in(d["tz_hr"], -12, 14)
        eq = u.int_in(d["eqt_min"], -20, 20)
        if None in (ln, tz, eq):
            return u.inv(tid, "bad_input")
        um = 720 - 4 * ln - eq
        lm = um + tz * 60
        df = lm - 720 if lm >= 720 else 720 - lm
        return {
            "task_id": tid,
            "status": "valid",
            "utc_min": um,
            "loc_min": lm,
            "near_noon": df <= 45,
        }

    def fn_render_ul(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["codes_n"], 1, 50000)
        vn = u.int_in(d["valid_n"], 0, 50000)
        pn = u.int_in(d["ports_n"], 0, 50000)
        if None in (cn, vn, pn) or vn > cn or pn > vn:
            return u.inv(tid, "bad_input")
        bd = cn - vn
        return {
            "task_id": tid,
            "status": "valid",
            "bad_n": bd,
            "port_bps": u.div_he(pn * 10000, cn),
            "all_valid": bd == 0,
        }

    def fn_render_fm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rows_n"], 1, 50000)
        so = u.int_in(d["state_ok"], 0, 50000)
        co = u.int_in(d["cnty_ok"], 0, 50000)
        if None in (rn, so, co) or so > rn or co > so:
            return u.inv(tid, "bad_input")
        sb = rn - so
        cb = rn - co
        return {
            "task_id": tid,
            "status": "valid",
            "state_bad": sb,
            "cnty_bad": cb,
            "fips_clean": sb == 0 and cb == 0,
        }

    def fn_render_uw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        zn = u.int_in(d["zone_n"], 1, 60)
        em = u.int_in(d["east_m"], 100000, 900000)
        nm = u.int_in(d["north_m"], 0, 10000000)
        if None in (zn, em, nm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "offset_m": em - 500000,
            "in_band": 160000 <= em <= 840000,
            "high_lat": nm >= 5000000,
        }

    def fn_render_wu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uc = u.int_in(d["u_cms"], -10000, 10000)
        vc = u.int_in(d["v_cms"], -10000, 10000)
        gc = u.int_in(d["gust_cms"], 0, 15000)
        if None in (uc, vc, gc):
            return u.inv(tid, "bad_input")
        sq = uc * uc + vc * vc
        return {
            "task_id": tid,
            "status": "valid",
            "sq_spd": sq,
            "gale_flag": sq >= 2958400 or gc >= 1720,
            "calm_wind": sq <= 2500,
        }

    RENDER_FNS = {
        "std-tz-boundary-solar-noon-calc": fn_render_sn,
        "std-unlocode-port-airport-parse": fn_render_ul,
        "std-us-fips-county-state-map": fn_render_fm,
        "std-utm-ups-to-wgs84-latlon": fn_render_uw,
        "std-wind-vector-u-v-speed-dir": fn_render_wu,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_wr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rings_n"], 1, 50000)
        cl = u.int_in(d["closed_n"], 0, 50000)
        cw = u.int_in(d["cw_n"], 0, 50000)
        if None in (rn, cl, cw) or cl > rn or cw > rn:
            return u.inv(tid, "bad_input")
        uc = rn - cl
        return {
            "task_id": tid,
            "status": "valid",
            "unclosed": uc,
            "topo_ok": uc == 0 and cw == 0,
        }

    def fn_render_th(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pw = u.int_in(d["power_mw"], 100, 1000000)
        tj = u.int_in(d["tj_max_c"], 50, 200)
        am = u.int_in(d["amb_c"], -40, 120)
        if None in (pw, tj, am) or tj <= am:
            return u.inv(tid, "bad_input")
        dc = tj - am
        rt = u.div_he(dc * 1000000, pw)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_c": dc,
            "rth_mcw": rt,
            "needs_fan": rt < 5000,
        }

    def fn_render_dm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["recs_n"], 1, 500000)
        vn = u.int_in(d["valid_n"], 0, 500000)
        bn = u.int_in(d["bounced_n"], 0, 500000)
        if None in (rn, vn, bn) or vn > rn or bn > rn:
            return u.inv(tid, "bad_input")
        st = rn - vn
        return {
            "task_id": tid,
            "status": "valid",
            "stale_n": st,
            "valid_bps": u.div_he(vn * 10000, rn),
            "list_clean": st == 0 and bn == 0,
        }

    def fn_render_ga(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["apps_n"], 1, 2000)
        fn = u.int_in(d["funded_n"], 0, 2000)
        ak = u.int_in(d["ask_kusd"], 1, 500000)
        if None in (ap, fn, ak) or fn > ap:
            return u.inv(tid, "bad_input")
        wb = u.div_he(fn * 10000, ap)
        return {
            "task_id": tid,
            "status": "valid",
            "win_bps": wb,
            "avg_ask": u.div_he(ak, ap),
            "strong_win": wb >= 3000,
        }

    def fn_render_hn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["sent_n"], 1, 100000)
        rn = u.int_in(d["resp_n"], 1, 100000)
        nd = u.int_in(d["need_n"], 0, 100000)
        if None in (sn, rn, nd) or rn > sn or nd > rn:
            return u.inv(tid, "bad_input")
        rb = u.div_he(rn * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "resp_bps": rb,
            "need_bps": u.div_he(nd * 10000, rn),
            "valid_sample": rb >= 2500,
        }

    RENDER_FNS = {
        "std-wkt-topology-ring-repair": fn_render_wr,
        "thermal-heatsink-budget": fn_render_th,
        "onet-9222-maintain-databases-mailing-lists-telephone": fn_render_dm,
        "onet-9226-develop-prepare-coordinate-grant-applications": fn_render_ga,
        "onet-9229-develop-conduct-coordinate-health-needs": fn_render_hn,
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
