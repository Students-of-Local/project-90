#!/usr/bin/env python3
"""Deterministic renderer for meeting-tz-overlap-grid."""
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
  "meeting-tz-overlap-grid": "meeting-tz-overlap-grid",
  "onet-11362-examine-documents-products-monitor-assess": "onet-11362-examine-documents-products-monitor-assess",
  "onet-11367-record-production-data-volume-produced": "onet-11367-record-production-data-volume-produced",
  "onet-11369-calculate-figures-required-amounts-labor": "onet-11369-calculate-figures-required-amounts-labor",
  "onet-11374-maintain-files-maintenance-records-bills": "onet-11374-maintain-files-maintenance-records-bills",
  "onet-11376-establish-prepare-product-construction-directions": "onet-11376-establish-prepare-product-construction-directions",
  "onet-11402-compile-sort-verify-accuracy-data": "onet-11402-compile-sort-verify-accuracy-data",
  "onet-11403-compare-data-source-documents-enter": "onet-11403-compare-data-source-documents-enter",
  "onet-11406-maintain-logs-completed": "onet-11406-maintain-logs-completed",
  "onet-13257-update-directory": "onet-13257-update-directory",
  "onet-13292-sort-assemble-proof-completed": "onet-13292-sort-assemble-proof-completed",
  "onet-13296-maintain-stock-supplies-requisition-any": "onet-13296-maintain-stock-supplies-requisition-any",
  "onet-13300-complete-records-production-volumes-outputs": "onet-13300-complete-records-production-volumes-outputs",
  "onet-20280-use-computers-various-applications-database": "onet-20280-use-computers-various-applications-database",
  "onet-20281-create-maintain-enter-databases": "onet-20281-create-maintain-enter-databases",
  "onet-20427-perform-various-data-entry-word": "onet-20427-perform-various-data-entry-word",
  "onet-20430-monitor-emergency-code-alarms-make": "onet-20430-monitor-emergency-code-alarms-make",
  "onet-20627-input-data-file-numbers-new": "onet-20627-input-data-file-numbers-new",
  "onet-20786-approve-pay-bills": "onet-20786-approve-pay-bills",
  "onet-20908-archive-documents-conduct-research-read": "onet-20908-archive-documents-conduct-research-read"
}
REQ_FIELDS = {
  "meeting-tz-overlap-grid": [
    "a_start",
    "a_end",
    "b_start",
    "b_end"
  ],
  "onet-11362-examine-documents-products-monitor-assess": [
    "lot_tot",
    "pass_n",
    "def_n",
    "rev_ok"
  ],
  "onet-11367-record-production-data-volume-produced": [
    "tgt_qty",
    "act_qty",
    "scr_qty",
    "shf_hr"
  ],
  "onet-11369-calculate-figures-required-amounts-labor": [
    "unit_n",
    "min_unit",
    "wrk_cnt",
    "shf_min"
  ],
  "onet-11374-maintain-files-maintenance-records-bills": [
    "bil_tot",
    "fil_ok",
    "paid_n",
    "past_n"
  ],
  "onet-11376-establish-prepare-product-construction-directions": [
    "stp_tot",
    "spec_ok",
    "tol_ok",
    "rev_ok"
  ],
  "onet-11402-compile-sort-verify-accuracy-data": [
    "rec_tot",
    "srt_ok",
    "ver_ok",
    "err_cnt"
  ],
  "onet-11403-compare-data-source-documents-enter": [
    "doc_tot",
    "mat_cnt",
    "mis_cnt",
    "ent_cnt"
  ],
  "onet-11406-maintain-logs-completed": [
    "tsk_tot",
    "log_cnt",
    "ts_ok",
    "sign_ok"
  ],
  "onet-13257-update-directory": [
    "ent_tot",
    "add_cnt",
    "upd_cnt",
    "stale_n"
  ],
  "onet-13292-sort-assemble-proof-completed": [
    "pkt_tot",
    "srt_ok",
    "asm_ok",
    "prf_ok"
  ],
  "onet-13296-maintain-stock-supplies-requisition-any": [
    "on_hand",
    "par_lvl",
    "open_po",
    "min_ord"
  ],
  "onet-13300-complete-records-production-volumes-outputs": [
    "run_tot",
    "vol_log",
    "out_log",
    "var_cnt"
  ],
  "onet-20280-use-computers-various-applications-database": [
    "job_tot",
    "db_ok",
    "exp_ok",
    "err_cnt"
  ],
  "onet-20281-create-maintain-enter-databases": [
    "row_tot",
    "ent_ok",
    "dup_cnt",
    "bkp_ok"
  ],
  "onet-20427-perform-various-data-entry-word": [
    "pg_tot",
    "ent_ok",
    "err_cnt",
    "min_tot"
  ],
  "onet-20430-monitor-emergency-code-alarms-make": [
    "alm_tot",
    "ack_cnt",
    "ack_sec",
    "sla_sec"
  ],
  "onet-20627-input-data-file-numbers-new": [
    "fil_tot",
    "num_ok",
    "dup_cnt",
    "idx_ok"
  ],
  "onet-20786-approve-pay-bills": [
    "inv_c",
    "po_c",
    "app_ok",
    "lim_c"
  ],
  "onet-20908-archive-documents-conduct-research-read": [
    "doc_tot",
    "arc_ok",
    "tag_ok",
    "ret_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "meeting-tz-overlap-grid": [
    "a_end",
    "a_start",
    "b_end",
    "b_start"
  ],
  "onet-11362-examine-documents-products-monitor-assess": [
    "def_n",
    "lot_tot",
    "pass_n",
    "rev_ok"
  ],
  "onet-11367-record-production-data-volume-produced": [
    "act_qty",
    "scr_qty",
    "shf_hr",
    "tgt_qty"
  ],
  "onet-11369-calculate-figures-required-amounts-labor": [
    "min_unit",
    "shf_min",
    "unit_n",
    "wrk_cnt"
  ],
  "onet-11374-maintain-files-maintenance-records-bills": [
    "bil_tot",
    "fil_ok",
    "paid_n",
    "past_n"
  ],
  "onet-11376-establish-prepare-product-construction-directions": [
    "rev_ok",
    "spec_ok",
    "stp_tot",
    "tol_ok"
  ],
  "onet-11402-compile-sort-verify-accuracy-data": [
    "err_cnt",
    "rec_tot",
    "srt_ok",
    "ver_ok"
  ],
  "onet-11403-compare-data-source-documents-enter": [
    "doc_tot",
    "ent_cnt",
    "mat_cnt",
    "mis_cnt"
  ],
  "onet-11406-maintain-logs-completed": [
    "log_cnt",
    "sign_ok",
    "ts_ok",
    "tsk_tot"
  ],
  "onet-13257-update-directory": [
    "add_cnt",
    "ent_tot",
    "stale_n",
    "upd_cnt"
  ],
  "onet-13292-sort-assemble-proof-completed": [
    "asm_ok",
    "pkt_tot",
    "prf_ok",
    "srt_ok"
  ],
  "onet-13296-maintain-stock-supplies-requisition-any": [
    "min_ord",
    "on_hand",
    "open_po",
    "par_lvl"
  ],
  "onet-13300-complete-records-production-volumes-outputs": [
    "out_log",
    "run_tot",
    "var_cnt",
    "vol_log"
  ],
  "onet-20280-use-computers-various-applications-database": [
    "db_ok",
    "err_cnt",
    "exp_ok",
    "job_tot"
  ],
  "onet-20281-create-maintain-enter-databases": [
    "bkp_ok",
    "dup_cnt",
    "ent_ok",
    "row_tot"
  ],
  "onet-20427-perform-various-data-entry-word": [
    "ent_ok",
    "err_cnt",
    "min_tot",
    "pg_tot"
  ],
  "onet-20430-monitor-emergency-code-alarms-make": [
    "ack_cnt",
    "ack_sec",
    "alm_tot",
    "sla_sec"
  ],
  "onet-20627-input-data-file-numbers-new": [
    "dup_cnt",
    "fil_tot",
    "idx_ok",
    "num_ok"
  ],
  "onet-20786-approve-pay-bills": [
    "app_ok",
    "inv_c",
    "lim_c",
    "po_c"
  ],
  "onet-20908-archive-documents-conduct-research-read": [
    "arc_ok",
    "doc_tot",
    "ret_ok",
    "tag_ok"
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

    def fn_render_tz_grid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a1 = u.int_in(d["a_start"], 0, 1440)
        a2 = u.int_in(d["a_end"], 0, 1440)
        b1 = u.int_in(d["b_start"], 0, 1440)
        b2 = u.int_in(d["b_end"], 0, 1440)
        if None in (a1, a2, b1, b2) or a2 <= a1 or b2 <= b1:
            return u.inv(tid, "bad_input")
        ov = max(0, min(a2, b2) - max(a1, b1))
        return {
            "task_id": tid,
            "status": "valid",
            "overlap_min": ov,
            "can_meet_60": ov >= 60,
        }

    def fn_render_doc_exm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lot_tot"], 1, 50000)
        pn = u.int_in(d["pass_n"], 0, 50000)
        dn = u.int_in(d["def_n"], 0, 50000)
        ro = u.int_in(d["rev_ok"], 0, 1)
        if None in (lt, pn, dn, ro) or pn + dn != lt:
            return u.inv(tid, "bad_input")
        ybps = u.div_he(pn * 10000, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "yield_bps": ybps,
            "lot_accept": dn == 0 and ro == 1,
        }

    def fn_render_prd_vol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tq = u.int_in(d["tgt_qty"], 1, 1000000)
        aq = u.int_in(d["act_qty"], 0, 1000000)
        sq = u.int_in(d["scr_qty"], 0, 1000000)
        sh = u.int_in(d["shf_hr"], 1, 24)
        if None in (tq, aq, sq, sh) or sq > aq:
            return u.inv(tid, "bad_input")
        good = aq - sq
        phr = u.div_he(good, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "good_qty": good,
            "good_per_hr": phr,
            "met_target": good >= tq,
        }

    def fn_render_lab_fig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["unit_n"], 1, 100000)
        mu = u.int_in(d["min_unit"], 1, 600)
        wc = u.int_in(d["wrk_cnt"], 1, 500)
        sm = u.int_in(d["shf_min"], 60, 720)
        if None in (un, mu, wc, sm):
            return u.inv(tid, "bad_input")
        req_m = un * mu
        cap_m = wc * sm
        return {
            "task_id": tid,
            "status": "valid",
            "req_min": req_m,
            "cap_min": cap_m,
            "staff_ok": req_m <= cap_m,
        }

    def fn_render_mnt_bil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["bil_tot"], 1, 10000)
        fo = u.int_in(d["fil_ok"], 0, 10000)
        pn = u.int_in(d["paid_n"], 0, 10000)
        ps = u.int_in(d["past_n"], 0, 10000)
        if None in (bt, fo, pn, ps) or fo > bt or pn + ps > bt:
            return u.inv(tid, "bad_input")
        unp = bt - pn
        return {
            "task_id": tid,
            "status": "valid",
            "unpaid_cnt": unp,
            "files_current": fo == bt and ps == 0,
        }

    RENDER_FNS = {
        "meeting-tz-overlap-grid": fn_render_tz_grid,
        "onet-11362-examine-documents-products-monitor-assess": fn_render_doc_exm,
        "onet-11367-record-production-data-volume-produced": fn_render_prd_vol,
        "onet-11369-calculate-figures-required-amounts-labor": fn_render_lab_fig,
        "onet-11374-maintain-files-maintenance-records-bills": fn_render_mnt_bil,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_con_dir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stp_tot"], 1, 500)
        so = u.int_in(d["spec_ok"], 0, 500)
        to = u.int_in(d["tol_ok"], 0, 500)
        ro = u.int_in(d["rev_ok"], 0, 1)
        if None in (st, so, to, ro) or so > st or to > st:
            return u.inv(tid, "bad_input")
        gp = (st - so) + (st - to)
        return {
            "task_id": tid,
            "status": "valid",
            "step_gaps": gp,
            "dir_ready": gp == 0 and ro == 1,
        }

    def fn_render_dat_ver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 50000)
        so = u.int_in(d["srt_ok"], 0, 50000)
        vo = u.int_in(d["ver_ok"], 0, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (rt, so, vo, ec) or so > rt or vo > rt or ec > rt:
            return u.inv(tid, "bad_input")
        df = (rt - so) + (rt - vo) + ec
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "data_clean": df == 0,
        }

    def fn_render_src_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["doc_tot"], 1, 50000)
        mc = u.int_in(d["mat_cnt"], 0, 50000)
        ms = u.int_in(d["mis_cnt"], 0, 50000)
        ec = u.int_in(d["ent_cnt"], 0, 50000)
        if None in (dt, mc, ms, ec) or mc + ms != dt or ec > dt:
            return u.inv(tid, "bad_input")
        pend = dt - ec
        return {
            "task_id": tid,
            "status": "valid",
            "unentered_cnt": pend,
            "reconciled_ok": ms == 0 and pend == 0,
        }

    def fn_render_log_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tsk_tot"], 1, 20000)
        lc = u.int_in(d["log_cnt"], 0, 20000)
        to = u.int_in(d["ts_ok"], 0, 20000)
        so = u.int_in(d["sign_ok"], 0, 20000)
        if None in (tt, lc, to, so) or lc > tt or to > lc or so > lc:
            return u.inv(tid, "bad_input")
        gp = (tt - lc) + (tt - to) + (tt - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "log_complete": gp == 0,
        }

    def fn_render_dir_upd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["ent_tot"], 1, 50000)
        ac = u.int_in(d["add_cnt"], 0, 10000)
        uc = u.int_in(d["upd_cnt"], 0, 50000)
        sn = u.int_in(d["stale_n"], 0, 50000)
        if None in (et, ac, uc, sn) or uc > et or sn > et:
            return u.inv(tid, "bad_input")
        nxt = et + ac
        return {
            "task_id": tid,
            "status": "valid",
            "new_total": nxt,
            "dir_fresh": sn == 0,
        }

    RENDER_FNS = {
        "onet-11376-establish-prepare-product-construction-directions": fn_render_con_dir,
        "onet-11402-compile-sort-verify-accuracy-data": fn_render_dat_ver,
        "onet-11403-compare-data-source-documents-enter": fn_render_src_cmp,
        "onet-11406-maintain-logs-completed": fn_render_log_cmp,
        "onet-13257-update-directory": fn_render_dir_upd,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_prf_asm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pkt_tot"], 1, 10000)
        so = u.int_in(d["srt_ok"], 0, 10000)
        ao = u.int_in(d["asm_ok"], 0, 10000)
        po = u.int_in(d["prf_ok"], 0, 10000)
        if None in (pt, so, ao, po) or so > pt or ao > pt or po > pt:
            return u.inv(tid, "bad_input")
        gp = (pt - so) + (pt - ao) + (pt - po)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "batch_done": gp == 0,
        }

    def fn_render_stk_req(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hand"], 0, 100000)
        pl = u.int_in(d["par_lvl"], 1, 100000)
        op = u.int_in(d["open_po"], 0, 100000)
        mo = u.int_in(d["min_ord"], 1, 10000)
        if None in (oh, pl, op, mo):
            return u.inv(tid, "bad_input")
        short = max(0, pl - oh - op)
        ord_q = max(mo, short) if short > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall_qty": short,
            "req_qty": ord_q,
            "needs_req": short > 0,
        }

    def fn_render_out_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["run_tot"], 1, 5000)
        vl = u.int_in(d["vol_log"], 0, 5000)
        ol = u.int_in(d["out_log"], 0, 5000)
        vc = u.int_in(d["var_cnt"], 0, 5000)
        if None in (rt, vl, ol, vc) or vl > rt or ol > rt or vc > rt:
            return u.inv(tid, "bad_input")
        df = (rt - vl) + (rt - ol) + vc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "runs_closed": df == 0,
        }

    def fn_render_app_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jt = u.int_in(d["job_tot"], 1, 5000)
        do = u.int_in(d["db_ok"], 0, 5000)
        eo = u.int_in(d["exp_ok"], 0, 5000)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        if None in (jt, do, eo, ec) or do > jt or eo > jt or ec > jt:
            return u.inv(tid, "bad_input")
        df = (jt - do) + (jt - eo) + ec
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "jobs_clean": df == 0,
        }

    def fn_render_db_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["row_tot"], 1, 100000)
        eo = u.int_in(d["ent_ok"], 0, 100000)
        dc = u.int_in(d["dup_cnt"], 0, 100000)
        bo = u.int_in(d["bkp_ok"], 0, 1)
        if None in (rt, eo, dc, bo) or eo > rt or dc > rt:
            return u.inv(tid, "bad_input")
        rem = rt - eo
        return {
            "task_id": tid,
            "status": "valid",
            "pending_rows": rem,
            "db_healthy": rem == 0 and dc == 0 and bo == 1,
        }

    RENDER_FNS = {
        "onet-13292-sort-assemble-proof-completed": fn_render_prf_asm,
        "onet-13296-maintain-stock-supplies-requisition-any": fn_render_stk_req,
        "onet-13300-complete-records-production-volumes-outputs": fn_render_out_rec,
        "onet-20280-use-computers-various-applications-database": fn_render_app_db,
        "onet-20281-create-maintain-enter-databases": fn_render_db_ent,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_wd_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pg_tot"], 1, 10000)
        eo = u.int_in(d["ent_ok"], 0, 10000)
        ec = u.int_in(d["err_cnt"], 0, 10000)
        mt = u.int_in(d["min_tot"], 1, 100000)
        if None in (pt, eo, ec, mt) or eo > pt:
            return u.inv(tid, "bad_input")
        rem = pt - eo
        pgh = u.div_he(eo * 60, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_pages": rem,
            "pages_per_hr": pgh,
            "entry_clean": rem == 0 and ec == 0,
        }

    def fn_render_alm_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["alm_tot"], 1, 1000)
        ac = u.int_in(d["ack_cnt"], 0, 1000)
        as_ = u.int_in(d["ack_sec"], 1, 3600)
        ss = u.int_in(d["sla_sec"], 5, 600)
        if None in (at, ac, as_, ss) or ac > at:
            return u.inv(tid, "bad_input")
        unack = at - ac
        return {
            "task_id": tid,
            "status": "valid",
            "unack_cnt": unack,
            "sla_met": unack == 0 and as_ <= ss,
        }

    def fn_render_fil_num(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fil_tot"], 1, 50000)
        no = u.int_in(d["num_ok"], 0, 50000)
        dc = u.int_in(d["dup_cnt"], 0, 50000)
        io = u.int_in(d["idx_ok"], 0, 50000)
        if None in (ft, no, dc, io) or no > ft or dc > ft or io > ft:
            return u.inv(tid, "bad_input")
        df = (ft - no) + (ft - io) + dc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "filing_ok": df == 0,
        }

    def fn_render_bil_pay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["inv_c"], 1, 10**9)
        pc = u.int_in(d["po_c"], 1, 10**9)
        ao = u.int_in(d["app_ok"], 0, 1)
        lc = u.int_in(d["lim_c"], 1, 10**9)
        if None in (ic, pc, ao, lc):
            return u.inv(tid, "bad_input")
        var = ic - pc
        return {
            "task_id": tid,
            "status": "valid",
            "po_var_c": var,
            "release_pay": var <= 0 and ic <= lc and ao == 1,
        }

    def fn_render_doc_arc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["doc_tot"], 1, 50000)
        ao = u.int_in(d["arc_ok"], 0, 50000)
        to = u.int_in(d["tag_ok"], 0, 50000)
        ro = u.int_in(d["ret_ok"], 0, 50000)
        if None in (dt, ao, to, ro) or ao > dt or to > dt or ro > dt:
            return u.inv(tid, "bad_input")
        gp = (dt - ao) + (dt - to) + (dt - ro)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "archive_ok": gp == 0,
        }

    RENDER_FNS = {
        "onet-20427-perform-various-data-entry-word": fn_render_wd_ent,
        "onet-20430-monitor-emergency-code-alarms-make": fn_render_alm_cod,
        "onet-20627-input-data-file-numbers-new": fn_render_fil_num,
        "onet-20786-approve-pay-bills": fn_render_bil_pay,
        "onet-20908-archive-documents-conduct-research-read": fn_render_doc_arc,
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
