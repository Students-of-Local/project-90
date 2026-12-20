#!/usr/bin/env python3
"""Clean-room independent verifier for meeting-tz-overlap-grid."""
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

    def fn_check_tz_grid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s1 = u.int_in(d["a_start"], 0, 1440)
        e1 = u.int_in(d["a_end"], 0, 1440)
        s2 = u.int_in(d["b_start"], 0, 1440)
        e2 = u.int_in(d["b_end"], 0, 1440)
        if any(x is None for x in (s1, e1, s2, e2)) or e1 <= s1 or e2 <= s2:
            return u.inv(tid, "bad_input")
        lo = s1 if s1 >= s2 else s2
        hi = e1 if e1 <= e2 else e2
        span = hi - lo if hi > lo else 0
        return {
            "task_id": tid,
            "status": "valid",
            "overlap_min": span,
            "can_meet_60": not (span < 60),
        }

    def fn_check_doc_exm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lot_tot"], 1, 50000)
        p = u.int_in(d["pass_n"], 0, 50000)
        f = u.int_in(d["def_n"], 0, 50000)
        r = u.int_in(d["rev_ok"], 0, 1)
        if any(x is None for x in (l, p, f, r)) or (p + f) != l:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        rate = rhe(p * 10000, l)
        return {
            "task_id": tid,
            "status": "valid",
            "yield_bps": rate,
            "lot_accept": not (f >= 1) and (r > 0),
        }

    def fn_check_prd_vol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tgt_qty"], 1, 1000000)
        a = u.int_in(d["act_qty"], 0, 1000000)
        s = u.int_in(d["scr_qty"], 0, 1000000)
        h = u.int_in(d["shf_hr"], 1, 24)
        if any(x is None for x in (t, a, s, h)) or s > a:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        net = a - s
        rate = rhe(net, h)
        return {
            "task_id": tid,
            "status": "valid",
            "good_qty": net,
            "good_per_hr": rate,
            "met_target": not (net < t),
        }

    def fn_check_lab_fig(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["unit_n"], 1, 100000)
        m = u.int_in(d["min_unit"], 1, 600)
        w = u.int_in(d["wrk_cnt"], 1, 500)
        s = u.int_in(d["shf_min"], 60, 720)
        if any(x is None for x in (n, m, w, s)):
            return u.inv(tid, "bad_input")
        need = n * m
        avail = w * s
        return {
            "task_id": tid,
            "status": "valid",
            "req_min": need,
            "cap_min": avail,
            "staff_ok": not (need > avail),
        }

    def fn_check_mnt_bil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bil_tot"], 1, 10000)
        f = u.int_in(d["fil_ok"], 0, 10000)
        p = u.int_in(d["paid_n"], 0, 10000)
        o = u.int_in(d["past_n"], 0, 10000)
        if any(x is None for x in (b, f, p, o)) or f > b or p + o > b:
            return u.inv(tid, "bad_input")
        open_b = b - p
        return {
            "task_id": tid,
            "status": "valid",
            "unpaid_cnt": open_b,
            "files_current": not (f < b) and not (o >= 1),
        }

    CHECK_FNS = {
        "meeting-tz-overlap-grid": fn_check_tz_grid,
        "onet-11362-examine-documents-products-monitor-assess": fn_check_doc_exm,
        "onet-11367-record-production-data-volume-produced": fn_check_prd_vol,
        "onet-11369-calculate-figures-required-amounts-labor": fn_check_lab_fig,
        "onet-11374-maintain-files-maintenance-records-bills": fn_check_mnt_bil,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_con_dir(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stp_tot"], 1, 500)
        p = u.int_in(d["spec_ok"], 0, 500)
        t = u.int_in(d["tol_ok"], 0, 500)
        r = u.int_in(d["rev_ok"], 0, 1)
        if any(x is None for x in (s, p, t, r)) or p > s or t > s:
            return u.inv(tid, "bad_input")
        bad = 2 * s - (p + t)
        return {
            "task_id": tid,
            "status": "valid",
            "step_gaps": bad,
            "dir_ready": not (bad >= 1) and (r > 0),
        }

    def fn_check_dat_ver(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rec_tot"], 1, 50000)
        s = u.int_in(d["srt_ok"], 0, 50000)
        v = u.int_in(d["ver_ok"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(x is None for x in (r, s, v, e)) or s > r or v > r or e > r:
            return u.inv(tid, "bad_input")
        bad = 2 * r - s - v + e
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "data_clean": not (bad >= 1),
        }

    def fn_check_src_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["doc_tot"], 1, 50000)
        m = u.int_in(d["mat_cnt"], 0, 50000)
        x = u.int_in(d["mis_cnt"], 0, 50000)
        e = u.int_in(d["ent_cnt"], 0, 50000)
        if any(v is None for v in (t, m, x, e)) or (m + x) != t or e > t:
            return u.inv(tid, "bad_input")
        rem = t - e
        return {
            "task_id": tid,
            "status": "valid",
            "unentered_cnt": rem,
            "reconciled_ok": not (x >= 1) and not (rem >= 1),
        }

    def fn_check_log_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tsk_tot"], 1, 20000)
        l = u.int_in(d["log_cnt"], 0, 20000)
        ts = u.int_in(d["ts_ok"], 0, 20000)
        s = u.int_in(d["sign_ok"], 0, 20000)
        if any(x is None for x in (t, l, ts, s)) or l > t or ts > l or s > l:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (l + ts + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "log_complete": not (tot >= 1),
        }

    def fn_check_dir_upd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ent_tot"], 1, 50000)
        a = u.int_in(d["add_cnt"], 0, 10000)
        p = u.int_in(d["upd_cnt"], 0, 50000)
        s = u.int_in(d["stale_n"], 0, 50000)
        if any(x is None for x in (e, a, p, s)) or p > e or s > e:
            return u.inv(tid, "bad_input")
        tot = e + a
        return {
            "task_id": tid,
            "status": "valid",
            "new_total": tot,
            "dir_fresh": not (s >= 1),
        }

    CHECK_FNS = {
        "onet-11376-establish-prepare-product-construction-directions": fn_check_con_dir,
        "onet-11402-compile-sort-verify-accuracy-data": fn_check_dat_ver,
        "onet-11403-compare-data-source-documents-enter": fn_check_src_cmp,
        "onet-11406-maintain-logs-completed": fn_check_log_cmp,
        "onet-13257-update-directory": fn_check_dir_upd,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_prf_asm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pkt_tot"], 1, 10000)
        s = u.int_in(d["srt_ok"], 0, 10000)
        a = u.int_in(d["asm_ok"], 0, 10000)
        r = u.int_in(d["prf_ok"], 0, 10000)
        if any(x is None for x in (p, s, a, r)) or s > p or a > p or r > p:
            return u.inv(tid, "bad_input")
        tot = 3 * p - (s + a + r)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "batch_done": not (tot >= 1),
        }

    def fn_check_stk_req(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["on_hand"], 0, 100000)
        p = u.int_in(d["par_lvl"], 1, 100000)
        o = u.int_in(d["open_po"], 0, 100000)
        m = u.int_in(d["min_ord"], 1, 10000)
        if any(x is None for x in (h, p, o, m)):
            return u.inv(tid, "bad_input")
        pos = h + o
        gap = p - pos if p > pos else 0
        buy = (m if m > gap else gap) if gap >= 1 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall_qty": gap,
            "req_qty": buy,
            "needs_req": gap >= 1,
        }

    def fn_check_out_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["run_tot"], 1, 5000)
        v = u.int_in(d["vol_log"], 0, 5000)
        o = u.int_in(d["out_log"], 0, 5000)
        c = u.int_in(d["var_cnt"], 0, 5000)
        if any(x is None for x in (r, v, o, c)) or v > r or o > r or c > r:
            return u.inv(tid, "bad_input")
        bad = 2 * r - v - o + c
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "runs_closed": not (bad >= 1),
        }

    def fn_check_app_db(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        j = u.int_in(d["job_tot"], 1, 5000)
        b = u.int_in(d["db_ok"], 0, 5000)
        x = u.int_in(d["exp_ok"], 0, 5000)
        e = u.int_in(d["err_cnt"], 0, 5000)
        if any(v is None for v in (j, b, x, e)) or b > j or x > j or e > j:
            return u.inv(tid, "bad_input")
        bad = 2 * j - b - x + e
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "jobs_clean": not (bad >= 1),
        }

    def fn_check_db_ent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["row_tot"], 1, 100000)
        e = u.int_in(d["ent_ok"], 0, 100000)
        p = u.int_in(d["dup_cnt"], 0, 100000)
        b = u.int_in(d["bkp_ok"], 0, 1)
        if any(x is None for x in (r, e, p, b)) or e > r or p > r:
            return u.inv(tid, "bad_input")
        open_r = r - e
        return {
            "task_id": tid,
            "status": "valid",
            "pending_rows": open_r,
            "db_healthy": not (open_r >= 1) and not (p >= 1) and (b > 0),
        }

    CHECK_FNS = {
        "onet-13292-sort-assemble-proof-completed": fn_check_prf_asm,
        "onet-13296-maintain-stock-supplies-requisition-any": fn_check_stk_req,
        "onet-13300-complete-records-production-volumes-outputs": fn_check_out_rec,
        "onet-20280-use-computers-various-applications-database": fn_check_app_db,
        "onet-20281-create-maintain-enter-databases": fn_check_db_ent,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_wd_ent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pg_tot"], 1, 10000)
        e = u.int_in(d["ent_ok"], 0, 10000)
        c = u.int_in(d["err_cnt"], 0, 10000)
        m = u.int_in(d["min_tot"], 1, 100000)
        if any(x is None for x in (p, e, c, m)) or e > p:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        left = p - e
        rate = rhe(e * 60, m)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_pages": left,
            "pages_per_hr": rate,
            "entry_clean": not (left >= 1) and not (c >= 1),
        }

    def fn_check_alm_cod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["alm_tot"], 1, 1000)
        c = u.int_in(d["ack_cnt"], 0, 1000)
        t = u.int_in(d["ack_sec"], 1, 3600)
        s = u.int_in(d["sla_sec"], 5, 600)
        if any(x is None for x in (a, c, t, s)) or c > a:
            return u.inv(tid, "bad_input")
        open_a = a - c
        return {
            "task_id": tid,
            "status": "valid",
            "unack_cnt": open_a,
            "sla_met": not (open_a >= 1) and not (t > s),
        }

    def fn_check_fil_num(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fil_tot"], 1, 50000)
        n = u.int_in(d["num_ok"], 0, 50000)
        p = u.int_in(d["dup_cnt"], 0, 50000)
        i = u.int_in(d["idx_ok"], 0, 50000)
        if any(x is None for x in (f, n, p, i)) or n > f or p > f or i > f:
            return u.inv(tid, "bad_input")
        bad = 2 * f - n - i + p
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "filing_ok": not (bad >= 1),
        }

    def fn_check_bil_pay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inv_c"], 1, 10**9)
        p = u.int_in(d["po_c"], 1, 10**9)
        a = u.int_in(d["app_ok"], 0, 1)
        l = u.int_in(d["lim_c"], 1, 10**9)
        if any(x is None for x in (i, p, a, l)):
            return u.inv(tid, "bad_input")
        diff = i - p
        return {
            "task_id": tid,
            "status": "valid",
            "po_var_c": diff,
            "release_pay": not (diff >= 1) and not (i > l) and (a > 0),
        }

    def fn_check_doc_arc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["doc_tot"], 1, 50000)
        a = u.int_in(d["arc_ok"], 0, 50000)
        g = u.int_in(d["tag_ok"], 0, 50000)
        r = u.int_in(d["ret_ok"], 0, 50000)
        if any(x is None for x in (t, a, g, r)) or a > t or g > t or r > t:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (a + g + r)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "archive_ok": not (tot >= 1),
        }

    CHECK_FNS = {
        "onet-20427-perform-various-data-entry-word": fn_check_wd_ent,
        "onet-20430-monitor-emergency-code-alarms-make": fn_check_alm_cod,
        "onet-20627-input-data-file-numbers-new": fn_check_fil_num,
        "onet-20786-approve-pay-bills": fn_check_bil_pay,
        "onet-20908-archive-documents-conduct-research-read": fn_check_doc_arc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Participant IANA timezones + work-hours to fair overlapping slot JSON": "meeting-tz-overlap-grid",
  "Examine documents, materials, or products and monitor work processes to assess completeness, accuracy": "onet-11362-examine-documents-products-monitor-assess",
  "Record production data, including volume produced, consumption of raw materials, or quality control measures": "onet-11367-record-production-data-volume-produced",
  "Calculate figures, such as required amounts of labor or materials, manufacturing costs, or wages": "onet-11369-calculate-figures-required-amounts-labor",
  "Maintain files, such as maintenance records, bills of lading, or cost reports": "onet-11374-maintain-files-maintenance-records-bills",
  "Establish and prepare product construction directions and locations and information on required tools, materials": "onet-11376-establish-prepare-product-construction-directions",
  "Compile, sort, and verify the accuracy of data before it is entered": "onet-11402-compile-sort-verify-accuracy-data",
  "Compare data with source documents, or re-enter data in verification format to detect errors": "onet-11403-compare-data-source-documents-enter",
  "Maintain logs of activities and completed work": "onet-11406-maintain-logs-completed",
  "Update directory information": "onet-13257-update-directory",
  "Sort, assemble, and proof completed work": "onet-13292-sort-assemble-proof-completed",
  "Maintain stock of supplies, and requisition any needed items": "onet-13296-maintain-stock-supplies-requisition-any",
  "Complete records of production, including work volumes and outputs, materials used, and any backlogs": "onet-13300-complete-records-production-volumes-outputs",
  "Use computers for various applications, such as database management or word processing": "onet-20280-use-computers-various-applications-database",
  "Create, maintain, and enter information into databases": "onet-20281-create-maintain-enter-databases",
  "Perform various data entry or word processing tasks": "onet-20427-perform-various-data-entry-word",
  "Monitor emergency and code alarms, make emergency announcements": "onet-20430-monitor-emergency-code-alarms-make",
  "Input data, such as file numbers, new or updated information": "onet-20627-input-data-file-numbers-new",
  "Approve and pay bills": "onet-20786-approve-pay-bills",
  "Archive documents, conduct research, and read copy, using the internet and various computer programs": "onet-20908-archive-documents-conduct-research-read"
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
