#!/usr/bin/env python3
"""Deterministic renderer for hr-analytics-sick-day-cluster."""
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

    def fn_render_sick_clst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sd = u.int_in(d["sick_days"], 1, 300)
        mf = u.int_in(d["mon_fri"], 0, 300)
        ph = u.int_in(d["pre_hol"], 0, 300)
        if None in (sd, mf, ph) or mf + ph > sd:
            return u.inv(tid, "bad_input")
        edge_days = mf + ph
        edge_bps = u.div_he(edge_days * 10000, sd)
        return {
            "task_id": tid,
            "status": "valid",
            "edge_absences": edge_days,
            "edge_bps": edge_bps,
            "outlier_pattern": edge_bps >= 6000 and sd >= 5,
        }

    def fn_render_span_tz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rp = u.int_in(d["reports"], 1, 200)
        ft = u.int_in(d["far_tz"], 0, 200)
        mg = u.int_in(d["max_gap_hr"], 0, 23)
        if None in (rp, ft, mg) or ft > rp:
            return u.inv(tid, "bad_input")
        near_tz = rp - ft
        far_bps = u.div_he(ft * 10000, rp)
        return {
            "task_id": tid,
            "status": "valid",
            "near_tz_reports": near_tz,
            "far_tz_bps": far_bps,
            "span_alert": ft > 0 and mg > 5,
        }

    def fn_render_k401_hard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hs = u.int_in(d["hardships"], 1, 5000)
        sv = u.int_in(d["susp_viol"], 0, 5000)
        pd = u.int_in(d["post_def"], 0, 5000)
        if None in (hs, sv, pd) or sv > hs or pd > hs:
            return u.inv(tid, "bad_input")
        clean = hs - sv
        clean_bps = u.div_he(clean * 10000, hs)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant_cases": clean,
            "compliant_bps": clean_bps,
            "plan_qa_pass": sv == 0,
        }

    def fn_render_bonus_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tu = u.int_in(d["target_usd"], 100, 1000000)
        cp = u.int_in(d["co_pct"], 0, 200)
        ip = u.int_in(d["ind_pct"], 0, 200)
        if None in (tu, cp, ip):
            return u.inv(tid, "bad_input")
        final_usd = u.div_he(tu * cp * ip, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "final_bonus_usd": final_usd,
            "delta_usd": final_usd - tu,
            "above_target": final_usd > tu,
        }

    def fn_render_eq_refr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tr = u.int_in(d["target_rsu"], 100, 1000000)
        ur = u.int_in(d["unvest_rsu"], 0, 1000000)
        pp = u.int_in(d["perf_pct"], 50, 200)
        if None in (tr, ur, pp):
            return u.inv(tid, "bad_input")
        adj_tgt = u.div_he(tr * pp, 100)
        refresh = max(0, adj_tgt - ur)
        return {
            "task_id": tid,
            "status": "valid",
            "adj_target_rsu": adj_tgt,
            "refresh_grant_rsu": refresh,
            "needs_refresh": refresh > 0,
        }

    RENDER_FNS = {
        "hr-analytics-sick-day-cluster": fn_render_sick_clst,
        "hr-analytics-span-by-geo-timezone": fn_render_span_tz,
        "hr-ben-401k-hardship-suspend-qa": fn_render_k401_hard,
        "hr-comp-bonus-modifier-tieout": fn_render_bonus_tie,
        "hr-comp-equity-refresh-sizing": fn_render_eq_refr,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_merit_pro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bu = u.int_in(d["base_usd"], 10000, 1000000)
        mb = u.int_in(d["merit_bps"], 0, 2000)
        de = u.int_in(d["days_emp"], 1, 365)
        if None in (bu, mb, de):
            return u.inv(tid, "bad_input")
        full_inc = u.div_he(bu * mb, 10000)
        pro_inc = u.div_he(full_inc * de, 365)
        return {
            "task_id": tid,
            "status": "valid",
            "prorated_inc_usd": pro_inc,
            "new_base_usd": bu + pro_inc,
        }

    def fn_render_ccpa_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dp = u.int_in(d["disp_cts"], 100, 10000000)
        mw = u.int_in(d["min_w_cts"], 500, 5000)
        wr = u.int_in(d["writ_cts"], 1, 10000000)
        if None in (dp, mw, wr):
            return u.inv(tid, "bad_input")
        cap_25 = u.div_he(dp, 4)
        floor_30 = max(0, dp - mw * 30)
        max_ded = min(cap_25, floor_30)
        withheld = min(wr, max_ded)
        return {
            "task_id": tid,
            "status": "valid",
            "ccpa_max_cents": max_ded,
            "withheld_cents": withheld,
        }

    def fn_render_iwo_ceil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dp = u.int_in(d["disp_cts"], 100, 10000000)
        cp = u.int_in(d["cap_pct"], 50, 65)
        iw = u.int_in(d["iwo_cts"], 1, 10000000)
        if None in (dp, cp, iw) or cp not in (50, 55, 60, 65):
            return u.inv(tid, "bad_input")
        ceil_cts = u.div_he(dp * cp, 100)
        paid = min(iw, ceil_cts)
        shortfall = iw - paid
        return {
            "task_id": tid,
            "status": "valid",
            "ccpa_ceil_cents": ceil_cts,
            "withheld_cents": paid,
            "shortfall_cents": shortfall,
        }

    def fn_render_irs_levy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nt = u.int_in(d["net_cts"], 100, 10000000)
        ex = u.int_in(d["exmp_cts"], 0, 10000000)
        lv = u.int_in(d["levy_cts"], 1, 100000000)
        if None in (nt, ex, lv):
            return u.inv(tid, "bad_input")
        avail = max(0, nt - ex)
        deduct = min(avail, lv)
        rem_bal = lv - deduct
        return {
            "task_id": tid,
            "status": "valid",
            "levy_deduct_cents": deduct,
            "rem_levy_cents": rem_bal,
            "levy_satisfied": rem_bal == 0,
        }

    def fn_render_writ_wat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cp = u.int_in(d["cap_cts"], 0, 10000000)
        p1 = u.int_in(d["prio1_cts"], 0, 10000000)
        p2 = u.int_in(d["prio2_cts"], 0, 10000000)
        if None in (cp, p1, p2):
            return u.inv(tid, "bad_input")
        pay1 = min(cp, p1)
        rem = cp - pay1
        pay2 = min(rem, p2)
        return {
            "task_id": tid,
            "status": "valid",
            "prio1_paid_cents": pay1,
            "prio2_paid_cents": pay2,
            "unused_cap_cents": rem - pay2,
        }

    RENDER_FNS = {
        "hr-comp-merit-pool-prorate": fn_render_merit_pro,
        "hr-garnish-ccpa-creditor-cap": fn_render_ccpa_cap,
        "hr-garnish-child-support-iwo": fn_render_iwo_ceil,
        "hr-garnish-irs-levy-pub1494": fn_render_irs_levy,
        "hr-garnish-priority-waterfall": fn_render_writ_wat,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_loop_tz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["start_hr"], 0, 23)
        eh = u.int_in(d["end_hr"], 1, 24)
        sm = u.int_in(d["slot_min"], 15, 180)
        if None in (sh, eh, sm) or eh <= sh:
            return u.inv(tid, "bad_input")
        win_min = (eh - sh) * 60
        slots = win_min // sm
        return {
            "task_id": tid,
            "status": "valid",
            "window_min": win_min,
            "valid_slots": slots,
            "loop_schedulable": slots >= 3,
        }

    def fn_render_ws_timer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bm = u.int_in(d["base_min"], 15, 300)
        am = u.int_in(d["ada_mult"], 100, 250)
        um = u.int_in(d["used_min"], 1, 750)
        if None in (bm, am, um):
            return u.inv(tid, "bad_input")
        allow_min = u.div_he(bm * am, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "allowed_min": allow_min,
            "margin_min": allow_min - um,
            "within_ada_limit": um <= allow_min,
        }

    def fn_render_atwill_ln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mt = u.int_in(d["is_mt"], 0, 1)
        aw = u.int_in(d["atwill_cls"], 0, 1)
        ao = u.int_in(d["arb_optout"], 0, 1)
        if None in (mt, aw, ao):
            return u.inv(tid, "bad_input")
        mt_conflict = mt == 1 and aw == 1
        return {
            "task_id": tid,
            "status": "valid",
            "montana_conflict": mt_conflict,
            "offer_compliant": (not mt_conflict) and ao == 1,
        }

    def fn_render_bonus_pro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sl = u.int_in(d["sal_usd"], 20000, 1000000)
        tp = u.int_in(d["tgt_pct"], 1, 100)
        df = u.int_in(d["days_fy"], 1, 365)
        if None in (sl, tp, df):
            return u.inv(tid, "bad_input")
        full_b = u.div_he(sl * tp, 100)
        fy1_b = u.div_he(full_b * df, 365)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_target_usd": full_b,
            "fy1_prorated_usd": fy1_b,
        }

    def fn_render_eq_vest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["shares"], 48, 10000000)
        cm = u.int_in(d["cliff_mo"], 0, 24)
        tm = u.int_in(d["total_mo"], 12, 60)
        if None in (sh, cm, tm) or cm >= tm:
            return u.inv(tid, "bad_input")
        cliff_sh = u.div_he(sh * cm, tm)
        rem_mo = tm - cm
        monthly_sh = (sh - cliff_sh) // rem_mo
        return {
            "task_id": tid,
            "status": "valid",
            "cliff_shares": cliff_sh,
            "monthly_shares": monthly_sh,
            "rem_months": rem_mo,
        }

    RENDER_FNS = {
        "hr-loop-tz-window-intersect": fn_render_loop_tz,
        "hr-loop-work-sample-timer-audit": fn_render_ws_timer,
        "hr-offer-atwill-state-lint": fn_render_atwill_ln,
        "hr-offer-bonus-proration-calc": fn_render_bonus_pro,
        "hr-offer-equity-vesting-table": fn_render_eq_vest,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_fte_conv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hc = u.int_in(d["hr_cts"], 725, 50000)
        wh = u.int_in(d["wk_hrs"], 10, 60)
        fp = u.int_in(d["fte_pct"], 25, 100)
        if None in (hc, wh, fp):
            return u.inv(tid, "bad_input")
        ann_usd = u.div_he(hc * wh * 52, 100)
        fte_equiv_usd = u.div_he(ann_usd * 100, fp)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_pay_usd": ann_usd,
            "fte100_equiv_usd": fte_equiv_usd,
        }

    def fn_render_ote_ramp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bu = u.int_in(d["base_usd"], 30000, 500000)
        ou = u.int_in(d["ote_usd"], 30000, 1000000)
        rm = u.int_in(d["ramp_mo"], 1, 6)
        if None in (bu, ou, rm) or ou < bu:
            return u.inv(tid, "bad_input")
        var_usd = ou - bu
        draw_usd = u.div_he(var_usd * rm, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "variable_usd": var_usd,
            "ramp_draw_usd": draw_usd,
            "guaranteed_yr1_usd": bu + draw_usd,
        }

    def fn_render_sign_clw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bu = u.int_in(d["bonus_usd"], 500, 500000)
        tm = u.int_in(d["term_mo"], 6, 36)
        sm = u.int_in(d["served_mo"], 0, 36)
        if None in (bu, tm, sm) or sm > tm:
            return u.inv(tid, "bad_input")
        rem_mo = tm - sm
        repay = u.div_he(bu * rem_mo, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_mo": rem_mo,
            "clawback_usd": repay,
            "fully_earned": rem_mo == 0,
        }

    def fn_render_pto_hol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fp = u.int_in(d["fte_pct"], 10, 100)
        hd = u.int_in(d["hol_days"], 1, 25)
        sh = u.int_in(d["std_hrs"], 6, 12)
        if None in (fp, hd, sh):
            return u.inv(tid, "bad_input")
        tot_h10 = u.div_he(fp * hd * sh, 10)
        per_hol_h10 = u.div_he(fp * sh, 10)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_hol_hrs10": tot_h10,
            "per_hol_hrs10": per_hol_h10,
        }

    def fn_render_pto_tier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        yt = u.int_in(d["years_ten"], 0, 50)
        bh = u.int_in(d["base_hrs"], 40, 240)
        pp = u.int_in(d["pay_pds"], 12, 52)
        if None in (yt, bh, pp):
            return u.inv(tid, "bad_input")
        bonus_hrs = 0 if yt < 3 else (24 if yt < 5 else 40)
        ann_hrs = bh + bonus_hrs
        per_pd_h100 = u.div_he(ann_hrs * 100, pp)
        return {
            "task_id": tid,
            "status": "valid",
            "annual_pto_hrs": ann_hrs,
            "accrual_pd_h100": per_pd_h100,
        }

    RENDER_FNS = {
        "hr-offer-hourly-fte-convert": fn_render_fte_conv,
        "hr-offer-sales-ote-ramp-math": fn_render_ote_ramp,
        "hr-offer-signon-clawback-sched": fn_render_sign_clw,
        "hr-pto-parttime-holiday-prorate": fn_render_pto_hol,
        "hr-pto-tenure-tier-stepup": fn_render_pto_tier,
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
