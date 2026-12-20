#!/usr/bin/env python3
"""Clean-room independent verifier for onet-3780-examine-legal-data-advisability-defending."""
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

    def fn_check_ltv(tid, d, u):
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
        e = u.int_in(d["exp_k"], 1, 10000000)
        w = u.int_in(d["win_bps"], 0, 10000)
        d0 = u.int_in(d["def_k"], 1, 1000000)
        s = u.int_in(d["set_k"], 0, 10000000)
        if any(v is None for v in (e, w, d0, s)):
            return u.inv(tid, "bad_input")
        cost = d0 + rhe((10000 - w) * e, 10000)
        gain = cost - s
        res = {"task_id": tid, "status": "valid"}
        res["lit_ev_k"] = cost
        res["set_sav_k"] = gain
        res["rec_set"] = cost > s
        return res

    def fn_check_apb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["elap_d"], 0, 365)
        l = u.int_in(d["lim_d"], 10, 180)
        r = u.int_in(d["rec_ok"], 0, 500)
        q = u.int_in(d["rec_req"], 1, 500)
        if any(v is None for v in (e, l, r, q)) or r > q:
            return u.inv(tid, "bad_input")
        rem = l - e if l > e else 0
        lack = q - r
        out = {"task_id": tid, "status": "valid"}
        out["days_left"] = rem
        out["miss_rec"] = lack
        out["file_ok"] = (e <= l) and (r == q)
        return out

    def fn_check_plm(tid, d, u):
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
        c = u.int_in(d["counts_n"], 1, 500)
        d0 = u.int_in(d["disp_n"], 0, 500)
        f = u.int_in(d["fact_n"], 0, 5000)
        p = u.int_in(d["pages"], 1, 10000)
        if any(v is None for v in (c, d0, f, p)) or d0 > c:
            return u.inv(tid, "bad_input")
        left = c - d0
        rate = rhe(10000 * d0, c)
        res = {"task_id": tid, "status": "valid"}
        res["open_cnt"] = left
        res["disp_bps"] = rate
        res["all_disp"] = d0 == c
        return res

    def fn_check_cev(tid, d, u):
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
        c = u.int_in(d["clm_usd"], 100, 10000000)
        s = u.int_in(d["sup_usd"], 0, 10000000)
        d0 = u.int_in(d["ded_usd"], 0, 1000000)
        n = u.int_in(d["docs_n"], 1, 500)
        if any(v is None for v in (c, s, d0, n)) or s > c:
            return u.inv(tid, "bad_input")
        net = s - d0 if s > d0 else 0
        rate = rhe(10000 * s, c)
        out = {"task_id": tid, "status": "valid"}
        out["pay_usd"] = net
        out["sup_bps"] = rate
        out["full_sup"] = c == s
        return out

    def fn_check_chr(tid, d, u):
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
        c = u.int_in(d["clms_n"], 1, 5000)
        g = u.int_in(d["grt_n"], 0, 5000)
        d0 = u.int_in(d["den_n"], 0, 5000)
        r = u.int_in(d["rem_d"], 0, 365)
        if any(v is None for v in (c, g, d0, r)) or g + d0 > c:
            return u.inv(tid, "bad_input")
        left = c - (d0 + g)
        rate = rhe(10000 * g, c)
        res = {"task_id": tid, "status": "valid"}
        res["pend_clm"] = left
        res["grt_bps"] = rate
        res["all_dec"] = not (left > 0)
        return res

    CHECK_FNS = {
        "onet-3780-examine-legal-data-advisability-defending": fn_check_ltv,
        "onet-3785-prepare-legal-briefs-opinions-file": fn_check_apb,
        "onet-5647-read-documents-pleadings-motions-ascertain": fn_check_plm,
        "onet-7618-review-evaluate-data-documents-claim": fn_check_cev,
        "onet-7625-conduct-hearings-review-decide-claims": fn_check_chr,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_mgl(tid, d, u):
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
        v = u.int_in(d["val_k"], 10, 10000000)
        m = u.int_in(d["mtg_k"], 0, 10000000)
        l = u.int_in(d["lin_k"], 0, 10000000)
        j = u.int_in(d["jdg_k"], 0, 10000000)
        if any(v is None for v in (v, m, l, j)):
            return u.inv(tid, "bad_input")
        tot = j + l + m
        net = v - tot
        ratio = rhe(10000 * tot, v)
        res = {"task_id": tid, "status": "valid"}
        res["enc_k"] = tot
        res["eq_k"] = net
        res["ltv_bps"] = ratio
        res["clear_eq"] = (net > 0) and (l == 0) and (j == 0)
        return res

    def fn_check_trq(tid, d, u):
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
        y = u.int_in(d["yrs_req"], 1, 150)
        c = u.int_in(d["yrs_cov"], 0, 150)
        p = u.int_in(d["parcels"], 1, 500)
        r = u.int_in(d["rush_d"], 1, 60)
        if any(v is None for v in (y, c, p, r)):
            return u.inv(tid, "bad_input")
        short = y - c if y > c else 0
        cap = c if c <= y else y
        rate = rhe(10000 * cap, y)
        out = {"task_id": tid, "status": "valid"}
        out["yr_gap"] = short
        out["cov_bps"] = rate
        out["scope_met"] = c >= y
        return out

    def fn_check_tdl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tax_due"], 0, 1000000)
        p = u.int_in(d["pen_usd"], 0, 500000)
        r = u.int_in(d["rest_n"], 0, 100)
        e = u.int_in(d["ease_n"], 0, 100)
        if any(v is None for v in (t, p, r, e)):
            return u.inv(tid, "bad_input")
        owed = p + t
        cnt = e + r
        res = {"task_id": tid, "status": "valid"}
        res["delq_usd"] = owed
        res["enc_cnt"] = cnt
        res["mkt_ok"] = (owed == 0) and (r == 0)
        return res

    def fn_check_tnc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["enc_n"], 1, 500)
        c = u.int_in(d["cur_n"], 0, 500)
        u0 = u.int_in(d["cur_usd"], 0, 10000000)
        s = u.int_in(d["esc_usd"], 0, 10000000)
        if any(v is None for v in (e, c, u0, s)) or c > e:
            return u.inv(tid, "bad_input")
        left = e - c
        gap = u0 - s if u0 > s else 0
        out = {"task_id": tid, "status": "valid"}
        out["open_enc"] = left
        out["esc_short"] = gap
        out["clear_cls"] = (c == e) and (s >= u0)
        return out

    def fn_check_lnv(tid, d, u):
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
        f = u.int_in(d["flds_n"], 1, 200)
        o = u.int_in(d["flds_ok"], 0, 200)
        s = u.int_in(d["sig_n"], 0, 50)
        r = u.int_in(d["sig_req"], 1, 50)
        if any(v is None for v in (f, o, s, r)) or o > f or s > r:
            return u.inv(tid, "bad_input")
        gap = f - o
        rate = rhe(10000 * o, f)
        res = {"task_id": tid, "status": "valid"}
        res["miss_fld"] = gap
        res["fld_bps"] = rate
        res["reg_ready"] = (o == f) and (s == r)
        return res

    CHECK_FNS = {
        "onet-9231-examine-documentation-mortgages-liens-judgments": fn_check_mgl,
        "onet-9232-read-search-requests-ascertain-types": fn_check_trq,
        "onet-9234-examine-individual-titles-restrictions-delinquent": fn_check_tdl,
        "onet-9235-prepare-reports-describing-any-title": fn_check_tnc,
        "onet-9236-verify-accuracy-completeness-land-documents": fn_check_lnv,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_ten(tid, d, u):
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
        r = u.int_in(d["recs_n"], 1, 10000)
        n = u.int_in(d["new_n"], 0, 10000)
        u0 = u.int_in(d["upd_n"], 0, 10000)
        j = u.int_in(d["rej_n"], 0, 5000)
        if any(v is None for v in (r, n, u0, j)) or n + u0 + j != r:
            return u.inv(tid, "bad_input")
        good = u0 + n
        rate = rhe(10000 * good, r)
        res = {"task_id": tid, "status": "valid"}
        res["acc_n"] = good
        res["acc_bps"] = rate
        res["clean_bat"] = not (j > 0)
        return res

    def fn_check_tpl(tid, d, u):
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
        c = u.int_in(d["cov_k"], 10, 10000000)
        r = u.int_in(d["rate_bps"], 5, 200)
        e = u.int_in(d["end_usd"], 0, 50000)
        x = u.int_in(d["exc_n"], 0, 100)
        if any(v is None for v in (c, r, e, x)):
            return u.inv(tid, "bad_input")
        base = rhe(r * c * 1000, 10000)
        due = e + base
        out = {"task_id": tid, "status": "valid"}
        out["prem_usd"] = base
        out["tot_usd"] = due
        out["std_exc"] = not (x > 5)
        return out

    def fn_check_cls(tid, d, u):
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
        p = u.int_in(d["price_k"], 10, 10000000)
        l = u.int_in(d["loan_k"], 0, 10000000)
        c = u.int_in(d["cost_k"], 0, 1000000)
        e = u.int_in(d["ear_k"], 0, 1000000)
        if any(v is None for v in (p, l, c, e)):
            return u.inv(tid, "bad_input")
        due = (c + p) - (e + l)
        ratio = rhe(10000 * l, p)
        res = {"task_id": tid, "status": "valid"}
        res["cash_k"] = due
        res["ltv_bps"] = ratio
        res["pmi_req"] = ratio > 8000
        return res

    def fn_check_lrg(tid, d, u):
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
        r = u.int_in(d["req_chk"], 1, 100)
        m = u.int_in(d["met_chk"], 0, 100)
        d0 = u.int_in(d["def_cnt"], 0, 100)
        s = u.int_in(d["stamp_ok"], 0, 50)
        if any(v is None for v in (r, m, d0, s)) or m > r:
            return u.inv(tid, "bad_input")
        gap = r - m
        rate = rhe(10000 * m, r)
        out = {"task_id": tid, "status": "valid"}
        out["miss_chk"] = gap
        out["chk_bps"] = rate
        out["can_reg"] = (m == r) and (d0 == 0) and (s > 0)
        return out

    def fn_check_rgf(tid, d, u):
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
        p = u.int_in(d["pages"], 1, 500)
        b = u.int_in(d["base_usd"], 10, 500)
        u0 = u.int_in(d["pg_usd"], 1, 50)
        v = u.int_in(d["val_k"], 1, 10000000)
        if any(v is None for v in (p, b, u0, v)):
            return u.inv(tid, "bad_input")
        ext = p - 1 if p > 1 else 0
        fee = b + u0 * ext
        trf = rhe(2 * v, 1)
        sm = trf + fee
        res = {"task_id": tid, "status": "valid"}
        res["rec_usd"] = fee
        res["tax_usd"] = trf
        res["tot_usd"] = sm
        res["high_fee"] = not (sm < 1000)
        return res

    CHECK_FNS = {
        "onet-9238-enter-record-keeping-data-create": fn_check_ten,
        "onet-9241-prepare-issue-title-commitments-title": fn_check_tpl,
        "onet-9244-prepare-real-estate-closing-statements": fn_check_cls,
        "onet-9245-whether-land-documents-registered-under": fn_check_lrg,
        "onet-9246-assess-fees-registration-property-documents": fn_check_rgf,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_pdf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["added"], 0, 5000)
        r = u.int_in(d["removed"], 0, 5000)
        m = u.int_in(d["mod_n"], 0, 5000)
        b = u.int_in(d["break_n"], 0, 1000)
        if any(v is None for v in (a, r, m, b)) or a + r + m == 0:
            return u.inv(tid, "bad_input")
        sm = m + r + a
        delta = a - r
        res = {"task_id": tid, "status": "valid"}
        res["tot_chg"] = sm
        res["net_cl"] = delta
        res["major_chg"] = b >= 1
        return res

    def fn_check_pii(tid, d, u):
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
        c = u.int_in(d["cols_n"], 1, 10000)
        p = u.int_in(d["pii_n"], 0, 10000)
        e = u.int_in(d["enc_n"], 0, 10000)
        r = u.int_in(d["ret_ok"], 0, 10000)
        if any(v is None for v in (c, p, e, r)) or p > c or e > p or r > p:
            return u.inv(tid, "bad_input")
        gap = p - e
        rate = rhe(10000 * p, c)
        out = {"task_id": tid, "status": "valid"}
        out["unenc_pii"] = gap
        out["pii_bps"] = rate
        out["pii_ok"] = (e == p) and (r == p)
        return out

    def fn_check_rdl(tid, d, u):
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
        c = u.int_in(d["cl_cnt"], 1, 2000)
        a = u.int_in(d["acc_n"], 0, 2000)
        r = u.int_in(d["rej_n"], 0, 2000)
        h = u.int_in(d["hi_rsk"], 0, 500)
        if any(v is None for v in (c, a, r, h)) or a + r > c:
            return u.inv(tid, "bad_input")
        rem = c - (r + a)
        rate = rhe(10000 * a, c)
        res = {"task_id": tid, "status": "valid"}
        res["open_cl"] = rem
        res["acc_bps"] = rate
        res["ready_sig"] = (rem == 0) and (h == 0)
        return res

    def fn_check_slc(tid, d, u):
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
        u0 = u.int_in(d["up_bps"], 9000, 10000)
        t = u.int_in(d["tgt_bps"], 9500, 10000)
        i = u.int_in(d["inv_usd"], 100, 10000000)
        c = u.int_in(d["crd_bps"], 0, 5000)
        if any(v is None for v in (u0, t, i, c)):
            return u.inv(tid, "bad_input")
        short = t - u0 if t > u0 else 0
        reb = rhe(c * i, 10000) if short > 0 else 0
        out = {"task_id": tid, "status": "valid"}
        out["miss_bps"] = short
        out["crd_usd"] = reb
        out["sla_breach"] = u0 < t
        return out

    def fn_check_sc2(tid, d, u):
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
        t = u.int_in(d["tsc_n"], 1, 500)
        c = u.int_in(d["cov_n"], 0, 500)
        e = u.int_in(d["ev_files"], 0, 50000)
        s = u.int_in(d["stale_n"], 0, 500)
        if any(v is None for v in (t, c, e, s)) or c > t:
            return u.inv(tid, "bad_input")
        miss_c = t - c
        rate = rhe(10000 * c, t)
        res = {"task_id": tid, "status": "valid"}
        res["gap_tsc"] = miss_c
        res["cov_bps"] = rate
        res["aud_ready"] = (c == t) and (s == 0)
        return res

    CHECK_FNS = {
        "policy-diff-summary": fn_check_pdf,
        "privacy-data-inventory": fn_check_pii,
        "redline-clause-summary": fn_check_rdl,
        "sla-credit-clause-parse": fn_check_slc,
        "soc2-evidence-index": fn_check_sc2,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Examine legal data to determine advisability of defending or prosecuting lawsuit": "onet-3780-examine-legal-data-advisability-defending",
  "Prepare legal briefs and opinions, and file appeals in state and federal courts of appeal": "onet-3785-prepare-legal-briefs-opinions-file",
  "Read documents on pleadings and motions to ascertain facts and issues": "onet-5647-read-documents-pleadings-motions-ascertain",
  "Review and evaluate data on documents": "onet-7618-review-evaluate-data-documents-claim",
  "Conduct hearings to review and decide claims regarding issues": "onet-7625-conduct-hearings-review-decide-claims",
  "Examine documentation such as mortgages, liens, judgments, easements, plat books, maps, contracts": "onet-9231-examine-documentation-mortgages-liens-judgments",
  "Read search requests to ascertain types of title evidence required and": "onet-9232-read-search-requests-ascertain-types",
  "Examine individual titles to determine if restrictions": "onet-9234-examine-individual-titles-restrictions-delinquent",
  "Prepare reports describing any title encumbrances encountered during searching activities and outlining actions": "onet-9235-prepare-reports-describing-any-title",
  "Verify accuracy and completeness of land-related documents accepted for registration": "onet-9236-verify-accuracy-completeness-land-documents",
  "Enter into record-keeping systems appropriate data needed to create new title records or to update existing ones": "onet-9238-enter-record-keeping-data-create",
  "Prepare and issue title commitments and title insurance policies, based on information compiled from title searches": "onet-9241-prepare-issue-title-commitments-title",
  "Prepare real estate closing statements, using knowledge and expertise in real estate procedures": "onet-9244-prepare-real-estate-closing-statements",
  "Determine whether land-related documents can be registered under the relevant legislation": "onet-9245-whether-land-documents-registered-under",
  "Assess fees related to registration of property-related documents": "onet-9246-assess-fees-registration-property-documents",
  "Old vs new policy text to structured change log": "policy-diff-summary",
  "Schema & forms to PII field inventory JSON": "privacy-data-inventory",
  "Old vs counter-party redline clause pairs to structured issue-list JSON": "redline-clause-summary",
  "Cloud SLA contract text to uptime-tier & credit-% lookup JSON": "sla-credit-clause-parse",
  "Audit folder filenames + Trust Services Criteria to evidence matrix": "soc2-evidence-index"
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
