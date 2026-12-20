#!/usr/bin/env python3
"""Clean-room independent verifier for onet-10600-write-specified-flight-records-flight."""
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
  "onet-10600-write-specified-flight-records-flight": "onet-10600-write-specified-flight-records-flight",
  "onet-10624-receive-post-weather-flight-plan": "onet-10624-receive-post-weather-flight-plan",
  "onet-10625-maintain-flight-event-logs-air": "onet-10625-maintain-flight-event-logs-air",
  "onet-10636-check-vehicles-mechanical-safety-emergency": "onet-10636-check-vehicles-mechanical-safety-emergency",
  "onet-10637-maintain-logs-working-hours-vehicle": "onet-10637-maintain-logs-working-hours-vehicle",
  "onet-10643-read-bills-lading-assignment-details": "onet-10643-read-bills-lading-assignment-details",
  "onet-10644-report-vehicle-defects-accidents-traffic": "onet-10644-report-vehicle-defects-accidents-traffic",
  "onet-10732-prepare-maintain-detailed-repair-inspection": "onet-10732-prepare-maintain-detailed-repair-inspection",
  "onet-10734-examine-maintenance-records-flight-logs": "onet-10734-examine-maintenance-records-flight-logs",
  "onet-10741-approve-deny-issuance-certificates-airworthiness": "onet-10741-approve-deny-issuance-certificates-airworthiness",
  "onet-10742-analyze-training-programs-conduct-oral": "onet-10742-analyze-training-programs-conduct-oral",
  "onet-11285-prepare-records-shipment-certified-mail": "onet-11285-prepare-records-shipment-certified-mail",
  "onet-1148-monitor-shipments-goods-come-time": "onet-1148-monitor-shipments-goods-come-time",
  "onet-1150-evaluate-monitor-contract-performance-compliance": "onet-1150-evaluate-monitor-contract-performance-compliance",
  "onet-1153-study-sales-records-inventory-levels": "onet-1153-study-sales-records-inventory-levels",
  "onet-1157-write-review-product-specifications-maintaining": "onet-1157-write-review-product-specifications-maintaining",
  "onet-1158-monitor-changes-affecting-supply-demand": "onet-1158-monitor-changes-affecting-supply-demand",
  "onet-12746-analyze-factors-weather-reports-fuel": "onet-12746-analyze-factors-weather-reports-fuel",
  "onet-12748-review-records-reports-clarity-completeness": "onet-12748-review-records-reports-clarity-completeness",
  "onet-12749-complete-daily-activity-reports-keep": "onet-12749-complete-daily-activity-reports-keep"
}
REQ_FIELDS = {
  "onet-10600-write-specified-flight-records-flight": [
    "flt_min",
    "fuel_kg",
    "max_kg",
    "alt_fl"
  ],
  "onet-10624-receive-post-weather-flight-plan": [
    "legs",
    "posted_l",
    "wx_ok",
    "delay_m"
  ],
  "onet-10625-maintain-flight-event-logs-air": [
    "flights",
    "logged_f",
    "crew_hrs",
    "max_hrs"
  ],
  "onet-10636-check-vehicles-mechanical-safety-emergency": [
    "items",
    "pass_it",
    "emerg_ok",
    "crit_def"
  ],
  "onet-10637-maintain-logs-working-hours-vehicle": [
    "drv_hrs",
    "cap_hrs",
    "svc_done",
    "svc_due"
  ],
  "onet-10643-read-bills-lading-assignment-details": [
    "pkgs",
    "wt_kg",
    "cap_kg",
    "stops_n"
  ],
  "onet-10644-report-vehicle-defects-accidents-traffic": [
    "units",
    "def_cnt",
    "crit_cnt",
    "rpt_ok"
  ],
  "onet-10732-prepare-maintain-detailed-repair-inspection": [
    "orders",
    "closed_o",
    "sign_ok",
    "open_def"
  ],
  "onet-10734-examine-maintenance-records-flight-logs": [
    "entries",
    "verified",
    "gap_cnt",
    "ad_ok"
  ],
  "onet-10741-approve-deny-issuance-certificates-airworthiness": [
    "checks",
    "pass_chk",
    "open_mel",
    "age_days"
  ],
  "onet-10742-analyze-training-programs-conduct-oral": [
    "trainees",
    "oral_ok",
    "writ_ok",
    "min_bps"
  ],
  "onet-11285-prepare-records-shipment-certified-mail": [
    "pieces",
    "track_ok",
    "ret_rcpt",
    "fee_cts"
  ],
  "onet-1148-monitor-shipments-goods-come-time": [
    "ships",
    "on_time",
    "late_c",
    "undeliv"
  ],
  "onet-1150-evaluate-monitor-contract-performance-compliance": [
    "slas",
    "met_sla",
    "pen_cts",
    "cap_cts"
  ],
  "onet-1153-study-sales-records-inventory-levels": [
    "stock_u",
    "daily_u",
    "reorder",
    "lead_d"
  ],
  "onet-1157-write-review-product-specifications-maintaining": [
    "specs",
    "rev_ok",
    "appr_ok",
    "open_chg"
  ],
  "onet-1158-monitor-changes-affecting-supply-demand": [
    "supply_u",
    "demand_u",
    "cur_cts",
    "base_cts"
  ],
  "onet-12746-analyze-factors-weather-reports-fuel": [
    "dist_nm",
    "burn_nm",
    "fuel_kg",
    "res_kg"
  ],
  "onet-12748-review-records-reports-clarity-completeness": [
    "recs",
    "clear_r",
    "comp_r",
    "err_cnt"
  ],
  "onet-12749-complete-daily-activity-reports-keep": [
    "msgs",
    "logged_m",
    "ack_m",
    "shift_h"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-10600-write-specified-flight-records-flight": [
    "alt_fl",
    "flt_min",
    "fuel_kg",
    "max_kg"
  ],
  "onet-10624-receive-post-weather-flight-plan": [
    "delay_m",
    "legs",
    "posted_l",
    "wx_ok"
  ],
  "onet-10625-maintain-flight-event-logs-air": [
    "crew_hrs",
    "flights",
    "logged_f",
    "max_hrs"
  ],
  "onet-10636-check-vehicles-mechanical-safety-emergency": [
    "crit_def",
    "emerg_ok",
    "items",
    "pass_it"
  ],
  "onet-10637-maintain-logs-working-hours-vehicle": [
    "cap_hrs",
    "drv_hrs",
    "svc_done",
    "svc_due"
  ],
  "onet-10643-read-bills-lading-assignment-details": [
    "cap_kg",
    "pkgs",
    "stops_n",
    "wt_kg"
  ],
  "onet-10644-report-vehicle-defects-accidents-traffic": [
    "crit_cnt",
    "def_cnt",
    "rpt_ok",
    "units"
  ],
  "onet-10732-prepare-maintain-detailed-repair-inspection": [
    "closed_o",
    "open_def",
    "orders",
    "sign_ok"
  ],
  "onet-10734-examine-maintenance-records-flight-logs": [
    "ad_ok",
    "entries",
    "gap_cnt",
    "verified"
  ],
  "onet-10741-approve-deny-issuance-certificates-airworthiness": [
    "age_days",
    "checks",
    "open_mel",
    "pass_chk"
  ],
  "onet-10742-analyze-training-programs-conduct-oral": [
    "min_bps",
    "oral_ok",
    "trainees",
    "writ_ok"
  ],
  "onet-11285-prepare-records-shipment-certified-mail": [
    "fee_cts",
    "pieces",
    "ret_rcpt",
    "track_ok"
  ],
  "onet-1148-monitor-shipments-goods-come-time": [
    "late_c",
    "on_time",
    "ships",
    "undeliv"
  ],
  "onet-1150-evaluate-monitor-contract-performance-compliance": [
    "cap_cts",
    "met_sla",
    "pen_cts",
    "slas"
  ],
  "onet-1153-study-sales-records-inventory-levels": [
    "daily_u",
    "lead_d",
    "reorder",
    "stock_u"
  ],
  "onet-1157-write-review-product-specifications-maintaining": [
    "appr_ok",
    "open_chg",
    "rev_ok",
    "specs"
  ],
  "onet-1158-monitor-changes-affecting-supply-demand": [
    "base_cts",
    "cur_cts",
    "demand_u",
    "supply_u"
  ],
  "onet-12746-analyze-factors-weather-reports-fuel": [
    "burn_nm",
    "dist_nm",
    "fuel_kg",
    "res_kg"
  ],
  "onet-12748-review-records-reports-clarity-completeness": [
    "clear_r",
    "comp_r",
    "err_cnt",
    "recs"
  ],
  "onet-12749-complete-daily-activity-reports-keep": [
    "ack_m",
    "logged_m",
    "msgs",
    "shift_h"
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

    def fn_check_flr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["flt_min"], 1, 1440)
        f = u.int_in(d["fuel_kg"], 1, 500000)
        x = u.int_in(d["max_kg"], 1, 500000)
        a = u.int_in(d["alt_fl"], 10, 600)
        if any(v is None for v in (m, f, x, a)):
            return u.inv(tid, "bad_input")
        rate = rhe(f * 60, m)
        ov = f - x if f > x else 0
        res = {"task_id": tid, "status": "valid"}
        res["burn_kg_hr"] = rate
        res["fuel_excess"] = ov
        res["within_plan"] = (f <= x) and (a <= 450)
        return res

    def fn_check_wxp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["legs"], 1, 500)
        p = u.int_in(d["posted_l"], 0, 500)
        w = u.int_in(d["wx_ok"], 0, 500)
        dy = u.int_in(d["delay_m"], 0, 1440)
        if any(v is None for v in (l, p, w, dy)) or p > l or w > l:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, l)
        rw = rhe(w * 10000, l)
        out = {"task_id": tid, "status": "valid"}
        out["post_bps"] = rp
        out["wx_bps"] = rw
        out["dispatch_ok"] = (p == l) and (w == l) and (dy <= 15)
        return out

    def fn_check_crw(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flights"], 1, 5000)
        l = u.int_in(d["logged_f"], 0, 5000)
        c = u.int_in(d["crew_hrs"], 0, 1000)
        m = u.int_in(d["max_hrs"], 1, 1000)
        if any(v is None for v in (f, l, c, m)) or l > f:
            return u.inv(tid, "bad_input")
        rate = rhe(l * 10000, f)
        ex = c - m if c > m else 0
        res = {"task_id": tid, "status": "valid"}
        res["log_bps"] = rate
        res["hrs_excess"] = ex
        res["crew_legal"] = (l == f) and (c <= m)
        return res

    def fn_check_vch(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["items"], 1, 5000)
        p = u.int_in(d["pass_it"], 0, 5000)
        e = u.int_in(d["emerg_ok"], 0, 500)
        c = u.int_in(d["crit_def"], 0, 5000)
        if any(v is None for v in (n, p, e, c)) or p > n or c > n - p:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, n)
        bad = n - p
        out = {"task_id": tid, "status": "valid"}
        out["pass_bps"] = rate
        out["fail_items"] = bad
        out["road_safe"] = (bad == 0) and (c == 0) and (e >= 3)
        return out

    def fn_check_hlg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["drv_hrs"], 0, 200)
        c = u.int_in(d["cap_hrs"], 1, 200)
        s = u.int_in(d["svc_done"], 0, 500)
        du = u.int_in(d["svc_due"], 1, 500)
        if any(v is None for v in (h, c, s, du)) or s > du:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, du)
        ex = h - c if h > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["svc_bps"] = rate
        res["hrs_over"] = ex
        res["hos_ok"] = (h <= c) and (s == du)
        return res

    CHECK_FNS = {
        "onet-10600-write-specified-flight-records-flight": fn_check_flr,
        "onet-10624-receive-post-weather-flight-plan": fn_check_wxp,
        "onet-10625-maintain-flight-event-logs-air": fn_check_crw,
        "onet-10636-check-vehicles-mechanical-safety-emergency": fn_check_vch,
        "onet-10637-maintain-logs-working-hours-vehicle": fn_check_hlg,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_bol(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pkgs"], 1, 50000)
        w = u.int_in(d["wt_kg"], 1, 100000)
        c = u.int_in(d["cap_kg"], 1, 100000)
        s = u.int_in(d["stops_n"], 1, 200)
        if any(v is None for v in (p, w, c, s)):
            return u.inv(tid, "bad_input")
        rate = rhe(w * 10000, c)
        ex = w - c if w > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["util_bps"] = rate
        res["over_kg"] = ex
        res["load_legal"] = w <= c
        return res

    def fn_check_vdf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["units"], 1, 50000)
        df = u.int_in(d["def_cnt"], 0, 50000)
        c = u.int_in(d["crit_cnt"], 0, 50000)
        r = u.int_in(d["rpt_ok"], 0, 50000)
        if any(v is None for v in (n, df, c, r)) or c > df or r > df:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, df) if df else 10000
        gap = df - r
        out = {"task_id": tid, "status": "valid"}
        out["unreported"] = gap
        out["rpt_bps"] = rate
        out["fleet_clear"] = (c == 0) and (gap == 0)
        return out

    def fn_check_rpi(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["orders"], 1, 50000)
        c = u.int_in(d["closed_o"], 0, 50000)
        s = u.int_in(d["sign_ok"], 0, 50000)
        x = u.int_in(d["open_def"], 0, 50000)
        if any(v is None for v in (o, c, s, x)) or c > o or s > c:
            return u.inv(tid, "bad_input")
        rc = rhe(c * 10000, o)
        rs = rhe(s * 10000, o)
        res = {"task_id": tid, "status": "valid"}
        res["close_bps"] = rc
        res["sign_bps"] = rs
        res["audit_pass"] = (s == o) and (x == 0)
        return res

    def fn_check_mlg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["entries"], 1, 100000)
        v = u.int_in(d["verified"], 0, 100000)
        g = u.int_in(d["gap_cnt"], 0, 50000)
        a = u.int_in(d["ad_ok"], 0, 100000)
        if any(x is None for x in (e, v, g, a)) or v > e or a > e:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, e)
        rem = e - v
        out = {"task_id": tid, "status": "valid"}
        out["ver_bps"] = rate
        out["unverified"] = rem
        out["log_valid"] = (rem == 0) and (g == 0) and (a == e)
        return out

    def fn_check_air(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["checks"], 1, 5000)
        p = u.int_in(d["pass_chk"], 0, 5000)
        m = u.int_in(d["open_mel"], 0, 500)
        a = u.int_in(d["age_days"], 0, 3650)
        if any(v is None for v in (c, p, m, a)) or p > c:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, c)
        gap = c - p
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rate
        res["fail_chk"] = gap
        res["approve_cert"] = (gap == 0) and (m == 0) and (a <= 365)
        return res

    CHECK_FNS = {
        "onet-10643-read-bills-lading-assignment-details": fn_check_bol,
        "onet-10644-report-vehicle-defects-accidents-traffic": fn_check_vdf,
        "onet-10732-prepare-maintain-detailed-repair-inspection": fn_check_rpi,
        "onet-10734-examine-maintenance-records-flight-logs": fn_check_mlg,
        "onet-10741-approve-deny-issuance-certificates-airworthiness": fn_check_air,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_tex(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["trainees"], 1, 5000)
        o = u.int_in(d["oral_ok"], 0, 5000)
        w = u.int_in(d["writ_ok"], 0, 5000)
        m = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (t, o, w, m)) or o > t or w > t:
            return u.inv(tid, "bad_input")
        ro = rhe(o * 10000, t)
        rw = rhe(w * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["oral_bps"] = ro
        res["writ_bps"] = rw
        res["prog_pass"] = (ro >= m) and (rw >= m)
        return res

    def fn_check_cml(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pieces"], 1, 50000)
        t = u.int_in(d["track_ok"], 0, 50000)
        r = u.int_in(d["ret_rcpt"], 0, 50000)
        f = u.int_in(d["fee_cts"], 1, 100000)
        if any(v is None for v in (p, t, r, f)) or t > p or r > p:
            return u.inv(tid, "bad_input")
        cost = f * p
        rate = rhe(t * 10000, p)
        out = {"task_id": tid, "status": "valid"}
        out["total_cts"] = cost
        out["track_bps"] = rate
        out["batch_ok"] = (t == p) and (r == p)
        return out

    def fn_check_shm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["ships"], 1, 100000)
        o = u.int_in(d["on_time"], 0, 100000)
        l = u.int_in(d["late_c"], 0, 100000)
        x = u.int_in(d["undeliv"], 0, 100000)
        if any(v is None for v in (s, o, l, x)) or o + l + x != s:
            return u.inv(tid, "bad_input")
        rate = rhe(o * 10000, s)
        bad = l + x
        res = {"task_id": tid, "status": "valid"}
        res["otd_bps"] = rate
        res["exceptions"] = bad
        res["sla_met"] = (rate >= 9500) and (x == 0)
        return res

    def fn_check_cpr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slas"], 1, 5000)
        m = u.int_in(d["met_sla"], 0, 5000)
        p = u.int_in(d["pen_cts"], 0, 10**9)
        c = u.int_in(d["cap_cts"], 1, 10**9)
        if any(v is None for v in (s, m, p, c)) or m > s:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, s)
        due = p if p < c else c
        out = {"task_id": tid, "status": "valid"}
        out["sla_bps"] = rate
        out["capped_pen"] = due
        out["compliant"] = (m == s) and (p == 0)
        return out

    def fn_check_siv(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stock_u"], 0, 10**7)
        r = u.int_in(d["daily_u"], 1, 10**6)
        p = u.int_in(d["reorder"], 0, 10**7)
        l = u.int_in(d["lead_d"], 1, 365)
        if any(v is None for v in (s, r, p, l)):
            return u.inv(tid, "bad_input")
        days = rhe(s * 10, r)
        cov = l * r
        res = {"task_id": tid, "status": "valid"}
        res["dos_x10"] = days
        res["lead_need"] = cov
        res["trigger_po"] = (s <= p) or (s < cov)
        return res

    CHECK_FNS = {
        "onet-10742-analyze-training-programs-conduct-oral": fn_check_tex,
        "onet-11285-prepare-records-shipment-certified-mail": fn_check_cml,
        "onet-1148-monitor-shipments-goods-come-time": fn_check_shm,
        "onet-1150-evaluate-monitor-contract-performance-compliance": fn_check_cpr,
        "onet-1153-study-sales-records-inventory-levels": fn_check_siv,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_psp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["specs"], 1, 10000)
        r = u.int_in(d["rev_ok"], 0, 10000)
        a = u.int_in(d["appr_ok"], 0, 10000)
        o = u.int_in(d["open_chg"], 0, 10000)
        if any(v is None for v in (s, r, a, o)) or r > s or a > r:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, s)
        ra = rhe(a * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["rev_bps"] = rr
        res["appr_bps"] = ra
        res["spec_ready"] = (a == s) and (o == 0)
        return res

    def fn_check_sdm(tid, d, u):
        def rhe(n, q):
            sgn = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            r = a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
            return sgn * r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["supply_u"], 0, 10**8)
        dm = u.int_in(d["demand_u"], 1, 10**8)
        c = u.int_in(d["cur_cts"], 1, 10**8)
        b = u.int_in(d["base_cts"], 1, 10**8)
        if any(v is None for v in (s, dm, c, b)):
            return u.inv(tid, "bad_input")
        net = s - dm
        pct = rhe((c - b) * 10000, b)
        out = {"task_id": tid, "status": "valid"}
        out["net_units"] = net
        out["px_chg_bps"] = pct
        out["shortage"] = dm > s
        return out

    def fn_check_art(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["dist_nm"], 1, 20000)
        b = u.int_in(d["burn_nm"], 1, 500)
        f = u.int_in(d["fuel_kg"], 1, 500000)
        r = u.int_in(d["res_kg"], 0, 200000)
        if any(v is None for v in (dt, b, f, r)):
            return u.inv(tid, "bad_input")
        need = b * dt + r
        diff = f - need
        res = {"task_id": tid, "status": "valid"}
        res["req_fuel_kg"] = need
        res["margin_kg"] = diff
        res["route_clear"] = f >= need
        return res

    def fn_check_rrev(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["recs"], 1, 50000)
        c = u.int_in(d["clear_r"], 0, 50000)
        p = u.int_in(d["comp_r"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(v is None for v in (r, c, p, e)) or c > r or p > r:
            return u.inv(tid, "bad_input")
        rc_ = rhe(c * 10000, r)
        rp = rhe(p * 10000, r)
        out = {"task_id": tid, "status": "valid"}
        out["clear_bps"] = rc_
        out["comp_bps"] = rp
        out["review_pass"] = (c == r) and (p == r) and (e == 0)
        return out

    def fn_check_dac(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["msgs"], 1, 100000)
        l = u.int_in(d["logged_m"], 0, 100000)
        a = u.int_in(d["ack_m"], 0, 100000)
        s = u.int_in(d["shift_h"], 1, 24)
        if any(v is None for v in (m, l, a, s)) or l > m or a > m:
            return u.inv(tid, "bad_input")
        rl = rhe(l * 10000, m)
        per = rhe(m * 10, s)
        res = {"task_id": tid, "status": "valid"}
        res["log_bps"] = rl
        res["msgs_hr_x10"] = per
        res["shift_clean"] = (l == m) and (a == m)
        return res

    CHECK_FNS = {
        "onet-1157-write-review-product-specifications-maintaining": fn_check_psp,
        "onet-1158-monitor-changes-affecting-supply-demand": fn_check_sdm,
        "onet-12746-analyze-factors-weather-reports-fuel": fn_check_art,
        "onet-12748-review-records-reports-clarity-completeness": fn_check_rrev,
        "onet-12749-complete-daily-activity-reports-keep": fn_check_dac,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Write specified information in flight records, such as flight times, altitudes flown, and fuel consumption": "onet-10600-write-specified-flight-records-flight",
  "Receive and post weather information and flight plan data, such as air routes or arrival and departure times": "onet-10624-receive-post-weather-flight-plan",
  "Maintain flight and event logs, air crew flying records": "onet-10625-maintain-flight-event-logs-air",
  "Check vehicles to ensure that mechanical, safety, and emergency equipment is in good working order": "onet-10636-check-vehicles-mechanical-safety-emergency",
  "Maintain logs of working hours or of vehicle service or repair status": "onet-10637-maintain-logs-working-hours-vehicle",
  "Read bills of lading to determine assignment details": "onet-10643-read-bills-lading-assignment-details",
  "Report vehicle defects, accidents, traffic violations, or damage to the vehicles": "onet-10644-report-vehicle-defects-accidents-traffic",
  "Prepare and maintain detailed repair, inspection, investigation, and certification records and reports": "onet-10732-prepare-maintain-detailed-repair-inspection",
  "Examine maintenance records and flight logs": "onet-10734-examine-maintenance-records-flight-logs",
  "Approve or deny issuance of certificates of airworthiness": "onet-10741-approve-deny-issuance-certificates-airworthiness",
  "Analyze training programs and conduct oral and written examinations to ensure the competency of persons operating": "onet-10742-analyze-training-programs-conduct-oral",
  "Prepare records for shipment by certified mail": "onet-11285-prepare-records-shipment-certified-mail",
  "Monitor shipments to ensure that goods come in on time, and resolve problems related to undelivered goods": "onet-1148-monitor-shipments-goods-come-time",
  "Evaluate and monitor contract performance to ensure compliance with contractual obligations and": "onet-1150-evaluate-monitor-contract-performance-compliance",
  "Study sales records and inventory levels of current stock": "onet-1153-study-sales-records-inventory-levels",
  "Write and review product specifications": "onet-1157-write-review-product-specifications-maintaining",
  "Monitor changes affecting supply and demand, tracking market conditions, price trends, or futures markets": "onet-1158-monitor-changes-affecting-supply-demand",
  "Analyze factors such as weather reports, fuel requirements, or maps to determine air routes": "onet-12746-analyze-factors-weather-reports-fuel",
  "Review records or reports for clarity and completeness and maintain records or reports": "onet-12748-review-records-reports-clarity-completeness",
  "Complete daily activity reports and keep records of messages from aircraft": "onet-12749-complete-daily-activity-reports-keep"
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
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
