#!/usr/bin/env python3
"""Deterministic renderer for onet-21716-design-prepare-graphic-representations-geographic."""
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

    def fn_render_gr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sd = u.int_in(d["scale_den"], 100, 10000000)
        cm = u.int_in(d["map_cm"], 1, 500)
        ly = u.int_in(d["layers"], 1, 100)
        if None in (sd, cm, ly):
            return u.inv(tid, "bad_input")
        # ground meters = cm * scale_den / 100
        gm = u.div_he(cm * sd, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "ground_m": gm,
            "cluttered": ly > 12,
        }

    def fn_render_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["features"], 1, 10000000)
        ge = u.int_in(d["geom_err"], 0, 10000000)
        rp = u.int_in(d["repaired"], 0, 10000000)
        if None in (ft, ge, rp) or ge > ft or rp > ge:
            return u.inv(tid, "bad_input")
        rem = ge - rp
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_err": rem,
            "valid_bps": u.div_he((ft - rem) * 10000, ft),
            "topo_clean": rem == 0,
        }

    def fn_render_py(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gw = u.int_in(d["grid_w"], 1, 100000)
        gh = u.int_in(d["grid_h"], 1, 100000)
        bd = u.int_in(d["bands"], 1, 64)
        if None in (gw, gh, bd):
            return u.inv(tid, "bad_input")
        px = gw * gh
        return {
            "task_id": tid,
            "status": "valid",
            "pixels": px,
            "samples": px * bd,
            "tile_needed": px > 1000000,
        }

    def fn_render_en(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["parcels"], 1, 10000000)
        en = u.int_in(d["entered"], 0, 10000000)
        cr = u.int_in(d["crs_ok"], 0, 10000000)
        if None in (pc, en, cr) or en > pc or cr > en:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "entered_bps": u.div_he(en * 10000, pc),
            "crs_mismatch": en - cr,
            "ingest_clean": en == pc and cr == en,
        }

    def fn_render_rv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["age_days"], 0, 10000)
        mx = u.int_in(d["max_age_days"], 1, 10000)
        mp = u.int_in(d["meta_pct"], 0, 100)
        if None in (ag, mx, mp):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "stale_days": max(0, ag - mx),
            "current_ok": ag <= mx and mp >= 90,
        }

    RENDER_FNS = {
        "onet-21716-design-prepare-graphic-representations-geographic": fn_render_gr,
        "onet-21717-maintain-modify-existing-geographic-gis": fn_render_db,
        "onet-21719-perform-computer-programming-data-analysis": fn_render_py,
        "onet-21720-enter-data-geographic-gis-databases": fn_render_en,
        "onet-21721-review-existing-incoming-data-currency": fn_render_rv,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_au(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["files_n"], 1, 100000)
        sm = u.int_in(d["sec_manual"], 1, 86400)
        ss = u.int_in(d["sec_script"], 1, 86400)
        if None in (fn, sm, ss):
            return u.inv(tid, "bad_input")
        saved = (sm - ss) * fn
        return {
            "task_id": tid,
            "status": "valid",
            "saved_sec": saved,
            "speedup_x10": u.div_he(sm * 10, ss),
            "worthwhile": saved > 0,
        }

    def fn_render_ds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tl = u.int_in(d["tiles"], 1, 100)
        qm = u.int_in(d["query_ms"], 1, 60000)
        rf = u.int_in(d["refresh_s"], 5, 86400)
        if None in (tl, qm, rf):
            return u.inv(tid, "bad_input")
        tot_ms = tl * qm
        return {
            "task_id": tid,
            "status": "valid",
            "total_load_ms": tot_ms,
            "within_refresh": tot_ms < rf * 1000,
            "responsive": tot_ms <= 3000,
        }

    def fn_render_rp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sr = u.int_in(d["sources"], 1, 500)
        sy = u.int_in(d["synced"], 0, 500)
        lg = u.int_in(d["lag_min"], 0, 10080)
        if None in (sr, sy, lg) or sy > sr:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sync_bps": u.div_he(sy * 10000, sr),
            "unsynced": sr - sy,
            "fresh_repo": sy == sr and lg <= 60,
        }

    def fn_render_bg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rk = u.int_in(d["records_k"], 1, 10000000)
        wk = u.int_in(d["workers"], 1, 512)
        ck = u.int_in(d["chunk_k"], 1, 100000)
        if None in (rk, wk, ck):
            return u.inv(tid, "bad_input")
        ch = (rk + ck - 1) // ck
        waves = (ch + wk - 1) // wk
        return {
            "task_id": tid,
            "status": "valid",
            "chunks": ch,
            "waves": waves,
            "parallel_ok": ch >= wk,
        }

    def fn_render_mc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["r2_a_bps"], 0, 10000)
        rb = u.int_in(d["r2_b_bps"], 0, 10000)
        ma = u.int_in(d["mae_a"], 1, 1000000)
        mb = u.int_in(d["mae_b"], 1, 1000000)
        if None in (ra, rb, ma, mb):
            return u.inv(tid, "bad_input")
        b_better = rb > ra and mb < ma
        a_better = ra > rb and ma < mb
        win = "model_b" if b_better else ("model_a" if a_better else "mixed")
        return {
            "task_id": tid,
            "status": "valid",
            "r2_delta_bps": rb - ra,
            "mae_delta": mb - ma,
            "winner": win,
        }

    RENDER_FNS = {
        "onet-21802-write-execute-scripts-automate-tasks": fn_render_au,
        "onet-21810-design-implement-dashboard-data-visualizations": fn_render_ds,
        "onet-21811-design-implement-data-repositories-integrate": fn_render_rp,
        "onet-21823-analyze-manipulate-process-large-sets": fn_render_bg,
        "onet-21827-compare-models-statistical-performance-metrics": fn_render_mc,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_ch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["series_n"], 1, 50)
        pn = u.int_in(d["points_n"], 2, 10000)
        wp = u.int_in(d["width_px"], 200, 4096)
        if None in (sn, pn, wp):
            return u.inv(tid, "bad_input")
        px_pt = u.div_he(wp * 10, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "total_marks": sn * pn,
            "px_per_pt_x10": px_pt,
            "legible": sn <= 6 and px_pt >= 20,
        }

    def fn_render_sv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iv = u.int_in(d["invites"], 1, 10000000)
        rs = u.int_in(d["responses"], 0, 10000000)
        mr = u.int_in(d["min_resp"], 1, 1000000)
        if None in (iv, rs, mr) or rs > iv:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "resp_rate_bps": u.div_he(rs * 10000, iv),
            "shortfall": max(0, mr - rs),
            "sample_ok": rs >= mr,
        }

    def fn_render_bp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kc = u.int_in(d["kpi_cur"], 0, 1000000)
        kt = u.int_in(d["kpi_tgt"], 1, 1000000)
        wb = u.int_in(d["weight_bps"], 100, 10000)
        if None in (kc, kt, wb):
            return u.inv(tid, "bad_input")
        att = u.div_he(kc * 10000, kt)
        return {
            "task_id": tid,
            "status": "valid",
            "gap": kt - kc,
            "attain_bps": att,
            "weighted_bps": u.div_he(att * wb, 10000),
        }

    def fn_render_sl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cost_usd"], 1, 100000000)
        bn = u.int_in(d["benefit_usd"], 0, 100000000)
        mo = u.int_in(d["months"], 1, 120)
        if None in (cs, bn, mo):
            return u.inv(tid, "bad_input")
        net = bn - cs
        sgn = -1 if net < 0 else 1
        roi = sgn * u.div_he(abs(net) * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "net_usd": net,
            "roi_bps": roi,
            "monthly_net_usd": u.div_he(abs(net), mo) * sgn,
        }

    def fn_render_mv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["train_bps"], 0, 10000)
        vl = u.int_in(d["val_bps"], 0, 10000)
        mg = u.int_in(d["max_gap_bps"], 0, 5000)
        if None in (tr, vl, mg):
            return u.inv(tid, "bad_input")
        gap = tr - vl
        return {
            "task_id": tid,
            "status": "valid",
            "gen_gap_bps": gap,
            "overfit": gap > mg,
        }

    RENDER_FNS = {
        "onet-21828-create-graphs-charts-visualizations-convey": fn_render_ch,
        "onet-21830-design-surveys-opinion-polls-instruments": fn_render_sv,
        "onet-21831-identify-business-problems-management-objectives": fn_render_bp,
        "onet-21833-identify-solutions-business-problems-budgeting": fn_render_sl,
        "onet-21837-test-validate-reformulate-models-accurate": fn_render_mv,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_pr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        el = u.int_in(d["exp_loss_usd"], 1, 100000000)
        lb = u.int_in(d["load_bps"], 0, 10000)
        rs = u.int_in(d["reserve_usd"], 0, 100000000)
        if None in (el, lb, rs):
            return u.inv(tid, "bad_input")
        prem = u.div_he(el * (10000 + lb), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "req_premium_usd": prem,
            "reserve_cov_bps": u.div_he(rs * 10000, el),
            "funded": rs >= el,
        }

    def fn_render_cp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jh = u.int_in(d["jobs_hr"], 1, 1000000)
        sj = u.int_in(d["sec_per_job"], 1, 3600)
        cr = u.int_in(d["cores"], 1, 1024)
        if None in (jh, sj, cr):
            return u.inv(tid, "bad_input")
        core_s = jh * sj
        cap_s = cr * 3600
        return {
            "task_id": tid,
            "status": "valid",
            "core_sec_hr": core_s,
            "util_bps": u.div_he(core_s * 10000, cap_s),
            "fits_cap": core_s <= cap_s,
        }

    def fn_render_mr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exposed"], 100, 100000000)
        ev = u.int_in(d["events"], 0, 10000000)
        bp = u.int_in(d["base_ppm"], 1, 1000000)
        if None in (ex, ev, bp) or ev > ex:
            return u.inv(tid, "bad_input")
        obs_ppm = u.div_he(ev * 1000000, ex)
        return {
            "task_id": tid,
            "status": "valid",
            "obs_ppm": obs_ppm,
            "rel_risk_bps": u.div_he(obs_ppm * 10000, bp),
            "elevated": obs_ppm > bp,
        }

    def fn_render_nm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ax = u.int_in(d["a_x100"], -100000, 100000)
        bx = u.int_in(d["b_x100"], -100000, 100000)
        ns = u.int_in(d["n_steps"], 1, 10000)
        if None in (ax, bx, ns) or bx <= ax:
            return u.inv(tid, "bad_input")
        span = bx - ax
        # Trapezoid integral of f(x)=x on [a,b]: (a+b)/2 * (b-a) in x10000 -> scale to x100
        area_num = (ax + bx) * span
        sgn = -1 if area_num < 0 else 1
        area_x100 = sgn * u.div_he(abs(area_num), 200)
        return {
            "task_id": tid,
            "status": "valid",
            "step_x100": u.div_he(span, ns),
            "integral_x100": area_x100,
        }

    def fn_render_mt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["params_k"], 1, 500)
        on = u.int_in(d["obs_n"], 2, 1000000)
        ss = u.int_in(d["sse_x100"], 0, 100000000)
        if None in (pk, on, ss) or pk >= on:
            return u.inv(tid, "bad_input")
        dof = on - pk
        return {
            "task_id": tid,
            "status": "valid",
            "dof": dof,
            "mse_x100": u.div_he(ss, dof),
            "well_determined": on >= pk * 10,
        }

    RENDER_FNS = {
        "onet-24015-analyze-data-premium-rates-required": fn_render_pr,
        "onet-3474-analyze-processing-computation-needs-plan": fn_render_cp,
        "onet-3501-analyze-statistical-estimate-mortality-accident": fn_render_mr,
        "onet-7370-perform-computations-apply-methods-numerical": fn_render_nm,
        "onet-7371-develop-mathematical-statistical-models-phenomena": fn_render_mt,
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
