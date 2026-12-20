#!/usr/bin/env python3
"""Clean-room independent verifier for cap-table-dilution-check."""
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

    def fn_check_cap_dil(tid, d, u):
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
        p = u.int_in(d["pre_sh"], 1, 10**9)
        n = u.int_in(d["new_sh"], 0, 10**9)
        o = u.int_in(d["own_sh"], 0, 10**9)
        v = u.int_in(d["pre_val"], 1, 10**11)
        if any(x is None for x in (p, n, o, v)) or o > p:
            return u.inv(tid, "bad_input")
        tot = p + n
        b1 = rhe(o * 10000, p)
        b2 = rhe(o * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "post_sh": tot,
            "pre_bps": b1,
            "post_bps": b2,
            "dil_bps": b1 - b2,
        }

    def fn_check_ctr_ren(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        spec = d["contracts_spec"]
        if not isinstance(spec, str) or not spec.isascii() or "\n" in spec or "\r" in spec:
            return u.inv(tid, "bad_input")
        txt = spec.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        ref_dt = u.parse_date(d["as_of_date"])
        if ref_dt is None:
            return u.inv(tid, "bad_input")
        chunks = [x.strip() for x in txt.split(";") if x.strip()]
        if not chunks:
            return u.inv(tid, "bad_input")
        vendors = set()
        ar_tot = 0
        late = []
        ev_rows = []
        ref_ord = ref_dt.toordinal()
        for row in chunks:
            flds = [x.strip() for x in row.split("|")]
            if len(flds) != 4:
                return u.inv(tid, "bad_input")
            v_id, d_end, n_str, a_str = flds
            if not v_id or len(v_id) > 40 or v_id in vendors:
                return u.inv(tid, "bad_input")
            for ch in v_id:
                if not (ch.isalnum() or ch in ("_", "-")):
                    return u.inv(tid, "bad_input")
            dt_end = u.parse_date(d_end)
            n_days = u.csv_int(n_str, 1, 365)
            is_ar = u.csv_bool(a_str)
            if dt_end is None or n_days is None or is_ar is None:
                return u.inv(tid, "bad_input")
            vendors.add(v_id)
            cut_ord = dt_end.toordinal() - n_days
            cut_iso = type(dt_end).fromordinal(cut_ord).isoformat()
            if is_ar:
                ar_tot += 1
                if cut_ord < ref_ord:
                    late.append(v_id)
            ev_rows.append((cut_iso, v_id, f"VEVENT/{v_id}/{cut_iso.replace('-', '')}"))
        late_sorted = sorted(late)
        ev_rows.sort(key=lambda item: (item[0], item[1]))
        return {
            "task_id": tid,
            "status": "valid",
            "contract_count": len(chunks),
            "auto_renew_count": ar_tot,
            "missed_vendors": late_sorted,
            "ics_events": [item[2] for item in ev_rows],
            "all_on_time": not late_sorted,
        }

    def fn_check_ag_reb(tid, d, u):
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
        f = u.int_in(d["fee_cts"], 100, 10**9)
        g = u.int_in(d["guar_days"], 30, 365)
        s = u.int_in(d["stay_days"], 0, 3650)
        r = u.int_in(d["reb_bps"], 0, 10000)
        if any(x is None for x in (f, g, s, r)):
            return u.inv(tid, "bad_input")
        ok = s < g
        amt = rhe(f * r, 10000) if ok else 0
        return {
            "task_id": tid,
            "status": "valid",
            "reb_elig": ok,
            "reb_cts": amt,
            "net_fee": f - amt,
        }

    def fn_check_hc_var(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["plan_hc"], 1, 100000)
        a = u.int_in(d["act_hc"], 0, 100000)
        o = u.int_in(d["open_req"], 0, 50000)
        r = u.int_in(d["attr_cnt"], 0, 50000)
        if any(x is None for x in (p, a, o, r)):
            return u.inv(tid, "bad_input")
        df = a - p
        end_h = (a + o) - r
        return {
            "task_id": tid,
            "status": "valid",
            "hc_var": df,
            "proj_hc": end_h,
            "over_plan": df > 0,
        }

    def fn_check_prk_wt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cap_sp"], 1, 10000)
        p = u.int_in(d["iss_prm"], 0, 20000)
        w = u.int_in(d["wait_cnt"], 0, 20000)
        s = u.int_in(d["avg_swp"], 0, 10000)
        if any(x is None for x in (c, p, w, s)):
            return u.inv(tid, "bad_input")
        av = c - s if c > s else 0
        mv = av if av <= w else w
        return {
            "task_id": tid,
            "status": "valid",
            "free_sp": av,
            "asgn_cnt": mv,
            "rem_wait": w - mv,
        }

    CHECK_FNS = {
        "cap-table-dilution-check": fn_check_cap_dil,
        "contract-renewal-calendar": fn_check_ctr_ren,
        "hr-biz-agency-fee-guarantee-calc": fn_check_ag_reb,
        "hr-biz-board-headcount-variance": fn_check_hc_var,
        "hr-biz-commuter-parking-lot-wait": fn_check_prk_wt,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "bth_stf": "hr-biz-conference-booths-staffing",
        "kpi_wow": "kpi-weekly-table",
        "okr_rlp": "okr-progress-rollup",
        "per_frc": "onet-1000-prepare-personnel-forecast-project-employment",
        "spc_prj": "onet-1005-develop-administer-special-projects-areas",
    }

    def fn_check_bth_stf(tid, d, u):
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
        t = u.int_in(d["slot_tot"], 1, 500)
        c = u.int_in(d["cov_slot"], 0, 500)
        s = u.int_in(d["stf_cnt"], 1, 500)
        m = u.int_in(d["min_per"], 1, 50)
        if any(x is None for x in (t, c, s, m)) or c > t:
            return u.inv(tid, "bad_input")
        unc = t - c
        rate = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_slot": unc,
            "cov_bps": rate,
            "stf_pass": (unc == 0) and not (s < m),
        }

    def fn_check_kpi_wow(tid, d, u):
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
        p = u.int_in(d["prev_val"], 1, 10**9)
        c = u.int_in(d["cur_val"], 0, 10**9)
        t = u.int_in(d["tgt_val"], 1, 10**9)
        w = u.int_in(d["warn_bps"], 100, 10000)
        if any(x is None for x in (p, c, t, w)):
            return u.inv(tid, "bad_input")
        df = c - p
        chg = rhe(df * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "delta": df,
            "wow_bps": chg,
            "on_tgt": not (c < t),
            "drop_alrt": chg < (0 - w),
        }

    def fn_check_okr_rlp(tid, d, u):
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
        a = u.int_in(d["kr1_bps"], 0, 10000)
        b = u.int_in(d["kr2_bps"], 0, 10000)
        x = u.int_in(d["w1_bps"], 1, 10000)
        y = u.int_in(d["w2_bps"], 1, 10000)
        if any(v is None for v in (a, b, x, y)) or (x + y) != 10000:
            return u.inv(tid, "bad_input")
        sc = rhe(a * x + b * y, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "obj_bps": sc,
            "on_track": sc > 6999,
        }

    def fn_check_per_frc(tid, d, u):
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
        h = u.int_in(d["cur_hc"], 1, 100000)
        g = u.int_in(d["grow_bps"], 0, 10000)
        a = u.int_in(d["attr_bps"], 0, 5000)
        f = u.int_in(d["int_fill"], 0, 50000)
        if any(x is None for x in (h, g, a, f)):
            return u.inv(tid, "bad_input")
        nw = rhe(h * g, 10000)
        rp = rhe(h * a, 10000)
        gr = nw + rp
        ex = gr - f if gr > f else 0
        return {
            "task_id": tid,
            "status": "valid",
            "gross_hire": gr,
            "ext_hire": ex,
            "end_hc": h + nw,
        }

    def fn_check_spc_prj(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["proj_tot"], 1, 500)
        o = u.int_in(d["on_trk"], 0, 500)
        b = u.int_in(d["bud_cts"], 100, 10**10)
        s = u.int_in(d["spd_cts"], 0, 10**10)
        if any(x is None for x in (p, o, b, s)) or o > p:
            return u.inv(tid, "bad_input")
        rk = p - o
        ov = s - b if s > b else 0
        return {
            "task_id": tid,
            "status": "valid",
            "at_risk": rk,
            "over_cts": ov,
            "prog_ok": (rk + ov) == 0,
        }

    CHECK_FNS = {
        "hr-biz-conference-booths-staffing": fn_check_bth_stf,
        "kpi-weekly-table": fn_check_kpi_wow,
        "okr-progress-rollup": fn_check_okr_rlp,
        "onet-1000-prepare-personnel-forecast-project-employment": fn_check_per_frc,
        "onet-1005-develop-administer-special-projects-areas": fn_check_spc_prj,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "eeo_ctr": "onet-10873-review-company-contracts-actions-required",
        "stf_evl": "onet-1130-evaluate-staff-volunteers-programs-quality",
        "evt_bil": "onet-1212-review-event-bills-accuracy-approve",
        "fee_col": "onet-12865-collect-fees-commissions-payments-according",
        "pro_sch": "onet-12868-schedule-promotional-performance-engagements-clie",
    }

    def fn_check_eeo_ctr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ctr_tot"], 1, 5000)
        e = u.int_in(d["eeo_ok"], 0, 5000)
        r = u.int_in(d["act_req"], 0, 5000)
        a = u.int_in(d["act_done"], 0, 5000)
        if any(x is None for x in (t, e, r, a)) or e > t or a > r:
            return u.inv(tid, "bad_input")
        g1 = t - e
        g2 = r - a
        return {
            "task_id": tid,
            "status": "valid",
            "eeo_gap": g1,
            "act_open": g2,
            "eeo_pass": (g1 + g2) == 0,
        }

    def fn_check_stf_evl(tid, d, u):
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
        t = u.int_in(d["rev_tot"], 1, 5000)
        m = u.int_in(d["met_std"], 0, 5000)
        a = u.int_in(d["avg_scr"], 0, 100)
        n = u.int_in(d["min_scr"], 50, 100)
        if any(x is None for x in (t, m, a, n)) or m > t:
            return u.inv(tid, "bad_input")
        gap = t - m
        rate = rhe(m * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "below_cnt": gap,
            "met_bps": rate,
            "eval_ok": (gap == 0) and not (a < n),
        }

    def fn_check_evt_bil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bill_cts"], 1, 10**10)
        p = u.int_in(d["po_cts"], 1, 10**10)
        t = u.int_in(d["tax_cts"], 0, 10**9)
        v = u.int_in(d["var_cap"], 0, 10**8)
        if any(x is None for x in (b, p, t, v)):
            return u.inv(tid, "bad_input")
        sm = b + t
        df = b - p if b >= p else p - b
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": sm,
            "var_cts": df,
            "approve": not (df > v),
        }

    def fn_check_fee_col(tid, d, u):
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
        g = u.int_in(d["gross_cts"], 1, 10**11)
        c = u.int_in(d["comm_bps"], 0, 5000)
        r = u.int_in(d["recv_cts"], 0, 10**11)
        f = u.int_in(d["fee_cts"], 0, 10**9)
        if any(x is None for x in (g, c, r, f)):
            return u.inv(tid, "bad_input")
        owed = rhe(g * c, 10000) + f
        rem = owed - r if owed > r else 0
        return {
            "task_id": tid,
            "status": "valid",
            "due_cts": owed,
            "bal_cts": rem,
            "settled": not (r < owed),
        }

    def fn_check_pro_sch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_cnt"], 1, 2000)
        b = u.int_in(d["book_cnt"], 0, 2000)
        c = u.int_in(d["conf_cnt"], 0, 2000)
        o = u.int_in(d["ovlp_cnt"], 0, 2000)
        if any(x is None for x in (r, b, c, o)) or b > r or c > b:
            return u.inv(tid, "bad_input")
        g1 = r - b
        g2 = b - c
        return {
            "task_id": tid,
            "status": "valid",
            "unbook": g1,
            "unconf": g2,
            "sch_pass": (g1 + g2 + o) == 0,
        }

    CHECK_FNS = {
        "onet-10873-review-company-contracts-actions-required": fn_check_eeo_ctr,
        "onet-1130-evaluate-staff-volunteers-programs-quality": fn_check_stf_evl,
        "onet-1212-review-event-bills-accuracy-approve": fn_check_evt_bil,
        "onet-12865-collect-fees-commissions-payments-according": fn_check_fee_col,
        "onet-12868-schedule-promotional-performance-engagements-clie": fn_check_pro_sch,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "wrk_sch": "onet-13138-assign-schedules-following-requirements-quality",
        "tst_doc": "onet-15423-document-testing-methodologies-criteria",
        "dly_log": "onet-15436-record-review-maintain-daily-logs",
        "geo_ops": "onet-15444-develop-operating-plans-schedules-geothermal",
        "prd_log": "onet-15456-review-logs-datasheets-reports-adequate",
    }

    def fn_check_wrk_sch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["shf_tot"], 1, 5000)
        c = u.int_in(d["cov_shf"], 0, 5000)
        o = u.int_in(d["ot_hrs"], 0, 5000)
        p = u.int_in(d["cap_ot"], 0, 5000)
        if any(x is None for x in (t, c, o, p)) or c > t:
            return u.inv(tid, "bad_input")
        g1 = t - c
        g2 = o - p if o > p else 0
        return {
            "task_id": tid,
            "status": "valid",
            "uncov": g1,
            "over_ot": g2,
            "sch_ok": (g1 + g2) == 0,
        }

    def fn_check_tst_doc(tid, d, u):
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
        t = u.int_in(d["proc_tot"], 1, 2000)
        n = u.int_in(d["doc_cnt"], 0, 2000)
        c = u.int_in(d["crit_ok"], 0, 2000)
        r = u.int_in(d["rev_ok"], 0, 2000)
        if any(x is None for x in (t, n, c, r)) or n > t or c > n or r > n:
            return u.inv(tid, "bad_input")
        gap = t - n
        rate = rhe(n * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "undoc": gap,
            "doc_bps": rate,
            "doc_pass": (gap + (t - c) + (t - r)) == 0,
        }

    def fn_check_dly_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["days_tot"], 1, 366)
        l = u.int_in(d["log_cnt"], 0, 366)
        r = u.int_in(d["rev_cnt"], 0, 366)
        m = u.int_in(d["mnt_open"], 0, 500)
        if any(x is None for x in (t, l, r, m)) or l > t or r > l:
            return u.inv(tid, "bad_input")
        g1 = t - l
        g2 = l - r
        return {
            "task_id": tid,
            "status": "valid",
            "miss_log": g1,
            "unrev": g2,
            "log_pass": (g1 + g2 + m) == 0,
        }

    def fn_check_geo_ops(tid, d, u):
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
        w = u.int_in(d["well_cnt"], 1, 500)
        p = u.int_in(d["mw_plan"], 1, 50000)
        a = u.int_in(d["mw_act"], 0, 50000)
        h = u.int_in(d["out_hrs"], 0, 8760)
        if any(x is None for x in (w, p, a, h)):
            return u.inv(tid, "bad_input")
        gap = p - a if p > a else 0
        pct = rhe(a * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "mw_short": gap,
            "ach_bps": pct,
            "geo_pass": (gap == 0) and (h < 25),
        }

    def fn_check_prd_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["unit_out"], 0, 10**7)
        m = u.int_in(d["unit_min"], 1, 10**7)
        a = u.int_in(d["abn_cnt"], 0, 5000)
        l = u.int_in(d["log_ok"], 0, 100)
        if any(x is None for x in (o, m, a, l)):
            return u.inv(tid, "bad_input")
        gap = m - o if m > o else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unit_gap": gap,
            "prod_ok": (gap + a) == 0 and (l > 0),
        }

    CHECK_FNS = {
        "onet-13138-assign-schedules-following-requirements-quality": fn_check_wrk_sch,
        "onet-15423-document-testing-methodologies-criteria": fn_check_tst_doc,
        "onet-15436-record-review-maintain-daily-logs": fn_check_dly_log,
        "onet-15444-develop-operating-plans-schedules-geothermal": fn_check_geo_ops,
        "onet-15456-review-logs-datasheets-reports-adequate": fn_check_prd_log,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Shareholder ledger + new round terms to post-money cap table JSON": "cap-table-dilution-check",
  "Vendor contract abstracts to opt-out deadline & renewal .ics pack": "contract-renewal-calendar",
  "Recruiting agency placement invoices + 90-day attrition log to rebate": "hr-biz-agency-fee-guarantee-calc",
  "Approved AOP hiring plan vs actual HRIS/ATS run-rate to quarterly walk": "hr-biz-board-headcount-variance",
  "HQ garage permit roster + hybrid attendance swipes to waitlist assign": "hr-biz-commuter-parking-lot-wait",
  "Trade-show booth hours + employee flight times to covered demo roster": "hr-biz-conference-booths-staffing",
  "Raw weekly metrics to WoW delta table": "kpi-weekly-table",
  "Key-result metrics JSON to weighted objective completion rollup": "okr-progress-rollup",
  "Prepare personnel forecast to project employment needs": "onet-1000-prepare-personnel-forecast-project-employment",
  "Develop or administer special projects in areas such as pay equity, savings bond programs, day care": "onet-1005-develop-administer-special-projects-areas",
  "Review company contracts to determine actions required to meet governmental equal opportunity provisions": "onet-10873-review-company-contracts-actions-required",
  "Evaluate the work of staff and volunteers": "onet-1130-evaluate-staff-volunteers-programs-quality",
  "Review event bills for accuracy and approve payment": "onet-1212-review-event-bills-accuracy-approve",
  "Collect fees, commissions, or other payments, according to contract terms": "onet-12865-collect-fees-commissions-payments-according",
  "Schedule promotional or performance engagements for clients": "onet-12868-schedule-promotional-performance-engagements-clie",
  "Assign work schedules, following work requirements, to ensure quality and timely delivery of service": "onet-13138-assign-schedules-following-requirements-quality",
  "Document testing procedures, methodologies, or criteria": "onet-15423-document-testing-methodologies-criteria",
  "Record, review, or maintain daily logs, reports, maintenance": "onet-15436-record-review-maintain-daily-logs",
  "Develop operating plans and schedules for geothermal operations": "onet-15444-develop-operating-plans-schedules-geothermal",
  "Review logs, datasheets, or reports to ensure adequate production levels or to identify abnormalities": "onet-15456-review-logs-datasheets-reports-adequate"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
