#!/usr/bin/env python3
"""Clean-room independent verifier for onet-15990-develop-core-analytical-capabilities-model."""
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
  "onet-15990-develop-core-analytical-capabilities-model": "onet-15990-develop-core-analytical-capabilities-model",
  "onet-15997-apply-mathematical-statistical-techniques-address": "onet-15997-apply-mathematical-statistical-techniques-address",
  "onet-16045-review-reports-suspected-fraud-need": "onet-16045-review-reports-suspected-fraud-need",
  "onet-16046-prepare-written-reports-investigation-findings": "onet-16046-prepare-written-reports-investigation-findings",
  "onet-16053-document-investigative": "onet-16053-document-investigative",
  "onet-16054-create-maintain-logs-records-databases": "onet-16054-create-maintain-logs-records-databases",
  "onet-16056-conduct-depth-investigations-suspicious-financial": "onet-16056-conduct-depth-investigations-suspicious-financial",
  "onet-16187-conduct-financial-modeling-online-marketing": "onet-16187-conduct-financial-modeling-online-marketing",
  "onet-16192-collect-analyze-web-metrics-visits": "onet-16192-collect-analyze-web-metrics-visits",
  "onet-17610-perform-accounting-duties-recording-daily": "onet-17610-perform-accounting-duties-recording-daily",
  "onet-18027-establish-regulatory-priorities-budgets-allocate": "onet-18027-establish-regulatory-priorities-budgets-allocate",
  "onet-18918-monitor-budgets-expense-reports-financial": "onet-18918-monitor-budgets-expense-reports-financial",
  "onet-18926-conduct-research-identify-goals-net": "onet-18926-conduct-research-identify-goals-net",
  "onet-18934-assess-clients-overall-financial-situations": "onet-18934-assess-clients-overall-financial-situations",
  "onet-18936-create-debt-management-plans-spending": "onet-18936-create-debt-management-plans-spending",
  "onet-18937-estimate-time-debt-repayment-given": "onet-18937-estimate-time-debt-repayment-given",
  "onet-18942-prepare-written-documents-establish-contracts": "onet-18942-prepare-written-documents-establish-contracts",
  "onet-18947-review-changes-financial-family-employment": "onet-18947-review-changes-financial-family-employment",
  "onet-18950-create-action-plans-assist-clients": "onet-18950-create-action-plans-assist-clients",
  "onet-19559-evaluate-modes-training-delivery-person": "onet-19559-evaluate-modes-training-delivery-person"
}
REQ_FIELDS = {
  "onet-15990-develop-core-analytical-capabilities-model": [
    "mods",
    "tested",
    "cov_bps",
    "min_cov"
  ],
  "onet-15997-apply-mathematical-statistical-techniques-address": [
    "mean_bps",
    "std_bps",
    "obs_bps"
  ],
  "onet-16045-review-reports-suspected-fraud-need": [
    "amt_cents",
    "prior_fl",
    "risk_bps"
  ],
  "onet-16046-prepare-written-reports-investigation-findings": [
    "cases",
    "substant",
    "recov_c",
    "loss_c"
  ],
  "onet-16053-document-investigative": [
    "steps",
    "logged",
    "evid_cnt",
    "sealed"
  ],
  "onet-16054-create-maintain-logs-records-databases": [
    "records",
    "verified",
    "dups"
  ],
  "onet-16056-conduct-depth-investigations-suspicious-financial": [
    "txns",
    "struct_c",
    "tot_amt",
    "thresh"
  ],
  "onet-16187-conduct-financial-modeling-online-marketing": [
    "ad_spend",
    "clicks",
    "conv_cnt",
    "rev_conv"
  ],
  "onet-16192-collect-analyze-web-metrics-visits": [
    "visits",
    "bounces",
    "signups"
  ],
  "onet-17610-perform-accounting-duties-recording-daily": [
    "debits",
    "credits",
    "entries"
  ],
  "onet-18027-establish-regulatory-priorities-budgets-allocate": [
    "tot_bud",
    "hi_wt",
    "med_wt",
    "lo_wt"
  ],
  "onet-18918-monitor-budgets-expense-reports-financial": [
    "raised",
    "prog_exp",
    "admin_exp"
  ],
  "onet-18926-conduct-research-identify-goals-net": [
    "net_worth",
    "prior_giv",
    "cap_bps"
  ],
  "onet-18934-assess-clients-overall-financial-situations": [
    "mo_inc",
    "mo_exp",
    "mo_debt",
    "liq_cash"
  ],
  "onet-18936-create-debt-management-plans-spending": [
    "mo_inc",
    "ess_exp",
    "min_debt",
    "extra_pay"
  ],
  "onet-18937-estimate-time-debt-repayment-given": [
    "debt",
    "apr_bps",
    "mo_pay"
  ],
  "onet-18942-prepare-written-documents-establish-contracts": [
    "retainer",
    "hrs_est",
    "hr_rate",
    "disc_bps"
  ],
  "onet-18947-review-changes-financial-family-employment": [
    "old_inc",
    "new_inc",
    "old_exp",
    "new_exp"
  ],
  "onet-18950-create-action-plans-assist-clients": [
    "mo_inc",
    "rent_est",
    "upfront",
    "sav_now"
  ],
  "onet-19559-evaluate-modes-training-delivery-person": [
    "learners",
    "in_pers_c",
    "virt_c",
    "travel_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-15990-develop-core-analytical-capabilities-model": [
    "cov_bps",
    "min_cov",
    "mods",
    "tested"
  ],
  "onet-15997-apply-mathematical-statistical-techniques-address": [
    "mean_bps",
    "obs_bps",
    "std_bps"
  ],
  "onet-16045-review-reports-suspected-fraud-need": [
    "amt_cents",
    "prior_fl",
    "risk_bps"
  ],
  "onet-16046-prepare-written-reports-investigation-findings": [
    "cases",
    "loss_c",
    "recov_c",
    "substant"
  ],
  "onet-16053-document-investigative": [
    "evid_cnt",
    "logged",
    "sealed",
    "steps"
  ],
  "onet-16054-create-maintain-logs-records-databases": [
    "dups",
    "records",
    "verified"
  ],
  "onet-16056-conduct-depth-investigations-suspicious-financial": [
    "struct_c",
    "thresh",
    "tot_amt",
    "txns"
  ],
  "onet-16187-conduct-financial-modeling-online-marketing": [
    "ad_spend",
    "clicks",
    "conv_cnt",
    "rev_conv"
  ],
  "onet-16192-collect-analyze-web-metrics-visits": [
    "bounces",
    "signups",
    "visits"
  ],
  "onet-17610-perform-accounting-duties-recording-daily": [
    "credits",
    "debits",
    "entries"
  ],
  "onet-18027-establish-regulatory-priorities-budgets-allocate": [
    "hi_wt",
    "lo_wt",
    "med_wt",
    "tot_bud"
  ],
  "onet-18918-monitor-budgets-expense-reports-financial": [
    "admin_exp",
    "prog_exp",
    "raised"
  ],
  "onet-18926-conduct-research-identify-goals-net": [
    "cap_bps",
    "net_worth",
    "prior_giv"
  ],
  "onet-18934-assess-clients-overall-financial-situations": [
    "liq_cash",
    "mo_debt",
    "mo_exp",
    "mo_inc"
  ],
  "onet-18936-create-debt-management-plans-spending": [
    "ess_exp",
    "extra_pay",
    "min_debt",
    "mo_inc"
  ],
  "onet-18937-estimate-time-debt-repayment-given": [
    "apr_bps",
    "debt",
    "mo_pay"
  ],
  "onet-18942-prepare-written-documents-establish-contracts": [
    "disc_bps",
    "hr_rate",
    "hrs_est",
    "retainer"
  ],
  "onet-18947-review-changes-financial-family-employment": [
    "new_exp",
    "new_inc",
    "old_exp",
    "old_inc"
  ],
  "onet-18950-create-action-plans-assist-clients": [
    "mo_inc",
    "rent_est",
    "sav_now",
    "upfront"
  ],
  "onet-19559-evaluate-modes-training-delivery-person": [
    "in_pers_c",
    "learners",
    "travel_c",
    "virt_c"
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

    def fn_check_mod_lib(tid, d, u):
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
        m = u.int_in(d["mods"], 1, 10**5)
        t = u.int_in(d["tested"], 0, 10**5)
        c = u.int_in(d["cov_bps"], 0, 10000)
        g = u.int_in(d["min_cov"], 0, 10000)
        if any(x is None for x in (m, t, c, g)) or t > m:
            return u.inv(tid, "bad_input")
        rem = m - t
        pct = rhe(10000 * t, m)
        ok = not (rem > 0 or c < g)
        return {
            "task_id": tid,
            "status": "valid",
            "untested": rem,
            "test_bps": pct,
            "pass_gate": ok,
        }

    def fn_check_fin_stt(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mean_bps"], -20000, 20000)
        s = u.int_in(d["std_bps"], 1, 20000)
        o = u.int_in(d["obs_bps"], -50000, 50000)
        if any(v is None for v in (m, s, o)):
            return u.inv(tid, "bad_input")
        delta = o - m
        z = rhe(100 * delta, s)
        mag = z if z >= 0 else -z
        return {
            "task_id": tid,
            "status": "valid",
            "diff_bps": delta,
            "z_x100": z,
            "outlier": not (mag < 200),
        }

    def fn_check_frd_rev(tid, d, u):
        def he(n, q):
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
        a = u.int_in(d["amt_cents"], 1, 10**12)
        p = u.int_in(d["prior_fl"], 0, 100)
        r = u.int_in(d["risk_bps"], 0, 10000)
        if any(x is None for x in (a, p, r)):
            return u.inv(tid, "bad_input")
        pts = 1500 * p + r
        loss = he(r * a, 10000)
        esc = not (a < 1000000 and pts < 7000)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_score": pts,
            "exp_loss": loss,
            "escalate": esc,
        }

    def fn_check_inv_rpt(tid, d, u):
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
        c = u.int_in(d["cases"], 1, 10**5)
        s = u.int_in(d["substant"], 0, 10**5)
        r = u.int_in(d["recov_c"], 0, 10**12)
        l = u.int_in(d["loss_c"], 1, 10**12)
        if any(v is None for v in (c, s, r, l)) or s > c or r > l:
            return u.inv(tid, "bad_input")
        sr = rhe(10000 * s, c)
        rr = rhe(10000 * r, l)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_bps": sr,
            "rec_bps": rr,
            "net_loss": l - r,
        }

    def fn_check_inv_doc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["steps"], 1, 10000)
        l = u.int_in(d["logged"], 0, 10000)
        e = u.int_in(d["evid_cnt"], 0, 10000)
        k = u.int_in(d["sealed"], 0, 10000)
        if any(x is None for x in (s, l, e, k)) or l > s or k > e:
            return u.inv(tid, "bad_input")
        g1 = s - l
        g2 = e - k
        return {
            "task_id": tid,
            "status": "valid",
            "miss_log": g1,
            "miss_seal": g2,
            "complete": (g1 + g2) == 0,
        }

    CHECK_FNS = {
        "onet-15990-develop-core-analytical-capabilities-model": fn_check_mod_lib,
        "onet-15997-apply-mathematical-statistical-techniques-address": fn_check_fin_stt,
        "onet-16045-review-reports-suspected-fraud-need": fn_check_frd_rev,
        "onet-16046-prepare-written-reports-investigation-findings": fn_check_inv_rpt,
        "onet-16053-document-investigative": fn_check_inv_doc,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_frd_log(tid, d, u):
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
        r = u.int_in(d["records"], 1, 10**7)
        v = u.int_in(d["verified"], 0, 10**7)
        p = u.int_in(d["dups"], 0, 10**7)
        if any(x is None for x in (r, v, p)) or v > r or p > r:
            return u.inv(tid, "bad_input")
        pend = r - v
        rate = rhe(10000 * v, r)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": pend,
            "ver_bps": rate,
            "clean": (pend + p) == 0,
        }

    def fn_check_aml_inv(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["txns"], 1, 10**6)
        s = u.int_in(d["struct_c"], 0, 10**6)
        a = u.int_in(d["tot_amt"], 1, 10**12)
        t = u.int_in(d["thresh"], 1, 10**12)
        if any(v is None for v in (n, s, a, t)) or s > n:
            return u.inv(tid, "bad_input")
        mean_t = he(a, n)
        file_sar = not (a < t and s < 3)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_txn": mean_t,
            "struct_cnt": s,
            "sar_req": file_sar,
        }

    def fn_check_mkt_mod(tid, d, u):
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
        s = u.int_in(d["ad_spend"], 1, 10**11)
        k = u.int_in(d["clicks"], 1, 10**8)
        c = u.int_in(d["conv_cnt"], 1, 10**7)
        r = u.int_in(d["rev_conv"], 1, 10**8)
        if any(x is None for x in (s, k, c, r)) or c > k:
            return u.inv(tid, "bad_input")
        sales = r * c
        ret = rhe(100 * sales, s)
        acq = rhe(s, c)
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev": sales,
            "roas_x100": ret,
            "cac_cents": acq,
        }

    def fn_check_web_met(tid, d, u):
        def he(n, q):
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
        v = u.int_in(d["visits"], 1, 10**8)
        b = u.int_in(d["bounces"], 0, 10**8)
        s = u.int_in(d["signups"], 0, 10**8)
        if any(x is None for x in (v, b, s)) or b > v or s > v:
            return u.inv(tid, "bad_input")
        stayed = v - b
        rb = he(10000 * b, v)
        rc = he(10000 * s, v)
        return {
            "task_id": tid,
            "status": "valid",
            "engaged": stayed,
            "bnc_bps": rb,
            "conv_bps": rc,
        }

    def fn_check_day_acc(tid, d, u):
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
        a = u.int_in(d["debits"], 0, 10**12)
        b = u.int_in(d["credits"], 0, 10**12)
        n = u.int_in(d["entries"], 1, 10**6)
        if any(x is None for x in (a, b, n)):
            return u.inv(tid, "bad_input")
        diff = a - b
        per = rhe(a, n)
        return {
            "task_id": tid,
            "status": "valid",
            "imbal": diff,
            "avg_entry": per,
            "balanced": a == b,
        }

    CHECK_FNS = {
        "onet-16054-create-maintain-logs-records-databases": fn_check_frd_log,
        "onet-16056-conduct-depth-investigations-suspicious-financial": fn_check_aml_inv,
        "onet-16187-conduct-financial-modeling-online-marketing": fn_check_mkt_mod,
        "onet-16192-collect-analyze-web-metrics-visits": fn_check_web_met,
        "onet-17610-perform-accounting-duties-recording-daily": fn_check_day_acc,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_reg_bud(tid, d, u):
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
        b = u.int_in(d["tot_bud"], 1, 10**12)
        h = u.int_in(d["hi_wt"], 1, 1000)
        m = u.int_in(d["med_wt"], 0, 1000)
        l = u.int_in(d["lo_wt"], 0, 1000)
        if any(x is None for x in (b, h, m, l)):
            return u.inv(tid, "bad_input")
        w = l + m + h
        a1 = rhe(h * b, w)
        a2 = rhe(m * b, w)
        a3 = b - (a1 + a2)
        return {
            "task_id": tid,
            "status": "valid",
            "hi_alloc": a1,
            "med_alloc": a2,
            "lo_alloc": a3,
        }

    def fn_check_fnd_mon(tid, d, u):
        def he(n, q):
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
        r = u.int_in(d["raised"], 0, 10**12)
        p = u.int_in(d["prog_exp"], 1, 10**12)
        a = u.int_in(d["admin_exp"], 0, 10**12)
        if any(v is None for v in (r, p, a)):
            return u.inv(tid, "bad_input")
        out = a + p
        share = he(10000 * p, out)
        net = r - out
        return {
            "task_id": tid,
            "status": "valid",
            "prog_bps": share,
            "surplus": net,
            "efficient": not (share < 7500),
        }

    def fn_check_dnr_res(tid, d, u):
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
        w = u.int_in(d["net_worth"], 1, 10**13)
        g = u.int_in(d["prior_giv"], 0, 10**12)
        b = u.int_in(d["cap_bps"], 1, 2000)
        if any(x is None for x in (w, g, b)):
            return u.inv(tid, "bad_input")
        cap = rhe(b * w, 10000)
        room = cap - g if cap > g else 0
        return {
            "task_id": tid,
            "status": "valid",
            "est_cap": cap,
            "upside": room,
            "major_dnr": not (cap < 1000000),
        }

    def fn_check_cli_sit(tid, d, u):
        def he(n, q):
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
        i = u.int_in(d["mo_inc"], 1, 10**10)
        e = u.int_in(d["mo_exp"], 1, 10**10)
        b = u.int_in(d["mo_debt"], 0, 10**10)
        c = u.int_in(d["liq_cash"], 0, 10**12)
        if any(v is None for v in (i, e, b, c)):
            return u.inv(tid, "bad_input")
        sur = i - (e + b)
        mos = he(c, e)
        ok = not (sur <= 0 or mos < 3)
        return {
            "task_id": tid,
            "status": "valid",
            "net_mo": sur,
            "emg_mos": mos,
            "healthy": ok,
        }

    def fn_check_dmp_pln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["mo_inc"], 1, 10**10)
        e = u.int_in(d["ess_exp"], 0, 10**10)
        m = u.int_in(d["min_debt"], 0, 10**10)
        x = u.int_in(d["extra_pay"], 0, 10**10)
        if any(v is None for v in (i, e, m, x)):
            return u.inv(tid, "bad_input")
        spend = x + m + e
        left = i - spend
        return {
            "task_id": tid,
            "status": "valid",
            "total_out": spend,
            "rem_cash": left,
            "feasible": i >= spend,
        }

    CHECK_FNS = {
        "onet-18027-establish-regulatory-priorities-budgets-allocate": fn_check_reg_bud,
        "onet-18918-monitor-budgets-expense-reports-financial": fn_check_fnd_mon,
        "onet-18926-conduct-research-identify-goals-net": fn_check_dnr_res,
        "onet-18934-assess-clients-overall-financial-situations": fn_check_cli_sit,
        "onet-18936-create-debt-management-plans-spending": fn_check_dmp_pln,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_dbt_pay(tid, d, u):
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
        b = u.int_in(d["debt"], 1, 10**11)
        r = u.int_in(d["apr_bps"], 0, 5000)
        p = u.int_in(d["mo_pay"], 1, 10**10)
        if any(x is None for x in (b, r, p)):
            return u.inv(tid, "bad_input")
        ic = rhe(r * b, 120000)
        red = p - ic
        if red < 1:
            return u.inv(tid, "bad_input")
        term = rhe(b, red)
        return {
            "task_id": tid,
            "status": "valid",
            "mo_int": ic,
            "net_prin": red,
            "est_mos": term,
        }

    def fn_check_cli_cnt(tid, d, u):
        def he(n, q):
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
        r = u.int_in(d["retainer"], 0, 10**10)
        h = u.int_in(d["hrs_est"], 0, 10000)
        k = u.int_in(d["hr_rate"], 1, 10**7)
        b = u.int_in(d["disc_bps"], 0, 5000)
        if any(v is None for v in (r, h, k, b)):
            return u.inv(tid, "bad_input")
        sub = k * h + r
        off = he(b * sub, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_fee": sub,
            "disc_cents": off,
            "net_fee": sub - off,
        }

    def fn_check_lif_chg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["old_inc"], 0, 10**10)
        b = u.int_in(d["new_inc"], 0, 10**10)
        c = u.int_in(d["old_exp"], 0, 10**10)
        e = u.int_in(d["new_exp"], 0, 10**10)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        n0 = a - c
        n1 = b - e
        delta = n1 - n0
        return {
            "task_id": tid,
            "status": "valid",
            "old_net": n0,
            "new_net": n1,
            "net_chg": delta,
            "tighter": delta < 0,
        }

    def fn_check_hsg_pln(tid, d, u):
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
        i = u.int_in(d["mo_inc"], 1, 10**10)
        r = u.int_in(d["rent_est"], 1, 10**10)
        f = u.int_in(d["upfront"], 0, 10**10)
        s = u.int_in(d["sav_now"], 0, 10**10)
        if any(v is None for v in (i, r, f, s)):
            return u.inv(tid, "bad_input")
        share = rhe(10000 * r, i)
        short = f - s if f > s else 0
        ok = not (share > 3000 or short > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "rent_bps": share,
            "sav_gap": short,
            "afford": ok,
        }

    def fn_check_trn_mod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["learners"], 1, 10**5)
        p = u.int_in(d["in_pers_c"], 0, 10**8)
        v = u.int_in(d["virt_c"], 0, 10**8)
        t = u.int_in(d["travel_c"], 0, 10**10)
        if any(x is None for x in (n, p, v, t)):
            return u.inv(tid, "bad_input")
        c_ip = t + p * n
        c_vt = v * n
        diff = c_ip - c_vt
        return {
            "task_id": tid,
            "status": "valid",
            "ip_tot": c_ip,
            "vt_tot": c_vt,
            "sav_virt": diff,
            "prefer_virt": diff > 0,
        }

    CHECK_FNS = {
        "onet-18937-estimate-time-debt-repayment-given": fn_check_dbt_pay,
        "onet-18942-prepare-written-documents-establish-contracts": fn_check_cli_cnt,
        "onet-18947-review-changes-financial-family-employment": fn_check_lif_chg,
        "onet-18950-create-action-plans-assist-clients": fn_check_hsg_pln,
        "onet-19559-evaluate-modes-training-delivery-person": fn_check_trn_mod,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Develop core analytical capabilities or model libraries": "onet-15990-develop-core-analytical-capabilities-model",
  "Apply mathematical or statistical techniques to address practical issues in finance": "onet-15997-apply-mathematical-statistical-techniques-address",
  "Review reports of suspected fraud to determine need for further investigation": "onet-16045-review-reports-suspected-fraud-need",
  "Prepare written reports of investigation findings": "onet-16046-prepare-written-reports-investigation-findings",
  "Document all investigative activities": "onet-16053-document-investigative",
  "Create and maintain logs, records, or databases of information about fraudulent activity": "onet-16054-create-maintain-logs-records-databases",
  "Conduct in-depth investigations of suspicious financial activity, such as suspected money-laundering efforts": "onet-16056-conduct-depth-investigations-suspicious-financial",
  "Conduct financial modeling for online marketing programs or Web site revenue forecasting": "onet-16187-conduct-financial-modeling-online-marketing",
  "Collect and analyze Web metrics": "onet-16192-collect-analyze-web-metrics-visits",
  "Perform accounting duties": "onet-17610-perform-accounting-duties-recording-daily",
  "Establish regulatory priorities or budgets and allocate resources and workloads": "onet-18027-establish-regulatory-priorities-budgets-allocate",
  "Monitor budgets, expense reports, or other financial data for fundraising organizations": "onet-18918-monitor-budgets-expense-reports-financial",
  "Conduct research to identify the goals, net worth, charitable donation history": "onet-18926-conduct-research-identify-goals-net",
  "Assess clients' overall financial situations by reviewing income, assets, debts, expenses, credit reports": "onet-18934-assess-clients-overall-financial-situations",
  "Create debt management plans, spending plans, or budgets to assist clients to meet financial goals": "onet-18936-create-debt-management-plans-spending",
  "Estimate time for debt repayment, given amount of debt, interest rates, and available funds": "onet-18937-estimate-time-debt-repayment-given",
  "Prepare written documents to establish contracts with or communicate financial recommendations to clients": "onet-18942-prepare-written-documents-establish-contracts",
  "Review changes to financial, family": "onet-18947-review-changes-financial-family-employment",
  "Create action plans to assist clients in obtaining permanent housing via rent or mortgage programs": "onet-18950-create-action-plans-assist-clients",
  "Evaluate modes of training delivery": "onet-19559-evaluate-modes-training-delivery-person"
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
