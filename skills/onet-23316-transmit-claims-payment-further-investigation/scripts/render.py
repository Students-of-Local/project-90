#!/usr/bin/env python3
"""Deterministic renderer for onet-23316-transmit-claims-payment-further-investigation."""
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
  "onet-23316-transmit-claims-payment-further-investigation": "onet-23316-transmit-claims-payment-further-investigation",
  "onet-23318-review-insurance-policy-coverage": "onet-23318-review-insurance-policy-coverage",
  "onet-23319-process-record-new-insurance-policies": "onet-23319-process-record-new-insurance-policies",
  "onet-23320-organize-detailed-office-warehouse-records": "onet-23320-organize-detailed-office-warehouse-records",
  "onet-23322-correspond-insured-agent-obtain-inform": "onet-23322-correspond-insured-agent-obtain-inform",
  "onet-23323-review-verify-data-age-name": "onet-23323-review-verify-data-age-name",
  "onet-23325-examine-letters-policyholders-agents-original": "onet-23325-examine-letters-policyholders-agents-original",
  "onet-23326-transcribe-data-worksheets-enter-data": "onet-23326-transcribe-data-worksheets-enter-data",
  "onet-23327-notify-insurance-agent-accounting-department": "onet-23327-notify-insurance-agent-accounting-department",
  "onet-23329-process-prepare-submit-business-government": "onet-23329-process-prepare-submit-business-government",
  "onet-23330-collect-initial-premiums-issue-receipts": "onet-23330-collect-initial-premiums-issue-receipts",
  "onet-23336-calculate-premiums-refunds-commissions-adjustment": "onet-23336-calculate-premiums-refunds-commissions-adjustment",
  "onet-23337-enter-insurance-claims-database": "onet-23337-enter-insurance-claims-database",
  "onet-23339-organize-detailed-office-warehouse-records": "onet-23339-organize-detailed-office-warehouse-records",
  "onet-2587-review-insurance-policy-terms-whether": "onet-2587-review-insurance-policy-terms-whether",
  "onet-3361-develop-implement-administer-evaluate-personnel": "onet-3361-develop-implement-administer-evaluate-personnel",
  "onet-719-calculate-premiums-establish-payment-method": "onet-719-calculate-premiums-establish-payment-method",
  "onet-7246-estimate-parts-labor-repair-damage": "onet-7246-estimate-parts-labor-repair-damage",
  "onet-7247-review-repair-cost-estimates-automobile": "onet-7247-review-repair-cost-estimates-automobile",
  "onet-7249-evaluate-practicality-repair-opposed-payment": "onet-7249-evaluate-practicality-repair-opposed-payment"
}
REQ_FIELDS = {
  "onet-23316-transmit-claims-payment-further-investigation": [
    "clm_c",
    "auth_c",
    "flag_n",
    "docs_ok"
  ],
  "onet-23318-review-insurance-policy-coverage": [
    "loss_c",
    "ded_c",
    "sub_lim",
    "endor_n"
  ],
  "onet-23319-process-record-new-insurance-policies": [
    "apps_n",
    "iss_n",
    "pend_n",
    "min_bps"
  ],
  "onet-23320-organize-detailed-office-warehouse-records": [
    "boxes_n",
    "lbl_ok",
    "loc_ok",
    "min_bps"
  ],
  "onet-23322-correspond-insured-agent-obtain-inform": [
    "out_n",
    "rpl_n",
    "esc_n",
    "sla_d"
  ],
  "onet-23323-review-verify-data-age-name": [
    "age_yr",
    "princ_c",
    "prop_c",
    "ver_cnt"
  ],
  "onet-23325-examine-letters-policyholders-agents-original": [
    "ltrs_n",
    "mat_n",
    "disc_n",
    "max_dsc"
  ],
  "onet-23326-transcribe-data-worksheets-enter-data": [
    "cells_n",
    "ent_n",
    "err_n",
    "max_bps"
  ],
  "onet-23327-notify-insurance-agent-accounting-department": [
    "cxl_n",
    "agt_ok",
    "acc_ok",
    "ref_c"
  ],
  "onet-23329-process-prepare-submit-business-government": [
    "frms_n",
    "sub_n",
    "rej_n",
    "min_bps"
  ],
  "onet-23330-collect-initial-premiums-issue-receipts": [
    "due_c",
    "coll_c",
    "rcpt_n",
    "pols_n"
  ],
  "onet-23336-calculate-premiums-refunds-commissions-adjustment": [
    "prem_c",
    "ref_c",
    "com_bps",
    "adj_c"
  ],
  "onet-23337-enter-insurance-claims-database": [
    "clms_n",
    "ent_n",
    "dup_n",
    "min_bps"
  ],
  "onet-23339-organize-detailed-office-warehouse-records": [
    "hld_n",
    "fil_n",
    "aud_ok",
    "min_bps"
  ],
  "onet-2587-review-insurance-policy-terms-whether": [
    "loss_c",
    "ded_c",
    "lim_c",
    "wait_ok"
  ],
  "onet-3361-develop-implement-administer-evaluate-personnel": [
    "staff_n",
    "grv_n",
    "res_n",
    "min_bps"
  ],
  "onet-719-calculate-premiums-establish-payment-method": [
    "ann_c",
    "pay_n",
    "fee_c",
    "disc_bp"
  ],
  "onet-7246-estimate-parts-labor-repair-damage": [
    "parts_c",
    "hrs_n",
    "rate_c",
    "tax_bps"
  ],
  "onet-7247-review-repair-cost-estimates-automobile": [
    "shop_c",
    "adj_c",
    "tol_bps",
    "sup_c"
  ],
  "onet-7249-evaluate-practicality-repair-opposed-payment": [
    "rep_c",
    "acv_c",
    "salv_c",
    "thr_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-23316-transmit-claims-payment-further-investigation": [
    "auth_c",
    "clm_c",
    "docs_ok",
    "flag_n"
  ],
  "onet-23318-review-insurance-policy-coverage": [
    "ded_c",
    "endor_n",
    "loss_c",
    "sub_lim"
  ],
  "onet-23319-process-record-new-insurance-policies": [
    "apps_n",
    "iss_n",
    "min_bps",
    "pend_n"
  ],
  "onet-23320-organize-detailed-office-warehouse-records": [
    "boxes_n",
    "lbl_ok",
    "loc_ok",
    "min_bps"
  ],
  "onet-23322-correspond-insured-agent-obtain-inform": [
    "esc_n",
    "out_n",
    "rpl_n",
    "sla_d"
  ],
  "onet-23323-review-verify-data-age-name": [
    "age_yr",
    "princ_c",
    "prop_c",
    "ver_cnt"
  ],
  "onet-23325-examine-letters-policyholders-agents-original": [
    "disc_n",
    "ltrs_n",
    "mat_n",
    "max_dsc"
  ],
  "onet-23326-transcribe-data-worksheets-enter-data": [
    "cells_n",
    "ent_n",
    "err_n",
    "max_bps"
  ],
  "onet-23327-notify-insurance-agent-accounting-department": [
    "acc_ok",
    "agt_ok",
    "cxl_n",
    "ref_c"
  ],
  "onet-23329-process-prepare-submit-business-government": [
    "frms_n",
    "min_bps",
    "rej_n",
    "sub_n"
  ],
  "onet-23330-collect-initial-premiums-issue-receipts": [
    "coll_c",
    "due_c",
    "pols_n",
    "rcpt_n"
  ],
  "onet-23336-calculate-premiums-refunds-commissions-adjustment": [
    "adj_c",
    "com_bps",
    "prem_c",
    "ref_c"
  ],
  "onet-23337-enter-insurance-claims-database": [
    "clms_n",
    "dup_n",
    "ent_n",
    "min_bps"
  ],
  "onet-23339-organize-detailed-office-warehouse-records": [
    "aud_ok",
    "fil_n",
    "hld_n",
    "min_bps"
  ],
  "onet-2587-review-insurance-policy-terms-whether": [
    "ded_c",
    "lim_c",
    "loss_c",
    "wait_ok"
  ],
  "onet-3361-develop-implement-administer-evaluate-personnel": [
    "grv_n",
    "min_bps",
    "res_n",
    "staff_n"
  ],
  "onet-719-calculate-premiums-establish-payment-method": [
    "ann_c",
    "disc_bp",
    "fee_c",
    "pay_n"
  ],
  "onet-7246-estimate-parts-labor-repair-damage": [
    "hrs_n",
    "parts_c",
    "rate_c",
    "tax_bps"
  ],
  "onet-7247-review-repair-cost-estimates-automobile": [
    "adj_c",
    "shop_c",
    "sup_c",
    "tol_bps"
  ],
  "onet-7249-evaluate-practicality-repair-opposed-payment": [
    "acv_c",
    "rep_c",
    "salv_c",
    "thr_bps"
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

    def fn_render_xmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clm_c"], 100, 10**9)
        au = u.int_in(d["auth_c"], 100, 10**9)
        fl = u.int_in(d["flag_n"], 0, 100)
        dk = u.int_in(d["docs_ok"], 0, 100)
        if None in (cl, au, fl, dk):
            return u.inv(tid, "bad_input")
        ov = max(0, cl - au)
        pay = cl <= au and fl == 0 and dk >= 2
        return {
            "task_id": tid,
            "status": "valid",
            "over_auth_c": ov,
            "pay_now": pay,
            "inv_req": not pay,
        }

    def fn_render_pcv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ls = u.int_in(d["loss_c"], 100, 10**9)
        dd = u.int_in(d["ded_c"], 0, 10**8)
        sl = u.int_in(d["sub_lim"], 1000, 10**9)
        en = u.int_in(d["endor_n"], 0, 50)
        if None in (ls, dd, sl, en):
            return u.inv(tid, "bad_input")
        net = max(0, ls - dd)
        cov = min(sl, net)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_c": cov,
            "uncov_c": max(0, net - cov),
            "sub_hit": net > sl,
        }

    def fn_render_npl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["apps_n"], 1, 20000)
        is_n = u.int_in(d["iss_n"], 0, 20000)
        pn = u.int_in(d["pend_n"], 0, 20000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ap, is_n, pn, mb) or is_n + pn > ap:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(is_n * 10000, ap)
        dec = ap - is_n - pn
        return {
            "task_id": tid,
            "status": "valid",
            "iss_bps": ibps,
            "decl_n": dec,
            "kpi_met": ibps >= mb,
        }

    def fn_render_ofc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bx = u.int_in(d["boxes_n"], 1, 50000)
        lb = u.int_in(d["lbl_ok"], 0, 50000)
        lc = u.int_in(d["loc_ok"], 0, 50000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (bx, lb, lc, mb) or lb > bx or lc > bx:
            return u.inv(tid, "bad_input")
        both = min(lb, lc)
        obps = u.div_he(both * 10000, bx)
        return {
            "task_id": tid,
            "status": "valid",
            "org_bps": obps,
            "gap_boxes": bx - both,
            "wh_ok": obps >= mb,
        }

    def fn_render_agc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["out_n"], 1, 20000)
        rp = u.int_in(d["rpl_n"], 0, 20000)
        es = u.int_in(d["esc_n"], 0, 20000)
        sl = u.int_in(d["sla_d"], 1, 90)
        if None in (ot, rp, es, sl) or rp > ot or es > ot - rp:
            return u.inv(tid, "bad_input")
        open_n = ot - rp
        rbps = u.div_he(rp * 10000, ot)
        return {
            "task_id": tid,
            "status": "valid",
            "open_n": open_n,
            "rpl_bps": rbps,
            "clean_q": es == 0 and rbps >= 8000,
        }

    RENDER_FNS = {
        "onet-23316-transmit-claims-payment-further-investigation": fn_render_xmt,
        "onet-23318-review-insurance-policy-coverage": fn_render_pcv,
        "onet-23319-process-record-new-insurance-policies": fn_render_npl,
        "onet-23320-organize-detailed-office-warehouse-records": fn_render_ofc,
        "onet-23322-correspond-insured-agent-obtain-inform": fn_render_agc,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_vsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["age_yr"], 18, 120)
        pr = u.int_in(d["princ_c"], 1000, 10**10)
        pv = u.int_in(d["prop_c"], 1000, 10**10)
        vc = u.int_in(d["ver_cnt"], 0, 10)
        if None in (ag, pr, pv, vc):
            return u.inv(tid, "bad_input")
        ltv = u.div_he(pr * 10000, pv)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": ltv,
            "over_val": pr > pv,
            "ver_ok": vc >= 4 and pr <= pv,
        }

    def fn_render_apl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["ltrs_n"], 1, 10000)
        mt = u.int_in(d["mat_n"], 0, 10000)
        ds = u.int_in(d["disc_n"], 0, 10000)
        md = u.int_in(d["max_dsc"], 0, 5000)
        if None in (lt, mt, ds, md) or mt > lt or ds > lt:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "unmat_n": lt - mt,
            "exam_ok": mt == lt and ds <= md,
        }

    def fn_render_wks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["cells_n"], 1, 200000)
        en = u.int_in(d["ent_n"], 0, 200000)
        er = u.int_in(d["err_n"], 0, 200000)
        mb = u.int_in(d["max_bps"], 1, 5000)
        if None in (cl, en, er, mb) or en > cl or er > en:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(er * 10000, en) if en > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cells": cl - en,
            "err_bps": ebps,
            "qa_pass": en == cl and ebps <= mb,
        }

    def fn_render_cxl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cx = u.int_in(d["cxl_n"], 1, 10000)
        ag = u.int_in(d["agt_ok"], 0, 10000)
        ac = u.int_in(d["acc_ok"], 0, 10000)
        rf = u.int_in(d["ref_c"], 0, 10**9)
        if None in (cx, ag, ac, rf) or ag > cx or ac > cx:
            return u.inv(tid, "bad_input")
        both = min(ag, ac)
        nbps = u.div_he(both * 10000, cx)
        return {
            "task_id": tid,
            "status": "valid",
            "noti_bps": nbps,
            "gap_n": cx - both,
            "all_noti": both == cx,
        }

    def fn_render_gvf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.int_in(d["frms_n"], 1, 10000)
        sb = u.int_in(d["sub_n"], 0, 10000)
        rj = u.int_in(d["rej_n"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (fr, sb, rj, mb) or sb > fr or rj > sb:
            return u.inv(tid, "bad_input")
        acc = sb - rj
        abps = u.div_he(acc * 10000, fr)
        return {
            "task_id": tid,
            "status": "valid",
            "acc_n": acc,
            "acc_bps": abps,
            "filing_ok": abps >= mb and rj == 0,
        }

    RENDER_FNS = {
        "onet-23323-review-verify-data-age-name": fn_render_vsm,
        "onet-23325-examine-letters-policyholders-agents-original": fn_render_apl,
        "onet-23326-transcribe-data-worksheets-enter-data": fn_render_wks,
        "onet-23327-notify-insurance-agent-accounting-department": fn_render_cxl,
        "onet-23329-process-prepare-submit-business-government": fn_render_gvf,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_ipr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        du = u.int_in(d["due_c"], 100, 10**9)
        cl = u.int_in(d["coll_c"], 0, 10**9)
        rc = u.int_in(d["rcpt_n"], 0, 10000)
        pl = u.int_in(d["pols_n"], 1, 10000)
        if None in (du, cl, rc, pl) or rc > pl:
            return u.inv(tid, "bad_input")
        short = max(0, du - cl)
        rbps = u.div_he(rc * 10000, pl)
        return {
            "task_id": tid,
            "status": "valid",
            "short_c": short,
            "rcpt_bps": rbps,
            "bind_ok": short == 0 and rc == pl,
        }

    def fn_render_pcm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prem_c"], 100, 10**9)
        rf = u.int_in(d["ref_c"], 0, 10**9)
        cb = u.int_in(d["com_bps"], 0, 5000)
        ad = u.int_in(d["adj_c"], 0, 10**8)
        if None in (pr, rf, cb, ad) or rf > pr:
            return u.inv(tid, "bad_input")
        net = pr - rf + ad
        com = u.div_he(net * cb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "net_prem_c": net,
            "comm_c": com,
            "remit_c": net - com,
            "net_pos": net > 0,
        }

    def fn_render_cdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clms_n"], 1, 50000)
        en = u.int_in(d["ent_n"], 0, 50000)
        dp = u.int_in(d["dup_n"], 0, 50000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (cl, en, dp, mb) or en > cl or dp > en:
            return u.inv(tid, "bad_input")
        clean = en - dp
        cbps = u.div_he(clean * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_ent": clean,
            "ent_bps": cbps,
            "db_clean": cbps >= mb and dp == 0,
        }

    def fn_render_pfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hl = u.int_in(d["hld_n"], 1, 50000)
        fl = u.int_in(d["fil_n"], 0, 50000)
        au = u.int_in(d["aud_ok"], 0, 50000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (hl, fl, au, mb) or fl > hl or au > fl:
            return u.inv(tid, "bad_input")
        abps = u.div_he(au * 10000, hl)
        return {
            "task_id": tid,
            "status": "valid",
            "aud_bps": abps,
            "miss_fil": hl - fl,
            "rec_pass": abps >= mb,
        }

    def fn_render_trm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ls = u.int_in(d["loss_c"], 100, 10**9)
        dd = u.int_in(d["ded_c"], 0, 10**8)
        lm = u.int_in(d["lim_c"], 1000, 10**9)
        wt = u.int_in(d["wait_ok"], 0, 365)
        if None in (ls, dd, lm, wt):
            return u.inv(tid, "bad_input")
        net = max(0, ls - dd)
        pay = min(lm, net) if wt >= 30 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "elig_c": net,
            "pay_c": pay,
            "term_cov": pay > 0,
        }

    RENDER_FNS = {
        "onet-23330-collect-initial-premiums-issue-receipts": fn_render_ipr,
        "onet-23336-calculate-premiums-refunds-commissions-adjustment": fn_render_pcm,
        "onet-23337-enter-insurance-claims-database": fn_render_cdb,
        "onet-23339-organize-detailed-office-warehouse-records": fn_render_pfl,
        "onet-2587-review-insurance-policy-terms-whether": fn_render_trm,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_lbr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["staff_n"], 1, 100000)
        gr = u.int_in(d["grv_n"], 1, 10000)
        rs = u.int_in(d["res_n"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (st, gr, rs, mb) or rs > gr:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rs * 10000, gr)
        return {
            "task_id": tid,
            "status": "valid",
            "res_bps": rbps,
            "open_grv": gr - rs,
            "rel_ok": rbps >= mb,
        }

    def fn_render_pmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        an = u.int_in(d["ann_c"], 1000, 10**9)
        pn = u.int_in(d["pay_n"], 1, 12)
        fe = u.int_in(d["fee_c"], 0, 100000)
        db = u.int_in(d["disc_bp"], 0, 3000)
        if None in (an, pn, fe, db):
            return u.inv(tid, "bad_input")
        disc = u.div_he(an * db, 10000) if pn == 1 else 0
        tot = an - disc + fe * pn
        each = u.div_he(tot, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_due_c": tot,
            "per_pay_c": each,
            "full_disc": pn == 1 and disc > 0,
        }

    def fn_render_rpe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts_c"], 0, 10**8)
        hr = u.int_in(d["hrs_n"], 1, 500)
        rt = u.int_in(d["rate_c"], 100, 100000)
        tb = u.int_in(d["tax_bps"], 0, 2000)
        if None in (pt, hr, rt, tb):
            return u.inv(tid, "bad_input")
        lbr = hr * rt
        tax = u.div_he(pt * tb, 10000)
        tot = pt + lbr + tax
        return {
            "task_id": tid,
            "status": "valid",
            "labor_c": lbr,
            "tax_c": tax,
            "est_tot_c": tot,
            "heavy_lbr": lbr > pt,
        }

    def fn_render_shp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shop_c"], 100, 10**8)
        aj = u.int_in(d["adj_c"], 100, 10**8)
        tb = u.int_in(d["tol_bps"], 10, 5000)
        sp = u.int_in(d["sup_c"], 0, 10**8)
        if None in (sh, aj, tb, sp):
            return u.inv(tid, "bad_input")
        tot = sh + sp
        gap = abs(tot - aj)
        gbps = u.div_he(gap * 10000, aj)
        return {
            "task_id": tid,
            "status": "valid",
            "shop_tot_c": tot,
            "gap_bps": gbps,
            "agreed": gbps <= tb,
        }

    def fn_render_tls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["rep_c"], 100, 10**9)
        ac = u.int_in(d["acv_c"], 100, 10**9)
        sv = u.int_in(d["salv_c"], 0, 10**9)
        th = u.int_in(d["thr_bps"], 4000, 10000)
        if None in (rp, ac, sv, th) or sv > ac:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rp * 10000, ac)
        tl = rbps >= th or rp + sv >= ac
        return {
            "task_id": tid,
            "status": "valid",
            "rep_bps": rbps,
            "net_tl_c": ac - sv,
            "total_loss": tl,
        }

    RENDER_FNS = {
        "onet-3361-develop-implement-administer-evaluate-personnel": fn_render_lbr,
        "onet-719-calculate-premiums-establish-payment-method": fn_render_pmt,
        "onet-7246-estimate-parts-labor-repair-damage": fn_render_rpe,
        "onet-7247-review-repair-cost-estimates-automobile": fn_render_shp,
        "onet-7249-evaluate-practicality-repair-opposed-payment": fn_render_tls,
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
