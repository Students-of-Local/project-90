#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21716-design-prepare-graphic-representations-geographic."""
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
  "onet-21716-design-prepare-graphic-representations-geographic": "onet-21716-design-prepare-graphic-representations-geographic",
  "onet-21717-maintain-modify-existing-geographic-gis": "onet-21717-maintain-modify-existing-geographic-gis",
  "onet-21719-perform-computer-programming-data-analysis": "onet-21719-perform-computer-programming-data-analysis",
  "onet-21720-enter-data-geographic-gis-databases": "onet-21720-enter-data-geographic-gis-databases",
  "onet-21721-review-existing-incoming-data-currency": "onet-21721-review-existing-incoming-data-currency",
  "onet-21802-write-execute-scripts-automate-tasks": "onet-21802-write-execute-scripts-automate-tasks",
  "onet-21810-design-implement-dashboard-data-visualizations": "onet-21810-design-implement-dashboard-data-visualizations",
  "onet-21811-design-implement-data-repositories-integrate": "onet-21811-design-implement-data-repositories-integrate",
  "onet-21823-analyze-manipulate-process-large-sets": "onet-21823-analyze-manipulate-process-large-sets",
  "onet-21827-compare-models-statistical-performance-metrics": "onet-21827-compare-models-statistical-performance-metrics",
  "onet-21828-create-graphs-charts-visualizations-convey": "onet-21828-create-graphs-charts-visualizations-convey",
  "onet-21830-design-surveys-opinion-polls-instruments": "onet-21830-design-surveys-opinion-polls-instruments",
  "onet-21831-identify-business-problems-management-objectives": "onet-21831-identify-business-problems-management-objectives",
  "onet-21833-identify-solutions-business-problems-budgeting": "onet-21833-identify-solutions-business-problems-budgeting",
  "onet-21837-test-validate-reformulate-models-accurate": "onet-21837-test-validate-reformulate-models-accurate",
  "onet-24015-analyze-data-premium-rates-required": "onet-24015-analyze-data-premium-rates-required",
  "onet-3474-analyze-processing-computation-needs-plan": "onet-3474-analyze-processing-computation-needs-plan",
  "onet-3501-analyze-statistical-estimate-mortality-accident": "onet-3501-analyze-statistical-estimate-mortality-accident",
  "onet-7370-perform-computations-apply-methods-numerical": "onet-7370-perform-computations-apply-methods-numerical",
  "onet-7371-develop-mathematical-statistical-models-phenomena": "onet-7371-develop-mathematical-statistical-models-phenomena"
}
REQ_FIELDS = {
  "onet-21716-design-prepare-graphic-representations-geographic": [
    "scale_den",
    "map_cm",
    "layers"
  ],
  "onet-21717-maintain-modify-existing-geographic-gis": [
    "features",
    "geom_err",
    "repaired"
  ],
  "onet-21719-perform-computer-programming-data-analysis": [
    "grid_w",
    "grid_h",
    "bands"
  ],
  "onet-21720-enter-data-geographic-gis-databases": [
    "parcels",
    "entered",
    "crs_ok"
  ],
  "onet-21721-review-existing-incoming-data-currency": [
    "age_days",
    "max_age_days",
    "meta_pct"
  ],
  "onet-21802-write-execute-scripts-automate-tasks": [
    "files_n",
    "sec_manual",
    "sec_script"
  ],
  "onet-21810-design-implement-dashboard-data-visualizations": [
    "tiles",
    "query_ms",
    "refresh_s"
  ],
  "onet-21811-design-implement-data-repositories-integrate": [
    "sources",
    "synced",
    "lag_min"
  ],
  "onet-21823-analyze-manipulate-process-large-sets": [
    "records_k",
    "workers",
    "chunk_k"
  ],
  "onet-21827-compare-models-statistical-performance-metrics": [
    "r2_a_bps",
    "r2_b_bps",
    "mae_a",
    "mae_b"
  ],
  "onet-21828-create-graphs-charts-visualizations-convey": [
    "series_n",
    "points_n",
    "width_px"
  ],
  "onet-21830-design-surveys-opinion-polls-instruments": [
    "invites",
    "responses",
    "min_resp"
  ],
  "onet-21831-identify-business-problems-management-objectives": [
    "kpi_cur",
    "kpi_tgt",
    "weight_bps"
  ],
  "onet-21833-identify-solutions-business-problems-budgeting": [
    "cost_usd",
    "benefit_usd",
    "months"
  ],
  "onet-21837-test-validate-reformulate-models-accurate": [
    "train_bps",
    "val_bps",
    "max_gap_bps"
  ],
  "onet-24015-analyze-data-premium-rates-required": [
    "exp_loss_usd",
    "load_bps",
    "reserve_usd"
  ],
  "onet-3474-analyze-processing-computation-needs-plan": [
    "jobs_hr",
    "sec_per_job",
    "cores"
  ],
  "onet-3501-analyze-statistical-estimate-mortality-accident": [
    "exposed",
    "events",
    "base_ppm"
  ],
  "onet-7370-perform-computations-apply-methods-numerical": [
    "a_x100",
    "b_x100",
    "n_steps"
  ],
  "onet-7371-develop-mathematical-statistical-models-phenomena": [
    "params_k",
    "obs_n",
    "sse_x100"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21716-design-prepare-graphic-representations-geographic": [
    "layers",
    "map_cm",
    "scale_den"
  ],
  "onet-21717-maintain-modify-existing-geographic-gis": [
    "features",
    "geom_err",
    "repaired"
  ],
  "onet-21719-perform-computer-programming-data-analysis": [
    "bands",
    "grid_h",
    "grid_w"
  ],
  "onet-21720-enter-data-geographic-gis-databases": [
    "crs_ok",
    "entered",
    "parcels"
  ],
  "onet-21721-review-existing-incoming-data-currency": [
    "age_days",
    "max_age_days",
    "meta_pct"
  ],
  "onet-21802-write-execute-scripts-automate-tasks": [
    "files_n",
    "sec_manual",
    "sec_script"
  ],
  "onet-21810-design-implement-dashboard-data-visualizations": [
    "query_ms",
    "refresh_s",
    "tiles"
  ],
  "onet-21811-design-implement-data-repositories-integrate": [
    "lag_min",
    "sources",
    "synced"
  ],
  "onet-21823-analyze-manipulate-process-large-sets": [
    "chunk_k",
    "records_k",
    "workers"
  ],
  "onet-21827-compare-models-statistical-performance-metrics": [
    "mae_a",
    "mae_b",
    "r2_a_bps",
    "r2_b_bps"
  ],
  "onet-21828-create-graphs-charts-visualizations-convey": [
    "points_n",
    "series_n",
    "width_px"
  ],
  "onet-21830-design-surveys-opinion-polls-instruments": [
    "invites",
    "min_resp",
    "responses"
  ],
  "onet-21831-identify-business-problems-management-objectives": [
    "kpi_cur",
    "kpi_tgt",
    "weight_bps"
  ],
  "onet-21833-identify-solutions-business-problems-budgeting": [
    "benefit_usd",
    "cost_usd",
    "months"
  ],
  "onet-21837-test-validate-reformulate-models-accurate": [
    "max_gap_bps",
    "train_bps",
    "val_bps"
  ],
  "onet-24015-analyze-data-premium-rates-required": [
    "exp_loss_usd",
    "load_bps",
    "reserve_usd"
  ],
  "onet-3474-analyze-processing-computation-needs-plan": [
    "cores",
    "jobs_hr",
    "sec_per_job"
  ],
  "onet-3501-analyze-statistical-estimate-mortality-accident": [
    "base_ppm",
    "events",
    "exposed"
  ],
  "onet-7370-perform-computations-apply-methods-numerical": [
    "a_x100",
    "b_x100",
    "n_steps"
  ],
  "onet-7371-develop-mathematical-statistical-models-phenomena": [
    "obs_n",
    "params_k",
    "sse_x100"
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

    def fn_check_gr(tid, d, u):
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
        s = u.int_in(d["scale_den"], 100, 10000000)
        c = u.int_in(d["map_cm"], 1, 500)
        l = u.int_in(d["layers"], 1, 100)
        if any(x is None for x in (s, c, l)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ground_m": rhe(c * s, 100),
            "cluttered": l > 12,
        }

    def fn_check_db(tid, d, u):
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
        f = u.int_in(d["features"], 1, 10000000)
        g = u.int_in(d["geom_err"], 0, 10000000)
        r = u.int_in(d["repaired"], 0, 10000000)
        if any(x is None for x in (f, g, r)) or g > f or r > g:
            return u.inv(tid, "bad_input")
        left = g - r
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_err": left,
            "valid_bps": rhe((f - left) * 10000, f),
            "topo_clean": left == 0,
        }

    def fn_check_py(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["grid_w"], 1, 100000)
        h = u.int_in(d["grid_h"], 1, 100000)
        b = u.int_in(d["bands"], 1, 64)
        if any(x is None for x in (w, h, b)):
            return u.inv(tid, "bad_input")
        area = w * h
        return {
            "task_id": tid,
            "status": "valid",
            "pixels": area,
            "samples": area * b,
            "tile_needed": area > 1000000,
        }

    def fn_check_en(tid, d, u):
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
        p = u.int_in(d["parcels"], 1, 10000000)
        e = u.int_in(d["entered"], 0, 10000000)
        c = u.int_in(d["crs_ok"], 0, 10000000)
        if any(x is None for x in (p, e, c)) or e > p or c > e:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "entered_bps": rhe(e * 10000, p),
            "crs_mismatch": e - c,
            "ingest_clean": (p == e) and (e == c),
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
        a = u.int_in(d["age_days"], 0, 10000)
        m = u.int_in(d["max_age_days"], 1, 10000)
        p = u.int_in(d["meta_pct"], 0, 100)
        if any(x is None for x in (a, m, p)):
            return u.inv(tid, "bad_input")
        ov = a - m if a > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "stale_days": ov,
            "current_ok": (a <= m) and (p >= 90),
        }

    CHECK_FNS = {
        "onet-21716-design-prepare-graphic-representations-geographic": fn_check_gr,
        "onet-21717-maintain-modify-existing-geographic-gis": fn_check_db,
        "onet-21719-perform-computer-programming-data-analysis": fn_check_py,
        "onet-21720-enter-data-geographic-gis-databases": fn_check_en,
        "onet-21721-review-existing-incoming-data-currency": fn_check_rv,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_au(tid, d, u):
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
        n = u.int_in(d["files_n"], 1, 100000)
        m = u.int_in(d["sec_manual"], 1, 86400)
        s = u.int_in(d["sec_script"], 1, 86400)
        if any(x is None for x in (n, m, s)):
            return u.inv(tid, "bad_input")
        sv = n * m - n * s
        return {
            "task_id": tid,
            "status": "valid",
            "saved_sec": sv,
            "speedup_x10": rhe(m * 10, s),
            "worthwhile": sv > 0,
        }

    def fn_check_ds(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tiles"], 1, 100)
        q = u.int_in(d["query_ms"], 1, 60000)
        r = u.int_in(d["refresh_s"], 5, 86400)
        if any(x is None for x in (t, q, r)):
            return u.inv(tid, "bad_input")
        ms = t * q
        return {
            "task_id": tid,
            "status": "valid",
            "total_load_ms": ms,
            "within_refresh": ms < 1000 * r,
            "responsive": ms <= 3000,
        }

    def fn_check_rp(tid, d, u):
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
        s = u.int_in(d["sources"], 1, 500)
        y = u.int_in(d["synced"], 0, 500)
        l = u.int_in(d["lag_min"], 0, 10080)
        if any(x is None for x in (s, y, l)) or y > s:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sync_bps": rhe(y * 10000, s),
            "unsynced": s - y,
            "fresh_repo": (s - y == 0) and (l <= 60),
        }

    def fn_check_bg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["records_k"], 1, 10000000)
        w = u.int_in(d["workers"], 1, 512)
        c = u.int_in(d["chunk_k"], 1, 100000)
        if any(x is None for x in (r, w, c)):
            return u.inv(tid, "bad_input")
        q1, rem1 = divmod(r, c)
        nc_cnt = q1 + (1 if rem1 else 0)
        q2, rem2 = divmod(nc_cnt, w)
        wv = q2 + (1 if rem2 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "chunks": nc_cnt,
            "waves": wv,
            "parallel_ok": nc_cnt >= w,
        }

    def fn_check_mc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["r2_a_bps"], 0, 10000)
        rb = u.int_in(d["r2_b_bps"], 0, 10000)
        ma = u.int_in(d["mae_a"], 1, 1000000)
        mb = u.int_in(d["mae_b"], 1, 1000000)
        if any(x is None for x in (ra, rb, ma, mb)):
            return u.inv(tid, "bad_input")
        if rb > ra and mb < ma:
            w = "model_b"
        elif ra > rb and ma < mb:
            w = "model_a"
        else:
            w = "mixed"
        return {
            "task_id": tid,
            "status": "valid",
            "r2_delta_bps": rb - ra,
            "mae_delta": mb - ma,
            "winner": w,
        }

    CHECK_FNS = {
        "onet-21802-write-execute-scripts-automate-tasks": fn_check_au,
        "onet-21810-design-implement-dashboard-data-visualizations": fn_check_ds,
        "onet-21811-design-implement-data-repositories-integrate": fn_check_rp,
        "onet-21823-analyze-manipulate-process-large-sets": fn_check_bg,
        "onet-21827-compare-models-statistical-performance-metrics": fn_check_mc,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_ch(tid, d, u):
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
        s = u.int_in(d["series_n"], 1, 50)
        p = u.int_in(d["points_n"], 2, 10000)
        w = u.int_in(d["width_px"], 200, 4096)
        if any(x is None for x in (s, p, w)):
            return u.inv(tid, "bad_input")
        den = rhe(w * 10, p)
        return {
            "task_id": tid,
            "status": "valid",
            "total_marks": s * p,
            "px_per_pt_x10": den,
            "legible": (s <= 6) and (den >= 20),
        }

    def fn_check_sv(tid, d, u):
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
        i = u.int_in(d["invites"], 1, 10000000)
        r = u.int_in(d["responses"], 0, 10000000)
        m = u.int_in(d["min_resp"], 1, 1000000)
        if any(x is None for x in (i, r, m)) or r > i:
            return u.inv(tid, "bad_input")
        gap = m - r if m > r else 0
        return {
            "task_id": tid,
            "status": "valid",
            "resp_rate_bps": rhe(r * 10000, i),
            "shortfall": gap,
            "sample_ok": r >= m,
        }

    def fn_check_bp(tid, d, u):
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
        c = u.int_in(d["kpi_cur"], 0, 1000000)
        t = u.int_in(d["kpi_tgt"], 1, 1000000)
        w = u.int_in(d["weight_bps"], 100, 10000)
        if any(x is None for x in (c, t, w)):
            return u.inv(tid, "bad_input")
        at = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "gap": t - c,
            "attain_bps": at,
            "weighted_bps": rhe(at * w, 10000),
        }

    def fn_check_sl(tid, d, u):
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
        c = u.int_in(d["cost_usd"], 1, 100000000)
        b = u.int_in(d["benefit_usd"], 0, 100000000)
        m = u.int_in(d["months"], 1, 120)
        if any(x is None for x in (c, b, m)):
            return u.inv(tid, "bad_input")
        nt = b - c
        if nt < 0:
            r_bps = -rhe((-nt) * 10000, c)
            m_net = -rhe(-nt, m)
        else:
            r_bps = rhe(nt * 10000, c)
            m_net = rhe(nt, m)
        return {
            "task_id": tid,
            "status": "valid",
            "net_usd": nt,
            "roi_bps": r_bps,
            "monthly_net_usd": m_net,
        }

    def fn_check_mv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["train_bps"], 0, 10000)
        v = u.int_in(d["val_bps"], 0, 10000)
        m = u.int_in(d["max_gap_bps"], 0, 5000)
        if any(x is None for x in (t, v, m)):
            return u.inv(tid, "bad_input")
        g = t - v
        return {
            "task_id": tid,
            "status": "valid",
            "gen_gap_bps": g,
            "overfit": g > m,
        }

    CHECK_FNS = {
        "onet-21828-create-graphs-charts-visualizations-convey": fn_check_ch,
        "onet-21830-design-surveys-opinion-polls-instruments": fn_check_sv,
        "onet-21831-identify-business-problems-management-objectives": fn_check_bp,
        "onet-21833-identify-solutions-business-problems-budgeting": fn_check_sl,
        "onet-21837-test-validate-reformulate-models-accurate": fn_check_mv,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_pr(tid, d, u):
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
        e = u.int_in(d["exp_loss_usd"], 1, 100000000)
        l = u.int_in(d["load_bps"], 0, 10000)
        r = u.int_in(d["reserve_usd"], 0, 100000000)
        if any(x is None for x in (e, l, r)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "req_premium_usd": rhe(e * (10000 + l), 10000),
            "reserve_cov_bps": rhe(r * 10000, e),
            "funded": r >= e,
        }

    def fn_check_cp(tid, d, u):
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
        j = u.int_in(d["jobs_hr"], 1, 1000000)
        s = u.int_in(d["sec_per_job"], 1, 3600)
        c = u.int_in(d["cores"], 1, 1024)
        if any(x is None for x in (j, s, c)):
            return u.inv(tid, "bad_input")
        dem = j * s
        sup = 3600 * c
        return {
            "task_id": tid,
            "status": "valid",
            "core_sec_hr": dem,
            "util_bps": rhe(dem * 10000, sup),
            "fits_cap": dem <= sup,
        }

    def fn_check_mr(tid, d, u):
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
        e = u.int_in(d["exposed"], 100, 100000000)
        v = u.int_in(d["events"], 0, 10000000)
        b = u.int_in(d["base_ppm"], 1, 1000000)
        if any(x is None for x in (e, v, b)) or v > e:
            return u.inv(tid, "bad_input")
        ppm = rhe(v * 1000000, e)
        return {
            "task_id": tid,
            "status": "valid",
            "obs_ppm": ppm,
            "rel_risk_bps": rhe(ppm * 10000, b),
            "elevated": ppm > b,
        }

    def fn_check_nm(tid, d, u):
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
        a = u.int_in(d["a_x100"], -100000, 100000)
        b = u.int_in(d["b_x100"], -100000, 100000)
        n = u.int_in(d["n_steps"], 1, 10000)
        if any(x is None for x in (a, b, n)) or b <= a:
            return u.inv(tid, "bad_input")
        sp = b - a
        p = (a + b) * sp
        ar = -rhe(-p, 200) if p < 0 else rhe(p, 200)
        return {
            "task_id": tid,
            "status": "valid",
            "step_x100": rhe(sp, n),
            "integral_x100": ar,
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
        k = u.int_in(d["params_k"], 1, 500)
        n = u.int_in(d["obs_n"], 2, 1000000)
        s = u.int_in(d["sse_x100"], 0, 100000000)
        if any(x is None for x in (k, n, s)) or k >= n:
            return u.inv(tid, "bad_input")
        df = n - k
        return {
            "task_id": tid,
            "status": "valid",
            "dof": df,
            "mse_x100": rhe(s, df),
            "well_determined": n >= 10 * k,
        }

    CHECK_FNS = {
        "onet-24015-analyze-data-premium-rates-required": fn_check_pr,
        "onet-3474-analyze-processing-computation-needs-plan": fn_check_cp,
        "onet-3501-analyze-statistical-estimate-mortality-accident": fn_check_mr,
        "onet-7370-perform-computations-apply-methods-numerical": fn_check_nm,
        "onet-7371-develop-mathematical-statistical-models-phenomena": fn_check_mt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Design or prepare graphic representations of Geographic Information Systems (GIS) data": "onet-21716-design-prepare-graphic-representations-geographic",
  "Maintain or modify existing Geographic Information Systems (GIS) databases": "onet-21717-maintain-modify-existing-geographic-gis",
  "Perform computer programming, data analysis": "onet-21719-perform-computer-programming-data-analysis",
  "Enter data into Geographic Information Systems (GIS) databases": "onet-21720-enter-data-geographic-gis-databases",
  "Review existing or incoming data for currency, accuracy, usefulness, quality, or completeness of documentation": "onet-21721-review-existing-incoming-data-currency",
  "Write and execute scripts to automate tasks, such as parsing large data files": "onet-21802-write-execute-scripts-automate-tasks",
  "Design and implement dashboard and data visualizations to meet customer reporting needs": "onet-21810-design-implement-dashboard-data-visualizations",
  "Design and implement data repositories to integrate data": "onet-21811-design-implement-data-repositories-integrate",
  "Analyze, manipulate, or process large sets of data using statistical software": "onet-21823-analyze-manipulate-process-large-sets",
  "Compare models using statistical performance metrics, such as loss functions or proportion of explained variance": "onet-21827-compare-models-statistical-performance-metrics",
  "Create graphs, charts, or other visualizations to convey the results of data analysis using specialized software": "onet-21828-create-graphs-charts-visualizations-convey",
  "Design surveys, opinion polls, or other instruments to collect data": "onet-21830-design-surveys-opinion-polls-instruments",
  "Identify business problems or management objectives that can be addressed through data analysis": "onet-21831-identify-business-problems-management-objectives",
  "Identify solutions to business problems": "onet-21833-identify-solutions-business-problems-budgeting",
  "Test, validate, and reformulate models to ensure accurate prediction of outcomes of interest": "onet-21837-test-validate-reformulate-models-accurate",
  "Analyze data to determine premium rates required and cash reserves and liabilities necessary": "onet-24015-analyze-data-premium-rates-required",
  "Analyze information processing or computation needs and plan and design computer systems": "onet-3474-analyze-processing-computation-needs-plan",
  "Analyze statistical information to estimate mortality, accident, sickness, disability, and retirement rates": "onet-3501-analyze-statistical-estimate-mortality-accident",
  "Perform computations and apply methods of numerical analysis to data": "onet-7370-perform-computations-apply-methods-numerical",
  "Develop mathematical or statistical models of phenomena to be used for analysis or for computational simulation": "onet-7371-develop-mathematical-statistical-models-phenomena"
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
