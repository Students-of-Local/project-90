#!/usr/bin/env python3
"""Clean-room independent verifier for onet-14671-evaluate-current-emerging-technologies-consider."""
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
  "onet-14671-evaluate-current-emerging-technologies-consider": "onet-14671-evaluate-current-emerging-technologies-consider",
  "onet-14680-develop-approve-project-plans-schedules": "onet-14680-develop-approve-project-plans-schedules",
  "onet-14682-develop-engineering-software-engineering-integrat": "onet-14682-develop-engineering-software-engineering-integrat",
  "onet-14688-complete-models-simulations-manual-automated": "onet-14688-complete-models-simulations-manual-automated",
  "onet-14692-develop-application-software": "onet-14692-develop-application-software",
  "onet-16059-estimate-costs-component-implementation-operation": "onet-16059-estimate-costs-component-implementation-operation",
  "onet-16065-prepare-activity-performance-reports": "onet-16065-prepare-activity-performance-reports",
  "onet-16076-document-user-support-activity-problems": "onet-16076-document-user-support-activity-problems",
  "onet-16077-document-technical-specifications-operating-stand": "onet-16077-document-technical-specifications-operating-stand",
  "onet-16078-document-hardware-software-installation-use": "onet-16078-document-hardware-software-installation-use",
  "onet-16135-maintain-library-model-documents-templates": "onet-16135-maintain-library-model-documents-templates",
  "onet-16137-create-review-technical-design-documentation": "onet-16137-create-review-technical-design-documentation",
  "onet-16142-document-specifications-business-intelligence-tec": "onet-16142-document-specifications-business-intelligence-tec",
  "onet-16147-analyze-technology-trends-identify-markets": "onet-16147-analyze-technology-trends-identify-markets",
  "onet-16164-develop-implementation-plans-include-analyses": "onet-16164-develop-implementation-plans-include-analyses",
  "onet-16168-prepare-project-status-reports-collecting": "onet-16168-prepare-project-status-reports-collecting",
  "onet-16170-develop-update-project-plans-technology": "onet-16170-develop-update-project-plans-technology",
  "onet-16194-review-evaluate-competitive-products-film": "onet-16194-review-evaluate-competitive-products-film",
  "onet-16199-balance-adjust-gameplay-experiences-critical": "onet-16199-balance-adjust-gameplay-experiences-critical",
  "onet-16205-prepare-revise-initial-game-sketches": "onet-16205-prepare-revise-initial-game-sketches"
}
REQ_FIELDS = {
  "onet-14671-evaluate-current-emerging-technologies-consider": [
    "cost_pts",
    "port_pts",
    "comp_pts",
    "min_tot"
  ],
  "onet-14680-develop-approve-project-plans-schedules": [
    "miles_tot",
    "appr_m",
    "bud_k",
    "cap_k"
  ],
  "onet-14682-develop-engineering-software-engineering-integrat": [
    "services",
    "integ_ok",
    "max_hops",
    "sla_hops"
  ],
  "onet-14688-complete-models-simulations-manual-automated": [
    "runs_tot",
    "conv_ok",
    "err_bps",
    "tol_bps"
  ],
  "onet-14692-develop-application-software": [
    "stories",
    "done_st",
    "bugs_open",
    "cov_bps"
  ],
  "onet-16059-estimate-costs-component-implementation-operation": [
    "impl_k",
    "ops_yr_k",
    "yrs_cnt",
    "bud_k"
  ],
  "onet-16065-prepare-activity-performance-reports": [
    "metrics",
    "met_sla",
    "p99_ms",
    "cap_ms"
  ],
  "onet-16076-document-user-support-activity-problems": [
    "cases",
    "logged_c",
    "kb_link",
    "csat_bps"
  ],
  "onet-16077-document-technical-specifications-operating-stand": [
    "params",
    "std_ok",
    "margin_db",
    "min_db"
  ],
  "onet-16078-document-hardware-software-installation-use": [
    "steps",
    "tested_s",
    "env_cnt",
    "err_cnt"
  ],
  "onet-16135-maintain-library-model-documents-templates": [
    "tmpls",
    "fresh_t",
    "reused_t",
    "max_age_d"
  ],
  "onet-16137-create-review-technical-design-documentation": [
    "sections",
    "signed_s",
    "defects",
    "max_def"
  ],
  "onet-16142-document-specifications-business-intelligence-tec": [
    "kpis",
    "def_ok",
    "src_map",
    "fresh_h"
  ],
  "onet-16147-analyze-technology-trends-identify-markets": [
    "segs",
    "grow_bps",
    "tam_m",
    "min_tam"
  ],
  "onet-16164-develop-implementation-plans-include-analyses": [
    "gain_k",
    "cost_k",
    "pay_mo",
    "max_mo"
  ],
  "onet-16168-prepare-project-status-reports-collecting": [
    "streams",
    "green_s",
    "risks_hi",
    "slip_d"
  ],
  "onet-16170-develop-update-project-plans-technology": [
    "tasks",
    "updated",
    "baselined",
    "var_days"
  ],
  "onet-16194-review-evaluate-competitive-products-film": [
    "rivals",
    "bench_ok",
    "feat_win",
    "feat_tot"
  ],
  "onet-16199-balance-adjust-gameplay-experiences-critical": [
    "matches",
    "win_bps",
    "min_bps",
    "max_bps"
  ],
  "onet-16205-prepare-revise-initial-game-sketches": [
    "scenes",
    "sketched",
    "rev_cnt",
    "appr_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-14671-evaluate-current-emerging-technologies-consider": [
    "comp_pts",
    "cost_pts",
    "min_tot",
    "port_pts"
  ],
  "onet-14680-develop-approve-project-plans-schedules": [
    "appr_m",
    "bud_k",
    "cap_k",
    "miles_tot"
  ],
  "onet-14682-develop-engineering-software-engineering-integrat": [
    "integ_ok",
    "max_hops",
    "services",
    "sla_hops"
  ],
  "onet-14688-complete-models-simulations-manual-automated": [
    "conv_ok",
    "err_bps",
    "runs_tot",
    "tol_bps"
  ],
  "onet-14692-develop-application-software": [
    "bugs_open",
    "cov_bps",
    "done_st",
    "stories"
  ],
  "onet-16059-estimate-costs-component-implementation-operation": [
    "bud_k",
    "impl_k",
    "ops_yr_k",
    "yrs_cnt"
  ],
  "onet-16065-prepare-activity-performance-reports": [
    "cap_ms",
    "met_sla",
    "metrics",
    "p99_ms"
  ],
  "onet-16076-document-user-support-activity-problems": [
    "cases",
    "csat_bps",
    "kb_link",
    "logged_c"
  ],
  "onet-16077-document-technical-specifications-operating-stand": [
    "margin_db",
    "min_db",
    "params",
    "std_ok"
  ],
  "onet-16078-document-hardware-software-installation-use": [
    "env_cnt",
    "err_cnt",
    "steps",
    "tested_s"
  ],
  "onet-16135-maintain-library-model-documents-templates": [
    "fresh_t",
    "max_age_d",
    "reused_t",
    "tmpls"
  ],
  "onet-16137-create-review-technical-design-documentation": [
    "defects",
    "max_def",
    "sections",
    "signed_s"
  ],
  "onet-16142-document-specifications-business-intelligence-tec": [
    "def_ok",
    "fresh_h",
    "kpis",
    "src_map"
  ],
  "onet-16147-analyze-technology-trends-identify-markets": [
    "grow_bps",
    "min_tam",
    "segs",
    "tam_m"
  ],
  "onet-16164-develop-implementation-plans-include-analyses": [
    "cost_k",
    "gain_k",
    "max_mo",
    "pay_mo"
  ],
  "onet-16168-prepare-project-status-reports-collecting": [
    "green_s",
    "risks_hi",
    "slip_d",
    "streams"
  ],
  "onet-16170-develop-update-project-plans-technology": [
    "baselined",
    "tasks",
    "updated",
    "var_days"
  ],
  "onet-16194-review-evaluate-competitive-products-film": [
    "bench_ok",
    "feat_tot",
    "feat_win",
    "rivals"
  ],
  "onet-16199-balance-adjust-gameplay-experiences-critical": [
    "matches",
    "max_bps",
    "min_bps",
    "win_bps"
  ],
  "onet-16205-prepare-revise-initial-game-sketches": [
    "appr_cnt",
    "rev_cnt",
    "scenes",
    "sketched"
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

    def fn_check_tev(tid, d, u):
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
        a = u.int_in(d["cost_pts"], 0, 100)
        b = u.int_in(d["port_pts"], 0, 100)
        c = u.int_in(d["comp_pts"], 0, 100)
        m = u.int_in(d["min_tot"], 1, 300)
        if any(v is None for v in (a, b, c, m)):
            return u.inv(tid, "bad_input")
        sm = a + b + c
        mean = rhe(sm * 100, 3)
        res = {"task_id": tid, "status": "valid"}
        res["total_pts"] = sm
        res["avg_x100"] = mean
        res["adopt"] = sm >= m
        return res

    def fn_check_ppl(tid, d, u):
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
        m = u.int_in(d["miles_tot"], 1, 5000)
        a = u.int_in(d["appr_m"], 0, 5000)
        b = u.int_in(d["bud_k"], 1, 10**7)
        c = u.int_in(d["cap_k"], 1, 10**7)
        if any(v is None for v in (m, a, b, c)) or a > m:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, m)
        ov = b - c if b > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["appr_bps"] = rate
        out["over_bud_k"] = ov
        out["plan_ok"] = (a == m) and (b <= c)
        return out

    def fn_check_arc(tid, d, u):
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
        s = u.int_in(d["services"], 1, 5000)
        i = u.int_in(d["integ_ok"], 0, 5000)
        m = u.int_in(d["max_hops"], 1, 100)
        h = u.int_in(d["sla_hops"], 1, 100)
        if any(v is None for v in (s, i, m, h)) or i > s:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, s)
        ov = m - h if m > h else 0
        res = {"task_id": tid, "status": "valid"}
        res["integ_bps"] = rate
        res["hop_excess"] = ov
        res["arch_pass"] = (i == s) and (m <= h)
        return res

    def fn_check_sim(tid, d, u):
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
        r = u.int_in(d["runs_tot"], 1, 100000)
        c = u.int_in(d["conv_ok"], 0, 100000)
        e = u.int_in(d["err_bps"], 0, 10000)
        t = u.int_in(d["tol_bps"], 1, 10000)
        if any(v is None for v in (r, c, e, t)) or c > r:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, r)
        ex = e - t if e > t else 0
        out = {"task_id": tid, "status": "valid"}
        out["conv_bps"] = rate
        out["err_excess"] = ex
        out["sim_valid"] = (c == r) and (e <= t)
        return out

    def fn_check_adv(tid, d, u):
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
        s = u.int_in(d["stories"], 1, 50000)
        dn = u.int_in(d["done_st"], 0, 50000)
        b = u.int_in(d["bugs_open"], 0, 50000)
        c = u.int_in(d["cov_bps"], 0, 10000)
        if any(v is None for v in (s, dn, b, c)) or dn > s:
            return u.inv(tid, "bad_input")
        rate = rhe(dn * 10000, s)
        left = s - dn
        res = {"task_id": tid, "status": "valid"}
        res["done_bps"] = rate
        res["open_stories"] = left
        res["release_go"] = (left == 0) and (b == 0) and (c >= 8000)
        return res

    CHECK_FNS = {
        "onet-14671-evaluate-current-emerging-technologies-consider": fn_check_tev,
        "onet-14680-develop-approve-project-plans-schedules": fn_check_ppl,
        "onet-14682-develop-engineering-software-engineering-integrat": fn_check_arc,
        "onet-14688-complete-models-simulations-manual-automated": fn_check_sim,
        "onet-14692-develop-application-software": fn_check_adv,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_cst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["impl_k"], 1, 10**7)
        o = u.int_in(d["ops_yr_k"], 0, 10**6)
        y = u.int_in(d["yrs_cnt"], 1, 30)
        b = u.int_in(d["bud_k"], 1, 10**8)
        if any(v is None for v in (i, o, y, b)):
            return u.inv(tid, "bad_input")
        tot = i + y * o
        ex = tot - b if tot > b else 0
        res = {"task_id": tid, "status": "valid"}
        res["tco_k"] = tot
        res["over_bud_k"] = ex
        res["within_bud"] = tot <= b
        return res

    def fn_check_prf(tid, d, u):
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
        m = u.int_in(d["metrics"], 1, 5000)
        s = u.int_in(d["met_sla"], 0, 5000)
        p = u.int_in(d["p99_ms"], 1, 600000)
        c = u.int_in(d["cap_ms"], 1, 600000)
        if any(v is None for v in (m, s, p, c)) or s > m:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, m)
        ex = p - c if p > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["sla_bps"] = rate
        out["lat_excess"] = ex
        out["perf_ok"] = (s == m) and (p <= c)
        return out

    def fn_check_sup(tid, d, u):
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
        c = u.int_in(d["cases"], 1, 100000)
        l = u.int_in(d["logged_c"], 0, 100000)
        k = u.int_in(d["kb_link"], 0, 100000)
        s = u.int_in(d["csat_bps"], 0, 10000)
        if any(v is None for v in (c, l, k, s)) or l > c or k > l:
            return u.inv(tid, "bad_input")
        rl = rhe(l * 10000, c)
        rk = rhe(k * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["log_bps"] = rl
        res["kb_bps"] = rk
        res["support_ok"] = (l == c) and (s >= 8500)
        return res

    def fn_check_tel(tid, d, u):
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
        p = u.int_in(d["params"], 1, 10000)
        s = u.int_in(d["std_ok"], 0, 10000)
        m = u.int_in(d["margin_db"], 0, 100)
        n = u.int_in(d["min_db"], 1, 100)
        if any(v is None for v in (p, s, m, n)) or s > p:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, p)
        short = n - m if n > m else 0
        out = {"task_id": tid, "status": "valid"}
        out["std_bps"] = rate
        out["db_gap"] = short
        out["spec_pass"] = (s == p) and (m >= n)
        return out

    def fn_check_ins(tid, d, u):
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
        s = u.int_in(d["steps"], 1, 10000)
        t = u.int_in(d["tested_s"], 0, 10000)
        e = u.int_in(d["env_cnt"], 1, 50)
        r = u.int_in(d["err_cnt"], 0, 10000)
        if any(v is None for v in (s, t, e, r)) or t > s:
            return u.inv(tid, "bad_input")
        rate = rhe(t * 10000, s)
        rem = s - t
        res = {"task_id": tid, "status": "valid"}
        res["tested_bps"] = rate
        res["untested"] = rem
        res["install_ok"] = (rem == 0) and (r == 0) and (e >= 2)
        return res

    CHECK_FNS = {
        "onet-16059-estimate-costs-component-implementation-operation": fn_check_cst,
        "onet-16065-prepare-activity-performance-reports": fn_check_prf,
        "onet-16076-document-user-support-activity-problems": fn_check_sup,
        "onet-16077-document-technical-specifications-operating-stand": fn_check_tel,
        "onet-16078-document-hardware-software-installation-use": fn_check_ins,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_tpl(tid, d, u):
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
        t = u.int_in(d["tmpls"], 1, 50000)
        f = u.int_in(d["fresh_t"], 0, 50000)
        r = u.int_in(d["reused_t"], 0, 50000)
        m = u.int_in(d["max_age_d"], 1, 3650)
        if any(v is None for v in (t, f, r, m)) or f > t or r > t:
            return u.inv(tid, "bad_input")
        rf = rhe(f * 10000, t)
        rr = rhe(r * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["fresh_bps"] = rf
        res["reuse_bps"] = rr
        res["lib_healthy"] = (f == t) and (m <= 365)
        return res

    def fn_check_tdd(tid, d, u):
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
        s = u.int_in(d["sections"], 1, 1000)
        g = u.int_in(d["signed_s"], 0, 1000)
        df = u.int_in(d["defects"], 0, 5000)
        m = u.int_in(d["max_def"], 0, 5000)
        if any(v is None for v in (s, g, df, m)) or g > s:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, s)
        ex = df - m if df > m else 0
        out = {"task_id": tid, "status": "valid"}
        out["signed_bps"] = rate
        out["def_excess"] = ex
        out["tdd_approved"] = (g == s) and (df <= m)
        return out

    def fn_check_bis(tid, d, u):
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
        k = u.int_in(d["kpis"], 1, 5000)
        o = u.int_in(d["def_ok"], 0, 5000)
        s = u.int_in(d["src_map"], 0, 5000)
        h = u.int_in(d["fresh_h"], 1, 720)
        if any(v is None for v in (k, o, s, h)) or o > k or s > k:
            return u.inv(tid, "bad_input")
        ro = rhe(o * 10000, k)
        rs = rhe(s * 10000, k)
        res = {"task_id": tid, "status": "valid"}
        res["def_bps"] = ro
        res["src_bps"] = rs
        res["bi_ready"] = (o == k) and (s == k) and (h <= 24)
        return res

    def fn_check_mkt(tid, d, u):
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
        s = u.int_in(d["segs"], 1, 500)
        g = u.int_in(d["grow_bps"], 0, 50000)
        t = u.int_in(d["tam_m"], 1, 10**7)
        m = u.int_in(d["min_tam"], 1, 10**7)
        if any(v is None for v in (s, g, t, m)):
            return u.inv(tid, "bad_input")
        nxt = t + rhe(t * g, 10000)
        avg = rhe(t * 100, s)
        out = {"task_id": tid, "status": "valid"}
        out["proj_tam_m"] = nxt
        out["seg_tam_x100"] = avg
        out["attractive"] = (nxt >= m) and (g >= 1000)
        return out

    def fn_check_roi(tid, d, u):
        def rhe(n, q):
            sgn = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sgn * r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gain_k"], 0, 10**8)
        c = u.int_in(d["cost_k"], 1, 10**8)
        p = u.int_in(d["pay_mo"], 1, 360)
        m = u.int_in(d["max_mo"], 1, 360)
        if any(v is None for v in (g, c, p, m)):
            return u.inv(tid, "bad_input")
        diff = g - c
        bps = rhe(diff * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["net_gain_k"] = diff
        res["roi_bps"] = bps
        res["approve_roi"] = (g > c) and (p <= m)
        return res

    CHECK_FNS = {
        "onet-16135-maintain-library-model-documents-templates": fn_check_tpl,
        "onet-16137-create-review-technical-design-documentation": fn_check_tdd,
        "onet-16142-document-specifications-business-intelligence-tec": fn_check_bis,
        "onet-16147-analyze-technology-trends-identify-markets": fn_check_mkt,
        "onet-16164-develop-implementation-plans-include-analyses": fn_check_roi,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_sts(tid, d, u):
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
        s = u.int_in(d["streams"], 1, 500)
        g = u.int_in(d["green_s"], 0, 500)
        r = u.int_in(d["risks_hi"], 0, 500)
        p = u.int_in(d["slip_d"], 0, 365)
        if any(v is None for v in (s, g, r, p)) or g > s:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, s)
        bad = s - g
        res = {"task_id": tid, "status": "valid"}
        res["green_bps"] = rate
        res["at_risk_s"] = bad
        res["on_track"] = (bad == 0) and (r == 0) and (p == 0)
        return res

    def fn_check_upl(tid, d, u):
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
        t = u.int_in(d["tasks"], 1, 50000)
        p = u.int_in(d["updated"], 0, 50000)
        b = u.int_in(d["baselined"], 0, 50000)
        v = u.int_in(d["var_days"], 0, 365)
        if any(x is None for x in (t, p, b, v)) or p > t or b > t:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, t)
        rb = rhe(b * 10000, t)
        out = {"task_id": tid, "status": "valid"}
        out["upd_bps"] = rp
        out["base_bps"] = rb
        out["plan_fresh"] = (p == t) and (b == t) and (v <= 5)
        return out

    def fn_check_cev(tid, d, u):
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
        r = u.int_in(d["rivals"], 1, 500)
        b = u.int_in(d["bench_ok"], 0, 500)
        w = u.int_in(d["feat_win"], 0, 5000)
        t = u.int_in(d["feat_tot"], 1, 5000)
        if any(v is None for v in (r, b, w, t)) or b > r or w > t:
            return u.inv(tid, "bad_input")
        rb = rhe(b * 10000, r)
        rw = rhe(w * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["bench_bps"] = rb
        res["win_bps"] = rw
        res["leading"] = (b == r) and (rw >= 6000)
        return res

    def fn_check_gpl(tid, d, u):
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
        m = u.int_in(d["matches"], 1, 10**7)
        w = u.int_in(d["win_bps"], 0, 10000)
        lo = u.int_in(d["min_bps"], 0, 10000)
        hi = u.int_in(d["max_bps"], 0, 10000)
        if any(v is None for v in (m, w, lo, hi)) or lo > hi:
            return u.inv(tid, "bad_input")
        est = rhe(m * w, 10000)
        sk = w - 5000 if w >= 5000 else 5000 - w
        out = {"task_id": tid, "status": "valid"}
        out["est_wins"] = est
        out["skew_bps"] = sk
        out["balanced"] = (w >= lo) and (w <= hi) and (m >= 100)
        return out

    def fn_check_skt(tid, d, u):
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
        s = u.int_in(d["scenes"], 1, 5000)
        k = u.int_in(d["sketched"], 0, 5000)
        r = u.int_in(d["rev_cnt"], 0, 50000)
        a = u.int_in(d["appr_cnt"], 0, 5000)
        if any(v is None for v in (s, k, r, a)) or k > s or a > k:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, s)
        gap = s - a
        res = {"task_id": tid, "status": "valid"}
        res["appr_bps"] = rate
        res["pending_sc"] = gap
        res["art_ready"] = gap == 0
        return res

    CHECK_FNS = {
        "onet-16168-prepare-project-status-reports-collecting": fn_check_sts,
        "onet-16170-develop-update-project-plans-technology": fn_check_upl,
        "onet-16194-review-evaluate-competitive-products-film": fn_check_cev,
        "onet-16199-balance-adjust-gameplay-experiences-critical": fn_check_gpl,
        "onet-16205-prepare-revise-initial-game-sketches": fn_check_skt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Evaluate current or emerging technologies to consider factors such as cost, portability, compatibility": "onet-14671-evaluate-current-emerging-technologies-consider",
  "Develop or approve project plans, schedules, or budgets": "onet-14680-develop-approve-project-plans-schedules",
  "Develop system engineering, software engineering, system integration, or distributed system architectures": "onet-14682-develop-engineering-software-engineering-integrat",
  "Complete models and simulations": "onet-14688-complete-models-simulations-manual-automated",
  "Develop application-specific software": "onet-14692-develop-application-software",
  "Estimate costs for system or component implementation and operation": "onet-16059-estimate-costs-component-implementation-operation",
  "Prepare system activity and performance reports": "onet-16065-prepare-activity-performance-reports",
  "Document user support activity": "onet-16076-document-user-support-activity-problems",
  "Document technical specifications and operating standards for telecommunications equipment": "onet-16077-document-technical-specifications-operating-stand",
  "Document procedures for hardware and software installation and use": "onet-16078-document-hardware-software-installation-use",
  "Maintain library of model documents, templates, or other reusable knowledge assets": "onet-16135-maintain-library-model-documents-templates",
  "Create or review technical design documentation to ensure the accurate development of reporting solutions": "onet-16137-create-review-technical-design-documentation",
  "Document specifications for business intelligence or information technology reports, dashboards, or other outputs": "onet-16142-document-specifications-business-intelligence-tec",
  "Analyze technology trends to identify markets for future product development or": "onet-16147-analyze-technology-trends-identify-markets",
  "Develop implementation plans that include analyses such as cost-benefit or return on investment (ROI)": "onet-16164-develop-implementation-plans-include-analyses",
  "Prepare project status reports by collecting, analyzing, and summarizing information and trends": "onet-16168-prepare-project-status-reports-collecting",
  "Develop or update project plans": "onet-16170-develop-update-project-plans-technology",
  "Review or evaluate competitive products, film, music, television": "onet-16194-review-evaluate-competitive-products-film",
  "Balance and adjust gameplay experiences to ensure the critical and commercial success of the product": "onet-16199-balance-adjust-gameplay-experiences-critical",
  "Prepare and revise initial game sketches using two- and three-dimensional graphical design software": "onet-16205-prepare-revise-initial-game-sketches"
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
