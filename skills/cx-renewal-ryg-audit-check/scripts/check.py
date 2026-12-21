#!/usr/bin/env python3
"""Clean-room independent verifier for cx-renewal-ryg-audit-check."""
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
  "cx-renewal-ryg-audit-check": "cx-renewal-ryg-audit-check",
  "cx-rep-pipeline-coverage-calc": "cx-rep-pipeline-coverage-calc",
  "cx-rep-ramp-quota-prorate": "cx-rep-ramp-quota-prorate",
  "cx-reseller-tier-net-remit": "cx-reseller-tier-net-remit",
  "cx-rfp-answer-freshness-audit": "cx-rfp-answer-freshness-audit",
  "cx-speed-to-lead-sla-audit": "cx-speed-to-lead-sla-audit",
  "cx-spiff-eligibility-payout": "cx-spiff-eligibility-payout",
  "cx-stage-skip-exit-criteria": "cx-stage-skip-exit-criteria",
  "cx-vendor-reg-packet-audit": "cx-vendor-reg-packet-audit",
  "discovery-call-meddic": "discovery-call-meddic",
  "onet-11241-maintain-customer-records-automated": "onet-11241-maintain-customer-records-automated",
  "onet-11252-complete-expense-reports-sales-reports": "onet-11252-complete-expense-reports-sales-reports",
  "onet-11261-compute-customer-installation-production-costs": "onet-11261-compute-customer-installation-production-costs",
  "onet-17654-generate-solar-energy-customer-leads": "onet-17654-generate-solar-energy-customer-leads",
  "onet-17657-assess-sites-suitability-solar-equipment": "onet-17657-assess-sites-suitability-solar-equipment",
  "onet-17660-develop-marketing-strategic-plans-sales": "onet-17660-develop-marketing-strategic-plans-sales",
  "onet-17662-prepare-review-detailed-design-drawings": "onet-17662-prepare-review-detailed-design-drawings",
  "onet-20267-prepare-sales-contracts-order-forms": "onet-20267-prepare-sales-contracts-order-forms",
  "onet-20608-prepare-submit-sales-contracts-orders": "onet-20608-prepare-submit-sales-contracts-orders",
  "onet-20612-identify-prospective-customers-business-directori": "onet-20612-identify-prospective-customers-business-directori"
}
REQ_FIELDS = {
  "cx-renewal-ryg-audit-check": [
    "usg_bps",
    "sev1_cnt",
    "tag_grn",
    "day_rnw"
  ],
  "cx-rep-pipeline-coverage-calc": [
    "rem_cts",
    "pip_cts",
    "req_x10",
    "stg_ok"
  ],
  "cx-rep-ramp-quota-prorate": [
    "full_cts",
    "ramp_mo",
    "pct_bps",
    "rpt_cts"
  ],
  "cx-reseller-tier-net-remit": [
    "msrp_cts",
    "tier_bps",
    "fee_cts",
    "rem_rpt"
  ],
  "cx-rfp-answer-freshness-audit": [
    "ans_tot",
    "frh_cnt",
    "max_day",
    "ver_cnt"
  ],
  "cx-speed-to-lead-sla-audit": [
    "mql_tot",
    "met_cnt",
    "p95_min",
    "sla_min"
  ],
  "cx-spiff-eligibility-payout": [
    "deal_cts",
    "min_cts",
    "bon_cts",
    "clw_ok"
  ],
  "cx-stage-skip-exit-criteria": [
    "opp_tot",
    "skp_cnt",
    "gate_ok",
    "gate_tot"
  ],
  "cx-vendor-reg-packet-audit": [
    "w9_ok",
    "soc2_ok",
    "coi_ok",
    "ach_ok"
  ],
  "discovery-call-meddic": [
    "elem_tot",
    "elem_ok",
    "qte_cnt",
    "ban_ok"
  ],
  "onet-11241-maintain-customer-records-automated": [
    "acc_tot",
    "syn_ok",
    "dup_cnt",
    "bnc_cnt"
  ],
  "onet-11252-complete-expense-reports-sales-reports": [
    "sls_cts",
    "exp_cts",
    "cap_bps",
    "rcp_ok"
  ],
  "onet-11261-compute-customer-installation-production-costs": [
    "cap_cts",
    "yr_sav",
    "mnt_cts",
    "max_yr"
  ],
  "onet-17654-generate-solar-energy-customer-leads": [
    "out_cnt",
    "qul_cnt",
    "apt_cnt",
    "tgt_cnt"
  ],
  "onet-17657-assess-sites-suitability-solar-equipment": [
    "sun_hrs",
    "shd_bps",
    "rf_yrs",
    "azm_ok"
  ],
  "onet-17660-develop-marketing-strategic-plans-sales": [
    "bgt_cts",
    "exp_cts",
    "tgt_cts",
    "pip_cts"
  ],
  "onet-17662-prepare-review-detailed-design-drawings": [
    "pan_cnt",
    "wat_ea",
    "inv_wat",
    "stmp_ok"
  ],
  "onet-20267-prepare-sales-contracts-order-forms": [
    "qty_cnt",
    "prc_cts",
    "dsc_cts",
    "tot_rpt"
  ],
  "onet-20608-prepare-submit-sales-contracts-orders": [
    "cnt_tot",
    "sig_ok",
    "cr_ok",
    "sub_ok"
  ],
  "onet-20612-identify-prospective-customers-business-directori": [
    "dir_cnt",
    "fit_cnt",
    "dup_cnt",
    "vld_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-renewal-ryg-audit-check": [
    "day_rnw",
    "sev1_cnt",
    "tag_grn",
    "usg_bps"
  ],
  "cx-rep-pipeline-coverage-calc": [
    "pip_cts",
    "rem_cts",
    "req_x10",
    "stg_ok"
  ],
  "cx-rep-ramp-quota-prorate": [
    "full_cts",
    "pct_bps",
    "ramp_mo",
    "rpt_cts"
  ],
  "cx-reseller-tier-net-remit": [
    "fee_cts",
    "msrp_cts",
    "rem_rpt",
    "tier_bps"
  ],
  "cx-rfp-answer-freshness-audit": [
    "ans_tot",
    "frh_cnt",
    "max_day",
    "ver_cnt"
  ],
  "cx-speed-to-lead-sla-audit": [
    "met_cnt",
    "mql_tot",
    "p95_min",
    "sla_min"
  ],
  "cx-spiff-eligibility-payout": [
    "bon_cts",
    "clw_ok",
    "deal_cts",
    "min_cts"
  ],
  "cx-stage-skip-exit-criteria": [
    "gate_ok",
    "gate_tot",
    "opp_tot",
    "skp_cnt"
  ],
  "cx-vendor-reg-packet-audit": [
    "ach_ok",
    "coi_ok",
    "soc2_ok",
    "w9_ok"
  ],
  "discovery-call-meddic": [
    "ban_ok",
    "elem_ok",
    "elem_tot",
    "qte_cnt"
  ],
  "onet-11241-maintain-customer-records-automated": [
    "acc_tot",
    "bnc_cnt",
    "dup_cnt",
    "syn_ok"
  ],
  "onet-11252-complete-expense-reports-sales-reports": [
    "cap_bps",
    "exp_cts",
    "rcp_ok",
    "sls_cts"
  ],
  "onet-11261-compute-customer-installation-production-costs": [
    "cap_cts",
    "max_yr",
    "mnt_cts",
    "yr_sav"
  ],
  "onet-17654-generate-solar-energy-customer-leads": [
    "apt_cnt",
    "out_cnt",
    "qul_cnt",
    "tgt_cnt"
  ],
  "onet-17657-assess-sites-suitability-solar-equipment": [
    "azm_ok",
    "rf_yrs",
    "shd_bps",
    "sun_hrs"
  ],
  "onet-17660-develop-marketing-strategic-plans-sales": [
    "bgt_cts",
    "exp_cts",
    "pip_cts",
    "tgt_cts"
  ],
  "onet-17662-prepare-review-detailed-design-drawings": [
    "inv_wat",
    "pan_cnt",
    "stmp_ok",
    "wat_ea"
  ],
  "onet-20267-prepare-sales-contracts-order-forms": [
    "dsc_cts",
    "prc_cts",
    "qty_cnt",
    "tot_rpt"
  ],
  "onet-20608-prepare-submit-sales-contracts-orders": [
    "cnt_tot",
    "cr_ok",
    "sig_ok",
    "sub_ok"
  ],
  "onet-20612-identify-prospective-customers-business-directori": [
    "dir_cnt",
    "dup_cnt",
    "fit_cnt",
    "vld_cnt"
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

    def fn_check_ryg_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["usg_bps"], 0, 10000)
        s = u.int_in(d["sev1_cnt"], 0, 100)
        g = u.int_in(d["tag_grn"], 0, 1)
        r = u.int_in(d["day_rnw"], 1, 365)
        if any(x is None for x in (b, s, g, r)):
            return u.inv(tid, "bad_input")
        bad = (s > 0) or not (b >= 6000)
        flag = (g > 0) and bad
        return {
            "task_id": tid,
            "status": "valid",
            "at_risk": bad,
            "ovr_req": flag,
            "ryg_ok": not flag,
        }

    def fn_check_pip_cov(tid, d, u):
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
        r = u.int_in(d["rem_cts"], 100, 10**9)
        p = u.int_in(d["pip_cts"], 0, 10**10)
        m = u.int_in(d["req_x10"], 10, 100)
        s = u.int_in(d["stg_ok"], 0, 1)
        if any(x is None for x in (r, p, m, s)):
            return u.inv(tid, "bad_input")
        rat = rhe(p * 10, r)
        tgt = rhe(r * m, 10)
        short = tgt - p if tgt > p else 0
        return {
            "task_id": tid,
            "status": "valid",
            "cov_x10": rat,
            "pip_gap": short,
            "cov_ok": not (rat < m) and (s > 0),
        }

    def fn_check_rmp_qta(tid, d, u):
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
        f = u.int_in(d["full_cts"], 100, 10**9)
        m = u.int_in(d["ramp_mo"], 1, 12)
        p = u.int_in(d["pct_bps"], 0, 10000)
        r = u.int_in(d["rpt_cts"], 0, 10**9)
        if any(x is None for x in (f, m, p, r)):
            return u.inv(tid, "bad_input")
        calc = rhe(f * p, 10000)
        gap = r - calc
        return {
            "task_id": tid,
            "status": "valid",
            "pror_cts": calc,
            "diff_cts": gap,
            "tie_ok": abs(gap) < 1,
        }

    def fn_check_rsl_rem(tid, d, u):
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
        m = u.int_in(d["msrp_cts"], 100, 10**9)
        b = u.int_in(d["tier_bps"], 0, 5000)
        f = u.int_in(d["fee_cts"], 0, 10**7)
        r = u.int_in(d["rem_rpt"], 0, 10**9)
        if any(x is None for x in (m, b, f, r)):
            return u.inv(tid, "bad_input")
        off = rhe(m * b, 10000)
        raw = m - (off + f)
        rem = raw if raw > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cts": off,
            "net_cts": rem,
            "tie_ok": (rem - r) == 0,
        }

    def fn_check_rfp_frh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ans_tot"], 1, 5000)
        f = u.int_in(d["frh_cnt"], 0, 5000)
        m = u.int_in(d["max_day"], 0, 2000)
        v = u.int_in(d["ver_cnt"], 0, 5000)
        if any(x is None for x in (t, f, m, v)) or f > t or v > t:
            return u.inv(tid, "bad_input")
        old = t - f
        gap = t - v
        return {
            "task_id": tid,
            "status": "valid",
            "stl_cnt": old,
            "unv_cnt": gap,
            "rfp_ok": (old + gap) == 0 and not (m > 180),
        }

    CHECK_FNS = {
        "cx-renewal-ryg-audit-check": fn_check_ryg_aud,
        "cx-rep-pipeline-coverage-calc": fn_check_pip_cov,
        "cx-rep-ramp-quota-prorate": fn_check_rmp_qta,
        "cx-reseller-tier-net-remit": fn_check_rsl_rem,
        "cx-rfp-answer-freshness-audit": fn_check_rfp_frh,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_stl_sla(tid, d, u):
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
        t = u.int_in(d["mql_tot"], 1, 50000)
        m = u.int_in(d["met_cnt"], 0, 50000)
        p = u.int_in(d["p95_min"], 0, 10000)
        s = u.int_in(d["sla_min"], 1, 1440)
        if any(x is None for x in (t, m, p, s)) or m > t:
            return u.inv(tid, "bad_input")
        late = t - m
        pct = rhe(m * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "brch_cnt": late,
            "sla_bps": pct,
            "sla_ok": (pct > 8999) and not (p > s),
        }

    def fn_check_spf_pay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["deal_cts"], 1, 10**9)
        m = u.int_in(d["min_cts"], 1, 10**9)
        b = u.int_in(d["bon_cts"], 1, 10**7)
        c = u.int_in(d["clw_ok"], 0, 1)
        if any(x is None for x in (v, m, b, c)):
            return u.inv(tid, "bad_input")
        ok = not (v < m) and (c > 0)
        amt = b * (1 if ok else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "pay_cts": amt,
            "elig_ok": ok,
        }

    def fn_check_stg_skp(tid, d, u):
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
        o = u.int_in(d["opp_tot"], 1, 10000)
        s = u.int_in(d["skp_cnt"], 0, 10000)
        g = u.int_in(d["gate_ok"], 0, 50000)
        t = u.int_in(d["gate_tot"], 1, 50000)
        if any(x is None for x in (o, s, g, t)) or s > o or g > t:
            return u.inv(tid, "bad_input")
        un = t - g
        rate = rhe(g * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "gate_gap": un,
            "gate_bps": rate,
            "hyg_ok": (s + un) == 0,
        }

    def fn_check_vnd_reg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["w9_ok"], 0, 1)
        b = u.int_in(d["soc2_ok"], 0, 1)
        c = u.int_in(d["coi_ok"], 0, 1)
        e = u.int_in(d["ach_ok"], 0, 1)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        tot = sum((a, b, c, e))
        rem = 4 - tot
        return {
            "task_id": tid,
            "status": "valid",
            "doc_cnt": tot,
            "gap_cnt": rem,
            "pkt_ok": not (rem >= 1),
        }

    def fn_check_med_dic(tid, d, u):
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
        t = u.int_in(d["elem_tot"], 1, 10)
        o = u.int_in(d["elem_ok"], 0, 10)
        q = u.int_in(d["qte_cnt"], 0, 50)
        b = u.int_in(d["ban_ok"], 0, 1)
        if any(x is None for x in (t, o, q, b)) or o > t:
            return u.inv(tid, "bad_input")
        un = t - o
        pct = rhe(o * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "elem_gap": un,
            "cov_bps": pct,
            "qual_ok": not (un >= 1) and not (q < o) and (b > 0),
        }

    CHECK_FNS = {
        "cx-speed-to-lead-sla-audit": fn_check_stl_sla,
        "cx-spiff-eligibility-payout": fn_check_spf_pay,
        "cx-stage-skip-exit-criteria": fn_check_stg_skp,
        "cx-vendor-reg-packet-audit": fn_check_vnd_reg,
        "discovery-call-meddic": fn_check_med_dic,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_cst_rec(tid, d, u):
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
        a = u.int_in(d["acc_tot"], 1, 100000)
        s = u.int_in(d["syn_ok"], 0, 100000)
        p = u.int_in(d["dup_cnt"], 0, 100000)
        b = u.int_in(d["bnc_cnt"], 0, 100000)
        if any(x is None for x in (a, s, p, b)) or s > a:
            return u.inv(tid, "bad_input")
        gap = a - s
        rate = rhe(s * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "unsyn": gap,
            "syn_bps": rate,
            "crm_ok": (gap + p + b) == 0,
        }

    def fn_check_sls_exp(tid, d, u):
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
        s = u.int_in(d["sls_cts"], 100, 10**9)
        e = u.int_in(d["exp_cts"], 0, 10**8)
        c = u.int_in(d["cap_bps"], 100, 5000)
        r = u.int_in(d["rcp_ok"], 0, 1)
        if any(x is None for x in (s, e, c, r)):
            return u.inv(tid, "bad_input")
        pct = rhe(e * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_bps": pct,
            "net_cts": s - e,
            "pol_ok": not (pct > c) and (r > 0),
        }

    def fn_check_ins_sav(tid, d, u):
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
        c = u.int_in(d["cap_cts"], 100, 10**9)
        y = u.int_in(d["yr_sav"], 100, 10**8)
        m = u.int_in(d["mnt_cts"], 0, 10**8)
        k = u.int_in(d["max_yr"], 1, 30)
        if any(x is None for x in (c, y, m, k)) or m >= y:
            return u.inv(tid, "bad_input")
        ann = y - m
        mos = rhe(c * 12, ann)
        return {
            "task_id": tid,
            "status": "valid",
            "net_yr": ann,
            "pb_mo": mos,
            "roi_ok": not (mos > 12 * k),
        }

    def fn_check_sol_led(tid, d, u):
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
        o = u.int_in(d["out_cnt"], 1, 50000)
        q = u.int_in(d["qul_cnt"], 0, 50000)
        a = u.int_in(d["apt_cnt"], 0, 50000)
        t = u.int_in(d["tgt_cnt"], 1, 50000)
        if any(x is None for x in (o, q, a, t)) or q > o or a > q:
            return u.inv(tid, "bad_input")
        rate = rhe(q * 10000, o)
        short = t - a if t > a else 0
        return {
            "task_id": tid,
            "status": "valid",
            "qul_bps": rate,
            "tgt_gap": short,
            "goal_ok": not (short >= 1),
        }

    def fn_check_sol_sit(tid, d, u):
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
        h = u.int_in(d["sun_hrs"], 100, 4000)
        b = u.int_in(d["shd_bps"], 0, 10000)
        y = u.int_in(d["rf_yrs"], 0, 60)
        a = u.int_in(d["azm_ok"], 0, 1)
        if any(x is None for x in (h, b, y, a)):
            return u.inv(tid, "bad_input")
        net = rhe(h * (10000 - b), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_hrs": net,
            "sit_ok": (net > 1399) and not (y > 15) and (a > 0),
        }

    CHECK_FNS = {
        "onet-11241-maintain-customer-records-automated": fn_check_cst_rec,
        "onet-11252-complete-expense-reports-sales-reports": fn_check_sls_exp,
        "onet-11261-compute-customer-installation-production-costs": fn_check_ins_sav,
        "onet-17654-generate-solar-energy-customer-leads": fn_check_sol_led,
        "onet-17657-assess-sites-suitability-solar-equipment": fn_check_sol_sit,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_ter_pln(tid, d, u):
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
        b = u.int_in(d["bgt_cts"], 100, 10**9)
        e = u.int_in(d["exp_cts"], 0, 10**9)
        t = u.int_in(d["tgt_cts"], 100, 10**9)
        p = u.int_in(d["pip_cts"], 0, 10**10)
        if any(x is None for x in (b, e, t, p)):
            return u.inv(tid, "bad_input")
        left = b - e
        rat = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "bgt_rem": left,
            "cov_bps": rat,
            "pln_ok": not (left < 0) and (rat > 29999),
        }

    def fn_check_sol_drw(tid, d, u):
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
        p = u.int_in(d["pan_cnt"], 1, 2000)
        w = u.int_in(d["wat_ea"], 100, 1000)
        i = u.int_in(d["inv_wat"], 500, 2000000)
        s = u.int_in(d["stmp_ok"], 0, 1)
        if any(x is None for x in (p, w, i, s)):
            return u.inv(tid, "bad_input")
        tot = p * w
        r = rhe(tot * 100, i)
        return {
            "task_id": tid,
            "status": "valid",
            "dc_wat": tot,
            "dc_ac100": r,
            "drw_ok": not (r < 100 or r > 135) and (s > 0),
        }

    def fn_check_ord_frm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["qty_cnt"], 1, 100000)
        p = u.int_in(d["prc_cts"], 1, 10**6)
        e = u.int_in(d["dsc_cts"], 0, 10**9)
        r = u.int_in(d["tot_rpt"], 0, 10**11)
        if any(x is None for x in (q, p, e, r)):
            return u.inv(tid, "bad_input")
        sub = q * p
        if e > sub:
            return u.inv(tid, "bad_input")
        fin = sub - e
        return {
            "task_id": tid,
            "status": "valid",
            "grs_cts": sub,
            "net_cts": fin,
            "tie_ok": (fin - r) == 0,
        }

    def fn_check_sub_cnt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["cnt_tot"], 1, 5000)
        s = u.int_in(d["sig_ok"], 0, 5000)
        c = u.int_in(d["cr_ok"], 0, 5000)
        b = u.int_in(d["sub_ok"], 0, 5000)
        if any(x is None for x in (t, s, c, b)) or s > t or c > t or b > t:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (s + c + b)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "sub_pass": not (tot >= 1),
        }

    def fn_check_dir_prs(tid, d, u):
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
        r = u.int_in(d["dir_cnt"], 1, 50000)
        f = u.int_in(d["fit_cnt"], 0, 50000)
        p = u.int_in(d["dup_cnt"], 0, 50000)
        v = u.int_in(d["vld_cnt"], 0, 50000)
        if any(x is None for x in (r, f, p, v)) or f > r or p > f or v > (f - p):
            return u.inv(tid, "bad_input")
        net = f - p
        pct = rhe(v * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_fit": net,
            "vld_bps": pct,
            "lst_ok": (v > 0) and not (net - v >= 1),
        }

    CHECK_FNS = {
        "onet-17660-develop-marketing-strategic-plans-sales": fn_check_ter_pln,
        "onet-17662-prepare-review-detailed-design-drawings": fn_check_sol_drw,
        "onet-20267-prepare-sales-contracts-order-forms": fn_check_ord_frm,
        "onet-20608-prepare-submit-sales-contracts-orders": fn_check_sub_cnt,
        "onet-20612-identify-prospective-customers-business-directori": fn_check_dir_prs,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Renewal forecast RYG health tags vs telemetry & open-Sev1 rules to override QA": "cx-renewal-ryg-audit-check",
  "Rep remaining quarterly quota + open stage-qualified pipeline to 3x/4x coverage": "cx-rep-pipeline-coverage-calc",
  "New-hire AE start dates + 4-month ramp curve to monthly prorated quota table": "cx-rep-ramp-quota-prorate",
  "Channel reseller CPQ quote + partner tier % to MSRP discount & net-remit tie": "cx-reseller-tier-net-remit",
  "Sales RFP/security-questionnaire answer bank JSON to >180d unverified QA": "cx-rfp-answer-freshness-audit",
  "MQL timestamps vs first SDR call/email activity log to speed-to-lead SLA QA": "cx-speed-to-lead-sla-audit",
  "Quarterly closed-won deals + SPIFF campaign rules to verified SPIFF bonus list": "cx-spiff-eligibility-payout",
  "CRM opportunity stage-history log to skipped stages & missing exit-gate QA": "cx-stage-skip-exit-criteria",
  "Enterprise buyer vendor-onboarding checklist JSON to W9/SOC2/COI/ACH check": "cx-vendor-reg-packet-audit",
  "Sales call transcript to quote-grounded MEDDIC/BANT qualification card": "discovery-call-meddic",
  "Maintain customer records, using automated systems": "onet-11241-maintain-customer-records-automated",
  "Complete expense reports, sales reports, or other paperwork": "onet-11252-complete-expense-reports-sales-reports",
  "Compute customer's installation or production costs and estimate savings from new services, products, or equipment": "onet-11261-compute-customer-installation-production-costs",
  "Generate solar energy customer leads to develop new accounts": "onet-17654-generate-solar-energy-customer-leads",
  "Assess sites to determine suitability for solar equipment": "onet-17657-assess-sites-suitability-solar-equipment",
  "Develop marketing or strategic plans for sales territories": "onet-17660-develop-marketing-strategic-plans-sales",
  "Prepare or review detailed design drawings, specifications, or lists related to solar installations": "onet-17662-prepare-review-detailed-design-drawings",
  "Prepare sales contracts and order forms": "onet-20267-prepare-sales-contracts-order-forms",
  "Prepare and submit sales contracts for orders": "onet-20608-prepare-submit-sales-contracts-orders",
  "Identify prospective customers": "onet-20612-identify-prospective-customers-business-directori"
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
