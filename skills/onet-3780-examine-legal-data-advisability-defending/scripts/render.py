#!/usr/bin/env python3
"""Deterministic renderer for onet-3780-examine-legal-data-advisability-defending."""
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
  "onet-3780-examine-legal-data-advisability-defending": "onet-3780-examine-legal-data-advisability-defending",
  "onet-3785-prepare-legal-briefs-opinions-file": "onet-3785-prepare-legal-briefs-opinions-file",
  "onet-5647-read-documents-pleadings-motions-ascertain": "onet-5647-read-documents-pleadings-motions-ascertain",
  "onet-7618-review-evaluate-data-documents-claim": "onet-7618-review-evaluate-data-documents-claim",
  "onet-7625-conduct-hearings-review-decide-claims": "onet-7625-conduct-hearings-review-decide-claims",
  "onet-9231-examine-documentation-mortgages-liens-judgments": "onet-9231-examine-documentation-mortgages-liens-judgments",
  "onet-9232-read-search-requests-ascertain-types": "onet-9232-read-search-requests-ascertain-types",
  "onet-9234-examine-individual-titles-restrictions-delinquent": "onet-9234-examine-individual-titles-restrictions-delinquent",
  "onet-9235-prepare-reports-describing-any-title": "onet-9235-prepare-reports-describing-any-title",
  "onet-9236-verify-accuracy-completeness-land-documents": "onet-9236-verify-accuracy-completeness-land-documents",
  "onet-9238-enter-record-keeping-data-create": "onet-9238-enter-record-keeping-data-create",
  "onet-9241-prepare-issue-title-commitments-title": "onet-9241-prepare-issue-title-commitments-title",
  "onet-9244-prepare-real-estate-closing-statements": "onet-9244-prepare-real-estate-closing-statements",
  "onet-9245-whether-land-documents-registered-under": "onet-9245-whether-land-documents-registered-under",
  "onet-9246-assess-fees-registration-property-documents": "onet-9246-assess-fees-registration-property-documents",
  "policy-diff-summary": "policy-diff-summary",
  "privacy-data-inventory": "privacy-data-inventory",
  "redline-clause-summary": "redline-clause-summary",
  "sla-credit-clause-parse": "sla-credit-clause-parse",
  "soc2-evidence-index": "soc2-evidence-index"
}
REQ_FIELDS = {
  "onet-3780-examine-legal-data-advisability-defending": [
    "exp_k",
    "win_bps",
    "def_k",
    "set_k"
  ],
  "onet-3785-prepare-legal-briefs-opinions-file": [
    "elap_d",
    "lim_d",
    "rec_ok",
    "rec_req"
  ],
  "onet-5647-read-documents-pleadings-motions-ascertain": [
    "counts_n",
    "disp_n",
    "fact_n",
    "pages"
  ],
  "onet-7618-review-evaluate-data-documents-claim": [
    "clm_usd",
    "sup_usd",
    "ded_usd",
    "docs_n"
  ],
  "onet-7625-conduct-hearings-review-decide-claims": [
    "clms_n",
    "grt_n",
    "den_n",
    "rem_d"
  ],
  "onet-9231-examine-documentation-mortgages-liens-judgments": [
    "val_k",
    "mtg_k",
    "lin_k",
    "jdg_k"
  ],
  "onet-9232-read-search-requests-ascertain-types": [
    "yrs_req",
    "yrs_cov",
    "parcels",
    "rush_d"
  ],
  "onet-9234-examine-individual-titles-restrictions-delinquent": [
    "tax_due",
    "pen_usd",
    "rest_n",
    "ease_n"
  ],
  "onet-9235-prepare-reports-describing-any-title": [
    "enc_n",
    "cur_n",
    "cur_usd",
    "esc_usd"
  ],
  "onet-9236-verify-accuracy-completeness-land-documents": [
    "flds_n",
    "flds_ok",
    "sig_n",
    "sig_req"
  ],
  "onet-9238-enter-record-keeping-data-create": [
    "recs_n",
    "new_n",
    "upd_n",
    "rej_n"
  ],
  "onet-9241-prepare-issue-title-commitments-title": [
    "cov_k",
    "rate_bps",
    "end_usd",
    "exc_n"
  ],
  "onet-9244-prepare-real-estate-closing-statements": [
    "price_k",
    "loan_k",
    "cost_k",
    "ear_k"
  ],
  "onet-9245-whether-land-documents-registered-under": [
    "req_chk",
    "met_chk",
    "def_cnt",
    "stamp_ok"
  ],
  "onet-9246-assess-fees-registration-property-documents": [
    "pages",
    "base_usd",
    "pg_usd",
    "val_k"
  ],
  "policy-diff-summary": [
    "added",
    "removed",
    "mod_n",
    "break_n"
  ],
  "privacy-data-inventory": [
    "cols_n",
    "pii_n",
    "enc_n",
    "ret_ok"
  ],
  "redline-clause-summary": [
    "cl_cnt",
    "acc_n",
    "rej_n",
    "hi_rsk"
  ],
  "sla-credit-clause-parse": [
    "up_bps",
    "tgt_bps",
    "inv_usd",
    "crd_bps"
  ],
  "soc2-evidence-index": [
    "tsc_n",
    "cov_n",
    "ev_files",
    "stale_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-3780-examine-legal-data-advisability-defending": [
    "def_k",
    "exp_k",
    "set_k",
    "win_bps"
  ],
  "onet-3785-prepare-legal-briefs-opinions-file": [
    "elap_d",
    "lim_d",
    "rec_ok",
    "rec_req"
  ],
  "onet-5647-read-documents-pleadings-motions-ascertain": [
    "counts_n",
    "disp_n",
    "fact_n",
    "pages"
  ],
  "onet-7618-review-evaluate-data-documents-claim": [
    "clm_usd",
    "ded_usd",
    "docs_n",
    "sup_usd"
  ],
  "onet-7625-conduct-hearings-review-decide-claims": [
    "clms_n",
    "den_n",
    "grt_n",
    "rem_d"
  ],
  "onet-9231-examine-documentation-mortgages-liens-judgments": [
    "jdg_k",
    "lin_k",
    "mtg_k",
    "val_k"
  ],
  "onet-9232-read-search-requests-ascertain-types": [
    "parcels",
    "rush_d",
    "yrs_cov",
    "yrs_req"
  ],
  "onet-9234-examine-individual-titles-restrictions-delinquent": [
    "ease_n",
    "pen_usd",
    "rest_n",
    "tax_due"
  ],
  "onet-9235-prepare-reports-describing-any-title": [
    "cur_n",
    "cur_usd",
    "enc_n",
    "esc_usd"
  ],
  "onet-9236-verify-accuracy-completeness-land-documents": [
    "flds_n",
    "flds_ok",
    "sig_n",
    "sig_req"
  ],
  "onet-9238-enter-record-keeping-data-create": [
    "new_n",
    "recs_n",
    "rej_n",
    "upd_n"
  ],
  "onet-9241-prepare-issue-title-commitments-title": [
    "cov_k",
    "end_usd",
    "exc_n",
    "rate_bps"
  ],
  "onet-9244-prepare-real-estate-closing-statements": [
    "cost_k",
    "ear_k",
    "loan_k",
    "price_k"
  ],
  "onet-9245-whether-land-documents-registered-under": [
    "def_cnt",
    "met_chk",
    "req_chk",
    "stamp_ok"
  ],
  "onet-9246-assess-fees-registration-property-documents": [
    "base_usd",
    "pages",
    "pg_usd",
    "val_k"
  ],
  "policy-diff-summary": [
    "added",
    "break_n",
    "mod_n",
    "removed"
  ],
  "privacy-data-inventory": [
    "cols_n",
    "enc_n",
    "pii_n",
    "ret_ok"
  ],
  "redline-clause-summary": [
    "acc_n",
    "cl_cnt",
    "hi_rsk",
    "rej_n"
  ],
  "sla-credit-clause-parse": [
    "crd_bps",
    "inv_usd",
    "tgt_bps",
    "up_bps"
  ],
  "soc2-evidence-index": [
    "cov_n",
    "ev_files",
    "stale_n",
    "tsc_n"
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

    def fn_render_ltv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ek = u.int_in(d["exp_k"], 1, 10000000)
        wb = u.int_in(d["win_bps"], 0, 10000)
        dk = u.int_in(d["def_k"], 1, 1000000)
        sk = u.int_in(d["set_k"], 0, 10000000)
        if None in (ek, wb, dk, sk):
            return u.inv(tid, "bad_input")
        ev = u.div_he(ek * (10000 - wb), 10000) + dk
        sav = ev - sk
        return {
            "task_id": tid,
            "status": "valid",
            "lit_ev_k": ev,
            "set_sav_k": sav,
            "rec_set": sk < ev,
        }

    def fn_render_apb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ed = u.int_in(d["elap_d"], 0, 365)
        ld = u.int_in(d["lim_d"], 10, 180)
        ro = u.int_in(d["rec_ok"], 0, 500)
        rq = u.int_in(d["rec_req"], 1, 500)
        if None in (ed, ld, ro, rq) or ro > rq:
            return u.inv(tid, "bad_input")
        dl = max(0, ld - ed)
        ms = rq - ro
        return {
            "task_id": tid,
            "status": "valid",
            "days_left": dl,
            "miss_rec": ms,
            "file_ok": ed <= ld and ms == 0,
        }

    def fn_render_plm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["counts_n"], 1, 500)
        dn = u.int_in(d["disp_n"], 0, 500)
        fn = u.int_in(d["fact_n"], 0, 5000)
        pg = u.int_in(d["pages"], 1, 10000)
        if None in (cn, dn, fn, pg) or dn > cn:
            return u.inv(tid, "bad_input")
        rem = cn - dn
        db = u.div_he(dn * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cnt": rem,
            "disp_bps": db,
            "all_disp": rem == 0,
        }

    def fn_render_cev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cu = u.int_in(d["clm_usd"], 100, 10000000)
        su = u.int_in(d["sup_usd"], 0, 10000000)
        du = u.int_in(d["ded_usd"], 0, 1000000)
        dn = u.int_in(d["docs_n"], 1, 500)
        if None in (cu, su, du, dn) or su > cu:
            return u.inv(tid, "bad_input")
        pay = max(0, su - du)
        sb = u.div_he(su * 10000, cu)
        return {
            "task_id": tid,
            "status": "valid",
            "pay_usd": pay,
            "sup_bps": sb,
            "full_sup": su == cu,
        }

    def fn_render_chr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["clms_n"], 1, 5000)
        gn = u.int_in(d["grt_n"], 0, 5000)
        dn = u.int_in(d["den_n"], 0, 5000)
        rd = u.int_in(d["rem_d"], 0, 365)
        if None in (cn, gn, dn, rd) or gn + dn > cn:
            return u.inv(tid, "bad_input")
        op = cn - gn - dn
        gb = u.div_he(gn * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_clm": op,
            "grt_bps": gb,
            "all_dec": op == 0,
        }

    RENDER_FNS = {
        "onet-3780-examine-legal-data-advisability-defending": fn_render_ltv,
        "onet-3785-prepare-legal-briefs-opinions-file": fn_render_apb,
        "onet-5647-read-documents-pleadings-motions-ascertain": fn_render_plm,
        "onet-7618-review-evaluate-data-documents-claim": fn_render_cev,
        "onet-7625-conduct-hearings-review-decide-claims": fn_render_chr,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_mgl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vk = u.int_in(d["val_k"], 10, 10000000)
        mk = u.int_in(d["mtg_k"], 0, 10000000)
        lk = u.int_in(d["lin_k"], 0, 10000000)
        jk = u.int_in(d["jdg_k"], 0, 10000000)
        if None in (vk, mk, lk, jk):
            return u.inv(tid, "bad_input")
        enc = mk + lk + jk
        eq = vk - enc
        ltv = u.div_he(enc * 10000, vk)
        return {
            "task_id": tid,
            "status": "valid",
            "enc_k": enc,
            "eq_k": eq,
            "ltv_bps": ltv,
            "clear_eq": eq > 0 and lk == 0 and jk == 0,
        }

    def fn_render_trq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        yr = u.int_in(d["yrs_req"], 1, 150)
        yc = u.int_in(d["yrs_cov"], 0, 150)
        pr = u.int_in(d["parcels"], 1, 500)
        rd = u.int_in(d["rush_d"], 1, 60)
        if None in (yr, yc, pr, rd):
            return u.inv(tid, "bad_input")
        gap = max(0, yr - yc)
        cb = u.div_he(min(yc, yr) * 10000, yr)
        return {
            "task_id": tid,
            "status": "valid",
            "yr_gap": gap,
            "cov_bps": cb,
            "scope_met": gap == 0,
        }

    def fn_render_tdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        td = u.int_in(d["tax_due"], 0, 1000000)
        pu = u.int_in(d["pen_usd"], 0, 500000)
        rn = u.int_in(d["rest_n"], 0, 100)
        en = u.int_in(d["ease_n"], 0, 100)
        if None in (td, pu, rn, en):
            return u.inv(tid, "bad_input")
        delq = td + pu
        enc_n = rn + en
        return {
            "task_id": tid,
            "status": "valid",
            "delq_usd": delq,
            "enc_cnt": enc_n,
            "mkt_ok": delq == 0 and rn == 0,
        }

    def fn_render_tnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["enc_n"], 1, 500)
        cn = u.int_in(d["cur_n"], 0, 500)
        cu = u.int_in(d["cur_usd"], 0, 10000000)
        eu = u.int_in(d["esc_usd"], 0, 10000000)
        if None in (en, cn, cu, eu) or cn > en:
            return u.inv(tid, "bad_input")
        rem = en - cn
        sh = max(0, cu - eu)
        return {
            "task_id": tid,
            "status": "valid",
            "open_enc": rem,
            "esc_short": sh,
            "clear_cls": rem == 0 and sh == 0,
        }

    def fn_render_lnv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["flds_n"], 1, 200)
        fo = u.int_in(d["flds_ok"], 0, 200)
        sn = u.int_in(d["sig_n"], 0, 50)
        sr = u.int_in(d["sig_req"], 1, 50)
        if None in (fn, fo, sn, sr) or fo > fn or sn > sr:
            return u.inv(tid, "bad_input")
        ms = fn - fo
        sb = u.div_he(fo * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_fld": ms,
            "fld_bps": sb,
            "reg_ready": ms == 0 and sn == sr,
        }

    RENDER_FNS = {
        "onet-9231-examine-documentation-mortgages-liens-judgments": fn_render_mgl,
        "onet-9232-read-search-requests-ascertain-types": fn_render_trq,
        "onet-9234-examine-individual-titles-restrictions-delinquent": fn_render_tdl,
        "onet-9235-prepare-reports-describing-any-title": fn_render_tnc,
        "onet-9236-verify-accuracy-completeness-land-documents": fn_render_lnv,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_ten(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["recs_n"], 1, 10000)
        nn = u.int_in(d["new_n"], 0, 10000)
        un = u.int_in(d["upd_n"], 0, 10000)
        rj = u.int_in(d["rej_n"], 0, 5000)
        if None in (rn, nn, un, rj) or nn + un + rj != rn:
            return u.inv(tid, "bad_input")
        ok_n = nn + un
        ab = u.div_he(ok_n * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "acc_n": ok_n,
            "acc_bps": ab,
            "clean_bat": rj == 0,
        }

    def fn_render_tpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["cov_k"], 10, 10000000)
        rb = u.int_in(d["rate_bps"], 5, 200)
        eu = u.int_in(d["end_usd"], 0, 50000)
        ex = u.int_in(d["exc_n"], 0, 100)
        if None in (ck, rb, eu, ex):
            return u.inv(tid, "bad_input")
        prem = u.div_he(ck * 1000 * rb, 10000)
        tot = prem + eu
        return {
            "task_id": tid,
            "status": "valid",
            "prem_usd": prem,
            "tot_usd": tot,
            "std_exc": ex <= 5,
        }

    def fn_render_cls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["price_k"], 10, 10000000)
        lk = u.int_in(d["loan_k"], 0, 10000000)
        ck = u.int_in(d["cost_k"], 0, 1000000)
        ek = u.int_in(d["ear_k"], 0, 1000000)
        if None in (pk, lk, ck, ek):
            return u.inv(tid, "bad_input")
        cash = pk + ck - lk - ek
        ltv = u.div_he(lk * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "cash_k": cash,
            "ltv_bps": ltv,
            "pmi_req": ltv > 8000,
        }

    def fn_render_lrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["req_chk"], 1, 100)
        mc = u.int_in(d["met_chk"], 0, 100)
        dc = u.int_in(d["def_cnt"], 0, 100)
        so = u.int_in(d["stamp_ok"], 0, 50)
        if None in (rc, mc, dc, so) or mc > rc:
            return u.inv(tid, "bad_input")
        ms = rc - mc
        cb = u.div_he(mc * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_chk": ms,
            "chk_bps": cb,
            "can_reg": ms == 0 and dc == 0 and so >= 1,
        }

    def fn_render_rgf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 500)
        bu = u.int_in(d["base_usd"], 10, 500)
        pu = u.int_in(d["pg_usd"], 1, 50)
        vk = u.int_in(d["val_k"], 1, 10000000)
        if None in (pg, bu, pu, vk):
            return u.inv(tid, "bad_input")
        rec = bu + max(0, pg - 1) * pu
        tax = u.div_he(vk * 2, 1)
        tot = rec + tax
        return {
            "task_id": tid,
            "status": "valid",
            "rec_usd": rec,
            "tax_usd": tax,
            "tot_usd": tot,
            "high_fee": tot >= 1000,
        }

    RENDER_FNS = {
        "onet-9238-enter-record-keeping-data-create": fn_render_ten,
        "onet-9241-prepare-issue-title-commitments-title": fn_render_tpl,
        "onet-9244-prepare-real-estate-closing-statements": fn_render_cls,
        "onet-9245-whether-land-documents-registered-under": fn_render_lrg,
        "onet-9246-assess-fees-registration-property-documents": fn_render_rgf,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_pdf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ad = u.int_in(d["added"], 0, 5000)
        rm = u.int_in(d["removed"], 0, 5000)
        md = u.int_in(d["mod_n"], 0, 5000)
        bk = u.int_in(d["break_n"], 0, 1000)
        if None in (ad, rm, md, bk) or ad + rm + md == 0:
            return u.inv(tid, "bad_input")
        tot = ad + rm + md
        net = ad - rm
        return {
            "task_id": tid,
            "status": "valid",
            "tot_chg": tot,
            "net_cl": net,
            "major_chg": bk > 0,
        }

    def fn_render_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cols_n"], 1, 10000)
        pn = u.int_in(d["pii_n"], 0, 10000)
        en = u.int_in(d["enc_n"], 0, 10000)
        ro = u.int_in(d["ret_ok"], 0, 10000)
        if None in (cn, pn, en, ro) or pn > cn or en > pn or ro > pn:
            return u.inv(tid, "bad_input")
        un = pn - en
        pb = u.div_he(pn * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "unenc_pii": un,
            "pii_bps": pb,
            "pii_ok": un == 0 and ro == pn,
        }

    def fn_render_rdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cl_cnt"], 1, 2000)
        ac = u.int_in(d["acc_n"], 0, 2000)
        rj = u.int_in(d["rej_n"], 0, 2000)
        hr = u.int_in(d["hi_rsk"], 0, 500)
        if None in (cc, ac, rj, hr) or ac + rj > cc:
            return u.inv(tid, "bad_input")
        op = cc - ac - rj
        ab = u.div_he(ac * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cl": op,
            "acc_bps": ab,
            "ready_sig": op == 0 and hr == 0,
        }

    def fn_render_slc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ub = u.int_in(d["up_bps"], 9000, 10000)
        tb = u.int_in(d["tgt_bps"], 9500, 10000)
        iu = u.int_in(d["inv_usd"], 100, 10000000)
        cb = u.int_in(d["crd_bps"], 0, 5000)
        if None in (ub, tb, iu, cb):
            return u.inv(tid, "bad_input")
        gap = max(0, tb - ub)
        crd = u.div_he(iu * cb, 10000) if gap > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "miss_bps": gap,
            "crd_usd": crd,
            "sla_breach": gap > 0,
        }

    def fn_render_sc2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tsc_n"], 1, 500)
        cn = u.int_in(d["cov_n"], 0, 500)
        ef = u.int_in(d["ev_files"], 0, 50000)
        sn = u.int_in(d["stale_n"], 0, 500)
        if None in (tn, cn, ef, sn) or cn > tn:
            return u.inv(tid, "bad_input")
        gap = tn - cn
        cb = u.div_he(cn * 10000, tn)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_tsc": gap,
            "cov_bps": cb,
            "aud_ready": gap == 0 and sn == 0,
        }

    RENDER_FNS = {
        "policy-diff-summary": fn_render_pdf,
        "privacy-data-inventory": fn_render_pii,
        "redline-clause-summary": fn_render_rdl,
        "sla-credit-clause-parse": fn_render_slc,
        "soc2-evidence-index": fn_render_sc2,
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
