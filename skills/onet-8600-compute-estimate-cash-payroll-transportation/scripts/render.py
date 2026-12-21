#!/usr/bin/env python3
"""Deterministic renderer for onet-8600-compute-estimate-cash-payroll-transportation."""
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

    def fn_render_oe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        py = u.int_in(d["pay_usd"], 100, 10000000)
        tr = u.int_in(d["trn_usd"], 0, 5000000)
        bf = u.int_in(d["buf_bps"], 0, 5000)
        if None in (py, tr, bf):
            return u.inv(tid, "bad_input")
        bs = py + tr
        nd = bs + u.div_he(bs * bf, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_usd": bs,
            "need_usd": nd,
            "pay_heavy": py > tr,
        }

    def fn_render_sd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["inter_n"], 1, 500)
        hd = u.int_in(d["heads_n"], 2, 10000)
        pl = u.int_in(d["poles_n"], 1, 5000)
        if None in (it, hd, pl):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "heads_per": u.div_he(hd, it),
            "poles_ok": pl >= it * 2,
        }

    def fn_render_ta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vk = u.int_in(d["veh_k"], 1, 1000000)
        cr = u.int_in(d["crash_n"], 0, 50000)
        ft = u.int_in(d["fatal_n"], 0, 5000)
        if None in (vk, cr, ft) or ft > cr:
            return u.inv(tid, "bad_input")
        rt = u.div_he(cr * 100000, vk)
        return {
            "task_id": tid,
            "status": "valid",
            "rate_x100": rt,
            "high_risk": ft > 0 or rt >= 250,
        }

    def fn_render_tw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders_n"], 1, 10000)
        ug = u.int_in(d["urgent_n"], 0, 10000)
        dn = u.int_in(d["done_n"], 0, 10000)
        if None in (od, ug, dn) or ug > od or dn > od:
            return u.inv(tid, "bad_input")
        op = od - dn
        return {
            "task_id": tid,
            "status": "valid",
            "open_n": op,
            "done_bps": u.div_he(dn * 10000, od),
            "queue_clear": op == 0,
        }

    def fn_render_sr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lm = u.int_in(d["limit_mph"], 10, 85)
        ms = u.int_in(d["meas_mph"], 1, 160)
        sm = u.int_in(d["samples_n"], 1, 100000)
        if None in (lm, ms, sm):
            return u.inv(tid, "bad_input")
        ov = ms - lm if ms > lm else 0
        return {
            "task_id": tid,
            "status": "valid",
            "over_mph": ov,
            "speeding": ms > lm + 5,
        }

    RENDER_FNS = {
        "onet-8600-compute-estimate-cash-payroll-transportation": fn_render_oe,
        "onet-8631-prepare-drawings-proposed-signal-installations": fn_render_sd,
        "onet-8633-analyze-data-traffic-flow-accident": fn_render_ta,
        "onet-8634-prepare-orders-repair-maintenance-changes": fn_render_tw,
        "onet-8642-measure-record-speed-vehicular-traffic": fn_render_sr,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "bar_pl": "onet-8644-review-traffic-control-barricade-plans",
        "utl_cm": "onet-8648-monitor-street-utility-projects-compliance",
        "pm_tls": "onet-8938-develop-implement-technical-project-management",
        "prj_pr": "onet-8940-report-project-plans-progress-results",
        "prp_es": "onet-8943-develop-proposals-include-documentation-estimates",
    }

    def fn_render_bp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        zn = u.int_in(d["zones_n"], 1, 200)
        cn = u.int_in(d["cones_n"], 0, 10000)
        sg = u.int_in(d["signs_n"], 0, 2000)
        if None in (zn, cn, sg):
            return u.inv(tid, "bad_input")
        cp = u.div_he(cn, zn)
        return {
            "task_id": tid,
            "status": "valid",
            "cones_per": cp,
            "plan_ok": cp >= 10 and sg >= zn * 2,
        }

    def fn_render_uc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites_n"], 1, 2000)
        pn = u.int_in(d["pass_n"], 0, 2000)
        ct = u.int_in(d["cit_n"], 0, 2000)
        if None in (st, pn, ct) or pn > st:
            return u.inv(tid, "bad_input")
        fn = st - pn
        return {
            "task_id": tid,
            "status": "valid",
            "fail_n": fn,
            "pass_bps": u.div_he(pn * 10000, st),
            "compliant": fn == 0 and ct == 0,
        }

    def fn_render_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["teams_n"], 1, 500)
        ad = u.int_in(d["adopted_n"], 0, 500)
        ms = u.int_in(d["milest_n"], 1, 500)
        if None in (tm, ad, ms) or ad > tm:
            return u.inv(tid, "bad_input")
        pn = tm - ad
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": pn,
            "adopt_bps": u.div_he(ad * 10000, tm),
            "rolled_out": pn == 0,
        }

    def fn_render_pp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["tasks_n"], 1, 10000)
        dn = u.int_in(d["done_n"], 0, 10000)
        sl = u.int_in(d["slip_d"], 0, 365)
        if None in (tk, dn, sl) or dn > tk:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "left_n": tk - dn,
            "done_bps": u.div_he(dn * 10000, tk),
            "on_sched": sl == 0,
        }

    def fn_render_pe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hr = u.int_in(d["hours_n"], 1, 20000)
        rt = u.int_in(d["rate_usd"], 10, 2000)
        dc = u.int_in(d["docs_n"], 0, 100)
        if None in (hr, rt, dc):
            return u.inv(tid, "bad_input")
        es = hr * rt
        return {
            "task_id": tid,
            "status": "valid",
            "est_usd": es,
            "prop_ready": dc >= 3 and es >= 1000,
        }

    RENDER_FNS = {
        "onet-8644-review-traffic-control-barricade-plans": fn_render_bp,
        "onet-8648-monitor-street-utility-projects-compliance": fn_render_uc,
        "onet-8938-develop-implement-technical-project-management": fn_render_pt,
        "onet-8940-report-project-plans-progress-results": fn_render_pp,
        "onet-8943-develop-proposals-include-documentation-estimates": fn_render_pe,
    }
    return RENDER_FNS


def _init_b2():
    from datetime import datetime, timedelta

    ROUTES = {
        "inv_rc": "onet-9714-maintain-records-pertaining-inventory-personnel",
        "inv_rq": "onet-9725-monitor-inventory-levels-requisition-purchase",
        "cnf_tr": "conference-track-schedule",
        "flt_mc": "flight-mct-layover-check",
        "tms_pt": "gov-trv-timeshare-points-maint-chk",
    }

    def fn_render_ir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["skus_n"], 1, 100000)
        cn = u.int_in(d["counted_n"], 1, 100000)
        vn = u.int_in(d["var_n"], 0, 100000)
        if None in (sk, cn, vn) or cn > sk or vn > cn:
            return u.inv(tid, "bad_input")
        uc = sk - cn
        return {
            "task_id": tid,
            "status": "valid",
            "uncounted": uc,
            "acc_bps": u.div_he((cn - vn) * 10000, cn),
            "audit_ok": uc == 0 and vn == 0,
        }

    def fn_render_iq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hand"], 0, 100000)
        rp = u.int_in(d["reord_pt"], 1, 100000)
        pl = u.int_in(d["par_lvl"], 1, 200000)
        if None in (oh, rp, pl) or pl < rp:
            return u.inv(tid, "bad_input")
        np = oh <= rp
        oq = (pl - oh) if (np and pl > oh) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "order_qty": oq,
            "needs_po": np,
        }

    def fn_render_ct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ts = u.str_id(d["talks_spec"], 220)
        rs = u.str_id(d["rooms_spec"], 120)
        ss = u.str_id(d["slots_spec"], 120)
        if None in (ts, rs, ss):
            return u.inv(tid, "bad_input")
        rooms = [x.strip() for x in rs.split(",") if x.strip()]
        slots = [x.strip() for x in ss.split(",") if x.strip()]
        if not rooms or not slots or len(rooms) != len(set(rooms)) or len(slots) != len(set(slots)):
            return u.inv(tid, "bad_spec")
        slot_set = set(slots)
        slot_idx = {s: i for i, s in enumerate(slots)}
        talks = []
        seen_t = set()
        for part in ts.split("|"):
            if "=" not in part or "@" not in part:
                return u.inv(tid, "bad_spec")
            t_id, rest = part.split("=", 1)
            if "@" not in rest:
                return u.inv(tid, "bad_spec")
            spk, av_s = rest.split("@", 1)
            t_id, spk = t_id.strip(), spk.strip()
            av = [x.strip() for x in av_s.split(",") if x.strip()]
            if not t_id or not spk or not av or t_id in seen_t:
                return u.inv(tid, "bad_spec")
            if any(s not in slot_set for s in av):
                return u.inv(tid, "unknown_slot")
            seen_t.add(t_id)
            av_ord = sorted(set(av), key=lambda s: slot_idx[s])
            talks.append((t_id, spk, av_ord))
        talks.sort(key=lambda x: (len(x[2]), x[0]))
        spk_busy = set()
        room_busy = set()
        assigned = []
        unsched = []
        for t_id, spk, av_ord in talks:
            placed = False
            for sl in av_ord:
                if (spk, sl) in spk_busy:
                    continue
                for rm in rooms:
                    if (rm, sl) not in room_busy:
                        spk_busy.add((spk, sl))
                        room_busy.add((rm, sl))
                        assigned.append({"room": rm, "slot": sl, "speaker": spk, "talk": t_id})
                        placed = True
                        break
                if placed:
                    break
            if not placed:
                unsched.append(t_id)
        assigned.sort(key=lambda x: (slot_idx[x["slot"]], rooms.index(x["room"])))
        unsched.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "assignments": assigned,
            "scheduled_count": len(assigned),
            "unscheduled": unsched,
            "conflict_free": len(unsched) == 0,
        }

    def fn_render_fm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ls = u.str_id(d["legs_spec"], 220)
        ms = u.str_id(d["mct_table"], 160)
        if None in (ls, ms):
            return u.inv(tid, "bad_input")
        mct = {}
        for entry in ms.split("|"):
            if "=" not in entry or "/" not in entry:
                return u.inv(tid, "bad_mct")
            apt, vals = entry.split("=", 1)
            apt = apt.strip()
            ps = vals.split("/")
            if len(apt) != 3 or not apt.isalpha() or not apt.isupper() or len(ps) != 2:
                return u.inv(tid, "bad_mct")
            im = u.csv_int(ps[0].strip(), 15, 360)
            dm = u.csv_int(ps[1].strip(), 15, 360)
            if im is None or dm is None:
                return u.inv(tid, "bad_mct")
            mct[apt] = (im, dm)
        def _parse_utc(ts):
            if len(ts) != 21 or ts[10] != "T" or ts[13] != ":" or ts[16] not in ("+", "-"):
                return None
            dt = u.parse_date(ts[:10])
            hh = u.csv_int(ts[11:13], 0, 23)
            mm = u.csv_int(ts[14:16], 0, 59)
            oh = u.csv_int(ts[17:19], 0, 14)
            om = u.csv_int(ts[19:21], 0, 59)
            if dt is None or None in (hh, mm, oh, om):
                return None
            off = oh * 60 + om
            if ts[16] == "-":
                off = -off
            base = datetime(dt.year, dt.month, dt.day, hh, mm) - timedelta(minutes=off)
            return int((base - datetime(2000, 1, 1)).total_seconds()) // 60
        legs = []
        for raw_leg in ls.split("|"):
            fs = [x.strip() for x in raw_leg.split(",")]
            if len(fs) != 6:
                return u.inv(tid, "bad_itinerary")
            flt, orig, dep_s, dest, arr_s, ltype = fs
            if not flt or len(orig) != 3 or len(dest) != 3 or not (orig.isupper() and dest.isupper()) or ltype not in ("D", "I"):
                return u.inv(tid, "bad_itinerary")
            dep_m = _parse_utc(dep_s)
            arr_m = _parse_utc(arr_s)
            if dep_m is None or arr_m is None or arr_m <= dep_m:
                return u.inv(tid, "bad_itinerary")
            legs.append((flt, orig, dep_m, dest, arr_m, ltype))
        if len(legs) < 2:
            return u.inv(tid, "bad_itinerary")
        conns = []
        tot_flt = sum(lg[4] - lg[2] for lg in legs)
        risk_rank = {"SAFE": 0, "TIGHT": 1, "HIGH": 2}
        max_r = "SAFE"
        min_lay = 1000000
        for i in range(len(legs) - 1):
            a = legs[i]
            b = legs[i + 1]
            if a[3] != b[1]:
                return u.inv(tid, "bad_itinerary")
            apt = a[3]
            if apt not in mct:
                return u.inv(tid, "missing_mct")
            lay = b[2] - a[4]
            if lay < 0:
                return u.inv(tid, "bad_itinerary")
            req_mct = mct[apt][0] if (a[5] == "I" or b[5] == "I") else mct[apt][1]
            rk = "HIGH" if lay < req_mct else ("TIGHT" if lay < req_mct + 20 else "SAFE")
            if risk_rank[rk] > risk_rank[max_r]:
                max_r = rk
            if lay < min_lay:
                min_lay = lay
            conns.append({"airport": apt, "layover_min": lay, "mct_min": req_mct, "risk": rk})
        return {
            "task_id": tid,
            "status": "valid",
            "connections": conns,
            "total_flight_min": tot_flt,
            "min_layover_min": min_lay,
            "max_risk": max_r,
            "all_legal": all(c["layover_min"] >= c["mct_min"] for c in conns),
        }

    def fn_render_tp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bal_pts"], 0, 1000000)
        st = u.int_in(d["stay_pts"], 1, 1000000)
        fe = u.int_in(d["fee_usd"], 0, 50000)
        if None in (bl, st, fe):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rem_pts": bl - st,
            "can_book": bl >= st,
            "high_fee": fe >= 1500,
        }

    RENDER_FNS = {
        "onet-9714-maintain-records-pertaining-inventory-personnel": fn_render_ir,
        "onet-9725-monitor-inventory-levels-requisition-purchase": fn_render_iq,
        "conference-track-schedule": fn_render_ct,
        "flight-mct-layover-check": fn_render_fm,
        "gov-trv-timeshare-points-maint-chk": fn_render_tp,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "tur_cr": "gov-trv-tour-crew-hotel-buyout",
        "trv_in": "gov-trv-travel-ins-preex-window",
        "val_lt": "gov-trv-valet-lot-stub-reconcile",
        "wel_rt": "gov-trv-wellness-retreat-sched",
        "grp_fx": "group-trip-fx-settle",
    }

    def fn_render_tc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["crew_n"], 1, 500)
        rm = u.int_in(d["rooms_n"], 1, 500)
        bu = u.int_in(d["buy_usd"], 10, 5000)
        if None in (cr, rm, bu):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "per_room": (cr + rm - 1) // rm,
            "buyout_tot": cr * bu,
            "single_occ": rm >= cr,
        }

    def fn_render_ti(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dd = u.int_in(d["dep_day"], 1, 365)
        bd = u.int_in(d["buy_day"], 1, 365)
        wd = u.int_in(d["win_days"], 1, 60)
        if None in (dd, bd, wd) or bd < dd:
            return u.inv(tid, "bad_input")
        el = bd - dd
        return {
            "task_id": tid,
            "status": "valid",
            "elapsed_d": el,
            "preex_ok": el <= wd,
        }

    def fn_render_vl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stubs_n"], 1, 5000)
        cr = u.int_in(d["cars_n"], 0, 5000)
        ps = u.int_in(d["pos_n"], 0, 5000)
        if None in (st, cr, ps):
            return u.inv(tid, "bad_input")
        ld = st - cr if st >= cr else cr - st
        cd = st - ps if st >= ps else ps - st
        return {
            "task_id": tid,
            "status": "valid",
            "lot_diff": ld,
            "cash_diff": cd,
            "lot_tied": ld == 0 and cd == 0,
        }

    def fn_render_wr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gs = u.int_in(d["guests_n"], 1, 1000)
        cs = u.int_in(d["cap_sess"], 1, 200)
        sn = u.int_in(d["sess_n"], 1, 50)
        if None in (gs, cs, sn):
            return u.inv(tid, "bad_input")
        ts = cs * sn
        sp = ts - gs if ts > gs else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tot_seats": ts,
            "spare_seats": sp,
            "all_fit": gs <= ts,
        }

    def fn_render_gf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        es = u.str_id(d["expenses_spec"], 220)
        fs = u.str_id(d["fx_rates"], 120)
        bc = u.str_id(d["base_ccy"], 8)
        if None in (es, fs, bc) or len(bc) != 3 or not bc.isalpha() or not bc.isupper():
            return u.inv(tid, "bad_input")
        rates = {}
        for row in fs.split("|"):
            if "=" not in row:
                return u.inv(tid, "bad_fx")
            ccy, rv = row.split("=", 1)
            ccy = ccy.strip()
            bp = u.csv_int(rv.strip(), 1, 1000000)
            if len(ccy) != 3 or not ccy.isalpha() or not ccy.isupper() or bp is None:
                return u.inv(tid, "bad_fx")
            rates[ccy] = bp
        if rates.get(bc) != 10000:
            return u.inv(tid, "bad_fx")
        net = {}
        total = 0
        for item in es.split("|"):
            if "=" not in item or "/" not in item or "@" not in item:
                return u.inv(tid, "bad_expense")
            payer, rest = item.split("=", 1)
            if "@" not in rest:
                return u.inv(tid, "bad_expense")
            amt_ccy, who_s = rest.split("@", 1)
            if "/" not in amt_ccy:
                return u.inv(tid, "bad_expense")
            amt_s, ccy = amt_ccy.split("/", 1)
            payer, ccy = payer.strip(), ccy.strip()
            amt = u.csv_int(amt_s.strip(), 1, 100000000)
            who = sorted(set(x.strip() for x in who_s.split(",") if x.strip()))
            if not payer or amt is None or not who or ccy not in rates:
                return u.inv(tid, "bad_expense")
            base_amt = u.div_he(amt * rates[ccy], 10000)
            total += base_amt
            net[payer] = net.get(payer, 0) + base_amt
            q, r = divmod(base_amt, len(who))
            for idx, p in enumerate(who):
                net[p] = net.get(p, 0) - (q + (1 if idx < r else 0))
        debtors = sorted([[p, -v] for p, v in net.items() if v < 0], key=lambda x: (-x[1], x[0]))
        creditors = sorted([[p, v] for p, v in net.items() if v > 0], key=lambda x: (-x[1], x[0]))
        transfers = []
        di = ci = 0
        while di < len(debtors) and ci < len(creditors):
            pay = min(debtors[di][1], creditors[ci][1])
            transfers.append({"cents": pay, "from": debtors[di][0], "to": creditors[ci][0]})
            debtors[di][1] -= pay
            creditors[ci][1] -= pay
            if debtors[di][1] == 0:
                di += 1
            if creditors[ci][1] == 0:
                ci += 1
        bals = [{"net_cents": net[p], "person": p} for p in sorted(net)]
        return {
            "task_id": tid,
            "status": "valid",
            "base_ccy": bc,
            "total_base_cents": total,
            "balances": bals,
            "transfers": transfers,
            "transfer_count": len(transfers),
        }

    RENDER_FNS = {
        "gov-trv-tour-crew-hotel-buyout": fn_render_tc,
        "gov-trv-travel-ins-preex-window": fn_render_ti,
        "gov-trv-valet-lot-stub-reconcile": fn_render_vl,
        "gov-trv-wellness-retreat-sched": fn_render_wr,
        "group-trip-fx-settle": fn_render_gf,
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
