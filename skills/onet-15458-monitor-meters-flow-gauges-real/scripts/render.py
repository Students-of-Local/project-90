#!/usr/bin/env python3
"""Deterministic renderer for onet-15458-monitor-meters-flow-gauges-real."""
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

    def fn_render_bio_mtr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fg = u.int_in(d["flow_gpm"], 0, 100000)
        mn = u.int_in(d["min_gpm"], 1, 50000)
        mx = u.int_in(d["max_gpm"], 10, 100000)
        ac = u.int_in(d["alm_cnt"], 0, 5000)
        if None in (fg, mn, mx, ac) or mn > mx:
            return u.inv(tid, "bad_input")
        un = max(0, mn - fg)
        ov = max(0, fg - mx)
        return {
            "task_id": tid,
            "status": "valid",
            "under_gpm": un,
            "over_gpm": ov,
            "flow_ok": un == 0 and ov == 0 and ac == 0,
        }

    def fn_render_ops_frm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.int_in(d["frm_req"], 1, 5000)
        fd = u.int_in(d["frm_done"], 0, 5000)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        lc = u.int_in(d["late_cnt"], 0, 5000)
        if None in (fr, fd, ec, lc) or fd > fr:
            return u.inv(tid, "bad_input")
        mg = fr - fd
        bps = u.div_he(fd * 10000, fr)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_frm": mg,
            "done_bps": bps,
            "frm_pass": mg == 0 and ec == 0 and lc == 0,
        }

    def fn_render_saf_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["shf_cnt"], 1, 5000)
        so = u.int_in(d["safe_ok"], 0, 5000)
        po = u.int_in(d["prod_ok"], 0, 5000)
        ic = u.int_in(d["inc_cnt"], 0, 5000)
        if None in (sc, so, po, ic) or so > sc or po > sc:
            return u.inv(tid, "bad_input")
        sg = sc - so
        pg = sc - po
        return {
            "task_id": tid,
            "status": "valid",
            "safe_gap": sg,
            "prod_gap": pg,
            "log_pass": sg == 0 and pg == 0 and ic == 0,
        }

    def fn_render_bio_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mo = u.int_in(d["mwh_out"], 0, 10**7)
        mt = u.int_in(d["mwh_tgt"], 1, 10**7)
        dh = u.int_in(d["dow_hrs"], 0, 8760)
        md = u.int_in(d["mnt_done"], 0, 500)
        if None in (mo, mt, dh, md):
            return u.inv(tid, "bad_input")
        sh = max(0, mt - mo)
        bps = u.div_he(mo * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "mwh_gap": sh,
            "out_bps": bps,
            "plt_pass": sh == 0 and dh <= 12,
        }

    def fn_render_hyd_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wt = u.int_in(d["wo_tot"], 1, 5000)
        wc = u.int_in(d["wo_cls"], 0, 5000)
        io = u.int_in(d["insp_ok"], 0, 5000)
        lg = u.int_in(d["log_gap"], 0, 5000)
        if None in (wt, wc, io, lg) or wc > wt:
            return u.inv(tid, "bad_input")
        wo = wt - wc
        bps = u.div_he(wc * 10000, wt)
        return {
            "task_id": tid,
            "status": "valid",
            "wo_open": wo,
            "cls_bps": bps,
            "rec_pass": wo == 0 and lg == 0 and io >= 1,
        }

    RENDER_FNS = {
        "onet-15458-monitor-meters-flow-gauges-real": fn_render_bio_mtr,
        "onet-15466-compile-record-operational-data-forms": fn_render_ops_frm,
        "onet-15470-review-logs-datasheets-reports-adequate": fn_render_saf_log,
        "onet-15472-prepare-reports-biomass-plant-operations": fn_render_bio_rpt,
        "onet-15512-maintain-records-hydroelectric-facility-operation": fn_render_hyd_rec,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_hyd_vlt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ak = u.int_in(d["act_kv"], 1, 1000)
        mn = u.int_in(d["min_kv"], 1, 1000)
        mx = u.int_in(d["max_kv"], 1, 1000)
        ec = u.int_in(d["exc_cnt"], 0, 500)
        if None in (ak, mn, mx, ec) or mn > mx:
            return u.inv(tid, "bad_input")
        lo_g = max(0, mn - ak)
        hi_g = max(0, ak - mx)
        return {
            "task_id": tid,
            "status": "valid",
            "low_kv": lo_g,
            "high_kv": hi_g,
            "volt_ok": lo_g == 0 and hi_g == 0 and ec == 0,
        }

    def fn_render_bio_rnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["exp_tot"], 1, 1000)
        eo = u.int_in(d["exp_ok"], 0, 1000)
        sr = u.int_in(d["sec_req"], 1, 100)
        so = u.int_in(d["sec_ok"], 0, 100)
        if None in (et, eo, sr, so) or eo > et or so > sr:
            return u.inv(tid, "bad_input")
        eg = et - eo
        sg = sr - so
        bps = u.div_he(eo * 10000, et)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_gap": eg,
            "sec_gap": sg,
            "exp_bps": bps,
            "rnd_ok": eg == 0 and sg == 0,
        }

    def fn_render_bio_eff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ik = u.int_in(d["in_kg"], 1, 10**7)
        ok = u.int_in(d["out_kg"], 0, 10**7)
        mb = u.int_in(d["min_bps"], 1000, 10000)
        lk = u.int_in(d["loss_kg"], 0, 10**7)
        if None in (ik, ok, mb, lk) or ok + lk > ik:
            return u.inv(tid, "bad_input")
        bps = u.div_he(ok * 10000, ik)
        unac = ik - ok - lk
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": bps,
            "unacc_kg": unac,
            "eff_ok": bps >= mb and unac == 0,
        }

    def fn_render_bio_fld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["visc_cp"], 1, 10000)
        mc = u.int_in(d["max_cp"], 1, 10000)
        sc = u.int_in(d["samp_cnt"], 1, 5000)
        oc = u.int_in(d["out_cnt"], 0, 5000)
        if None in (vc, mc, sc, oc) or oc > sc:
            return u.inv(tid, "bad_input")
        ov = max(0, vc - mc)
        bps = u.div_he((sc - oc) * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "over_cp": ov,
            "in_bps": bps,
            "fld_pass": ov == 0 and oc == 0,
        }

    def fn_render_prt_adv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["qry_tot"], 1, 5000)
        ac = u.int_in(d["ans_cnt"], 0, 5000)
        sh = u.int_in(d["sla_hrs"], 1, 720)
        mh = u.int_in(d["max_hrs"], 0, 720)
        if None in (qt, ac, sh, mh) or ac > qt:
            return u.inv(tid, "bad_input")
        op = qt - ac
        ov = max(0, mh - sh)
        return {
            "task_id": tid,
            "status": "valid",
            "open_qry": op,
            "over_hrs": ov,
            "adv_pass": op == 0 and ov == 0,
        }

    RENDER_FNS = {
        "onet-15517-create-enforce-hydrostation-voltage-schedules": fn_render_hyd_vlt,
        "onet-15568-prepare-biofuels-research-development-reports": fn_render_bio_rnd,
        "onet-15572-develop-methods-estimate-efficiency-biomass": fn_render_bio_eff,
        "onet-15578-analyze-data-biofuels-studies-fluid": fn_render_bio_fld,
        "onet-15588-interpret-protocols-advise-treating-physicians": fn_render_prt_adv,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_sub_enr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tgt_sub"], 1, 50000)
        es = u.int_in(d["enr_sub"], 0, 50000)
        ds = u.int_in(d["drop_sub"], 0, 50000)
        dd = u.int_in(d["doc_drop"], 0, 50000)
        if None in (ts, es, ds, dd) or ds > es or dd > ds:
            return u.inv(tid, "bad_input")
        act = es - ds
        und = ds - dd
        bps = u.div_he(act * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "act_sub": act,
            "undoc_drp": und,
            "enr_bps": bps,
            "enr_ok": act >= ts and und == 0,
        }

    def fn_render_std_prt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["chk_tot"], 1, 500)
        co = u.int_in(d["chk_ok"], 0, 500)
        so = u.int_in(d["samp_ok"], 0, 100)
        dm = u.int_in(d["dmp_ok"], 0, 100)
        if None in (ct, co, so, dm) or co > ct:
            return u.inv(tid, "bad_input")
        cg = ct - co
        bps = u.div_he(co * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_gap": cg,
            "chk_bps": bps,
            "prt_pass": cg == 0 and so >= 1 and dm >= 1,
        }

    def fn_render_std_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wr = u.int_in(d["wks_req"], 1, 500)
        wd = u.int_in(d["wks_done"], 0, 500)
        io = u.int_in(d["irb_ok"], 0, 100)
        vb = u.int_in(d["ver_bad"], 0, 500)
        if None in (wr, wd, io, vb) or wd > wr:
            return u.inv(tid, "bad_input")
        wg = wr - wd
        return {
            "task_id": tid,
            "status": "valid",
            "wks_gap": wg,
            "doc_pass": wg == 0 and io >= 1 and vb == 0,
        }

    def fn_render_spn_vis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vr = u.int_in(d["vis_req"], 1, 500)
        vd = u.int_in(d["vis_done"], 0, 500)
        lv = u.int_in(d["late_vis"], 0, 500)
        lo = u.int_in(d["log_ok"], 0, 100)
        if None in (vr, vd, lv, lo) or vd > vr or lv > vd:
            return u.inv(tid, "bad_input")
        vg = vr - vd
        return {
            "task_id": tid,
            "status": "valid",
            "vis_gap": vg,
            "vis_pass": vg == 0 and lv == 0 and lo >= 1,
        }

    def fn_render_std_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 50000)
        co = u.int_in(d["cod_ok"], 0, 50000)
        qo = u.int_in(d["qry_open"], 0, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (rt, co, qo, ec) or co > rt:
            return u.inv(tid, "bad_input")
        uc = rt - co
        bps = u.div_he(co * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "uncod": uc,
            "cod_bps": bps,
            "cod_pass": uc == 0 and qo == 0 and ec == 0,
        }

    RENDER_FNS = {
        "onet-15592-track-enrollment-status-subjects-document": fn_render_sub_enr,
        "onet-15593-review-proposed-study-protocols-evaluate": fn_render_std_prt,
        "onet-15595-prepare-study-documentation-protocol-worksheets": fn_render_std_doc,
        "onet-15600-maintain-contact-sponsors-schedule-coordinate": fn_render_spn_vis,
        "onet-15609-code-evaluate-interpret-collected-study": fn_render_std_cod,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_sub_elg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ir = u.int_in(d["inc_req"], 1, 100)
        im = u.int_in(d["inc_met"], 0, 100)
        eh = u.int_in(d["exc_hit"], 0, 100)
        co = u.int_in(d["cons_ok"], 0, 100)
        if None in (ir, im, eh, co) or im > ir:
            return u.inv(tid, "bad_input")
        ig = ir - im
        return {
            "task_id": tid,
            "status": "valid",
            "inc_gap": ig,
            "elig_ok": ig == 0 and eh == 0 and co >= 1,
        }

    def fn_render_prc_set(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cost_cts"], 1, 10**8)
        mb = u.int_in(d["mgn_bps"], 0, 9000)
        cp = u.int_in(d["comp_cts"], 1, 10**8)
        db = u.int_in(d["disc_bps"], 0, 5000)
        if None in (cc, mb, cp, db):
            return u.inv(tid, "bad_input")
        lst = u.div_he(cc * 10000, 10000 - mb)
        net = u.div_he(lst * (10000 - db), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "list_cts": lst,
            "net_cts": net,
            "beat_comp": net <= cp,
        }

    def fn_render_eml_cnf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["ord_tot"], 1, 100000)
        es = u.int_in(d["eml_sent"], 0, 100000)
        bc = u.int_in(d["bnc_cnt"], 0, 100000)
        sm = u.int_in(d["sla_min"], 1, 1440)
        if None in (ot, es, bc, sm) or es > ot or bc > es:
            return u.inv(tid, "bad_input")
        us = ot - es
        dlv = es - bc
        bps = u.div_he(dlv * 10000, ot)
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": us,
            "dlv_bps": bps,
            "cnf_pass": us == 0 and bc == 0 and sm <= 15,
        }

    def fn_render_web_usg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["vis_cnt"], 1, 10**7)
        cc = u.int_in(d["conv_cnt"], 0, 10**7)
        bc = u.int_in(d["bnc_cnt"], 0, 10**7)
        tb = u.int_in(d["tgt_bps"], 1, 10000)
        if None in (vc, cc, bc, tb) or cc + bc > vc:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cc * 10000, vc)
        bbps = u.div_he(bc * 10000, vc)
        return {
            "task_id": tid,
            "status": "valid",
            "conv_bps": cbps,
            "bnc_bps": bbps,
            "tgt_met": cbps >= tb,
        }

    def fn_render_str_ui(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pgs_tot"], 1, 5000)
        ao = u.int_in(d["a11y_ok"], 0, 5000)
        lm = u.int_in(d["lcp_ms"], 100, 30000)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        if None in (pt, ao, lm, ec) or ao > pt:
            return u.inv(tid, "bad_input")
        ag = pt - ao
        lok = lm <= 2500
        return {
            "task_id": tid,
            "status": "valid",
            "a11y_gap": ag,
            "lcp_ok": lok,
            "ui_pass": ag == 0 and lok and ec == 0,
        }

    RENDER_FNS = {
        "onet-15610-assess-eligibility-potential-subjects-methods": fn_render_sub_elg,
        "onet-15707-set-product-prices": fn_render_prc_set,
        "onet-15709-deliver-mail-confirmation-completed-transactions": fn_render_eml_cnf,
        "onet-15719-measure-analyze-web-site-usage": fn_render_web_usg,
        "onet-15727-design-customer-interface-online-storefront": fn_render_str_ui,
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
