#!/usr/bin/env python3
"""Deterministic renderer for cx-renewal-ryg-audit-check."""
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

    def fn_render_ryg_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ub = u.int_in(d["usg_bps"], 0, 10000)
        s1 = u.int_in(d["sev1_cnt"], 0, 100)
        tg = u.int_in(d["tag_grn"], 0, 1)
        dr = u.int_in(d["day_rnw"], 1, 365)
        if None in (ub, s1, tg, dr):
            return u.inv(tid, "bad_input")
        risk = s1 >= 1 or ub < 6000
        ovr = tg == 1 and risk
        return {
            "task_id": tid,
            "status": "valid",
            "at_risk": risk,
            "ovr_req": ovr,
            "ryg_ok": not ovr,
        }

    def fn_render_pip_cov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rem_cts"], 100, 10**9)
        pc = u.int_in(d["pip_cts"], 0, 10**10)
        rx = u.int_in(d["req_x10"], 10, 100)
        so = u.int_in(d["stg_ok"], 0, 1)
        if None in (rc, pc, rx, so):
            return u.inv(tid, "bad_input")
        cov = u.div_he(pc * 10, rc)
        need_p = u.div_he(rc * rx, 10)
        gap = max(0, need_p - pc)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_x10": cov,
            "pip_gap": gap,
            "cov_ok": cov >= rx and so == 1,
        }

    def fn_render_rmp_qta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["full_cts"], 100, 10**9)
        rm = u.int_in(d["ramp_mo"], 1, 12)
        pb = u.int_in(d["pct_bps"], 0, 10000)
        rc = u.int_in(d["rpt_cts"], 0, 10**9)
        if None in (fc, rm, pb, rc):
            return u.inv(tid, "bad_input")
        pror = u.div_he(fc * pb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "pror_cts": pror,
            "diff_cts": rc - pror,
            "tie_ok": rc == pror,
        }

    def fn_render_rsl_rem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["msrp_cts"], 100, 10**9)
        tb = u.int_in(d["tier_bps"], 0, 5000)
        fc = u.int_in(d["fee_cts"], 0, 10**7)
        rr = u.int_in(d["rem_rpt"], 0, 10**9)
        if None in (mc, tb, fc, rr):
            return u.inv(tid, "bad_input")
        disc = u.div_he(mc * tb, 10000)
        net = max(0, mc - disc - fc)
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cts": disc,
            "net_cts": net,
            "tie_ok": net == rr,
        }

    def fn_render_rfp_frh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["ans_tot"], 1, 5000)
        fc = u.int_in(d["frh_cnt"], 0, 5000)
        md = u.int_in(d["max_day"], 0, 2000)
        vc = u.int_in(d["ver_cnt"], 0, 5000)
        if None in (at, fc, md, vc) or fc > at or vc > at:
            return u.inv(tid, "bad_input")
        stl = at - fc
        unv = at - vc
        return {
            "task_id": tid,
            "status": "valid",
            "stl_cnt": stl,
            "unv_cnt": unv,
            "rfp_ok": stl == 0 and unv == 0 and md <= 180,
        }

    RENDER_FNS = {
        "cx-renewal-ryg-audit-check": fn_render_ryg_aud,
        "cx-rep-pipeline-coverage-calc": fn_render_pip_cov,
        "cx-rep-ramp-quota-prorate": fn_render_rmp_qta,
        "cx-reseller-tier-net-remit": fn_render_rsl_rem,
        "cx-rfp-answer-freshness-audit": fn_render_rfp_frh,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_stl_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["mql_tot"], 1, 50000)
        mc = u.int_in(d["met_cnt"], 0, 50000)
        pm = u.int_in(d["p95_min"], 0, 10000)
        sm = u.int_in(d["sla_min"], 1, 1440)
        if None in (mt, mc, pm, sm) or mc > mt:
            return u.inv(tid, "bad_input")
        br = mt - mc
        bps = u.div_he(mc * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "brch_cnt": br,
            "sla_bps": bps,
            "sla_ok": bps >= 9000 and pm <= sm,
        }

    def fn_render_spf_pay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["deal_cts"], 1, 10**9)
        mc = u.int_in(d["min_cts"], 1, 10**9)
        bc = u.int_in(d["bon_cts"], 1, 10**7)
        co = u.int_in(d["clw_ok"], 0, 1)
        if None in (dc, mc, bc, co):
            return u.inv(tid, "bad_input")
        elig = dc >= mc and co == 1
        pay = bc if elig else 0
        return {
            "task_id": tid,
            "status": "valid",
            "pay_cts": pay,
            "elig_ok": elig,
        }

    def fn_render_stg_skp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["opp_tot"], 1, 10000)
        sc = u.int_in(d["skp_cnt"], 0, 10000)
        go = u.int_in(d["gate_ok"], 0, 50000)
        gt = u.int_in(d["gate_tot"], 1, 50000)
        if None in (ot, sc, go, gt) or sc > ot or go > gt:
            return u.inv(tid, "bad_input")
        gap = gt - go
        bps = u.div_he(go * 10000, gt)
        return {
            "task_id": tid,
            "status": "valid",
            "gate_gap": gap,
            "gate_bps": bps,
            "hyg_ok": sc == 0 and gap == 0,
        }

    def fn_render_vnd_reg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        w9 = u.int_in(d["w9_ok"], 0, 1)
        s2 = u.int_in(d["soc2_ok"], 0, 1)
        ci = u.int_in(d["coi_ok"], 0, 1)
        ac = u.int_in(d["ach_ok"], 0, 1)
        if None in (w9, s2, ci, ac):
            return u.inv(tid, "bad_input")
        got = w9 + s2 + ci + ac
        return {
            "task_id": tid,
            "status": "valid",
            "doc_cnt": got,
            "gap_cnt": 4 - got,
            "pkt_ok": got == 4,
        }

    def fn_render_med_dic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["elem_tot"], 1, 10)
        eo = u.int_in(d["elem_ok"], 0, 10)
        qc = u.int_in(d["qte_cnt"], 0, 50)
        bo = u.int_in(d["ban_ok"], 0, 1)
        if None in (et, eo, qc, bo) or eo > et:
            return u.inv(tid, "bad_input")
        gap = et - eo
        bps = u.div_he(eo * 10000, et)
        return {
            "task_id": tid,
            "status": "valid",
            "elem_gap": gap,
            "cov_bps": bps,
            "qual_ok": gap == 0 and qc >= eo and bo == 1,
        }

    RENDER_FNS = {
        "cx-speed-to-lead-sla-audit": fn_render_stl_sla,
        "cx-spiff-eligibility-payout": fn_render_spf_pay,
        "cx-stage-skip-exit-criteria": fn_render_stg_skp,
        "cx-vendor-reg-packet-audit": fn_render_vnd_reg,
        "discovery-call-meddic": fn_render_med_dic,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_cst_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["acc_tot"], 1, 100000)
        so = u.int_in(d["syn_ok"], 0, 100000)
        dc = u.int_in(d["dup_cnt"], 0, 100000)
        bc = u.int_in(d["bnc_cnt"], 0, 100000)
        if None in (at, so, dc, bc) or so > at:
            return u.inv(tid, "bad_input")
        ug = at - so
        bps = u.div_he(so * 10000, at)
        return {
            "task_id": tid,
            "status": "valid",
            "unsyn": ug,
            "syn_bps": bps,
            "crm_ok": ug == 0 and dc == 0 and bc == 0,
        }

    def fn_render_sls_exp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sls_cts"], 100, 10**9)
        ec = u.int_in(d["exp_cts"], 0, 10**8)
        cb = u.int_in(d["cap_bps"], 100, 5000)
        ro = u.int_in(d["rcp_ok"], 0, 1)
        if None in (sc, ec, cb, ro):
            return u.inv(tid, "bad_input")
        ebps = u.div_he(ec * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_bps": ebps,
            "net_cts": sc - ec,
            "pol_ok": ebps <= cb and ro == 1,
        }

    def fn_render_ins_sav(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cap_cts"], 100, 10**9)
        ys = u.int_in(d["yr_sav"], 100, 10**8)
        mc = u.int_in(d["mnt_cts"], 0, 10**8)
        my = u.int_in(d["max_yr"], 1, 30)
        if None in (cc, ys, mc, my) or mc >= ys:
            return u.inv(tid, "bad_input")
        net_yr = ys - mc
        pb_mo = u.div_he(cc * 12, net_yr)
        return {
            "task_id": tid,
            "status": "valid",
            "net_yr": net_yr,
            "pb_mo": pb_mo,
            "roi_ok": pb_mo <= my * 12,
        }

    def fn_render_sol_led(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["out_cnt"], 1, 50000)
        qc = u.int_in(d["qul_cnt"], 0, 50000)
        ac = u.int_in(d["apt_cnt"], 0, 50000)
        tc = u.int_in(d["tgt_cnt"], 1, 50000)
        if None in (oc, qc, ac, tc) or qc > oc or ac > qc:
            return u.inv(tid, "bad_input")
        qbps = u.div_he(qc * 10000, oc)
        gap = max(0, tc - ac)
        return {
            "task_id": tid,
            "status": "valid",
            "qul_bps": qbps,
            "tgt_gap": gap,
            "goal_ok": gap == 0,
        }

    def fn_render_sol_sit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sun_hrs"], 100, 4000)
        sb = u.int_in(d["shd_bps"], 0, 10000)
        ry = u.int_in(d["rf_yrs"], 0, 60)
        ao = u.int_in(d["azm_ok"], 0, 1)
        if None in (sh, sb, ry, ao):
            return u.inv(tid, "bad_input")
        eff = u.div_he(sh * (10000 - sb), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_hrs": eff,
            "sit_ok": eff >= 1400 and ry <= 15 and ao == 1,
        }

    RENDER_FNS = {
        "onet-11241-maintain-customer-records-automated": fn_render_cst_rec,
        "onet-11252-complete-expense-reports-sales-reports": fn_render_sls_exp,
        "onet-11261-compute-customer-installation-production-costs": fn_render_ins_sav,
        "onet-17654-generate-solar-energy-customer-leads": fn_render_sol_led,
        "onet-17657-assess-sites-suitability-solar-equipment": fn_render_sol_sit,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_ter_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bgt_cts"], 100, 10**9)
        ec = u.int_in(d["exp_cts"], 0, 10**9)
        tc = u.int_in(d["tgt_cts"], 100, 10**9)
        pc = u.int_in(d["pip_cts"], 0, 10**10)
        if None in (bc, ec, tc, pc):
            return u.inv(tid, "bad_input")
        rem = bc - ec
        cov_bps = u.div_he(pc * 10000, tc)
        return {
            "task_id": tid,
            "status": "valid",
            "bgt_rem": rem,
            "cov_bps": cov_bps,
            "pln_ok": rem >= 0 and cov_bps >= 30000,
        }

    def fn_render_sol_drw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pan_cnt"], 1, 2000)
        we = u.int_in(d["wat_ea"], 100, 1000)
        iw = u.int_in(d["inv_wat"], 500, 2000000)
        so = u.int_in(d["stmp_ok"], 0, 1)
        if None in (pc, we, iw, so):
            return u.inv(tid, "bad_input")
        dc_w = pc * we
        rat = u.div_he(dc_w * 100, iw)
        return {
            "task_id": tid,
            "status": "valid",
            "dc_wat": dc_w,
            "dc_ac100": rat,
            "drw_ok": 100 <= rat <= 135 and so == 1,
        }

    def fn_render_ord_frm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qc = u.int_in(d["qty_cnt"], 1, 100000)
        pc = u.int_in(d["prc_cts"], 1, 10**6)
        dc = u.int_in(d["dsc_cts"], 0, 10**9)
        tr = u.int_in(d["tot_rpt"], 0, 10**11)
        if None in (qc, pc, dc, tr):
            return u.inv(tid, "bad_input")
        grs = qc * pc
        if dc > grs:
            return u.inv(tid, "bad_input")
        net = grs - dc
        return {
            "task_id": tid,
            "status": "valid",
            "grs_cts": grs,
            "net_cts": net,
            "tie_ok": net == tr,
        }

    def fn_render_sub_cnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cnt_tot"], 1, 5000)
        so = u.int_in(d["sig_ok"], 0, 5000)
        co = u.int_in(d["cr_ok"], 0, 5000)
        bo = u.int_in(d["sub_ok"], 0, 5000)
        if None in (ct, so, co, bo) or so > ct or co > ct or bo > ct:
            return u.inv(tid, "bad_input")
        gs = (ct - so) + (ct - co) + (ct - bo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "sub_pass": gs == 0,
        }

    def fn_render_dir_prs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dir_cnt"], 1, 50000)
        fc = u.int_in(d["fit_cnt"], 0, 50000)
        dp = u.int_in(d["dup_cnt"], 0, 50000)
        vc = u.int_in(d["vld_cnt"], 0, 50000)
        if None in (dc, fc, dp, vc) or fc > dc or dp > fc or vc > fc - dp:
            return u.inv(tid, "bad_input")
        uniq = fc - dp
        vbps = u.div_he(vc * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_fit": uniq,
            "vld_bps": vbps,
            "lst_ok": vc >= 1 and vc == uniq,
        }

    RENDER_FNS = {
        "onet-17660-develop-marketing-strategic-plans-sales": fn_render_ter_pln,
        "onet-17662-prepare-review-detailed-design-drawings": fn_render_sol_drw,
        "onet-20267-prepare-sales-contracts-order-forms": fn_render_ord_frm,
        "onet-20608-prepare-submit-sales-contracts-orders": fn_render_sub_cnt,
        "onet-20612-identify-prospective-customers-business-directori": fn_render_dir_prs,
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
