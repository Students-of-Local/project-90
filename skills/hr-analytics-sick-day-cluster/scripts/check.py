#!/usr/bin/env python3
"""Clean-room independent verifier for hr-analytics-sick-day-cluster."""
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
  "hr-analytics-sick-day-cluster": "hr-analytics-sick-day-cluster",
  "hr-analytics-span-by-geo-timezone": "hr-analytics-span-by-geo-timezone",
  "hr-ben-401k-hardship-suspend-qa": "hr-ben-401k-hardship-suspend-qa",
  "hr-comp-bonus-modifier-tieout": "hr-comp-bonus-modifier-tieout",
  "hr-comp-equity-refresh-sizing": "hr-comp-equity-refresh-sizing",
  "hr-comp-merit-pool-prorate": "hr-comp-merit-pool-prorate",
  "hr-garnish-ccpa-creditor-cap": "hr-garnish-ccpa-creditor-cap",
  "hr-garnish-child-support-iwo": "hr-garnish-child-support-iwo",
  "hr-garnish-irs-levy-pub1494": "hr-garnish-irs-levy-pub1494",
  "hr-garnish-priority-waterfall": "hr-garnish-priority-waterfall",
  "hr-loop-tz-window-intersect": "hr-loop-tz-window-intersect",
  "hr-loop-work-sample-timer-audit": "hr-loop-work-sample-timer-audit",
  "hr-offer-atwill-state-lint": "hr-offer-atwill-state-lint",
  "hr-offer-bonus-proration-calc": "hr-offer-bonus-proration-calc",
  "hr-offer-equity-vesting-table": "hr-offer-equity-vesting-table",
  "hr-offer-hourly-fte-convert": "hr-offer-hourly-fte-convert",
  "hr-offer-sales-ote-ramp-math": "hr-offer-sales-ote-ramp-math",
  "hr-offer-signon-clawback-sched": "hr-offer-signon-clawback-sched",
  "hr-pto-parttime-holiday-prorate": "hr-pto-parttime-holiday-prorate",
  "hr-pto-tenure-tier-stepup": "hr-pto-tenure-tier-stepup"
}
REQ_FIELDS = {
  "hr-analytics-sick-day-cluster": [
    "sick_days",
    "mon_fri",
    "pre_hol"
  ],
  "hr-analytics-span-by-geo-timezone": [
    "reports",
    "far_tz",
    "max_gap_hr"
  ],
  "hr-ben-401k-hardship-suspend-qa": [
    "hardships",
    "susp_viol",
    "post_def"
  ],
  "hr-comp-bonus-modifier-tieout": [
    "target_usd",
    "co_pct",
    "ind_pct"
  ],
  "hr-comp-equity-refresh-sizing": [
    "target_rsu",
    "unvest_rsu",
    "perf_pct"
  ],
  "hr-comp-merit-pool-prorate": [
    "base_usd",
    "merit_bps",
    "days_emp"
  ],
  "hr-garnish-ccpa-creditor-cap": [
    "disp_cts",
    "min_w_cts",
    "writ_cts"
  ],
  "hr-garnish-child-support-iwo": [
    "disp_cts",
    "cap_pct",
    "iwo_cts"
  ],
  "hr-garnish-irs-levy-pub1494": [
    "net_cts",
    "exmp_cts",
    "levy_cts"
  ],
  "hr-garnish-priority-waterfall": [
    "cap_cts",
    "prio1_cts",
    "prio2_cts"
  ],
  "hr-loop-tz-window-intersect": [
    "start_hr",
    "end_hr",
    "slot_min"
  ],
  "hr-loop-work-sample-timer-audit": [
    "base_min",
    "ada_mult",
    "used_min"
  ],
  "hr-offer-atwill-state-lint": [
    "is_mt",
    "atwill_cls",
    "arb_optout"
  ],
  "hr-offer-bonus-proration-calc": [
    "sal_usd",
    "tgt_pct",
    "days_fy"
  ],
  "hr-offer-equity-vesting-table": [
    "shares",
    "cliff_mo",
    "total_mo"
  ],
  "hr-offer-hourly-fte-convert": [
    "hr_cts",
    "wk_hrs",
    "fte_pct"
  ],
  "hr-offer-sales-ote-ramp-math": [
    "base_usd",
    "ote_usd",
    "ramp_mo"
  ],
  "hr-offer-signon-clawback-sched": [
    "bonus_usd",
    "term_mo",
    "served_mo"
  ],
  "hr-pto-parttime-holiday-prorate": [
    "fte_pct",
    "hol_days",
    "std_hrs"
  ],
  "hr-pto-tenure-tier-stepup": [
    "years_ten",
    "base_hrs",
    "pay_pds"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-analytics-sick-day-cluster": [
    "mon_fri",
    "pre_hol",
    "sick_days"
  ],
  "hr-analytics-span-by-geo-timezone": [
    "far_tz",
    "max_gap_hr",
    "reports"
  ],
  "hr-ben-401k-hardship-suspend-qa": [
    "hardships",
    "post_def",
    "susp_viol"
  ],
  "hr-comp-bonus-modifier-tieout": [
    "co_pct",
    "ind_pct",
    "target_usd"
  ],
  "hr-comp-equity-refresh-sizing": [
    "perf_pct",
    "target_rsu",
    "unvest_rsu"
  ],
  "hr-comp-merit-pool-prorate": [
    "base_usd",
    "days_emp",
    "merit_bps"
  ],
  "hr-garnish-ccpa-creditor-cap": [
    "disp_cts",
    "min_w_cts",
    "writ_cts"
  ],
  "hr-garnish-child-support-iwo": [
    "cap_pct",
    "disp_cts",
    "iwo_cts"
  ],
  "hr-garnish-irs-levy-pub1494": [
    "exmp_cts",
    "levy_cts",
    "net_cts"
  ],
  "hr-garnish-priority-waterfall": [
    "cap_cts",
    "prio1_cts",
    "prio2_cts"
  ],
  "hr-loop-tz-window-intersect": [
    "end_hr",
    "slot_min",
    "start_hr"
  ],
  "hr-loop-work-sample-timer-audit": [
    "ada_mult",
    "base_min",
    "used_min"
  ],
  "hr-offer-atwill-state-lint": [
    "arb_optout",
    "atwill_cls",
    "is_mt"
  ],
  "hr-offer-bonus-proration-calc": [
    "days_fy",
    "sal_usd",
    "tgt_pct"
  ],
  "hr-offer-equity-vesting-table": [
    "cliff_mo",
    "shares",
    "total_mo"
  ],
  "hr-offer-hourly-fte-convert": [
    "fte_pct",
    "hr_cts",
    "wk_hrs"
  ],
  "hr-offer-sales-ote-ramp-math": [
    "base_usd",
    "ote_usd",
    "ramp_mo"
  ],
  "hr-offer-signon-clawback-sched": [
    "bonus_usd",
    "served_mo",
    "term_mo"
  ],
  "hr-pto-parttime-holiday-prorate": [
    "fte_pct",
    "hol_days",
    "std_hrs"
  ],
  "hr-pto-tenure-tier-stepup": [
    "base_hrs",
    "pay_pds",
    "years_ten"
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

    def fn_check_sick_clst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sick_days"], 1, 300)
        wkd = u.int_in(d["mon_fri"], 0, 300)
        hol = u.int_in(d["pre_hol"], 0, 300)
        if any(v is None for v in (tot, wkd, hol)) or wkd + hol > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        edg = wkd + hol
        bps = rhe(edg * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "edge_absences": edg,
            "edge_bps": bps,
            "outlier_pattern": (bps >= 6000) and (tot >= 5),
        }

    def fn_check_span_tz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["reports"], 1, 200)
        far = u.int_in(d["far_tz"], 0, 200)
        gap = u.int_in(d["max_gap_hr"], 0, 23)
        if any(v is None for v in (tot, far, gap)) or far > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        loc = tot - far
        bps = rhe(far * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "near_tz_reports": loc,
            "far_tz_bps": bps,
            "span_alert": (far >= 1) and (gap >= 6),
        }

    def fn_check_k401_hard(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["hardships"], 1, 5000)
        vio = u.int_in(d["susp_viol"], 0, 5000)
        dft = u.int_in(d["post_def"], 0, 5000)
        if any(v is None for v in (tot, vio, dft)) or vio > tot or dft > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ok_c = tot - vio
        bps = rhe(ok_c * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant_cases": ok_c,
            "compliant_bps": bps,
            "plan_qa_pass": vio == 0,
        }

    def fn_check_bonus_tie(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tgt = u.int_in(d["target_usd"], 100, 1000000)
        co = u.int_in(d["co_pct"], 0, 200)
        ind = u.int_in(d["ind_pct"], 0, 200)
        if any(v is None for v in (tgt, co, ind)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        pay = rhe(tgt * co * ind, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "final_bonus_usd": pay,
            "delta_usd": pay - tgt,
            "above_target": pay > tgt,
        }

    def fn_check_eq_refr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tgt = u.int_in(d["target_rsu"], 100, 1000000)
        unv = u.int_in(d["unvest_rsu"], 0, 1000000)
        pct = u.int_in(d["perf_pct"], 50, 200)
        if any(v is None for v in (tgt, unv, pct)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        adj = rhe(tgt * pct, 100)
        grt = adj - unv if adj > unv else 0
        return {
            "task_id": tid,
            "status": "valid",
            "adj_target_rsu": adj,
            "refresh_grant_rsu": grt,
            "needs_refresh": grt >= 1,
        }

    CHECK_FNS = {
        "hr-analytics-sick-day-cluster": fn_check_sick_clst,
        "hr-analytics-span-by-geo-timezone": fn_check_span_tz,
        "hr-ben-401k-hardship-suspend-qa": fn_check_k401_hard,
        "hr-comp-bonus-modifier-tieout": fn_check_bonus_tie,
        "hr-comp-equity-refresh-sizing": fn_check_eq_refr,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_merit_pro(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sal = u.int_in(d["base_usd"], 10000, 1000000)
        bps = u.int_in(d["merit_bps"], 0, 2000)
        dys = u.int_in(d["days_emp"], 1, 365)
        if any(v is None for v in (sal, bps, dys)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ann = rhe(sal * bps, 10000)
        pro = rhe(ann * dys, 365)
        return {
            "task_id": tid,
            "status": "valid",
            "prorated_inc_usd": pro,
            "new_base_usd": sal + pro,
        }

    def fn_check_ccpa_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pay = u.int_in(d["disp_cts"], 100, 10000000)
        minw = u.int_in(d["min_w_cts"], 500, 5000)
        ord_c = u.int_in(d["writ_cts"], 1, 10000000)
        if any(v is None for v in (pay, minw, ord_c)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        c25 = rhe(pay, 4)
        f30 = pay - minw * 30
        if f30 < 0:
            f30 = 0
        lim = c25 if c25 < f30 else f30
        ded = ord_c if ord_c < lim else lim
        return {
            "task_id": tid,
            "status": "valid",
            "ccpa_max_cents": lim,
            "withheld_cents": ded,
        }

    def fn_check_iwo_ceil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pay = u.int_in(d["disp_cts"], 100, 10000000)
        pct = u.int_in(d["cap_pct"], 50, 65)
        ord_c = u.int_in(d["iwo_cts"], 1, 10000000)
        if any(v is None for v in (pay, pct, ord_c)) or pct not in {50, 55, 60, 65}:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        lim = rhe(pay * pct, 100)
        wth = ord_c if ord_c <= lim else lim
        return {
            "task_id": tid,
            "status": "valid",
            "ccpa_ceil_cents": lim,
            "withheld_cents": wth,
            "shortfall_cents": ord_c - wth,
        }

    def fn_check_irs_levy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        net = u.int_in(d["net_cts"], 100, 10000000)
        exm = u.int_in(d["exmp_cts"], 0, 10000000)
        bal = u.int_in(d["levy_cts"], 1, 100000000)
        if any(v is None for v in (net, exm, bal)):
            return u.inv(tid, "bad_input")
        avl = net - exm if net > exm else 0
        ded = bal if bal < avl else avl
        rem = bal - ded
        return {
            "task_id": tid,
            "status": "valid",
            "levy_deduct_cents": ded,
            "rem_levy_cents": rem,
            "levy_satisfied": rem == 0,
        }

    def fn_check_writ_wat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lim = u.int_in(d["cap_cts"], 0, 10000000)
        w1 = u.int_in(d["prio1_cts"], 0, 10000000)
        w2 = u.int_in(d["prio2_cts"], 0, 10000000)
        if any(v is None for v in (lim, w1, w2)):
            return u.inv(tid, "bad_input")
        a1 = w1 if w1 <= lim else lim
        left = lim - a1
        a2 = w2 if w2 <= left else left
        return {
            "task_id": tid,
            "status": "valid",
            "prio1_paid_cents": a1,
            "prio2_paid_cents": a2,
            "unused_cap_cents": left - a2,
        }

    CHECK_FNS = {
        "hr-comp-merit-pool-prorate": fn_check_merit_pro,
        "hr-garnish-ccpa-creditor-cap": fn_check_ccpa_cap,
        "hr-garnish-child-support-iwo": fn_check_iwo_ceil,
        "hr-garnish-irs-levy-pub1494": fn_check_irs_levy,
        "hr-garnish-priority-waterfall": fn_check_writ_wat,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_loop_tz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        st = u.int_in(d["start_hr"], 0, 23)
        en = u.int_in(d["end_hr"], 1, 24)
        dur = u.int_in(d["slot_min"], 15, 180)
        if any(v is None for v in (st, en, dur)) or en <= st:
            return u.inv(tid, "bad_input")
        mins = (en - st) * 60
        cnt = mins // dur
        return {
            "task_id": tid,
            "status": "valid",
            "window_min": mins,
            "valid_slots": cnt,
            "loop_schedulable": cnt >= 3,
        }

    def fn_check_ws_timer(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bas = u.int_in(d["base_min"], 15, 300)
        mul = u.int_in(d["ada_mult"], 100, 250)
        usd = u.int_in(d["used_min"], 1, 750)
        if any(v is None for v in (bas, mul, usd)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        cap = rhe(bas * mul, 100)
        mrg = cap - usd
        return {
            "task_id": tid,
            "status": "valid",
            "allowed_min": cap,
            "margin_min": mrg,
            "within_ada_limit": mrg >= 0,
        }

    def fn_check_atwill_ln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        m_f = u.int_in(d["is_mt"], 0, 1)
        a_f = u.int_in(d["atwill_cls"], 0, 1)
        o_f = u.int_in(d["arb_optout"], 0, 1)
        if any(v is None for v in (m_f, a_f, o_f)):
            return u.inv(tid, "bad_input")
        clash = (m_f == 1) and (a_f == 1)
        return {
            "task_id": tid,
            "status": "valid",
            "montana_conflict": clash,
            "offer_compliant": (not clash) and (o_f == 1),
        }

    def fn_check_bonus_pro(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sal = u.int_in(d["sal_usd"], 20000, 1000000)
        pct = u.int_in(d["tgt_pct"], 1, 100)
        dys = u.int_in(d["days_fy"], 1, 365)
        if any(v is None for v in (sal, pct, dys)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ann = rhe(sal * pct, 100)
        pro = rhe(ann * dys, 365)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_target_usd": ann,
            "fy1_prorated_usd": pro,
        }

    def fn_check_eq_vest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["shares"], 48, 10000000)
        clf = u.int_in(d["cliff_mo"], 0, 24)
        mos = u.int_in(d["total_mo"], 12, 60)
        if any(v is None for v in (tot, clf, mos)) or clf >= mos:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        c_sh = rhe(tot * clf, mos)
        left_m = mos - clf
        m_sh = (tot - c_sh) // left_m
        return {
            "task_id": tid,
            "status": "valid",
            "cliff_shares": c_sh,
            "monthly_shares": m_sh,
            "rem_months": left_m,
        }

    CHECK_FNS = {
        "hr-loop-tz-window-intersect": fn_check_loop_tz,
        "hr-loop-work-sample-timer-audit": fn_check_ws_timer,
        "hr-offer-atwill-state-lint": fn_check_atwill_ln,
        "hr-offer-bonus-proration-calc": fn_check_bonus_pro,
        "hr-offer-equity-vesting-table": fn_check_eq_vest,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_fte_conv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rat = u.int_in(d["hr_cts"], 725, 50000)
        hrs = u.int_in(d["wk_hrs"], 10, 60)
        fte = u.int_in(d["fte_pct"], 25, 100)
        if any(v is None for v in (rat, hrs, fte)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        pay = rhe(rat * hrs * 52, 100)
        eqv = rhe(pay * 100, fte)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_pay_usd": pay,
            "fte100_equiv_usd": eqv,
        }

    def fn_check_ote_ramp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bas = u.int_in(d["base_usd"], 30000, 500000)
        ote = u.int_in(d["ote_usd"], 30000, 1000000)
        rmp = u.int_in(d["ramp_mo"], 1, 6)
        if any(v is None for v in (bas, ote, rmp)) or ote < bas:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        vr = ote - bas
        drw = rhe(vr * rmp, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "variable_usd": vr,
            "ramp_draw_usd": drw,
            "guaranteed_yr1_usd": bas + drw,
        }

    def fn_check_sign_clw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        amt = u.int_in(d["bonus_usd"], 500, 500000)
        trm = u.int_in(d["term_mo"], 6, 36)
        srv = u.int_in(d["served_mo"], 0, 36)
        if any(v is None for v in (amt, trm, srv)) or srv > trm:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        left = trm - srv
        owe = rhe(amt * left, trm)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_mo": left,
            "clawback_usd": owe,
            "fully_earned": left == 0,
        }

    def fn_check_pto_hol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        fte = u.int_in(d["fte_pct"], 10, 100)
        dys = u.int_in(d["hol_days"], 1, 25)
        day_h = u.int_in(d["std_hrs"], 6, 12)
        if any(v is None for v in (fte, dys, day_h)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ann10 = rhe(fte * dys * day_h, 10)
        one10 = rhe(fte * day_h, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_hol_hrs10": ann10,
            "per_hol_hrs10": one10,
        }

    def fn_check_pto_tier(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        yrs = u.int_in(d["years_ten"], 0, 50)
        bas = u.int_in(d["base_hrs"], 40, 240)
        pds = u.int_in(d["pay_pds"], 12, 52)
        if any(v is None for v in (yrs, bas, pds)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        if yrs >= 5:
            add = 40
        elif yrs >= 3:
            add = 24
        else:
            add = 0
        tot = bas + add
        acc = rhe(tot * 100, pds)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_pto_hrs": tot,
            "accrual_pd_h100": acc,
        }

    CHECK_FNS = {
        "hr-offer-hourly-fte-convert": fn_check_fte_conv,
        "hr-offer-sales-ote-ramp-math": fn_check_ote_ramp,
        "hr-offer-signon-clawback-sched": fn_check_sign_clw,
        "hr-pto-parttime-holiday-prorate": fn_check_pto_hol,
        "hr-pto-tenure-tier-stepup": fn_check_pto_tier,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Employee Mon/Fri & pre-holiday absence logs to pattern outlier stats": "hr-analytics-sick-day-cluster",
  "Manager & direct-report IANA timezones to >5hr timezone-gap span audit": "hr-analytics-span-by-geo-timezone",
  "401(k) hardship distribution log + payroll deferral feed to rules QA": "hr-ben-401k-hardship-suspend-qa",
  "Company KPI score + individual rating + target bonus to final bonus pool": "hr-comp-bonus-modifier-tieout",
  "Unvested RSU overhang + performance rating + level target to refresh": "hr-comp-equity-refresh-sizing",
  "Merit review ratings + hire dates + dept budget % to salary matrix tie": "hr-comp-merit-pool-prorate",
  "Payroll disposable earnings + creditor writ to CCPA 25% / 30x floor math": "hr-garnish-ccpa-creditor-cap",
  "Child-support IWO orders + disposable pay to 50/55/60/65% CCPA ceiling": "hr-garnish-child-support-iwo",
  "IRS Form 668-W tax levy + filing status/exemptions to Pub 1494 deduction": "hr-garnish-irs-levy-pub1494",
  "Multiple active writs (tax levy, IWO, Ch13, creditor) to priority split": "hr-garnish-priority-waterfall",
  "Multi-timezone panelist calendars + candidate hours to valid loop slots": "hr-loop-tz-window-intersect",
  "Live coding/work-sample session logs to duration, pause & ADA audit": "hr-loop-work-sample-timer-audit",
  "US offer letter text + work state to Montana/at-will & arbitration lint": "hr-offer-atwill-state-lint",
  "Hire date + annual target bonus % + fiscal year to FY1 prorated payout": "hr-offer-bonus-proration-calc",
  "RSU/option grant shares, cliff & vest cadence to 48-mo share ledger": "hr-offer-equity-vesting-table",
  "Hourly wage, weekly schedule & FTE % to annualized comp parity check": "hr-offer-hourly-fte-convert",
  "Sales AE offer base, OTE & ramp draw to first-year payout schedule": "hr-offer-sales-ote-ramp-math",
  "Sign-on bonus + retention term to monthly/cliff repayment table JSON": "hr-offer-signon-clawback-sched",
  "Part-time FTE % + company holiday calendar to prorated paid holiday hrs": "hr-pto-parttime-holiday-prorate",
  "Employee hire-date anniversary + accrual tiers to period PTO grant": "hr-pto-tenure-tier-stepup"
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
