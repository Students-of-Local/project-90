#!/usr/bin/env python3
"""Deterministic renderer for onet-16329-develop-plans-new-water-resources."""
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

    def fn_render_wpln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bm = u.int_in(d["base_ml"], 1, 10**9)
        sb = u.int_in(d["save_bps"], 0, 9000)
        cm = u.int_in(d["cap_ml"], 1, 10**9)
        if None in (bm, sb, cm):
            return u.inv(tid, "bad_input")
        saved = u.div_he(bm * sb, 10000)
        proj = bm - saved
        return {
            "task_id": tid,
            "status": "valid",
            "saved_ml": saved,
            "proj_ml": proj,
            "within_cap": proj <= cm,
        }

    def fn_render_wweq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["flow_m3d"], 1, 10**7)
        bd = u.int_in(d["bod_mgl"], 1, 10000)
        lm = u.int_in(d["lim_mgl"], 1, 1000)
        rb = u.int_in(d["rem_bps"], 0, 10000)
        if None in (fl, bd, lm, rb):
            return u.inv(tid, "bad_input")
        eff = bd - u.div_he(bd * rb, 10000)
        load_kg = u.div_he(fl * eff, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bod_mgl": eff,
            "eff_load_kg": load_kg,
            "compliant": eff <= lm,
        }

    def fn_render_hyd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rain_mm"], 1, 2000)
        ar = u.int_in(d["area_ha"], 1, 10**6)
        rb = u.int_in(d["runoff_bps"], 100, 10000)
        if None in (rn, ar, rb):
            return u.inv(tid, "bad_input")
        gross_m3 = rn * ar * 10
        runoff_m3 = u.div_he(gross_m3 * rb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_m3": gross_m3,
            "runoff_m3": runoff_m3,
            "infil_m3": gross_m3 - runoff_m3,
        }

    def fn_render_eprp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lh = u.int_in(d["labor_hrs"], 1, 100000)
        rc = u.int_in(d["rate_cents"], 1, 10**7)
        mc = u.int_in(d["mat_cents"], 0, 10**11)
        bc = u.int_in(d["bid_cap"], 1, 10**12)
        if None in (lh, rc, mc, bc):
            return u.inv(tid, "bad_input")
        tot = lh * rc + mc
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": lh * rc,
            "total_bid": tot,
            "under_cap": tot <= bc,
        }

    def fn_render_fct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["cells"], 1, 1000)
        mv = u.int_in(d["mv_cell"], 200, 1200)
        am = u.int_in(d["amps"], 1, 10000)
        mw = u.int_in(d["min_watts"], 1, 10**7)
        if None in (cl, mv, am, mw):
            return u.inv(tid, "bad_input")
        stack_mv = cl * mv
        watts = u.div_he(stack_mv * am, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "stack_mv": stack_mv,
            "power_w": watts,
            "meets_spec": watts >= mw,
        }

    RENDER_FNS = {
        "onet-16329-develop-plans-new-water-resources": fn_render_wpln,
        "onet-16330-design-select-equipment-use-wastewater": fn_render_wweq,
        "onet-16333-perform-hydrological-analyses-three-dimensional": fn_render_hyd,
        "onet-16398-write-technical-reports-proposals-engineering": fn_render_eprp,
        "onet-16415-design-implement-fuel-cell-testing": fn_render_fct,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "fc_dat": "onet-16419-analyze-fuel-cell-test-data",
        "prj_st": "onet-16423-prepare-present-technical-project-status",
        "eng_doc": "onet-16425-write-review-maintain-engineering-documentation",
        "aut_est": "onet-16431-develop-engineering-specifications-cost-estimates",
        "mec_doc": "onet-16467-create-mechanical-design-documents-parts",
    }

    def fn_render_fcd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mv = d["mv_list"]
        mn = u.int_in(d["min_mv"], 100, 1200)
        if mn is None or not isinstance(mv, list) or not (1 <= len(mv) <= 200):
            return u.inv(tid, "bad_input")
        vals = []
        for x in mv:
            xi = u.int_in(x, 0, 1500)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
        lo = min(vals)
        avg = u.div_he(sum(vals), len(vals))
        return {
            "task_id": tid,
            "status": "valid",
            "min_cell_mv": lo,
            "avg_cell_mv": avg,
            "spread_mv": max(vals) - lo,
            "healthy": lo >= mn,
        }

    def fn_render_pst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tasks_tot"], 1, 10000)
        td = u.int_in(d["tasks_done"], 0, 10000)
        pp = u.int_in(d["plan_pct"], 0, 100)
        bu = u.int_in(d["bud_used"], 0, 10**12)
        bt = u.int_in(d["bud_tot"], 1, 10**12)
        if None in (tt, td, pp, bu, bt) or td > tt:
            return u.inv(tid, "bad_input")
        done_pct = u.div_he(td * 100, tt)
        burn_pct = u.div_he(bu * 100, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "done_pct": done_pct,
            "burn_pct": burn_pct,
            "on_track": done_pct >= pp and burn_pct <= 100,
        }

    def fn_render_edoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 100000)
        rv = u.int_in(d["reviewed"], 0, 100000)
        st = u.int_in(d["stale_cnt"], 0, 100000)
        if None in (dc, rv, st) or rv > dc or st > dc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed": dc - rv,
            "rev_bps": u.div_he(rv * 10000, dc),
            "current": rv == dc and st == 0,
        }

    def fn_render_aest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bm = u.int_in(d["bom_cents"], 1, 10**9)
        tl = u.int_in(d["tool_cents"], 0, 10**12)
        vl = u.int_in(d["volume"], 1, 10**8)
        tg = u.int_in(d["tgt_unit"], 1, 10**9)
        if None in (bm, tl, vl, tg):
            return u.inv(tid, "bad_input")
        amort = u.div_he(tl, vl)
        unit_c = bm + amort
        return {
            "task_id": tid,
            "status": "valid",
            "amort_unit": amort,
            "unit_cost": unit_c,
            "meets_target": unit_c <= tg,
        }

    def fn_render_mdoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts"], 1, 100000)
        tc = u.int_in(d["tol_checked"], 0, 100000)
        ro = u.int_in(d["rev_open"], 0, 100000)
        if None in (pt, tc, ro) or tc > pt:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unchecked": pt - tc,
            "release_ready": tc == pt and ro == 0,
        }

    RENDER_FNS = {
        "onet-16419-analyze-fuel-cell-test-data": fn_render_fcd,
        "onet-16423-prepare-present-technical-project-status": fn_render_pst,
        "onet-16425-write-review-maintain-engineering-documentation": fn_render_edoc,
        "onet-16431-develop-engineering-specifications-cost-estimates": fn_render_aest,
        "onet-16467-create-mechanical-design-documents-parts": fn_render_mdoc,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "prj_fil": "onet-16468-maintain-technical-project-files",
        "emb_sw": "onet-16476-create-embedded-software-design-programs",
        "cus_doc": "onet-16488-develop-customer-documentation-performance-specif",
        "des_apr": "onet-16512-review-approve-designs-calculations-cost",
        "rob_doc": "onet-16514-document-robotic-application-development-maintena",
    }

    def fn_render_pfil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 10**6)
        tg = u.int_in(d["tagged"], 0, 10**6)
        ar = u.int_in(d["archived"], 0, 10**6)
        if None in (fl, tg, ar) or tg > fl or ar > fl:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "active_files": fl - ar,
            "untagged": fl - tg,
            "tag_bps": u.div_he(tg * 10000, fl),
        }

    def fn_render_emb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fk = u.int_in(d["flash_kb"], 1, 10**6)
        rk = u.int_in(d["ram_kb"], 1, 10**6)
        mf = u.int_in(d["max_flash"], 1, 10**6)
        mr = u.int_in(d["max_ram"], 1, 10**6)
        if None in (fk, rk, mf, mr):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "flash_free": mf - fk,
            "ram_free": mr - rk,
            "fits_mcu": fk <= mf and rk <= mr,
        }

    def fn_render_cdoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs"], 0, 10000)
        mn = u.int_in(d["manuals"], 0, 10000)
        ap = u.int_in(d["approved"], 0, 20000)
        if None in (sp, mn, ap) or sp + mn == 0 or ap > sp + mn:
            return u.inv(tid, "bad_input")
        tot = sp + mn
        return {
            "task_id": tid,
            "status": "valid",
            "total_docs": tot,
            "pending": tot - ap,
            "ship_ready": ap == tot,
        }

    def fn_render_dapr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["est_cents"], 1, 10**12)
        cc = u.int_in(d["cap_cents"], 1, 10**12)
        co = d["calc_ok"]
        if ec is None or cc is None or not isinstance(co, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "margin_cents": cc - ec,
            "approved": co and ec <= cc,
        }

    def fn_render_rdoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["changes"], 1, 10000)
        lg = u.int_in(d["logged"], 0, 10000)
        ts = u.int_in(d["tested"], 0, 10000)
        if None in (ch, lg, ts) or lg > ch or ts > ch:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": ch - lg,
            "untested": ch - ts,
            "audit_ready": lg == ch and ts == ch,
        }

    RENDER_FNS = {
        "onet-16468-maintain-technical-project-files": fn_render_pfil,
        "onet-16476-create-embedded-software-design-programs": fn_render_emb,
        "onet-16488-develop-customer-documentation-performance-specif": fn_render_cdoc,
        "onet-16512-review-approve-designs-calculations-cost": fn_render_dapr,
        "onet-16514-document-robotic-application-development-maintena": fn_render_rdoc,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "rob_alg": "onet-16515-write-algorithms-programming-code-hoc",
        "rob_bkp": "onet-16516-create-back-ups-robot-programs",
        "sig_prc": "onet-16517-process-interpret-signals-sensor-data",
        "ndt_rpt": "onet-16625-prepare-reports-destructive-testing-results",
        "bio_tst": "onet-16780-test-new-updated-bioinformatics-tools",
    }

    def fn_render_ralg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 10**6)
        us = u.int_in(d["us_step"], 1, 10000)
        bg = u.int_in(d["budget_us"], 1, 10**8)
        if None in (st, us, bg):
            return u.inv(tid, "bad_input")
        tot = st * us
        return {
            "task_id": tid,
            "status": "valid",
            "exec_us": tot,
            "headroom_us": bg - tot,
            "realtime_ok": tot <= bg,
        }

    def fn_render_rbkp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["entries"]
        mage = u.int_in(d["max_age_d"], 1, 365)
        if mage is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 800):
            return u.inv(tid, "bad_input")
        recs = s.split("|")
        if not (1 <= len(recs) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        progs = params = tot_kb = unbacked = corrupt = stale = 0
        hchars = "0123456789abcdef"
        for rec in recs:
            kv = {}
            for tok in rec.split(","):
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if not ak or not av or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av
            if set(kv.keys()) != {"name", "kind", "kb", "crc", "bkp", "age_d"}:
                return u.inv(tid, "bad_input")
            nm = kv["name"]
            if not (1 <= len(nm) <= 24) or nm in seen or any(not (c.isalnum() or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            seen.add(nm)
            kd = kv["kind"]
            if kd not in ("prog", "param"):
                return u.inv(tid, "bad_input")
            kb = u.csv_int(kv["kb"], 1, 100000)
            age = u.csv_int(kv["age_d"], 0, 3650)
            crc = kv["crc"]
            bkp = kv["bkp"]
            if kb is None or age is None or len(crc) != 8 or any(c not in hchars for c in crc):
                return u.inv(tid, "bad_input")
            if bkp != "none" and (len(bkp) != 8 or any(c not in hchars for c in bkp)):
                return u.inv(tid, "bad_input")
            if kd == "prog":
                progs += 1
            else:
                params += 1
            tot_kb += kb
            if bkp == "none":
                unbacked += 1
            elif bkp != crc:
                corrupt += 1
            elif age > mage:
                stale += 1
        return {
            "task_id": tid,
            "status": "valid",
            "prog_count": progs,
            "param_count": params,
            "total_kb": tot_kb,
            "unbacked": unbacked,
            "corrupt": corrupt,
            "stale": stale,
            "protected": unbacked == 0 and corrupt == 0 and stale == 0,
        }

    def fn_render_sig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = d["readings"]
        hi = u.int_in(d["hi_lim"], -10**6, 10**6)
        lo = u.int_in(d["lo_lim"], -10**6, 10**6)
        if hi is None or lo is None or lo > hi or not isinstance(rd, list) or not (1 <= len(rd) <= 200):
            return u.inv(tid, "bad_input")
        vals = []
        for x in rd:
            xi = u.int_in(x, -10**6, 10**6)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
        oor = sum(1 for v in vals if v < lo or v > hi)
        return {
            "task_id": tid,
            "status": "valid",
            "mean_val": u.div_he(sum(vals), len(vals)),
            "out_of_range": oor,
            "clean": oor == 0,
        }

    def fn_render_ndt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wl = u.int_in(d["welds"], 1, 100000)
        fl = u.int_in(d["flaws"], 0, 100000)
        cf = u.int_in(d["crit_flaws"], 0, 100000)
        if None in (wl, fl, cf) or fl > wl or cf > fl:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fl * 10000, wl)
        return {
            "task_id": tid,
            "status": "valid",
            "flaw_bps": fbps,
            "accepted": cf == 0 and fbps <= 200,
        }

    def fn_render_bio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["bench_tot"], 1, 10000)
        bp = u.int_in(d["bench_pass"], 0, 10000)
        om = u.int_in(d["old_ms"], 1, 10**8)
        nm = u.int_in(d["new_ms"], 1, 10**8)
        if None in (bt, bp, om, nm) or bp > bt:
            return u.inv(tid, "bad_input")
        spd = u.div_he(om * 100, nm)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": bt - bp,
            "speedup_x100": spd,
            "upgrade_ok": bp == bt and nm <= om,
        }

    RENDER_FNS = {
        "onet-16515-write-algorithms-programming-code-hoc": fn_render_ralg,
        "onet-16516-create-back-ups-robot-programs": fn_render_rbkp,
        "onet-16517-process-interpret-signals-sensor-data": fn_render_sig,
        "onet-16625-prepare-reports-destructive-testing-results": fn_render_ndt,
        "onet-16780-test-new-updated-bioinformatics-tools": fn_render_bio,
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
