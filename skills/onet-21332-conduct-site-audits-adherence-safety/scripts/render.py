#!/usr/bin/env python3
"""Deterministic renderer for onet-21332-conduct-site-audits-adherence-safety."""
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
  "onet-21332-conduct-site-audits-adherence-safety": "onet-21332-conduct-site-audits-adherence-safety",
  "onet-21360-maintain-metrics-reports-process-documentation": "onet-21360-maintain-metrics-reports-process-documentation",
  "onet-21361-examine-invoices-shipping-manifests-conformity": "onet-21361-examine-invoices-shipping-manifests-conformity",
  "onet-21363-evaluate-contractors-business-partners-operationa": "onet-21363-evaluate-contractors-business-partners-operationa",
  "onet-21369-review-invoices-orders-consumption-reports": "onet-21369-review-invoices-orders-consumption-reports",
  "onet-21370-collect-record-growth-production-environmental": "onet-21370-collect-record-growth-production-environmental",
  "onet-3327-develop-implement-quality-control-programs": "onet-3327-develop-implement-quality-control-programs",
  "onet-38-prepare-maintain-production-reports-personnel": "onet-38-prepare-maintain-production-reports-personnel",
  "onet-4-price-schedules-discount-rates": "onet-4-price-schedules-discount-rates",
  "onet-40-develop-implement-production-tracking-quality": "onet-40-develop-implement-production-tracking-quality",
  "onet-44-maintain-current-knowledge-quality-control": "onet-44-maintain-current-knowledge-quality-control",
  "onet-49-develop-maintain-computerized-record-management": "onet-49-develop-maintain-computerized-record-management",
  "onet-5-review-operational-records-reports-project": "onet-5-review-operational-records-reports-project",
  "onet-5097-examine-tickets-passes-verify-authenticity": "onet-5097-examine-tickets-passes-verify-authenticity",
  "onet-5099-maintain-order-adherence-safety-rules": "onet-5099-maintain-order-adherence-safety-rules",
  "onet-5117-record-details-attendance-sales-receipts": "onet-5117-record-details-attendance-sales-receipts",
  "onet-5133-schedule-use-recreation-facilities-golf": "onet-5133-schedule-use-recreation-facilities-golf",
  "onet-5194-prepare-maintain-attendance-activity-planning": "onet-5194-prepare-maintain-attendance-activity-planning",
  "onet-52-establish-schedules-assignments-staff-according": "onet-52-establish-schedules-assignments-staff-according",
  "onet-5201-review-interpret-government-codes-develop": "onet-5201-review-interpret-government-codes-develop"
}
REQ_FIELDS = {
  "onet-21332-conduct-site-audits-adherence-safety": [
    "chk_tot",
    "chk_ok",
    "haz_cnt",
    "env_viol"
  ],
  "onet-21360-maintain-metrics-reports-process-documentation": [
    "doc_req",
    "doc_cur",
    "log_ok",
    "trn_gap"
  ],
  "onet-21361-examine-invoices-shipping-manifests-conformity": [
    "shp_tot",
    "trf_ok",
    "man_ok",
    "val_err"
  ],
  "onet-21363-evaluate-contractors-business-partners-operationa": [
    "ops_scr",
    "saf_scr",
    "env_scr",
    "min_scr"
  ],
  "onet-21369-review-invoices-orders-consumption-reports": [
    "inv_cts",
    "wo_cts",
    "use_qty",
    "max_qty"
  ],
  "onet-21370-collect-record-growth-production-environmental": [
    "grw_mm",
    "min_mm",
    "yld_kg",
    "ph_x10"
  ],
  "onet-3327-develop-implement-quality-control-programs": [
    "insp_tot",
    "pass_cnt",
    "crit_def",
    "min_bps"
  ],
  "onet-38-prepare-maintain-production-reports-personnel": [
    "rpt_req",
    "rpt_done",
    "stf_tot",
    "rec_ok"
  ],
  "onet-4-price-schedules-discount-rates": [
    "base_cts",
    "qty_cnt",
    "disc_bps",
    "min_cts"
  ],
  "onet-40-develop-implement-production-tracking-quality": [
    "run_tot",
    "trk_ok",
    "def_cnt",
    "cap_def"
  ],
  "onet-44-maintain-current-knowledge-quality-control": [
    "ce_hrs",
    "req_hrs",
    "std_tot",
    "std_rev"
  ],
  "onet-49-develop-maintain-computerized-record-management": [
    "rec_tot",
    "bak_ok",
    "up_bps",
    "err_cnt"
  ],
  "onet-5-review-operational-records-reports-project": [
    "rev_cts",
    "cost_cts",
    "min_bps",
    "grow_bps"
  ],
  "onet-5097-examine-tickets-passes-verify-authenticity": [
    "tkt_tot",
    "val_cnt",
    "exp_cnt",
    "dup_cnt"
  ],
  "onet-5099-maintain-order-adherence-safety-rules": [
    "pat_cnt",
    "viol_cnt",
    "res_cnt",
    "inc_sev"
  ],
  "onet-5117-record-details-attendance-sales-receipts": [
    "att_cnt",
    "sls_cts",
    "rcp_cts",
    "rpr_cnt"
  ],
  "onet-5133-schedule-use-recreation-facilities-golf": [
    "tee_tot",
    "tee_bk",
    "ovb_cnt",
    "min_bps"
  ],
  "onet-5194-prepare-maintain-attendance-activity-planning": [
    "evt_tot",
    "att_log",
    "act_ok",
    "acct_ok"
  ],
  "onet-52-establish-schedules-assignments-staff-according": [
    "stf_av",
    "stf_req",
    "eq_av",
    "eq_req"
  ],
  "onet-5201-review-interpret-government-codes-develop": [
    "cod_tot",
    "proc_ok",
    "insp_ok",
    "viol_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21332-conduct-site-audits-adherence-safety": [
    "chk_ok",
    "chk_tot",
    "env_viol",
    "haz_cnt"
  ],
  "onet-21360-maintain-metrics-reports-process-documentation": [
    "doc_cur",
    "doc_req",
    "log_ok",
    "trn_gap"
  ],
  "onet-21361-examine-invoices-shipping-manifests-conformity": [
    "man_ok",
    "shp_tot",
    "trf_ok",
    "val_err"
  ],
  "onet-21363-evaluate-contractors-business-partners-operationa": [
    "env_scr",
    "min_scr",
    "ops_scr",
    "saf_scr"
  ],
  "onet-21369-review-invoices-orders-consumption-reports": [
    "inv_cts",
    "max_qty",
    "use_qty",
    "wo_cts"
  ],
  "onet-21370-collect-record-growth-production-environmental": [
    "grw_mm",
    "min_mm",
    "ph_x10",
    "yld_kg"
  ],
  "onet-3327-develop-implement-quality-control-programs": [
    "crit_def",
    "insp_tot",
    "min_bps",
    "pass_cnt"
  ],
  "onet-38-prepare-maintain-production-reports-personnel": [
    "rec_ok",
    "rpt_done",
    "rpt_req",
    "stf_tot"
  ],
  "onet-4-price-schedules-discount-rates": [
    "base_cts",
    "disc_bps",
    "min_cts",
    "qty_cnt"
  ],
  "onet-40-develop-implement-production-tracking-quality": [
    "cap_def",
    "def_cnt",
    "run_tot",
    "trk_ok"
  ],
  "onet-44-maintain-current-knowledge-quality-control": [
    "ce_hrs",
    "req_hrs",
    "std_rev",
    "std_tot"
  ],
  "onet-49-develop-maintain-computerized-record-management": [
    "bak_ok",
    "err_cnt",
    "rec_tot",
    "up_bps"
  ],
  "onet-5-review-operational-records-reports-project": [
    "cost_cts",
    "grow_bps",
    "min_bps",
    "rev_cts"
  ],
  "onet-5097-examine-tickets-passes-verify-authenticity": [
    "dup_cnt",
    "exp_cnt",
    "tkt_tot",
    "val_cnt"
  ],
  "onet-5099-maintain-order-adherence-safety-rules": [
    "inc_sev",
    "pat_cnt",
    "res_cnt",
    "viol_cnt"
  ],
  "onet-5117-record-details-attendance-sales-receipts": [
    "att_cnt",
    "rcp_cts",
    "rpr_cnt",
    "sls_cts"
  ],
  "onet-5133-schedule-use-recreation-facilities-golf": [
    "min_bps",
    "ovb_cnt",
    "tee_bk",
    "tee_tot"
  ],
  "onet-5194-prepare-maintain-attendance-activity-planning": [
    "acct_ok",
    "act_ok",
    "att_log",
    "evt_tot"
  ],
  "onet-52-establish-schedules-assignments-staff-according": [
    "eq_av",
    "eq_req",
    "stf_av",
    "stf_req"
  ],
  "onet-5201-review-interpret-government-codes-develop": [
    "cod_tot",
    "insp_ok",
    "proc_ok",
    "viol_cnt"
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

    def fn_render_sit_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["chk_tot"], 1, 1000)
        co = u.int_in(d["chk_ok"], 0, 1000)
        hc = u.int_in(d["haz_cnt"], 0, 1000)
        ev = u.int_in(d["env_viol"], 0, 1000)
        if None in (ct, co, hc, ev) or co > ct:
            return u.inv(tid, "bad_input")
        cg = ct - co
        bps = u.div_he(co * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_gap": cg,
            "chk_bps": bps,
            "site_ok": cg == 0 and hc == 0 and ev == 0,
        }

    def fn_render_met_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["doc_req"], 1, 2000)
        dc = u.int_in(d["doc_cur"], 0, 2000)
        lo = u.int_in(d["log_ok"], 0, 100)
        tg = u.int_in(d["trn_gap"], 0, 2000)
        if None in (dr, dc, lo, tg) or dc > dr:
            return u.inv(tid, "bad_input")
        st = dr - dc
        bps = u.div_he(dc * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_doc": st,
            "cur_bps": bps,
            "doc_pass": st == 0 and lo >= 1 and tg == 0,
        }

    def fn_render_trf_man(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["shp_tot"], 1, 10000)
        to = u.int_in(d["trf_ok"], 0, 10000)
        mo = u.int_in(d["man_ok"], 0, 10000)
        ve = u.int_in(d["val_err"], 0, 10000)
        if None in (st, to, mo, ve) or to > st or mo > st:
            return u.inv(tid, "bad_input")
        bt = st - to
        bm = st - mo
        return {
            "task_id": tid,
            "status": "valid",
            "bad_trf": bt,
            "bad_man": bm,
            "cust_ok": bt == 0 and bm == 0 and ve == 0,
        }

    def fn_render_ctr_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        os = u.int_in(d["ops_scr"], 0, 100)
        ss = u.int_in(d["saf_scr"], 0, 100)
        es = u.int_in(d["env_scr"], 0, 100)
        ms = u.int_in(d["min_scr"], 50, 100)
        if None in (os, ss, es, ms):
            return u.inv(tid, "bad_input")
        avg = u.div_he(os + ss + es, 3)
        low = min(os, ss, es)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_scr": avg,
            "low_scr": low,
            "ctr_pass": low >= ms,
        }

    def fn_render_cns_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["inv_cts"], 1, 10**10)
        wc = u.int_in(d["wo_cts"], 1, 10**10)
        uq = u.int_in(d["use_qty"], 0, 10**7)
        mq = u.int_in(d["max_qty"], 1, 10**7)
        if None in (ic, wc, uq, mq):
            return u.inv(tid, "bad_input")
        over_c = max(0, ic - wc)
        over_q = max(0, uq - mq)
        return {
            "task_id": tid,
            "status": "valid",
            "over_cts": over_c,
            "over_qty": over_q,
            "rev_pass": over_c == 0 and over_q == 0,
        }

    RENDER_FNS = {
        "onet-21332-conduct-site-audits-adherence-safety": fn_render_sit_aud,
        "onet-21360-maintain-metrics-reports-process-documentation": fn_render_met_doc,
        "onet-21361-examine-invoices-shipping-manifests-conformity": fn_render_trf_man,
        "onet-21363-evaluate-contractors-business-partners-operationa": fn_render_ctr_evl,
        "onet-21369-review-invoices-orders-consumption-reports": fn_render_cns_inv,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_env_grw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gm = u.int_in(d["grw_mm"], 0, 10000)
        mm = u.int_in(d["min_mm"], 1, 10000)
        yk = u.int_in(d["yld_kg"], 0, 10**6)
        ph = u.int_in(d["ph_x10"], 10, 140)
        if None in (gm, mm, yk, ph):
            return u.inv(tid, "bad_input")
        gg = max(0, mm - gm)
        ph_ok = 60 <= ph <= 75
        return {
            "task_id": tid,
            "status": "valid",
            "grw_gap": gg,
            "ph_ok": ph_ok,
            "crop_ok": gg == 0 and ph_ok,
        }

    def fn_render_qc_prog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["insp_tot"], 1, 50000)
        pc = u.int_in(d["pass_cnt"], 0, 50000)
        cd = u.int_in(d["crit_def"], 0, 50000)
        mb = u.int_in(d["min_bps"], 5000, 10000)
        if None in (it, pc, cd, mb) or pc > it:
            return u.inv(tid, "bad_input")
        fl = it - pc
        bps = u.div_he(pc * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": fl,
            "pass_bps": bps,
            "qc_pass": bps >= mb and cd == 0,
        }

    def fn_render_prd_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rr = u.int_in(d["rpt_req"], 1, 2000)
        rd = u.int_in(d["rpt_done"], 0, 2000)
        st = u.int_in(d["stf_tot"], 1, 5000)
        ro = u.int_in(d["rec_ok"], 0, 5000)
        if None in (rr, rd, st, ro) or rd > rr or ro > st:
            return u.inv(tid, "bad_input")
        rg = rr - rd
        sg = st - ro
        return {
            "task_id": tid,
            "status": "valid",
            "rpt_gap": rg,
            "rec_gap": sg,
            "adm_pass": rg == 0 and sg == 0,
        }

    def fn_render_prc_dsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["base_cts"], 1, 10**8)
        qc = u.int_in(d["qty_cnt"], 1, 100000)
        db = u.int_in(d["disc_bps"], 0, 8000)
        mc = u.int_in(d["min_cts"], 1, 10**8)
        if None in (bc, qc, db, mc):
            return u.inv(tid, "bad_input")
        unit = u.div_he(bc * (10000 - db), 10000)
        tot = unit * qc
        return {
            "task_id": tid,
            "status": "valid",
            "unit_cts": unit,
            "tot_cts": tot,
            "floor_ok": unit >= mc,
        }

    def fn_render_prd_trk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["run_tot"], 1, 50000)
        to = u.int_in(d["trk_ok"], 0, 50000)
        dc = u.int_in(d["def_cnt"], 0, 50000)
        cd = u.int_in(d["cap_def"], 0, 50000)
        if None in (rt, to, dc, cd) or to > rt:
            return u.inv(tid, "bad_input")
        ut = rt - to
        ov = max(0, dc - cd)
        return {
            "task_id": tid,
            "status": "valid",
            "untrk": ut,
            "over_def": ov,
            "trk_pass": ut == 0 and ov == 0,
        }

    RENDER_FNS = {
        "onet-21370-collect-record-growth-production-environmental": fn_render_env_grw,
        "onet-3327-develop-implement-quality-control-programs": fn_render_qc_prog,
        "onet-38-prepare-maintain-production-reports-personnel": fn_render_prd_rec,
        "onet-4-price-schedules-discount-rates": fn_render_prc_dsc,
        "onet-40-develop-implement-production-tracking-quality": fn_render_prd_trk,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_qc_knw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["ce_hrs"], 0, 500)
        rh = u.int_in(d["req_hrs"], 1, 500)
        st = u.int_in(d["std_tot"], 1, 200)
        sr = u.int_in(d["std_rev"], 0, 200)
        if None in (ch, rh, st, sr) or sr > st:
            return u.inv(tid, "bad_input")
        hg = max(0, rh - ch)
        sg = st - sr
        return {
            "task_id": tid,
            "status": "valid",
            "hrs_gap": hg,
            "std_gap": sg,
            "curr_ok": hg == 0 and sg == 0,
        }

    def fn_render_rec_sys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 10**6)
        bo = u.int_in(d["bak_ok"], 0, 100)
        ub = u.int_in(d["up_bps"], 8000, 10000)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        if None in (rt, bo, ub, ec):
            return u.inv(tid, "bad_input")
        uok = ub >= 9950
        return {
            "task_id": tid,
            "status": "valid",
            "up_ok": uok,
            "sys_pass": uok and bo >= 1 and ec == 0,
        }

    def fn_render_sls_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rev_cts"], 1, 10**11)
        cc = u.int_in(d["cost_cts"], 0, 10**11)
        mb = u.int_in(d["min_bps"], 0, 9000)
        gb = u.int_in(d["grow_bps"], 0, 10000)
        if None in (rc, cc, mb, gb):
            return u.inv(tid, "bad_input")
        prf = rc - cc
        mgn = u.div_he(prf * 10000, rc)
        proj = rc + u.div_he(rc * gb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "prof_cts": prf,
            "mgn_bps": mgn,
            "proj_rev": proj,
            "mgn_ok": mgn >= mb,
        }

    def fn_render_tkt_vfy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tkt_tot"], 1, 50000)
        vc = u.int_in(d["val_cnt"], 0, 50000)
        ec = u.int_in(d["exp_cnt"], 0, 50000)
        dc = u.int_in(d["dup_cnt"], 0, 50000)
        if None in (tt, vc, ec, dc) or vc + ec + dc > tt:
            return u.inv(tid, "bad_input")
        fk = tt - vc - ec - dc
        bps = u.div_he(vc * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "fake_cnt": fk,
            "val_bps": bps,
            "gate_ok": fk == 0 and ec == 0 and dc == 0,
        }

    def fn_render_saf_ord(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pat_cnt"], 1, 5000)
        vc = u.int_in(d["viol_cnt"], 0, 5000)
        rc = u.int_in(d["res_cnt"], 0, 5000)
        is_ = u.int_in(d["inc_sev"], 0, 500)
        if None in (pc, vc, rc, is_) or rc > vc:
            return u.inv(tid, "bad_input")
        op = vc - rc
        return {
            "task_id": tid,
            "status": "valid",
            "open_viol": op,
            "ord_pass": op == 0 and is_ == 0,
        }

    RENDER_FNS = {
        "onet-44-maintain-current-knowledge-quality-control": fn_render_qc_knw,
        "onet-49-develop-maintain-computerized-record-management": fn_render_rec_sys,
        "onet-5-review-operational-records-reports-project": fn_render_sls_prf,
        "onet-5097-examine-tickets-passes-verify-authenticity": fn_render_tkt_vfy,
        "onet-5099-maintain-order-adherence-safety-rules": fn_render_saf_ord,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_att_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["att_cnt"], 1, 100000)
        sc = u.int_in(d["sls_cts"], 0, 10**10)
        rc = u.int_in(d["rcp_cts"], 0, 10**10)
        rp = u.int_in(d["rpr_cnt"], 0, 5000)
        if None in (ac, sc, rc, rp):
            return u.inv(tid, "bad_input")
        var = abs(sc - rc)
        avg = u.div_he(sc, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cts": var,
            "per_att": avg,
            "tied_ok": var == 0,
        }

    def fn_render_rec_fac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tee_tot"], 1, 5000)
        tb = u.int_in(d["tee_bk"], 0, 5000)
        oc = u.int_in(d["ovb_cnt"], 0, 500)
        mb = u.int_in(d["min_bps"], 1000, 10000)
        if None in (tt, tb, oc, mb) or tb > tt:
            return u.inv(tid, "bad_input")
        bps = u.div_he(tb * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "open_tee": tt - tb,
            "book_bps": bps,
            "fac_ok": bps >= mb and oc == 0,
        }

    def fn_render_act_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["evt_tot"], 1, 2000)
        al = u.int_in(d["att_log"], 0, 2000)
        ao = u.int_in(d["act_ok"], 0, 2000)
        co = u.int_in(d["acct_ok"], 0, 2000)
        if None in (et, al, ao, co) or al > et or ao > et or co > et:
            return u.inv(tid, "bad_input")
        gs = (et - al) + (et - ao) + (et - co)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "pln_pass": gs == 0,
        }

    def fn_render_stf_asg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sa = u.int_in(d["stf_av"], 0, 5000)
        sr = u.int_in(d["stf_req"], 1, 5000)
        ea = u.int_in(d["eq_av"], 0, 5000)
        er = u.int_in(d["eq_req"], 1, 5000)
        if None in (sa, sr, ea, er):
            return u.inv(tid, "bad_input")
        sg = max(0, sr - sa)
        eg = max(0, er - ea)
        return {
            "task_id": tid,
            "status": "valid",
            "stf_gap": sg,
            "eq_gap": eg,
            "ready": sg == 0 and eg == 0,
        }

    def fn_render_gov_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cod_tot"], 1, 500)
        po = u.int_in(d["proc_ok"], 0, 500)
        io = u.int_in(d["insp_ok"], 0, 100)
        vc = u.int_in(d["viol_cnt"], 0, 500)
        if None in (ct, po, io, vc) or po > ct:
            return u.inv(tid, "bad_input")
        pg = ct - po
        bps = u.div_he(po * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "proc_gap": pg,
            "proc_bps": bps,
            "code_ok": pg == 0 and io >= 1 and vc == 0,
        }

    RENDER_FNS = {
        "onet-5117-record-details-attendance-sales-receipts": fn_render_att_rec,
        "onet-5133-schedule-use-recreation-facilities-golf": fn_render_rec_fac,
        "onet-5194-prepare-maintain-attendance-activity-planning": fn_render_act_pln,
        "onet-52-establish-schedules-assignments-staff-according": fn_render_stf_asg,
        "onet-5201-review-interpret-government-codes-develop": fn_render_gov_cod,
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
