#!/usr/bin/env python3
"""Deterministic renderer for cap-table-dilution-check."""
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
  "cap-table-dilution-check": "cap-table-dilution-check",
  "contract-renewal-calendar": "contract-renewal-calendar",
  "hr-biz-agency-fee-guarantee-calc": "hr-biz-agency-fee-guarantee-calc",
  "hr-biz-board-headcount-variance": "hr-biz-board-headcount-variance",
  "hr-biz-commuter-parking-lot-wait": "hr-biz-commuter-parking-lot-wait",
  "hr-biz-conference-booths-staffing": "hr-biz-conference-booths-staffing",
  "kpi-weekly-table": "kpi-weekly-table",
  "okr-progress-rollup": "okr-progress-rollup",
  "onet-1000-prepare-personnel-forecast-project-employment": "onet-1000-prepare-personnel-forecast-project-employment",
  "onet-1005-develop-administer-special-projects-areas": "onet-1005-develop-administer-special-projects-areas",
  "onet-10873-review-company-contracts-actions-required": "onet-10873-review-company-contracts-actions-required",
  "onet-1130-evaluate-staff-volunteers-programs-quality": "onet-1130-evaluate-staff-volunteers-programs-quality",
  "onet-1212-review-event-bills-accuracy-approve": "onet-1212-review-event-bills-accuracy-approve",
  "onet-12865-collect-fees-commissions-payments-according": "onet-12865-collect-fees-commissions-payments-according",
  "onet-12868-schedule-promotional-performance-engagements-clie": "onet-12868-schedule-promotional-performance-engagements-clie",
  "onet-13138-assign-schedules-following-requirements-quality": "onet-13138-assign-schedules-following-requirements-quality",
  "onet-15423-document-testing-methodologies-criteria": "onet-15423-document-testing-methodologies-criteria",
  "onet-15436-record-review-maintain-daily-logs": "onet-15436-record-review-maintain-daily-logs",
  "onet-15444-develop-operating-plans-schedules-geothermal": "onet-15444-develop-operating-plans-schedules-geothermal",
  "onet-15456-review-logs-datasheets-reports-adequate": "onet-15456-review-logs-datasheets-reports-adequate"
}
REQ_FIELDS = {
  "cap-table-dilution-check": [
    "pre_sh",
    "new_sh",
    "own_sh",
    "pre_val"
  ],
  "contract-renewal-calendar": [
    "contracts_spec",
    "as_of_date"
  ],
  "hr-biz-agency-fee-guarantee-calc": [
    "fee_cts",
    "guar_days",
    "stay_days",
    "reb_bps"
  ],
  "hr-biz-board-headcount-variance": [
    "plan_hc",
    "act_hc",
    "open_req",
    "attr_cnt"
  ],
  "hr-biz-commuter-parking-lot-wait": [
    "cap_sp",
    "iss_prm",
    "wait_cnt",
    "avg_swp"
  ],
  "hr-biz-conference-booths-staffing": [
    "slot_tot",
    "cov_slot",
    "stf_cnt",
    "min_per"
  ],
  "kpi-weekly-table": [
    "prev_val",
    "cur_val",
    "tgt_val",
    "warn_bps"
  ],
  "okr-progress-rollup": [
    "kr1_bps",
    "kr2_bps",
    "w1_bps",
    "w2_bps"
  ],
  "onet-1000-prepare-personnel-forecast-project-employment": [
    "cur_hc",
    "grow_bps",
    "attr_bps",
    "int_fill"
  ],
  "onet-1005-develop-administer-special-projects-areas": [
    "proj_tot",
    "on_trk",
    "bud_cts",
    "spd_cts"
  ],
  "onet-10873-review-company-contracts-actions-required": [
    "ctr_tot",
    "eeo_ok",
    "act_req",
    "act_done"
  ],
  "onet-1130-evaluate-staff-volunteers-programs-quality": [
    "rev_tot",
    "met_std",
    "avg_scr",
    "min_scr"
  ],
  "onet-1212-review-event-bills-accuracy-approve": [
    "bill_cts",
    "po_cts",
    "tax_cts",
    "var_cap"
  ],
  "onet-12865-collect-fees-commissions-payments-according": [
    "gross_cts",
    "comm_bps",
    "recv_cts",
    "fee_cts"
  ],
  "onet-12868-schedule-promotional-performance-engagements-clie": [
    "req_cnt",
    "book_cnt",
    "conf_cnt",
    "ovlp_cnt"
  ],
  "onet-13138-assign-schedules-following-requirements-quality": [
    "shf_tot",
    "cov_shf",
    "ot_hrs",
    "cap_ot"
  ],
  "onet-15423-document-testing-methodologies-criteria": [
    "proc_tot",
    "doc_cnt",
    "crit_ok",
    "rev_ok"
  ],
  "onet-15436-record-review-maintain-daily-logs": [
    "days_tot",
    "log_cnt",
    "rev_cnt",
    "mnt_open"
  ],
  "onet-15444-develop-operating-plans-schedules-geothermal": [
    "well_cnt",
    "mw_plan",
    "mw_act",
    "out_hrs"
  ],
  "onet-15456-review-logs-datasheets-reports-adequate": [
    "unit_out",
    "unit_min",
    "abn_cnt",
    "log_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cap-table-dilution-check": [
    "new_sh",
    "own_sh",
    "pre_sh",
    "pre_val"
  ],
  "contract-renewal-calendar": [
    "as_of_date",
    "contracts_spec"
  ],
  "hr-biz-agency-fee-guarantee-calc": [
    "fee_cts",
    "guar_days",
    "reb_bps",
    "stay_days"
  ],
  "hr-biz-board-headcount-variance": [
    "act_hc",
    "attr_cnt",
    "open_req",
    "plan_hc"
  ],
  "hr-biz-commuter-parking-lot-wait": [
    "avg_swp",
    "cap_sp",
    "iss_prm",
    "wait_cnt"
  ],
  "hr-biz-conference-booths-staffing": [
    "cov_slot",
    "min_per",
    "slot_tot",
    "stf_cnt"
  ],
  "kpi-weekly-table": [
    "cur_val",
    "prev_val",
    "tgt_val",
    "warn_bps"
  ],
  "okr-progress-rollup": [
    "kr1_bps",
    "kr2_bps",
    "w1_bps",
    "w2_bps"
  ],
  "onet-1000-prepare-personnel-forecast-project-employment": [
    "attr_bps",
    "cur_hc",
    "grow_bps",
    "int_fill"
  ],
  "onet-1005-develop-administer-special-projects-areas": [
    "bud_cts",
    "on_trk",
    "proj_tot",
    "spd_cts"
  ],
  "onet-10873-review-company-contracts-actions-required": [
    "act_done",
    "act_req",
    "ctr_tot",
    "eeo_ok"
  ],
  "onet-1130-evaluate-staff-volunteers-programs-quality": [
    "avg_scr",
    "met_std",
    "min_scr",
    "rev_tot"
  ],
  "onet-1212-review-event-bills-accuracy-approve": [
    "bill_cts",
    "po_cts",
    "tax_cts",
    "var_cap"
  ],
  "onet-12865-collect-fees-commissions-payments-according": [
    "comm_bps",
    "fee_cts",
    "gross_cts",
    "recv_cts"
  ],
  "onet-12868-schedule-promotional-performance-engagements-clie": [
    "book_cnt",
    "conf_cnt",
    "ovlp_cnt",
    "req_cnt"
  ],
  "onet-13138-assign-schedules-following-requirements-quality": [
    "cap_ot",
    "cov_shf",
    "ot_hrs",
    "shf_tot"
  ],
  "onet-15423-document-testing-methodologies-criteria": [
    "crit_ok",
    "doc_cnt",
    "proc_tot",
    "rev_ok"
  ],
  "onet-15436-record-review-maintain-daily-logs": [
    "days_tot",
    "log_cnt",
    "mnt_open",
    "rev_cnt"
  ],
  "onet-15444-develop-operating-plans-schedules-geothermal": [
    "mw_act",
    "mw_plan",
    "out_hrs",
    "well_cnt"
  ],
  "onet-15456-review-logs-datasheets-reports-adequate": [
    "abn_cnt",
    "log_ok",
    "unit_min",
    "unit_out"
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
        "cap_dil": "cap-table-dilution-check",
        "ctr_ren": "contract-renewal-calendar",
        "ag_reb": "hr-biz-agency-fee-guarantee-calc",
        "hc_var": "hr-biz-board-headcount-variance",
        "prk_wt": "hr-biz-commuter-parking-lot-wait",
    }

    def fn_render_cap_dil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ps = u.int_in(d["pre_sh"], 1, 10**9)
        ns = u.int_in(d["new_sh"], 0, 10**9)
        os = u.int_in(d["own_sh"], 0, 10**9)
        pv = u.int_in(d["pre_val"], 1, 10**11)
        if None in (ps, ns, os, pv) or os > ps:
            return u.inv(tid, "bad_input")
        post_sh = ps + ns
        pre_bps = u.div_he(os * 10000, ps)
        post_bps = u.div_he(os * 10000, post_sh)
        return {
            "task_id": tid,
            "status": "valid",
            "post_sh": post_sh,
            "pre_bps": pre_bps,
            "post_bps": post_bps,
            "dil_bps": pre_bps - post_bps,
        }

    def fn_render_ctr_ren(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["contracts_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        as_of = u.parse_date(d["as_of_date"])
        if as_of is None:
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in s.split(";") if p.strip()]
        if not parts:
            return u.inv(tid, "bad_input")
        seen = set()
        auto_cnt = 0
        missed = []
        events = []
        for entry in parts:
            cols = [c.strip() for c in entry.split("|")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            vend, end_s, not_s, auto_s = cols
            if not vend or len(vend) > 40 or not all(ch.isalnum() or ch in "_-" for ch in vend) or vend in seen:
                return u.inv(tid, "bad_input")
            end_dt = u.parse_date(end_s)
            nd = u.csv_int(not_s, 1, 365)
            ar = u.csv_bool(auto_s)
            if end_dt is None or nd is None or ar is None:
                return u.inv(tid, "bad_input")
            seen.add(vend)
            opt_ord = end_dt.toordinal() - nd
            opt_dt = type(end_dt).fromordinal(opt_ord).isoformat()
            if ar:
                auto_cnt += 1
                if opt_ord < as_of.toordinal():
                    missed.append(vend)
            events.append((opt_dt, vend, "VEVENT/" + vend + "/" + opt_dt.replace("-", "")))
        missed.sort()
        events.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "contract_count": len(parts),
            "auto_renew_count": auto_cnt,
            "missed_vendors": missed,
            "ics_events": [e[2] for e in events],
            "all_on_time": len(missed) == 0,
        }

    def fn_render_ag_reb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fee_cts"], 100, 10**9)
        gd = u.int_in(d["guar_days"], 30, 365)
        sd = u.int_in(d["stay_days"], 0, 3650)
        rb = u.int_in(d["reb_bps"], 0, 10000)
        if None in (fc, gd, sd, rb):
            return u.inv(tid, "bad_input")
        elig = sd < gd
        reb = u.div_he(fc * rb, 10000) if elig else 0
        return {
            "task_id": tid,
            "status": "valid",
            "reb_elig": elig,
            "reb_cts": reb,
            "net_fee": fc - reb,
        }

    def fn_render_hc_var(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ph = u.int_in(d["plan_hc"], 1, 100000)
        ah = u.int_in(d["act_hc"], 0, 100000)
        oq = u.int_in(d["open_req"], 0, 50000)
        ac = u.int_in(d["attr_cnt"], 0, 50000)
        if None in (ph, ah, oq, ac):
            return u.inv(tid, "bad_input")
        var = ah - ph
        proj = ah + oq - ac
        return {
            "task_id": tid,
            "status": "valid",
            "hc_var": var,
            "proj_hc": proj,
            "over_plan": ah > ph,
        }

    def fn_render_prk_wt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cap_sp"], 1, 10000)
        ip = u.int_in(d["iss_prm"], 0, 20000)
        wc = u.int_in(d["wait_cnt"], 0, 20000)
        sw = u.int_in(d["avg_swp"], 0, 10000)
        if None in (cs, ip, wc, sw):
            return u.inv(tid, "bad_input")
        free = max(0, cs - sw)
        asgn = min(free, wc)
        return {
            "task_id": tid,
            "status": "valid",
            "free_sp": free,
            "asgn_cnt": asgn,
            "rem_wait": wc - asgn,
        }

    RENDER_FNS = {
        "cap-table-dilution-check": fn_render_cap_dil,
        "contract-renewal-calendar": fn_render_ctr_ren,
        "hr-biz-agency-fee-guarantee-calc": fn_render_ag_reb,
        "hr-biz-board-headcount-variance": fn_render_hc_var,
        "hr-biz-commuter-parking-lot-wait": fn_render_prk_wt,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "bth_stf": "hr-biz-conference-booths-staffing",
        "kpi_wow": "kpi-weekly-table",
        "okr_rlp": "okr-progress-rollup",
        "per_frc": "onet-1000-prepare-personnel-forecast-project-employment",
        "spc_prj": "onet-1005-develop-administer-special-projects-areas",
    }

    def fn_render_bth_stf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["slot_tot"], 1, 500)
        cs = u.int_in(d["cov_slot"], 0, 500)
        sc = u.int_in(d["stf_cnt"], 1, 500)
        mp = u.int_in(d["min_per"], 1, 50)
        if None in (st, cs, sc, mp) or cs > st:
            return u.inv(tid, "bad_input")
        gap = st - cs
        bps = u.div_he(cs * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_slot": gap,
            "cov_bps": bps,
            "stf_pass": gap == 0 and sc >= mp,
        }

    def fn_render_kpi_wow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pv = u.int_in(d["prev_val"], 1, 10**9)
        cv = u.int_in(d["cur_val"], 0, 10**9)
        tv = u.int_in(d["tgt_val"], 1, 10**9)
        wb = u.int_in(d["warn_bps"], 100, 10000)
        if None in (pv, cv, tv, wb):
            return u.inv(tid, "bad_input")
        dl = cv - pv
        bps = u.div_he(dl * 10000, pv)
        return {
            "task_id": tid,
            "status": "valid",
            "delta": dl,
            "wow_bps": bps,
            "on_tgt": cv >= tv,
            "drop_alrt": bps < -wb,
        }

    def fn_render_okr_rlp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        k1 = u.int_in(d["kr1_bps"], 0, 10000)
        k2 = u.int_in(d["kr2_bps"], 0, 10000)
        w1 = u.int_in(d["w1_bps"], 1, 10000)
        w2 = u.int_in(d["w2_bps"], 1, 10000)
        if None in (k1, k2, w1, w2) or w1 + w2 != 10000:
            return u.inv(tid, "bad_input")
        tot = u.div_he(k1 * w1 + k2 * w2, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "obj_bps": tot,
            "on_track": tot >= 7000,
        }

    def fn_render_per_frc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["cur_hc"], 1, 100000)
        gb = u.int_in(d["grow_bps"], 0, 10000)
        ab = u.int_in(d["attr_bps"], 0, 5000)
        fl = u.int_in(d["int_fill"], 0, 50000)
        if None in (ch, gb, ab, fl):
            return u.inv(tid, "bad_input")
        add = u.div_he(ch * gb, 10000)
        rep = u.div_he(ch * ab, 10000)
        ext = max(0, add + rep - fl)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_hire": add + rep,
            "ext_hire": ext,
            "end_hc": ch + add,
        }

    def fn_render_spc_prj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["proj_tot"], 1, 500)
        ot = u.int_in(d["on_trk"], 0, 500)
        bc = u.int_in(d["bud_cts"], 100, 10**10)
        sc = u.int_in(d["spd_cts"], 0, 10**10)
        if None in (pt, ot, bc, sc) or ot > pt:
            return u.inv(tid, "bad_input")
        at_r = pt - ot
        over = max(0, sc - bc)
        return {
            "task_id": tid,
            "status": "valid",
            "at_risk": at_r,
            "over_cts": over,
            "prog_ok": at_r == 0 and over == 0,
        }

    RENDER_FNS = {
        "hr-biz-conference-booths-staffing": fn_render_bth_stf,
        "kpi-weekly-table": fn_render_kpi_wow,
        "okr-progress-rollup": fn_render_okr_rlp,
        "onet-1000-prepare-personnel-forecast-project-employment": fn_render_per_frc,
        "onet-1005-develop-administer-special-projects-areas": fn_render_spc_prj,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "eeo_ctr": "onet-10873-review-company-contracts-actions-required",
        "stf_evl": "onet-1130-evaluate-staff-volunteers-programs-quality",
        "evt_bil": "onet-1212-review-event-bills-accuracy-approve",
        "fee_col": "onet-12865-collect-fees-commissions-payments-according",
        "pro_sch": "onet-12868-schedule-promotional-performance-engagements-clie",
    }

    def fn_render_eeo_ctr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["ctr_tot"], 1, 5000)
        eo = u.int_in(d["eeo_ok"], 0, 5000)
        ar = u.int_in(d["act_req"], 0, 5000)
        ad = u.int_in(d["act_done"], 0, 5000)
        if None in (ct, eo, ar, ad) or eo > ct or ad > ar:
            return u.inv(tid, "bad_input")
        cg = ct - eo
        ag = ar - ad
        return {
            "task_id": tid,
            "status": "valid",
            "eeo_gap": cg,
            "act_open": ag,
            "eeo_pass": cg == 0 and ag == 0,
        }

    def fn_render_stf_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rev_tot"], 1, 5000)
        ms = u.int_in(d["met_std"], 0, 5000)
        av = u.int_in(d["avg_scr"], 0, 100)
        mn = u.int_in(d["min_scr"], 50, 100)
        if None in (rt, ms, av, mn) or ms > rt:
            return u.inv(tid, "bad_input")
        bl = rt - ms
        bps = u.div_he(ms * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "below_cnt": bl,
            "met_bps": bps,
            "eval_ok": bl == 0 and av >= mn,
        }

    def fn_render_evt_bil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bill_cts"], 1, 10**10)
        pc = u.int_in(d["po_cts"], 1, 10**10)
        tc = u.int_in(d["tax_cts"], 0, 10**9)
        vc = u.int_in(d["var_cap"], 0, 10**8)
        if None in (bc, pc, tc, vc):
            return u.inv(tid, "bad_input")
        tot = bc + tc
        var = abs(bc - pc)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": tot,
            "var_cts": var,
            "approve": var <= vc,
        }

    def fn_render_fee_col(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["gross_cts"], 1, 10**11)
        cb = u.int_in(d["comm_bps"], 0, 5000)
        rc = u.int_in(d["recv_cts"], 0, 10**11)
        fc = u.int_in(d["fee_cts"], 0, 10**9)
        if None in (gc, cb, rc, fc):
            return u.inv(tid, "bad_input")
        due = u.div_he(gc * cb, 10000) + fc
        bal = max(0, due - rc)
        return {
            "task_id": tid,
            "status": "valid",
            "due_cts": due,
            "bal_cts": bal,
            "settled": rc >= due,
        }

    def fn_render_pro_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["req_cnt"], 1, 2000)
        bc = u.int_in(d["book_cnt"], 0, 2000)
        cc = u.int_in(d["conf_cnt"], 0, 2000)
        oc = u.int_in(d["ovlp_cnt"], 0, 2000)
        if None in (rc, bc, cc, oc) or bc > rc or cc > bc:
            return u.inv(tid, "bad_input")
        ub = rc - bc
        uc = bc - cc
        return {
            "task_id": tid,
            "status": "valid",
            "unbook": ub,
            "unconf": uc,
            "sch_pass": ub == 0 and uc == 0 and oc == 0,
        }

    RENDER_FNS = {
        "onet-10873-review-company-contracts-actions-required": fn_render_eeo_ctr,
        "onet-1130-evaluate-staff-volunteers-programs-quality": fn_render_stf_evl,
        "onet-1212-review-event-bills-accuracy-approve": fn_render_evt_bil,
        "onet-12865-collect-fees-commissions-payments-according": fn_render_fee_col,
        "onet-12868-schedule-promotional-performance-engagements-clie": fn_render_pro_sch,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "wrk_sch": "onet-13138-assign-schedules-following-requirements-quality",
        "tst_doc": "onet-15423-document-testing-methodologies-criteria",
        "dly_log": "onet-15436-record-review-maintain-daily-logs",
        "geo_ops": "onet-15444-develop-operating-plans-schedules-geothermal",
        "prd_log": "onet-15456-review-logs-datasheets-reports-adequate",
    }

    def fn_render_wrk_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["shf_tot"], 1, 5000)
        cs = u.int_in(d["cov_shf"], 0, 5000)
        oh = u.int_in(d["ot_hrs"], 0, 5000)
        co = u.int_in(d["cap_ot"], 0, 5000)
        if None in (st, cs, oh, co) or cs > st:
            return u.inv(tid, "bad_input")
        unc = st - cs
        ov = max(0, oh - co)
        return {
            "task_id": tid,
            "status": "valid",
            "uncov": unc,
            "over_ot": ov,
            "sch_ok": unc == 0 and ov == 0,
        }

    def fn_render_tst_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["proc_tot"], 1, 2000)
        dc = u.int_in(d["doc_cnt"], 0, 2000)
        co = u.int_in(d["crit_ok"], 0, 2000)
        ro = u.int_in(d["rev_ok"], 0, 2000)
        if None in (pt, dc, co, ro) or dc > pt or co > dc or ro > dc:
            return u.inv(tid, "bad_input")
        ud = pt - dc
        bps = u.div_he(dc * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "undoc": ud,
            "doc_bps": bps,
            "doc_pass": ud == 0 and co == pt and ro == pt,
        }

    def fn_render_dly_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["days_tot"], 1, 366)
        lc = u.int_in(d["log_cnt"], 0, 366)
        rc = u.int_in(d["rev_cnt"], 0, 366)
        mo = u.int_in(d["mnt_open"], 0, 500)
        if None in (dt, lc, rc, mo) or lc > dt or rc > lc:
            return u.inv(tid, "bad_input")
        ml = dt - lc
        ur = lc - rc
        return {
            "task_id": tid,
            "status": "valid",
            "miss_log": ml,
            "unrev": ur,
            "log_pass": ml == 0 and ur == 0 and mo == 0,
        }

    def fn_render_geo_ops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wc = u.int_in(d["well_cnt"], 1, 500)
        mp = u.int_in(d["mw_plan"], 1, 50000)
        ma = u.int_in(d["mw_act"], 0, 50000)
        oh = u.int_in(d["out_hrs"], 0, 8760)
        if None in (wc, mp, ma, oh):
            return u.inv(tid, "bad_input")
        sh = max(0, mp - ma)
        bps = u.div_he(ma * 10000, mp)
        return {
            "task_id": tid,
            "status": "valid",
            "mw_short": sh,
            "ach_bps": bps,
            "geo_pass": sh == 0 and oh <= 24,
        }

    def fn_render_prd_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uo = u.int_in(d["unit_out"], 0, 10**7)
        um = u.int_in(d["unit_min"], 1, 10**7)
        ac = u.int_in(d["abn_cnt"], 0, 5000)
        lo = u.int_in(d["log_ok"], 0, 100)
        if None in (uo, um, ac, lo):
            return u.inv(tid, "bad_input")
        sh = max(0, um - uo)
        return {
            "task_id": tid,
            "status": "valid",
            "unit_gap": sh,
            "prod_ok": sh == 0 and ac == 0 and lo >= 1,
        }

    RENDER_FNS = {
        "onet-13138-assign-schedules-following-requirements-quality": fn_render_wrk_sch,
        "onet-15423-document-testing-methodologies-criteria": fn_render_tst_doc,
        "onet-15436-record-review-maintain-daily-logs": fn_render_dly_log,
        "onet-15444-develop-operating-plans-schedules-geothermal": fn_render_geo_ops,
        "onet-15456-review-logs-datasheets-reports-adequate": fn_render_prd_log,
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
