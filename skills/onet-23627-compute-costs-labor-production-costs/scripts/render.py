#!/usr/bin/env python3
"""Deterministic renderer for onet-23627-compute-costs-labor-production-costs."""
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
  "onet-23627-compute-costs-labor-production-costs": "onet-23627-compute-costs-labor-production-costs",
  "onet-23628-examine-assembled-finished-products-conformance": "onet-23628-examine-assembled-finished-products-conformance",
  "onet-23634-appraised-values-diamonds-gemstones-price": "onet-23634-appraised-values-diamonds-gemstones-price",
  "onet-23637-write-modify-design-specifications-metal": "onet-23637-write-modify-design-specifications-metal",
  "onet-23640-record-weights-processing-times-finished": "onet-23640-record-weights-processing-times-finished",
  "onet-23998-program-computer-numerical-control-machines": "onet-23998-program-computer-numerical-control-machines",
  "onet-3668-read-worker-logs-product-processing": "onet-3668-read-worker-logs-product-processing",
  "onet-3672-compile-evaluate-statistical-data-maintain": "onet-3672-compile-evaluate-statistical-data-maintain",
  "onet-5326-design-agricultural-machinery-components-equipment": "onet-5326-design-agricultural-machinery-components-equipment",
  "onet-5336-prepare-reports-sketches-working-drawings": "onet-5336-prepare-reports-sketches-working-drawings",
  "onet-5355-prepare-criteria-reports-plans-successful": "onet-5355-prepare-criteria-reports-plans-successful",
  "onet-7133-read-prescriptions-specifications-examine-models": "onet-7133-read-prescriptions-specifications-examine-models",
  "onet-7135-test-appliances-conformance-specifications-accurac": "onet-7135-test-appliances-conformance-specifications-accurac",
  "onet-7403-specify-power-supply-requirements-configuration": "onet-7403-specify-power-supply-requirements-configuration",
  "onet-8452-read-analyze-charts-orders-production": "onet-8452-read-analyze-charts-orders-production",
  "onet-8460-maintain-operations-data-time-production": "onet-8460-maintain-operations-data-time-production",
  "onet-8462-standards-budgets-production-goals-rates": "onet-8462-standards-budgets-production-goals-rates",
  "onet-8466-calculate-labor-equipment-requirements-production": "onet-8466-calculate-labor-equipment-requirements-production",
  "onet-8490-verify-dimensions-alignments-clearances-finished": "onet-8490-verify-dimensions-alignments-clearances-finished",
  "onet-8504-develop-design-new-tools-dies": "onet-8504-develop-design-new-tools-dies"
}
REQ_FIELDS = {
  "onet-23627-compute-costs-labor-production-costs": [
    "hrs",
    "rate",
    "mat_c",
    "units"
  ],
  "onet-23628-examine-assembled-finished-products-conformance": [
    "insp",
    "passed",
    "rework",
    "scrap"
  ],
  "onet-23634-appraised-values-diamonds-gemstones-price": [
    "pts_ct",
    "per_ct",
    "grade_pct",
    "ask_usd"
  ],
  "onet-23637-write-modify-design-specifications-metal": [
    "thick_um",
    "min_um",
    "tens_mpa",
    "req_mpa"
  ],
  "onet-23640-record-weights-processing-times-finished": [
    "lots",
    "tot_g",
    "proc_s",
    "max_s"
  ],
  "onet-23998-program-computer-numerical-control-machines": [
    "cuts",
    "feed_mm",
    "len_mm",
    "tool_lim"
  ],
  "onet-3668-read-worker-logs-product-processing": [
    "shifts",
    "output",
    "target",
    "down_m"
  ],
  "onet-3672-compile-evaluate-statistical-data-maintain": [
    "obs",
    "in_ctrl",
    "out_ctrl",
    "ucl_val"
  ],
  "onet-5326-design-agricultural-machinery-components-equipment": [
    "load_n",
    "area_mm2",
    "yield_mpa",
    "sf_pct"
  ],
  "onet-5336-prepare-reports-sketches-working-drawings": [
    "dwgs",
    "done",
    "revs",
    "hrs_rem"
  ],
  "onet-5355-prepare-criteria-reports-plans-successful": [
    "gates",
    "met_g",
    "risks",
    "budget_k"
  ],
  "onet-7133-read-prescriptions-specifications-examine-models": [
    "req_um",
    "mod_um",
    "tol_um",
    "checks"
  ],
  "onet-7135-test-appliances-conformance-specifications-accurac": [
    "units",
    "passed",
    "watts",
    "max_w"
  ],
  "onet-7403-specify-power-supply-requirements-configuration": [
    "load_w",
    "eff_pct",
    "psu_w",
    "rails"
  ],
  "onet-8452-read-analyze-charts-orders-production": [
    "orders",
    "filled",
    "back_ord",
    "cap_day"
  ],
  "onet-8460-maintain-operations-data-time-production": [
    "run_m",
    "idle_m",
    "units",
    "shift_m"
  ],
  "onet-8462-standards-budgets-production-goals-rates": [
    "goal_u",
    "act_u",
    "bud_usd",
    "act_usd"
  ],
  "onet-8466-calculate-labor-equipment-requirements-production": [
    "qty",
    "u_per_hr",
    "shift_h",
    "avail_m"
  ],
  "onet-8490-verify-dimensions-alignments-clearances-finished": [
    "clr_um",
    "min_um",
    "runout",
    "max_ro"
  ],
  "onet-8504-develop-design-new-tools-dies": [
    "cavs",
    "shots_k",
    "life_k",
    "cost_usd"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-23627-compute-costs-labor-production-costs": [
    "hrs",
    "mat_c",
    "rate",
    "units"
  ],
  "onet-23628-examine-assembled-finished-products-conformance": [
    "insp",
    "passed",
    "rework",
    "scrap"
  ],
  "onet-23634-appraised-values-diamonds-gemstones-price": [
    "ask_usd",
    "grade_pct",
    "per_ct",
    "pts_ct"
  ],
  "onet-23637-write-modify-design-specifications-metal": [
    "min_um",
    "req_mpa",
    "tens_mpa",
    "thick_um"
  ],
  "onet-23640-record-weights-processing-times-finished": [
    "lots",
    "max_s",
    "proc_s",
    "tot_g"
  ],
  "onet-23998-program-computer-numerical-control-machines": [
    "cuts",
    "feed_mm",
    "len_mm",
    "tool_lim"
  ],
  "onet-3668-read-worker-logs-product-processing": [
    "down_m",
    "output",
    "shifts",
    "target"
  ],
  "onet-3672-compile-evaluate-statistical-data-maintain": [
    "in_ctrl",
    "obs",
    "out_ctrl",
    "ucl_val"
  ],
  "onet-5326-design-agricultural-machinery-components-equipment": [
    "area_mm2",
    "load_n",
    "sf_pct",
    "yield_mpa"
  ],
  "onet-5336-prepare-reports-sketches-working-drawings": [
    "done",
    "dwgs",
    "hrs_rem",
    "revs"
  ],
  "onet-5355-prepare-criteria-reports-plans-successful": [
    "budget_k",
    "gates",
    "met_g",
    "risks"
  ],
  "onet-7133-read-prescriptions-specifications-examine-models": [
    "checks",
    "mod_um",
    "req_um",
    "tol_um"
  ],
  "onet-7135-test-appliances-conformance-specifications-accurac": [
    "max_w",
    "passed",
    "units",
    "watts"
  ],
  "onet-7403-specify-power-supply-requirements-configuration": [
    "eff_pct",
    "load_w",
    "psu_w",
    "rails"
  ],
  "onet-8452-read-analyze-charts-orders-production": [
    "back_ord",
    "cap_day",
    "filled",
    "orders"
  ],
  "onet-8460-maintain-operations-data-time-production": [
    "idle_m",
    "run_m",
    "shift_m",
    "units"
  ],
  "onet-8462-standards-budgets-production-goals-rates": [
    "act_u",
    "act_usd",
    "bud_usd",
    "goal_u"
  ],
  "onet-8466-calculate-labor-equipment-requirements-production": [
    "avail_m",
    "qty",
    "shift_h",
    "u_per_hr"
  ],
  "onet-8490-verify-dimensions-alignments-clearances-finished": [
    "clr_um",
    "max_ro",
    "min_um",
    "runout"
  ],
  "onet-8504-develop-design-new-tools-dies": [
    "cavs",
    "cost_usd",
    "life_k",
    "shots_k"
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

    def fn_render_lct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hr = u.int_in(d["hrs"], 1, 50000)
        rt = u.int_in(d["rate"], 1, 2000)
        mc = u.int_in(d["mat_c"], 0, 10**7)
        un = u.int_in(d["units"], 1, 500000)
        if None in (hr, rt, mc, un):
            return u.inv(tid, "bad_input")
        tc = hr * rt + mc
        uc = u.div_he(tc, un)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cost": tc,
            "unit_cost": uc,
            "high_cost": uc > 500,
        }

    def fn_render_acf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ins = u.int_in(d["insp"], 1, 100000)
        ps = u.int_in(d["passed"], 0, 100000)
        rw = u.int_in(d["rework"], 0, 100000)
        sc = u.int_in(d["scrap"], 0, 100000)
        if None in (ins, ps, rw, sc) or ps + rw + sc != ins:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, ins)
        sbps = u.div_he(sc * 10000, ins)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "scrap_bps": sbps,
            "lot_ok": pbps >= 9500 and sc == 0,
        }

    def fn_render_gem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pts_ct"], 10, 5000)
        pc = u.int_in(d["per_ct"], 100, 100000)
        gp = u.int_in(d["grade_pct"], 20, 200)
        au = u.int_in(d["ask_usd"], 10, 10**7)
        if None in (pt, pc, gp, au):
            return u.inv(tid, "bad_input")
        bv = u.div_he(pt * pc, 100)
        av = u.div_he(bv * gp, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "base_usd": bv,
            "appraised_usd": av,
            "fair_ask": au <= av,
        }

    def fn_render_msp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        th = u.int_in(d["thick_um"], 10, 100000)
        mn = u.int_in(d["min_um"], 10, 100000)
        tm = u.int_in(d["tens_mpa"], 50, 5000)
        rm = u.int_in(d["req_mpa"], 50, 5000)
        if None in (th, mn, tm, rm):
            return u.inv(tid, "bad_input")
        tmg = th - mn
        smg = tm - rm
        return {
            "task_id": tid,
            "status": "valid",
            "thk_margin": tmg,
            "str_margin": smg,
            "spec_ok": tmg >= 0 and smg >= 0,
        }

    def fn_render_wtm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lots"], 1, 5000)
        tg = u.int_in(d["tot_g"], 1, 10**8)
        ps = u.int_in(d["proc_s"], 1, 10**7)
        ms = u.int_in(d["max_s"], 1, 100000)
        if None in (lt, tg, ps, ms):
            return u.inv(tid, "bad_input")
        ag = u.div_he(tg, lt)
        av_s = u.div_he(ps, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_g": ag,
            "avg_s": av_s,
            "on_time": av_s <= ms,
        }

    RENDER_FNS = {
        "onet-23627-compute-costs-labor-production-costs": fn_render_lct,
        "onet-23628-examine-assembled-finished-products-conformance": fn_render_acf,
        "onet-23634-appraised-values-diamonds-gemstones-price": fn_render_gem,
        "onet-23637-write-modify-design-specifications-metal": fn_render_msp,
        "onet-23640-record-weights-processing-times-finished": fn_render_wtm,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_num(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cuts"], 1, 50000)
        fd = u.int_in(d["feed_mm"], 1, 10000)
        ln = u.int_in(d["len_mm"], 1, 100000)
        tl = u.int_in(d["tool_lim"], 1, 100000)
        if None in (ct, fd, ln, tl):
            return u.inv(tid, "bad_input")
        rm = u.div_he(ct * ln, fd)
        wl = tl - ct
        return {
            "task_id": tid,
            "status": "valid",
            "run_min": rm,
            "wear_left": wl,
            "tool_ok": wl >= 0,
        }

    def fn_render_wlg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shifts"], 1, 500)
        op = u.int_in(d["output"], 0, 10**7)
        tg = u.int_in(d["target"], 1, 10**7)
        dm = u.int_in(d["down_m"], 0, 100000)
        if None in (sh, op, tg, dm):
            return u.inv(tid, "bad_input")
        ao = u.div_he(op, sh)
        gp = op - tg
        return {
            "task_id": tid,
            "status": "valid",
            "avg_output": ao,
            "goal_gap": gp,
            "met_goal": gp >= 0,
        }

    def fn_render_std(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ob = u.int_in(d["obs"], 1, 100000)
        ic = u.int_in(d["in_ctrl"], 0, 100000)
        oc = u.int_in(d["out_ctrl"], 0, 100000)
        uv = u.int_in(d["ucl_val"], 1, 100000)
        if None in (ob, ic, oc, uv) or ic + oc != ob:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ic * 10000, ob)
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_bps": cbps,
            "alert_cnt": oc,
            "stable": oc == 0 and cbps >= 9800,
        }

    def fn_render_agr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["load_n"], 10, 10**7)
        ar = u.int_in(d["area_mm2"], 1, 100000)
        ym = u.int_in(d["yield_mpa"], 50, 5000)
        sf = u.int_in(d["sf_pct"], 100, 1000)
        if None in (ln, ar, ym, sf):
            return u.inv(tid, "bad_input")
        st = u.div_he(ln, ar)
        al = u.div_he(ym * 100, sf)
        return {
            "task_id": tid,
            "status": "valid",
            "stress_mpa": st,
            "allow_mpa": al,
            "safe_des": st <= al,
        }

    def fn_render_wdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dw = u.int_in(d["dwgs"], 1, 5000)
        dn = u.int_in(d["done"], 0, 5000)
        rv = u.int_in(d["revs"], 0, 50000)
        hr = u.int_in(d["hrs_rem"], 0, 50000)
        if None in (dw, dn, rv, hr) or dn > dw:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dn * 10000, dw)
        op = dw - dn
        return {
            "task_id": tid,
            "status": "valid",
            "done_bps": dbps,
            "open_dwgs": op,
            "complete": op == 0,
        }

    RENDER_FNS = {
        "onet-23998-program-computer-numerical-control-machines": fn_render_num,
        "onet-3668-read-worker-logs-product-processing": fn_render_wlg,
        "onet-3672-compile-evaluate-statistical-data-maintain": fn_render_std,
        "onet-5326-design-agricultural-machinery-components-equipment": fn_render_agr,
        "onet-5336-prepare-reports-sketches-working-drawings": fn_render_wdr,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_cpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gt = u.int_in(d["gates"], 1, 500)
        mg = u.int_in(d["met_g"], 0, 500)
        rk = u.int_in(d["risks"], 0, 500)
        bk = u.int_in(d["budget_k"], 1, 50000)
        if None in (gt, mg, rk, bk) or mg > gt:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(mg * 10000, gt)
        un = gt - mg
        return {
            "task_id": tid,
            "status": "valid",
            "gate_bps": gbps,
            "unmet_gates": un,
            "go_live": un == 0 and rk == 0,
        }

    def fn_render_prx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_um"], 100, 10**6)
        md = u.int_in(d["mod_um"], 100, 10**6)
        tl = u.int_in(d["tol_um"], 1, 50000)
        ck = u.int_in(d["checks"], 1, 1000)
        if None in (rq, md, tl, ck):
            return u.inv(tid, "bad_input")
        dv = abs(md - rq)
        rm = tl - dv
        return {
            "task_id": tid,
            "status": "valid",
            "dev_um": dv,
            "rem_um": rm,
            "fit_ok": rm >= 0,
        }

    def fn_render_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 50000)
        ps = u.int_in(d["passed"], 0, 50000)
        wt = u.int_in(d["watts"], 1, 100000)
        mw = u.int_in(d["max_w"], 1, 100000)
        if None in (un, ps, wt, mw) or ps > un:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, un)
        wm = mw - wt
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "watt_margin": wm,
            "cert_ok": ps == un and wm >= 0,
        }

    def fn_render_psu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lw = u.int_in(d["load_w"], 1, 100000)
        ep = u.int_in(d["eff_pct"], 50, 99)
        pw = u.int_in(d["psu_w"], 1, 200000)
        rl = u.int_in(d["rails"], 1, 32)
        if None in (lw, ep, pw, rl):
            return u.inv(tid, "bad_input")
        iw = u.div_he(lw * 100, ep)
        mg = pw - lw
        return {
            "task_id": tid,
            "status": "valid",
            "input_w": iw,
            "margin_w": mg,
            "sized_ok": mg >= 0,
        }

    def fn_render_och(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 50000)
        fl = u.int_in(d["filled"], 0, 50000)
        bo = u.int_in(d["back_ord"], 0, 50000)
        cd = u.int_in(d["cap_day"], 1, 10000)
        if None in (od, fl, bo, cd) or fl > od:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fl * 10000, od)
        dc = u.div_he(bo, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": fbps,
            "days_clear": dc,
            "clear_ok": bo == 0,
        }

    RENDER_FNS = {
        "onet-5355-prepare-criteria-reports-plans-successful": fn_render_cpl,
        "onet-7133-read-prescriptions-specifications-examine-models": fn_render_prx,
        "onet-7135-test-appliances-conformance-specifications-accurac": fn_render_apt,
        "onet-7403-specify-power-supply-requirements-configuration": fn_render_psu,
        "onet-8452-read-analyze-charts-orders-production": fn_render_och,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_otm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["run_m"], 1, 1440)
        im = u.int_in(d["idle_m"], 0, 1440)
        un = u.int_in(d["units"], 0, 100000)
        sm = u.int_in(d["shift_m"], 60, 1440)
        if None in (rm, im, un, sm) or rm + im > sm:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rm * 10000, sm)
        ph = u.div_he(un * 60, rm)
        return {
            "task_id": tid,
            "status": "valid",
            "run_bps": rbps,
            "units_hr": ph,
            "eff_ok": rbps >= 8000,
        }

    def fn_render_sbd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gu = u.int_in(d["goal_u"], 1, 10**6)
        au = u.int_in(d["act_u"], 0, 10**6)
        bu = u.int_in(d["bud_usd"], 1, 10**8)
        cu = u.int_in(d["act_usd"], 0, 10**8)
        if None in (gu, au, bu, cu):
            return u.inv(tid, "bad_input")
        gbps = u.div_he(au * 10000, gu)
        vu = bu - cu
        return {
            "task_id": tid,
            "status": "valid",
            "goal_bps": gbps,
            "var_usd": vu,
            "on_plan": au >= gu and vu >= 0,
        }

    def fn_render_leq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["qty"], 1, 10**6)
        uh = u.int_in(d["u_per_hr"], 1, 10000)
        sh = u.int_in(d["shift_h"], 1, 24)
        am = u.int_in(d["avail_m"], 1, 500)
        if None in (qt, uh, sh, am):
            return u.inv(tid, "bad_input")
        rh = u.div_he(qt, uh)
        rm = u.div_he(rh, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "req_hrs": rh,
            "req_mach": rm,
            "cap_ok": rm <= am,
        }

    def fn_render_dcl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clr_um"], 0, 50000)
        mn = u.int_in(d["min_um"], 1, 50000)
        ro = u.int_in(d["runout"], 0, 5000)
        mr = u.int_in(d["max_ro"], 1, 5000)
        if None in (cl, mn, ro, mr):
            return u.inv(tid, "bad_input")
        cm = cl - mn
        rm = mr - ro
        return {
            "task_id": tid,
            "status": "valid",
            "clr_margin": cm,
            "ro_margin": rm,
            "aligned": cm >= 0 and rm >= 0,
        }

    def fn_render_tdi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cv = u.int_in(d["cavs"], 1, 128)
        sk = u.int_in(d["shots_k"], 1, 10000)
        lk = u.int_in(d["life_k"], 1, 20000)
        cs = u.int_in(d["cost_usd"], 100, 10**7)
        if None in (cv, sk, lk, cs):
            return u.inv(tid, "bad_input")
        tk = cv * sk
        rl = lk - sk
        return {
            "task_id": tid,
            "status": "valid",
            "parts_k": tk,
            "rem_life_k": rl,
            "die_ok": rl >= 0,
        }

    RENDER_FNS = {
        "onet-8460-maintain-operations-data-time-production": fn_render_otm,
        "onet-8462-standards-budgets-production-goals-rates": fn_render_sbd,
        "onet-8466-calculate-labor-equipment-requirements-production": fn_render_leq,
        "onet-8490-verify-dimensions-alignments-clearances-finished": fn_render_dcl,
        "onet-8504-develop-design-new-tools-dies": fn_render_tdi,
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
