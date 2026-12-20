#!/usr/bin/env python3
"""Deterministic renderer for onet-15886-develop-maintain-freight-rate-databases."""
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

    def fn_render_fdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lanes"], 1, 50000)
        ar = u.int_in(d["active_r"], 0, 50000)
        sr = u.int_in(d["stale_r"], 0, 50000)
        ma = u.int_in(d["max_age_d"], 0, 3650)
        if None in (ln, ar, sr, ma) or ar > ln or sr > ar:
            return u.inv(tid, "bad_input")
        fresh = ar - sr
        fbps = u.div_he(fresh * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "fresh_rates": fresh,
            "fresh_bps": fbps,
            "db_current": fresh == ln and ma <= 90,
        }

    def fn_render_lkp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kp = u.int_in(d["kpis"], 1, 5000)
        mk = u.int_in(d["met_kpi"], 0, 5000)
        ob = u.int_in(d["otd_bps"], 0, 10000)
        mo = u.int_in(d["min_otd"], 1, 10000)
        if None in (kp, mk, ob, mo) or mk > kp:
            return u.inv(tid, "bad_input")
        kbps = u.div_he(mk * 10000, kp)
        gap = max(0, mo - ob)
        return {
            "task_id": tid,
            "status": "valid",
            "kpi_bps": kbps,
            "otd_gap": gap,
            "kpi_green": mk == kp and gap == 0,
        }

    def fn_render_wht(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rcpts"], 0, 500000)
        sh = u.int_in(d["ships_n"], 0, 500000)
        aj = u.int_in(d["adj_cnt"], 0, 100000)
        er = u.int_in(d["err_cnt"], 0, 100000)
        if None in (rc, sh, aj, er):
            return u.inv(tid, "bad_input")
        tot = rc + sh + aj
        if er > tot or tot == 0:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(er * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_txns": tot,
            "err_bps": ebps,
            "wh_clean": er == 0,
        }

    def fn_render_lgd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tables"], 1, 5000)
        st = u.int_in(d["synced_t"], 0, 5000)
        dr = u.int_in(d["dup_rows"], 0, 100000)
        lm = u.int_in(d["lag_min"], 0, 10080)
        if None in (tb, st, dr, lm) or st > tb:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(st * 10000, tb)
        return {
            "task_id": tid,
            "status": "valid",
            "sync_bps": sbps,
            "unsynced": tb - st,
            "db_healthy": st == tb and dr == 0 and lm <= 15,
        }

    def fn_render_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["recs"], 1, 100000)
        po = u.int_in(d["pol_ok"], 0, 100000)
        ro = u.int_in(d["ret_ok"], 0, 100000)
        ms = u.int_in(d["miss_sig"], 0, 100000)
        if None in (rc, po, ro, ms) or po > rc or ro > rc or ms > rc:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(po * 10000, rc)
        rbps = u.div_he(ro * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "pol_bps": pbps,
            "ret_bps": rbps,
            "policy_pass": po == rc and ro == rc and ms == 0,
        }

    RENDER_FNS = {
        "onet-15886-develop-maintain-freight-rate-databases": fn_render_fdb,
        "onet-15895-prepare-reports-logistics-performance-measures": fn_render_lkp,
        "onet-15897-monitor-inventory-transactions-warehouse-faciliti": fn_render_wht,
        "onet-15898-maintain-databases-logistics": fn_render_lgd,
        "onet-15899-maintain-logistics-records-accordance-corporate": fn_render_pol,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_otm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 500000)
        ot = u.int_in(d["on_time"], 0, 500000)
        fo = u.int_in(d["full_ord"], 0, 500000)
        tx = u.int_in(d["turns_x10"], 1, 5000)
        if None in (od, ot, fo, tx) or ot > od or fo > od:
            return u.inv(tid, "bad_input")
        obps = u.div_he(ot * 10000, od)
        fbps = u.div_he(fo * 10000, od)
        return {
            "task_id": tid,
            "status": "valid",
            "otd_bps": obps,
            "fill_bps": fbps,
            "otif_ok": obps >= 9500 and fbps >= 9500 and tx >= 60,
        }

    def fn_render_avl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lanes"], 1, 5000)
        al = u.int_in(d["avail_l"], 0, 5000)
        cp = u.int_in(d["cap_pct"], 0, 100)
        mp = u.int_in(d["min_pct"], 1, 100)
        if None in (ln, al, cp, mp) or al > ln:
            return u.inv(tid, "bad_input")
        abps = u.div_he(al * 10000, ln)
        gap = max(0, mp - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "avail_bps": abps,
            "cap_gap": gap,
            "net_ready": al == ln and gap == 0,
        }

    def fn_render_sus(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 10000)
        po = u.int_in(d["proc_ok"], 0, 10000)
        bk = u.int_in(d["bud_k"], 1, 10**7)
        ck = u.int_in(d["cap_k"], 1, 10**7)
        if None in (it, po, bk, ck) or po > it:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(po * 10000, it)
        ov = max(0, bk - ck)
        return {
            "task_id": tid,
            "status": "valid",
            "proc_bps": pbps,
            "over_k": ov,
            "proj_go": po == it and ov == 0,
        }

    def fn_render_mhw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["bids"], 1, 500)
        eo = u.int_in(d["eval_ok"], 0, 500)
        sp = u.int_in(d["score_p"], 0, 1000)
        mp = u.int_in(d["min_pts"], 1, 1000)
        if None in (bd, eo, sp, mp) or eo > bd:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(eo * 10000, bd)
        margin = sp - mp
        return {
            "task_id": tid,
            "status": "valid",
            "eval_bps": ebps,
            "pt_margin": margin,
            "award_ok": eo == bd and margin >= 0,
        }

    def fn_render_mov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wk = u.int_in(d["wt_kg"], 1, 100000)
        dk = u.int_in(d["dist_km"], 1, 20000)
        rk = u.int_in(d["rate_km"], 1, 10000)
        bc = u.int_in(d["bud_cts"], 1, 10**10)
        if None in (wk, dk, rk, bc):
            return u.inv(tid, "bad_input")
        cost = dk * rk
        per_kg = u.div_he(cost, wk)
        return {
            "task_id": tid,
            "status": "valid",
            "move_cts": cost,
            "cts_per_kg": per_kg,
            "in_budget": cost <= bc,
        }

    RENDER_FNS = {
        "onet-15902-compute-reporting-metrics-time-delivery": fn_render_otm,
        "onet-15903-interpret-data-logistics-elements-availability": fn_render_avl,
        "onet-15974-identify-procure-resources-implement-sustainabili": fn_render_sus,
        "onet-16175-identify-evaluate-procure-hardware-software": fn_render_mhw,
        "onet-17681-efficient-cost-effective-methods-moving": fn_render_mov,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_wvc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bx = u.int_in(d["boxes"], 1, 50000)
        wt = u.int_in(d["wt_kg"], 1, 5000)
        vl = u.int_in(d["vol_l"], 1, 5000)
        rk = u.int_in(d["rate_kg"], 1, 100000)
        if None in (bx, wt, vl, rk):
            return u.inv(tid, "bad_input")
        tot_wt = bx * wt
        dim_wt = u.div_he(bx * vl, 5)
        chg_wt = max(tot_wt, dim_wt)
        return {
            "task_id": tid,
            "status": "valid",
            "chg_kg": chg_wt,
            "total_vol_l": bx * vl,
            "cost_cts": chg_wt * rk,
        }

    def fn_render_sdo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["loads"], 1, 50000)
        bo = u.int_in(d["bol_ok"], 0, 50000)
        po = u.int_in(d["pack_ok"], 0, 50000)
        oo = u.int_in(d["orig_ok"], 0, 50000)
        if None in (ld, bo, po, oo) or bo > ld or po > ld or oo > ld:
            return u.inv(tid, "bad_input")
        score = u.div_he((bo + po + oo) * 10000, 3 * ld)
        gaps = 3 * ld - bo - po - oo
        return {
            "task_id": tid,
            "status": "valid",
            "doc_bps": score,
            "doc_gaps": gaps,
            "ready_ship": gaps == 0,
        }

    def fn_render_tlc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["loads"], 1, 50000)
        go = u.int_in(d["gps_ok"], 0, 50000)
        dl = u.int_in(d["delayed"], 0, 50000)
        mg = u.int_in(d["max_gap_m"], 0, 1440)
        if None in (ld, go, dl, mg) or go > ld or dl > ld:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(go * 10000, ld)
        return {
            "task_id": tid,
            "status": "valid",
            "gps_bps": gbps,
            "blind_loads": ld - go,
            "track_ok": go == ld and dl == 0 and mg <= 30,
        }

    def fn_render_cpa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 50000)
        ho = u.int_in(d["hs_ok"], 0, 50000)
        vo = u.int_in(d["val_ok"], 0, 50000)
        hc = u.int_in(d["hold_cnt"], 0, 50000)
        if None in (en, ho, vo, hc) or ho > en or vo > en or hc > en:
            return u.inv(tid, "bad_input")
        hbps = u.div_he(ho * 10000, en)
        vbps = u.div_he(vo * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "hs_bps": hbps,
            "val_bps": vbps,
            "cleared": ho == en and vo == en and hc == 0,
        }

    def fn_render_rsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["routes"], 1, 5000)
        dr = u.int_in(d["done_r"], 0, 5000)
        tc = u.int_in(d["tons_col"], 0, 100000)
        ms = u.int_in(d["miss_stp"], 0, 50000)
        if None in (rt, dr, tc, ms) or dr > rt:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dr * 10000, rt)
        avg = u.div_he(tc * 100, dr) if dr > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "done_bps": dbps,
            "tons_rt_x100": avg,
            "sched_ok": dr == rt and ms == 0,
        }

    RENDER_FNS = {
        "onet-17686-calculate-weight-volume-cost-goods": fn_render_wvc,
        "onet-17687-prepare-shipping-documentation-bills-lading": fn_render_sdo,
        "onet-17692-monitor-record-locations-goods-transit": fn_render_tlc,
        "onet-17701-complete-customs-paperwork": fn_render_cpa,
        "onet-17891-coordinate-recycling-collection-schedules-optimiz": fn_render_rsc,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_rbu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rv = u.int_in(d["rev_k"], 0, 10**7)
        op = u.int_in(d["ops_k"], 1, 10**7)
        cp = u.int_in(d["cap_k"], 0, 10**7)
        gr = u.int_in(d["grant_k"], 0, 10**7)
        if None in (rv, op, cp, gr):
            return u.inv(tid, "bad_input")
        funds = rv + gr
        spend = op + cp
        bal = funds - spend
        return {
            "task_id": tid,
            "status": "valid",
            "total_spend_k": spend,
            "net_bal_k": bal,
            "funded": bal >= 0,
        }

    def fn_render_wst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        zn = u.int_in(d["zones"], 1, 1000)
        cz = u.int_in(d["cov_z"], 0, 1000)
        ho = u.int_in(d["haz_ok"], 0, 1000)
        db = u.int_in(d["div_bps"], 0, 10000)
        if None in (zn, cz, ho, db) or cz > zn or ho > zn:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cz * 10000, zn)
        hbps = u.div_he(ho * 10000, zn)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cbps,
            "haz_bps": hbps,
            "prog_ok": cz == zn and ho == zn and db >= 4000,
        }

    def fn_render_rgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rk = u.int_in(d["req_k"], 1, 10**7)
        mk = u.int_in(d["match_k"], 0, 10**7)
        mb = u.int_in(d["min_bps"], 0, 10000)
        do = u.int_in(d["docs_ok"], 0, 50)
        if None in (rk, mk, mb, do):
            return u.inv(tid, "bad_input")
        tot = rk + mk
        mbps = u.div_he(mk * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "proj_tot_k": tot,
            "match_bps": mbps,
            "eligible": mbps >= mb and do >= 5,
        }

    def fn_render_rst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["in_tons"], 0, 100000)
        ot = u.int_in(d["out_tons"], 0, 100000)
        ct = u.int_in(d["cur_tons"], 0, 200000)
        cp = u.int_in(d["cap_tons"], 1, 200000)
        if None in (it, ot, ct, cp) or ot > ct + it:
            return u.inv(tid, "bad_input")
        end_t = ct + it - ot
        ubps = u.div_he(end_t * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "end_tons": end_t,
            "util_bps": ubps,
            "in_cap": end_t <= cp,
        }

    def fn_render_rlg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rk = u.int_in(d["recv_kg"], 1, 10**7)
        sk = u.int_in(d["ship_kg"], 0, 10**7)
        pk = u.int_in(d["proc_kg"], 0, 10**7)
        tk = u.int_in(d["tol_kg"], 0, 100000)
        if None in (rk, sk, pk, tk):
            return u.inv(tid, "bad_input")
        diff = abs(rk - sk - pk)
        sbps = u.div_he(sk * 10000, rk)
        return {
            "task_id": tid,
            "status": "valid",
            "bal_diff_kg": diff,
            "ship_bps": sbps,
            "log_tied": diff <= tk,
        }

    RENDER_FNS = {
        "onet-17893-create-manage-recycling-operations-budgets": fn_render_rbu,
        "onet-17894-design-community-solid-hazardous-waste": fn_render_wst,
        "onet-17903-prepare-grant-applications-fund-recycling": fn_render_rgt,
        "onet-17904-schedule-movement-recycling-out-storage": fn_render_rst,
        "onet-17907-maintain-logs-recycling-received-shipped": fn_render_rlg,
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
