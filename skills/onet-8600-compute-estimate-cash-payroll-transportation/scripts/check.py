#!/usr/bin/env python3
"""Clean-room independent verifier for onet-8600-compute-estimate-cash-payroll-transportation."""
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
  "conference-track-schedule": "conference-track-schedule",
  "flight-mct-layover-check": "flight-mct-layover-check",
  "gov-trv-timeshare-points-maint-chk": "gov-trv-timeshare-points-maint-chk",
  "gov-trv-tour-crew-hotel-buyout": "gov-trv-tour-crew-hotel-buyout",
  "gov-trv-travel-ins-preex-window": "gov-trv-travel-ins-preex-window",
  "gov-trv-valet-lot-stub-reconcile": "gov-trv-valet-lot-stub-reconcile",
  "gov-trv-wellness-retreat-sched": "gov-trv-wellness-retreat-sched",
  "group-trip-fx-settle": "group-trip-fx-settle",
  "onet-8600-compute-estimate-cash-payroll-transportation": "onet-8600-compute-estimate-cash-payroll-transportation",
  "onet-8631-prepare-drawings-proposed-signal-installations": "onet-8631-prepare-drawings-proposed-signal-installations",
  "onet-8633-analyze-data-traffic-flow-accident": "onet-8633-analyze-data-traffic-flow-accident",
  "onet-8634-prepare-orders-repair-maintenance-changes": "onet-8634-prepare-orders-repair-maintenance-changes",
  "onet-8642-measure-record-speed-vehicular-traffic": "onet-8642-measure-record-speed-vehicular-traffic",
  "onet-8644-review-traffic-control-barricade-plans": "onet-8644-review-traffic-control-barricade-plans",
  "onet-8648-monitor-street-utility-projects-compliance": "onet-8648-monitor-street-utility-projects-compliance",
  "onet-8938-develop-implement-technical-project-management": "onet-8938-develop-implement-technical-project-management",
  "onet-8940-report-project-plans-progress-results": "onet-8940-report-project-plans-progress-results",
  "onet-8943-develop-proposals-include-documentation-estimates": "onet-8943-develop-proposals-include-documentation-estimates",
  "onet-9714-maintain-records-pertaining-inventory-personnel": "onet-9714-maintain-records-pertaining-inventory-personnel",
  "onet-9725-monitor-inventory-levels-requisition-purchase": "onet-9725-monitor-inventory-levels-requisition-purchase"
}
REQ_FIELDS = {
  "conference-track-schedule": [
    "talks_spec",
    "rooms_spec",
    "slots_spec"
  ],
  "flight-mct-layover-check": [
    "legs_spec",
    "mct_table"
  ],
  "gov-trv-timeshare-points-maint-chk": [
    "bal_pts",
    "stay_pts",
    "fee_usd"
  ],
  "gov-trv-tour-crew-hotel-buyout": [
    "crew_n",
    "rooms_n",
    "buy_usd"
  ],
  "gov-trv-travel-ins-preex-window": [
    "dep_day",
    "buy_day",
    "win_days"
  ],
  "gov-trv-valet-lot-stub-reconcile": [
    "stubs_n",
    "cars_n",
    "pos_n"
  ],
  "gov-trv-wellness-retreat-sched": [
    "guests_n",
    "cap_sess",
    "sess_n"
  ],
  "group-trip-fx-settle": [
    "expenses_spec",
    "fx_rates",
    "base_ccy"
  ],
  "onet-8600-compute-estimate-cash-payroll-transportation": [
    "pay_usd",
    "trn_usd",
    "buf_bps"
  ],
  "onet-8631-prepare-drawings-proposed-signal-installations": [
    "inter_n",
    "heads_n",
    "poles_n"
  ],
  "onet-8633-analyze-data-traffic-flow-accident": [
    "veh_k",
    "crash_n",
    "fatal_n"
  ],
  "onet-8634-prepare-orders-repair-maintenance-changes": [
    "orders_n",
    "urgent_n",
    "done_n"
  ],
  "onet-8642-measure-record-speed-vehicular-traffic": [
    "limit_mph",
    "meas_mph",
    "samples_n"
  ],
  "onet-8644-review-traffic-control-barricade-plans": [
    "zones_n",
    "cones_n",
    "signs_n"
  ],
  "onet-8648-monitor-street-utility-projects-compliance": [
    "sites_n",
    "pass_n",
    "cit_n"
  ],
  "onet-8938-develop-implement-technical-project-management": [
    "teams_n",
    "adopted_n",
    "milest_n"
  ],
  "onet-8940-report-project-plans-progress-results": [
    "tasks_n",
    "done_n",
    "slip_d"
  ],
  "onet-8943-develop-proposals-include-documentation-estimates": [
    "hours_n",
    "rate_usd",
    "docs_n"
  ],
  "onet-9714-maintain-records-pertaining-inventory-personnel": [
    "skus_n",
    "counted_n",
    "var_n"
  ],
  "onet-9725-monitor-inventory-levels-requisition-purchase": [
    "on_hand",
    "reord_pt",
    "par_lvl"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "conference-track-schedule": [
    "rooms_spec",
    "slots_spec",
    "talks_spec"
  ],
  "flight-mct-layover-check": [
    "legs_spec",
    "mct_table"
  ],
  "gov-trv-timeshare-points-maint-chk": [
    "bal_pts",
    "fee_usd",
    "stay_pts"
  ],
  "gov-trv-tour-crew-hotel-buyout": [
    "buy_usd",
    "crew_n",
    "rooms_n"
  ],
  "gov-trv-travel-ins-preex-window": [
    "buy_day",
    "dep_day",
    "win_days"
  ],
  "gov-trv-valet-lot-stub-reconcile": [
    "cars_n",
    "pos_n",
    "stubs_n"
  ],
  "gov-trv-wellness-retreat-sched": [
    "cap_sess",
    "guests_n",
    "sess_n"
  ],
  "group-trip-fx-settle": [
    "base_ccy",
    "expenses_spec",
    "fx_rates"
  ],
  "onet-8600-compute-estimate-cash-payroll-transportation": [
    "buf_bps",
    "pay_usd",
    "trn_usd"
  ],
  "onet-8631-prepare-drawings-proposed-signal-installations": [
    "heads_n",
    "inter_n",
    "poles_n"
  ],
  "onet-8633-analyze-data-traffic-flow-accident": [
    "crash_n",
    "fatal_n",
    "veh_k"
  ],
  "onet-8634-prepare-orders-repair-maintenance-changes": [
    "done_n",
    "orders_n",
    "urgent_n"
  ],
  "onet-8642-measure-record-speed-vehicular-traffic": [
    "limit_mph",
    "meas_mph",
    "samples_n"
  ],
  "onet-8644-review-traffic-control-barricade-plans": [
    "cones_n",
    "signs_n",
    "zones_n"
  ],
  "onet-8648-monitor-street-utility-projects-compliance": [
    "cit_n",
    "pass_n",
    "sites_n"
  ],
  "onet-8938-develop-implement-technical-project-management": [
    "adopted_n",
    "milest_n",
    "teams_n"
  ],
  "onet-8940-report-project-plans-progress-results": [
    "done_n",
    "slip_d",
    "tasks_n"
  ],
  "onet-8943-develop-proposals-include-documentation-estimates": [
    "docs_n",
    "hours_n",
    "rate_usd"
  ],
  "onet-9714-maintain-records-pertaining-inventory-personnel": [
    "counted_n",
    "skus_n",
    "var_n"
  ],
  "onet-9725-monitor-inventory-levels-requisition-purchase": [
    "on_hand",
    "par_lvl",
    "reord_pt"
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
        "ops_es": "onet-8600-compute-estimate-cash-payroll-transportation",
        "sig_dr": "onet-8631-prepare-drawings-proposed-signal-installations",
        "trf_ac": "onet-8633-analyze-data-traffic-flow-accident",
        "trf_wo": "onet-8634-prepare-orders-repair-maintenance-changes",
        "spd_rd": "onet-8642-measure-record-speed-vehicular-traffic",
    }

    def fn_check_oe(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pay_usd"], 100, 10000000)
        t = u.int_in(d["trn_usd"], 0, 5000000)
        b = u.int_in(d["buf_bps"], 0, 5000)
        if any(x is None for x in (p, t, b)):
            return u.inv(tid, "bad_input")
        sub = p + t
        tot = sub + rhe(sub * b, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_usd": sub,
            "need_usd": tot,
            "pay_heavy": t < p,
        }

    def fn_check_sd(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inter_n"], 1, 500)
        h = u.int_in(d["heads_n"], 2, 10000)
        p = u.int_in(d["poles_n"], 1, 5000)
        if any(x is None for x in (i, h, p)):
            return u.inv(tid, "bad_input")
        avg = rhe(h, i)
        return {
            "task_id": tid,
            "status": "valid",
            "heads_per": avg,
            "poles_ok": not (p < 2 * i),
        }

    def fn_check_ta(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["veh_k"], 1, 1000000)
        c = u.int_in(d["crash_n"], 0, 50000)
        f = u.int_in(d["fatal_n"], 0, 5000)
        if any(x is None for x in (v, c, f)) or f > c:
            return u.inv(tid, "bad_input")
        val = rhe(c * 100000, v)
        risk = False
        if f >= 1 or val >= 250:
            risk = True
        return {
            "task_id": tid,
            "status": "valid",
            "rate_x100": val,
            "high_risk": risk,
        }

    def fn_check_tw(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["orders_n"], 1, 10000)
        g = u.int_in(d["urgent_n"], 0, 10000)
        n = u.int_in(d["done_n"], 0, 10000)
        if any(x is None for x in (o, g, n)) or g > o or n > o:
            return u.inv(tid, "bad_input")
        rem = o - n
        bps = rhe(n * 10000, o)
        return {
            "task_id": tid,
            "status": "valid",
            "open_n": rem,
            "done_bps": bps,
            "queue_clear": not (rem > 0),
        }

    def fn_check_sr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["limit_mph"], 10, 85)
        m = u.int_in(d["meas_mph"], 1, 160)
        s = u.int_in(d["samples_n"], 1, 100000)
        if any(x is None for x in (l, m, s)):
            return u.inv(tid, "bad_input")
        ex = max(0, m - l)
        return {
            "task_id": tid,
            "status": "valid",
            "over_mph": ex,
            "speeding": ex >= 6,
        }

    CHECK_FNS = {
        "onet-8600-compute-estimate-cash-payroll-transportation": fn_check_oe,
        "onet-8631-prepare-drawings-proposed-signal-installations": fn_check_sd,
        "onet-8633-analyze-data-traffic-flow-accident": fn_check_ta,
        "onet-8634-prepare-orders-repair-maintenance-changes": fn_check_tw,
        "onet-8642-measure-record-speed-vehicular-traffic": fn_check_sr,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "bar_pl": "onet-8644-review-traffic-control-barricade-plans",
        "utl_cm": "onet-8648-monitor-street-utility-projects-compliance",
        "pm_tls": "onet-8938-develop-implement-technical-project-management",
        "prj_pr": "onet-8940-report-project-plans-progress-results",
        "prp_es": "onet-8943-develop-proposals-include-documentation-estimates",
    }

    def fn_check_bp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        z = u.int_in(d["zones_n"], 1, 200)
        c = u.int_in(d["cones_n"], 0, 10000)
        s = u.int_in(d["signs_n"], 0, 2000)
        if any(x is None for x in (z, c, s)):
            return u.inv(tid, "bad_input")
        avg = rhe(c, z)
        ok = False
        if avg >= 10 and s >= 2 * z:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "cones_per": avg,
            "plan_ok": ok,
        }

    def fn_check_uc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sites_n"], 1, 2000)
        p = u.int_in(d["pass_n"], 0, 2000)
        c = u.int_in(d["cit_n"], 0, 2000)
        if any(x is None for x in (s, p, c)) or p > s:
            return u.inv(tid, "bad_input")
        bad = s - p
        bps = rhe(p * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_n": bad,
            "pass_bps": bps,
            "compliant": not (bad > 0 or c > 0),
        }

    def fn_check_pt(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["teams_n"], 1, 500)
        a = u.int_in(d["adopted_n"], 0, 500)
        m = u.int_in(d["milest_n"], 1, 500)
        if any(x is None for x in (t, a, m)) or a > t:
            return u.inv(tid, "bad_input")
        gap = t - a
        bps = rhe(a * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": gap,
            "adopt_bps": bps,
            "rolled_out": not (gap > 0),
        }

    def fn_check_pp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tasks_n"], 1, 10000)
        n = u.int_in(d["done_n"], 0, 10000)
        s = u.int_in(d["slip_d"], 0, 365)
        if any(x is None for x in (t, n, s)) or n > t:
            return u.inv(tid, "bad_input")
        bps = rhe(n * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "left_n": t - n,
            "done_bps": bps,
            "on_sched": not (s > 0),
        }

    def fn_check_pe(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hours_n"], 1, 20000)
        r = u.int_in(d["rate_usd"], 10, 2000)
        c = u.int_in(d["docs_n"], 0, 100)
        if any(x is None for x in (h, r, c)):
            return u.inv(tid, "bad_input")
        val = r * h
        ok = False
        if c > 2 and val >= 1000:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "est_usd": val,
            "prop_ready": ok,
        }

    CHECK_FNS = {
        "onet-8644-review-traffic-control-barricade-plans": fn_check_bp,
        "onet-8648-monitor-street-utility-projects-compliance": fn_check_uc,
        "onet-8938-develop-implement-technical-project-management": fn_check_pt,
        "onet-8940-report-project-plans-progress-results": fn_check_pp,
        "onet-8943-develop-proposals-include-documentation-estimates": fn_check_pe,
    }
    return CHECK_FNS


def _init_b2():
    from datetime import datetime, timedelta

    ROUTES = {
        "inv_rc": "onet-9714-maintain-records-pertaining-inventory-personnel",
        "inv_rq": "onet-9725-monitor-inventory-levels-requisition-purchase",
        "cnf_tr": "conference-track-schedule",
        "flt_mc": "flight-mct-layover-check",
        "tms_pt": "gov-trv-timeshare-points-maint-chk",
    }

    def fn_check_ir(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["skus_n"], 1, 100000)
        c = u.int_in(d["counted_n"], 1, 100000)
        v = u.int_in(d["var_n"], 0, 100000)
        if any(x is None for x in (s, c, v)) or c > s or v > c:
            return u.inv(tid, "bad_input")
        gap = s - c
        bps = rhe((c - v) * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "uncounted": gap,
            "acc_bps": bps,
            "audit_ok": not (gap > 0 or v > 0),
        }

    def fn_check_iq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["on_hand"], 0, 100000)
        r = u.int_in(d["reord_pt"], 1, 100000)
        p = u.int_in(d["par_lvl"], 1, 200000)
        if any(x is None for x in (h, r, p)) or r > p:
            return u.inv(tid, "bad_input")
        buy = not (h > r)
        qty = max(0, p - h) if buy else 0
        return {
            "task_id": tid,
            "status": "valid",
            "order_qty": qty,
            "needs_po": buy,
        }

    def fn_check_ct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        t_raw = u.str_id(d["talks_spec"], 220)
        r_raw = u.str_id(d["rooms_spec"], 120)
        s_raw = u.str_id(d["slots_spec"], 120)
        if any(x is None for x in (t_raw, r_raw, s_raw)):
            return u.inv(tid, "bad_input")
        r_list = [r.strip() for r in r_raw.split(",") if r.strip()]
        s_list = [s.strip() for s in s_raw.split(",") if s.strip()]
        if len(r_list) == 0 or len(s_list) == 0 or len(set(r_list)) < len(r_list) or len(set(s_list)) < len(s_list):
            return u.inv(tid, "bad_spec")
        s_rank = {nm: idx for idx, nm in enumerate(s_list)}
        r_rank = {nm: idx for idx, nm in enumerate(r_list)}
        items = []
        used_ids = set()
        for rec in t_raw.split("|"):
            eq = rec.find("=")
            at = rec.find("@", eq + 1) if eq > 0 else -1
            if eq <= 0 or at <= eq + 1:
                return u.inv(tid, "bad_spec")
            code = rec[:eq].strip()
            person = rec[eq + 1:at].strip()
            avail = [x.strip() for x in rec[at + 1:].split(",") if x.strip()]
            if not code or not person or not avail or code in used_ids:
                return u.inv(tid, "bad_spec")
            for sl in avail:
                if sl not in s_rank:
                    return u.inv(tid, "unknown_slot")
            used_ids.add(code)
            uniq_av = sorted(set(avail), key=lambda z: s_rank[z])
            items.append((len(uniq_av), code, person, uniq_av))
        items.sort()
        busy_p = {}
        busy_r = {}
        grid = []
        missed = []
        for _, code, person, uniq_av in items:
            ok_slot = None
            ok_room = None
            for sl in uniq_av:
                if sl in busy_p.get(person, set()):
                    continue
                for rm in r_list:
                    if rm not in busy_r.get(sl, set()):
                        ok_slot, ok_room = sl, rm
                        break
                if ok_slot is not None:
                    break
            if ok_slot is None:
                missed.append(code)
            else:
                busy_p.setdefault(person, set()).add(ok_slot)
                busy_r.setdefault(ok_slot, set()).add(ok_room)
                grid.append({"room": ok_room, "slot": ok_slot, "speaker": person, "talk": code})
        grid.sort(key=lambda row: (s_rank[row["slot"]], r_rank[row["room"]]))
        missed.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "assignments": grid,
            "scheduled_count": len(grid),
            "unscheduled": missed,
            "conflict_free": len(missed) == 0,
        }

    def fn_check_fm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        l_txt = u.str_id(d["legs_spec"], 220)
        m_txt = u.str_id(d["mct_table"], 160)
        if l_txt is None or m_txt is None:
            return u.inv(tid, "bad_input")
        table = {}
        for row in m_txt.split("|"):
            eq = row.find("=")
            sl = row.find("/", eq + 1) if eq > 0 else -1
            if eq <= 0 or sl <= eq + 1:
                return u.inv(tid, "bad_mct")
            code = row[:eq].strip()
            if len(code) != 3 or not code.isalpha() or not code.isupper():
                return u.inv(tid, "bad_mct")
            i_min = u.csv_int(row[eq + 1:sl].strip(), 15, 360)
            d_min = u.csv_int(row[sl + 1:].strip(), 15, 360)
            if i_min is None or d_min is None:
                return u.inv(tid, "bad_mct")
            table[code] = {"I": i_min, "D": d_min}
        def to_utc_min(iso):
            if len(iso) != 21 or iso[10] != "T" or iso[13] != ":" or iso[16] not in "+-":
                return None
            day = u.parse_date(iso[0:10])
            h = u.csv_int(iso[11:13], 0, 23)
            m = u.csv_int(iso[14:16], 0, 59)
            zh = u.csv_int(iso[17:19], 0, 14)
            zm = u.csv_int(iso[19:21], 0, 59)
            if day is None or any(v is None for v in (h, m, zh, zm)):
                return None
            sgn = 1 if iso[16] == "+" else -1
            utc_dt = datetime(day.year, day.month, day.day, h, m) - timedelta(minutes=sgn * (zh * 60 + zm))
            epoch = datetime(2000, 1, 1)
            delta = utc_dt - epoch
            return delta.days * 1440 + delta.seconds // 60
        parsed = []
        for seg in l_txt.split("|"):
            cols = [c.strip() for c in seg.split(",")]
            if len(cols) != 6:
                return u.inv(tid, "bad_itinerary")
            fn, o, ds, dst, ars, kind = cols
            if not fn or len(o) != 3 or len(dst) != 3 or not o.isupper() or not dst.isupper() or kind not in ("D", "I"):
                return u.inv(tid, "bad_itinerary")
            t0 = to_utc_min(ds)
            t1 = to_utc_min(ars)
            if t0 is None or t1 is None or t1 <= t0:
                return u.inv(tid, "bad_itinerary")
            parsed.append({"o": o, "d": dst, "t0": t0, "t1": t1, "k": kind})
        if len(parsed) < 2:
            return u.inv(tid, "bad_itinerary")
        air_min = 0
        for lg in parsed:
            air_min += lg["t1"] - lg["t0"]
        out_c = []
        worst = 0
        labels = ("SAFE", "TIGHT", "HIGH")
        for idx in range(len(parsed) - 1):
            p0, p1 = parsed[idx], parsed[idx + 1]
            if p0["d"] != p1["o"]:
                return u.inv(tid, "bad_itinerary")
            hub = p0["d"]
            if hub not in table:
                return u.inv(tid, "missing_mct")
            gap = p1["t0"] - p0["t1"]
            if gap < 0:
                return u.inv(tid, "bad_itinerary")
            need = table[hub]["I"] if ("I" in (p0["k"], p1["k"])) else table[hub]["D"]
            lvl = 2 if gap < need else (1 if gap < need + 20 else 0)
            if lvl > worst:
                worst = lvl
            out_c.append({"airport": hub, "layover_min": gap, "mct_min": need, "risk": labels[lvl]})
        return {
            "task_id": tid,
            "status": "valid",
            "connections": out_c,
            "total_flight_min": air_min,
            "min_layover_min": min(c["layover_min"] for c in out_c),
            "max_risk": labels[worst],
            "all_legal": worst < 2,
        }

    def fn_check_tp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bal_pts"], 0, 1000000)
        s = u.int_in(d["stay_pts"], 1, 1000000)
        f = u.int_in(d["fee_usd"], 0, 50000)
        if any(x is None for x in (b, s, f)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rem_pts": b - s,
            "can_book": not (b < s),
            "high_fee": not (f < 1500),
        }

    CHECK_FNS = {
        "onet-9714-maintain-records-pertaining-inventory-personnel": fn_check_ir,
        "onet-9725-monitor-inventory-levels-requisition-purchase": fn_check_iq,
        "conference-track-schedule": fn_check_ct,
        "flight-mct-layover-check": fn_check_fm,
        "gov-trv-timeshare-points-maint-chk": fn_check_tp,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "tur_cr": "gov-trv-tour-crew-hotel-buyout",
        "trv_in": "gov-trv-travel-ins-preex-window",
        "val_lt": "gov-trv-valet-lot-stub-reconcile",
        "wel_rt": "gov-trv-wellness-retreat-sched",
        "grp_fx": "group-trip-fx-settle",
    }

    def fn_check_tc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["crew_n"], 1, 500)
        r = u.int_in(d["rooms_n"], 1, 500)
        b = u.int_in(d["buy_usd"], 10, 5000)
        if any(x is None for x in (c, r, b)):
            return u.inv(tid, "bad_input")
        q, rem = divmod(c, r)
        each = q + (1 if rem else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "per_room": each,
            "buyout_tot": b * c,
            "single_occ": not (r < c),
        }

    def fn_check_ti(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["dep_day"], 1, 365)
        b = u.int_in(d["buy_day"], 1, 365)
        w = u.int_in(d["win_days"], 1, 60)
        if any(x is None for x in (a, b, w)) or a > b:
            return u.inv(tid, "bad_input")
        span = b - a
        return {
            "task_id": tid,
            "status": "valid",
            "elapsed_d": span,
            "preex_ok": not (span > w),
        }

    def fn_check_vl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stubs_n"], 1, 5000)
        c = u.int_in(d["cars_n"], 0, 5000)
        p = u.int_in(d["pos_n"], 0, 5000)
        if any(x is None for x in (s, c, p)):
            return u.inv(tid, "bad_input")
        d1 = abs(s - c)
        d2 = abs(s - p)
        return {
            "task_id": tid,
            "status": "valid",
            "lot_diff": d1,
            "cash_diff": d2,
            "lot_tied": not (d1 > 0 or d2 > 0),
        }

    def fn_check_wr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["guests_n"], 1, 1000)
        c = u.int_in(d["cap_sess"], 1, 200)
        n = u.int_in(d["sess_n"], 1, 50)
        if any(x is None for x in (g, c, n)):
            return u.inv(tid, "bad_input")
        cap = n * c
        left = max(0, cap - g)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_seats": cap,
            "spare_seats": left,
            "all_fit": not (g > cap),
        }

    def fn_check_gf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        e_raw = u.str_id(d["expenses_spec"], 220)
        f_raw = u.str_id(d["fx_rates"], 120)
        base = u.str_id(d["base_ccy"], 8)
        if any(x is None for x in (e_raw, f_raw, base)) or len(base) != 3 or not base.isalpha() or not base.isupper():
            return u.inv(tid, "bad_input")
        fx = {}
        for tok in f_raw.split("|"):
            eq = tok.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_fx")
            k = tok[:eq].strip()
            v = u.csv_int(tok[eq + 1:].strip(), 1, 1000000)
            if len(k) != 3 or not k.isalpha() or not k.isupper() or v is None:
                return u.inv(tid, "bad_fx")
            fx[k] = v
        if fx.get(base) != 10000:
            return u.inv(tid, "bad_fx")
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if (b * 2 > q or (b * 2 == q and (a & 1))) else a
        ledger = {}
        grand = 0
        for seg in e_raw.split("|"):
            eq = seg.find("=")
            sl = seg.find("/", eq + 1) if eq > 0 else -1
            at = seg.find("@", sl + 1) if sl > 0 else -1
            if eq <= 0 or sl <= eq + 1 or at <= sl + 1:
                return u.inv(tid, "bad_expense")
            who_paid = seg[:eq].strip()
            raw_amt = u.csv_int(seg[eq + 1:sl].strip(), 1, 100000000)
            ccy = seg[sl + 1:at].strip()
            group = sorted({p.strip() for p in seg[at + 1:].split(",") if p.strip()})
            if not who_paid or raw_amt is None or not group or ccy not in fx:
                return u.inv(tid, "bad_expense")
            conv = rhe(raw_amt * fx[ccy], 10000)
            grand += conv
            ledger[who_paid] = ledger.get(who_paid, 0) + conv
            base_sh = conv // len(group)
            rem_sh = conv - base_sh * len(group)
            for idx, member in enumerate(group):
                share = base_sh + (1 if idx < rem_sh else 0)
                ledger[member] = ledger.get(member, 0) - share
        owe = sorted([(p, -amt) for p, amt in ledger.items() if amt < 0], key=lambda z: (-z[1], z[0]))
        recv = sorted([(p, amt) for p, amt in ledger.items() if amt > 0], key=lambda z: (-z[1], z[0]))
        owe_m = [list(x) for x in owe]
        recv_m = [list(x) for x in recv]
        txs = []
        i = j = 0
        while i < len(owe_m) and j < len(recv_m):
            mv = owe_m[i][1] if owe_m[i][1] < recv_m[j][1] else recv_m[j][1]
            txs.append({"cents": mv, "from": owe_m[i][0], "to": recv_m[j][0]})
            owe_m[i][1] -= mv
            recv_m[j][1] -= mv
            if owe_m[i][1] == 0:
                i += 1
            if recv_m[j][1] == 0:
                j += 1
        return {
            "task_id": tid,
            "status": "valid",
            "base_ccy": base,
            "total_base_cents": grand,
            "balances": [{"net_cents": ledger[k], "person": k} for k in sorted(ledger)],
            "transfers": txs,
            "transfer_count": len(txs),
        }

    CHECK_FNS = {
        "gov-trv-tour-crew-hotel-buyout": fn_check_tc,
        "gov-trv-travel-ins-preex-window": fn_check_ti,
        "gov-trv-valet-lot-stub-reconcile": fn_check_vl,
        "gov-trv-wellness-retreat-sched": fn_check_wr,
        "group-trip-fx-settle": fn_check_gf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Talks, speaker availability & rooms to conflict-free conference grid": "conference-track-schedule",
  "Multi-leg itinerary + airport MCT table to connection-risk & UTC math": "flight-mct-layover-check",
  "Timeshare/vacation-club owner points chart & stay request to balance & fee tie": "gov-trv-timeshare-points-maint-chk",
  "Touring band/production crew routing sheet to hotel split, bus-bunk & buyout": "gov-trv-tour-crew-hotel-buyout",
  "Trip deposit dates, non-refundable totals & policy buy date to travel-ins QA": "gov-trv-travel-ins-preex-window",
  "Hotel/event valet ticket-stub range, vehicle count & POS logs to lot & cash QA": "gov-trv-valet-lot-stub-reconcile",
  "Multi-day yoga/wellness retreat sessions, rooms & practitioner caps to grid": "gov-trv-wellness-retreat-sched",
  "Multi-currency group trip expenses to minimum-transfer settlement JSON": "group-trip-fx-settle",
  "Compute or estimate cash, payroll, transportation, personnel, or storage requirements": "onet-8600-compute-estimate-cash-payroll-transportation",
  "Prepare drawings of proposed signal installations or other control devices": "onet-8631-prepare-drawings-proposed-signal-installations",
  "Analyze data related to traffic flow, accident rates": "onet-8633-analyze-data-traffic-flow-accident",
  "Prepare work orders for repair, maintenance, or changes in traffic systems": "onet-8634-prepare-orders-repair-maintenance-changes",
  "Measure and record the speed of vehicular traffic, using electrical timing devices or radar equipment": "onet-8642-measure-record-speed-vehicular-traffic",
  "Review traffic control or barricade plans to issue permits for parades or other special events or": "onet-8644-review-traffic-control-barricade-plans",
  "Monitor street or utility projects for compliance to traffic control permit conditions": "onet-8648-monitor-street-utility-projects-compliance",
  "Develop and implement technical project management tools": "onet-8938-develop-implement-technical-project-management",
  "Report project plans, progress, and results": "onet-8940-report-project-plans-progress-results",
  "Develop proposals that include documentation for estimates": "onet-8943-develop-proposals-include-documentation-estimates",
  "Maintain records pertaining to inventory, personnel, orders, supplies, or machine maintenance": "onet-9714-maintain-records-pertaining-inventory-personnel",
  "Monitor inventory levels and requisition or purchase supplies as needed": "onet-9725-monitor-inventory-levels-requisition-purchase"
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
