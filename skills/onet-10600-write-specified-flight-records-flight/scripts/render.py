#!/usr/bin/env python3
"""Deterministic renderer for onet-10600-write-specified-flight-records-flight."""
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
  "onet-10600-write-specified-flight-records-flight": "onet-10600-write-specified-flight-records-flight",
  "onet-10624-receive-post-weather-flight-plan": "onet-10624-receive-post-weather-flight-plan",
  "onet-10625-maintain-flight-event-logs-air": "onet-10625-maintain-flight-event-logs-air",
  "onet-10636-check-vehicles-mechanical-safety-emergency": "onet-10636-check-vehicles-mechanical-safety-emergency",
  "onet-10637-maintain-logs-working-hours-vehicle": "onet-10637-maintain-logs-working-hours-vehicle",
  "onet-10643-read-bills-lading-assignment-details": "onet-10643-read-bills-lading-assignment-details",
  "onet-10644-report-vehicle-defects-accidents-traffic": "onet-10644-report-vehicle-defects-accidents-traffic",
  "onet-10732-prepare-maintain-detailed-repair-inspection": "onet-10732-prepare-maintain-detailed-repair-inspection",
  "onet-10734-examine-maintenance-records-flight-logs": "onet-10734-examine-maintenance-records-flight-logs",
  "onet-10741-approve-deny-issuance-certificates-airworthiness": "onet-10741-approve-deny-issuance-certificates-airworthiness",
  "onet-10742-analyze-training-programs-conduct-oral": "onet-10742-analyze-training-programs-conduct-oral",
  "onet-11285-prepare-records-shipment-certified-mail": "onet-11285-prepare-records-shipment-certified-mail",
  "onet-1148-monitor-shipments-goods-come-time": "onet-1148-monitor-shipments-goods-come-time",
  "onet-1150-evaluate-monitor-contract-performance-compliance": "onet-1150-evaluate-monitor-contract-performance-compliance",
  "onet-1153-study-sales-records-inventory-levels": "onet-1153-study-sales-records-inventory-levels",
  "onet-1157-write-review-product-specifications-maintaining": "onet-1157-write-review-product-specifications-maintaining",
  "onet-1158-monitor-changes-affecting-supply-demand": "onet-1158-monitor-changes-affecting-supply-demand",
  "onet-12746-analyze-factors-weather-reports-fuel": "onet-12746-analyze-factors-weather-reports-fuel",
  "onet-12748-review-records-reports-clarity-completeness": "onet-12748-review-records-reports-clarity-completeness",
  "onet-12749-complete-daily-activity-reports-keep": "onet-12749-complete-daily-activity-reports-keep"
}
REQ_FIELDS = {
  "onet-10600-write-specified-flight-records-flight": [
    "flt_min",
    "fuel_kg",
    "max_kg",
    "alt_fl"
  ],
  "onet-10624-receive-post-weather-flight-plan": [
    "legs",
    "posted_l",
    "wx_ok",
    "delay_m"
  ],
  "onet-10625-maintain-flight-event-logs-air": [
    "flights",
    "logged_f",
    "crew_hrs",
    "max_hrs"
  ],
  "onet-10636-check-vehicles-mechanical-safety-emergency": [
    "items",
    "pass_it",
    "emerg_ok",
    "crit_def"
  ],
  "onet-10637-maintain-logs-working-hours-vehicle": [
    "drv_hrs",
    "cap_hrs",
    "svc_done",
    "svc_due"
  ],
  "onet-10643-read-bills-lading-assignment-details": [
    "pkgs",
    "wt_kg",
    "cap_kg",
    "stops_n"
  ],
  "onet-10644-report-vehicle-defects-accidents-traffic": [
    "units",
    "def_cnt",
    "crit_cnt",
    "rpt_ok"
  ],
  "onet-10732-prepare-maintain-detailed-repair-inspection": [
    "orders",
    "closed_o",
    "sign_ok",
    "open_def"
  ],
  "onet-10734-examine-maintenance-records-flight-logs": [
    "entries",
    "verified",
    "gap_cnt",
    "ad_ok"
  ],
  "onet-10741-approve-deny-issuance-certificates-airworthiness": [
    "checks",
    "pass_chk",
    "open_mel",
    "age_days"
  ],
  "onet-10742-analyze-training-programs-conduct-oral": [
    "trainees",
    "oral_ok",
    "writ_ok",
    "min_bps"
  ],
  "onet-11285-prepare-records-shipment-certified-mail": [
    "pieces",
    "track_ok",
    "ret_rcpt",
    "fee_cts"
  ],
  "onet-1148-monitor-shipments-goods-come-time": [
    "ships",
    "on_time",
    "late_c",
    "undeliv"
  ],
  "onet-1150-evaluate-monitor-contract-performance-compliance": [
    "slas",
    "met_sla",
    "pen_cts",
    "cap_cts"
  ],
  "onet-1153-study-sales-records-inventory-levels": [
    "stock_u",
    "daily_u",
    "reorder",
    "lead_d"
  ],
  "onet-1157-write-review-product-specifications-maintaining": [
    "specs",
    "rev_ok",
    "appr_ok",
    "open_chg"
  ],
  "onet-1158-monitor-changes-affecting-supply-demand": [
    "supply_u",
    "demand_u",
    "cur_cts",
    "base_cts"
  ],
  "onet-12746-analyze-factors-weather-reports-fuel": [
    "dist_nm",
    "burn_nm",
    "fuel_kg",
    "res_kg"
  ],
  "onet-12748-review-records-reports-clarity-completeness": [
    "recs",
    "clear_r",
    "comp_r",
    "err_cnt"
  ],
  "onet-12749-complete-daily-activity-reports-keep": [
    "msgs",
    "logged_m",
    "ack_m",
    "shift_h"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-10600-write-specified-flight-records-flight": [
    "alt_fl",
    "flt_min",
    "fuel_kg",
    "max_kg"
  ],
  "onet-10624-receive-post-weather-flight-plan": [
    "delay_m",
    "legs",
    "posted_l",
    "wx_ok"
  ],
  "onet-10625-maintain-flight-event-logs-air": [
    "crew_hrs",
    "flights",
    "logged_f",
    "max_hrs"
  ],
  "onet-10636-check-vehicles-mechanical-safety-emergency": [
    "crit_def",
    "emerg_ok",
    "items",
    "pass_it"
  ],
  "onet-10637-maintain-logs-working-hours-vehicle": [
    "cap_hrs",
    "drv_hrs",
    "svc_done",
    "svc_due"
  ],
  "onet-10643-read-bills-lading-assignment-details": [
    "cap_kg",
    "pkgs",
    "stops_n",
    "wt_kg"
  ],
  "onet-10644-report-vehicle-defects-accidents-traffic": [
    "crit_cnt",
    "def_cnt",
    "rpt_ok",
    "units"
  ],
  "onet-10732-prepare-maintain-detailed-repair-inspection": [
    "closed_o",
    "open_def",
    "orders",
    "sign_ok"
  ],
  "onet-10734-examine-maintenance-records-flight-logs": [
    "ad_ok",
    "entries",
    "gap_cnt",
    "verified"
  ],
  "onet-10741-approve-deny-issuance-certificates-airworthiness": [
    "age_days",
    "checks",
    "open_mel",
    "pass_chk"
  ],
  "onet-10742-analyze-training-programs-conduct-oral": [
    "min_bps",
    "oral_ok",
    "trainees",
    "writ_ok"
  ],
  "onet-11285-prepare-records-shipment-certified-mail": [
    "fee_cts",
    "pieces",
    "ret_rcpt",
    "track_ok"
  ],
  "onet-1148-monitor-shipments-goods-come-time": [
    "late_c",
    "on_time",
    "ships",
    "undeliv"
  ],
  "onet-1150-evaluate-monitor-contract-performance-compliance": [
    "cap_cts",
    "met_sla",
    "pen_cts",
    "slas"
  ],
  "onet-1153-study-sales-records-inventory-levels": [
    "daily_u",
    "lead_d",
    "reorder",
    "stock_u"
  ],
  "onet-1157-write-review-product-specifications-maintaining": [
    "appr_ok",
    "open_chg",
    "rev_ok",
    "specs"
  ],
  "onet-1158-monitor-changes-affecting-supply-demand": [
    "base_cts",
    "cur_cts",
    "demand_u",
    "supply_u"
  ],
  "onet-12746-analyze-factors-weather-reports-fuel": [
    "burn_nm",
    "dist_nm",
    "fuel_kg",
    "res_kg"
  ],
  "onet-12748-review-records-reports-clarity-completeness": [
    "clear_r",
    "comp_r",
    "err_cnt",
    "recs"
  ],
  "onet-12749-complete-daily-activity-reports-keep": [
    "ack_m",
    "logged_m",
    "msgs",
    "shift_h"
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

    def fn_render_flr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fm = u.int_in(d["flt_min"], 1, 1440)
        fk = u.int_in(d["fuel_kg"], 1, 500000)
        mk = u.int_in(d["max_kg"], 1, 500000)
        af = u.int_in(d["alt_fl"], 10, 600)
        if None in (fm, fk, mk, af):
            return u.inv(tid, "bad_input")
        burn_hr = u.div_he(fk * 60, fm)
        over = max(0, fk - mk)
        return {
            "task_id": tid,
            "status": "valid",
            "burn_kg_hr": burn_hr,
            "fuel_excess": over,
            "within_plan": over == 0 and af <= 450,
        }

    def fn_render_wxp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lg = u.int_in(d["legs"], 1, 500)
        pl = u.int_in(d["posted_l"], 0, 500)
        wo = u.int_in(d["wx_ok"], 0, 500)
        dm = u.int_in(d["delay_m"], 0, 1440)
        if None in (lg, pl, wo, dm) or pl > lg or wo > lg:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pl * 10000, lg)
        wbps = u.div_he(wo * 10000, lg)
        return {
            "task_id": tid,
            "status": "valid",
            "post_bps": pbps,
            "wx_bps": wbps,
            "dispatch_ok": pl == lg and wo == lg and dm <= 15,
        }

    def fn_render_crw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["flights"], 1, 5000)
        lf = u.int_in(d["logged_f"], 0, 5000)
        ch = u.int_in(d["crew_hrs"], 0, 1000)
        mh = u.int_in(d["max_hrs"], 1, 1000)
        if None in (fl, lf, ch, mh) or lf > fl:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lf * 10000, fl)
        ov = max(0, ch - mh)
        return {
            "task_id": tid,
            "status": "valid",
            "log_bps": lbps,
            "hrs_excess": ov,
            "crew_legal": lf == fl and ov == 0,
        }

    def fn_render_vch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 5000)
        pi = u.int_in(d["pass_it"], 0, 5000)
        eo = u.int_in(d["emerg_ok"], 0, 500)
        cd = u.int_in(d["crit_def"], 0, 5000)
        if None in (it, pi, eo, cd) or pi > it or cd > it - pi:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pi * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_items": it - pi,
            "road_safe": pi == it and cd == 0 and eo >= 3,
        }

    def fn_render_hlg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dh = u.int_in(d["drv_hrs"], 0, 200)
        ch = u.int_in(d["cap_hrs"], 1, 200)
        sd = u.int_in(d["svc_done"], 0, 500)
        du = u.int_in(d["svc_due"], 1, 500)
        if None in (dh, ch, sd, du) or sd > du:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sd * 10000, du)
        ov = max(0, dh - ch)
        return {
            "task_id": tid,
            "status": "valid",
            "svc_bps": sbps,
            "hrs_over": ov,
            "hos_ok": ov == 0 and sd == du,
        }

    RENDER_FNS = {
        "onet-10600-write-specified-flight-records-flight": fn_render_flr,
        "onet-10624-receive-post-weather-flight-plan": fn_render_wxp,
        "onet-10625-maintain-flight-event-logs-air": fn_render_crw,
        "onet-10636-check-vehicles-mechanical-safety-emergency": fn_render_vch,
        "onet-10637-maintain-logs-working-hours-vehicle": fn_render_hlg,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_bol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkgs"], 1, 50000)
        wt = u.int_in(d["wt_kg"], 1, 100000)
        cp = u.int_in(d["cap_kg"], 1, 100000)
        st = u.int_in(d["stops_n"], 1, 200)
        if None in (pk, wt, cp, st):
            return u.inv(tid, "bad_input")
        util = u.div_he(wt * 10000, cp)
        ov = max(0, wt - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "util_bps": util,
            "over_kg": ov,
            "load_legal": ov == 0,
        }

    def fn_render_vdf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 50000)
        dc = u.int_in(d["def_cnt"], 0, 50000)
        cc = u.int_in(d["crit_cnt"], 0, 50000)
        ro = u.int_in(d["rpt_ok"], 0, 50000)
        if None in (un, dc, cc, ro) or cc > dc or ro > dc:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, dc) if dc > 0 else 10000
        unrep = dc - ro
        return {
            "task_id": tid,
            "status": "valid",
            "unreported": unrep,
            "rpt_bps": rbps,
            "fleet_clear": cc == 0 and unrep == 0,
        }

    def fn_render_rpi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 50000)
        co = u.int_in(d["closed_o"], 0, 50000)
        so = u.int_in(d["sign_ok"], 0, 50000)
        df = u.int_in(d["open_def"], 0, 50000)
        if None in (od, co, so, df) or co > od or so > co:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(co * 10000, od)
        sbps = u.div_he(so * 10000, od)
        return {
            "task_id": tid,
            "status": "valid",
            "close_bps": cbps,
            "sign_bps": sbps,
            "audit_pass": so == od and df == 0,
        }

    def fn_render_mlg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 100000)
        vr = u.int_in(d["verified"], 0, 100000)
        gp = u.int_in(d["gap_cnt"], 0, 50000)
        ad = u.int_in(d["ad_ok"], 0, 100000)
        if None in (en, vr, gp, ad) or vr > en or ad > en:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "unverified": en - vr,
            "log_valid": vr == en and gp == 0 and ad == en,
        }

    def fn_render_air(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["checks"], 1, 5000)
        pc = u.int_in(d["pass_chk"], 0, 5000)
        om = u.int_in(d["open_mel"], 0, 500)
        ag = u.int_in(d["age_days"], 0, 3650)
        if None in (ck, pc, om, ag) or pc > ck:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pc * 10000, ck)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_chk": ck - pc,
            "approve_cert": pc == ck and om == 0 and ag <= 365,
        }

    RENDER_FNS = {
        "onet-10643-read-bills-lading-assignment-details": fn_render_bol,
        "onet-10644-report-vehicle-defects-accidents-traffic": fn_render_vdf,
        "onet-10732-prepare-maintain-detailed-repair-inspection": fn_render_rpi,
        "onet-10734-examine-maintenance-records-flight-logs": fn_render_mlg,
        "onet-10741-approve-deny-issuance-certificates-airworthiness": fn_render_air,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_tex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trainees"], 1, 5000)
        oo = u.int_in(d["oral_ok"], 0, 5000)
        wo = u.int_in(d["writ_ok"], 0, 5000)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (tr, oo, wo, mb) or oo > tr or wo > tr:
            return u.inv(tid, "bad_input")
        obps = u.div_he(oo * 10000, tr)
        wbps = u.div_he(wo * 10000, tr)
        return {
            "task_id": tid,
            "status": "valid",
            "oral_bps": obps,
            "writ_bps": wbps,
            "prog_pass": obps >= mb and wbps >= mb,
        }

    def fn_render_cml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pieces"], 1, 50000)
        to = u.int_in(d["track_ok"], 0, 50000)
        rr = u.int_in(d["ret_rcpt"], 0, 50000)
        fc = u.int_in(d["fee_cts"], 1, 100000)
        if None in (pc, to, rr, fc) or to > pc or rr > pc:
            return u.inv(tid, "bad_input")
        tot_fee = pc * fc
        tbps = u.div_he(to * 10000, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cts": tot_fee,
            "track_bps": tbps,
            "batch_ok": to == pc and rr == pc,
        }

    def fn_render_shm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["ships"], 1, 100000)
        ot = u.int_in(d["on_time"], 0, 100000)
        lt = u.int_in(d["late_c"], 0, 100000)
        un = u.int_in(d["undeliv"], 0, 100000)
        if None in (sh, ot, lt, un) or ot + lt + un != sh:
            return u.inv(tid, "bad_input")
        obps = u.div_he(ot * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "otd_bps": obps,
            "exceptions": lt + un,
            "sla_met": obps >= 9500 and un == 0,
        }

    def fn_render_cpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slas"], 1, 5000)
        ms = u.int_in(d["met_sla"], 0, 5000)
        pc = u.int_in(d["pen_cts"], 0, 10**9)
        cc = u.int_in(d["cap_cts"], 1, 10**9)
        if None in (sl, ms, pc, cc) or ms > sl:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(ms * 10000, sl)
        billed_pen = min(pc, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "sla_bps": sbps,
            "capped_pen": billed_pen,
            "compliant": ms == sl and pc == 0,
        }

    def fn_render_siv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stock_u"], 0, 10**7)
        du = u.int_in(d["daily_u"], 1, 10**6)
        ro = u.int_in(d["reorder"], 0, 10**7)
        ld = u.int_in(d["lead_d"], 1, 365)
        if None in (st, du, ro, ld):
            return u.inv(tid, "bad_input")
        dos = u.div_he(st * 10, du)
        need_lead = du * ld
        return {
            "task_id": tid,
            "status": "valid",
            "dos_x10": dos,
            "lead_need": need_lead,
            "trigger_po": st <= ro or st < need_lead,
        }

    RENDER_FNS = {
        "onet-10742-analyze-training-programs-conduct-oral": fn_render_tex,
        "onet-11285-prepare-records-shipment-certified-mail": fn_render_cml,
        "onet-1148-monitor-shipments-goods-come-time": fn_render_shm,
        "onet-1150-evaluate-monitor-contract-performance-compliance": fn_render_cpr,
        "onet-1153-study-sales-records-inventory-levels": fn_render_siv,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_psp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs"], 1, 10000)
        ro = u.int_in(d["rev_ok"], 0, 10000)
        ao = u.int_in(d["appr_ok"], 0, 10000)
        oc = u.int_in(d["open_chg"], 0, 10000)
        if None in (sp, ro, ao, oc) or ro > sp or ao > ro:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, sp)
        abps = u.div_he(ao * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "appr_bps": abps,
            "spec_ready": ao == sp and oc == 0,
        }

    def fn_render_sdm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        su = u.int_in(d["supply_u"], 0, 10**8)
        du = u.int_in(d["demand_u"], 1, 10**8)
        cc = u.int_in(d["cur_cts"], 1, 10**8)
        bc = u.int_in(d["base_cts"], 1, 10**8)
        if None in (su, du, cc, bc):
            return u.inv(tid, "bad_input")
        bal = su - du
        chg_bps = u.div_he((cc - bc) * 10000, bc)
        return {
            "task_id": tid,
            "status": "valid",
            "net_units": bal,
            "px_chg_bps": chg_bps,
            "shortage": su < du,
        }

    def fn_render_art(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["dist_nm"], 1, 20000)
        bn = u.int_in(d["burn_nm"], 1, 500)
        fk = u.int_in(d["fuel_kg"], 1, 500000)
        rk = u.int_in(d["res_kg"], 0, 200000)
        if None in (dn, bn, fk, rk):
            return u.inv(tid, "bad_input")
        req_f = dn * bn + rk
        margin = fk - req_f
        return {
            "task_id": tid,
            "status": "valid",
            "req_fuel_kg": req_f,
            "margin_kg": margin,
            "route_clear": margin >= 0,
        }

    def fn_render_rrev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["recs"], 1, 50000)
        cl = u.int_in(d["clear_r"], 0, 50000)
        cp = u.int_in(d["comp_r"], 0, 50000)
        er = u.int_in(d["err_cnt"], 0, 50000)
        if None in (rc, cl, cp, er) or cl > rc or cp > rc:
            return u.inv(tid, "bad_input")
        cl_bps = u.div_he(cl * 10000, rc)
        cp_bps = u.div_he(cp * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "clear_bps": cl_bps,
            "comp_bps": cp_bps,
            "review_pass": cl == rc and cp == rc and er == 0,
        }

    def fn_render_dac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mg = u.int_in(d["msgs"], 1, 100000)
        lm = u.int_in(d["logged_m"], 0, 100000)
        am = u.int_in(d["ack_m"], 0, 100000)
        sh = u.int_in(d["shift_h"], 1, 24)
        if None in (mg, lm, am, sh) or lm > mg or am > mg:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lm * 10000, mg)
        mph = u.div_he(mg * 10, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "log_bps": lbps,
            "msgs_hr_x10": mph,
            "shift_clean": lm == mg and am == mg,
        }

    RENDER_FNS = {
        "onet-1157-write-review-product-specifications-maintaining": fn_render_psp,
        "onet-1158-monitor-changes-affecting-supply-demand": fn_render_sdm,
        "onet-12746-analyze-factors-weather-reports-fuel": fn_render_art,
        "onet-12748-review-records-reports-clarity-completeness": fn_render_rrev,
        "onet-12749-complete-daily-activity-reports-keep": fn_render_dac,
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
