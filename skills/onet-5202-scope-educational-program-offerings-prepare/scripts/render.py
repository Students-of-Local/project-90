#!/usr/bin/env python3
"""Deterministic renderer for onet-5202-scope-educational-program-offerings-prepare."""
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
  "onet-5202-scope-educational-program-offerings-prepare": "onet-5202-scope-educational-program-offerings-prepare",
  "onet-5265-prepare-submit-detailed-summary-reports": "onet-5265-prepare-submit-detailed-summary-reports",
  "onet-5268-issue-cash-money-orders": "onet-5268-issue-cash-money-orders",
  "onet-5433-collect-analyze-data-customer-demographics": "onet-5433-collect-analyze-data-customer-demographics",
  "onet-5434-prepare-reports-findings-illustrating-data": "onet-5434-prepare-reports-findings-illustrating-data",
  "onet-5436-forecast-track-marketing-sales-trends": "onet-5436-forecast-track-marketing-sales-trends",
  "onet-5438-measure-effectiveness-marketing-advertising-commun": "onet-5438-measure-effectiveness-marketing-advertising-commun",
  "onet-5442-monitor-industry-statistics-follow-trends": "onet-5442-monitor-industry-statistics-follow-trends",
  "onet-57-prepare-activity-reports-inform-management": "onet-57-prepare-activity-reports-inform-management",
  "onet-61-review-analyze-facility-data-aid": "onet-61-review-analyze-facility-data-aid",
  "onet-638-schedule-client-appointments": "onet-638-schedule-client-appointments",
  "onet-640-update-maintain-customer-records-beauty": "onet-640-update-maintain-customer-records-beauty",
  "onet-6980-develop-program-plans-individuals-assist": "onet-6980-develop-program-plans-individuals-assist",
  "onet-6988-process-contract-cancellations-students-unable": "onet-6988-process-contract-cancellations-students-unable",
  "onet-6994-compile-residents-daily-quantities-supplies": "onet-6994-compile-residents-daily-quantities-supplies",
  "onet-7191-monitor-staffing-levels-games-tables": "onet-7191-monitor-staffing-levels-games-tables",
  "onet-7193-prepare-schedules-station-arrangements-keep": "onet-7193-prepare-schedules-station-arrangements-keep",
  "onet-7195-establish-policies-issues-type-gambling": "onet-7195-establish-policies-issues-type-gambling",
  "onet-7196-track-supplies-money-tables-perform": "onet-7196-track-supplies-money-tables-perform",
  "onet-7198-monitor-credit-extended-players": "onet-7198-monitor-credit-extended-players"
}
REQ_FIELDS = {
  "onet-5202-scope-educational-program-offerings-prepare": [
    "crs_tot",
    "sch_ok",
    "dsc_ok",
    "cap_tot"
  ],
  "onet-5265-prepare-submit-detailed-summary-reports": [
    "br_tot",
    "rpt_sub",
    "sum_ok",
    "err_cnt"
  ],
  "onet-5268-issue-cash-money-orders": [
    "ord_cnt",
    "face_cts",
    "fee_cts",
    "max_cts"
  ],
  "onet-5433-collect-analyze-data-customer-demographics": [
    "resp_cnt",
    "val_cnt",
    "seg_cnt",
    "min_resp"
  ],
  "onet-5434-prepare-reports-findings-illustrating-data": [
    "fnd_tot",
    "cht_cnt",
    "txt_ok",
    "rev_ok"
  ],
  "onet-5436-forecast-track-marketing-sales-trends": [
    "fcst_cts",
    "act_cts",
    "tol_bps",
    "lead_cnt"
  ],
  "onet-5438-measure-effectiveness-marketing-advertising-commun": [
    "spd_cts",
    "rev_cts",
    "min_roas",
    "conv_cnt"
  ],
  "onet-5442-monitor-industry-statistics-follow-trends": [
    "src_tot",
    "src_rev",
    "ind_bps",
    "own_bps"
  ],
  "onet-57-prepare-activity-reports-inform-management": [
    "prg_tot",
    "on_plan",
    "mile_hit",
    "mile_tot"
  ],
  "onet-61-review-analyze-facility-data-aid": [
    "cash_cts",
    "min_cts",
    "rsk_open",
    "util_bps"
  ],
  "onet-638-schedule-client-appointments": [
    "slot_tot",
    "bk_cnt",
    "dbl_bk",
    "no_show"
  ],
  "onet-640-update-maintain-customer-records-beauty": [
    "cli_tot",
    "rec_upd",
    "alg_ok",
    "dup_cnt"
  ],
  "onet-6980-develop-program-plans-individuals-assist": [
    "cli_cnt",
    "pln_cnt",
    "rev_cnt",
    "goal_ok"
  ],
  "onet-6988-process-contract-cancellations-students-unable": [
    "fee_cts",
    "used_days",
    "term_days",
    "pen_cts"
  ],
  "onet-6994-compile-residents-daily-quantities-supplies": [
    "res_cnt",
    "sup_used",
    "sup_stk",
    "min_stk"
  ],
  "onet-7191-monitor-staffing-levels-games-tables": [
    "tbl_open",
    "dlr_on",
    "min_dlr",
    "brk_need"
  ],
  "onet-7193-prepare-schedules-station-arrangements-keep": [
    "stn_tot",
    "stn_cov",
    "att_cnt",
    "abs_cnt"
  ],
  "onet-7195-establish-policies-issues-type-gambling": [
    "pol_req",
    "pol_pub",
    "reg_ok",
    "rev_days"
  ],
  "onet-7196-track-supplies-money-tables-perform": [
    "open_cts",
    "fill_cts",
    "cred_cts",
    "cls_cts"
  ],
  "onet-7198-monitor-credit-extended-players": [
    "lim_cts",
    "used_cts",
    "req_cts",
    "past_due"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-5202-scope-educational-program-offerings-prepare": [
    "cap_tot",
    "crs_tot",
    "dsc_ok",
    "sch_ok"
  ],
  "onet-5265-prepare-submit-detailed-summary-reports": [
    "br_tot",
    "err_cnt",
    "rpt_sub",
    "sum_ok"
  ],
  "onet-5268-issue-cash-money-orders": [
    "face_cts",
    "fee_cts",
    "max_cts",
    "ord_cnt"
  ],
  "onet-5433-collect-analyze-data-customer-demographics": [
    "min_resp",
    "resp_cnt",
    "seg_cnt",
    "val_cnt"
  ],
  "onet-5434-prepare-reports-findings-illustrating-data": [
    "cht_cnt",
    "fnd_tot",
    "rev_ok",
    "txt_ok"
  ],
  "onet-5436-forecast-track-marketing-sales-trends": [
    "act_cts",
    "fcst_cts",
    "lead_cnt",
    "tol_bps"
  ],
  "onet-5438-measure-effectiveness-marketing-advertising-commun": [
    "conv_cnt",
    "min_roas",
    "rev_cts",
    "spd_cts"
  ],
  "onet-5442-monitor-industry-statistics-follow-trends": [
    "ind_bps",
    "own_bps",
    "src_rev",
    "src_tot"
  ],
  "onet-57-prepare-activity-reports-inform-management": [
    "mile_hit",
    "mile_tot",
    "on_plan",
    "prg_tot"
  ],
  "onet-61-review-analyze-facility-data-aid": [
    "cash_cts",
    "min_cts",
    "rsk_open",
    "util_bps"
  ],
  "onet-638-schedule-client-appointments": [
    "bk_cnt",
    "dbl_bk",
    "no_show",
    "slot_tot"
  ],
  "onet-640-update-maintain-customer-records-beauty": [
    "alg_ok",
    "cli_tot",
    "dup_cnt",
    "rec_upd"
  ],
  "onet-6980-develop-program-plans-individuals-assist": [
    "cli_cnt",
    "goal_ok",
    "pln_cnt",
    "rev_cnt"
  ],
  "onet-6988-process-contract-cancellations-students-unable": [
    "fee_cts",
    "pen_cts",
    "term_days",
    "used_days"
  ],
  "onet-6994-compile-residents-daily-quantities-supplies": [
    "min_stk",
    "res_cnt",
    "sup_stk",
    "sup_used"
  ],
  "onet-7191-monitor-staffing-levels-games-tables": [
    "brk_need",
    "dlr_on",
    "min_dlr",
    "tbl_open"
  ],
  "onet-7193-prepare-schedules-station-arrangements-keep": [
    "abs_cnt",
    "att_cnt",
    "stn_cov",
    "stn_tot"
  ],
  "onet-7195-establish-policies-issues-type-gambling": [
    "pol_pub",
    "pol_req",
    "reg_ok",
    "rev_days"
  ],
  "onet-7196-track-supplies-money-tables-perform": [
    "cls_cts",
    "cred_cts",
    "fill_cts",
    "open_cts"
  ],
  "onet-7198-monitor-credit-extended-players": [
    "lim_cts",
    "past_due",
    "req_cts",
    "used_cts"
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

    def fn_render_edu_scp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["crs_tot"], 1, 2000)
        so = u.int_in(d["sch_ok"], 0, 2000)
        do = u.int_in(d["dsc_ok"], 0, 2000)
        cp = u.int_in(d["cap_tot"], 1, 100000)
        if None in (ct, so, do, cp) or so > ct or do > ct:
            return u.inv(tid, "bad_input")
        sg = ct - so
        dg = ct - do
        return {
            "task_id": tid,
            "status": "valid",
            "sch_gap": sg,
            "dsc_gap": dg,
            "avg_cap": u.div_he(cp, ct),
            "edu_pass": sg == 0 and dg == 0,
        }

    def fn_render_pos_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["br_tot"], 1, 5000)
        rs = u.int_in(d["rpt_sub"], 0, 5000)
        so = u.int_in(d["sum_ok"], 0, 100)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        if None in (bt, rs, so, ec) or rs > bt:
            return u.inv(tid, "bad_input")
        ms = bt - rs
        bps = u.div_he(rs * 10000, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_rpt": ms,
            "sub_bps": bps,
            "pos_pass": ms == 0 and so >= 1 and ec == 0,
        }

    def fn_render_mon_ord(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["ord_cnt"], 1, 1000)
        fc = u.int_in(d["face_cts"], 100, 10**6)
        fe = u.int_in(d["fee_cts"], 0, 10**5)
        mc = u.int_in(d["max_cts"], 1000, 10**6)
        if None in (oc, fc, fe, mc):
            return u.inv(tid, "bad_input")
        tot = oc * (fc + fe)
        over = max(0, fc - mc)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": tot,
            "over_cts": over,
            "ord_ok": over == 0,
        }

    def fn_render_dem_dat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["resp_cnt"], 1, 10**6)
        vc = u.int_in(d["val_cnt"], 0, 10**6)
        sc = u.int_in(d["seg_cnt"], 1, 500)
        mr = u.int_in(d["min_resp"], 1, 100000)
        if None in (rc, vc, sc, mr) or vc > rc:
            return u.inv(tid, "bad_input")
        bps = u.div_he(vc * 10000, rc)
        avg = u.div_he(vc, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "val_bps": bps,
            "per_seg": avg,
            "samp_ok": vc >= mr,
        }

    def fn_render_fnd_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fnd_tot"], 1, 500)
        cc = u.int_in(d["cht_cnt"], 0, 500)
        to = u.int_in(d["txt_ok"], 0, 500)
        ro = u.int_in(d["rev_ok"], 0, 100)
        if None in (ft, cc, to, ro) or cc > ft or to > ft:
            return u.inv(tid, "bad_input")
        nch = ft - cc
        nt = ft - to
        return {
            "task_id": tid,
            "status": "valid",
            "no_cht": nch,
            "no_txt": nt,
            "rpt_pass": nch == 0 and nt == 0 and ro >= 1,
        }

    RENDER_FNS = {
        "onet-5202-scope-educational-program-offerings-prepare": fn_render_edu_scp,
        "onet-5265-prepare-submit-detailed-summary-reports": fn_render_pos_rpt,
        "onet-5268-issue-cash-money-orders": fn_render_mon_ord,
        "onet-5433-collect-analyze-data-customer-demographics": fn_render_dem_dat,
        "onet-5434-prepare-reports-findings-illustrating-data": fn_render_fnd_rpt,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_mkt_trd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fcst_cts"], 1, 10**11)
        ac = u.int_in(d["act_cts"], 0, 10**11)
        tb = u.int_in(d["tol_bps"], 100, 5000)
        lc = u.int_in(d["lead_cnt"], 0, 10**6)
        if None in (fc, ac, tb, lc):
            return u.inv(tid, "bad_input")
        err = abs(ac - fc)
        bps = u.div_he(err * 10000, fc)
        return {
            "task_id": tid,
            "status": "valid",
            "err_cts": err,
            "err_bps": bps,
            "fcst_ok": bps <= tb,
        }

    def fn_render_mkt_eff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["spd_cts"], 1, 10**10)
        rc = u.int_in(d["rev_cts"], 0, 10**11)
        mr = u.int_in(d["min_roas"], 1000, 100000)
        cc = u.int_in(d["conv_cnt"], 1, 10**6)
        if None in (sc, rc, mr, cc):
            return u.inv(tid, "bad_input")
        roas = u.div_he(rc * 10000, sc)
        cpa = u.div_he(sc, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "roas_bps": roas,
            "cpa_cts": cpa,
            "eff_ok": roas >= mr,
        }

    def fn_render_ind_stt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["src_tot"], 1, 500)
        sr = u.int_in(d["src_rev"], 0, 500)
        ib = u.int_in(d["ind_bps"], 0, 10000)
        ob = u.int_in(d["own_bps"], 0, 10000)
        if None in (st, sr, ib, ob) or sr > st:
            return u.inv(tid, "bad_input")
        unr = st - sr
        dl = ob - ib
        return {
            "task_id": tid,
            "status": "valid",
            "unrev": unr,
            "beat_bps": dl,
            "outperf": ob >= ib and unr == 0,
        }

    def fn_render_act_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["prg_tot"], 1, 500)
        op = u.int_in(d["on_plan"], 0, 500)
        mh = u.int_in(d["mile_hit"], 0, 5000)
        mt = u.int_in(d["mile_tot"], 1, 5000)
        if None in (pt, op, mh, mt) or op > pt or mh > mt:
            return u.inv(tid, "bad_input")
        pg = pt - op
        bps = u.div_he(mh * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "off_plan": pg,
            "mile_bps": bps,
            "mgmt_ok": pg == 0 and mh == mt,
        }

    def fn_render_fac_rsk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cash_cts"], 0, 10**11)
        mc = u.int_in(d["min_cts"], 1, 10**11)
        ro = u.int_in(d["rsk_open"], 0, 500)
        ub = u.int_in(d["util_bps"], 0, 10000)
        if None in (cc, mc, ro, ub):
            return u.inv(tid, "bad_input")
        sh = max(0, mc - cc)
        return {
            "task_id": tid,
            "status": "valid",
            "cash_gap": sh,
            "cash_ok": sh == 0,
            "fac_pass": sh == 0 and ro == 0 and ub >= 7000,
        }

    RENDER_FNS = {
        "onet-5436-forecast-track-marketing-sales-trends": fn_render_mkt_trd,
        "onet-5438-measure-effectiveness-marketing-advertising-commun": fn_render_mkt_eff,
        "onet-5442-monitor-industry-statistics-follow-trends": fn_render_ind_stt,
        "onet-57-prepare-activity-reports-inform-management": fn_render_act_rpt,
        "onet-61-review-analyze-facility-data-aid": fn_render_fac_rsk,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_cli_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["slot_tot"], 1, 5000)
        bc = u.int_in(d["bk_cnt"], 0, 5000)
        db = u.int_in(d["dbl_bk"], 0, 500)
        ns = u.int_in(d["no_show"], 0, 5000)
        if None in (st, bc, db, ns) or bc > st or ns > bc:
            return u.inv(tid, "bad_input")
        bps = u.div_he(bc * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slot": st - bc,
            "fill_bps": bps,
            "apt_ok": db == 0 and ns == 0,
        }

    def fn_render_cus_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cli_tot"], 1, 50000)
        ru = u.int_in(d["rec_upd"], 0, 50000)
        ao = u.int_in(d["alg_ok"], 0, 50000)
        dc = u.int_in(d["dup_cnt"], 0, 50000)
        if None in (ct, ru, ao, dc) or ru > ct or ao > ct or dc > ct:
            return u.inv(tid, "bad_input")
        st = ct - ru
        na = ct - ao
        return {
            "task_id": tid,
            "status": "valid",
            "stale_rec": st,
            "no_alg": na,
            "rec_pass": st == 0 and na == 0 and dc == 0,
        }

    def fn_render_ind_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cli_cnt"], 1, 5000)
        pc = u.int_in(d["pln_cnt"], 0, 5000)
        rc = u.int_in(d["rev_cnt"], 0, 5000)
        go = u.int_in(d["goal_ok"], 0, 5000)
        if None in (cc, pc, rc, go) or pc > cc or rc > pc or go > pc:
            return u.inv(tid, "bad_input")
        np = cc - pc
        ur = pc - rc
        return {
            "task_id": tid,
            "status": "valid",
            "no_pln": np,
            "unrev": ur,
            "pln_pass": np == 0 and ur == 0 and go == cc,
        }

    def fn_render_res_can(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fee_cts"], 100, 10**9)
        ud = u.int_in(d["used_days"], 0, 365)
        td = u.int_in(d["term_days"], 1, 365)
        pc = u.int_in(d["pen_cts"], 0, 10**8)
        if None in (fc, ud, td, pc) or ud > td:
            return u.inv(tid, "bad_input")
        rem_d = td - ud
        pro = u.div_he(fc * rem_d, td)
        ref = max(0, pro - pc)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_days": rem_d,
            "ref_cts": ref,
            "has_ref": ref > 0,
        }

    def fn_render_res_sup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["res_cnt"], 1, 5000)
        su = u.int_in(d["sup_used"], 0, 100000)
        ss = u.int_in(d["sup_stk"], 0, 100000)
        ms = u.int_in(d["min_stk"], 1, 100000)
        if None in (rc, su, ss, ms) or su > ss:
            return u.inv(tid, "bad_input")
        end = ss - su
        per = u.div_he(su, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "end_stk": end,
            "per_res": per,
            "reorder": end < ms,
        }

    RENDER_FNS = {
        "onet-638-schedule-client-appointments": fn_render_cli_apt,
        "onet-640-update-maintain-customer-records-beauty": fn_render_cus_rec,
        "onet-6980-develop-program-plans-individuals-assist": fn_render_ind_pln,
        "onet-6988-process-contract-cancellations-students-unable": fn_render_res_can,
        "onet-6994-compile-residents-daily-quantities-supplies": fn_render_res_sup,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_tbl_stf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        to = u.int_in(d["tbl_open"], 1, 500)
        do = u.int_in(d["dlr_on"], 0, 2000)
        md = u.int_in(d["min_dlr"], 1, 2000)
        bn = u.int_in(d["brk_need"], 0, 500)
        if None in (to, do, md, bn):
            return u.inv(tid, "bad_input")
        req_d = max(md, to + bn)
        gap = max(0, req_d - do)
        return {
            "task_id": tid,
            "status": "valid",
            "req_dlr": req_d,
            "dlr_gap": gap,
            "stf_ok": gap == 0,
        }

    def fn_render_stn_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stn_tot"], 1, 500)
        sc = u.int_in(d["stn_cov"], 0, 500)
        ac = u.int_in(d["att_cnt"], 0, 2000)
        ab = u.int_in(d["abs_cnt"], 0, 2000)
        if None in (st, sc, ac, ab) or sc > st:
            return u.inv(tid, "bad_input")
        ug = st - sc
        tot = ac + ab
        bps = u.div_he(ac * 10000, tot) if tot > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "uncov_stn": ug,
            "att_bps": bps,
            "sch_ok": ug == 0 and ab == 0,
        }

    def fn_render_gmb_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["pol_req"], 1, 500)
        pp = u.int_in(d["pol_pub"], 0, 500)
        ro = u.int_in(d["reg_ok"], 0, 100)
        rd = u.int_in(d["rev_days"], 0, 3650)
        if None in (pr, pp, ro, rd) or pp > pr:
            return u.inv(tid, "bad_input")
        pg = pr - pp
        return {
            "task_id": tid,
            "status": "valid",
            "pol_gap": pg,
            "pol_pass": pg == 0 and ro >= 1 and rd <= 365,
        }

    def fn_render_tbl_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["open_cts"], 0, 10**10)
        fc = u.int_in(d["fill_cts"], 0, 10**10)
        cr = u.int_in(d["cred_cts"], 0, 10**10)
        cc = u.int_in(d["cls_cts"], 0, 10**10)
        if None in (oc, fc, cr, cc):
            return u.inv(tid, "bad_input")
        net = cc + cr - oc - fc
        return {
            "task_id": tid,
            "status": "valid",
            "win_cts": net,
            "house_win": net >= 0,
        }

    def fn_render_ply_crd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lim_cts"], 100, 10**10)
        uc = u.int_in(d["used_cts"], 0, 10**10)
        rc = u.int_in(d["req_cts"], 1, 10**10)
        pd = u.int_in(d["past_due"], 0, 10**10)
        if None in (lc, uc, rc, pd):
            return u.inv(tid, "bad_input")
        av = max(0, lc - uc)
        return {
            "task_id": tid,
            "status": "valid",
            "avail_cts": av,
            "approve": rc <= av and pd == 0,
        }

    RENDER_FNS = {
        "onet-7191-monitor-staffing-levels-games-tables": fn_render_tbl_stf,
        "onet-7193-prepare-schedules-station-arrangements-keep": fn_render_stn_sch,
        "onet-7195-establish-policies-issues-type-gambling": fn_render_gmb_pol,
        "onet-7196-track-supplies-money-tables-perform": fn_render_tbl_mon,
        "onet-7198-monitor-credit-extended-players": fn_render_ply_crd,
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
