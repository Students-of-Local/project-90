#!/usr/bin/env python3
"""Clean-room independent verifier for onet-15886-develop-maintain-freight-rate-databases."""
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
  "onet-15886-develop-maintain-freight-rate-databases": "onet-15886-develop-maintain-freight-rate-databases",
  "onet-15895-prepare-reports-logistics-performance-measures": "onet-15895-prepare-reports-logistics-performance-measures",
  "onet-15897-monitor-inventory-transactions-warehouse-faciliti": "onet-15897-monitor-inventory-transactions-warehouse-faciliti",
  "onet-15898-maintain-databases-logistics": "onet-15898-maintain-databases-logistics",
  "onet-15899-maintain-logistics-records-accordance-corporate": "onet-15899-maintain-logistics-records-accordance-corporate",
  "onet-15902-compute-reporting-metrics-time-delivery": "onet-15902-compute-reporting-metrics-time-delivery",
  "onet-15903-interpret-data-logistics-elements-availability": "onet-15903-interpret-data-logistics-elements-availability",
  "onet-15974-identify-procure-resources-implement-sustainabili": "onet-15974-identify-procure-resources-implement-sustainabili",
  "onet-16175-identify-evaluate-procure-hardware-software": "onet-16175-identify-evaluate-procure-hardware-software",
  "onet-17681-efficient-cost-effective-methods-moving": "onet-17681-efficient-cost-effective-methods-moving",
  "onet-17686-calculate-weight-volume-cost-goods": "onet-17686-calculate-weight-volume-cost-goods",
  "onet-17687-prepare-shipping-documentation-bills-lading": "onet-17687-prepare-shipping-documentation-bills-lading",
  "onet-17692-monitor-record-locations-goods-transit": "onet-17692-monitor-record-locations-goods-transit",
  "onet-17701-complete-customs-paperwork": "onet-17701-complete-customs-paperwork",
  "onet-17891-coordinate-recycling-collection-schedules-optimiz": "onet-17891-coordinate-recycling-collection-schedules-optimiz",
  "onet-17893-create-manage-recycling-operations-budgets": "onet-17893-create-manage-recycling-operations-budgets",
  "onet-17894-design-community-solid-hazardous-waste": "onet-17894-design-community-solid-hazardous-waste",
  "onet-17903-prepare-grant-applications-fund-recycling": "onet-17903-prepare-grant-applications-fund-recycling",
  "onet-17904-schedule-movement-recycling-out-storage": "onet-17904-schedule-movement-recycling-out-storage",
  "onet-17907-maintain-logs-recycling-received-shipped": "onet-17907-maintain-logs-recycling-received-shipped"
}
REQ_FIELDS = {
  "onet-15886-develop-maintain-freight-rate-databases": [
    "lanes",
    "active_r",
    "stale_r",
    "max_age_d"
  ],
  "onet-15895-prepare-reports-logistics-performance-measures": [
    "kpis",
    "met_kpi",
    "otd_bps",
    "min_otd"
  ],
  "onet-15897-monitor-inventory-transactions-warehouse-faciliti": [
    "rcpts",
    "ships_n",
    "adj_cnt",
    "err_cnt"
  ],
  "onet-15898-maintain-databases-logistics": [
    "tables",
    "synced_t",
    "dup_rows",
    "lag_min"
  ],
  "onet-15899-maintain-logistics-records-accordance-corporate": [
    "recs",
    "pol_ok",
    "ret_ok",
    "miss_sig"
  ],
  "onet-15902-compute-reporting-metrics-time-delivery": [
    "orders",
    "on_time",
    "full_ord",
    "turns_x10"
  ],
  "onet-15903-interpret-data-logistics-elements-availability": [
    "lanes",
    "avail_l",
    "cap_pct",
    "min_pct"
  ],
  "onet-15974-identify-procure-resources-implement-sustainabili": [
    "items",
    "proc_ok",
    "bud_k",
    "cap_k"
  ],
  "onet-16175-identify-evaluate-procure-hardware-software": [
    "bids",
    "eval_ok",
    "score_p",
    "min_pts"
  ],
  "onet-17681-efficient-cost-effective-methods-moving": [
    "wt_kg",
    "dist_km",
    "rate_km",
    "bud_cts"
  ],
  "onet-17686-calculate-weight-volume-cost-goods": [
    "boxes",
    "wt_kg",
    "vol_l",
    "rate_kg"
  ],
  "onet-17687-prepare-shipping-documentation-bills-lading": [
    "loads",
    "bol_ok",
    "pack_ok",
    "orig_ok"
  ],
  "onet-17692-monitor-record-locations-goods-transit": [
    "loads",
    "gps_ok",
    "delayed",
    "max_gap_m"
  ],
  "onet-17701-complete-customs-paperwork": [
    "entries",
    "hs_ok",
    "val_ok",
    "hold_cnt"
  ],
  "onet-17891-coordinate-recycling-collection-schedules-optimiz": [
    "routes",
    "done_r",
    "tons_col",
    "miss_stp"
  ],
  "onet-17893-create-manage-recycling-operations-budgets": [
    "rev_k",
    "ops_k",
    "cap_k",
    "grant_k"
  ],
  "onet-17894-design-community-solid-hazardous-waste": [
    "zones",
    "cov_z",
    "haz_ok",
    "div_bps"
  ],
  "onet-17903-prepare-grant-applications-fund-recycling": [
    "req_k",
    "match_k",
    "min_bps",
    "docs_ok"
  ],
  "onet-17904-schedule-movement-recycling-out-storage": [
    "in_tons",
    "out_tons",
    "cur_tons",
    "cap_tons"
  ],
  "onet-17907-maintain-logs-recycling-received-shipped": [
    "recv_kg",
    "ship_kg",
    "proc_kg",
    "tol_kg"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-15886-develop-maintain-freight-rate-databases": [
    "active_r",
    "lanes",
    "max_age_d",
    "stale_r"
  ],
  "onet-15895-prepare-reports-logistics-performance-measures": [
    "kpis",
    "met_kpi",
    "min_otd",
    "otd_bps"
  ],
  "onet-15897-monitor-inventory-transactions-warehouse-faciliti": [
    "adj_cnt",
    "err_cnt",
    "rcpts",
    "ships_n"
  ],
  "onet-15898-maintain-databases-logistics": [
    "dup_rows",
    "lag_min",
    "synced_t",
    "tables"
  ],
  "onet-15899-maintain-logistics-records-accordance-corporate": [
    "miss_sig",
    "pol_ok",
    "recs",
    "ret_ok"
  ],
  "onet-15902-compute-reporting-metrics-time-delivery": [
    "full_ord",
    "on_time",
    "orders",
    "turns_x10"
  ],
  "onet-15903-interpret-data-logistics-elements-availability": [
    "avail_l",
    "cap_pct",
    "lanes",
    "min_pct"
  ],
  "onet-15974-identify-procure-resources-implement-sustainabili": [
    "bud_k",
    "cap_k",
    "items",
    "proc_ok"
  ],
  "onet-16175-identify-evaluate-procure-hardware-software": [
    "bids",
    "eval_ok",
    "min_pts",
    "score_p"
  ],
  "onet-17681-efficient-cost-effective-methods-moving": [
    "bud_cts",
    "dist_km",
    "rate_km",
    "wt_kg"
  ],
  "onet-17686-calculate-weight-volume-cost-goods": [
    "boxes",
    "rate_kg",
    "vol_l",
    "wt_kg"
  ],
  "onet-17687-prepare-shipping-documentation-bills-lading": [
    "bol_ok",
    "loads",
    "orig_ok",
    "pack_ok"
  ],
  "onet-17692-monitor-record-locations-goods-transit": [
    "delayed",
    "gps_ok",
    "loads",
    "max_gap_m"
  ],
  "onet-17701-complete-customs-paperwork": [
    "entries",
    "hold_cnt",
    "hs_ok",
    "val_ok"
  ],
  "onet-17891-coordinate-recycling-collection-schedules-optimiz": [
    "done_r",
    "miss_stp",
    "routes",
    "tons_col"
  ],
  "onet-17893-create-manage-recycling-operations-budgets": [
    "cap_k",
    "grant_k",
    "ops_k",
    "rev_k"
  ],
  "onet-17894-design-community-solid-hazardous-waste": [
    "cov_z",
    "div_bps",
    "haz_ok",
    "zones"
  ],
  "onet-17903-prepare-grant-applications-fund-recycling": [
    "docs_ok",
    "match_k",
    "min_bps",
    "req_k"
  ],
  "onet-17904-schedule-movement-recycling-out-storage": [
    "cap_tons",
    "cur_tons",
    "in_tons",
    "out_tons"
  ],
  "onet-17907-maintain-logs-recycling-received-shipped": [
    "proc_kg",
    "recv_kg",
    "ship_kg",
    "tol_kg"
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

    def fn_check_fdb(tid, d, u):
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
        l = u.int_in(d["lanes"], 1, 50000)
        a = u.int_in(d["active_r"], 0, 50000)
        s = u.int_in(d["stale_r"], 0, 50000)
        m = u.int_in(d["max_age_d"], 0, 3650)
        if any(v is None for v in (l, a, s, m)) or a > l or s > a:
            return u.inv(tid, "bad_input")
        cur = a - s
        rate = rhe(cur * 10000, l)
        res = {"task_id": tid, "status": "valid"}
        res["fresh_rates"] = cur
        res["fresh_bps"] = rate
        res["db_current"] = (cur == l) and (m <= 90)
        return res

    def fn_check_lkp(tid, d, u):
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
        k = u.int_in(d["kpis"], 1, 5000)
        m = u.int_in(d["met_kpi"], 0, 5000)
        o = u.int_in(d["otd_bps"], 0, 10000)
        mn = u.int_in(d["min_otd"], 1, 10000)
        if any(v is None for v in (k, m, o, mn)) or m > k:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, k)
        short = mn - o if mn > o else 0
        out = {"task_id": tid, "status": "valid"}
        out["kpi_bps"] = rate
        out["otd_gap"] = short
        out["kpi_green"] = (m == k) and (o >= mn)
        return out

    def fn_check_wht(tid, d, u):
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
        r = u.int_in(d["rcpts"], 0, 500000)
        s = u.int_in(d["ships_n"], 0, 500000)
        a = u.int_in(d["adj_cnt"], 0, 100000)
        e = u.int_in(d["err_cnt"], 0, 100000)
        if any(v is None for v in (r, s, a, e)):
            return u.inv(tid, "bad_input")
        sm = r + s + a
        if sm == 0 or e > sm:
            return u.inv(tid, "bad_input")
        rate = rhe(e * 10000, sm)
        res = {"task_id": tid, "status": "valid"}
        res["total_txns"] = sm
        res["err_bps"] = rate
        res["wh_clean"] = e == 0
        return res

    def fn_check_lgd(tid, d, u):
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
        t = u.int_in(d["tables"], 1, 5000)
        s = u.int_in(d["synced_t"], 0, 5000)
        p = u.int_in(d["dup_rows"], 0, 100000)
        l = u.int_in(d["lag_min"], 0, 10080)
        if any(v is None for v in (t, s, p, l)) or s > t:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, t)
        rem = t - s
        out = {"task_id": tid, "status": "valid"}
        out["sync_bps"] = rate
        out["unsynced"] = rem
        out["db_healthy"] = (rem == 0) and (p == 0) and (l <= 15)
        return out

    def fn_check_pol(tid, d, u):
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
        r = u.int_in(d["recs"], 1, 100000)
        p = u.int_in(d["pol_ok"], 0, 100000)
        t = u.int_in(d["ret_ok"], 0, 100000)
        m = u.int_in(d["miss_sig"], 0, 100000)
        if any(v is None for v in (r, p, t, m)) or max(p, t, m) > r:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, r)
        rt = rhe(t * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["pol_bps"] = rp
        res["ret_bps"] = rt
        res["policy_pass"] = (p == r) and (t == r) and (m == 0)
        return res

    CHECK_FNS = {
        "onet-15886-develop-maintain-freight-rate-databases": fn_check_fdb,
        "onet-15895-prepare-reports-logistics-performance-measures": fn_check_lkp,
        "onet-15897-monitor-inventory-transactions-warehouse-faciliti": fn_check_wht,
        "onet-15898-maintain-databases-logistics": fn_check_lgd,
        "onet-15899-maintain-logistics-records-accordance-corporate": fn_check_pol,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_otm(tid, d, u):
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
        n = u.int_in(d["orders"], 1, 500000)
        o = u.int_in(d["on_time"], 0, 500000)
        f = u.int_in(d["full_ord"], 0, 500000)
        t = u.int_in(d["turns_x10"], 1, 5000)
        if any(v is None for v in (n, o, f, t)) or o > n or f > n:
            return u.inv(tid, "bad_input")
        ro = rhe(o * 10000, n)
        rf = rhe(f * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["otd_bps"] = ro
        res["fill_bps"] = rf
        res["otif_ok"] = (ro >= 9500) and (rf >= 9500) and (t >= 60)
        return res

    def fn_check_avl(tid, d, u):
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
        l = u.int_in(d["lanes"], 1, 5000)
        a = u.int_in(d["avail_l"], 0, 5000)
        c = u.int_in(d["cap_pct"], 0, 100)
        m = u.int_in(d["min_pct"], 1, 100)
        if any(v is None for v in (l, a, c, m)) or a > l:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, l)
        short = m - c if m > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["avail_bps"] = rate
        out["cap_gap"] = short
        out["net_ready"] = (a == l) and (c >= m)
        return out

    def fn_check_sus(tid, d, u):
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
        i = u.int_in(d["items"], 1, 10000)
        p = u.int_in(d["proc_ok"], 0, 10000)
        b = u.int_in(d["bud_k"], 1, 10**7)
        c = u.int_in(d["cap_k"], 1, 10**7)
        if any(v is None for v in (i, p, b, c)) or p > i:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, i)
        ex = b - c if b > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["proc_bps"] = rate
        res["over_k"] = ex
        res["proj_go"] = (p == i) and (b <= c)
        return res

    def fn_check_mhw(tid, d, u):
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
        b = u.int_in(d["bids"], 1, 500)
        e = u.int_in(d["eval_ok"], 0, 500)
        s = u.int_in(d["score_p"], 0, 1000)
        m = u.int_in(d["min_pts"], 1, 1000)
        if any(v is None for v in (b, e, s, m)) or e > b:
            return u.inv(tid, "bad_input")
        rate = rhe(e * 10000, b)
        diff = s - m
        out = {"task_id": tid, "status": "valid"}
        out["eval_bps"] = rate
        out["pt_margin"] = diff
        out["award_ok"] = (e == b) and (s >= m)
        return out

    def fn_check_mov(tid, d, u):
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
        w = u.int_in(d["wt_kg"], 1, 100000)
        dt = u.int_in(d["dist_km"], 1, 20000)
        r = u.int_in(d["rate_km"], 1, 10000)
        b = u.int_in(d["bud_cts"], 1, 10**10)
        if any(v is None for v in (w, dt, r, b)):
            return u.inv(tid, "bad_input")
        tot = r * dt
        unit = rhe(tot, w)
        res = {"task_id": tid, "status": "valid"}
        res["move_cts"] = tot
        res["cts_per_kg"] = unit
        res["in_budget"] = tot <= b
        return res

    CHECK_FNS = {
        "onet-15902-compute-reporting-metrics-time-delivery": fn_check_otm,
        "onet-15903-interpret-data-logistics-elements-availability": fn_check_avl,
        "onet-15974-identify-procure-resources-implement-sustainabili": fn_check_sus,
        "onet-16175-identify-evaluate-procure-hardware-software": fn_check_mhw,
        "onet-17681-efficient-cost-effective-methods-moving": fn_check_mov,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_wvc(tid, d, u):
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
        b = u.int_in(d["boxes"], 1, 50000)
        w = u.int_in(d["wt_kg"], 1, 5000)
        v = u.int_in(d["vol_l"], 1, 5000)
        r = u.int_in(d["rate_kg"], 1, 100000)
        if any(x is None for x in (b, w, v, r)):
            return u.inv(tid, "bad_input")
        act = w * b
        vol = v * b
        dw = rhe(vol, 5)
        bill = act if act >= dw else dw
        res = {"task_id": tid, "status": "valid"}
        res["chg_kg"] = bill
        res["total_vol_l"] = vol
        res["cost_cts"] = bill * r
        return res

    def fn_check_sdo(tid, d, u):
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
        l = u.int_in(d["loads"], 1, 50000)
        b = u.int_in(d["bol_ok"], 0, 50000)
        p = u.int_in(d["pack_ok"], 0, 50000)
        o = u.int_in(d["orig_ok"], 0, 50000)
        if any(v is None for v in (l, b, p, o)) or max(b, p, o) > l:
            return u.inv(tid, "bad_input")
        sm = b + p + o
        rate = rhe(sm * 10000, 3 * l)
        miss_c = (l - b) + (l - p) + (l - o)
        out = {"task_id": tid, "status": "valid"}
        out["doc_bps"] = rate
        out["doc_gaps"] = miss_c
        out["ready_ship"] = miss_c == 0
        return out

    def fn_check_tlc(tid, d, u):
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
        l = u.int_in(d["loads"], 1, 50000)
        g = u.int_in(d["gps_ok"], 0, 50000)
        dl = u.int_in(d["delayed"], 0, 50000)
        m = u.int_in(d["max_gap_m"], 0, 1440)
        if any(v is None for v in (l, g, dl, m)) or g > l or dl > l:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, l)
        gap = l - g
        res = {"task_id": tid, "status": "valid"}
        res["gps_bps"] = rate
        res["blind_loads"] = gap
        res["track_ok"] = (gap == 0) and (dl == 0) and (m <= 30)
        return res

    def fn_check_cpa(tid, d, u):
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
        e = u.int_in(d["entries"], 1, 50000)
        h = u.int_in(d["hs_ok"], 0, 50000)
        v = u.int_in(d["val_ok"], 0, 50000)
        c = u.int_in(d["hold_cnt"], 0, 50000)
        if any(x is None for x in (e, h, v, c)) or max(h, v, c) > e:
            return u.inv(tid, "bad_input")
        rh = rhe(h * 10000, e)
        rv = rhe(v * 10000, e)
        out = {"task_id": tid, "status": "valid"}
        out["hs_bps"] = rh
        out["val_bps"] = rv
        out["cleared"] = (h == e) and (v == e) and (c == 0)
        return out

    def fn_check_rsc(tid, d, u):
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
        r = u.int_in(d["routes"], 1, 5000)
        dn = u.int_in(d["done_r"], 0, 5000)
        t = u.int_in(d["tons_col"], 0, 100000)
        m = u.int_in(d["miss_stp"], 0, 50000)
        if any(v is None for v in (r, dn, t, m)) or dn > r:
            return u.inv(tid, "bad_input")
        rate = rhe(dn * 10000, r)
        per = rhe(t * 100, dn) if dn else 0
        res = {"task_id": tid, "status": "valid"}
        res["done_bps"] = rate
        res["tons_rt_x100"] = per
        res["sched_ok"] = (dn == r) and (m == 0)
        return res

    CHECK_FNS = {
        "onet-17686-calculate-weight-volume-cost-goods": fn_check_wvc,
        "onet-17687-prepare-shipping-documentation-bills-lading": fn_check_sdo,
        "onet-17692-monitor-record-locations-goods-transit": fn_check_tlc,
        "onet-17701-complete-customs-paperwork": fn_check_cpa,
        "onet-17891-coordinate-recycling-collection-schedules-optimiz": fn_check_rsc,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_rbu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rev_k"], 0, 10**7)
        o = u.int_in(d["ops_k"], 1, 10**7)
        c = u.int_in(d["cap_k"], 0, 10**7)
        g = u.int_in(d["grant_k"], 0, 10**7)
        if any(v is None for v in (r, o, c, g)):
            return u.inv(tid, "bad_input")
        cost = o + c
        net = (r + g) - cost
        res = {"task_id": tid, "status": "valid"}
        res["total_spend_k"] = cost
        res["net_bal_k"] = net
        res["funded"] = (r + g) >= cost
        return res

    def fn_check_wst(tid, d, u):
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
        z = u.int_in(d["zones"], 1, 1000)
        c = u.int_in(d["cov_z"], 0, 1000)
        h = u.int_in(d["haz_ok"], 0, 1000)
        dv = u.int_in(d["div_bps"], 0, 10000)
        if any(v is None for v in (z, c, h, dv)) or c > z or h > z:
            return u.inv(tid, "bad_input")
        rc = rhe(c * 10000, z)
        rh = rhe(h * 10000, z)
        out = {"task_id": tid, "status": "valid"}
        out["cov_bps"] = rc
        out["haz_bps"] = rh
        out["prog_ok"] = (c == z) and (h == z) and (dv >= 4000)
        return out

    def fn_check_rgt(tid, d, u):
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
        r = u.int_in(d["req_k"], 1, 10**7)
        m = u.int_in(d["match_k"], 0, 10**7)
        mn = u.int_in(d["min_bps"], 0, 10000)
        dc = u.int_in(d["docs_ok"], 0, 50)
        if any(v is None for v in (r, m, mn, dc)):
            return u.inv(tid, "bad_input")
        sm = r + m
        rate = rhe(m * 10000, sm)
        res = {"task_id": tid, "status": "valid"}
        res["proj_tot_k"] = sm
        res["match_bps"] = rate
        res["eligible"] = (rate >= mn) and (dc >= 5)
        return res

    def fn_check_rst(tid, d, u):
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
        i = u.int_in(d["in_tons"], 0, 100000)
        o = u.int_in(d["out_tons"], 0, 100000)
        c = u.int_in(d["cur_tons"], 0, 200000)
        cp = u.int_in(d["cap_tons"], 1, 200000)
        if any(v is None for v in (i, o, c, cp)) or o > c + i:
            return u.inv(tid, "bad_input")
        fin = c + i - o
        rate = rhe(fin * 10000, cp)
        out = {"task_id": tid, "status": "valid"}
        out["end_tons"] = fin
        out["util_bps"] = rate
        out["in_cap"] = fin <= cp
        return out

    def fn_check_rlg(tid, d, u):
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
        r = u.int_in(d["recv_kg"], 1, 10**7)
        s = u.int_in(d["ship_kg"], 0, 10**7)
        p = u.int_in(d["proc_kg"], 0, 10**7)
        t = u.int_in(d["tol_kg"], 0, 100000)
        if any(v is None for v in (r, s, p, t)):
            return u.inv(tid, "bad_input")
        rem = r - s - p
        gap = rem if rem >= 0 else -rem
        rate = rhe(s * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["bal_diff_kg"] = gap
        res["ship_bps"] = rate
        res["log_tied"] = gap <= t
        return res

    CHECK_FNS = {
        "onet-17893-create-manage-recycling-operations-budgets": fn_check_rbu,
        "onet-17894-design-community-solid-hazardous-waste": fn_check_wst,
        "onet-17903-prepare-grant-applications-fund-recycling": fn_check_rgt,
        "onet-17904-schedule-movement-recycling-out-storage": fn_check_rst,
        "onet-17907-maintain-logs-recycling-received-shipped": fn_check_rlg,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Develop or maintain freight rate databases for use by supply chain departments": "onet-15886-develop-maintain-freight-rate-databases",
  "Prepare reports on logistics performance measures": "onet-15895-prepare-reports-logistics-performance-measures",
  "Monitor inventory transactions at warehouse facilities to assess receiving, storage, shipping": "onet-15897-monitor-inventory-transactions-warehouse-faciliti",
  "Maintain databases of logistics information": "onet-15898-maintain-databases-logistics",
  "Maintain logistics records in accordance with corporate policies": "onet-15899-maintain-logistics-records-accordance-corporate",
  "Compute reporting metrics, such as on-time delivery rates, order fulfillment rates, or inventory turns": "onet-15902-compute-reporting-metrics-time-delivery",
  "Interpret data on logistics elements": "onet-15903-interpret-data-logistics-elements-availability",
  "Identify or procure needed resources to implement sustainability programs or projects": "onet-15974-identify-procure-resources-implement-sustainabili",
  "Identify, evaluate, or procure hardware or software for implementing online marketing campaigns": "onet-16175-identify-evaluate-procure-hardware-software",
  "Determine efficient and cost-effective methods of moving goods from one location to another": "onet-17681-efficient-cost-effective-methods-moving",
  "Calculate weight, volume, or cost of goods to be moved": "onet-17686-calculate-weight-volume-cost-goods",
  "Prepare shipping documentation, such as bills of lading, packing lists, dock receipts, or certificates of origin": "onet-17687-prepare-shipping-documentation-bills-lading",
  "Monitor or record locations of goods in transit": "onet-17692-monitor-record-locations-goods-transit",
  "Complete customs paperwork": "onet-17701-complete-customs-paperwork",
  "Coordinate recycling collection schedules to optimize service and efficiency": "onet-17891-coordinate-recycling-collection-schedules-optimiz",
  "Create or manage recycling operations budgets": "onet-17893-create-manage-recycling-operations-budgets",
  "Design community solid and hazardous waste management programs": "onet-17894-design-community-solid-hazardous-waste",
  "Prepare grant applications to fund recycling programs or program enhancements": "onet-17903-prepare-grant-applications-fund-recycling",
  "Schedule movement of recycling materials into and out of storage areas": "onet-17904-schedule-movement-recycling-out-storage",
  "Maintain logs of recycling materials received or shipped to processing companies": "onet-17907-maintain-logs-recycling-received-shipped"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
