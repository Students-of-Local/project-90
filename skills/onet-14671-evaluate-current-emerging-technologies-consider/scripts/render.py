#!/usr/bin/env python3
"""Deterministic renderer for onet-14671-evaluate-current-emerging-technologies-consider."""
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

    def fn_render_tev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cp = u.int_in(d["cost_pts"], 0, 100)
        pp = u.int_in(d["port_pts"], 0, 100)
        cm = u.int_in(d["comp_pts"], 0, 100)
        mt = u.int_in(d["min_tot"], 1, 300)
        if None in (cp, pp, cm, mt):
            return u.inv(tid, "bad_input")
        tot = cp + pp + cm
        avg = u.div_he(tot * 100, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "total_pts": tot,
            "avg_x100": avg,
            "adopt": tot >= mt,
        }

    def fn_render_ppl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["miles_tot"], 1, 5000)
        am = u.int_in(d["appr_m"], 0, 5000)
        bk = u.int_in(d["bud_k"], 1, 10**7)
        ck = u.int_in(d["cap_k"], 1, 10**7)
        if None in (mt, am, bk, ck) or am > mt:
            return u.inv(tid, "bad_input")
        abps = u.div_he(am * 10000, mt)
        over = max(0, bk - ck)
        return {
            "task_id": tid,
            "status": "valid",
            "appr_bps": abps,
            "over_bud_k": over,
            "plan_ok": am == mt and over == 0,
        }

    def fn_render_arc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["services"], 1, 5000)
        io = u.int_in(d["integ_ok"], 0, 5000)
        mh = u.int_in(d["max_hops"], 1, 100)
        sh = u.int_in(d["sla_hops"], 1, 100)
        if None in (sv, io, mh, sh) or io > sv:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(io * 10000, sv)
        ex = max(0, mh - sh)
        return {
            "task_id": tid,
            "status": "valid",
            "integ_bps": ibps,
            "hop_excess": ex,
            "arch_pass": io == sv and ex == 0,
        }

    def fn_render_sim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["runs_tot"], 1, 100000)
        co = u.int_in(d["conv_ok"], 0, 100000)
        eb = u.int_in(d["err_bps"], 0, 10000)
        tb = u.int_in(d["tol_bps"], 1, 10000)
        if None in (rt, co, eb, tb) or co > rt:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(co * 10000, rt)
        ov = max(0, eb - tb)
        return {
            "task_id": tid,
            "status": "valid",
            "conv_bps": cbps,
            "err_excess": ov,
            "sim_valid": co == rt and ov == 0,
        }

    def fn_render_adv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stories"], 1, 50000)
        ds = u.int_in(d["done_st"], 0, 50000)
        bo = u.int_in(d["bugs_open"], 0, 50000)
        cb = u.int_in(d["cov_bps"], 0, 10000)
        if None in (st, ds, bo, cb) or ds > st:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(ds * 10000, st)
        rem = st - ds
        return {
            "task_id": tid,
            "status": "valid",
            "done_bps": dbps,
            "open_stories": rem,
            "release_go": rem == 0 and bo == 0 and cb >= 8000,
        }

    RENDER_FNS = {
        "onet-14671-evaluate-current-emerging-technologies-consider": fn_render_tev,
        "onet-14680-develop-approve-project-plans-schedules": fn_render_ppl,
        "onet-14682-develop-engineering-software-engineering-integrat": fn_render_arc,
        "onet-14688-complete-models-simulations-manual-automated": fn_render_sim,
        "onet-14692-develop-application-software": fn_render_adv,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_cst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ik = u.int_in(d["impl_k"], 1, 10**7)
        ok = u.int_in(d["ops_yr_k"], 0, 10**6)
        yr = u.int_in(d["yrs_cnt"], 1, 30)
        bk = u.int_in(d["bud_k"], 1, 10**8)
        if None in (ik, ok, yr, bk):
            return u.inv(tid, "bad_input")
        tco = ik + ok * yr
        ov = max(0, tco - bk)
        return {
            "task_id": tid,
            "status": "valid",
            "tco_k": tco,
            "over_bud_k": ov,
            "within_bud": ov == 0,
        }

    def fn_render_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["metrics"], 1, 5000)
        ms = u.int_in(d["met_sla"], 0, 5000)
        p9 = u.int_in(d["p99_ms"], 1, 600000)
        cm = u.int_in(d["cap_ms"], 1, 600000)
        if None in (mt, ms, p9, cm) or ms > mt:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(ms * 10000, mt)
        ov = max(0, p9 - cm)
        return {
            "task_id": tid,
            "status": "valid",
            "sla_bps": sbps,
            "lat_excess": ov,
            "perf_ok": ms == mt and ov == 0,
        }

    def fn_render_sup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 100000)
        lg = u.int_in(d["logged_c"], 0, 100000)
        kb = u.int_in(d["kb_link"], 0, 100000)
        cb = u.int_in(d["csat_bps"], 0, 10000)
        if None in (cs, lg, kb, cb) or lg > cs or kb > lg:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lg * 10000, cs)
        kbps = u.div_he(kb * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "log_bps": lbps,
            "kb_bps": kbps,
            "support_ok": lg == cs and cb >= 8500,
        }

    def fn_render_tel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["params"], 1, 10000)
        so = u.int_in(d["std_ok"], 0, 10000)
        md = u.int_in(d["margin_db"], 0, 100)
        mn = u.int_in(d["min_db"], 1, 100)
        if None in (pr, so, md, mn) or so > pr:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, pr)
        gap = max(0, mn - md)
        return {
            "task_id": tid,
            "status": "valid",
            "std_bps": sbps,
            "db_gap": gap,
            "spec_pass": so == pr and gap == 0,
        }

    def fn_render_ins(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 10000)
        ts = u.int_in(d["tested_s"], 0, 10000)
        ec = u.int_in(d["env_cnt"], 1, 50)
        er = u.int_in(d["err_cnt"], 0, 10000)
        if None in (st, ts, ec, er) or ts > st:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(ts * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "tested_bps": tbps,
            "untested": st - ts,
            "install_ok": ts == st and er == 0 and ec >= 2,
        }

    RENDER_FNS = {
        "onet-16059-estimate-costs-component-implementation-operation": fn_render_cst,
        "onet-16065-prepare-activity-performance-reports": fn_render_prf,
        "onet-16076-document-user-support-activity-problems": fn_render_sup,
        "onet-16077-document-technical-specifications-operating-stand": fn_render_tel,
        "onet-16078-document-hardware-software-installation-use": fn_render_ins,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_tpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["tmpls"], 1, 50000)
        ft = u.int_in(d["fresh_t"], 0, 50000)
        rt = u.int_in(d["reused_t"], 0, 50000)
        ma = u.int_in(d["max_age_d"], 1, 3650)
        if None in (tm, ft, rt, ma) or ft > tm or rt > tm:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(ft * 10000, tm)
        rbps = u.div_he(rt * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "fresh_bps": fbps,
            "reuse_bps": rbps,
            "lib_healthy": ft == tm and ma <= 365,
        }

    def fn_render_tdd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sections"], 1, 1000)
        sg = u.int_in(d["signed_s"], 0, 1000)
        df = u.int_in(d["defects"], 0, 5000)
        md = u.int_in(d["max_def"], 0, 5000)
        if None in (sc, sg, df, md) or sg > sc:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sg * 10000, sc)
        ov = max(0, df - md)
        return {
            "task_id": tid,
            "status": "valid",
            "signed_bps": sbps,
            "def_excess": ov,
            "tdd_approved": sg == sc and ov == 0,
        }

    def fn_render_bis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kp = u.int_in(d["kpis"], 1, 5000)
        do = u.int_in(d["def_ok"], 0, 5000)
        sm = u.int_in(d["src_map"], 0, 5000)
        fh = u.int_in(d["fresh_h"], 1, 720)
        if None in (kp, do, sm, fh) or do > kp or sm > kp:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(do * 10000, kp)
        mbps = u.div_he(sm * 10000, kp)
        return {
            "task_id": tid,
            "status": "valid",
            "def_bps": dbps,
            "src_bps": mbps,
            "bi_ready": do == kp and sm == kp and fh <= 24,
        }

    def fn_render_mkt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sg = u.int_in(d["segs"], 1, 500)
        gb = u.int_in(d["grow_bps"], 0, 50000)
        tm = u.int_in(d["tam_m"], 1, 10**7)
        mt = u.int_in(d["min_tam"], 1, 10**7)
        if None in (sg, gb, tm, mt):
            return u.inv(tid, "bad_input")
        proj = tm + u.div_he(tm * gb, 10000)
        per = u.div_he(tm * 100, sg)
        return {
            "task_id": tid,
            "status": "valid",
            "proj_tam_m": proj,
            "seg_tam_x100": per,
            "attractive": proj >= mt and gb >= 1000,
        }

    def fn_render_roi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gk = u.int_in(d["gain_k"], 0, 10**8)
        ck = u.int_in(d["cost_k"], 1, 10**8)
        pm = u.int_in(d["pay_mo"], 1, 360)
        mm = u.int_in(d["max_mo"], 1, 360)
        if None in (gk, ck, pm, mm):
            return u.inv(tid, "bad_input")
        net = gk - ck
        rbps = u.div_he(net * 10000, ck)
        return {
            "task_id": tid,
            "status": "valid",
            "net_gain_k": net,
            "roi_bps": rbps,
            "approve_roi": net > 0 and pm <= mm,
        }

    RENDER_FNS = {
        "onet-16135-maintain-library-model-documents-templates": fn_render_tpl,
        "onet-16137-create-review-technical-design-documentation": fn_render_tdd,
        "onet-16142-document-specifications-business-intelligence-tec": fn_render_bis,
        "onet-16147-analyze-technology-trends-identify-markets": fn_render_mkt,
        "onet-16164-develop-implementation-plans-include-analyses": fn_render_roi,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_sts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["streams"], 1, 500)
        gr = u.int_in(d["green_s"], 0, 500)
        rh = u.int_in(d["risks_hi"], 0, 500)
        sl = u.int_in(d["slip_d"], 0, 365)
        if None in (st, gr, rh, sl) or gr > st:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(gr * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "green_bps": gbps,
            "at_risk_s": st - gr,
            "on_track": gr == st and rh == 0 and sl == 0,
        }

    def fn_render_upl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["tasks"], 1, 50000)
        up = u.int_in(d["updated"], 0, 50000)
        bl = u.int_in(d["baselined"], 0, 50000)
        vd = u.int_in(d["var_days"], 0, 365)
        if None in (tk, up, bl, vd) or up > tk or bl > tk:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(up * 10000, tk)
        bbps = u.div_he(bl * 10000, tk)
        return {
            "task_id": tid,
            "status": "valid",
            "upd_bps": ubps,
            "base_bps": bbps,
            "plan_fresh": up == tk and bl == tk and vd <= 5,
        }

    def fn_render_cev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rv = u.int_in(d["rivals"], 1, 500)
        bo = u.int_in(d["bench_ok"], 0, 500)
        fw = u.int_in(d["feat_win"], 0, 5000)
        ft = u.int_in(d["feat_tot"], 1, 5000)
        if None in (rv, bo, fw, ft) or bo > rv or fw > ft:
            return u.inv(tid, "bad_input")
        bbps = u.div_he(bo * 10000, rv)
        wbps = u.div_he(fw * 10000, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "bench_bps": bbps,
            "win_bps": wbps,
            "leading": bo == rv and wbps >= 6000,
        }

    def fn_render_gpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["matches"], 1, 10**7)
        wb = u.int_in(d["win_bps"], 0, 10000)
        mn = u.int_in(d["min_bps"], 0, 10000)
        mx = u.int_in(d["max_bps"], 0, 10000)
        if None in (mt, wb, mn, mx) or mn > mx:
            return u.inv(tid, "bad_input")
        wins = u.div_he(mt * wb, 10000)
        dev = abs(wb - 5000)
        return {
            "task_id": tid,
            "status": "valid",
            "est_wins": wins,
            "skew_bps": dev,
            "balanced": mn <= wb <= mx and mt >= 100,
        }

    def fn_render_skt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["scenes"], 1, 5000)
        sk = u.int_in(d["sketched"], 0, 5000)
        rc = u.int_in(d["rev_cnt"], 0, 50000)
        ac = u.int_in(d["appr_cnt"], 0, 5000)
        if None in (sc, sk, rc, ac) or sk > sc or ac > sk:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ac * 10000, sc)
        rem = sc - ac
        return {
            "task_id": tid,
            "status": "valid",
            "appr_bps": abps,
            "pending_sc": rem,
            "art_ready": rem == 0,
        }

    RENDER_FNS = {
        "onet-16168-prepare-project-status-reports-collecting": fn_render_sts,
        "onet-16170-develop-update-project-plans-technology": fn_render_upl,
        "onet-16194-review-evaluate-competitive-products-film": fn_render_cev,
        "onet-16199-balance-adjust-gameplay-experiences-critical": fn_render_gpl,
        "onet-16205-prepare-revise-initial-game-sketches": fn_render_skt,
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
