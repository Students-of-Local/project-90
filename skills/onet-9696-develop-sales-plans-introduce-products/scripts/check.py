#!/usr/bin/env python3
"""Clean-room independent verifier for onet-9696-develop-sales-plans-introduce-products."""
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

    def fn_check_sp(tid, d, u):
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
        m = u.int_in(d["markets_n"], 1, 200)
        b = u.int_in(d["budg_kusd"], 1, 500000)
        t = u.int_in(d["tgt_kusd"], 1, 2000000)
        if any(x is None for x in (m, b, t)):
            return u.inv(tid, "bad_input")
        roi = rhe(t * 10000, b)
        each = rhe(t, m)
        return {
            "task_id": tid,
            "status": "valid",
            "roi_bps": roi,
            "per_mkt": each,
            "strong_roi": not (roi < 30000),
        }

    def fn_check_ro(tid, d, u):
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
        l = u.int_in(d["leads_n"], 1, 10000)
        q = u.int_in(d["qual_n"], 0, 10000)
        a = u.int_in(d["avg_usd"], 100, 1000000)
        if any(x is None for x in (l, q, a)) or q > l:
            return u.inv(tid, "bad_input")
        bps = rhe(q * 10000, l)
        val = a * q
        return {
            "task_id": tid,
            "status": "valid",
            "qual_bps": bps,
            "pipe_usd": val,
            "healthy_pipe": not (val < 50000),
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
        a = u.int_in(d["accts_n"], 1, 50000)
        l = u.int_in(d["logged_n"], 0, 50000)
        s = u.int_in(d["stale_n"], 0, 50000)
        if any(x is None for x in (a, l, s)) or l > a or s > a:
            return u.inv(tid, "bad_input")
        gap = a - l
        bps = rhe(l * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": gap,
            "log_bps": bps,
            "crm_clean": not (gap > 0 or s > 0),
        }

    def fn_check_sf(tid, d, u):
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
        p = u.int_in(d["pipe_kusd"], 1, 5000000)
        w = u.int_in(d["win_bps"], 0, 10000)
        q = u.int_in(d["quota_kusd"], 1, 5000000)
        if any(x is None for x in (p, w, q)):
            return u.inv(tid, "bad_input")
        exp = rhe(p * w, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "wt_kusd": exp,
            "gap_kusd": q - exp,
            "covers_quota": not (exp < q),
        }

    def fn_check_cr(tid, d, u):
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
        s = u.int_in(d["score_val"], 300, 850)
        l = u.int_in(d["limit_usd"], 1000, 10000000)
        x = u.int_in(d["delinq_n"], 0, 50)
        if any(v is None for v in (s, l, x)):
            return u.inv(tid, "bad_input")
        good = False
        if s > 699 and x == 0:
            good = True
        cap = l if good else rhe(l, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "approved_usd": cap,
            "low_risk": good,
        }

    CHECK_FNS = {
        "onet-9696-develop-sales-plans-introduce-products": fn_check_sp,
        "onet-9697-identify-resale-opportunities-support-them": fn_check_ro,
        "onet-9698-document-account-generate-reports-keep": fn_check_ar,
        "onet-9700-maintain-sales-forecasting-reports": fn_check_sf,
        "onet-9702-report-about-prospective-firms-credit": fn_check_cr,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_fv(tid, d, u):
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
        o = u.int_in(d["opps_n"], 1, 5000)
        w = u.int_in(d["win_bps"], 0, 10000)
        a = u.int_in(d["acv_usd"], 100, 5000000)
        if any(x is None for x in (o, w, a)):
            return u.inv(tid, "bad_input")
        tot = rhe(o * w * a, 10000)
        vel = rhe(tot, 30)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_usd": tot,
            "daily_30": vel,
            "high_vel": not (vel < 5000),
        }

    def fn_check_oc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fields_n"], 1, 200)
        m = u.int_in(d["matched_n"], 0, 200)
        a = u.int_in(d["acv_usd"], 0, 10000000)
        if any(x is None for x in (f, m, a)) or m > f:
            return u.inv(tid, "bad_input")
        rem = f - m
        ok = False
        if rem == 0 and a > 99:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "gaps_n": rem,
            "sync_ok": ok,
        }

    def fn_check_st(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["steps_n"], 1, 50)
        h = u.int_in(d["send_hr"], 0, 23)
        z = u.int_in(d["tz_off"], -12, 14)
        if any(x is None for x in (n, h, z)):
            return u.inv(tid, "bad_input")
        loc = (h + z + 24) % 24
        ok = False
        if loc > 7 and loc < 18:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "local_hr": loc,
            "biz_hours": ok,
        }

    def fn_check_tc(tid, d, u):
        def rhe(a, b):
            if a < 0:
                return -rhe(-a, b)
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
        m = u.int_in(d["meas_uv"], -10000, 60000)
        c = u.int_in(d["cjc_dc"], -400, 1000)
        s = u.int_in(d["sens_uv"], 10, 100)
        if any(x is None for x in (m, c, s)):
            return u.inv(tid, "bad_input")
        dl = rhe(m * 10, s)
        tip = c + dl
        return {
            "task_id": tid,
            "status": "valid",
            "delta_dc": dl,
            "tip_dc": tip,
            "hot_tip": not (tip < 1000),
        }

    def fn_check_ta(tid, d, u):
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
        a = u.int_in(d["arcs_n"], 1, 100000)
        p = u.int_in(d["pts_n"], 2, 10000000)
        s = u.int_in(d["scale_inv"], 100, 1000000)
        if any(x is None for x in (a, p, s)) or p < 2 * a:
            return u.inv(tid, "bad_input")
        avg = rhe(p, a)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_pts": avg,
            "high_res": not (s < 10000),
        }

    CHECK_FNS = {
        "sales-funnel-velocity-calc": fn_check_fv,
        "sales-order-to-crm-sync": fn_check_oc,
        "sales-sdr-cadence-tz-check": fn_check_st,
        "std-thermocouple-its90-nist-poly": fn_check_tc,
        "std-topojson-arc-quantize-decode": fn_check_ta,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_sn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lon_deg"], -180, 180)
        z = u.int_in(d["tz_hr"], -12, 14)
        e = u.int_in(d["eqt_min"], -20, 20)
        if any(x is None for x in (l, z, e)):
            return u.inv(tid, "bad_input")
        utc = 720 - (4 * l + e)
        loc = utc + 60 * z
        return {
            "task_id": tid,
            "status": "valid",
            "utc_min": utc,
            "loc_min": loc,
            "near_noon": not (abs(loc - 720) > 45),
        }

    def fn_check_ul(tid, d, u):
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
        c = u.int_in(d["codes_n"], 1, 50000)
        v = u.int_in(d["valid_n"], 0, 50000)
        p = u.int_in(d["ports_n"], 0, 50000)
        if any(x is None for x in (c, v, p)) or v > c or p > v:
            return u.inv(tid, "bad_input")
        fail = c - v
        bps = rhe(p * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_n": fail,
            "port_bps": bps,
            "all_valid": not (fail > 0),
        }

    def fn_check_fm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rows_n"], 1, 50000)
        s = u.int_in(d["state_ok"], 0, 50000)
        c = u.int_in(d["cnty_ok"], 0, 50000)
        if any(x is None for x in (r, s, c)) or s > r or c > s:
            return u.inv(tid, "bad_input")
        b1 = r - s
        b2 = r - c
        return {
            "task_id": tid,
            "status": "valid",
            "state_bad": b1,
            "cnty_bad": b2,
            "fips_clean": not (b1 > 0 or b2 > 0),
        }

    def fn_check_uw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        z = u.int_in(d["zone_n"], 1, 60)
        e = u.int_in(d["east_m"], 100000, 900000)
        n = u.int_in(d["north_m"], 0, 10000000)
        if any(x is None for x in (z, e, n)):
            return u.inv(tid, "bad_input")
        band = False
        if e >= 160000 and e <= 840000:
            band = True
        return {
            "task_id": tid,
            "status": "valid",
            "offset_m": e - 500000,
            "in_band": band,
            "high_lat": not (n < 5000000),
        }

    def fn_check_wu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["u_cms"], -10000, 10000)
        b = u.int_in(d["v_cms"], -10000, 10000)
        g = u.int_in(d["gust_cms"], 0, 15000)
        if any(x is None for x in (a, b, g)):
            return u.inv(tid, "bad_input")
        mag2 = (a * a) + (b * b)
        gale = False
        if mag2 >= 2958400 or g >= 1720:
            gale = True
        return {
            "task_id": tid,
            "status": "valid",
            "sq_spd": mag2,
            "gale_flag": gale,
            "calm_wind": not (mag2 > 2500),
        }

    CHECK_FNS = {
        "std-tz-boundary-solar-noon-calc": fn_check_sn,
        "std-unlocode-port-airport-parse": fn_check_ul,
        "std-us-fips-county-state-map": fn_check_fm,
        "std-utm-ups-to-wgs84-latlon": fn_check_uw,
        "std-wind-vector-u-v-speed-dir": fn_check_wu,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_wr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rings_n"], 1, 50000)
        c = u.int_in(d["closed_n"], 0, 50000)
        w = u.int_in(d["cw_n"], 0, 50000)
        if any(x is None for x in (r, c, w)) or c > r or w > r:
            return u.inv(tid, "bad_input")
        open_n = r - c
        return {
            "task_id": tid,
            "status": "valid",
            "unclosed": open_n,
            "topo_ok": not (open_n > 0 or w > 0),
        }

    def fn_check_th(tid, d, u):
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
        p = u.int_in(d["power_mw"], 100, 1000000)
        j = u.int_in(d["tj_max_c"], 50, 200)
        a = u.int_in(d["amb_c"], -40, 120)
        if any(x is None for x in (p, j, a)) or a >= j:
            return u.inv(tid, "bad_input")
        dt = j - a
        rth = rhe(dt * 1000000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_c": dt,
            "rth_mcw": rth,
            "needs_fan": not (rth >= 5000),
        }

    def fn_check_dm(tid, d, u):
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
        r = u.int_in(d["recs_n"], 1, 500000)
        v = u.int_in(d["valid_n"], 0, 500000)
        b = u.int_in(d["bounced_n"], 0, 500000)
        if any(x is None for x in (r, v, b)) or v > r or b > r:
            return u.inv(tid, "bad_input")
        bad = r - v
        bps = rhe(v * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_n": bad,
            "valid_bps": bps,
            "list_clean": not (bad > 0 or b > 0),
        }

    def fn_check_ga(tid, d, u):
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
        a = u.int_in(d["apps_n"], 1, 2000)
        f = u.int_in(d["funded_n"], 0, 2000)
        k = u.int_in(d["ask_kusd"], 1, 500000)
        if any(x is None for x in (a, f, k)) or f > a:
            return u.inv(tid, "bad_input")
        bps = rhe(f * 10000, a)
        avg = rhe(k, a)
        return {
            "task_id": tid,
            "status": "valid",
            "win_bps": bps,
            "avg_ask": avg,
            "strong_win": not (bps < 3000),
        }

    def fn_check_hn(tid, d, u):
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
        s = u.int_in(d["sent_n"], 1, 100000)
        r = u.int_in(d["resp_n"], 1, 100000)
        n = u.int_in(d["need_n"], 0, 100000)
        if any(x is None for x in (s, r, n)) or r > s or n > r:
            return u.inv(tid, "bad_input")
        rbps = rhe(r * 10000, s)
        nbps = rhe(n * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "resp_bps": rbps,
            "need_bps": nbps,
            "valid_sample": not (rbps < 2500),
        }

    CHECK_FNS = {
        "std-wkt-topology-ring-repair": fn_check_wr,
        "thermal-heatsink-budget": fn_check_th,
        "onet-9222-maintain-databases-mailing-lists-telephone": fn_check_dm,
        "onet-9226-develop-prepare-coordinate-grant-applications": fn_check_ga,
        "onet-9229-develop-conduct-coordinate-health-needs": fn_check_hn,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain databases, mailing lists, telephone networks": "onet-9222-maintain-databases-mailing-lists-telephone",
  "Develop, prepare, and coordinate grant applications and grant-related activities to obtain funding": "onet-9226-develop-prepare-coordinate-grant-applications",
  "Develop, conduct, or coordinate health needs assessments and other public health surveys": "onet-9229-develop-conduct-coordinate-health-needs",
  "Develop sales plans to introduce products in new markets": "onet-9696-develop-sales-plans-introduce-products",
  "Identify resale opportunities and support them to achieve sales plans": "onet-9697-identify-resale-opportunities-support-them",
  "Document account activities, generate reports": "onet-9698-document-account-generate-reports-keep",
  "Maintain sales forecasting reports": "onet-9700-maintain-sales-forecasting-reports",
  "Report to supervisors about prospective firms' credit ratings": "onet-9702-report-about-prospective-firms-credit",
  "Qualified opps, win rate, ACV & cycle days to exact sales velocity JSON": "sales-funnel-velocity-calc",
  "Signed order form PDF text to verified CRM closed-won field payload": "sales-order-to-crm-sync",
  "Outbound sequence steps + prospect timezones to business-hour send windows": "sales-sdr-cadence-tz-check",
  "Type K/J/T/E thermocouple mV + CJC temp to ITS-90 NIST Celsius": "std-thermocouple-its90-nist-poly",
  "TopoJSON delta-encoded quantized arcs decoded to RFC 7946 GeoJSON": "std-topojson-arc-quantize-decode",
  "Lat/lon + ISO date to NOAA sunrise, solar noon, sunset & twilight UTC": "std-tz-boundary-solar-noon-calc",
  "5-char UN/LOCODE (USNYC/NLRTM) port & transport function decoder": "std-unlocode-port-airport-parse",
  "US 2-digit State & 5-digit County FIPS / ANSI codes normalizer": "std-us-fips-county-state-map",
  "UTM Zone Easting/Northing <-> WGS84 decimal lat/lon (<1mm Karney)": "std-utm-ups-to-wgs84-latlon",
  "Meteorological (u, v) wind vectors <-> speed & from-compass degrees": "std-wind-vector-u-v-speed-dir",
  "Invalid OGC polygons (unclosed/bowtie/winding) repaired cleanly": "std-wkt-topology-ring-repair",
  "IC power watts, T_j max & ambient C to required max heatsink R_th (C/W)": "thermal-heatsink-budget"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
