#!/usr/bin/env python3
"""Clean-room independent verifier for cpq-quote-discount-check."""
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

    def fn_check_cpq_dsc(tid, d, u):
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
        l = u.int_in(d["lst_cts"], 100, 10**9)
        b = u.int_in(d["dsc_bps"], 0, 9000)
        m = u.int_in(d["max_bps"], 0, 9000)
        t = u.int_in(d["term_mo"], 1, 60)
        if any(x is None for x in (l, b, m, t)):
            return u.inv(tid, "bad_input")
        tcv = rhe(l * (10000 - b), 10000)
        arr = rhe(tcv * 12, t)
        return {
            "task_id": tid,
            "status": "valid",
            "tcv_cts": tcv,
            "acv_cts": arr,
            "vp_req": not (b <= m),
        }

    def fn_check_abm_cap(tid, d, u):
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
        f = u.int_in(d["fit_pts"], 0, 100)
        i = u.int_in(d["int_pts"], 0, 100)
        r = u.int_in(d["rep_cnt"], 0, 500)
        c = u.int_in(d["cap_cnt"], 1, 500)
        if any(x is None for x in (f, i, r, c)):
            return u.inv(tid, "bad_input")
        wt = rhe(6 * f + 4 * i, 10)
        left = c - r
        return {
            "task_id": tid,
            "status": "valid",
            "abm_scr": wt,
            "cap_rem": left,
            "tier1_ok": (wt > 79) and (left > 0),
        }

    def fn_check_obj_tag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prc_cnt"], 0, 200)
        s = u.int_in(d["sec_cnt"], 0, 200)
        t = u.int_in(d["tim_cnt"], 0, 200)
        r = u.int_in(d["res_cnt"], 0, 600)
        if any(x is None for x in (p, s, t, r)):
            return u.inv(tid, "bad_input")
        all_o = sum((p, s, t))
        if r > all_o:
            return u.inv(tid, "bad_input")
        rem = all_o - r
        return {
            "task_id": tid,
            "status": "valid",
            "obj_tot": all_o,
            "obj_open": rem,
            "clr_ok": not (rem >= 1),
        }

    def fn_check_tlk_met(tid, d, u):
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
        r = u.int_in(d["rep_sec"], 0, 14400)
        t = u.int_in(d["tot_sec"], 1, 14400)
        m = u.int_in(d["mon_sec"], 0, 14400)
        q = u.int_in(d["qst_cnt"], 0, 500)
        if any(x is None for x in (r, t, m, q)) or r > t or m > r:
            return u.inv(tid, "bad_input")
        pct = rhe(r * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "talk_bps": pct,
            "lst_sec": t - r,
            "bal_ok": not (pct > 5500) and not (m > 150) and (q > 7),
        }

    def fn_check_cmp_ord(tid, d, u):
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
        e = u.int_in(d["ev_tot"], 1, 50000)
        o = u.int_in(d["ord_ok"], 0, 50000)
        i = u.int_in(d["inv_cnt"], 0, 50000)
        c = u.int_in(d["conv_cnt"], 0, 50000)
        if any(x is None for x in (e, o, i, c)) or o > e or c > e:
            return u.inv(tid, "bad_input")
        bad = e - o
        rate = rhe(c * 10000, e)
        return {
            "task_id": tid,
            "status": "valid",
            "ord_gap": bad,
            "conv_bps": rate,
            "mono_ok": (bad + i) == 0,
        }

    CHECK_FNS = {
        "cpq-quote-discount-check": fn_check_cpq_dsc,
        "cx-abm-tier-score-cap-check": fn_check_abm_cap,
        "cx-call-objection-tagger": fn_check_obj_tag,
        "cx-call-talk-listen-metrics": fn_check_tlk_met,
        "cx-campaign-status-ts-order": fn_check_cmp_ord,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "rmp_tcv": "cx-cpq-ramp-acv-tcv-math",
        "rnw_cap": "cx-cpq-renewal-cap-term-check",
        "sku_dep": "cx-cpq-sku-prereq-dep-check",
        "usg_min": "cx-cpq-usage-tier-min-commit",
        "api_qta": "cx-crm-api-storage-quota",
    }

    def fn_check_rmp_tcv(tid, d, u):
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
        a = u.int_in(d["y1_cts"], 1, 10**9)
        b = u.int_in(d["y2_cts"], 1, 10**9)
        c = u.int_in(d["y3_cts"], 1, 10**9)
        r = u.int_in(d["tcv_rpt"], 1, 3 * 10**9)
        if any(x is None for x in (a, b, c, r)):
            return u.inv(tid, "bad_input")
        tot = sum((a, b, c))
        avg = rhe(tot, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "tcv_cts": tot,
            "acv_cts": avg,
            "end_arr": c,
            "tie_ok": (tot - r == 0) and not (a > b or b > c),
        }

    def fn_check_rnw_cap(tid, d, u):
        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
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
        c = u.int_in(d["cur_cts"], 100, 10**9)
        w = u.int_in(d["new_cts"], 100, 10**9)
        p = u.int_in(d["cap_bps"], 0, 2000)
        y = u.int_in(d["term_yr"], 1, 10)
        if any(x is None for x in (c, w, p, y)):
            return u.inv(tid, "bad_input")
        lim = rhe(c * (10000 + p), 10000)
        chg = rhe((w - c) * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "max_cts": lim,
            "up_bps": chg,
            "cap_ok": not (w > lim) and not (p > 500),
        }

    def fn_check_sku_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sku_cnt"], 1, 500)
        r = u.int_in(d["req_cnt"], 0, 500)
        m = u.int_in(d["met_cnt"], 0, 500)
        b = u.int_in(d["blk_cnt"], 0, 500)
        if any(x is None for x in (s, r, m, b)) or m > r:
            return u.inv(tid, "bad_input")
        gap = r - m
        return {
            "task_id": tid,
            "status": "valid",
            "unmet": gap,
            "dep_ok": (gap + b) == 0,
        }

    def fn_check_usg_min(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["use_qty"], 0, 10**6)
        m = u.int_in(d["min_qty"], 1, 10**6)
        p = u.int_in(d["unit_ct"], 1, 10**5)
        v = u.int_in(d["ovr_ct"], 1, 10**5)
        if any(x is None for x in (q, m, p, v)):
            return u.inv(tid, "bad_input")
        ex = q - m if q > m else 0
        chg = m * p + ex * v
        return {
            "task_id": tid,
            "status": "valid",
            "ovr_qty": ex,
            "bill_cts": chg,
            "has_ovr": ex >= 1,
        }

    def fn_check_api_qta(tid, d, u):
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
        r = u.int_in(d["use_day"], 1, 10**7)
        f = u.int_in(d["rem_qty"], 0, 10**9)
        l = u.int_in(d["lim_qty"], 1, 10**9)
        h = u.int_in(d["hor_day"], 1, 365)
        if any(x is None for x in (r, f, l, h)) or f > l:
            return u.inv(tid, "bad_input")
        run, _ = divmod(f, r)
        pct = rhe((l - f) * 10000, l)
        return {
            "task_id": tid,
            "status": "valid",
            "days_left": run,
            "use_bps": pct,
            "qta_ok": not (run < h),
        }

    CHECK_FNS = {
        "cx-cpq-ramp-acv-tcv-math": fn_check_rmp_tcv,
        "cx-cpq-renewal-cap-term-check": fn_check_rnw_cap,
        "cx-cpq-sku-prereq-dep-check": fn_check_sku_dep,
        "cx-cpq-usage-tier-min-commit": fn_check_usg_min,
        "cx-crm-api-storage-quota": fn_check_api_qta,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "arr_aud": "cx-crm-arr-edit-audit-log",
        "val_dif": "cx-crm-validation-rule-diff",
        "dup_opp": "cx-dup-open-opp-collision",
        "fc_mape": "cx-forecast-accuracy-mape-calc",
        "pip_wtr": "cx-pipeline-waterfall-bridge",
    }

    def fn_check_arr_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ed_tot"], 1, 10000)
        p = u.int_in(d["post_cnt"], 0, 10000)
        a = u.int_in(d["app_cnt"], 0, 10000)
        v = u.int_in(d["del_cts"], -10**9, 10**9)
        if any(x is None for x in (e, p, a, v)) or p > e or a > p:
            return u.inv(tid, "bad_input")
        gap = p - a
        mag = -v if v < 0 else v
        return {
            "task_id": tid,
            "status": "valid",
            "unapp_cnt": gap,
            "abs_del": mag,
            "aud_ok": not (gap >= 1),
        }

    def fn_check_val_dif(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        def _decode(blob):
            if type(blob) is not str or not blob.isascii():
                return None
            if "\n" in blob or "\r" in blob:
                return None
            trimmed = blob.strip()
            if len(trimmed) < 1 or len(trimmed) > 2000:
                return None
            for ch in trimmed:
                code = ord(ch)
                if code < 32 or code == 127:
                    return None
            tbl = {}
            segs = trimmed.split(";")
            for seg in segs:
                rec = seg.strip()
                if not rec:
                    return None
                pieces = rec.split("|")
                if len(pieces) != 3:
                    return None
                rname, flag_tok, expr_tok = pieces[0].strip(), pieces[1].strip(), pieces[2].strip()
                if not rname or len(rname) > 64 or rname in tbl:
                    return None
                for ch in rname:
                    if not (ch.isalnum() or ch in "_.-"):
                        return None
                if flag_tok not in ("active=true", "active=false"):
                    return None
                is_on = flag_tok.endswith("true")
                if not expr_tok.startswith("expr="):
                    return None
                body = expr_tok[5:].strip()
                if not body:
                    return None
                tbl[rname] = (is_on, body)
            return tbl if len(tbl) >= 1 else None
        s_map = _decode(d["sbx_rules"])
        p_map = _decode(d["prd_rules"])
        if s_map is None or p_map is None:
            return u.inv(tid, "bad_input")
        s_keys = set(s_map)
        p_keys = set(p_map)
        add_l = sorted(s_keys - p_keys)
        rem_l = sorted(p_keys - s_keys)
        mod_l = sorted(k for k in (s_keys & p_keys) if s_map[k] != p_map[k])
        brk_n = sum(1 for k in rem_l if p_map[k][0])
        for k in mod_l:
            if p_map[k][0] and (not s_map[k][0] or s_map[k][1] != p_map[k][1]):
                brk_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "added_rules": add_l,
            "removed_rules": rem_l,
            "changed_rules": mod_l,
            "breaking_cnt": brk_n,
            "dep_ok": not (brk_n > 0),
        }

    def fn_check_dup_opp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["opp_tot"], 1, 50000)
        c = u.int_in(d["col_cnt"], 0, 50000)
        v = u.int_in(d["ovl_cts"], 0, 10**9)
        r = u.int_in(d["res_cnt"], 0, 50000)
        if any(x is None for x in (t, c, v, r)) or c > t or r > c:
            return u.inv(tid, "bad_input")
        rem = c - r
        return {
            "task_id": tid,
            "status": "valid",
            "open_col": rem,
            "dup_ok": (rem + v) == 0,
        }

    def fn_check_fc_mape(tid, d, u):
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
        f = u.int_in(d["fc_cts"], 0, 10**9)
        a = u.int_in(d["act_cts"], 1, 10**9)
        t = u.int_in(d["tol_bps"], 0, 5000)
        w = u.int_in(d["wk_cnt"], 1, 52)
        if any(x is None for x in (f, a, t, w)):
            return u.inv(tid, "bad_input")
        diff = f - a if f >= a else a - f
        rate = rhe(diff * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_cts": diff,
            "mape_bps": rate,
            "acc_ok": not (rate > t),
        }

    def fn_check_pip_wtr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beg_cts"], 0, 10**9)
        a = u.int_in(d["add_cts"], 0, 10**9)
        w = u.int_in(d["won_cts"], 0, 10**9)
        e = u.int_in(d["end_cts"], 0, 2 * 10**9)
        if any(x is None for x in (b, a, w, e)):
            return u.inv(tid, "bad_input")
        out = (b + a) - (w + e)
        return {
            "task_id": tid,
            "status": "valid",
            "lost_cts": out,
            "net_chg": e - b,
            "bal_ok": not (out < 0),
        }

    CHECK_FNS = {
        "cx-crm-arr-edit-audit-log": fn_check_arr_aud,
        "cx-crm-validation-rule-diff": fn_check_val_dif,
        "cx-dup-open-opp-collision": fn_check_dup_opp,
        "cx-forecast-accuracy-mape-calc": fn_check_fc_mape,
        "cx-pipeline-waterfall-bridge": fn_check_pip_wtr,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "poc_opt": "cx-poc-optout-deadline-calc",
        "ote_tie": "cx-quota-ote-overassign-tie",
        "qta_rel": "cx-quota-relief-exception-tie",
        "vat_ent": "cx-quote-vat-entity-check",
        "ref_cld": "cx-ref-call-match-cooldown",
    }

    def fn_check_poc_opt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["str_day"], 1, 50000)
        p = u.int_in(d["pil_day"], 1, 365)
        n = u.int_in(d["ntc_day"], 1, 180)
        c = u.int_in(d["cur_day"], 1, 60000)
        if any(x is None for x in (s, p, n, c)) or n >= p:
            return u.inv(tid, "bad_input")
        cut = s + (p - n)
        left = cut - c if cut > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "dl_day": cut,
            "days_rem": left,
            "can_opt": not (c > cut),
        }

    def fn_check_ote_tie(tid, d, u):
        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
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
        o = u.int_in(d["ote_cts"], 1000, 10**8)
        q = u.int_in(d["qta_cts"], 1000, 10**9)
        p = u.int_in(d["pln_cts"], 1000, 10**9)
        a = u.int_in(d["asg_cts"], 1000, 10**9)
        if any(x is None for x in (o, q, p, a)):
            return u.inv(tid, "bad_input")
        mult = rhe(q * 100, o)
        ov = rhe((a - p) * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "rat_x100": mult,
            "buf_bps": ov,
            "plan_ok": not (mult < 400 or mult > 600) and (ov > 999),
        }

    def fn_check_qta_rel(tid, d, u):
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
        q = u.int_in(d["qta_cts"], 1000, 10**9)
        t = u.int_in(d["tot_day"], 1, 366)
        l = u.int_in(d["lve_day"], 0, 366)
        r = u.int_in(d["adj_rpt"], 0, 10**9)
        if any(x is None for x in (q, t, l, r)) or l > t:
            return u.inv(tid, "bad_input")
        pror = rhe(q * (t - l), t)
        return {
            "task_id": tid,
            "status": "valid",
            "adj_cts": pror,
            "rel_cts": q - pror,
            "tie_ok": (pror - r) == 0,
        }

    def fn_check_vat_ent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sub_ok"], 0, 1)
        v = u.int_in(d["vat_ok"], 0, 1)
        r = u.int_in(d["rev_chg"], 0, 1)
        t = u.int_in(d["tax_bps"], 0, 3000)
        if any(x is None for x in (s, v, r, t)):
            return u.inv(tid, "bad_input")
        rate = t * (1 - r)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": rate,
            "ent_ok": (s + v == 2) and not (r == 1 and t >= 1),
        }

    def fn_check_ref_cld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["last_day"], 1, 50000)
        c = u.int_in(d["cur_day"], 1, 60000)
        k = u.int_in(d["cd_day"], 1, 365)
        y = u.int_in(d["yr_cnt"], 0, 50)
        if any(x is None for x in (l, c, k, y)) or c < l:
            return u.inv(tid, "bad_input")
        age = c - l
        rem = k - age if k > age else 0
        return {
            "task_id": tid,
            "status": "valid",
            "elap_day": age,
            "wait_day": rem,
            "elig_ok": not (rem >= 1) and (y <= 3),
        }

    CHECK_FNS = {
        "cx-poc-optout-deadline-calc": fn_check_poc_opt,
        "cx-quota-ote-overassign-tie": fn_check_ote_tie,
        "cx-quota-relief-exception-tie": fn_check_qta_rel,
        "cx-quote-vat-entity-check": fn_check_vat_ent,
        "cx-ref-call-match-cooldown": fn_check_ref_cld,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Sales quote line items + approval matrix to exact ACV & approver JSON": "cpq-quote-discount-check",
  "Target ABM account list + intent/fit features to Tier 1/2/3 rep quota caps": "cx-abm-tier-score-cap-check",
  "Recorded sales call transcripts to Price/Security/Timing/StatusQuo objection": "cx-call-objection-tagger",
  "Diarized sales call transcript JSON to rep talk %, longest monologue & question#": "cx-call-talk-listen-metrics",
  "CRM Campaign Member status logs to timestamp monotonicity & funnel rollup": "cx-campaign-status-ts-order",
  "Multi-year ramped-seat CPQ quote JSON to Year-1/2/3 billing, ARR & TCV tie": "cx-cpq-ramp-acv-tcv-math",
  "Quoted renewal price-cap clauses (<=5% CPI) to deal-desk policy guardrail QA": "cx-cpq-renewal-cap-term-check",
  "CPQ quote line-item SKUs + product dependency rules to missing-prereq blocker": "cx-cpq-sku-prereq-dep-check",
  "CPQ usage-based quote + rate-card floor rules to min-commit & overage check": "cx-cpq-usage-tier-min-commit",
  "CRM daily API calls & object row-count logs to 90-day quota exhaustion forecast": "cx-crm-api-storage-quota",
  "CRM Opportunity Amount/ARR field audit history to unapproved post-close edits": "cx-crm-arr-edit-audit-log",
  "CRM sandbox vs production validation-rule metadata XML/JSON to deployment diff": "cx-crm-validation-rule-diff",
  "Active CRM opportunities table to same-account & same-product collision audit": "cx-dup-open-opp-collision",
  "Weekly rep/manager Commit snapshots vs actual quarter-end closed ARR to MAPE": "cx-forecast-accuracy-mape-calc",
  "Start-of-quarter vs end-of-quarter CRM opp snapshots to pipeline waterfall": "cx-pipeline-waterfall-bridge",
  "Paid-pilot / opt-out order form terms to exact cancellation notice ISO date": "cx-poc-optout-deadline-calc",
  "Rep OTE, quota assignments & board bookings plan to 4x-6x ratio & buffer tie": "cx-quota-ote-overassign-tie",
  "Approved rep quota-relief & parental/medical leave exceptions to adjusted quota": "cx-quota-relief-exception-tie",
  "Global enterprise quote entity + billing address to selling-sub & VAT ID check": "cx-quote-vat-entity-check",
  "Prospect reference request + reference pool log to eligible customer match": "cx-ref-call-match-cooldown"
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
