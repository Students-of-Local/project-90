#!/usr/bin/env python3
"""Clean-room independent verifier for onet-772-review-legal-publications-perform-database."""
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
  "onet-772-review-legal-publications-perform-database": "onet-772-review-legal-publications-perform-database",
  "onet-774-complete-various-forms-accident-reports": "onet-774-complete-various-forms-accident-reports",
  "onet-797-compute-verify-totals-report-forms": "onet-797-compute-verify-totals-report-forms",
  "onet-807-use-data-entry-devices-optical": "onet-807-use-data-entry-devices-optical",
  "onet-828-compile-copy-sort-file-records": "onet-828-compile-copy-sort-file-records",
  "onet-831-compute-record-proofread-data-records": "onet-831-compute-record-proofread-data-records",
  "onet-834-review-files-records-documents-obtain": "onet-834-review-files-records-documents-obtain",
  "onet-837-complete-schedules-manage-calendars-arrange": "onet-837-complete-schedules-manage-calendars-arrange",
  "onet-838-process-prepare-documents-business-government": "onet-838-process-prepare-documents-business-government",
  "onet-9713-prepare-issue-schedules-deadlines-duty": "onet-9713-prepare-issue-schedules-deadlines-duty",
  "onet-9715-compute-figures-balances-totals-commissions": "onet-9715-compute-figures-balances-totals-commissions",
  "onet-9718-analyze-financial-establishments-departments-provi": "onet-9718-analyze-financial-establishments-departments-provi",
  "onet-9724-develop-schedules-according-budgets-workloads": "onet-9724-develop-schedules-according-budgets-workloads",
  "onet-9734-interpret-explain-eligibility-requirements-applica": "onet-9734-interpret-explain-eligibility-requirements-applica",
  "onet-9736-compile-record-evaluate-personal-financial": "onet-9736-compile-record-evaluate-personal-financial",
  "onet-9741-prepare-applications-forms-applicants-purposes": "onet-9741-prepare-applications-forms-applicants-purposes",
  "onet-9744-compute-authorize-amounts-assistance-programs": "onet-9744-compute-authorize-amounts-assistance-programs",
  "onet-9788-compute-analyze-data-statistical-formulas": "onet-9788-compute-analyze-data-statistical-formulas",
  "onet-9789-enter-data-computers-use-analyses": "onet-9789-enter-data-computers-use-analyses",
  "onet-9790-compile-statistics-source-production-sales": "onet-9790-compile-statistics-source-production-sales"
}
REQ_FIELDS = {
  "onet-772-review-legal-publications-perform-database": [
    "cit_tot",
    "cit_rel",
    "ovr_cnt",
    "age_yrs"
  ],
  "onet-774-complete-various-forms-accident-reports": [
    "frm_tot",
    "fld_ok",
    "sig_ok",
    "att_ok"
  ],
  "onet-797-compute-verify-totals-report-forms": [
    "sub_cts",
    "tax_cts",
    "fee_cts",
    "rpt_cts"
  ],
  "onet-807-use-data-entry-devices-optical": [
    "pg_tot",
    "scn_ok",
    "ocr_bps",
    "ed_cnt"
  ],
  "onet-828-compile-copy-sort-file-records": [
    "rec_tot",
    "srt_ok",
    "fil_ok",
    "dup_cnt"
  ],
  "onet-831-compute-record-proofread-data-records": [
    "row_tot",
    "prf_ok",
    "typ_cnt",
    "sum_ok"
  ],
  "onet-834-review-files-records-documents-obtain": [
    "req_tot",
    "ans_ok",
    "sla_ok",
    "esc_cnt"
  ],
  "onet-837-complete-schedules-manage-calendars-arrange": [
    "apt_tot",
    "cnf_ok",
    "ovl_cnt",
    "buf_min"
  ],
  "onet-838-process-prepare-documents-business-government": [
    "clm_cts",
    "rcp_cts",
    "cap_cts",
    "pol_ok"
  ],
  "onet-9713-prepare-issue-schedules-deadlines-duty": [
    "shf_req",
    "shf_cov",
    "ot_hrs",
    "dl_late"
  ],
  "onet-9715-compute-figures-balances-totals-commissions": [
    "sls_cts",
    "ret_cts",
    "com_bps",
    "adv_cts"
  ],
  "onet-9718-analyze-financial-establishments-departments-provi": [
    "bgt_cts",
    "act_cts",
    "enc_cts",
    "res_cts"
  ],
  "onet-9724-develop-schedules-according-budgets-workloads": [
    "wrk_hrs",
    "cap_hrs",
    "rate_ct",
    "bgt_cts"
  ],
  "onet-9734-interpret-explain-eligibility-requirements-applica": [
    "inc_cts",
    "cap_cts",
    "doc_ok",
    "res_mo"
  ],
  "onet-9736-compile-record-evaluate-personal-financial": [
    "ast_cts",
    "lia_cts",
    "ver_cnt",
    "tot_cnt"
  ],
  "onet-9741-prepare-applications-forms-applicants-purposes": [
    "sec_tot",
    "sec_ok",
    "id_ok",
    "fee_ok"
  ],
  "onet-9744-compute-authorize-amounts-assistance-programs": [
    "hh_sz",
    "base_ct",
    "ded_cts",
    "cap_cts"
  ],
  "onet-9788-compute-analyze-data-statistical-formulas": [
    "val_sum",
    "val_cnt",
    "min_val",
    "max_val"
  ],
  "onet-9789-enter-data-computers-use-analyses": [
    "rec_tot",
    "ent_ok",
    "key_err",
    "dup_row"
  ],
  "onet-9790-compile-statistics-source-production-sales": [
    "prd_tot",
    "sls_tot",
    "src_ok",
    "src_tot"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-772-review-legal-publications-perform-database": [
    "age_yrs",
    "cit_rel",
    "cit_tot",
    "ovr_cnt"
  ],
  "onet-774-complete-various-forms-accident-reports": [
    "att_ok",
    "fld_ok",
    "frm_tot",
    "sig_ok"
  ],
  "onet-797-compute-verify-totals-report-forms": [
    "fee_cts",
    "rpt_cts",
    "sub_cts",
    "tax_cts"
  ],
  "onet-807-use-data-entry-devices-optical": [
    "ed_cnt",
    "ocr_bps",
    "pg_tot",
    "scn_ok"
  ],
  "onet-828-compile-copy-sort-file-records": [
    "dup_cnt",
    "fil_ok",
    "rec_tot",
    "srt_ok"
  ],
  "onet-831-compute-record-proofread-data-records": [
    "prf_ok",
    "row_tot",
    "sum_ok",
    "typ_cnt"
  ],
  "onet-834-review-files-records-documents-obtain": [
    "ans_ok",
    "esc_cnt",
    "req_tot",
    "sla_ok"
  ],
  "onet-837-complete-schedules-manage-calendars-arrange": [
    "apt_tot",
    "buf_min",
    "cnf_ok",
    "ovl_cnt"
  ],
  "onet-838-process-prepare-documents-business-government": [
    "cap_cts",
    "clm_cts",
    "pol_ok",
    "rcp_cts"
  ],
  "onet-9713-prepare-issue-schedules-deadlines-duty": [
    "dl_late",
    "ot_hrs",
    "shf_cov",
    "shf_req"
  ],
  "onet-9715-compute-figures-balances-totals-commissions": [
    "adv_cts",
    "com_bps",
    "ret_cts",
    "sls_cts"
  ],
  "onet-9718-analyze-financial-establishments-departments-provi": [
    "act_cts",
    "bgt_cts",
    "enc_cts",
    "res_cts"
  ],
  "onet-9724-develop-schedules-according-budgets-workloads": [
    "bgt_cts",
    "cap_hrs",
    "rate_ct",
    "wrk_hrs"
  ],
  "onet-9734-interpret-explain-eligibility-requirements-applica": [
    "cap_cts",
    "doc_ok",
    "inc_cts",
    "res_mo"
  ],
  "onet-9736-compile-record-evaluate-personal-financial": [
    "ast_cts",
    "lia_cts",
    "tot_cnt",
    "ver_cnt"
  ],
  "onet-9741-prepare-applications-forms-applicants-purposes": [
    "fee_ok",
    "id_ok",
    "sec_ok",
    "sec_tot"
  ],
  "onet-9744-compute-authorize-amounts-assistance-programs": [
    "base_ct",
    "cap_cts",
    "ded_cts",
    "hh_sz"
  ],
  "onet-9788-compute-analyze-data-statistical-formulas": [
    "max_val",
    "min_val",
    "val_cnt",
    "val_sum"
  ],
  "onet-9789-enter-data-computers-use-analyses": [
    "dup_row",
    "ent_ok",
    "key_err",
    "rec_tot"
  ],
  "onet-9790-compile-statistics-source-production-sales": [
    "prd_tot",
    "sls_tot",
    "src_ok",
    "src_tot"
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

    def fn_check_leg_pub(tid, d, u):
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
        t = u.int_in(d["cit_tot"], 1, 5000)
        r = u.int_in(d["cit_rel"], 0, 5000)
        o = u.int_in(d["ovr_cnt"], 0, 5000)
        y = u.int_in(d["age_yrs"], 0, 100)
        if any(x is None for x in (t, r, o, y)) or r > t or o > r:
            return u.inv(tid, "bad_input")
        live = r - o
        pct = rhe(live * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "good_cit": live,
            "rel_bps": pct,
            "auth_ok": (live > 0) and not (o >= 1) and not (y > 15),
        }

    def fn_check_acc_frm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["frm_tot"], 1, 2000)
        f = u.int_in(d["fld_ok"], 0, 2000)
        s = u.int_in(d["sig_ok"], 0, 2000)
        a = u.int_in(d["att_ok"], 0, 2000)
        if any(x is None for x in (n, f, s, a)) or f > n or s > n or a > n:
            return u.inv(tid, "bad_input")
        tot = 3 * n - (f + s + a)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "pkt_ok": not (tot >= 1),
        }

    def fn_check_rpt_tot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sub_cts"], 0, 10**8)
        t = u.int_in(d["tax_cts"], 0, 10**8)
        f = u.int_in(d["fee_cts"], 0, 10**8)
        r = u.int_in(d["rpt_cts"], 0, 3 * 10**8)
        if any(x is None for x in (s, t, f, r)):
            return u.inv(tid, "bad_input")
        exp = sum((s, t, f))
        delta = r - exp
        return {
            "task_id": tid,
            "status": "valid",
            "calc_cts": exp,
            "var_cts": delta,
            "tie_ok": abs(delta) < 1,
        }

    def fn_check_opt_scn(tid, d, u):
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
        p = u.int_in(d["pg_tot"], 1, 20000)
        s = u.int_in(d["scn_ok"], 0, 20000)
        o = u.int_in(d["ocr_bps"], 0, 10000)
        e = u.int_in(d["ed_cnt"], 0, 20000)
        if any(x is None for x in (p, s, o, e)) or s > p or e > p:
            return u.inv(tid, "bad_input")
        short = p - s
        rate = rhe(s * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "scn_gap": short,
            "scn_bps": rate,
            "ocr_ok": (short + e) == 0 and (o > 9799),
        }

    def fn_check_rec_fil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rec_tot"], 1, 50000)
        s = u.int_in(d["srt_ok"], 0, 50000)
        f = u.int_in(d["fil_ok"], 0, 50000)
        p = u.int_in(d["dup_cnt"], 0, 50000)
        if any(x is None for x in (r, s, f, p)) or s > r or f > r or p > r:
            return u.inv(tid, "bad_input")
        gap = 2 * r - (s + f)
        return {
            "task_id": tid,
            "status": "valid",
            "unfil_sum": gap,
            "fil_pass": (gap + p) == 0,
        }

    CHECK_FNS = {
        "onet-772-review-legal-publications-perform-database": fn_check_leg_pub,
        "onet-774-complete-various-forms-accident-reports": fn_check_acc_frm,
        "onet-797-compute-verify-totals-report-forms": fn_check_rpt_tot,
        "onet-807-use-data-entry-devices-optical": fn_check_opt_scn,
        "onet-828-compile-copy-sort-file-records": fn_check_rec_fil,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_prf_dat(tid, d, u):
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
        r = u.int_in(d["row_tot"], 1, 50000)
        p = u.int_in(d["prf_ok"], 0, 50000)
        t = u.int_in(d["typ_cnt"], 0, 50000)
        s = u.int_in(d["sum_ok"], 0, 1)
        if any(x is None for x in (r, p, t, s)) or p > r:
            return u.inv(tid, "bad_input")
        short = r - p
        rate = rhe(p * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "prf_gap": short,
            "prf_bps": rate,
            "qa_pass": (short + t) == 0 and (s > 0),
        }

    def fn_check_doc_req(tid, d, u):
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
        t = u.int_in(d["req_tot"], 1, 10000)
        a = u.int_in(d["ans_ok"], 0, 10000)
        s = u.int_in(d["sla_ok"], 0, 10000)
        e = u.int_in(d["esc_cnt"], 0, 10000)
        if any(x is None for x in (t, a, s, e)) or a > t or s > a:
            return u.inv(tid, "bad_input")
        left = t - a
        pct = rhe(s * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "open_req": left,
            "sla_bps": pct,
            "req_pass": (left + e) == 0 and (pct > 9499),
        }

    def fn_check_cal_apt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["apt_tot"], 1, 500)
        c = u.int_in(d["cnf_ok"], 0, 500)
        v = u.int_in(d["ovl_cnt"], 0, 500)
        b = u.int_in(d["buf_min"], 0, 120)
        if any(x is None for x in (a, c, v, b)) or c > a:
            return u.inv(tid, "bad_input")
        gap = a - c
        return {
            "task_id": tid,
            "status": "valid",
            "unconf": gap,
            "cal_ok": (gap + v) == 0 and (b > 9),
        }

    def fn_check_exp_doc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clm_cts"], 1, 10**7)
        r = u.int_in(d["rcp_cts"], 0, 10**7)
        k = u.int_in(d["cap_cts"], 1, 10**7)
        p = u.int_in(d["pol_ok"], 0, 1)
        if any(x is None for x in (c, r, k, p)):
            return u.inv(tid, "bad_input")
        lo = c if c < r else r
        pay = lo if lo < k else k
        ov = c - k if c > k else 0
        return {
            "task_id": tid,
            "status": "valid",
            "appr_cts": pay,
            "over_cts": ov,
            "exp_ok": not (ov >= 1) and not (r < c) and (p > 0),
        }

    def fn_check_stf_sch(tid, d, u):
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
        r = u.int_in(d["shf_req"], 1, 1000)
        c = u.int_in(d["shf_cov"], 0, 1000)
        o = u.int_in(d["ot_hrs"], 0, 500)
        l = u.int_in(d["dl_late"], 0, 500)
        if any(x is None for x in (r, c, o, l)) or c > r:
            return u.inv(tid, "bad_input")
        un = r - c
        pct = rhe(c * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_gap": un,
            "cov_bps": pct,
            "sch_ok": (un + l) == 0 and not (o > 10),
        }

    CHECK_FNS = {
        "onet-831-compute-record-proofread-data-records": fn_check_prf_dat,
        "onet-834-review-files-records-documents-obtain": fn_check_doc_req,
        "onet-837-complete-schedules-manage-calendars-arrange": fn_check_cal_apt,
        "onet-838-process-prepare-documents-business-government": fn_check_exp_doc,
        "onet-9713-prepare-issue-schedules-deadlines-duty": fn_check_stf_sch,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_com_fig(tid, d, u):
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
        s = u.int_in(d["sls_cts"], 1, 10**8)
        r = u.int_in(d["ret_cts"], 0, 10**8)
        b = u.int_in(d["com_bps"], 0, 5000)
        v = u.int_in(d["adv_cts"], 0, 10**8)
        if any(x is None for x in (s, r, b, v)) or r > s:
            return u.inv(tid, "bad_input")
        ns = s - r
        cm = rhe(ns * b, 10000)
        due = cm - v if cm > v else 0
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": ns,
            "com_cts": cm,
            "pay_cts": due,
            "clawback": v > cm,
        }

    def fn_check_fin_bgt(tid, d, u):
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
        b = u.int_in(d["bgt_cts"], 1, 10**9)
        a = u.int_in(d["act_cts"], 0, 10**9)
        e = u.int_in(d["enc_cts"], 0, 10**9)
        r = u.int_in(d["res_cts"], 0, 10**9)
        if any(x is None for x in (b, a, e, r)):
            return u.inv(tid, "bad_input")
        tot = a + e
        free = b - (tot + r)
        pct = rhe(tot * 10000, b)
        return {
            "task_id": tid,
            "status": "valid",
            "used_cts": tot,
            "rem_cts": free,
            "use_bps": pct,
            "bgt_ok": not (free < 0),
        }

    def fn_check_wkl_sch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wrk_hrs"], 1, 10000)
        c = u.int_in(d["cap_hrs"], 1, 10000)
        r = u.int_in(d["rate_ct"], 100, 100000)
        b = u.int_in(d["bgt_cts"], 1, 10**9)
        if any(x is None for x in (w, c, r, b)):
            return u.inv(tid, "bad_input")
        spend = w * r
        short = w - c if w > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "cost_cts": spend,
            "hrs_gap": short,
            "plan_ok": not (short >= 1) and not (spend > b),
        }

    def fn_check_elg_inf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inc_cts"], 0, 10**8)
        c = u.int_in(d["cap_cts"], 1, 10**8)
        o = u.int_in(d["doc_ok"], 0, 1)
        m = u.int_in(d["res_mo"], 0, 600)
        if any(x is None for x in (i, c, o, m)):
            return u.inv(tid, "bad_input")
        room = c - i
        return {
            "task_id": tid,
            "status": "valid",
            "head_cts": room,
            "elg_ok": not (room < 0) and (o > 0) and (m > 5),
        }

    def fn_check_fin_acc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["ast_cts"], 0, 10**9)
        l = u.int_in(d["lia_cts"], 0, 10**9)
        v = u.int_in(d["ver_cnt"], 0, 500)
        t = u.int_in(d["tot_cnt"], 1, 500)
        if any(x is None for x in (a, l, v, t)) or v > t:
            return u.inv(tid, "bad_input")
        eq = a - l
        rem = t - v
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": eq,
            "unver": rem,
            "fin_ok": not (rem >= 1) and not (eq < 0),
        }

    CHECK_FNS = {
        "onet-9715-compute-figures-balances-totals-commissions": fn_check_com_fig,
        "onet-9718-analyze-financial-establishments-departments-provi": fn_check_fin_bgt,
        "onet-9724-develop-schedules-according-budgets-workloads": fn_check_wkl_sch,
        "onet-9734-interpret-explain-eligibility-requirements-applica": fn_check_elg_inf,
        "onet-9736-compile-record-evaluate-personal-financial": fn_check_fin_acc,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_app_frm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["sec_tot"], 1, 100)
        o = u.int_in(d["sec_ok"], 0, 100)
        i = u.int_in(d["id_ok"], 0, 1)
        f = u.int_in(d["fee_ok"], 0, 1)
        if any(x is None for x in (t, o, i, f)) or o > t:
            return u.inv(tid, "bad_input")
        short = t - o
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gap": short,
            "app_ok": not (short >= 1) and (i + f == 2),
        }

    def fn_check_ast_amt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hh_sz"], 1, 20)
        b = u.int_in(d["base_ct"], 100, 500000)
        e = u.int_in(d["ded_cts"], 0, 500000)
        k = u.int_in(d["cap_cts"], 100, 2000000)
        if any(x is None for x in (h, b, e, k)):
            return u.inv(tid, "bad_input")
        diff = h * b - e
        net = diff if diff > 0 else 0
        grant = k if net > k else net
        return {
            "task_id": tid,
            "status": "valid",
            "raw_cts": net,
            "auth_cts": grant,
            "capped": not (net <= k),
        }

    def fn_check_sta_frm(tid, d, u):
        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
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
        s = u.int_in(d["val_sum"], -10**8, 10**8)
        c = u.int_in(d["val_cnt"], 1, 10000)
        lo = u.int_in(d["min_val"], -10**6, 10**6)
        hi = u.int_in(d["max_val"], -10**6, 10**6)
        if any(x is None for x in (s, c, lo, hi)) or lo > hi or s < lo * c or s > hi * c:
            return u.inv(tid, "bad_input")
        mu = rhe(s, c)
        wd = hi - lo
        return {
            "task_id": tid,
            "status": "valid",
            "mean_val": mu,
            "span_val": wd,
            "bnd_ok": not (mu < lo or mu > hi),
        }

    def fn_check_dat_ent(tid, d, u):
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
        t = u.int_in(d["rec_tot"], 1, 50000)
        e = u.int_in(d["ent_ok"], 0, 50000)
        k = u.int_in(d["key_err"], 0, 50000)
        p = u.int_in(d["dup_row"], 0, 50000)
        if any(x is None for x in (t, e, k, p)) or e > t:
            return u.inv(tid, "bad_input")
        left = t - e
        pct = rhe(e * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "ent_gap": left,
            "ent_bps": pct,
            "ent_pass": (left + k + p) == 0,
        }

    def fn_check_cmp_sta(tid, d, u):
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
        p = u.int_in(d["prd_tot"], 1, 10**7)
        s = u.int_in(d["sls_tot"], 0, 10**7)
        o = u.int_in(d["src_ok"], 0, 500)
        t = u.int_in(d["src_tot"], 1, 500)
        if any(x is None for x in (p, s, o, t)) or o > t:
            return u.inv(tid, "bad_input")
        bal = p - s
        rate = rhe(s * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "inv_net": bal,
            "sell_bps": rate,
            "src_pass": not (t - o >= 1),
        }

    CHECK_FNS = {
        "onet-9741-prepare-applications-forms-applicants-purposes": fn_check_app_frm,
        "onet-9744-compute-authorize-amounts-assistance-programs": fn_check_ast_amt,
        "onet-9788-compute-analyze-data-statistical-formulas": fn_check_sta_frm,
        "onet-9789-enter-data-computers-use-analyses": fn_check_dat_ent,
        "onet-9790-compile-statistics-source-production-sales": fn_check_cmp_sta,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Review legal publications and perform database searches to identify laws and court decisions relevant": "onet-772-review-legal-publications-perform-database",
  "Complete various forms, such as accident reports, trial and courtroom requests, and applications for clients": "onet-774-complete-various-forms-accident-reports",
  "Compute and verify totals on report forms, requisitions, or bills, using adding machine or calculator": "onet-797-compute-verify-totals-report-forms",
  "Use data entry devices, such as optical scanners, to input data into computers for revision or editing": "onet-807-use-data-entry-devices-optical",
  "Compile, copy, sort, and file records of office activities, business transactions, and other activities": "onet-828-compile-copy-sort-file-records",
  "Compute, record, and proofread data and other information, such as records or reports": "onet-831-compute-record-proofread-data-records",
  "Review files, records, and other documents to obtain information to respond to requests": "onet-834-review-files-records-documents-obtain",
  "Complete work schedules, manage calendars, and arrange appointments": "onet-837-complete-schedules-manage-calendars-arrange",
  "Process and prepare documents, such as business or government forms and expense reports": "onet-838-process-prepare-documents-business-government",
  "Prepare and issue work schedules, deadlines, and duty assignments for office or administrative staff": "onet-9713-prepare-issue-schedules-deadlines-duty",
  "Compute figures such as balances, totals, or commissions": "onet-9715-compute-figures-balances-totals-commissions",
  "Analyze financial activities of establishments or departments and provide input into budget planning and": "onet-9718-analyze-financial-establishments-departments-provi",
  "Develop work schedules according to budgets and workloads": "onet-9724-develop-schedules-according-budgets-workloads",
  "Interpret and explain information such as eligibility requirements, application details, payment methods": "onet-9734-interpret-explain-eligibility-requirements-applica",
  "Compile, record, and evaluate personal and financial data to verify completeness and accuracy": "onet-9736-compile-record-evaluate-personal-financial",
  "Prepare applications and forms for applicants for such purposes as school enrollment, employment": "onet-9741-prepare-applications-forms-applicants-purposes",
  "Compute and authorize amounts of assistance for programs, such as grants, monetary payments, and food stamps": "onet-9744-compute-authorize-amounts-assistance-programs",
  "Compute and analyze data, using statistical formulas and computers or calculators": "onet-9788-compute-analyze-data-statistical-formulas",
  "Enter data into computers for use in analyses or reports": "onet-9789-enter-data-computers-use-analyses",
  "Compile statistics from source materials": "onet-9790-compile-statistics-source-production-sales"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
