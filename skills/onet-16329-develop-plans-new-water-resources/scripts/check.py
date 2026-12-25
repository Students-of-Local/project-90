#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16329-develop-plans-new-water-resources."""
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
  "onet-16329-develop-plans-new-water-resources": "onet-16329-develop-plans-new-water-resources",
  "onet-16330-design-select-equipment-use-wastewater": "onet-16330-design-select-equipment-use-wastewater",
  "onet-16333-perform-hydrological-analyses-three-dimensional": "onet-16333-perform-hydrological-analyses-three-dimensional",
  "onet-16398-write-technical-reports-proposals-engineering": "onet-16398-write-technical-reports-proposals-engineering",
  "onet-16415-design-implement-fuel-cell-testing": "onet-16415-design-implement-fuel-cell-testing",
  "onet-16419-analyze-fuel-cell-test-data": "onet-16419-analyze-fuel-cell-test-data",
  "onet-16423-prepare-present-technical-project-status": "onet-16423-prepare-present-technical-project-status",
  "onet-16425-write-review-maintain-engineering-documentation": "onet-16425-write-review-maintain-engineering-documentation",
  "onet-16431-develop-engineering-specifications-cost-estimates": "onet-16431-develop-engineering-specifications-cost-estimates",
  "onet-16467-create-mechanical-design-documents-parts": "onet-16467-create-mechanical-design-documents-parts",
  "onet-16468-maintain-technical-project-files": "onet-16468-maintain-technical-project-files",
  "onet-16476-create-embedded-software-design-programs": "onet-16476-create-embedded-software-design-programs",
  "onet-16488-develop-customer-documentation-performance-specif": "onet-16488-develop-customer-documentation-performance-specif",
  "onet-16512-review-approve-designs-calculations-cost": "onet-16512-review-approve-designs-calculations-cost",
  "onet-16514-document-robotic-application-development-maintena": "onet-16514-document-robotic-application-development-maintena",
  "onet-16515-write-algorithms-programming-code-hoc": "onet-16515-write-algorithms-programming-code-hoc",
  "onet-16516-create-back-ups-robot-programs": "onet-16516-create-back-ups-robot-programs",
  "onet-16517-process-interpret-signals-sensor-data": "onet-16517-process-interpret-signals-sensor-data",
  "onet-16625-prepare-reports-destructive-testing-results": "onet-16625-prepare-reports-destructive-testing-results",
  "onet-16780-test-new-updated-bioinformatics-tools": "onet-16780-test-new-updated-bioinformatics-tools"
}
REQ_FIELDS = {
  "onet-16329-develop-plans-new-water-resources": [
    "base_ml",
    "save_bps",
    "cap_ml"
  ],
  "onet-16330-design-select-equipment-use-wastewater": [
    "flow_m3d",
    "bod_mgl",
    "lim_mgl",
    "rem_bps"
  ],
  "onet-16333-perform-hydrological-analyses-three-dimensional": [
    "rain_mm",
    "area_ha",
    "runoff_bps"
  ],
  "onet-16398-write-technical-reports-proposals-engineering": [
    "labor_hrs",
    "rate_cents",
    "mat_cents",
    "bid_cap"
  ],
  "onet-16415-design-implement-fuel-cell-testing": [
    "cells",
    "mv_cell",
    "amps",
    "min_watts"
  ],
  "onet-16419-analyze-fuel-cell-test-data": [
    "mv_list",
    "min_mv"
  ],
  "onet-16423-prepare-present-technical-project-status": [
    "tasks_tot",
    "tasks_done",
    "plan_pct",
    "bud_used",
    "bud_tot"
  ],
  "onet-16425-write-review-maintain-engineering-documentation": [
    "docs",
    "reviewed",
    "stale_cnt"
  ],
  "onet-16431-develop-engineering-specifications-cost-estimates": [
    "bom_cents",
    "tool_cents",
    "volume",
    "tgt_unit"
  ],
  "onet-16467-create-mechanical-design-documents-parts": [
    "parts",
    "tol_checked",
    "rev_open"
  ],
  "onet-16468-maintain-technical-project-files": [
    "files",
    "tagged",
    "archived"
  ],
  "onet-16476-create-embedded-software-design-programs": [
    "flash_kb",
    "ram_kb",
    "max_flash",
    "max_ram"
  ],
  "onet-16488-develop-customer-documentation-performance-specif": [
    "specs",
    "manuals",
    "approved"
  ],
  "onet-16512-review-approve-designs-calculations-cost": [
    "est_cents",
    "cap_cents",
    "calc_ok"
  ],
  "onet-16514-document-robotic-application-development-maintena": [
    "changes",
    "logged",
    "tested"
  ],
  "onet-16515-write-algorithms-programming-code-hoc": [
    "steps",
    "us_step",
    "budget_us"
  ],
  "onet-16516-create-back-ups-robot-programs": [
    "entries",
    "max_age_d"
  ],
  "onet-16517-process-interpret-signals-sensor-data": [
    "readings",
    "hi_lim",
    "lo_lim"
  ],
  "onet-16625-prepare-reports-destructive-testing-results": [
    "welds",
    "flaws",
    "crit_flaws"
  ],
  "onet-16780-test-new-updated-bioinformatics-tools": [
    "bench_tot",
    "bench_pass",
    "old_ms",
    "new_ms"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16329-develop-plans-new-water-resources": [
    "base_ml",
    "cap_ml",
    "save_bps"
  ],
  "onet-16330-design-select-equipment-use-wastewater": [
    "bod_mgl",
    "flow_m3d",
    "lim_mgl",
    "rem_bps"
  ],
  "onet-16333-perform-hydrological-analyses-three-dimensional": [
    "area_ha",
    "rain_mm",
    "runoff_bps"
  ],
  "onet-16398-write-technical-reports-proposals-engineering": [
    "bid_cap",
    "labor_hrs",
    "mat_cents",
    "rate_cents"
  ],
  "onet-16415-design-implement-fuel-cell-testing": [
    "amps",
    "cells",
    "min_watts",
    "mv_cell"
  ],
  "onet-16419-analyze-fuel-cell-test-data": [
    "min_mv",
    "mv_list"
  ],
  "onet-16423-prepare-present-technical-project-status": [
    "bud_tot",
    "bud_used",
    "plan_pct",
    "tasks_done",
    "tasks_tot"
  ],
  "onet-16425-write-review-maintain-engineering-documentation": [
    "docs",
    "reviewed",
    "stale_cnt"
  ],
  "onet-16431-develop-engineering-specifications-cost-estimates": [
    "bom_cents",
    "tgt_unit",
    "tool_cents",
    "volume"
  ],
  "onet-16467-create-mechanical-design-documents-parts": [
    "parts",
    "rev_open",
    "tol_checked"
  ],
  "onet-16468-maintain-technical-project-files": [
    "archived",
    "files",
    "tagged"
  ],
  "onet-16476-create-embedded-software-design-programs": [
    "flash_kb",
    "max_flash",
    "max_ram",
    "ram_kb"
  ],
  "onet-16488-develop-customer-documentation-performance-specif": [
    "approved",
    "manuals",
    "specs"
  ],
  "onet-16512-review-approve-designs-calculations-cost": [
    "calc_ok",
    "cap_cents",
    "est_cents"
  ],
  "onet-16514-document-robotic-application-development-maintena": [
    "changes",
    "logged",
    "tested"
  ],
  "onet-16515-write-algorithms-programming-code-hoc": [
    "budget_us",
    "steps",
    "us_step"
  ],
  "onet-16516-create-back-ups-robot-programs": [
    "entries",
    "max_age_d"
  ],
  "onet-16517-process-interpret-signals-sensor-data": [
    "hi_lim",
    "lo_lim",
    "readings"
  ],
  "onet-16625-prepare-reports-destructive-testing-results": [
    "crit_flaws",
    "flaws",
    "welds"
  ],
  "onet-16780-test-new-updated-bioinformatics-tools": [
    "bench_pass",
    "bench_tot",
    "new_ms",
    "old_ms"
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
        "wat_pln": "onet-16329-develop-plans-new-water-resources",
        "ww_eqp": "onet-16330-design-select-equipment-use-wastewater",
        "hyd_anl": "onet-16333-perform-hydrological-analyses-three-dimensional",
        "eng_prp": "onet-16398-write-technical-reports-proposals-engineering",
        "fc_test": "onet-16415-design-implement-fuel-cell-testing",
    }

    def fn_check_wpln(tid, d, u):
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
        b = u.int_in(d["base_ml"], 1, 10**9)
        r = u.int_in(d["save_bps"], 0, 9000)
        c = u.int_in(d["cap_ml"], 1, 10**9)
        if any(x is None for x in (b, r, c)):
            return u.inv(tid, "bad_input")
        cut = rhe(b * r, 10000)
        net = b - cut
        return {
            "task_id": tid,
            "status": "valid",
            "saved_ml": cut,
            "proj_ml": net,
            "within_cap": net <= c,
        }

    def fn_check_wweq(tid, d, u):
        def he(n, q):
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
        f = u.int_in(d["flow_m3d"], 1, 10**7)
        b = u.int_in(d["bod_mgl"], 1, 10000)
        l = u.int_in(d["lim_mgl"], 1, 1000)
        r = u.int_in(d["rem_bps"], 0, 10000)
        if any(v is None for v in (f, b, l, r)):
            return u.inv(tid, "bad_input")
        rem = he(b * r, 10000)
        out = b - rem
        kg = he(f * out, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bod_mgl": out,
            "eff_load_kg": kg,
            "compliant": out <= l,
        }

    def fn_check_hyd(tid, d, u):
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
        r = u.int_in(d["rain_mm"], 1, 2000)
        a = u.int_in(d["area_ha"], 1, 10**6)
        c = u.int_in(d["runoff_bps"], 100, 10000)
        if any(x is None for x in (r, a, c)):
            return u.inv(tid, "bad_input")
        vol = 10 * r * a
        run = rhe(vol * c, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_m3": vol,
            "runoff_m3": run,
            "infil_m3": vol - run,
        }

    def fn_check_eprp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["labor_hrs"], 1, 100000)
        r = u.int_in(d["rate_cents"], 1, 10**7)
        m = u.int_in(d["mat_cents"], 0, 10**11)
        c = u.int_in(d["bid_cap"], 1, 10**12)
        if any(v is None for v in (h, r, m, c)):
            return u.inv(tid, "bad_input")
        lb = h * r
        bid = lb + m
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": lb,
            "total_bid": bid,
            "under_cap": bid <= c,
        }

    def fn_check_fct(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["cells"], 1, 1000)
        v = u.int_in(d["mv_cell"], 200, 1200)
        a = u.int_in(d["amps"], 1, 10000)
        m = u.int_in(d["min_watts"], 1, 10**7)
        if any(x is None for x in (n, v, a, m)):
            return u.inv(tid, "bad_input")
        sv = n * v
        pw = he(sv * a, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "stack_mv": sv,
            "power_w": pw,
            "meets_spec": pw >= m,
        }

    CHECK_FNS = {
        "onet-16329-develop-plans-new-water-resources": fn_check_wpln,
        "onet-16330-design-select-equipment-use-wastewater": fn_check_wweq,
        "onet-16333-perform-hydrological-analyses-three-dimensional": fn_check_hyd,
        "onet-16398-write-technical-reports-proposals-engineering": fn_check_eprp,
        "onet-16415-design-implement-fuel-cell-testing": fn_check_fct,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "fc_dat": "onet-16419-analyze-fuel-cell-test-data",
        "prj_st": "onet-16423-prepare-present-technical-project-status",
        "eng_doc": "onet-16425-write-review-maintain-engineering-documentation",
        "aut_est": "onet-16431-develop-engineering-specifications-cost-estimates",
        "mec_doc": "onet-16467-create-mechanical-design-documents-parts",
    }

    def fn_check_fcd(tid, d, u):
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
        seq = d["mv_list"]
        fl = u.int_in(d["min_mv"], 100, 1200)
        if fl is None or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        s = 0
        lo = 99999
        hi = -1
        for item in seq:
            v = u.int_in(item, 0, 1500)
            if v is None:
                return u.inv(tid, "bad_input")
            s += v
            if v < lo:
                lo = v
            if v > hi:
                hi = v
        return {
            "task_id": tid,
            "status": "valid",
            "min_cell_mv": lo,
            "avg_cell_mv": rhe(s, len(seq)),
            "spread_mv": hi - lo,
            "healthy": lo >= fl,
        }

    def fn_check_pst(tid, d, u):
        def he(n, q):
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
        t = u.int_in(d["tasks_tot"], 1, 10000)
        dn = u.int_in(d["tasks_done"], 0, 10000)
        pl = u.int_in(d["plan_pct"], 0, 100)
        us = u.int_in(d["bud_used"], 0, 10**12)
        bt = u.int_in(d["bud_tot"], 1, 10**12)
        if any(x is None for x in (t, dn, pl, us, bt)) or dn > t:
            return u.inv(tid, "bad_input")
        dp = he(dn * 100, t)
        bp = he(us * 100, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "done_pct": dp,
            "burn_pct": bp,
            "on_track": (dp >= pl) and (bp <= 100),
        }

    def fn_check_edoc(tid, d, u):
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
        n = u.int_in(d["docs"], 1, 100000)
        r = u.int_in(d["reviewed"], 0, 100000)
        s = u.int_in(d["stale_cnt"], 0, 100000)
        if any(v is None for v in (n, r, s)) or r > n or s > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed": n - r,
            "rev_bps": rhe(r * 10000, n),
            "current": (n == r) and (s == 0),
        }

    def fn_check_aest(tid, d, u):
        def he(n, q):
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
        b = u.int_in(d["bom_cents"], 1, 10**9)
        t = u.int_in(d["tool_cents"], 0, 10**12)
        v = u.int_in(d["volume"], 1, 10**8)
        cap = u.int_in(d["tgt_unit"], 1, 10**9)
        if any(x is None for x in (b, t, v, cap)):
            return u.inv(tid, "bad_input")
        am = he(t, v)
        uc = b + am
        return {
            "task_id": tid,
            "status": "valid",
            "amort_unit": am,
            "unit_cost": uc,
            "meets_target": uc <= cap,
        }

    def fn_check_mdoc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["parts"], 1, 100000)
        c = u.int_in(d["tol_checked"], 0, 100000)
        r = u.int_in(d["rev_open"], 0, 100000)
        if any(v is None for v in (p, c, r)) or c > p:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unchecked": p - c,
            "release_ready": (p == c) and (r == 0),
        }

    CHECK_FNS = {
        "onet-16419-analyze-fuel-cell-test-data": fn_check_fcd,
        "onet-16423-prepare-present-technical-project-status": fn_check_pst,
        "onet-16425-write-review-maintain-engineering-documentation": fn_check_edoc,
        "onet-16431-develop-engineering-specifications-cost-estimates": fn_check_aest,
        "onet-16467-create-mechanical-design-documents-parts": fn_check_mdoc,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "prj_fil": "onet-16468-maintain-technical-project-files",
        "emb_sw": "onet-16476-create-embedded-software-design-programs",
        "cus_doc": "onet-16488-develop-customer-documentation-performance-specif",
        "des_apr": "onet-16512-review-approve-designs-calculations-cost",
        "rob_doc": "onet-16514-document-robotic-application-development-maintena",
    }

    def fn_check_pfil(tid, d, u):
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
        n = u.int_in(d["files"], 1, 10**6)
        t = u.int_in(d["tagged"], 0, 10**6)
        a = u.int_in(d["archived"], 0, 10**6)
        if any(x is None for x in (n, t, a)) or t > n or a > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "active_files": n - a,
            "untagged": n - t,
            "tag_bps": rhe(t * 10000, n),
        }

    def fn_check_emb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flash_kb"], 1, 10**6)
        r = u.int_in(d["ram_kb"], 1, 10**6)
        cf = u.int_in(d["max_flash"], 1, 10**6)
        cr = u.int_in(d["max_ram"], 1, 10**6)
        if any(v is None for v in (f, r, cf, cr)):
            return u.inv(tid, "bad_input")
        df = cf - f
        dr = cr - r
        return {
            "task_id": tid,
            "status": "valid",
            "flash_free": df,
            "ram_free": dr,
            "fits_mcu": (df >= 0) and (dr >= 0),
        }

    def fn_check_cdoc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["specs"], 0, 10000)
        m = u.int_in(d["manuals"], 0, 10000)
        a = u.int_in(d["approved"], 0, 20000)
        if any(x is None for x in (s, m, a)) or s + m <= 0 or a > s + m:
            return u.inv(tid, "bad_input")
        all_d = s + m
        return {
            "task_id": tid,
            "status": "valid",
            "total_docs": all_d,
            "pending": all_d - a,
            "ship_ready": all_d == a,
        }

    def fn_check_dapr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["est_cents"], 1, 10**12)
        c = u.int_in(d["cap_cents"], 1, 10**12)
        ok = d["calc_ok"]
        if e is None or c is None or type(ok) is not bool:
            return u.inv(tid, "bad_input")
        rem = c - e
        return {
            "task_id": tid,
            "status": "valid",
            "margin_cents": rem,
            "approved": ok and (rem >= 0),
        }

    def fn_check_rdoc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["changes"], 1, 10000)
        l = u.int_in(d["logged"], 0, 10000)
        t = u.int_in(d["tested"], 0, 10000)
        if any(x is None for x in (n, l, t)) or l > n or t > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": n - l,
            "untested": n - t,
            "audit_ready": (l == n) and (t == n),
        }

    CHECK_FNS = {
        "onet-16468-maintain-technical-project-files": fn_check_pfil,
        "onet-16476-create-embedded-software-design-programs": fn_check_emb,
        "onet-16488-develop-customer-documentation-performance-specif": fn_check_cdoc,
        "onet-16512-review-approve-designs-calculations-cost": fn_check_dapr,
        "onet-16514-document-robotic-application-development-maintena": fn_check_rdoc,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "rob_alg": "onet-16515-write-algorithms-programming-code-hoc",
        "rob_bkp": "onet-16516-create-back-ups-robot-programs",
        "sig_prc": "onet-16517-process-interpret-signals-sensor-data",
        "ndt_rpt": "onet-16625-prepare-reports-destructive-testing-results",
        "bio_tst": "onet-16780-test-new-updated-bioinformatics-tools",
    }

    def fn_check_ralg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["steps"], 1, 10**6)
        t = u.int_in(d["us_step"], 1, 10000)
        cap = u.int_in(d["budget_us"], 1, 10**8)
        if any(v is None for v in (n, t, cap)):
            return u.inv(tid, "bad_input")
        dur = n * t
        rem = cap - dur
        return {
            "task_id": tid,
            "status": "valid",
            "exec_us": dur,
            "headroom_us": rem,
            "realtime_ok": rem >= 0,
        }

    def fn_check_rbkp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lim = u.int_in(d["max_age_d"], 1, 365)
        txt = d["entries"]
        if lim is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 800:
            return u.inv(tid, "bad_input")
        parts = body.split("|")
        if len(parts) < 1 or len(parts) > 20:
            return u.inv(tid, "bad_input")
        hexset = set("0123456789abcdef")
        names = set()
        p_cnt = q_cnt = kb_sum = ub_cnt = cr_cnt = st_cnt = 0
        for item in parts:
            fields = {}
            for seg in item.split(","):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                fk, fv = seg[:ep], seg[ep + 1:]
                if fk in fields:
                    return u.inv(tid, "bad_input")
                fields[fk] = fv
            if len(fields) != 6 or not {"name", "kind", "kb", "crc", "bkp", "age_d"}.issubset(fields):
                return u.inv(tid, "bad_input")
            nm = fields["name"]
            if len(nm) == 0 or len(nm) > 24 or nm in names:
                return u.inv(tid, "bad_input")
            for c in nm:
                if not (c.isalnum() or c == "_" or c == "-"):
                    return u.inv(tid, "bad_input")
            names.add(nm)
            kind = fields["kind"]
            if kind not in {"prog", "param"}:
                return u.inv(tid, "bad_input")
            sz = u.csv_int(fields["kb"], 1, 100000)
            ag = u.csv_int(fields["age_d"], 0, 3650)
            c1 = fields["crc"]
            c2 = fields["bkp"]
            if sz is None or ag is None:
                return u.inv(tid, "bad_input")
            if len(c1) != 8 or not set(c1).issubset(hexset):
                return u.inv(tid, "bad_input")
            if c2 != "none" and (len(c2) != 8 or not set(c2).issubset(hexset)):
                return u.inv(tid, "bad_input")
            if kind == "prog":
                p_cnt += 1
            else:
                q_cnt += 1
            kb_sum += sz
            if c2 == "none":
                ub_cnt += 1
            elif c2 != c1:
                cr_cnt += 1
            elif ag > lim:
                st_cnt += 1
        return {
            "task_id": tid,
            "status": "valid",
            "prog_count": p_cnt,
            "param_count": q_cnt,
            "total_kb": kb_sum,
            "unbacked": ub_cnt,
            "corrupt": cr_cnt,
            "stale": st_cnt,
            "protected": (ub_cnt + cr_cnt + st_cnt) == 0,
        }

    def fn_check_sig(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["readings"]
        up = u.int_in(d["hi_lim"], -10**6, 10**6)
        dn = u.int_in(d["lo_lim"], -10**6, 10**6)
        if up is None or dn is None or dn > up or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        s = 0
        bad = 0
        for item in seq:
            v = u.int_in(item, -10**6, 10**6)
            if v is None:
                return u.inv(tid, "bad_input")
            s += v
            if v > up or v < dn:
                bad += 1
        return {
            "task_id": tid,
            "status": "valid",
            "mean_val": rhe(s, len(seq)),
            "out_of_range": bad,
            "clean": bad == 0,
        }

    def fn_check_ndt(tid, d, u):
        def he(n, q):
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
        w = u.int_in(d["welds"], 1, 100000)
        f = u.int_in(d["flaws"], 0, 100000)
        c = u.int_in(d["crit_flaws"], 0, 100000)
        if any(x is None for x in (w, f, c)) or f > w or c > f:
            return u.inv(tid, "bad_input")
        rate = he(f * 10000, w)
        return {
            "task_id": tid,
            "status": "valid",
            "flaw_bps": rate,
            "accepted": (c == 0) and (rate <= 200),
        }

    def fn_check_bio(tid, d, u):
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
        t = u.int_in(d["bench_tot"], 1, 10000)
        p = u.int_in(d["bench_pass"], 0, 10000)
        o = u.int_in(d["old_ms"], 1, 10**8)
        n = u.int_in(d["new_ms"], 1, 10**8)
        if any(v is None for v in (t, p, o, n)) or p > t:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "failed": t - p,
            "speedup_x100": rhe(o * 100, n),
            "upgrade_ok": (p == t) and (n <= o),
        }

    CHECK_FNS = {
        "onet-16515-write-algorithms-programming-code-hoc": fn_check_ralg,
        "onet-16516-create-back-ups-robot-programs": fn_check_rbkp,
        "onet-16517-process-interpret-signals-sensor-data": fn_check_sig,
        "onet-16625-prepare-reports-destructive-testing-results": fn_check_ndt,
        "onet-16780-test-new-updated-bioinformatics-tools": fn_check_bio,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Develop plans for new water resources or water efficiency programs": "onet-16329-develop-plans-new-water-resources",
  "Design or select equipment for use in wastewater processing to ensure compliance with government standards": "onet-16330-design-select-equipment-use-wastewater",
  "Perform hydrological analyses": "onet-16333-perform-hydrological-analyses-three-dimensional",
  "Write technical reports or proposals related to engineering projects": "onet-16398-write-technical-reports-proposals-engineering",
  "Design or implement fuel cell testing or development programs": "onet-16415-design-implement-fuel-cell-testing",
  "Analyze fuel cell or related test data, using statistical software": "onet-16419-analyze-fuel-cell-test-data",
  "Prepare or present technical or project status reports": "onet-16423-prepare-present-technical-project-status",
  "Write, review, or maintain engineering documentation": "onet-16425-write-review-maintain-engineering-documentation",
  "Develop engineering specifications or cost estimates for automotive design concepts": "onet-16431-develop-engineering-specifications-cost-estimates",
  "Create mechanical design documents for parts, assemblies, or finished products": "onet-16467-create-mechanical-design-documents-parts",
  "Maintain technical project files": "onet-16468-maintain-technical-project-files",
  "Create embedded software design programs": "onet-16476-create-embedded-software-design-programs",
  "Develop customer documentation, such as performance specifications, training manuals, or operating instructions": "onet-16488-develop-customer-documentation-performance-specif",
  "Review or approve designs, calculations, or cost estimates": "onet-16512-review-approve-designs-calculations-cost",
  "Document robotic application development, maintenance, or changes": "onet-16514-document-robotic-application-development-maintena",
  "Write algorithms or programming code for ad hoc robotic applications": "onet-16515-write-algorithms-programming-code-hoc",
  "Create back-ups of robot programs or parameters": "onet-16516-create-back-ups-robot-programs",
  "Process or interpret signals or sensor data": "onet-16517-process-interpret-signals-sensor-data",
  "Prepare reports on non-destructive testing results": "onet-16625-prepare-reports-destructive-testing-results",
  "Test new and updated bioinformatics tools and software": "onet-16780-test-new-updated-bioinformatics-tools"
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
