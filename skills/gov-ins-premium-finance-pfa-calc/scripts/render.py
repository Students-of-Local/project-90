#!/usr/bin/env python3
"""Deterministic renderer for gov-ins-premium-finance-pfa-calc."""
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

    def fn_render_pfa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prem_c"], 1000, 10**9)
        dn = u.int_in(d["dn_bps"], 500, 8000)
        ap = u.int_in(d["apr_bps"], 100, 4000)
        ns = u.int_in(d["inst_n"], 2, 12)
        if None in (pr, dn, ap, ns):
            return u.inv(tid, "bad_input")
        down = u.div_he(pr * dn, 10000)
        fin = pr - down
        chg = u.div_he(fin * ap * ns, 120000)
        pmt = u.div_he(fin + chg, ns)
        return {
            "task_id": tid,
            "status": "valid",
            "fin_c": fin,
            "fin_chg_c": chg,
            "inst_c": pmt,
            "low_apr": ap <= 1800,
        }

    def fn_render_hmr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lm = u.int_in(d["lim_c"], 10000, 10**9)
        df = u.int_in(d["def_c"], 0, 10**9)
        st = u.int_in(d["set_c"], 0, 10**9)
        hb = u.int_in(d["hmr_bps"], 0, 10000)
        if None in (lm, df, st, hb):
            return u.inv(tid, "bad_input")
        tot = df + st
        ins_rem = max(0, lm - tot)
        shr = u.div_he(st * hb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "ins_rem_c": ins_rem,
            "hmr_shr_c": shr,
            "eroded": tot > lm,
        }

    def fn_render_fnl(tid, d, u):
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
        mt = u.int_in(d["mit_c"], 0, 10**8)
        if None in (ls, dd, lm, mt):
            return u.inv(tid, "bad_input")
        net = max(0, ls - dd)
        rsv = min(lm, net + mt)
        return {
            "task_id": tid,
            "status": "valid",
            "net_loss_c": net,
            "resv_c": rsv,
            "at_limit": net + mt >= lm,
        }

    def fn_render_wcs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pd = u.int_in(d["paid_c"], 100, 10**9)
        rc = u.int_in(d["rec_c"], 100, 10**9)
        fb = u.int_in(d["fee_bps"], 0, 5000)
        cs = u.int_in(d["cost_c"], 0, 10**8)
        if None in (pd, rc, fb, cs) or cs > rc:
            return u.inv(tid, "bad_input")
        fee = u.div_he(rc * fb, 10000)
        net_r = max(0, rc - fee - cs)
        lien = min(pd, net_r)
        cred = max(0, net_r - lien)
        return {
            "task_id": tid,
            "status": "valid",
            "lien_c": lien,
            "fut_cred_c": cred,
            "full_lien": lien == pd,
        }

    def fn_render_lif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["p10_c"], 100, 10**7)
        b = u.int_in(d["p20_c"], 100, 10**7)
        c = u.int_in(d["p30_c"], 100, 10**7)
        sg = u.int_in(d["sng_c"], 100, 10**8)
        if None in (a, b, c, sg):
            return u.inv(tid, "bad_input")
        lad = a * 10 + b * 20 + c * 30
        sng = sg * 30
        sav = sng - lad
        return {
            "task_id": tid,
            "status": "valid",
            "lad_tot_c": lad,
            "sng_tot_c": sng,
            "save_c": sav,
            "lad_wins": sav > 0,
        }

    RENDER_FNS = {
        "gov-ins-premium-finance-pfa-calc": fn_render_pfa,
        "gov-ins-prof-liab-hammer-audit": fn_render_hmr,
        "gov-ins-prop-fnol-peril-reserve": fn_render_fnl,
        "gov-ins-wc-third-party-subro": fn_render_wcs,
        "life-insurance-ladder-calc": fn_render_lif,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_lnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs_n"], 1, 500)
        rc = u.int_in(d["recv_n"], 0, 500)
        sg = u.int_in(d["sign_n"], 0, 500)
        mg = u.int_in(d["max_gap"], 0, 500)
        if None in (dc, rc, sg, mg) or rc > dc or sg > rc:
            return u.inv(tid, "bad_input")
        gap = dc - sg
        sbps = u.div_he(sg * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_docs": gap,
            "sign_bps": sbps,
            "cls_ready": gap <= mg,
        }

    def fn_render_mdq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs_n"], 1, 5000)
        rs = u.int_in(d["resp_n"], 0, 5000)
        ag = u.int_in(d["age_d"], 0, 365)
        sl = u.int_in(d["sla_d"], 1, 365)
        if None in (rq, rs, ag, sl) or rs > rq:
            return u.inv(tid, "bad_input")
        open_n = rq - rs
        rbps = u.div_he(rs * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "open_inq": open_n,
            "resp_bps": rbps,
            "sla_ok": ag <= sl,
        }

    def fn_render_inf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["pols_n"], 1, 10000)
        if_c = u.int_in(d["in_f_c"], 1000, 10**10)
        rt = u.int_in(d["ret_c"], 1000, 10**10)
        cp = u.int_in(d["cap_c"], 1000, 10**10)
        if None in (pl, if_c, rt, cp) or rt > cp:
            return u.inv(tid, "bad_input")
        ced = max(0, if_c - rt)
        over = max(0, if_c - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "ceded_c": ced,
            "over_cap_c": over,
            "reins_req": ced > 0,
        }

    def fn_render_cst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["ship_n"], 1, 20000)
        cm = u.int_in(d["comp_n"], 0, 20000)
        hd = u.int_in(d["hold_n"], 0, 20000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (sh, cm, hd, mb) or cm + hd > sh:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cm * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cbps,
            "hold_cnt": hd,
            "clear_ok": cbps >= mb and hd == 0,
        }

    def fn_render_cli(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exp_c"], 1000, 10**10)
        bs = u.int_in(d["base_bp"], 1, 5000)
        st = u.int_in(d["str_bp"], 1, 8000)
        cp = u.int_in(d["cap_c"], 1000, 10**10)
        if None in (ex, bs, st, cp):
            return u.inv(tid, "bad_input")
        bl = u.div_he(ex * bs, 10000)
        sl = u.div_he(ex * st, 10000)
        inc = sl - bl
        return {
            "task_id": tid,
            "status": "valid",
            "base_loss_c": bl,
            "str_loss_c": sl,
            "delta_c": inc,
            "cap_ok": sl <= cp,
        }

    RENDER_FNS = {
        "onet-11293-assemble-compile-documents-loan-closings": fn_render_lnc,
        "onet-1262-write-field-medical-personnel-others": fn_render_mdq,
        "onet-1265-review-company-records-amount-insurance": fn_render_inf,
        "onet-17699-verify-adherence-documentation-customs-insurance": fn_render_cst,
        "onet-19573-assess-potential-impact-climate-change": fn_render_cli,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_rsk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hl = u.int_in(d["hlth_pt"], 0, 100)
        fn = u.int_in(d["fin_pt"], 0, 100)
        vl = u.int_in(d["val_pt"], 0, 100)
        mx = u.int_in(d["max_pt"], 10, 300)
        if None in (hl, fn, vl, mx):
            return u.inv(tid, "bad_input")
        tot = hl + fn + vl
        avg = u.div_he(tot * 10, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_tot": tot,
            "avg_x10": avg,
            "accept": tot <= mx,
        }

    def fn_render_cov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clm_c"], 100, 10**9)
        dd = u.int_in(d["ded_c"], 0, 10**8)
        lm = u.int_in(d["lim_c"], 1000, 10**9)
        ex = u.int_in(d["excl_n"], 0, 50)
        if None in (cl, dd, lm, ex):
            return u.inv(tid, "bad_input")
        pay = 0 if ex > 0 else min(lm, max(0, cl - dd))
        return {
            "task_id": tid,
            "status": "valid",
            "pay_c": pay,
            "covered": ex == 0 and pay > 0,
        }

    def fn_render_ivf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["fnd_n"], 1, 2000)
        vr = u.int_in(d["ver_n"], 0, 2000)
        rd = u.int_in(d["red_n"], 0, 2000)
        mr = u.int_in(d["max_red"], 0, 500)
        if None in (fn, vr, rd, mr) or vr > fn or rd > fn:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "unver_n": fn - vr,
            "escalate": rd > mr,
        }

    def fn_render_pmd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bill_c"], 100, 10**9)
        el = u.int_in(d["elig_c"], 0, 10**9)
        fp = u.int_in(d["fault_p"], 0, 100)
        cp = u.int_in(d["cap_c"], 1000, 10**9)
        if None in (bl, el, fp, cp) or el > bl:
            return u.inv(tid, "bad_input")
        adj = u.div_he(el * (100 - fp), 100)
        pay = min(cp, adj)
        return {
            "task_id": tid,
            "status": "valid",
            "adj_med_c": adj,
            "pay_med_c": pay,
            "capped": adj > cp,
        }

    def fn_render_adj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        aj = u.int_in(d["adj_c"], 100, 10**9)
        au = u.int_in(d["aud_c"], 100, 10**9)
        tb = u.int_in(d["tol_bps"], 10, 5000)
        fl = u.int_in(d["files_n"], 1, 5000)
        if None in (aj, au, tb, fl):
            return u.inv(tid, "bad_input")
        var = abs(aj - au)
        vbps = u.div_he(var * 10000, au)
        return {
            "task_id": tid,
            "status": "valid",
            "var_c": var,
            "var_bps": vbps,
            "in_tol": vbps <= tb,
        }

    RENDER_FNS = {
        "onet-21045-examine-documents-degree-risk-factors": fn_render_rsk,
        "onet-21417-examine-claims-forms-records-insurance": fn_render_cov,
        "onet-21418-analyze-gathered-investigation-report-findings": fn_render_ivf,
        "onet-21419-review-police-reports-medical-treatment": fn_render_pmd,
        "onet-21427-examine-claims-investigated-insurance-adjusters": fn_render_adj,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_stl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rec_n"], 1, 20000)
        vr = u.int_in(d["ver_n"], 0, 20000)
        er = u.int_in(d["err_n"], 0, 20000)
        me = u.int_in(d["max_err"], 0, 2000)
        if None in (rc, vr, er, me) or vr > rc or er > rc:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "pend_n": rc - vr,
            "settle_ok": vr == rc and er <= me,
        }

    def fn_render_prs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["open_c"], 0, 10**9)
        pd = u.int_in(d["paid_c"], 0, 10**9)
        ad = u.int_in(d["add_c"], 0, 10**9)
        cp = u.int_in(d["cap_c"], 1000, 10**9)
        if None in (op, pd, ad, cp):
            return u.inv(tid, "bad_input")
        end = max(0, op + ad - pd)
        inc = pd + end
        return {
            "task_id": tid,
            "status": "valid",
            "end_rsv_c": end,
            "incur_c": inc,
            "over_auth": inc > cp,
        }

    def fn_render_cev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exh_n"], 1, 2000)
        au = u.int_in(d["auth_n"], 0, 2000)
        wt = u.int_in(d["wit_n"], 0, 500)
        me = u.int_in(d["min_exh"], 1, 2000)
        if None in (ex, au, wt, me) or au > ex:
            return u.inv(tid, "bad_input")
        abps = u.div_he(au * 10000, ex)
        return {
            "task_id": tid,
            "status": "valid",
            "auth_bps": abps,
            "gap_exh": max(0, me - au),
            "trial_ok": au >= me and wt >= 1,
        }

    def fn_render_cfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tot_n"], 1, 50000)
        st = u.int_in(d["set_n"], 0, 50000)
        rv = u.int_in(d["rev_n"], 0, 50000)
        mr = u.int_in(d["max_rev"], 0, 50000)
        if None in (tt, st, rv, mr) or st + rv > tt:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(st * 10000, tt)
        act = tt - st
        return {
            "task_id": tid,
            "status": "valid",
            "set_bps": sbps,
            "open_n": act,
            "rev_ok": rv <= mr,
        }

    def fn_render_ttv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dd = u.int_in(d["deed_n"], 1, 500)
        ln = u.int_in(d["lien_n"], 0, 500)
        cl = u.int_in(d["clr_n"], 0, 500)
        yr = u.int_in(d["yrs_n"], 1, 120)
        if None in (dd, ln, cl, yr) or cl > ln:
            return u.inv(tid, "bad_input")
        op = ln - cl
        cbps = u.div_he(cl * 10000, ln) if ln > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "open_lien": op,
            "clr_bps": cbps,
            "title_ok": op == 0 and yr >= 30,
        }

    RENDER_FNS = {
        "onet-21428-verify-analyze-data-used-settling": fn_render_stl,
        "onet-21429-enter-claim-payments-reserves-new": fn_render_prs,
        "onet-21431-collect-evidence-support-contested-claims": fn_render_cev,
        "onet-21434-maintain-claim-files-records-settled": fn_render_cfl,
        "onet-21438-examine-titles-property-validity-act": fn_render_ttv,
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
