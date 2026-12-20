#!/usr/bin/env python3
"""Clean-room independent verifier for onet-23316-transmit-claims-payment-further-investigation."""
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

    def fn_check_xmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clm_c"], 100, 10**9)
        a = u.int_in(d["auth_c"], 100, 10**9)
        f = u.int_in(d["flag_n"], 0, 100)
        k = u.int_in(d["docs_ok"], 0, 100)
        if any(v is None for v in (c, a, f, k)):
            return u.inv(tid, "bad_input")
        ex = c - a if c > a else 0
        ok = (a >= c) and (f == 0) and (k >= 2)
        res = {"task_id": tid, "status": "valid"}
        res["over_auth_c"] = ex
        res["pay_now"] = ok
        res["inv_req"] = (c > a) or (f != 0) or (k < 2)
        return res

    def fn_check_pcv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["loss_c"], 100, 10**9)
        x = u.int_in(d["ded_c"], 0, 10**8)
        s = u.int_in(d["sub_lim"], 1000, 10**9)
        e = u.int_in(d["endor_n"], 0, 50)
        if any(v is None for v in (l, x, s, e)):
            return u.inv(tid, "bad_input")
        rem = l - x if l > x else 0
        pay = s if rem > s else rem
        gap = rem - pay if rem > pay else 0
        out = {"task_id": tid, "status": "valid"}
        out["cov_c"] = pay
        out["uncov_c"] = gap
        out["sub_hit"] = s < rem
        return out

    def fn_check_npl(tid, d, u):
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
        a = u.int_in(d["apps_n"], 1, 20000)
        i = u.int_in(d["iss_n"], 0, 20000)
        p = u.int_in(d["pend_n"], 0, 20000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (a, i, p, m)) or i + p > a:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, a)
        rej = a - (i + p)
        res = {"task_id": tid, "status": "valid"}
        res["iss_bps"] = rate
        res["decl_n"] = rej
        res["kpi_met"] = m <= rate
        return res

    def fn_check_ofc(tid, d, u):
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
        b = u.int_in(d["boxes_n"], 1, 50000)
        x = u.int_in(d["lbl_ok"], 0, 50000)
        y = u.int_in(d["loc_ok"], 0, 50000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (b, x, y, m)) or x > b or y > b:
            return u.inv(tid, "bad_input")
        lo = x if x <= y else y
        pct = rhe(lo * 10000, b)
        out = {"task_id": tid, "status": "valid"}
        out["org_bps"] = pct
        out["gap_boxes"] = b - lo
        out["wh_ok"] = m <= pct
        return out

    def fn_check_agc(tid, d, u):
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
        o = u.int_in(d["out_n"], 1, 20000)
        r = u.int_in(d["rpl_n"], 0, 20000)
        e = u.int_in(d["esc_n"], 0, 20000)
        s = u.int_in(d["sla_d"], 1, 90)
        if any(v is None for v in (o, r, e, s)) or r > o or e > o - r:
            return u.inv(tid, "bad_input")
        rem = o - r
        rate = rhe(r * 10000, o)
        res = {"task_id": tid, "status": "valid"}
        res["open_n"] = rem
        res["rpl_bps"] = rate
        res["clean_q"] = (e == 0) and (rate >= 8000)
        return res

    CHECK_FNS = {
        "onet-23316-transmit-claims-payment-further-investigation": fn_check_xmt,
        "onet-23318-review-insurance-policy-coverage": fn_check_pcv,
        "onet-23319-process-record-new-insurance-policies": fn_check_npl,
        "onet-23320-organize-detailed-office-warehouse-records": fn_check_ofc,
        "onet-23322-correspond-insured-agent-obtain-inform": fn_check_agc,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_vsm(tid, d, u):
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
        a = u.int_in(d["age_yr"], 18, 120)
        p = u.int_in(d["princ_c"], 1000, 10**10)
        v = u.int_in(d["prop_c"], 1000, 10**10)
        c = u.int_in(d["ver_cnt"], 0, 10)
        if any(x is None for x in (a, p, v, c)):
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, v)
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rate
        res["over_val"] = v < p
        res["ver_ok"] = (c >= 4) and (p <= v)
        return res

    def fn_check_apl(tid, d, u):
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
        l = u.int_in(d["ltrs_n"], 1, 10000)
        t = u.int_in(d["mat_n"], 0, 10000)
        x = u.int_in(d["disc_n"], 0, 10000)
        m = u.int_in(d["max_dsc"], 0, 5000)
        if any(v is None for v in (l, t, x, m)) or t > l or x > l:
            return u.inv(tid, "bad_input")
        pct = rhe(t * 10000, l)
        out = {"task_id": tid, "status": "valid"}
        out["match_bps"] = pct
        out["unmat_n"] = l - t
        out["exam_ok"] = (t == l) and (x <= m)
        return out

    def fn_check_wks(tid, d, u):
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
        c = u.int_in(d["cells_n"], 1, 200000)
        e = u.int_in(d["ent_n"], 0, 200000)
        r = u.int_in(d["err_n"], 0, 200000)
        m = u.int_in(d["max_bps"], 1, 5000)
        if any(v is None for v in (c, e, r, m)) or e > c or r > e:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, e) if e != 0 else 0
        res = {"task_id": tid, "status": "valid"}
        res["rem_cells"] = c - e
        res["err_bps"] = rate
        res["qa_pass"] = (e == c) and (rate <= m)
        return res

    def fn_check_cxl(tid, d, u):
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
        c = u.int_in(d["cxl_n"], 1, 10000)
        a = u.int_in(d["agt_ok"], 0, 10000)
        k = u.int_in(d["acc_ok"], 0, 10000)
        r = u.int_in(d["ref_c"], 0, 10**9)
        if any(v is None for v in (c, a, k, r)) or a > c or k > c:
            return u.inv(tid, "bad_input")
        lo = a if a <= k else k
        pct = rhe(lo * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["noti_bps"] = pct
        out["gap_n"] = c - lo
        out["all_noti"] = lo == c
        return out

    def fn_check_gvf(tid, d, u):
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
        f = u.int_in(d["frms_n"], 1, 10000)
        s = u.int_in(d["sub_n"], 0, 10000)
        r = u.int_in(d["rej_n"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (f, s, r, m)) or s > f or r > s:
            return u.inv(tid, "bad_input")
        ok = s - r
        rate = rhe(ok * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["acc_n"] = ok
        res["acc_bps"] = rate
        res["filing_ok"] = (rate >= m) and (r == 0)
        return res

    CHECK_FNS = {
        "onet-23323-review-verify-data-age-name": fn_check_vsm,
        "onet-23325-examine-letters-policyholders-agents-original": fn_check_apl,
        "onet-23326-transcribe-data-worksheets-enter-data": fn_check_wks,
        "onet-23327-notify-insurance-agent-accounting-department": fn_check_cxl,
        "onet-23329-process-prepare-submit-business-government": fn_check_gvf,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_ipr(tid, d, u):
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
        x = u.int_in(d["due_c"], 100, 10**9)
        c = u.int_in(d["coll_c"], 0, 10**9)
        r = u.int_in(d["rcpt_n"], 0, 10000)
        p = u.int_in(d["pols_n"], 1, 10000)
        if any(v is None for v in (x, c, r, p)) or r > p:
            return u.inv(tid, "bad_input")
        gap = x - c if x > c else 0
        rate = rhe(r * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["short_c"] = gap
        res["rcpt_bps"] = rate
        res["bind_ok"] = (c >= x) and (r == p)
        return res

    def fn_check_pcm(tid, d, u):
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
        p = u.int_in(d["prem_c"], 100, 10**9)
        r = u.int_in(d["ref_c"], 0, 10**9)
        b = u.int_in(d["com_bps"], 0, 5000)
        a = u.int_in(d["adj_c"], 0, 10**8)
        if any(v is None for v in (p, r, b, a)) or r > p:
            return u.inv(tid, "bad_input")
        tot = (p + a) - r
        fee = rhe(b * tot, 10000)
        out = {"task_id": tid, "status": "valid"}
        out["net_prem_c"] = tot
        out["comm_c"] = fee
        out["remit_c"] = tot - fee
        out["net_pos"] = tot != 0
        return out

    def fn_check_cdb(tid, d, u):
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
        c = u.int_in(d["clms_n"], 1, 50000)
        e = u.int_in(d["ent_n"], 0, 50000)
        x = u.int_in(d["dup_n"], 0, 50000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (c, e, x, m)) or e > c or x > e:
            return u.inv(tid, "bad_input")
        net = e - x
        rate = rhe(net * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["uniq_ent"] = net
        res["ent_bps"] = rate
        res["db_clean"] = (rate >= m) and (x == 0)
        return res

    def fn_check_pfl(tid, d, u):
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
        h = u.int_in(d["hld_n"], 1, 50000)
        f = u.int_in(d["fil_n"], 0, 50000)
        a = u.int_in(d["aud_ok"], 0, 50000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (h, f, a, m)) or f > h or a > f:
            return u.inv(tid, "bad_input")
        pct = rhe(a * 10000, h)
        out = {"task_id": tid, "status": "valid"}
        out["aud_bps"] = pct
        out["miss_fil"] = h - f
        out["rec_pass"] = m <= pct
        return out

    def fn_check_trm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["loss_c"], 100, 10**9)
        x = u.int_in(d["ded_c"], 0, 10**8)
        m = u.int_in(d["lim_c"], 1000, 10**9)
        w = u.int_in(d["wait_ok"], 0, 365)
        if any(v is None for v in (l, x, m, w)):
            return u.inv(tid, "bad_input")
        sub = l - x if l > x else 0
        cap = m if sub > m else sub
        amt = cap if w >= 30 else 0
        res = {"task_id": tid, "status": "valid"}
        res["elig_c"] = sub
        res["pay_c"] = amt
        res["term_cov"] = amt != 0
        return res

    CHECK_FNS = {
        "onet-23330-collect-initial-premiums-issue-receipts": fn_check_ipr,
        "onet-23336-calculate-premiums-refunds-commissions-adjustment": fn_check_pcm,
        "onet-23337-enter-insurance-claims-database": fn_check_cdb,
        "onet-23339-organize-detailed-office-warehouse-records": fn_check_pfl,
        "onet-2587-review-insurance-policy-terms-whether": fn_check_trm,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_lbr(tid, d, u):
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
        s = u.int_in(d["staff_n"], 1, 100000)
        g = u.int_in(d["grv_n"], 1, 10000)
        r = u.int_in(d["res_n"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (s, g, r, m)) or r > g:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, g)
        res = {"task_id": tid, "status": "valid"}
        res["res_bps"] = rate
        res["open_grv"] = g - r
        res["rel_ok"] = m <= rate
        return res

    def fn_check_pmt(tid, d, u):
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
        a = u.int_in(d["ann_c"], 1000, 10**9)
        n = u.int_in(d["pay_n"], 1, 12)
        f = u.int_in(d["fee_c"], 0, 100000)
        b = u.int_in(d["disc_bp"], 0, 3000)
        if any(v is None for v in (a, n, f, b)):
            return u.inv(tid, "bad_input")
        sv = rhe(b * a, 10000) if n == 1 else 0
        sm = (a - sv) + n * f
        inst = rhe(sm, n)
        out = {"task_id": tid, "status": "valid"}
        out["tot_due_c"] = sm
        out["per_pay_c"] = inst
        out["full_disc"] = (n == 1) and (sv != 0)
        return out

    def fn_check_rpe(tid, d, u):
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
        p = u.int_in(d["parts_c"], 0, 10**8)
        h = u.int_in(d["hrs_n"], 1, 500)
        r = u.int_in(d["rate_c"], 100, 100000)
        t = u.int_in(d["tax_bps"], 0, 2000)
        if any(v is None for v in (p, h, r, t)):
            return u.inv(tid, "bad_input")
        lb = r * h
        tx = rhe(t * p, 10000)
        sm = tx + lb + p
        res = {"task_id": tid, "status": "valid"}
        res["labor_c"] = lb
        res["tax_c"] = tx
        res["est_tot_c"] = sm
        res["heavy_lbr"] = p < lb
        return res

    def fn_check_shp(tid, d, u):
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
        s = u.int_in(d["shop_c"], 100, 10**8)
        a = u.int_in(d["adj_c"], 100, 10**8)
        t = u.int_in(d["tol_bps"], 10, 5000)
        p = u.int_in(d["sup_c"], 0, 10**8)
        if any(v is None for v in (s, a, t, p)):
            return u.inv(tid, "bad_input")
        sm = p + s
        df = sm - a if sm >= a else a - sm
        pct = rhe(df * 10000, a)
        out = {"task_id": tid, "status": "valid"}
        out["shop_tot_c"] = sm
        out["gap_bps"] = pct
        out["agreed"] = t >= pct
        return out

    def fn_check_tls(tid, d, u):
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
        r = u.int_in(d["rep_c"], 100, 10**9)
        a = u.int_in(d["acv_c"], 100, 10**9)
        s = u.int_in(d["salv_c"], 0, 10**9)
        t = u.int_in(d["thr_bps"], 4000, 10000)
        if any(v is None for v in (r, a, s, t)) or s > a:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, a)
        res = {"task_id": tid, "status": "valid"}
        res["rep_bps"] = rate
        res["net_tl_c"] = a - s
        res["total_loss"] = (rate >= t) or (s + r >= a)
        return res

    CHECK_FNS = {
        "onet-3361-develop-implement-administer-evaluate-personnel": fn_check_lbr,
        "onet-719-calculate-premiums-establish-payment-method": fn_check_pmt,
        "onet-7246-estimate-parts-labor-repair-damage": fn_check_rpe,
        "onet-7247-review-repair-cost-estimates-automobile": fn_check_shp,
        "onet-7249-evaluate-practicality-repair-opposed-payment": fn_check_tls,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Transmit claims for payment or further investigation": "onet-23316-transmit-claims-payment-further-investigation",
  "Review insurance policy to determine coverage": "onet-23318-review-insurance-policy-coverage",
  "Process and record new insurance policies and claims": "onet-23319-process-record-new-insurance-policies",
  "Organize or work with detailed office or warehouse records": "onet-23320-organize-detailed-office-warehouse-records",
  "Correspond with insured or agent to obtain information or to inform them of account status or changes": "onet-23322-correspond-insured-agent-obtain-inform",
  "Review and verify data, such as age, name, address, and principal sum and value of property": "onet-23323-review-verify-data-age-name",
  "Examine letters from policyholders or agents, original insurance applications": "onet-23325-examine-letters-policyholders-agents-original",
  "Transcribe data to worksheets, and enter data into computer for use in preparing documents and adjusting accounts": "onet-23326-transcribe-data-worksheets-enter-data",
  "Notify insurance agent and accounting department of policy cancellation": "onet-23327-notify-insurance-agent-accounting-department",
  "Process, prepare, and submit business or government forms": "onet-23329-process-prepare-submit-business-government",
  "Collect initial premiums and issue receipts": "onet-23330-collect-initial-premiums-issue-receipts",
  "Calculate premiums, refunds, commissions, adjustments, or new reserve requirements, using insurance rate standards": "onet-23336-calculate-premiums-refunds-commissions-adjustment",
  "Enter insurance- and claims-related information into database systems": "onet-23337-enter-insurance-claims-database",
  "Organize or work with detailed office or warehouse records, maintaining files for each policyholder": "onet-23339-organize-detailed-office-warehouse-records",
  "Review insurance policy terms to determine whether a particular loss is covered by insurance": "onet-2587-review-insurance-policy-terms-whether",
  "Develop, implement, administer, and evaluate personnel and labor relations programs": "onet-3361-develop-implement-administer-evaluate-personnel",
  "Calculate premiums and establish payment method": "onet-719-calculate-premiums-establish-payment-method",
  "Estimate parts and labor to repair damage": "onet-7246-estimate-parts-labor-repair-damage",
  "Review repair cost estimates with automobile repair shop to secure agreement on cost of repairs": "onet-7247-review-repair-cost-estimates-automobile",
  "Evaluate practicality of repair as opposed to payment of market value of vehicle before accident": "onet-7249-evaluate-practicality-repair-opposed-payment"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
