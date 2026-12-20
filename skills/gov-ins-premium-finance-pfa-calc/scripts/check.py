#!/usr/bin/env python3
"""Clean-room independent verifier for gov-ins-premium-finance-pfa-calc."""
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
  "gov-ins-premium-finance-pfa-calc": "gov-ins-premium-finance-pfa-calc",
  "gov-ins-prof-liab-hammer-audit": "gov-ins-prof-liab-hammer-audit",
  "gov-ins-prop-fnol-peril-reserve": "gov-ins-prop-fnol-peril-reserve",
  "gov-ins-wc-third-party-subro": "gov-ins-wc-third-party-subro",
  "life-insurance-ladder-calc": "life-insurance-ladder-calc",
  "onet-11293-assemble-compile-documents-loan-closings": "onet-11293-assemble-compile-documents-loan-closings",
  "onet-1262-write-field-medical-personnel-others": "onet-1262-write-field-medical-personnel-others",
  "onet-1265-review-company-records-amount-insurance": "onet-1265-review-company-records-amount-insurance",
  "onet-17699-verify-adherence-documentation-customs-insurance": "onet-17699-verify-adherence-documentation-customs-insurance",
  "onet-19573-assess-potential-impact-climate-change": "onet-19573-assess-potential-impact-climate-change",
  "onet-21045-examine-documents-degree-risk-factors": "onet-21045-examine-documents-degree-risk-factors",
  "onet-21417-examine-claims-forms-records-insurance": "onet-21417-examine-claims-forms-records-insurance",
  "onet-21418-analyze-gathered-investigation-report-findings": "onet-21418-analyze-gathered-investigation-report-findings",
  "onet-21419-review-police-reports-medical-treatment": "onet-21419-review-police-reports-medical-treatment",
  "onet-21427-examine-claims-investigated-insurance-adjusters": "onet-21427-examine-claims-investigated-insurance-adjusters",
  "onet-21428-verify-analyze-data-used-settling": "onet-21428-verify-analyze-data-used-settling",
  "onet-21429-enter-claim-payments-reserves-new": "onet-21429-enter-claim-payments-reserves-new",
  "onet-21431-collect-evidence-support-contested-claims": "onet-21431-collect-evidence-support-contested-claims",
  "onet-21434-maintain-claim-files-records-settled": "onet-21434-maintain-claim-files-records-settled",
  "onet-21438-examine-titles-property-validity-act": "onet-21438-examine-titles-property-validity-act"
}
REQ_FIELDS = {
  "gov-ins-premium-finance-pfa-calc": [
    "prem_c",
    "dn_bps",
    "apr_bps",
    "inst_n"
  ],
  "gov-ins-prof-liab-hammer-audit": [
    "lim_c",
    "def_c",
    "set_c",
    "hmr_bps"
  ],
  "gov-ins-prop-fnol-peril-reserve": [
    "loss_c",
    "ded_c",
    "lim_c",
    "mit_c"
  ],
  "gov-ins-wc-third-party-subro": [
    "paid_c",
    "rec_c",
    "fee_bps",
    "cost_c"
  ],
  "life-insurance-ladder-calc": [
    "p10_c",
    "p20_c",
    "p30_c",
    "sng_c"
  ],
  "onet-11293-assemble-compile-documents-loan-closings": [
    "docs_n",
    "recv_n",
    "sign_n",
    "max_gap"
  ],
  "onet-1262-write-field-medical-personnel-others": [
    "reqs_n",
    "resp_n",
    "age_d",
    "sla_d"
  ],
  "onet-1265-review-company-records-amount-insurance": [
    "pols_n",
    "in_f_c",
    "ret_c",
    "cap_c"
  ],
  "onet-17699-verify-adherence-documentation-customs-insurance": [
    "ship_n",
    "comp_n",
    "hold_n",
    "min_bps"
  ],
  "onet-19573-assess-potential-impact-climate-change": [
    "exp_c",
    "base_bp",
    "str_bp",
    "cap_c"
  ],
  "onet-21045-examine-documents-degree-risk-factors": [
    "hlth_pt",
    "fin_pt",
    "val_pt",
    "max_pt"
  ],
  "onet-21417-examine-claims-forms-records-insurance": [
    "clm_c",
    "ded_c",
    "lim_c",
    "excl_n"
  ],
  "onet-21418-analyze-gathered-investigation-report-findings": [
    "fnd_n",
    "ver_n",
    "red_n",
    "max_red"
  ],
  "onet-21419-review-police-reports-medical-treatment": [
    "bill_c",
    "elig_c",
    "fault_p",
    "cap_c"
  ],
  "onet-21427-examine-claims-investigated-insurance-adjusters": [
    "adj_c",
    "aud_c",
    "tol_bps",
    "files_n"
  ],
  "onet-21428-verify-analyze-data-used-settling": [
    "rec_n",
    "ver_n",
    "err_n",
    "max_err"
  ],
  "onet-21429-enter-claim-payments-reserves-new": [
    "open_c",
    "paid_c",
    "add_c",
    "cap_c"
  ],
  "onet-21431-collect-evidence-support-contested-claims": [
    "exh_n",
    "auth_n",
    "wit_n",
    "min_exh"
  ],
  "onet-21434-maintain-claim-files-records-settled": [
    "tot_n",
    "set_n",
    "rev_n",
    "max_rev"
  ],
  "onet-21438-examine-titles-property-validity-act": [
    "deed_n",
    "lien_n",
    "clr_n",
    "yrs_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-ins-premium-finance-pfa-calc": [
    "apr_bps",
    "dn_bps",
    "inst_n",
    "prem_c"
  ],
  "gov-ins-prof-liab-hammer-audit": [
    "def_c",
    "hmr_bps",
    "lim_c",
    "set_c"
  ],
  "gov-ins-prop-fnol-peril-reserve": [
    "ded_c",
    "lim_c",
    "loss_c",
    "mit_c"
  ],
  "gov-ins-wc-third-party-subro": [
    "cost_c",
    "fee_bps",
    "paid_c",
    "rec_c"
  ],
  "life-insurance-ladder-calc": [
    "p10_c",
    "p20_c",
    "p30_c",
    "sng_c"
  ],
  "onet-11293-assemble-compile-documents-loan-closings": [
    "docs_n",
    "max_gap",
    "recv_n",
    "sign_n"
  ],
  "onet-1262-write-field-medical-personnel-others": [
    "age_d",
    "reqs_n",
    "resp_n",
    "sla_d"
  ],
  "onet-1265-review-company-records-amount-insurance": [
    "cap_c",
    "in_f_c",
    "pols_n",
    "ret_c"
  ],
  "onet-17699-verify-adherence-documentation-customs-insurance": [
    "comp_n",
    "hold_n",
    "min_bps",
    "ship_n"
  ],
  "onet-19573-assess-potential-impact-climate-change": [
    "base_bp",
    "cap_c",
    "exp_c",
    "str_bp"
  ],
  "onet-21045-examine-documents-degree-risk-factors": [
    "fin_pt",
    "hlth_pt",
    "max_pt",
    "val_pt"
  ],
  "onet-21417-examine-claims-forms-records-insurance": [
    "clm_c",
    "ded_c",
    "excl_n",
    "lim_c"
  ],
  "onet-21418-analyze-gathered-investigation-report-findings": [
    "fnd_n",
    "max_red",
    "red_n",
    "ver_n"
  ],
  "onet-21419-review-police-reports-medical-treatment": [
    "bill_c",
    "cap_c",
    "elig_c",
    "fault_p"
  ],
  "onet-21427-examine-claims-investigated-insurance-adjusters": [
    "adj_c",
    "aud_c",
    "files_n",
    "tol_bps"
  ],
  "onet-21428-verify-analyze-data-used-settling": [
    "err_n",
    "max_err",
    "rec_n",
    "ver_n"
  ],
  "onet-21429-enter-claim-payments-reserves-new": [
    "add_c",
    "cap_c",
    "open_c",
    "paid_c"
  ],
  "onet-21431-collect-evidence-support-contested-claims": [
    "auth_n",
    "exh_n",
    "min_exh",
    "wit_n"
  ],
  "onet-21434-maintain-claim-files-records-settled": [
    "max_rev",
    "rev_n",
    "set_n",
    "tot_n"
  ],
  "onet-21438-examine-titles-property-validity-act": [
    "clr_n",
    "deed_n",
    "lien_n",
    "yrs_n"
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

    def fn_check_pfa(tid, d, u):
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
        p = u.int_in(d["prem_c"], 1000, 10**9)
        w = u.int_in(d["dn_bps"], 500, 8000)
        r = u.int_in(d["apr_bps"], 100, 4000)
        k = u.int_in(d["inst_n"], 2, 12)
        if any(v is None for v in (p, w, r, k)):
            return u.inv(tid, "bad_input")
        dp = rhe(w * p, 10000)
        amt = p - dp
        fee = rhe(k * r * amt, 120000)
        each = rhe(fee + amt, k)
        res = {"task_id": tid, "status": "valid"}
        res["fin_c"] = amt
        res["fin_chg_c"] = fee
        res["inst_c"] = each
        res["low_apr"] = 1800 >= r
        return res

    def fn_check_hmr(tid, d, u):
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
        l = u.int_in(d["lim_c"], 10000, 10**9)
        x = u.int_in(d["def_c"], 0, 10**9)
        s = u.int_in(d["set_c"], 0, 10**9)
        h = u.int_in(d["hmr_bps"], 0, 10000)
        if any(v is None for v in (l, x, s, h)):
            return u.inv(tid, "bad_input")
        sm = s + x
        rem = l - sm if l > sm else 0
        cap = rhe(h * s, 10000)
        out = {"task_id": tid, "status": "valid"}
        out["ins_rem_c"] = rem
        out["hmr_shr_c"] = cap
        out["eroded"] = l < sm
        return out

    def fn_check_fnl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["loss_c"], 100, 10**9)
        b = u.int_in(d["ded_c"], 0, 10**8)
        l = u.int_in(d["lim_c"], 1000, 10**9)
        m = u.int_in(d["mit_c"], 0, 10**8)
        if any(v is None for v in (a, b, l, m)):
            return u.inv(tid, "bad_input")
        clm = a - b if a > b else 0
        tot = clm + m
        resv = l if tot >= l else tot
        res = {"task_id": tid, "status": "valid"}
        res["net_loss_c"] = clm
        res["resv_c"] = resv
        res["at_limit"] = tot >= l
        return res

    def fn_check_wcs(tid, d, u):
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
        p = u.int_in(d["paid_c"], 100, 10**9)
        r = u.int_in(d["rec_c"], 100, 10**9)
        f = u.int_in(d["fee_bps"], 0, 5000)
        c = u.int_in(d["cost_c"], 0, 10**8)
        if any(v is None for v in (p, r, f, c)) or c > r:
            return u.inv(tid, "bad_input")
        atty = rhe(f * r, 10000)
        avail = r - (atty + c)
        if avail < 0:
            avail = 0
        ln = p if p <= avail else avail
        cr = avail - ln if avail > ln else 0
        out = {"task_id": tid, "status": "valid"}
        out["lien_c"] = ln
        out["fut_cred_c"] = cr
        out["full_lien"] = avail >= p
        return out

    def fn_check_lif(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["p10_c"], 100, 10**7)
        y = u.int_in(d["p20_c"], 100, 10**7)
        z = u.int_in(d["p30_c"], 100, 10**7)
        s = u.int_in(d["sng_c"], 100, 10**8)
        if any(v is None for v in (x, y, z, s)):
            return u.inv(tid, "bad_input")
        ltot = 30 * z + 20 * y + 10 * x
        stot = 30 * s
        df = stot - ltot
        res = {"task_id": tid, "status": "valid"}
        res["lad_tot_c"] = ltot
        res["sng_tot_c"] = stot
        res["save_c"] = df
        res["lad_wins"] = ltot < stot
        return res

    CHECK_FNS = {
        "gov-ins-premium-finance-pfa-calc": fn_check_pfa,
        "gov-ins-prof-liab-hammer-audit": fn_check_hmr,
        "gov-ins-prop-fnol-peril-reserve": fn_check_fnl,
        "gov-ins-wc-third-party-subro": fn_check_wcs,
        "life-insurance-ladder-calc": fn_check_lif,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_lnc(tid, d, u):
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
        n = u.int_in(d["docs_n"], 1, 500)
        r = u.int_in(d["recv_n"], 0, 500)
        s = u.int_in(d["sign_n"], 0, 500)
        m = u.int_in(d["max_gap"], 0, 500)
        if any(v is None for v in (n, r, s, m)) or r > n or s > r:
            return u.inv(tid, "bad_input")
        rem = n - s
        rate = rhe(s * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["gap_docs"] = rem
        res["sign_bps"] = rate
        res["cls_ready"] = m >= rem
        return res

    def fn_check_mdq(tid, d, u):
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
        q = u.int_in(d["reqs_n"], 1, 5000)
        r = u.int_in(d["resp_n"], 0, 5000)
        a = u.int_in(d["age_d"], 0, 365)
        s = u.int_in(d["sla_d"], 1, 365)
        if any(v is None for v in (q, r, a, s)) or r > q:
            return u.inv(tid, "bad_input")
        pend = q - r
        pct = rhe(r * 10000, q)
        out = {"task_id": tid, "status": "valid"}
        out["open_inq"] = pend
        out["resp_bps"] = pct
        out["sla_ok"] = s >= a
        return out

    def fn_check_inf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pols_n"], 1, 10000)
        f = u.int_in(d["in_f_c"], 1000, 10**10)
        r = u.int_in(d["ret_c"], 1000, 10**10)
        c = u.int_in(d["cap_c"], 1000, 10**10)
        if any(v is None for v in (p, f, r, c)) or r > c:
            return u.inv(tid, "bad_input")
        cd = f - r if f > r else 0
        ex = f - c if f > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["ceded_c"] = cd
        res["over_cap_c"] = ex
        res["reins_req"] = f > r
        return res

    def fn_check_cst(tid, d, u):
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
        s = u.int_in(d["ship_n"], 1, 20000)
        c = u.int_in(d["comp_n"], 0, 20000)
        h = u.int_in(d["hold_n"], 0, 20000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (s, c, h, m)) or c + h > s:
            return u.inv(tid, "bad_input")
        pct = rhe(c * 10000, s)
        out = {"task_id": tid, "status": "valid"}
        out["comp_bps"] = pct
        out["hold_cnt"] = h
        out["clear_ok"] = (pct >= m) and (h == 0)
        return out

    def fn_check_cli(tid, d, u):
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
        e = u.int_in(d["exp_c"], 1000, 10**10)
        b = u.int_in(d["base_bp"], 1, 5000)
        s = u.int_in(d["str_bp"], 1, 8000)
        c = u.int_in(d["cap_c"], 1000, 10**10)
        if any(v is None for v in (e, b, s, c)):
            return u.inv(tid, "bad_input")
        lb = rhe(b * e, 10000)
        ls = rhe(s * e, 10000)
        df = ls - lb
        res = {"task_id": tid, "status": "valid"}
        res["base_loss_c"] = lb
        res["str_loss_c"] = ls
        res["delta_c"] = df
        res["cap_ok"] = c >= ls
        return res

    CHECK_FNS = {
        "onet-11293-assemble-compile-documents-loan-closings": fn_check_lnc,
        "onet-1262-write-field-medical-personnel-others": fn_check_mdq,
        "onet-1265-review-company-records-amount-insurance": fn_check_inf,
        "onet-17699-verify-adherence-documentation-customs-insurance": fn_check_cst,
        "onet-19573-assess-potential-impact-climate-change": fn_check_cli,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_rsk(tid, d, u):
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
        a = u.int_in(d["hlth_pt"], 0, 100)
        b = u.int_in(d["fin_pt"], 0, 100)
        c = u.int_in(d["val_pt"], 0, 100)
        m = u.int_in(d["max_pt"], 10, 300)
        if any(v is None for v in (a, b, c, m)):
            return u.inv(tid, "bad_input")
        sm = c + b + a
        rt = rhe(sm * 10, 3)
        res = {"task_id": tid, "status": "valid"}
        res["risk_tot"] = sm
        res["avg_x10"] = rt
        res["accept"] = m >= sm
        return res

    def fn_check_cov(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clm_c"], 100, 10**9)
        x = u.int_in(d["ded_c"], 0, 10**8)
        l = u.int_in(d["lim_c"], 1000, 10**9)
        e = u.int_in(d["excl_n"], 0, 50)
        if any(v is None for v in (c, x, l, e)):
            return u.inv(tid, "bad_input")
        net = c - x if c > x else 0
        if net > l:
            net = l
        amt = 0 if e != 0 else net
        out = {"task_id": tid, "status": "valid"}
        out["pay_c"] = amt
        out["covered"] = (e == 0) and (amt != 0)
        return out

    def fn_check_ivf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fnd_n"], 1, 2000)
        v = u.int_in(d["ver_n"], 0, 2000)
        r = u.int_in(d["red_n"], 0, 2000)
        m = u.int_in(d["max_red"], 0, 500)
        if any(x is None for x in (f, v, r, m)) or v > f or r > f:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rate
        res["unver_n"] = f - v
        res["escalate"] = m < r
        return res

    def fn_check_pmd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bill_c"], 100, 10**9)
        e = u.int_in(d["elig_c"], 0, 10**9)
        f = u.int_in(d["fault_p"], 0, 100)
        c = u.int_in(d["cap_c"], 1000, 10**9)
        if any(v is None for v in (b, e, f, c)) or e > b:
            return u.inv(tid, "bad_input")
        net = rhe((100 - f) * e, 100)
        amt = c if net > c else net
        out = {"task_id": tid, "status": "valid"}
        out["adj_med_c"] = net
        out["pay_med_c"] = amt
        out["capped"] = c < net
        return out

    def fn_check_adj(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["adj_c"], 100, 10**9)
        b = u.int_in(d["aud_c"], 100, 10**9)
        t = u.int_in(d["tol_bps"], 10, 5000)
        f = u.int_in(d["files_n"], 1, 5000)
        if any(v is None for v in (a, b, t, f)):
            return u.inv(tid, "bad_input")
        df = a - b if a >= b else b - a
        rate = rhe(df * 10000, b)
        res = {"task_id": tid, "status": "valid"}
        res["var_c"] = df
        res["var_bps"] = rate
        res["in_tol"] = t >= rate
        return res

    CHECK_FNS = {
        "onet-21045-examine-documents-degree-risk-factors": fn_check_rsk,
        "onet-21417-examine-claims-forms-records-insurance": fn_check_cov,
        "onet-21418-analyze-gathered-investigation-report-findings": fn_check_ivf,
        "onet-21419-review-police-reports-medical-treatment": fn_check_pmd,
        "onet-21427-examine-claims-investigated-insurance-adjusters": fn_check_adj,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_stl(tid, d, u):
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
        r = u.int_in(d["rec_n"], 1, 20000)
        v = u.int_in(d["ver_n"], 0, 20000)
        e = u.int_in(d["err_n"], 0, 20000)
        m = u.int_in(d["max_err"], 0, 2000)
        if any(x is None for x in (r, v, e, m)) or v > r or e > r:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rate
        res["pend_n"] = r - v
        res["settle_ok"] = (v == r) and (e <= m)
        return res

    def fn_check_prs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["open_c"], 0, 10**9)
        p = u.int_in(d["paid_c"], 0, 10**9)
        a = u.int_in(d["add_c"], 0, 10**9)
        c = u.int_in(d["cap_c"], 1000, 10**9)
        if any(v is None for v in (o, p, a, c)):
            return u.inv(tid, "bad_input")
        net = (o + a) - p
        bal = net if net > 0 else 0
        tot = bal + p
        out = {"task_id": tid, "status": "valid"}
        out["end_rsv_c"] = bal
        out["incur_c"] = tot
        out["over_auth"] = c < tot
        return out

    def fn_check_cev(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exh_n"], 1, 2000)
        a = u.int_in(d["auth_n"], 0, 2000)
        w = u.int_in(d["wit_n"], 0, 500)
        m = u.int_in(d["min_exh"], 1, 2000)
        if any(v is None for v in (e, a, w, m)) or a > e:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, e)
        gap = m - a if m > a else 0
        res = {"task_id": tid, "status": "valid"}
        res["auth_bps"] = rate
        res["gap_exh"] = gap
        res["trial_ok"] = (a >= m) and (w > 0)
        return res

    def fn_check_cfl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_n"], 1, 50000)
        s = u.int_in(d["set_n"], 0, 50000)
        r = u.int_in(d["rev_n"], 0, 50000)
        m = u.int_in(d["max_rev"], 0, 50000)
        if any(v is None for v in (t, s, r, m)) or s + r > t:
            return u.inv(tid, "bad_input")
        pct = rhe(s * 10000, t)
        rem = t - s
        out = {"task_id": tid, "status": "valid"}
        out["set_bps"] = pct
        out["open_n"] = rem
        out["rev_ok"] = m >= r
        return out

    def fn_check_ttv(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["deed_n"], 1, 500)
        l = u.int_in(d["lien_n"], 0, 500)
        c = u.int_in(d["clr_n"], 0, 500)
        y = u.int_in(d["yrs_n"], 1, 120)
        if any(v is None for v in (x, l, c, y)) or c > l:
            return u.inv(tid, "bad_input")
        rem = l - c
        rate = rhe(c * 10000, l) if l != 0 else 10000
        res = {"task_id": tid, "status": "valid"}
        res["open_lien"] = rem
        res["clr_bps"] = rate
        res["title_ok"] = (c == l) and (y >= 30)
        return res

    CHECK_FNS = {
        "onet-21428-verify-analyze-data-used-settling": fn_check_stl,
        "onet-21429-enter-claim-payments-reserves-new": fn_check_prs,
        "onet-21431-collect-evidence-support-contested-claims": fn_check_cev,
        "onet-21434-maintain-claim-files-records-settled": fn_check_cfl,
        "onet-21438-examine-titles-property-validity-act": fn_check_ttv,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Annual premium, down-payment % & PFA APR to installment schedule & unearned pay": "gov-ins-premium-finance-pfa-calc",
  "Professional liability / medmal quotes to defense-inside/outside & consent audit": "gov-ins-prof-liab-hammer-audit",
  "Home/commercial property loss narrative to peril code, mitigation & reserve tier": "gov-ins-prop-fnol-peril-reserve",
  "WC paid comp/med + third-party tort recovery to statutory lien & future credit": "gov-ins-wc-third-party-subro",
  "Term life policy quotes (10/20/30-yr) to laddered-vs-single premium JSON": "life-insurance-ladder-calc",
  "Assemble and compile documents for loan closings": "onet-11293-assemble-compile-documents-loan-closings",
  "Write to field representatives, medical personnel, or others to obtain further information, quote rates": "onet-1262-write-field-medical-personnel-others",
  "Review company records to determine amount of insurance in force on single risk or group of closely related risks": "onet-1265-review-company-records-amount-insurance",
  "Verify adherence of documentation to customs, insurance, or regulatory requirements": "onet-17699-verify-adherence-documentation-customs-insurance",
  "Assess the potential impact of climate change on business financial issues": "onet-19573-assess-potential-impact-climate-change",
  "Examine documents to determine degree of risk from factors such as applicant health, financial standing and value": "onet-21045-examine-documents-degree-risk-factors",
  "Examine claims forms and other records to determine insurance coverage": "onet-21417-examine-claims-forms-records-insurance",
  "Analyze information gathered by investigation and report findings and recommendations": "onet-21418-analyze-gathered-investigation-report-findings",
  "Review police reports, medical treatment records, medical bills": "onet-21419-review-police-reports-medical-treatment",
  "Examine claims investigated by insurance adjusters": "onet-21427-examine-claims-investigated-insurance-adjusters",
  "Verify and analyze data used in settling claims": "onet-21428-verify-analyze-data-used-settling",
  "Enter claim payments, reserves and new claims on computer system": "onet-21429-enter-claim-payments-reserves-new",
  "Collect evidence to support contested claims in court": "onet-21431-collect-evidence-support-contested-claims",
  "Maintain claim files, such as records of settled claims and an inventory of claims requiring detailed analysis": "onet-21434-maintain-claim-files-records-settled",
  "Examine titles to property to determine validity and act as company agent in transactions with property owners": "onet-21438-examine-titles-property-validity-act"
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
