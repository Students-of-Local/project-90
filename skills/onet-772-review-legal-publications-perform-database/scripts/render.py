#!/usr/bin/env python3
"""Deterministic renderer for onet-772-review-legal-publications-perform-database."""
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

    def fn_render_leg_pub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cit_tot"], 1, 5000)
        cr = u.int_in(d["cit_rel"], 0, 5000)
        oc = u.int_in(d["ovr_cnt"], 0, 5000)
        ay = u.int_in(d["age_yrs"], 0, 100)
        if None in (ct, cr, oc, ay) or cr > ct or oc > cr:
            return u.inv(tid, "bad_input")
        good = cr - oc
        bps = u.div_he(good * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "good_cit": good,
            "rel_bps": bps,
            "auth_ok": good >= 1 and oc == 0 and ay <= 15,
        }

    def fn_render_acc_frm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["frm_tot"], 1, 2000)
        fo = u.int_in(d["fld_ok"], 0, 2000)
        so = u.int_in(d["sig_ok"], 0, 2000)
        ao = u.int_in(d["att_ok"], 0, 2000)
        if None in (ft, fo, so, ao) or fo > ft or so > ft or ao > ft:
            return u.inv(tid, "bad_input")
        gs = (ft - fo) + (ft - so) + (ft - ao)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "pkt_ok": gs == 0,
        }

    def fn_render_rpt_tot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sub_cts"], 0, 10**8)
        tc = u.int_in(d["tax_cts"], 0, 10**8)
        fc = u.int_in(d["fee_cts"], 0, 10**8)
        rc = u.int_in(d["rpt_cts"], 0, 3 * 10**8)
        if None in (sc, tc, fc, rc):
            return u.inv(tid, "bad_input")
        calc = sc + tc + fc
        diff = rc - calc
        return {
            "task_id": tid,
            "status": "valid",
            "calc_cts": calc,
            "var_cts": diff,
            "tie_ok": diff == 0,
        }

    def fn_render_opt_scn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pg_tot"], 1, 20000)
        so = u.int_in(d["scn_ok"], 0, 20000)
        ob = u.int_in(d["ocr_bps"], 0, 10000)
        ec = u.int_in(d["ed_cnt"], 0, 20000)
        if None in (pt, so, ob, ec) or so > pt or ec > pt:
            return u.inv(tid, "bad_input")
        rem = pt - so
        sbps = u.div_he(so * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "scn_gap": rem,
            "scn_bps": sbps,
            "ocr_ok": rem == 0 and ob >= 9800 and ec == 0,
        }

    def fn_render_rec_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 50000)
        so = u.int_in(d["srt_ok"], 0, 50000)
        fo = u.int_in(d["fil_ok"], 0, 50000)
        dc = u.int_in(d["dup_cnt"], 0, 50000)
        if None in (rt, so, fo, dc) or so > rt or fo > rt or dc > rt:
            return u.inv(tid, "bad_input")
        ug = (rt - so) + (rt - fo)
        return {
            "task_id": tid,
            "status": "valid",
            "unfil_sum": ug,
            "fil_pass": ug == 0 and dc == 0,
        }

    RENDER_FNS = {
        "onet-772-review-legal-publications-perform-database": fn_render_leg_pub,
        "onet-774-complete-various-forms-accident-reports": fn_render_acc_frm,
        "onet-797-compute-verify-totals-report-forms": fn_render_rpt_tot,
        "onet-807-use-data-entry-devices-optical": fn_render_opt_scn,
        "onet-828-compile-copy-sort-file-records": fn_render_rec_fil,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_prf_dat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["row_tot"], 1, 50000)
        po = u.int_in(d["prf_ok"], 0, 50000)
        tc = u.int_in(d["typ_cnt"], 0, 50000)
        so = u.int_in(d["sum_ok"], 0, 1)
        if None in (rt, po, tc, so) or po > rt:
            return u.inv(tid, "bad_input")
        rem = rt - po
        bps = u.div_he(po * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "prf_gap": rem,
            "prf_bps": bps,
            "qa_pass": rem == 0 and tc == 0 and so == 1,
        }

    def fn_render_doc_req(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["req_tot"], 1, 10000)
        ao = u.int_in(d["ans_ok"], 0, 10000)
        so = u.int_in(d["sla_ok"], 0, 10000)
        ec = u.int_in(d["esc_cnt"], 0, 10000)
        if None in (rt, ao, so, ec) or ao > rt or so > ao:
            return u.inv(tid, "bad_input")
        opn = rt - ao
        sbps = u.div_he(so * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "open_req": opn,
            "sla_bps": sbps,
            "req_pass": opn == 0 and sbps >= 9500 and ec == 0,
        }

    def fn_render_cal_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["apt_tot"], 1, 500)
        co = u.int_in(d["cnf_ok"], 0, 500)
        ov = u.int_in(d["ovl_cnt"], 0, 500)
        bm = u.int_in(d["buf_min"], 0, 120)
        if None in (at, co, ov, bm) or co > at:
            return u.inv(tid, "bad_input")
        un = at - co
        return {
            "task_id": tid,
            "status": "valid",
            "unconf": un,
            "cal_ok": un == 0 and ov == 0 and bm >= 10,
        }

    def fn_render_exp_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["clm_cts"], 1, 10**7)
        rc = u.int_in(d["rcp_cts"], 0, 10**7)
        cp = u.int_in(d["cap_cts"], 1, 10**7)
        po = u.int_in(d["pol_ok"], 0, 1)
        if None in (cc, rc, cp, po):
            return u.inv(tid, "bad_input")
        ap = min(cc, rc, cp)
        ex = max(0, cc - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "appr_cts": ap,
            "over_cts": ex,
            "exp_ok": ex == 0 and rc >= cc and po == 1,
        }

    def fn_render_stf_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sr = u.int_in(d["shf_req"], 1, 1000)
        sc = u.int_in(d["shf_cov"], 0, 1000)
        oh = u.int_in(d["ot_hrs"], 0, 500)
        dl = u.int_in(d["dl_late"], 0, 500)
        if None in (sr, sc, oh, dl) or sc > sr:
            return u.inv(tid, "bad_input")
        gap = sr - sc
        bps = u.div_he(sc * 10000, sr)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_gap": gap,
            "cov_bps": bps,
            "sch_ok": gap == 0 and oh <= 10 and dl == 0,
        }

    RENDER_FNS = {
        "onet-831-compute-record-proofread-data-records": fn_render_prf_dat,
        "onet-834-review-files-records-documents-obtain": fn_render_doc_req,
        "onet-837-complete-schedules-manage-calendars-arrange": fn_render_cal_apt,
        "onet-838-process-prepare-documents-business-government": fn_render_exp_doc,
        "onet-9713-prepare-issue-schedules-deadlines-duty": fn_render_stf_sch,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_com_fig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sls_cts"], 1, 10**8)
        rc = u.int_in(d["ret_cts"], 0, 10**8)
        cb = u.int_in(d["com_bps"], 0, 5000)
        ac = u.int_in(d["adv_cts"], 0, 10**8)
        if None in (sc, rc, cb, ac) or rc > sc:
            return u.inv(tid, "bad_input")
        net = sc - rc
        gross = u.div_he(net * cb, 10000)
        pay = max(0, gross - ac)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": net,
            "com_cts": gross,
            "pay_cts": pay,
            "clawback": ac > gross,
        }

    def fn_render_fin_bgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bgt_cts"], 1, 10**9)
        ac = u.int_in(d["act_cts"], 0, 10**9)
        ec = u.int_in(d["enc_cts"], 0, 10**9)
        rc = u.int_in(d["res_cts"], 0, 10**9)
        if None in (bc, ac, ec, rc):
            return u.inv(tid, "bad_input")
        used = ac + ec
        rem = bc - used - rc
        ubps = u.div_he(used * 10000, bc)
        return {
            "task_id": tid,
            "status": "valid",
            "used_cts": used,
            "rem_cts": rem,
            "use_bps": ubps,
            "bgt_ok": rem >= 0,
        }

    def fn_render_wkl_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wh = u.int_in(d["wrk_hrs"], 1, 10000)
        ch = u.int_in(d["cap_hrs"], 1, 10000)
        rc = u.int_in(d["rate_ct"], 100, 100000)
        bc = u.int_in(d["bgt_cts"], 1, 10**9)
        if None in (wh, ch, rc, bc):
            return u.inv(tid, "bad_input")
        cost = wh * rc
        gap = max(0, wh - ch)
        return {
            "task_id": tid,
            "status": "valid",
            "cost_cts": cost,
            "hrs_gap": gap,
            "plan_ok": gap == 0 and cost <= bc,
        }

    def fn_render_elg_inf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["inc_cts"], 0, 10**8)
        cp = u.int_in(d["cap_cts"], 1, 10**8)
        do = u.int_in(d["doc_ok"], 0, 1)
        rm = u.int_in(d["res_mo"], 0, 600)
        if None in (ic, cp, do, rm):
            return u.inv(tid, "bad_input")
        head = cp - ic
        return {
            "task_id": tid,
            "status": "valid",
            "head_cts": head,
            "elg_ok": head >= 0 and do == 1 and rm >= 6,
        }

    def fn_render_fin_acc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["ast_cts"], 0, 10**9)
        lc = u.int_in(d["lia_cts"], 0, 10**9)
        vc = u.int_in(d["ver_cnt"], 0, 500)
        tc = u.int_in(d["tot_cnt"], 1, 500)
        if None in (ac, lc, vc, tc) or vc > tc:
            return u.inv(tid, "bad_input")
        nw = ac - lc
        ug = tc - vc
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": nw,
            "unver": ug,
            "fin_ok": ug == 0 and nw >= 0,
        }

    RENDER_FNS = {
        "onet-9715-compute-figures-balances-totals-commissions": fn_render_com_fig,
        "onet-9718-analyze-financial-establishments-departments-provi": fn_render_fin_bgt,
        "onet-9724-develop-schedules-according-budgets-workloads": fn_render_wkl_sch,
        "onet-9734-interpret-explain-eligibility-requirements-applica": fn_render_elg_inf,
        "onet-9736-compile-record-evaluate-personal-financial": fn_render_fin_acc,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_app_frm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sec_tot"], 1, 100)
        so = u.int_in(d["sec_ok"], 0, 100)
        io = u.int_in(d["id_ok"], 0, 1)
        fo = u.int_in(d["fee_ok"], 0, 1)
        if None in (st, so, io, fo) or so > st:
            return u.inv(tid, "bad_input")
        gap = st - so
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gap": gap,
            "app_ok": gap == 0 and io == 1 and fo == 1,
        }

    def fn_render_ast_amt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hs = u.int_in(d["hh_sz"], 1, 20)
        bc = u.int_in(d["base_ct"], 100, 500000)
        dc = u.int_in(d["ded_cts"], 0, 500000)
        cp = u.int_in(d["cap_cts"], 100, 2000000)
        if None in (hs, bc, dc, cp):
            return u.inv(tid, "bad_input")
        raw = max(0, hs * bc - dc)
        auth = min(raw, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "raw_cts": raw,
            "auth_cts": auth,
            "capped": raw > cp,
        }

    def fn_render_sta_frm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["val_sum"], -10**8, 10**8)
        vc = u.int_in(d["val_cnt"], 1, 10000)
        mn = u.int_in(d["min_val"], -10**6, 10**6)
        mx = u.int_in(d["max_val"], -10**6, 10**6)
        if None in (vs, vc, mn, mx) or mn > mx or vs < mn * vc or vs > mx * vc:
            return u.inv(tid, "bad_input")
        avg = u.div_he(vs, vc)
        rng = mx - mn
        return {
            "task_id": tid,
            "status": "valid",
            "mean_val": avg,
            "span_val": rng,
            "bnd_ok": mn <= avg <= mx,
        }

    def fn_render_dat_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 50000)
        eo = u.int_in(d["ent_ok"], 0, 50000)
        ke = u.int_in(d["key_err"], 0, 50000)
        dr = u.int_in(d["dup_row"], 0, 50000)
        if None in (rt, eo, ke, dr) or eo > rt:
            return u.inv(tid, "bad_input")
        rem = rt - eo
        bps = u.div_he(eo * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "ent_gap": rem,
            "ent_bps": bps,
            "ent_pass": rem == 0 and ke == 0 and dr == 0,
        }

    def fn_render_cmp_sta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["prd_tot"], 1, 10**7)
        st = u.int_in(d["sls_tot"], 0, 10**7)
        so = u.int_in(d["src_ok"], 0, 500)
        sr = u.int_in(d["src_tot"], 1, 500)
        if None in (pt, st, so, sr) or so > sr:
            return u.inv(tid, "bad_input")
        inv_chg = pt - st
        sell_bps = u.div_he(st * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "inv_net": inv_chg,
            "sell_bps": sell_bps,
            "src_pass": so == sr,
        }

    RENDER_FNS = {
        "onet-9741-prepare-applications-forms-applicants-purposes": fn_render_app_frm,
        "onet-9744-compute-authorize-amounts-assistance-programs": fn_render_ast_amt,
        "onet-9788-compute-analyze-data-statistical-formulas": fn_render_sta_frm,
        "onet-9789-enter-data-computers-use-analyses": fn_render_dat_ent,
        "onet-9790-compile-statistics-source-production-sales": fn_render_cmp_sta,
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
