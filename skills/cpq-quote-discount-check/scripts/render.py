#!/usr/bin/env python3
"""Deterministic renderer for cpq-quote-discount-check."""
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
  "cpq-quote-discount-check": "cpq-quote-discount-check",
  "cx-abm-tier-score-cap-check": "cx-abm-tier-score-cap-check",
  "cx-call-objection-tagger": "cx-call-objection-tagger",
  "cx-call-talk-listen-metrics": "cx-call-talk-listen-metrics",
  "cx-campaign-status-ts-order": "cx-campaign-status-ts-order",
  "cx-cpq-ramp-acv-tcv-math": "cx-cpq-ramp-acv-tcv-math",
  "cx-cpq-renewal-cap-term-check": "cx-cpq-renewal-cap-term-check",
  "cx-cpq-sku-prereq-dep-check": "cx-cpq-sku-prereq-dep-check",
  "cx-cpq-usage-tier-min-commit": "cx-cpq-usage-tier-min-commit",
  "cx-crm-api-storage-quota": "cx-crm-api-storage-quota",
  "cx-crm-arr-edit-audit-log": "cx-crm-arr-edit-audit-log",
  "cx-crm-validation-rule-diff": "cx-crm-validation-rule-diff",
  "cx-dup-open-opp-collision": "cx-dup-open-opp-collision",
  "cx-forecast-accuracy-mape-calc": "cx-forecast-accuracy-mape-calc",
  "cx-pipeline-waterfall-bridge": "cx-pipeline-waterfall-bridge",
  "cx-poc-optout-deadline-calc": "cx-poc-optout-deadline-calc",
  "cx-quota-ote-overassign-tie": "cx-quota-ote-overassign-tie",
  "cx-quota-relief-exception-tie": "cx-quota-relief-exception-tie",
  "cx-quote-vat-entity-check": "cx-quote-vat-entity-check",
  "cx-ref-call-match-cooldown": "cx-ref-call-match-cooldown"
}
REQ_FIELDS = {
  "cpq-quote-discount-check": [
    "lst_cts",
    "dsc_bps",
    "max_bps",
    "term_mo"
  ],
  "cx-abm-tier-score-cap-check": [
    "fit_pts",
    "int_pts",
    "rep_cnt",
    "cap_cnt"
  ],
  "cx-call-objection-tagger": [
    "prc_cnt",
    "sec_cnt",
    "tim_cnt",
    "res_cnt"
  ],
  "cx-call-talk-listen-metrics": [
    "rep_sec",
    "tot_sec",
    "mon_sec",
    "qst_cnt"
  ],
  "cx-campaign-status-ts-order": [
    "ev_tot",
    "ord_ok",
    "inv_cnt",
    "conv_cnt"
  ],
  "cx-cpq-ramp-acv-tcv-math": [
    "y1_cts",
    "y2_cts",
    "y3_cts",
    "tcv_rpt"
  ],
  "cx-cpq-renewal-cap-term-check": [
    "cur_cts",
    "new_cts",
    "cap_bps",
    "term_yr"
  ],
  "cx-cpq-sku-prereq-dep-check": [
    "sku_cnt",
    "req_cnt",
    "met_cnt",
    "blk_cnt"
  ],
  "cx-cpq-usage-tier-min-commit": [
    "use_qty",
    "min_qty",
    "unit_ct",
    "ovr_ct"
  ],
  "cx-crm-api-storage-quota": [
    "use_day",
    "rem_qty",
    "lim_qty",
    "hor_day"
  ],
  "cx-crm-arr-edit-audit-log": [
    "ed_tot",
    "post_cnt",
    "app_cnt",
    "del_cts"
  ],
  "cx-crm-validation-rule-diff": [
    "sbx_rules",
    "prd_rules"
  ],
  "cx-dup-open-opp-collision": [
    "opp_tot",
    "col_cnt",
    "ovl_cts",
    "res_cnt"
  ],
  "cx-forecast-accuracy-mape-calc": [
    "fc_cts",
    "act_cts",
    "tol_bps",
    "wk_cnt"
  ],
  "cx-pipeline-waterfall-bridge": [
    "beg_cts",
    "add_cts",
    "won_cts",
    "end_cts"
  ],
  "cx-poc-optout-deadline-calc": [
    "str_day",
    "pil_day",
    "ntc_day",
    "cur_day"
  ],
  "cx-quota-ote-overassign-tie": [
    "ote_cts",
    "qta_cts",
    "pln_cts",
    "asg_cts"
  ],
  "cx-quota-relief-exception-tie": [
    "qta_cts",
    "tot_day",
    "lve_day",
    "adj_rpt"
  ],
  "cx-quote-vat-entity-check": [
    "sub_ok",
    "vat_ok",
    "rev_chg",
    "tax_bps"
  ],
  "cx-ref-call-match-cooldown": [
    "last_day",
    "cur_day",
    "cd_day",
    "yr_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cpq-quote-discount-check": [
    "dsc_bps",
    "lst_cts",
    "max_bps",
    "term_mo"
  ],
  "cx-abm-tier-score-cap-check": [
    "cap_cnt",
    "fit_pts",
    "int_pts",
    "rep_cnt"
  ],
  "cx-call-objection-tagger": [
    "prc_cnt",
    "res_cnt",
    "sec_cnt",
    "tim_cnt"
  ],
  "cx-call-talk-listen-metrics": [
    "mon_sec",
    "qst_cnt",
    "rep_sec",
    "tot_sec"
  ],
  "cx-campaign-status-ts-order": [
    "conv_cnt",
    "ev_tot",
    "inv_cnt",
    "ord_ok"
  ],
  "cx-cpq-ramp-acv-tcv-math": [
    "tcv_rpt",
    "y1_cts",
    "y2_cts",
    "y3_cts"
  ],
  "cx-cpq-renewal-cap-term-check": [
    "cap_bps",
    "cur_cts",
    "new_cts",
    "term_yr"
  ],
  "cx-cpq-sku-prereq-dep-check": [
    "blk_cnt",
    "met_cnt",
    "req_cnt",
    "sku_cnt"
  ],
  "cx-cpq-usage-tier-min-commit": [
    "min_qty",
    "ovr_ct",
    "unit_ct",
    "use_qty"
  ],
  "cx-crm-api-storage-quota": [
    "hor_day",
    "lim_qty",
    "rem_qty",
    "use_day"
  ],
  "cx-crm-arr-edit-audit-log": [
    "app_cnt",
    "del_cts",
    "ed_tot",
    "post_cnt"
  ],
  "cx-crm-validation-rule-diff": [
    "prd_rules",
    "sbx_rules"
  ],
  "cx-dup-open-opp-collision": [
    "col_cnt",
    "opp_tot",
    "ovl_cts",
    "res_cnt"
  ],
  "cx-forecast-accuracy-mape-calc": [
    "act_cts",
    "fc_cts",
    "tol_bps",
    "wk_cnt"
  ],
  "cx-pipeline-waterfall-bridge": [
    "add_cts",
    "beg_cts",
    "end_cts",
    "won_cts"
  ],
  "cx-poc-optout-deadline-calc": [
    "cur_day",
    "ntc_day",
    "pil_day",
    "str_day"
  ],
  "cx-quota-ote-overassign-tie": [
    "asg_cts",
    "ote_cts",
    "pln_cts",
    "qta_cts"
  ],
  "cx-quota-relief-exception-tie": [
    "adj_rpt",
    "lve_day",
    "qta_cts",
    "tot_day"
  ],
  "cx-quote-vat-entity-check": [
    "rev_chg",
    "sub_ok",
    "tax_bps",
    "vat_ok"
  ],
  "cx-ref-call-match-cooldown": [
    "cd_day",
    "cur_day",
    "last_day",
    "yr_cnt"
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
    ROUTES = {
        "cpq_dsc": "cpq-quote-discount-check",
        "abm_cap": "cx-abm-tier-score-cap-check",
        "obj_tag": "cx-call-objection-tagger",
        "tlk_met": "cx-call-talk-listen-metrics",
        "cmp_ord": "cx-campaign-status-ts-order",
    }

    def fn_render_cpq_dsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lst_cts"], 100, 10**9)
        db = u.int_in(d["dsc_bps"], 0, 9000)
        mb = u.int_in(d["max_bps"], 0, 9000)
        tm = u.int_in(d["term_mo"], 1, 60)
        if None in (lc, db, mb, tm):
            return u.inv(tid, "bad_input")
        net_tcv = u.div_he(lc * (10000 - db), 10000)
        acv = u.div_he(net_tcv * 12, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "tcv_cts": net_tcv,
            "acv_cts": acv,
            "vp_req": db > mb,
        }

    def fn_render_abm_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fp = u.int_in(d["fit_pts"], 0, 100)
        ip = u.int_in(d["int_pts"], 0, 100)
        rc = u.int_in(d["rep_cnt"], 0, 500)
        cc = u.int_in(d["cap_cnt"], 1, 500)
        if None in (fp, ip, rc, cc):
            return u.inv(tid, "bad_input")
        sc = u.div_he(fp * 6 + ip * 4, 10)
        room = cc - rc
        return {
            "task_id": tid,
            "status": "valid",
            "abm_scr": sc,
            "cap_rem": room,
            "tier1_ok": sc >= 80 and room >= 1,
        }

    def fn_render_obj_tag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["prc_cnt"], 0, 200)
        sc = u.int_in(d["sec_cnt"], 0, 200)
        tc = u.int_in(d["tim_cnt"], 0, 200)
        rc = u.int_in(d["res_cnt"], 0, 600)
        if None in (pc, sc, tc, rc):
            return u.inv(tid, "bad_input")
        tot = pc + sc + tc
        if rc > tot:
            return u.inv(tid, "bad_input")
        opn = tot - rc
        return {
            "task_id": tid,
            "status": "valid",
            "obj_tot": tot,
            "obj_open": opn,
            "clr_ok": opn == 0,
        }

    def fn_render_tlk_met(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["rep_sec"], 0, 14400)
        ts = u.int_in(d["tot_sec"], 1, 14400)
        ms = u.int_in(d["mon_sec"], 0, 14400)
        qc = u.int_in(d["qst_cnt"], 0, 500)
        if None in (rs, ts, ms, qc) or rs > ts or ms > rs:
            return u.inv(tid, "bad_input")
        bps = u.div_he(rs * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "talk_bps": bps,
            "lst_sec": ts - rs,
            "bal_ok": bps <= 5500 and ms <= 150 and qc >= 8,
        }

    def fn_render_cmp_ord(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["ev_tot"], 1, 50000)
        oo = u.int_in(d["ord_ok"], 0, 50000)
        ic = u.int_in(d["inv_cnt"], 0, 50000)
        cc = u.int_in(d["conv_cnt"], 0, 50000)
        if None in (et, oo, ic, cc) or oo > et or cc > et:
            return u.inv(tid, "bad_input")
        gap = et - oo
        cbps = u.div_he(cc * 10000, et)
        return {
            "task_id": tid,
            "status": "valid",
            "ord_gap": gap,
            "conv_bps": cbps,
            "mono_ok": gap == 0 and ic == 0,
        }

    RENDER_FNS = {
        "cpq-quote-discount-check": fn_render_cpq_dsc,
        "cx-abm-tier-score-cap-check": fn_render_abm_cap,
        "cx-call-objection-tagger": fn_render_obj_tag,
        "cx-call-talk-listen-metrics": fn_render_tlk_met,
        "cx-campaign-status-ts-order": fn_render_cmp_ord,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "rmp_tcv": "cx-cpq-ramp-acv-tcv-math",
        "rnw_cap": "cx-cpq-renewal-cap-term-check",
        "sku_dep": "cx-cpq-sku-prereq-dep-check",
        "usg_min": "cx-cpq-usage-tier-min-commit",
        "api_qta": "cx-crm-api-storage-quota",
    }

    def fn_render_rmp_tcv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        y1 = u.int_in(d["y1_cts"], 1, 10**9)
        y2 = u.int_in(d["y2_cts"], 1, 10**9)
        y3 = u.int_in(d["y3_cts"], 1, 10**9)
        tr = u.int_in(d["tcv_rpt"], 1, 3 * 10**9)
        if None in (y1, y2, y3, tr):
            return u.inv(tid, "bad_input")
        tcv = y1 + y2 + y3
        acv = u.div_he(tcv, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "tcv_cts": tcv,
            "acv_cts": acv,
            "end_arr": y3,
            "tie_ok": tcv == tr and y1 <= y2 <= y3,
        }

    def fn_render_rnw_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cur_cts"], 100, 10**9)
        nw = u.int_in(d["new_cts"], 100, 10**9)
        cb = u.int_in(d["cap_bps"], 0, 2000)
        ty = u.int_in(d["term_yr"], 1, 10)
        if None in (cc, nw, cb, ty):
            return u.inv(tid, "bad_input")
        max_nw = u.div_he(cc * (10000 + cb), 10000)
        uplift = u.div_he((nw - cc) * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "max_cts": max_nw,
            "up_bps": uplift,
            "cap_ok": nw <= max_nw and cb <= 500,
        }

    def fn_render_sku_dep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["sku_cnt"], 1, 500)
        rq = u.int_in(d["req_cnt"], 0, 500)
        mt = u.int_in(d["met_cnt"], 0, 500)
        bk = u.int_in(d["blk_cnt"], 0, 500)
        if None in (sk, rq, mt, bk) or mt > rq:
            return u.inv(tid, "bad_input")
        un = rq - mt
        return {
            "task_id": tid,
            "status": "valid",
            "unmet": un,
            "dep_ok": un == 0 and bk == 0,
        }

    def fn_render_usg_min(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uq = u.int_in(d["use_qty"], 0, 10**6)
        mq = u.int_in(d["min_qty"], 1, 10**6)
        uc = u.int_in(d["unit_ct"], 1, 10**5)
        oc = u.int_in(d["ovr_ct"], 1, 10**5)
        if None in (uq, mq, uc, oc):
            return u.inv(tid, "bad_input")
        ovr = max(0, uq - mq)
        tot = mq * uc + ovr * oc
        return {
            "task_id": tid,
            "status": "valid",
            "ovr_qty": ovr,
            "bill_cts": tot,
            "has_ovr": ovr > 0,
        }

    def fn_render_api_qta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ud = u.int_in(d["use_day"], 1, 10**7)
        rq = u.int_in(d["rem_qty"], 0, 10**9)
        lq = u.int_in(d["lim_qty"], 1, 10**9)
        hd = u.int_in(d["hor_day"], 1, 365)
        if None in (ud, rq, lq, hd) or rq > lq:
            return u.inv(tid, "bad_input")
        days = rq // ud
        ubps = u.div_he((lq - rq) * 10000, lq)
        return {
            "task_id": tid,
            "status": "valid",
            "days_left": days,
            "use_bps": ubps,
            "qta_ok": days >= hd,
        }

    RENDER_FNS = {
        "cx-cpq-ramp-acv-tcv-math": fn_render_rmp_tcv,
        "cx-cpq-renewal-cap-term-check": fn_render_rnw_cap,
        "cx-cpq-sku-prereq-dep-check": fn_render_sku_dep,
        "cx-cpq-usage-tier-min-commit": fn_render_usg_min,
        "cx-crm-api-storage-quota": fn_render_api_qta,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "arr_aud": "cx-crm-arr-edit-audit-log",
        "val_dif": "cx-crm-validation-rule-diff",
        "dup_opp": "cx-dup-open-opp-collision",
        "fc_mape": "cx-forecast-accuracy-mape-calc",
        "pip_wtr": "cx-pipeline-waterfall-bridge",
    }

    def fn_render_arr_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["ed_tot"], 1, 10000)
        pc = u.int_in(d["post_cnt"], 0, 10000)
        ac = u.int_in(d["app_cnt"], 0, 10000)
        dc = u.int_in(d["del_cts"], -10**9, 10**9)
        if None in (et, pc, ac, dc) or pc > et or ac > pc:
            return u.inv(tid, "bad_input")
        un = pc - ac
        return {
            "task_id": tid,
            "status": "valid",
            "unapp_cnt": un,
            "abs_del": abs(dc),
            "aud_ok": un == 0,
        }

    def fn_render_val_dif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        def _parse_rules(raw):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return None
            s = raw.strip()
            if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return None
            out = {}
            for part in s.split(";"):
                item = part.strip()
                if not item:
                    return None
                cols = item.split("|")
                if len(cols) != 3:
                    return None
                nm = cols[0].strip()
                act_s = cols[1].strip()
                exp_s = cols[2].strip()
                if not nm or nm in out or len(nm) > 64:
                    return None
                if any(not (c.isalnum() or c in "_.-") for c in nm):
                    return None
                if act_s == "active=true":
                    act = True
                elif act_s == "active=false":
                    act = False
                else:
                    return None
                if not exp_s.startswith("expr=") or not exp_s[5:].strip():
                    return None
                out[nm] = (act, exp_s[5:].strip())
            return out if out else None
        sbx = _parse_rules(d["sbx_rules"])
        prd = _parse_rules(d["prd_rules"])
        if sbx is None or prd is None:
            return u.inv(tid, "bad_input")
        added = sorted(k for k in sbx if k not in prd)
        removed = sorted(k for k in prd if k not in sbx)
        changed = sorted(k for k in sbx if k in prd and sbx[k] != prd[k])
        brk = 0
        for k in removed:
            if prd[k][0]:
                brk += 1
        for k in changed:
            p_act, p_exp = prd[k]
            s_act, s_exp = sbx[k]
            if p_act and ((not s_act) or (s_exp != p_exp)):
                brk += 1
        return {
            "task_id": tid,
            "status": "valid",
            "added_rules": added,
            "removed_rules": removed,
            "changed_rules": changed,
            "breaking_cnt": brk,
            "dep_ok": brk == 0,
        }

    def fn_render_dup_opp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["opp_tot"], 1, 50000)
        cc = u.int_in(d["col_cnt"], 0, 50000)
        oc = u.int_in(d["ovl_cts"], 0, 10**9)
        rc = u.int_in(d["res_cnt"], 0, 50000)
        if None in (ot, cc, oc, rc) or cc > ot or rc > cc:
            return u.inv(tid, "bad_input")
        opn = cc - rc
        return {
            "task_id": tid,
            "status": "valid",
            "open_col": opn,
            "dup_ok": opn == 0 and oc == 0,
        }

    def fn_render_fc_mape(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fc_cts"], 0, 10**9)
        ac = u.int_in(d["act_cts"], 1, 10**9)
        tb = u.int_in(d["tol_bps"], 0, 5000)
        wc = u.int_in(d["wk_cnt"], 1, 52)
        if None in (fc, ac, tb, wc):
            return u.inv(tid, "bad_input")
        gap = abs(fc - ac)
        mbps = u.div_he(gap * 10000, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_cts": gap,
            "mape_bps": mbps,
            "acc_ok": mbps <= tb,
        }

    def fn_render_pip_wtr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["beg_cts"], 0, 10**9)
        ad = u.int_in(d["add_cts"], 0, 10**9)
        wn = u.int_in(d["won_cts"], 0, 10**9)
        en = u.int_in(d["end_cts"], 0, 2 * 10**9)
        if None in (bg, ad, wn, en):
            return u.inv(tid, "bad_input")
        lost = bg + ad - wn - en
        return {
            "task_id": tid,
            "status": "valid",
            "lost_cts": lost,
            "net_chg": en - bg,
            "bal_ok": lost >= 0,
        }

    RENDER_FNS = {
        "cx-crm-arr-edit-audit-log": fn_render_arr_aud,
        "cx-crm-validation-rule-diff": fn_render_val_dif,
        "cx-dup-open-opp-collision": fn_render_dup_opp,
        "cx-forecast-accuracy-mape-calc": fn_render_fc_mape,
        "cx-pipeline-waterfall-bridge": fn_render_pip_wtr,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "poc_opt": "cx-poc-optout-deadline-calc",
        "ote_tie": "cx-quota-ote-overassign-tie",
        "qta_rel": "cx-quota-relief-exception-tie",
        "vat_ent": "cx-quote-vat-entity-check",
        "ref_cld": "cx-ref-call-match-cooldown",
    }

    def fn_render_poc_opt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sd = u.int_in(d["str_day"], 1, 50000)
        pd = u.int_in(d["pil_day"], 1, 365)
        nd = u.int_in(d["ntc_day"], 1, 180)
        cd = u.int_in(d["cur_day"], 1, 60000)
        if None in (sd, pd, nd, cd) or nd >= pd:
            return u.inv(tid, "bad_input")
        dl = sd + pd - nd
        rem = max(0, dl - cd)
        return {
            "task_id": tid,
            "status": "valid",
            "dl_day": dl,
            "days_rem": rem,
            "can_opt": cd <= dl,
        }

    def fn_render_ote_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["ote_cts"], 1000, 10**8)
        qc = u.int_in(d["qta_cts"], 1000, 10**9)
        pc = u.int_in(d["pln_cts"], 1000, 10**9)
        ac = u.int_in(d["asg_cts"], 1000, 10**9)
        if None in (oc, qc, pc, ac):
            return u.inv(tid, "bad_input")
        rat_bps = u.div_he(qc * 100, oc)
        buf_bps = u.div_he((ac - pc) * 10000, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "rat_x100": rat_bps,
            "buf_bps": buf_bps,
            "plan_ok": 400 <= rat_bps <= 600 and buf_bps >= 1000,
        }

    def fn_render_qta_rel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qc = u.int_in(d["qta_cts"], 1000, 10**9)
        td = u.int_in(d["tot_day"], 1, 366)
        ld = u.int_in(d["lve_day"], 0, 366)
        ar = u.int_in(d["adj_rpt"], 0, 10**9)
        if None in (qc, td, ld, ar) or ld > td:
            return u.inv(tid, "bad_input")
        adj = u.div_he(qc * (td - ld), td)
        return {
            "task_id": tid,
            "status": "valid",
            "adj_cts": adj,
            "rel_cts": qc - adj,
            "tie_ok": adj == ar,
        }

    def fn_render_vat_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        so = u.int_in(d["sub_ok"], 0, 1)
        vo = u.int_in(d["vat_ok"], 0, 1)
        rc = u.int_in(d["rev_chg"], 0, 1)
        tb = u.int_in(d["tax_bps"], 0, 3000)
        if None in (so, vo, rc, tb):
            return u.inv(tid, "bad_input")
        eff = 0 if rc == 1 else tb
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": eff,
            "ent_ok": so == 1 and vo == 1 and (rc == 0 or tb == 0),
        }

    def fn_render_ref_cld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["last_day"], 1, 50000)
        cd = u.int_in(d["cur_day"], 1, 60000)
        kd = u.int_in(d["cd_day"], 1, 365)
        yc = u.int_in(d["yr_cnt"], 0, 50)
        if None in (ld, cd, kd, yc) or cd < ld:
            return u.inv(tid, "bad_input")
        elap = cd - ld
        wait = max(0, kd - elap)
        return {
            "task_id": tid,
            "status": "valid",
            "elap_day": elap,
            "wait_day": wait,
            "elig_ok": wait == 0 and yc < 4,
        }

    RENDER_FNS = {
        "cx-poc-optout-deadline-calc": fn_render_poc_opt,
        "cx-quota-ote-overassign-tie": fn_render_ote_tie,
        "cx-quota-relief-exception-tie": fn_render_qta_rel,
        "cx-quote-vat-entity-check": fn_render_vat_ent,
        "cx-ref-call-match-cooldown": fn_render_ref_cld,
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
