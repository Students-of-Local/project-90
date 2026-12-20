#!/usr/bin/env python3
"""Clean-room independent verifier for onet-23627-compute-costs-labor-production-costs."""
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

    def fn_check_lct(tid, d, u):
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
        h = u.int_in(d["hrs"], 1, 50000)
        r = u.int_in(d["rate"], 1, 2000)
        m = u.int_in(d["mat_c"], 0, 10**7)
        q = u.int_in(d["units"], 1, 500000)
        if any(v is None for v in (h, r, m, q)):
            return u.inv(tid, "bad_input")
        tot = m + r * h
        per = rhe(tot, q)
        res = {"task_id": tid, "status": "valid"}
        res["total_cost"] = tot
        res["unit_cost"] = per
        res["high_cost"] = per > 500
        return res

    def fn_check_acf(tid, d, u):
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
        n = u.int_in(d["insp"], 1, 100000)
        p = u.int_in(d["passed"], 0, 100000)
        r = u.int_in(d["rework"], 0, 100000)
        s = u.int_in(d["scrap"], 0, 100000)
        if any(v is None for v in (n, p, r, s)) or p + r + s != n:
            return u.inv(tid, "bad_input")
        pr = rhe(p * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["pass_bps"] = pr
        out["scrap_bps"] = rhe(s * 10000, n)
        out["lot_ok"] = (pr >= 9500) and (s == 0)
        return out

    def fn_check_gem(tid, d, u):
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
        p = u.int_in(d["pts_ct"], 10, 5000)
        c = u.int_in(d["per_ct"], 100, 100000)
        g = u.int_in(d["grade_pct"], 20, 200)
        a = u.int_in(d["ask_usd"], 10, 10**7)
        if any(v is None for v in (p, c, g, a)):
            return u.inv(tid, "bad_input")
        base = rhe(c * p, 100)
        val = rhe(base * g, 100)
        res = {"task_id": tid, "status": "valid"}
        res["base_usd"] = base
        res["appraised_usd"] = val
        res["fair_ask"] = val >= a
        return res

    def fn_check_msp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["thick_um"], 10, 100000)
        m = u.int_in(d["min_um"], 10, 100000)
        s = u.int_in(d["tens_mpa"], 50, 5000)
        r = u.int_in(d["req_mpa"], 50, 5000)
        if any(v is None for v in (t, m, s, r)):
            return u.inv(tid, "bad_input")
        dt = t - m
        ds = s - r
        out = {"task_id": tid, "status": "valid"}
        out["thk_margin"] = dt
        out["str_margin"] = ds
        out["spec_ok"] = (t >= m) and (s >= r)
        return out

    def fn_check_wtm(tid, d, u):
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
        l = u.int_in(d["lots"], 1, 5000)
        g = u.int_in(d["tot_g"], 1, 10**8)
        p = u.int_in(d["proc_s"], 1, 10**7)
        m = u.int_in(d["max_s"], 1, 100000)
        if any(v is None for v in (l, g, p, m)):
            return u.inv(tid, "bad_input")
        s_avg = rhe(p, l)
        res = {"task_id": tid, "status": "valid"}
        res["avg_g"] = rhe(g, l)
        res["avg_s"] = s_avg
        res["on_time"] = s_avg <= m
        return res

    CHECK_FNS = {
        "onet-23627-compute-costs-labor-production-costs": fn_check_lct,
        "onet-23628-examine-assembled-finished-products-conformance": fn_check_acf,
        "onet-23634-appraised-values-diamonds-gemstones-price": fn_check_gem,
        "onet-23637-write-modify-design-specifications-metal": fn_check_msp,
        "onet-23640-record-weights-processing-times-finished": fn_check_wtm,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_num(tid, d, u):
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
        c = u.int_in(d["cuts"], 1, 50000)
        f = u.int_in(d["feed_mm"], 1, 10000)
        l = u.int_in(d["len_mm"], 1, 100000)
        t = u.int_in(d["tool_lim"], 1, 100000)
        if any(v is None for v in (c, f, l, t)):
            return u.inv(tid, "bad_input")
        rem = t - c
        res = {"task_id": tid, "status": "valid"}
        res["run_min"] = rhe(l * c, f)
        res["wear_left"] = rem
        res["tool_ok"] = c <= t
        return res

    def fn_check_wlg(tid, d, u):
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
        s = u.int_in(d["shifts"], 1, 500)
        o = u.int_in(d["output"], 0, 10**7)
        t = u.int_in(d["target"], 1, 10**7)
        dw = u.int_in(d["down_m"], 0, 100000)
        if any(v is None for v in (s, o, t, dw)):
            return u.inv(tid, "bad_input")
        diff = o - t
        out = {"task_id": tid, "status": "valid"}
        out["avg_output"] = rhe(o, s)
        out["goal_gap"] = diff
        out["met_goal"] = o >= t
        return out

    def fn_check_std(tid, d, u):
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
        o = u.int_in(d["obs"], 1, 100000)
        i = u.int_in(d["in_ctrl"], 0, 100000)
        x = u.int_in(d["out_ctrl"], 0, 100000)
        u_v = u.int_in(d["ucl_val"], 1, 100000)
        if any(v is None for v in (o, i, x, u_v)) or i + x != o:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, o)
        res = {"task_id": tid, "status": "valid"}
        res["ctrl_bps"] = rate
        res["alert_cnt"] = x
        res["stable"] = (x == 0) and (rate >= 9800)
        return res

    def fn_check_agr(tid, d, u):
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
        l = u.int_in(d["load_n"], 10, 10**7)
        a = u.int_in(d["area_mm2"], 1, 100000)
        y = u.int_in(d["yield_mpa"], 50, 5000)
        s = u.int_in(d["sf_pct"], 100, 1000)
        if any(v is None for v in (l, a, y, s)):
            return u.inv(tid, "bad_input")
        st = rhe(l, a)
        al = rhe(y * 100, s)
        out = {"task_id": tid, "status": "valid"}
        out["stress_mpa"] = st
        out["allow_mpa"] = al
        out["safe_des"] = al >= st
        return out

    def fn_check_wdr(tid, d, u):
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
        dw = u.int_in(d["dwgs"], 1, 5000)
        dn = u.int_in(d["done"], 0, 5000)
        rv = u.int_in(d["revs"], 0, 50000)
        hr = u.int_in(d["hrs_rem"], 0, 50000)
        if any(v is None for v in (dw, dn, rv, hr)) or dn > dw:
            return u.inv(tid, "bad_input")
        left = dw - dn
        res = {"task_id": tid, "status": "valid"}
        res["done_bps"] = rhe(dn * 10000, dw)
        res["open_dwgs"] = left
        res["complete"] = left == 0
        return res

    CHECK_FNS = {
        "onet-23998-program-computer-numerical-control-machines": fn_check_num,
        "onet-3668-read-worker-logs-product-processing": fn_check_wlg,
        "onet-3672-compile-evaluate-statistical-data-maintain": fn_check_std,
        "onet-5326-design-agricultural-machinery-components-equipment": fn_check_agr,
        "onet-5336-prepare-reports-sketches-working-drawings": fn_check_wdr,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_cpl(tid, d, u):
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
        g = u.int_in(d["gates"], 1, 500)
        m = u.int_in(d["met_g"], 0, 500)
        r = u.int_in(d["risks"], 0, 500)
        b = u.int_in(d["budget_k"], 1, 50000)
        if any(v is None for v in (g, m, r, b)) or m > g:
            return u.inv(tid, "bad_input")
        rem = g - m
        res = {"task_id": tid, "status": "valid"}
        res["gate_bps"] = rhe(m * 10000, g)
        res["unmet_gates"] = rem
        res["go_live"] = (rem == 0) and (r == 0)
        return res

    def fn_check_prx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_um"], 100, 10**6)
        m = u.int_in(d["mod_um"], 100, 10**6)
        t = u.int_in(d["tol_um"], 1, 50000)
        c = u.int_in(d["checks"], 1, 1000)
        if any(v is None for v in (r, m, t, c)):
            return u.inv(tid, "bad_input")
        err = m - r if m >= r else r - m
        out = {"task_id": tid, "status": "valid"}
        out["dev_um"] = err
        out["rem_um"] = t - err
        out["fit_ok"] = err <= t
        return out

    def fn_check_apt(tid, d, u):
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
        q = u.int_in(d["units"], 1, 50000)
        p = u.int_in(d["passed"], 0, 50000)
        w = u.int_in(d["watts"], 1, 100000)
        m = u.int_in(d["max_w"], 1, 100000)
        if any(v is None for v in (q, p, w, m)) or p > q:
            return u.inv(tid, "bad_input")
        diff = m - w
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rhe(p * 10000, q)
        res["watt_margin"] = diff
        res["cert_ok"] = (p == q) and (w <= m)
        return res

    def fn_check_psu(tid, d, u):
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
        l = u.int_in(d["load_w"], 1, 100000)
        e = u.int_in(d["eff_pct"], 50, 99)
        p = u.int_in(d["psu_w"], 1, 200000)
        r = u.int_in(d["rails"], 1, 32)
        if any(v is None for v in (l, e, p, r)):
            return u.inv(tid, "bad_input")
        rem = p - l
        out = {"task_id": tid, "status": "valid"}
        out["input_w"] = rhe(l * 100, e)
        out["margin_w"] = rem
        out["sized_ok"] = p >= l
        return out

    def fn_check_och(tid, d, u):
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
        o = u.int_in(d["orders"], 1, 50000)
        f = u.int_in(d["filled"], 0, 50000)
        b = u.int_in(d["back_ord"], 0, 50000)
        c = u.int_in(d["cap_day"], 1, 10000)
        if any(v is None for v in (o, f, b, c)) or f > o:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["fill_bps"] = rhe(f * 10000, o)
        res["days_clear"] = rhe(b, c)
        res["clear_ok"] = b == 0
        return res

    CHECK_FNS = {
        "onet-5355-prepare-criteria-reports-plans-successful": fn_check_cpl,
        "onet-7133-read-prescriptions-specifications-examine-models": fn_check_prx,
        "onet-7135-test-appliances-conformance-specifications-accurac": fn_check_apt,
        "onet-7403-specify-power-supply-requirements-configuration": fn_check_psu,
        "onet-8452-read-analyze-charts-orders-production": fn_check_och,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_otm(tid, d, u):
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
        r = u.int_in(d["run_m"], 1, 1440)
        i = u.int_in(d["idle_m"], 0, 1440)
        q = u.int_in(d["units"], 0, 100000)
        s = u.int_in(d["shift_m"], 60, 1440)
        if any(v is None for v in (r, i, q, s)) or r + i > s:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["run_bps"] = rate
        res["units_hr"] = rhe(q * 60, r)
        res["eff_ok"] = rate >= 8000
        return res

    def fn_check_sbd(tid, d, u):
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
        g = u.int_in(d["goal_u"], 1, 10**6)
        a = u.int_in(d["act_u"], 0, 10**6)
        b = u.int_in(d["bud_usd"], 1, 10**8)
        c = u.int_in(d["act_usd"], 0, 10**8)
        if any(v is None for v in (g, a, b, c)):
            return u.inv(tid, "bad_input")
        diff = b - c
        out = {"task_id": tid, "status": "valid"}
        out["goal_bps"] = rhe(a * 10000, g)
        out["var_usd"] = diff
        out["on_plan"] = (a >= g) and (b >= c)
        return out

    def fn_check_leq(tid, d, u):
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
        q = u.int_in(d["qty"], 1, 10**6)
        r = u.int_in(d["u_per_hr"], 1, 10000)
        s = u.int_in(d["shift_h"], 1, 24)
        a = u.int_in(d["avail_m"], 1, 500)
        if any(v is None for v in (q, r, s, a)):
            return u.inv(tid, "bad_input")
        hrs = rhe(q, r)
        mch = rhe(hrs, s)
        res = {"task_id": tid, "status": "valid"}
        res["req_hrs"] = hrs
        res["req_mach"] = mch
        res["cap_ok"] = a >= mch
        return res

    def fn_check_dcl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clr_um"], 0, 50000)
        m = u.int_in(d["min_um"], 1, 50000)
        r = u.int_in(d["runout"], 0, 5000)
        mx = u.int_in(d["max_ro"], 1, 5000)
        if any(v is None for v in (c, m, r, mx)):
            return u.inv(tid, "bad_input")
        dc = c - m
        dr = mx - r
        out = {"task_id": tid, "status": "valid"}
        out["clr_margin"] = dc
        out["ro_margin"] = dr
        out["aligned"] = (c >= m) and (r <= mx)
        return out

    def fn_check_tdi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cavs"], 1, 128)
        s = u.int_in(d["shots_k"], 1, 10000)
        l = u.int_in(d["life_k"], 1, 20000)
        u_c = u.int_in(d["cost_usd"], 100, 10**7)
        if any(v is None for v in (c, s, l, u_c)):
            return u.inv(tid, "bad_input")
        rem = l - s
        res = {"task_id": tid, "status": "valid"}
        res["parts_k"] = s * c
        res["rem_life_k"] = rem
        res["die_ok"] = s <= l
        return res

    CHECK_FNS = {
        "onet-8460-maintain-operations-data-time-production": fn_check_otm,
        "onet-8462-standards-budgets-production-goals-rates": fn_check_sbd,
        "onet-8466-calculate-labor-equipment-requirements-production": fn_check_leq,
        "onet-8490-verify-dimensions-alignments-clearances-finished": fn_check_dcl,
        "onet-8504-develop-design-new-tools-dies": fn_check_tdi,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Compute costs of labor and materials to determine production costs of products and articles": "onet-23627-compute-costs-labor-production-costs",
  "Examine assembled or finished products to ensure conformance to specifications": "onet-23628-examine-assembled-finished-products-conformance",
  "Determine appraised values of diamonds and other gemstones based on price guides, market fluctuations": "onet-23634-appraised-values-diamonds-gemstones-price",
  "Write or modify design specifications such as the metal contents and weights of items": "onet-23637-write-modify-design-specifications-metal",
  "Record the weights and processing times of finished pieces": "onet-23640-record-weights-processing-times-finished",
  "Program computer numerical control machines": "onet-23998-program-computer-numerical-control-machines",
  "Read worker logs, product processing sheets": "onet-3668-read-worker-logs-product-processing",
  "Compile and evaluate statistical data to determine and maintain quality and reliability of products": "onet-3672-compile-evaluate-statistical-data-maintain",
  "Design agricultural machinery components and equipment, using computer-aided design (CAD) technology": "onet-5326-design-agricultural-machinery-components-equipment",
  "Prepare reports, sketches, working drawings, specifications, proposals, and budgets for proposed sites or systems": "onet-5336-prepare-reports-sketches-working-drawings",
  "Prepare necessary criteria, procedures, reports": "onet-5355-prepare-criteria-reports-plans-successful",
  "Read prescriptions or specifications and examine models or impressions": "onet-7133-read-prescriptions-specifications-examine-models",
  "Test appliances for conformance to specifications and accuracy of occlusion, using articulators and micrometers": "onet-7135-test-appliances-conformance-specifications-accurac",
  "Specify power supply requirements and configuration": "onet-7403-specify-power-supply-requirements-configuration",
  "Read and analyze charts, work orders, production schedules": "onet-8452-read-analyze-charts-orders-production",
  "Maintain operations data, such as time, production, and cost records": "onet-8460-maintain-operations-data-time-production",
  "Determine standards, budgets, production goals, and rates": "onet-8462-standards-budgets-production-goals-rates",
  "Calculate labor and equipment requirements and production specifications, using standard formulas": "onet-8466-calculate-labor-equipment-requirements-production",
  "Verify dimensions, alignments, and clearances of finished parts for conformance to specifications": "onet-8490-verify-dimensions-alignments-clearances-finished",
  "Develop and design new tools and dies, using computer-aided design software": "onet-8504-develop-design-new-tools-dies"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
