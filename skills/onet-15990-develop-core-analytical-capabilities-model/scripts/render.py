#!/usr/bin/env python3
"""Deterministic renderer for onet-15990-develop-core-analytical-capabilities-model."""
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

    def fn_render_mod_lib(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["mods"], 1, 10**5)
        ts = u.int_in(d["tested"], 0, 10**5)
        cb = u.int_in(d["cov_bps"], 0, 10000)
        mc = u.int_in(d["min_cov"], 0, 10000)
        if None in (md, ts, cb, mc) or ts > md:
            return u.inv(tid, "bad_input")
        un = md - ts
        tbps = u.div_he(ts * 10000, md)
        return {
            "task_id": tid,
            "status": "valid",
            "untested": un,
            "test_bps": tbps,
            "pass_gate": un == 0 and cb >= mc,
        }

    def fn_render_fin_stt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mn = u.int_in(d["mean_bps"], -20000, 20000)
        sd = u.int_in(d["std_bps"], 1, 20000)
        ob = u.int_in(d["obs_bps"], -50000, 50000)
        if None in (mn, sd, ob):
            return u.inv(tid, "bad_input")
        df = ob - mn
        zx = u.div_he(df * 100, sd)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_bps": df,
            "z_x100": zx,
            "outlier": abs(zx) >= 200,
        }

    def fn_render_frd_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["amt_cents"], 1, 10**12)
        pf = u.int_in(d["prior_fl"], 0, 100)
        rb = u.int_in(d["risk_bps"], 0, 10000)
        if None in (am, pf, rb):
            return u.inv(tid, "bad_input")
        sc = rb + pf * 1500
        el = u.div_he(am * rb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_score": sc,
            "exp_loss": el,
            "escalate": am >= 1000000 or sc >= 7000,
        }

    def fn_render_inv_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 10**5)
        sb = u.int_in(d["substant"], 0, 10**5)
        rc = u.int_in(d["recov_c"], 0, 10**12)
        lc = u.int_in(d["loss_c"], 1, 10**12)
        if None in (cs, sb, rc, lc) or sb > cs or rc > lc:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sb * 10000, cs)
        rbps = u.div_he(rc * 10000, lc)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_bps": sbps,
            "rec_bps": rbps,
            "net_loss": lc - rc,
        }

    def fn_render_inv_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 10000)
        lg = u.int_in(d["logged"], 0, 10000)
        ev = u.int_in(d["evid_cnt"], 0, 10000)
        sl = u.int_in(d["sealed"], 0, 10000)
        if None in (st, lg, ev, sl) or lg > st or sl > ev:
            return u.inv(tid, "bad_input")
        ml = st - lg
        ms = ev - sl
        return {
            "task_id": tid,
            "status": "valid",
            "miss_log": ml,
            "miss_seal": ms,
            "complete": ml == 0 and ms == 0,
        }

    RENDER_FNS = {
        "onet-15990-develop-core-analytical-capabilities-model": fn_render_mod_lib,
        "onet-15997-apply-mathematical-statistical-techniques-address": fn_render_fin_stt,
        "onet-16045-review-reports-suspected-fraud-need": fn_render_frd_rev,
        "onet-16046-prepare-written-reports-investigation-findings": fn_render_inv_rpt,
        "onet-16053-document-investigative": fn_render_inv_doc,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_frd_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["records"], 1, 10**7)
        vf = u.int_in(d["verified"], 0, 10**7)
        dp = u.int_in(d["dups"], 0, 10**7)
        if None in (rc, vf, dp) or vf > rc or dp > rc:
            return u.inv(tid, "bad_input")
        un = rc - vf
        vb = u.div_he(vf * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": un,
            "ver_bps": vb,
            "clean": un == 0 and dp == 0,
        }

    def fn_render_aml_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tx = u.int_in(d["txns"], 1, 10**6)
        sc = u.int_in(d["struct_c"], 0, 10**6)
        ta = u.int_in(d["tot_amt"], 1, 10**12)
        th = u.int_in(d["thresh"], 1, 10**12)
        if None in (tx, sc, ta, th) or sc > tx:
            return u.inv(tid, "bad_input")
        avg = u.div_he(ta, tx)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_txn": avg,
            "struct_cnt": sc,
            "sar_req": ta >= th or sc >= 3,
        }

    def fn_render_mkt_mod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["ad_spend"], 1, 10**11)
        cl = u.int_in(d["clicks"], 1, 10**8)
        cv = u.int_in(d["conv_cnt"], 1, 10**7)
        rc = u.int_in(d["rev_conv"], 1, 10**8)
        if None in (sp, cl, cv, rc) or cv > cl:
            return u.inv(tid, "bad_input")
        rev = cv * rc
        roas = u.div_he(rev * 100, sp)
        cac = u.div_he(sp, cv)
        return {
            "task_id": tid,
            "status": "valid",
            "total_rev": rev,
            "roas_x100": roas,
            "cac_cents": cac,
        }

    def fn_render_web_met(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["visits"], 1, 10**8)
        bn = u.int_in(d["bounces"], 0, 10**8)
        sg = u.int_in(d["signups"], 0, 10**8)
        if None in (vs, bn, sg) or bn > vs or sg > vs:
            return u.inv(tid, "bad_input")
        eng = vs - bn
        bb = u.div_he(bn * 10000, vs)
        cb = u.div_he(sg * 10000, vs)
        return {
            "task_id": tid,
            "status": "valid",
            "engaged": eng,
            "bnc_bps": bb,
            "conv_bps": cb,
        }

    def fn_render_day_acc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        db = u.int_in(d["debits"], 0, 10**12)
        cr = u.int_in(d["credits"], 0, 10**12)
        en = u.int_in(d["entries"], 1, 10**6)
        if None in (db, cr, en):
            return u.inv(tid, "bad_input")
        imb = db - cr
        avg = u.div_he(db, en)
        return {
            "task_id": tid,
            "status": "valid",
            "imbal": imb,
            "avg_entry": avg,
            "balanced": imb == 0,
        }

    RENDER_FNS = {
        "onet-16054-create-maintain-logs-records-databases": fn_render_frd_log,
        "onet-16056-conduct-depth-investigations-suspicious-financial": fn_render_aml_inv,
        "onet-16187-conduct-financial-modeling-online-marketing": fn_render_mkt_mod,
        "onet-16192-collect-analyze-web-metrics-visits": fn_render_web_met,
        "onet-17610-perform-accounting-duties-recording-daily": fn_render_day_acc,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_reg_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tot_bud"], 1, 10**12)
        hw = u.int_in(d["hi_wt"], 1, 1000)
        mw = u.int_in(d["med_wt"], 0, 1000)
        lw = u.int_in(d["lo_wt"], 0, 1000)
        if None in (tb, hw, mw, lw):
            return u.inv(tid, "bad_input")
        tw = hw + mw + lw
        ha = u.div_he(tb * hw, tw)
        ma = u.div_he(tb * mw, tw)
        la = tb - ha - ma
        return {
            "task_id": tid,
            "status": "valid",
            "hi_alloc": ha,
            "med_alloc": ma,
            "lo_alloc": la,
        }

    def fn_render_fnd_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["raised"], 0, 10**12)
        pe = u.int_in(d["prog_exp"], 1, 10**12)
        ae = u.int_in(d["admin_exp"], 0, 10**12)
        if None in (rs, pe, ae):
            return u.inv(tid, "bad_input")
        te = pe + ae
        pb = u.div_he(pe * 10000, te)
        return {
            "task_id": tid,
            "status": "valid",
            "prog_bps": pb,
            "surplus": rs - te,
            "efficient": pb >= 7500,
        }

    def fn_render_dnr_res(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nw = u.int_in(d["net_worth"], 1, 10**13)
        pg = u.int_in(d["prior_giv"], 0, 10**12)
        cb = u.int_in(d["cap_bps"], 1, 2000)
        if None in (nw, pg, cb):
            return u.inv(tid, "bad_input")
        ec = u.div_he(nw * cb, 10000)
        up = max(0, ec - pg)
        return {
            "task_id": tid,
            "status": "valid",
            "est_cap": ec,
            "upside": up,
            "major_dnr": ec >= 1000000,
        }

    def fn_render_cli_sit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mi = u.int_in(d["mo_inc"], 1, 10**10)
        me = u.int_in(d["mo_exp"], 1, 10**10)
        md = u.int_in(d["mo_debt"], 0, 10**10)
        lc = u.int_in(d["liq_cash"], 0, 10**12)
        if None in (mi, me, md, lc):
            return u.inv(tid, "bad_input")
        nm = mi - me - md
        em = u.div_he(lc, me)
        return {
            "task_id": tid,
            "status": "valid",
            "net_mo": nm,
            "emg_mos": em,
            "healthy": nm > 0 and em >= 3,
        }

    def fn_render_dmp_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mi = u.int_in(d["mo_inc"], 1, 10**10)
        ee = u.int_in(d["ess_exp"], 0, 10**10)
        md = u.int_in(d["min_debt"], 0, 10**10)
        ep = u.int_in(d["extra_pay"], 0, 10**10)
        if None in (mi, ee, md, ep):
            return u.inv(tid, "bad_input")
        out = ee + md + ep
        rem = mi - out
        return {
            "task_id": tid,
            "status": "valid",
            "total_out": out,
            "rem_cash": rem,
            "feasible": rem >= 0,
        }

    RENDER_FNS = {
        "onet-18027-establish-regulatory-priorities-budgets-allocate": fn_render_reg_bud,
        "onet-18918-monitor-budgets-expense-reports-financial": fn_render_fnd_mon,
        "onet-18926-conduct-research-identify-goals-net": fn_render_dnr_res,
        "onet-18934-assess-clients-overall-financial-situations": fn_render_cli_sit,
        "onet-18936-create-debt-management-plans-spending": fn_render_dmp_pln,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_dbt_pay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        db = u.int_in(d["debt"], 1, 10**11)
        ab = u.int_in(d["apr_bps"], 0, 5000)
        mp = u.int_in(d["mo_pay"], 1, 10**10)
        if None in (db, ab, mp):
            return u.inv(tid, "bad_input")
        mi = u.div_he(db * ab, 120000)
        np = mp - mi
        if np <= 0:
            return u.inv(tid, "bad_input")
        mos = u.div_he(db, np)
        return {
            "task_id": tid,
            "status": "valid",
            "mo_int": mi,
            "net_prin": np,
            "est_mos": mos,
        }

    def fn_render_cli_cnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["retainer"], 0, 10**10)
        he = u.int_in(d["hrs_est"], 0, 10000)
        hr = u.int_in(d["hr_rate"], 1, 10**7)
        db = u.int_in(d["disc_bps"], 0, 5000)
        if None in (rt, he, hr, db):
            return u.inv(tid, "bad_input")
        gr = rt + he * hr
        ds = u.div_he(gr * db, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_fee": gr,
            "disc_cents": ds,
            "net_fee": gr - ds,
        }

    def fn_render_lif_chg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oi = u.int_in(d["old_inc"], 0, 10**10)
        ni = u.int_in(d["new_inc"], 0, 10**10)
        oe = u.int_in(d["old_exp"], 0, 10**10)
        ne = u.int_in(d["new_exp"], 0, 10**10)
        if None in (oi, ni, oe, ne):
            return u.inv(tid, "bad_input")
        on = oi - oe
        nn = ni - ne
        return {
            "task_id": tid,
            "status": "valid",
            "old_net": on,
            "new_net": nn,
            "net_chg": nn - on,
            "tighter": nn < on,
        }

    def fn_render_hsg_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mi = u.int_in(d["mo_inc"], 1, 10**10)
        re_ = u.int_in(d["rent_est"], 1, 10**10)
        up = u.int_in(d["upfront"], 0, 10**10)
        sn = u.int_in(d["sav_now"], 0, 10**10)
        if None in (mi, re_, up, sn):
            return u.inv(tid, "bad_input")
        rb = u.div_he(re_ * 10000, mi)
        gap = max(0, up - sn)
        return {
            "task_id": tid,
            "status": "valid",
            "rent_bps": rb,
            "sav_gap": gap,
            "afford": rb <= 3000 and gap == 0,
        }

    def fn_render_trn_mod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["learners"], 1, 10**5)
        ip = u.int_in(d["in_pers_c"], 0, 10**8)
        vt = u.int_in(d["virt_c"], 0, 10**8)
        tr = u.int_in(d["travel_c"], 0, 10**10)
        if None in (ln, ip, vt, tr):
            return u.inv(tid, "bad_input")
        it = ln * ip + tr
        vv = ln * vt
        return {
            "task_id": tid,
            "status": "valid",
            "ip_tot": it,
            "vt_tot": vv,
            "sav_virt": it - vv,
            "prefer_virt": vv < it,
        }

    RENDER_FNS = {
        "onet-18937-estimate-time-debt-repayment-given": fn_render_dbt_pay,
        "onet-18942-prepare-written-documents-establish-contracts": fn_render_cli_cnt,
        "onet-18947-review-changes-financial-family-employment": fn_render_lif_chg,
        "onet-18950-create-action-plans-assist-clients": fn_render_hsg_pln,
        "onet-19559-evaluate-modes-training-delivery-person": fn_render_trn_mod,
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
