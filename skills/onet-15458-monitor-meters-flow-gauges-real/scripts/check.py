#!/usr/bin/env python3
"""Clean-room independent verifier for onet-15458-monitor-meters-flow-gauges-real."""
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
  "onet-15458-monitor-meters-flow-gauges-real": "onet-15458-monitor-meters-flow-gauges-real",
  "onet-15466-compile-record-operational-data-forms": "onet-15466-compile-record-operational-data-forms",
  "onet-15470-review-logs-datasheets-reports-adequate": "onet-15470-review-logs-datasheets-reports-adequate",
  "onet-15472-prepare-reports-biomass-plant-operations": "onet-15472-prepare-reports-biomass-plant-operations",
  "onet-15512-maintain-records-hydroelectric-facility-operation": "onet-15512-maintain-records-hydroelectric-facility-operation",
  "onet-15517-create-enforce-hydrostation-voltage-schedules": "onet-15517-create-enforce-hydrostation-voltage-schedules",
  "onet-15568-prepare-biofuels-research-development-reports": "onet-15568-prepare-biofuels-research-development-reports",
  "onet-15572-develop-methods-estimate-efficiency-biomass": "onet-15572-develop-methods-estimate-efficiency-biomass",
  "onet-15578-analyze-data-biofuels-studies-fluid": "onet-15578-analyze-data-biofuels-studies-fluid",
  "onet-15588-interpret-protocols-advise-treating-physicians": "onet-15588-interpret-protocols-advise-treating-physicians",
  "onet-15592-track-enrollment-status-subjects-document": "onet-15592-track-enrollment-status-subjects-document",
  "onet-15593-review-proposed-study-protocols-evaluate": "onet-15593-review-proposed-study-protocols-evaluate",
  "onet-15595-prepare-study-documentation-protocol-worksheets": "onet-15595-prepare-study-documentation-protocol-worksheets",
  "onet-15600-maintain-contact-sponsors-schedule-coordinate": "onet-15600-maintain-contact-sponsors-schedule-coordinate",
  "onet-15609-code-evaluate-interpret-collected-study": "onet-15609-code-evaluate-interpret-collected-study",
  "onet-15610-assess-eligibility-potential-subjects-methods": "onet-15610-assess-eligibility-potential-subjects-methods",
  "onet-15707-set-product-prices": "onet-15707-set-product-prices",
  "onet-15709-deliver-mail-confirmation-completed-transactions": "onet-15709-deliver-mail-confirmation-completed-transactions",
  "onet-15719-measure-analyze-web-site-usage": "onet-15719-measure-analyze-web-site-usage",
  "onet-15727-design-customer-interface-online-storefront": "onet-15727-design-customer-interface-online-storefront"
}
REQ_FIELDS = {
  "onet-15458-monitor-meters-flow-gauges-real": [
    "flow_gpm",
    "min_gpm",
    "max_gpm",
    "alm_cnt"
  ],
  "onet-15466-compile-record-operational-data-forms": [
    "frm_req",
    "frm_done",
    "err_cnt",
    "late_cnt"
  ],
  "onet-15470-review-logs-datasheets-reports-adequate": [
    "shf_cnt",
    "safe_ok",
    "prod_ok",
    "inc_cnt"
  ],
  "onet-15472-prepare-reports-biomass-plant-operations": [
    "mwh_out",
    "mwh_tgt",
    "dow_hrs",
    "mnt_done"
  ],
  "onet-15512-maintain-records-hydroelectric-facility-operation": [
    "wo_tot",
    "wo_cls",
    "insp_ok",
    "log_gap"
  ],
  "onet-15517-create-enforce-hydrostation-voltage-schedules": [
    "act_kv",
    "min_kv",
    "max_kv",
    "exc_cnt"
  ],
  "onet-15568-prepare-biofuels-research-development-reports": [
    "exp_tot",
    "exp_ok",
    "sec_req",
    "sec_ok"
  ],
  "onet-15572-develop-methods-estimate-efficiency-biomass": [
    "in_kg",
    "out_kg",
    "min_bps",
    "loss_kg"
  ],
  "onet-15578-analyze-data-biofuels-studies-fluid": [
    "visc_cp",
    "max_cp",
    "samp_cnt",
    "out_cnt"
  ],
  "onet-15588-interpret-protocols-advise-treating-physicians": [
    "qry_tot",
    "ans_cnt",
    "sla_hrs",
    "max_hrs"
  ],
  "onet-15592-track-enrollment-status-subjects-document": [
    "tgt_sub",
    "enr_sub",
    "drop_sub",
    "doc_drop"
  ],
  "onet-15593-review-proposed-study-protocols-evaluate": [
    "chk_tot",
    "chk_ok",
    "samp_ok",
    "dmp_ok"
  ],
  "onet-15595-prepare-study-documentation-protocol-worksheets": [
    "wks_req",
    "wks_done",
    "irb_ok",
    "ver_bad"
  ],
  "onet-15600-maintain-contact-sponsors-schedule-coordinate": [
    "vis_req",
    "vis_done",
    "late_vis",
    "log_ok"
  ],
  "onet-15609-code-evaluate-interpret-collected-study": [
    "rec_tot",
    "cod_ok",
    "qry_open",
    "err_cnt"
  ],
  "onet-15610-assess-eligibility-potential-subjects-methods": [
    "inc_req",
    "inc_met",
    "exc_hit",
    "cons_ok"
  ],
  "onet-15707-set-product-prices": [
    "cost_cts",
    "mgn_bps",
    "comp_cts",
    "disc_bps"
  ],
  "onet-15709-deliver-mail-confirmation-completed-transactions": [
    "ord_tot",
    "eml_sent",
    "bnc_cnt",
    "sla_min"
  ],
  "onet-15719-measure-analyze-web-site-usage": [
    "vis_cnt",
    "conv_cnt",
    "bnc_cnt",
    "tgt_bps"
  ],
  "onet-15727-design-customer-interface-online-storefront": [
    "pgs_tot",
    "a11y_ok",
    "lcp_ms",
    "err_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-15458-monitor-meters-flow-gauges-real": [
    "alm_cnt",
    "flow_gpm",
    "max_gpm",
    "min_gpm"
  ],
  "onet-15466-compile-record-operational-data-forms": [
    "err_cnt",
    "frm_done",
    "frm_req",
    "late_cnt"
  ],
  "onet-15470-review-logs-datasheets-reports-adequate": [
    "inc_cnt",
    "prod_ok",
    "safe_ok",
    "shf_cnt"
  ],
  "onet-15472-prepare-reports-biomass-plant-operations": [
    "dow_hrs",
    "mnt_done",
    "mwh_out",
    "mwh_tgt"
  ],
  "onet-15512-maintain-records-hydroelectric-facility-operation": [
    "insp_ok",
    "log_gap",
    "wo_cls",
    "wo_tot"
  ],
  "onet-15517-create-enforce-hydrostation-voltage-schedules": [
    "act_kv",
    "exc_cnt",
    "max_kv",
    "min_kv"
  ],
  "onet-15568-prepare-biofuels-research-development-reports": [
    "exp_ok",
    "exp_tot",
    "sec_ok",
    "sec_req"
  ],
  "onet-15572-develop-methods-estimate-efficiency-biomass": [
    "in_kg",
    "loss_kg",
    "min_bps",
    "out_kg"
  ],
  "onet-15578-analyze-data-biofuels-studies-fluid": [
    "max_cp",
    "out_cnt",
    "samp_cnt",
    "visc_cp"
  ],
  "onet-15588-interpret-protocols-advise-treating-physicians": [
    "ans_cnt",
    "max_hrs",
    "qry_tot",
    "sla_hrs"
  ],
  "onet-15592-track-enrollment-status-subjects-document": [
    "doc_drop",
    "drop_sub",
    "enr_sub",
    "tgt_sub"
  ],
  "onet-15593-review-proposed-study-protocols-evaluate": [
    "chk_ok",
    "chk_tot",
    "dmp_ok",
    "samp_ok"
  ],
  "onet-15595-prepare-study-documentation-protocol-worksheets": [
    "irb_ok",
    "ver_bad",
    "wks_done",
    "wks_req"
  ],
  "onet-15600-maintain-contact-sponsors-schedule-coordinate": [
    "late_vis",
    "log_ok",
    "vis_done",
    "vis_req"
  ],
  "onet-15609-code-evaluate-interpret-collected-study": [
    "cod_ok",
    "err_cnt",
    "qry_open",
    "rec_tot"
  ],
  "onet-15610-assess-eligibility-potential-subjects-methods": [
    "cons_ok",
    "exc_hit",
    "inc_met",
    "inc_req"
  ],
  "onet-15707-set-product-prices": [
    "comp_cts",
    "cost_cts",
    "disc_bps",
    "mgn_bps"
  ],
  "onet-15709-deliver-mail-confirmation-completed-transactions": [
    "bnc_cnt",
    "eml_sent",
    "ord_tot",
    "sla_min"
  ],
  "onet-15719-measure-analyze-web-site-usage": [
    "bnc_cnt",
    "conv_cnt",
    "tgt_bps",
    "vis_cnt"
  ],
  "onet-15727-design-customer-interface-online-storefront": [
    "a11y_ok",
    "err_cnt",
    "lcp_ms",
    "pgs_tot"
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

    def fn_check_bio_mtr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flow_gpm"], 0, 100000)
        lo = u.int_in(d["min_gpm"], 1, 50000)
        hi = u.int_in(d["max_gpm"], 10, 100000)
        a = u.int_in(d["alm_cnt"], 0, 5000)
        if any(x is None for x in (f, lo, hi, a)) or lo > hi:
            return u.inv(tid, "bad_input")
        g1 = lo - f if lo > f else 0
        g2 = f - hi if f > hi else 0
        return {
            "task_id": tid,
            "status": "valid",
            "under_gpm": g1,
            "over_gpm": g2,
            "flow_ok": (g1 + g2 + a) == 0,
        }

    def fn_check_ops_frm(tid, d, u):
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
        r = u.int_in(d["frm_req"], 1, 5000)
        n = u.int_in(d["frm_done"], 0, 5000)
        e = u.int_in(d["err_cnt"], 0, 5000)
        l = u.int_in(d["late_cnt"], 0, 5000)
        if any(x is None for x in (r, n, e, l)) or n > r:
            return u.inv(tid, "bad_input")
        gap = r - n
        rate = rhe(n * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_frm": gap,
            "done_bps": rate,
            "frm_pass": (gap + e + l) == 0,
        }

    def fn_check_saf_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["shf_cnt"], 1, 5000)
        a = u.int_in(d["safe_ok"], 0, 5000)
        p = u.int_in(d["prod_ok"], 0, 5000)
        i = u.int_in(d["inc_cnt"], 0, 5000)
        if any(x is None for x in (s, a, p, i)) or a > s or p > s:
            return u.inv(tid, "bad_input")
        g1 = s - a
        g2 = s - p
        return {
            "task_id": tid,
            "status": "valid",
            "safe_gap": g1,
            "prod_gap": g2,
            "log_pass": (g1 + g2 + i) == 0,
        }

    def fn_check_bio_rpt(tid, d, u):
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
        o = u.int_in(d["mwh_out"], 0, 10**7)
        t = u.int_in(d["mwh_tgt"], 1, 10**7)
        h = u.int_in(d["dow_hrs"], 0, 8760)
        m = u.int_in(d["mnt_done"], 0, 500)
        if any(x is None for x in (o, t, h, m)):
            return u.inv(tid, "bad_input")
        gap = t - o if t > o else 0
        pct = rhe(o * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "mwh_gap": gap,
            "out_bps": pct,
            "plt_pass": (gap == 0) and (h < 13),
        }

    def fn_check_hyd_rec(tid, d, u):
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
        t = u.int_in(d["wo_tot"], 1, 5000)
        c = u.int_in(d["wo_cls"], 0, 5000)
        i = u.int_in(d["insp_ok"], 0, 5000)
        g = u.int_in(d["log_gap"], 0, 5000)
        if any(x is None for x in (t, c, i, g)) or c > t:
            return u.inv(tid, "bad_input")
        rem = t - c
        rate = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "wo_open": rem,
            "cls_bps": rate,
            "rec_pass": (rem + g) == 0 and (i > 0),
        }

    CHECK_FNS = {
        "onet-15458-monitor-meters-flow-gauges-real": fn_check_bio_mtr,
        "onet-15466-compile-record-operational-data-forms": fn_check_ops_frm,
        "onet-15470-review-logs-datasheets-reports-adequate": fn_check_saf_log,
        "onet-15472-prepare-reports-biomass-plant-operations": fn_check_bio_rpt,
        "onet-15512-maintain-records-hydroelectric-facility-operation": fn_check_hyd_rec,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_hyd_vlt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["act_kv"], 1, 1000)
        lo = u.int_in(d["min_kv"], 1, 1000)
        hi = u.int_in(d["max_kv"], 1, 1000)
        e = u.int_in(d["exc_cnt"], 0, 500)
        if any(x is None for x in (v, lo, hi, e)) or lo > hi:
            return u.inv(tid, "bad_input")
        g1 = lo - v if lo > v else 0
        g2 = v - hi if v > hi else 0
        return {
            "task_id": tid,
            "status": "valid",
            "low_kv": g1,
            "high_kv": g2,
            "volt_ok": (g1 + g2 + e) == 0,
        }

    def fn_check_bio_rnd(tid, d, u):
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
        e1 = u.int_in(d["exp_tot"], 1, 1000)
        e2 = u.int_in(d["exp_ok"], 0, 1000)
        s1 = u.int_in(d["sec_req"], 1, 100)
        s2 = u.int_in(d["sec_ok"], 0, 100)
        if any(x is None for x in (e1, e2, s1, s2)) or e2 > e1 or s2 > s1:
            return u.inv(tid, "bad_input")
        g1 = e1 - e2
        g2 = s1 - s2
        rate = rhe(e2 * 10000, e1)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_gap": g1,
            "sec_gap": g2,
            "exp_bps": rate,
            "rnd_ok": (g1 + g2) == 0,
        }

    def fn_check_bio_eff(tid, d, u):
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
        i = u.int_in(d["in_kg"], 1, 10**7)
        o = u.int_in(d["out_kg"], 0, 10**7)
        m = u.int_in(d["min_bps"], 1000, 10000)
        l = u.int_in(d["loss_kg"], 0, 10**7)
        if any(x is None for x in (i, o, m, l)) or (o + l) > i:
            return u.inv(tid, "bad_input")
        pct = rhe(o * 10000, i)
        rem = i - (o + l)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": pct,
            "unacc_kg": rem,
            "eff_ok": (not (pct < m)) and (rem == 0),
        }

    def fn_check_bio_fld(tid, d, u):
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
        v = u.int_in(d["visc_cp"], 1, 10000)
        m = u.int_in(d["max_cp"], 1, 10000)
        s = u.int_in(d["samp_cnt"], 1, 5000)
        o = u.int_in(d["out_cnt"], 0, 5000)
        if any(x is None for x in (v, m, s, o)) or o > s:
            return u.inv(tid, "bad_input")
        ex = v - m if v > m else 0
        rate = rhe((s - o) * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "over_cp": ex,
            "in_bps": rate,
            "fld_pass": (ex + o) == 0,
        }

    def fn_check_prt_adv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["qry_tot"], 1, 5000)
        a = u.int_in(d["ans_cnt"], 0, 5000)
        s = u.int_in(d["sla_hrs"], 1, 720)
        m = u.int_in(d["max_hrs"], 0, 720)
        if any(x is None for x in (q, a, s, m)) or a > q:
            return u.inv(tid, "bad_input")
        g1 = q - a
        g2 = m - s if m > s else 0
        return {
            "task_id": tid,
            "status": "valid",
            "open_qry": g1,
            "over_hrs": g2,
            "adv_pass": (g1 + g2) == 0,
        }

    CHECK_FNS = {
        "onet-15517-create-enforce-hydrostation-voltage-schedules": fn_check_hyd_vlt,
        "onet-15568-prepare-biofuels-research-development-reports": fn_check_bio_rnd,
        "onet-15572-develop-methods-estimate-efficiency-biomass": fn_check_bio_eff,
        "onet-15578-analyze-data-biofuels-studies-fluid": fn_check_bio_fld,
        "onet-15588-interpret-protocols-advise-treating-physicians": fn_check_prt_adv,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_sub_enr(tid, d, u):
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
        t = u.int_in(d["tgt_sub"], 1, 50000)
        e = u.int_in(d["enr_sub"], 0, 50000)
        r = u.int_in(d["drop_sub"], 0, 50000)
        c = u.int_in(d["doc_drop"], 0, 50000)
        if any(x is None for x in (t, e, r, c)) or r > e or c > r:
            return u.inv(tid, "bad_input")
        live = e - r
        gap = r - c
        rate = rhe(live * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "act_sub": live,
            "undoc_drp": gap,
            "enr_bps": rate,
            "enr_ok": (not (live < t)) and (gap == 0),
        }

    def fn_check_std_prt(tid, d, u):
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
        t = u.int_in(d["chk_tot"], 1, 500)
        o = u.int_in(d["chk_ok"], 0, 500)
        s = u.int_in(d["samp_ok"], 0, 100)
        p = u.int_in(d["dmp_ok"], 0, 100)
        if any(x is None for x in (t, o, s, p)) or o > t:
            return u.inv(tid, "bad_input")
        gap = t - o
        pct = rhe(o * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_gap": gap,
            "chk_bps": pct,
            "prt_pass": (gap == 0) and (s > 0) and (p > 0),
        }

    def fn_check_std_doc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["wks_req"], 1, 500)
        n = u.int_in(d["wks_done"], 0, 500)
        i = u.int_in(d["irb_ok"], 0, 100)
        v = u.int_in(d["ver_bad"], 0, 500)
        if any(x is None for x in (r, n, i, v)) or n > r:
            return u.inv(tid, "bad_input")
        gap = r - n
        return {
            "task_id": tid,
            "status": "valid",
            "wks_gap": gap,
            "doc_pass": (gap + v) == 0 and (i > 0),
        }

    def fn_check_spn_vis(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["vis_req"], 1, 500)
        n = u.int_in(d["vis_done"], 0, 500)
        l = u.int_in(d["late_vis"], 0, 500)
        o = u.int_in(d["log_ok"], 0, 100)
        if any(x is None for x in (r, n, l, o)) or n > r or l > n:
            return u.inv(tid, "bad_input")
        gap = r - n
        return {
            "task_id": tid,
            "status": "valid",
            "vis_gap": gap,
            "vis_pass": (gap + l) == 0 and (o > 0),
        }

    def fn_check_std_cod(tid, d, u):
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
        t = u.int_in(d["rec_tot"], 1, 50000)
        c = u.int_in(d["cod_ok"], 0, 50000)
        q = u.int_in(d["qry_open"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(x is None for x in (t, c, q, e)) or c > t:
            return u.inv(tid, "bad_input")
        gap = t - c
        rate = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "uncod": gap,
            "cod_bps": rate,
            "cod_pass": (gap + q + e) == 0,
        }

    CHECK_FNS = {
        "onet-15592-track-enrollment-status-subjects-document": fn_check_sub_enr,
        "onet-15593-review-proposed-study-protocols-evaluate": fn_check_std_prt,
        "onet-15595-prepare-study-documentation-protocol-worksheets": fn_check_std_doc,
        "onet-15600-maintain-contact-sponsors-schedule-coordinate": fn_check_spn_vis,
        "onet-15609-code-evaluate-interpret-collected-study": fn_check_std_cod,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_sub_elg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["inc_req"], 1, 100)
        m = u.int_in(d["inc_met"], 0, 100)
        e = u.int_in(d["exc_hit"], 0, 100)
        c = u.int_in(d["cons_ok"], 0, 100)
        if any(x is None for x in (r, m, e, c)) or m > r:
            return u.inv(tid, "bad_input")
        gap = r - m
        return {
            "task_id": tid,
            "status": "valid",
            "inc_gap": gap,
            "elig_ok": (gap + e) == 0 and (c > 0),
        }

    def fn_check_prc_set(tid, d, u):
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
        c = u.int_in(d["cost_cts"], 1, 10**8)
        m = u.int_in(d["mgn_bps"], 0, 9000)
        p = u.int_in(d["comp_cts"], 1, 10**8)
        b = u.int_in(d["disc_bps"], 0, 5000)
        if any(x is None for x in (c, m, p, b)):
            return u.inv(tid, "bad_input")
        lp = rhe(c * 10000, 10000 - m)
        np = rhe(lp * (10000 - b), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "list_cts": lp,
            "net_cts": np,
            "beat_comp": not (np > p),
        }

    def fn_check_eml_cnf(tid, d, u):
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
        t = u.int_in(d["ord_tot"], 1, 100000)
        s = u.int_in(d["eml_sent"], 0, 100000)
        b = u.int_in(d["bnc_cnt"], 0, 100000)
        m = u.int_in(d["sla_min"], 1, 1440)
        if any(x is None for x in (t, s, b, m)) or s > t or b > s:
            return u.inv(tid, "bad_input")
        gap = t - s
        ok_d = s - b
        pct = rhe(ok_d * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": gap,
            "dlv_bps": pct,
            "cnf_pass": (gap + b) == 0 and (m < 16),
        }

    def fn_check_web_usg(tid, d, u):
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
        v = u.int_in(d["vis_cnt"], 1, 10**7)
        c = u.int_in(d["conv_cnt"], 0, 10**7)
        b = u.int_in(d["bnc_cnt"], 0, 10**7)
        t = u.int_in(d["tgt_bps"], 1, 10000)
        if any(x is None for x in (v, c, b, t)) or (c + b) > v:
            return u.inv(tid, "bad_input")
        r1 = rhe(c * 10000, v)
        r2 = rhe(b * 10000, v)
        return {
            "task_id": tid,
            "status": "valid",
            "conv_bps": r1,
            "bnc_bps": r2,
            "tgt_met": not (r1 < t),
        }

    def fn_check_str_ui(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pgs_tot"], 1, 5000)
        a = u.int_in(d["a11y_ok"], 0, 5000)
        l = u.int_in(d["lcp_ms"], 100, 30000)
        e = u.int_in(d["err_cnt"], 0, 5000)
        if any(x is None for x in (p, a, l, e)) or a > p:
            return u.inv(tid, "bad_input")
        gap = p - a
        fast = l < 2501
        return {
            "task_id": tid,
            "status": "valid",
            "a11y_gap": gap,
            "lcp_ok": fast,
            "ui_pass": (gap + e) == 0 and fast,
        }

    CHECK_FNS = {
        "onet-15610-assess-eligibility-potential-subjects-methods": fn_check_sub_elg,
        "onet-15707-set-product-prices": fn_check_prc_set,
        "onet-15709-deliver-mail-confirmation-completed-transactions": fn_check_eml_cnf,
        "onet-15719-measure-analyze-web-site-usage": fn_check_web_usg,
        "onet-15727-design-customer-interface-online-storefront": fn_check_str_ui,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Monitor meters, flow gauges, or other real-time data to ensure proper operation of biofuels production equipment": "onet-15458-monitor-meters-flow-gauges-real",
  "Compile and record operational data on forms or in log books": "onet-15466-compile-record-operational-data-forms",
  "Review logs, datasheets, or reports to ensure adequate production levels and safe production environments or": "onet-15470-review-logs-datasheets-reports-adequate",
  "Prepare reports on biomass plant operations, status, maintenance, and other information": "onet-15472-prepare-reports-biomass-plant-operations",
  "Maintain records of hydroelectric facility operations, maintenance, or repairs": "onet-15512-maintain-records-hydroelectric-facility-operation",
  "Create or enforce hydrostation voltage schedules": "onet-15517-create-enforce-hydrostation-voltage-schedules",
  "Prepare biofuels research and development reports for senior management or technical professionals": "onet-15568-prepare-biofuels-research-development-reports",
  "Develop methods to estimate the efficiency of biomass pretreatments": "onet-15572-develop-methods-estimate-efficiency-biomass",
  "Analyze data from biofuels studies": "onet-15578-analyze-data-biofuels-studies-fluid",
  "Interpret protocols and advise treating physicians": "onet-15588-interpret-protocols-advise-treating-physicians",
  "Track enrollment status of subjects and document dropout information such as dropout causes and subject contact": "onet-15592-track-enrollment-status-subjects-document",
  "Review proposed study protocols to evaluate factors such as sample collection processes, data management plans": "onet-15593-review-proposed-study-protocols-evaluate",
  "Prepare study-related documentation": "onet-15595-prepare-study-documentation-protocol-worksheets",
  "Maintain contact with sponsors to schedule and coordinate site visits or": "onet-15600-maintain-contact-sponsors-schedule-coordinate",
  "Code, evaluate, or interpret collected study data": "onet-15609-code-evaluate-interpret-collected-study",
  "Assess eligibility of potential subjects through methods such as screening interviews, reviews of medical records": "onet-15610-assess-eligibility-potential-subjects-methods",
  "Determine and set product prices": "onet-15707-set-product-prices",
  "Deliver e-mail confirmation of completed transactions and shipment": "onet-15709-deliver-mail-confirmation-completed-transactions",
  "Measure and analyze Web site usage data to maximize search engine returns or refine customer interfaces": "onet-15719-measure-analyze-web-site-usage",
  "Design customer interface of online storefront, using web programming or e-commerce software": "onet-15727-design-customer-interface-online-storefront"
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
