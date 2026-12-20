#!/usr/bin/env python3
"""Deterministic renderer for onet-7388-design-conduct-evaluate-experimental-operational."""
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
  "onet-7388-design-conduct-evaluate-experimental-operational": "onet-7388-design-conduct-evaluate-experimental-operational",
  "onet-8953-report-results-statistical-analyses-form": "onet-8953-report-results-statistical-analyses-form",
  "onet-8954-process-large-amounts-data-statistical": "onet-8954-process-large-amounts-data-statistical",
  "onet-8955-identify-relationships-trends-data-well": "onet-8955-identify-relationships-trends-data-well",
  "onet-8956-analyze-interpret-statistical-data-identify": "onet-8956-analyze-interpret-statistical-data-identify",
  "onet-8957-prepare-data-processing-organizing-checking": "onet-8957-prepare-data-processing-organizing-checking",
  "onet-8958-evaluate-statistical-methods-used-obtain": "onet-8958-evaluate-statistical-methods-used-obtain",
  "onet-8961-design-research-projects-apply-valid": "onet-8961-design-research-projects-apply-valid",
  "onet-8967-examine-theories-probability-inference-discover": "onet-8967-examine-theories-probability-inference-discover",
  "std-bayes-ab-beta-posterior": "std-bayes-ab-beta-posterior",
  "std-bond-yield-accrued-act-act": "std-bond-yield-accrued-act-act",
  "std-calibration-ece-brier-score": "std-calibration-ece-brier-score",
  "std-chi-square-contingency-test": "std-chi-square-contingency-test",
  "std-company-legal-suffix-strip": "std-company-legal-suffix-strip",
  "std-confusion-matrix-metrics": "std-confusion-matrix-metrics",
  "std-crosswalk-code-remapping": "std-crosswalk-code-remapping",
  "std-dbt-exposures-lineage-yaml": "std-dbt-exposures-lineage-yaml",
  "std-dbt-incremental-merge-sql": "std-dbt-incremental-merge-sql",
  "std-dbt-manifest-orphan-audit": "std-dbt-manifest-orphan-audit",
  "std-dbt-metricflow-semantic-yaml": "std-dbt-metricflow-semantic-yaml"
}
REQ_FIELDS = {
  "onet-7388-design-conduct-evaluate-experimental-operational": [
    "trt_n",
    "ctl_n",
    "trt_hit",
    "ctl_hit"
  ],
  "onet-8953-report-results-statistical-analyses-form": [
    "tbl_tot",
    "ci_ok",
    "p_ok",
    "meth_ok"
  ],
  "onet-8954-process-large-amounts-data-statistical": [
    "row_tot",
    "row_ok",
    "nul_cnt",
    "dup_cnt"
  ],
  "onet-8955-identify-relationships-trends-data-well": [
    "y_start",
    "y_end",
    "per_cnt",
    "min_chg"
  ],
  "onet-8956-analyze-interpret-statistical-data-identify": [
    "est_bps",
    "se_bps",
    "z_x10",
    "min_eff"
  ],
  "onet-8957-prepare-data-processing-organizing-checking": [
    "col_tot",
    "typ_ok",
    "rng_ok",
    "key_ok"
  ],
  "onet-8958-evaluate-statistical-methods-used-obtain": [
    "asm_tot",
    "asm_met",
    "bias_flg",
    "n_size"
  ],
  "onet-8961-design-research-projects-apply-valid": [
    "arm_cnt",
    "n_arm",
    "min_arm",
    "rnd_ok"
  ],
  "onet-8967-examine-theories-probability-inference-discover": [
    "pri_bps",
    "lik_num",
    "lik_den",
    "ev_cnt"
  ],
  "std-bayes-ab-beta-posterior": [
    "a0_cnt",
    "b0_cnt",
    "suc_cnt",
    "fail_cnt"
  ],
  "std-bond-yield-accrued-act-act": [
    "par_c",
    "cpn_bps",
    "acc_days",
    "per_days"
  ],
  "std-calibration-ece-brier-score": [
    "bin_cnt",
    "err_sum",
    "brier_bps",
    "ece_cap"
  ],
  "std-chi-square-contingency-test": [
    "obs_a",
    "obs_b",
    "obs_c",
    "obs_d"
  ],
  "std-company-legal-suffix-strip": [
    "nam_tot",
    "strp_ok",
    "amb_cnt",
    "emp_cnt"
  ],
  "std-confusion-matrix-metrics": [
    "tp_cnt",
    "fp_cnt",
    "fn_cnt",
    "tn_cnt"
  ],
  "std-crosswalk-code-remapping": [
    "src_tot",
    "map_ok",
    "amb_cnt",
    "unm_cnt"
  ],
  "std-dbt-exposures-lineage-yaml": [
    "exp_tot",
    "own_ok",
    "dep_ok",
    "url_ok"
  ],
  "std-dbt-incremental-merge-sql": [
    "model_sql",
    "unique_key",
    "ts_col",
    "lookback_days"
  ],
  "std-dbt-manifest-orphan-audit": [
    "nod_tot",
    "ref_cnt",
    "exp_cnt",
    "tst_cnt"
  ],
  "std-dbt-metricflow-semantic-yaml": [
    "model_spec",
    "kpi_spec"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-7388-design-conduct-evaluate-experimental-operational": [
    "ctl_hit",
    "ctl_n",
    "trt_hit",
    "trt_n"
  ],
  "onet-8953-report-results-statistical-analyses-form": [
    "ci_ok",
    "meth_ok",
    "p_ok",
    "tbl_tot"
  ],
  "onet-8954-process-large-amounts-data-statistical": [
    "dup_cnt",
    "nul_cnt",
    "row_ok",
    "row_tot"
  ],
  "onet-8955-identify-relationships-trends-data-well": [
    "min_chg",
    "per_cnt",
    "y_end",
    "y_start"
  ],
  "onet-8956-analyze-interpret-statistical-data-identify": [
    "est_bps",
    "min_eff",
    "se_bps",
    "z_x10"
  ],
  "onet-8957-prepare-data-processing-organizing-checking": [
    "col_tot",
    "key_ok",
    "rng_ok",
    "typ_ok"
  ],
  "onet-8958-evaluate-statistical-methods-used-obtain": [
    "asm_met",
    "asm_tot",
    "bias_flg",
    "n_size"
  ],
  "onet-8961-design-research-projects-apply-valid": [
    "arm_cnt",
    "min_arm",
    "n_arm",
    "rnd_ok"
  ],
  "onet-8967-examine-theories-probability-inference-discover": [
    "ev_cnt",
    "lik_den",
    "lik_num",
    "pri_bps"
  ],
  "std-bayes-ab-beta-posterior": [
    "a0_cnt",
    "b0_cnt",
    "fail_cnt",
    "suc_cnt"
  ],
  "std-bond-yield-accrued-act-act": [
    "acc_days",
    "cpn_bps",
    "par_c",
    "per_days"
  ],
  "std-calibration-ece-brier-score": [
    "bin_cnt",
    "brier_bps",
    "ece_cap",
    "err_sum"
  ],
  "std-chi-square-contingency-test": [
    "obs_a",
    "obs_b",
    "obs_c",
    "obs_d"
  ],
  "std-company-legal-suffix-strip": [
    "amb_cnt",
    "emp_cnt",
    "nam_tot",
    "strp_ok"
  ],
  "std-confusion-matrix-metrics": [
    "fn_cnt",
    "fp_cnt",
    "tn_cnt",
    "tp_cnt"
  ],
  "std-crosswalk-code-remapping": [
    "amb_cnt",
    "map_ok",
    "src_tot",
    "unm_cnt"
  ],
  "std-dbt-exposures-lineage-yaml": [
    "dep_ok",
    "exp_tot",
    "own_ok",
    "url_ok"
  ],
  "std-dbt-incremental-merge-sql": [
    "lookback_days",
    "model_sql",
    "ts_col",
    "unique_key"
  ],
  "std-dbt-manifest-orphan-audit": [
    "exp_cnt",
    "nod_tot",
    "ref_cnt",
    "tst_cnt"
  ],
  "std-dbt-metricflow-semantic-yaml": [
    "kpi_spec",
    "model_spec"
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
        "exp_eval": "onet-7388-design-conduct-evaluate-experimental-operational",
        "stat_rpt": "onet-8953-report-results-statistical-analyses-form",
        "big_stat": "onet-8954-process-large-amounts-data-statistical",
        "trnd_id": "onet-8955-identify-relationships-trends-data-well",
        "stat_int": "onet-8956-analyze-interpret-statistical-data-identify",
    }

    def fn_render_exp_eval(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["trt_n"], 1, 1000000)
        cn = u.int_in(d["ctl_n"], 1, 1000000)
        th = u.int_in(d["trt_hit"], 0, 1000000)
        ch = u.int_in(d["ctl_hit"], 0, 1000000)
        if None in (tn, cn, th, ch) or th > tn or ch > cn:
            return u.inv(tid, "bad_input")
        tr = u.div_he(th * 10000, tn)
        cr = u.div_he(ch * 10000, cn)
        lift = tr - cr
        return {
            "task_id": tid,
            "status": "valid",
            "trt_bps": tr,
            "ctl_bps": cr,
            "lift_bps": lift,
            "pos_lift": lift > 0,
        }

    def fn_render_stat_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tbl_tot"], 1, 500)
        co = u.int_in(d["ci_ok"], 0, 500)
        po = u.int_in(d["p_ok"], 0, 500)
        mo = u.int_in(d["meth_ok"], 0, 500)
        if None in (tt, co, po, mo) or co > tt or po > tt or mo > tt:
            return u.inv(tid, "bad_input")
        gp = (tt - co) + (tt - po) + (tt - mo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "rpt_ready": gp == 0,
        }

    def fn_render_big_stat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["row_tot"], 1, 10**8)
        ro = u.int_in(d["row_ok"], 0, 10**8)
        nl = u.int_in(d["nul_cnt"], 0, 10**8)
        dp = u.int_in(d["dup_cnt"], 0, 10**8)
        if None in (rt, ro, nl, dp) or ro > rt or nl > rt or dp > rt:
            return u.inv(tid, "bad_input")
        drp = rt - ro
        pct = u.div_he(ro * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "dropped_rows": drp,
            "valid_bps": pct,
            "clean_run": drp == 0 and nl == 0 and dp == 0,
        }

    def fn_render_trnd_id(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ys = u.int_in(d["y_start"], -10**6, 10**6)
        ye = u.int_in(d["y_end"], -10**6, 10**6)
        pc = u.int_in(d["per_cnt"], 1, 1000)
        mc = u.int_in(d["min_chg"], 1, 10**6)
        if None in (ys, ye, pc, mc):
            return u.inv(tid, "bad_input")
        chg = ye - ys
        slp = u.div_he(chg, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "net_chg": chg,
            "slope_per": slp,
            "sig_trend": abs(chg) >= mc,
        }

    def fn_render_stat_int(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eb = u.int_in(d["est_bps"], -10000, 10000)
        sb = u.int_in(d["se_bps"], 1, 5000)
        zx = u.int_in(d["z_x10"], 10, 40)
        me = u.int_in(d["min_eff"], 1, 10000)
        if None in (eb, sb, zx, me):
            return u.inv(tid, "bad_input")
        hw = u.div_he(sb * zx, 10)
        lo = eb - hw
        hi = eb + hw
        return {
            "task_id": tid,
            "status": "valid",
            "ci_lo_bps": lo,
            "ci_hi_bps": hi,
            "stat_sig": lo > 0 or hi < 0,
            "prac_sig": abs(eb) >= me,
        }

    RENDER_FNS = {
        "onet-7388-design-conduct-evaluate-experimental-operational": fn_render_exp_eval,
        "onet-8953-report-results-statistical-analyses-form": fn_render_stat_rpt,
        "onet-8954-process-large-amounts-data-statistical": fn_render_big_stat,
        "onet-8955-identify-relationships-trends-data-well": fn_render_trnd_id,
        "onet-8956-analyze-interpret-statistical-data-identify": fn_render_stat_int,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dat_prep": "onet-8957-prepare-data-processing-organizing-checking",
        "meth_ev": "onet-8958-evaluate-statistical-methods-used-obtain",
        "res_des": "onet-8961-design-research-projects-apply-valid",
        "prob_inf": "onet-8967-examine-theories-probability-inference-discover",
        "bay_beta": "std-bayes-ab-beta-posterior",
    }

    def fn_render_dat_prep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["col_tot"], 1, 2000)
        to = u.int_in(d["typ_ok"], 0, 2000)
        ro = u.int_in(d["rng_ok"], 0, 2000)
        ko = u.int_in(d["key_ok"], 0, 2000)
        if None in (ct, to, ro, ko) or to > ct or ro > ct or ko > ct:
            return u.inv(tid, "bad_input")
        gp = (ct - to) + (ct - ro) + (ct - ko)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "prep_pass": gp == 0,
        }

    def fn_render_meth_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["asm_tot"], 1, 50)
        am = u.int_in(d["asm_met"], 0, 50)
        bf = u.int_in(d["bias_flg"], 0, 1)
        ns = u.int_in(d["n_size"], 1, 1000000)
        if None in (at, am, bf, ns) or am > at:
            return u.inv(tid, "bad_input")
        gap = at - am
        return {
            "task_id": tid,
            "status": "valid",
            "asm_gaps": gap,
            "method_valid": gap == 0 and bf == 0 and ns >= 30,
        }

    def fn_render_res_des(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["arm_cnt"], 1, 20)
        na = u.int_in(d["n_arm"], 1, 500000)
        ma = u.int_in(d["min_arm"], 1, 500000)
        ro = u.int_in(d["rnd_ok"], 0, 1)
        if None in (ac, na, ma, ro):
            return u.inv(tid, "bad_input")
        tot = ac * na
        return {
            "task_id": tid,
            "status": "valid",
            "total_n": tot,
            "powered": na >= ma,
            "design_ok": ac >= 2 and na >= ma and ro == 1,
        }

    def fn_render_prob_inf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pb = u.int_in(d["pri_bps"], 1, 9999)
        ln = u.int_in(d["lik_num"], 1, 10000)
        ld = u.int_in(d["lik_den"], 1, 10000)
        ec = u.int_in(d["ev_cnt"], 1, 1000)
        if None in (pb, ln, ld, ec):
            return u.inv(tid, "bad_input")
        num = pb * ln
        den = pb * ln + (10000 - pb) * ld
        post = u.div_he(num * 10000, den)
        return {
            "task_id": tid,
            "status": "valid",
            "post_bps": post,
            "shift_bps": post - pb,
            "favors_h1": post > 5000,
        }

    def fn_render_bay_beta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["a0_cnt"], 1, 10000)
        b0 = u.int_in(d["b0_cnt"], 1, 10000)
        sc = u.int_in(d["suc_cnt"], 0, 1000000)
        fc = u.int_in(d["fail_cnt"], 0, 1000000)
        if None in (a0, b0, sc, fc):
            return u.inv(tid, "bad_input")
        ap = a0 + sc
        bp = b0 + fc
        mn = u.div_he(ap * 10000, ap + bp)
        return {
            "task_id": tid,
            "status": "valid",
            "post_alpha": ap,
            "post_beta": bp,
            "mean_bps": mn,
        }

    RENDER_FNS = {
        "onet-8957-prepare-data-processing-organizing-checking": fn_render_dat_prep,
        "onet-8958-evaluate-statistical-methods-used-obtain": fn_render_meth_ev,
        "onet-8961-design-research-projects-apply-valid": fn_render_res_des,
        "onet-8967-examine-theories-probability-inference-discover": fn_render_prob_inf,
        "std-bayes-ab-beta-posterior": fn_render_bay_beta,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "bnd_accr": "std-bond-yield-accrued-act-act",
        "cal_ece": "std-calibration-ece-brier-score",
        "chi_sq": "std-chi-square-contingency-test",
        "co_suf": "std-company-legal-suffix-strip",
        "conf_mtx": "std-confusion-matrix-metrics",
    }

    def fn_render_bnd_accr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["par_c"], 100, 10**9)
        cb = u.int_in(d["cpn_bps"], 0, 2500)
        ad = u.int_in(d["acc_days"], 0, 366)
        pd = u.int_in(d["per_days"], 1, 366)
        if None in (pc, cb, ad, pd) or ad > pd:
            return u.inv(tid, "bad_input")
        per_c = u.div_he(pc * cb, 20000)
        acc_c = u.div_he(per_c * ad, pd)
        return {
            "task_id": tid,
            "status": "valid",
            "period_cpn_c": per_c,
            "accrued_c": acc_c,
        }

    def fn_render_cal_ece(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bin_cnt"], 1, 100)
        es = u.int_in(d["err_sum"], 0, 1000000)
        bb = u.int_in(d["brier_bps"], 0, 10000)
        ec = u.int_in(d["ece_cap"], 1, 10000)
        if None in (bc, es, bb, ec):
            return u.inv(tid, "bad_input")
        ece = u.div_he(es, bc)
        return {
            "task_id": tid,
            "status": "valid",
            "ece_bps": ece,
            "cal_pass": ece <= ec and bb <= 2500,
        }

    def fn_render_chi_sq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oa = u.int_in(d["obs_a"], 1, 100000)
        ob = u.int_in(d["obs_b"], 1, 100000)
        oc = u.int_in(d["obs_c"], 1, 100000)
        od = u.int_in(d["obs_d"], 1, 100000)
        if None in (oa, ob, oc, od):
            return u.inv(tid, "bad_input")
        tot = oa + ob + oc + od
        det = oa * od - ob * oc
        num = tot * det * det
        den = (oa + ob) * (oc + od) * (oa + oc) * (ob + od)
        chi_x100 = u.div_he(num * 100, den)
        return {
            "task_id": tid,
            "status": "valid",
            "n_tot": tot,
            "chi2_x100": chi_x100,
            "sig_05": chi_x100 >= 384,
        }

    def fn_render_co_suf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nt = u.int_in(d["nam_tot"], 1, 50000)
        so = u.int_in(d["strp_ok"], 0, 50000)
        ac = u.int_in(d["amb_cnt"], 0, 50000)
        ec = u.int_in(d["emp_cnt"], 0, 50000)
        if None in (nt, so, ac, ec) or so > nt or ac > nt or ec > nt:
            return u.inv(tid, "bad_input")
        df = (nt - so) + ac + ec
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "strip_clean": df == 0,
        }

    def fn_render_conf_mtx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tp = u.int_in(d["tp_cnt"], 1, 1000000)
        fp = u.int_in(d["fp_cnt"], 0, 1000000)
        fn = u.int_in(d["fn_cnt"], 0, 1000000)
        tn = u.int_in(d["tn_cnt"], 0, 1000000)
        if None in (tp, fp, fn, tn):
            return u.inv(tid, "bad_input")
        prec = u.div_he(tp * 10000, tp + fp)
        rec = u.div_he(tp * 10000, tp + fn)
        f1 = u.div_he(2 * tp * 10000, 2 * tp + fp + fn)
        return {
            "task_id": tid,
            "status": "valid",
            "prec_bps": prec,
            "rec_bps": rec,
            "f1_bps": f1,
        }

    RENDER_FNS = {
        "std-bond-yield-accrued-act-act": fn_render_bnd_accr,
        "std-calibration-ece-brier-score": fn_render_cal_ece,
        "std-chi-square-contingency-test": fn_render_chi_sq,
        "std-company-legal-suffix-strip": fn_render_co_suf,
        "std-confusion-matrix-metrics": fn_render_conf_mtx,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "xwalk_mp": "std-crosswalk-code-remapping",
        "dbt_exp": "std-dbt-exposures-lineage-yaml",
        "dbt_inc": "std-dbt-incremental-merge-sql",
        "dbt_orph": "std-dbt-manifest-orphan-audit",
        "dbt_mf": "std-dbt-metricflow-semantic-yaml",
    }

    def fn_render_xwalk_mp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["src_tot"], 1, 100000)
        mo = u.int_in(d["map_ok"], 0, 100000)
        ac = u.int_in(d["amb_cnt"], 0, 100000)
        uc = u.int_in(d["unm_cnt"], 0, 100000)
        if None in (st, mo, ac, uc) or mo + ac + uc != st:
            return u.inv(tid, "bad_input")
        cov = u.div_he(mo * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "map_bps": cov,
            "issues_cnt": ac + uc,
            "xwalk_clean": ac == 0 and uc == 0,
        }

    def fn_render_dbt_exp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["exp_tot"], 1, 5000)
        oo = u.int_in(d["own_ok"], 0, 5000)
        do = u.int_in(d["dep_ok"], 0, 5000)
        uo = u.int_in(d["url_ok"], 0, 5000)
        if None in (et, oo, do, uo) or oo > et or do > et or uo > et:
            return u.inv(tid, "bad_input")
        gp = (et - oo) + (et - do) + (et - uo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "exp_valid": gp == 0,
        }

    def fn_render_dbt_inc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        def _ok_ident(x):
            if type(x) is not str or not x.isascii() or not (1 <= len(x) <= 64):
                return None
            if not (x[0].isalpha() or x[0] == "_"):
                return None
            if any(not (c.isalnum() or c == "_") for c in x):
                return None
            return x
        uk = _ok_ident(d["unique_key"])
        tc = _ok_ident(d["ts_col"])
        lb = u.int_in(d["lookback_days"], 1, 90)
        raw = d["model_sql"]
        if None in (uk, tc, lb) or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        if ";" in s or "--" in s or "/*" in s:
            return u.inv(tid, "bad_input")
        up = s.upper()
        if not up.startswith("SELECT "):
            return u.inv(tid, "bad_input")
        f_idx = up.find(" FROM ")
        if f_idx <= 7:
            return u.inv(tid, "bad_input")
        cols_part = s[7:f_idx].strip()
        if not cols_part:
            return u.inv(tid, "bad_input")
        col_names = []
        for c_raw in cols_part.split(","):
            ce = c_raw.strip()
            if not ce:
                return u.inv(tid, "bad_input")
            c_up = ce.upper()
            as_i = c_up.rfind(" AS ")
            if as_i != -1:
                nm = ce[as_i + 4:].strip()
            else:
                nm = ce.split(".")[-1].strip()
            if not nm or any(c.isspace() for c in nm):
                return u.inv(tid, "bad_input")
            col_names.append(nm)
        rest = s[f_idx + 6:].strip()
        rest_up = rest.upper()
        w_idx = rest_up.find(" WHERE ")
        has_where = w_idx != -1
        src_tbl = (rest[:w_idx] if has_where else rest).strip()
        if not src_tbl or any(c.isspace() for c in src_tbl) or (has_where and not rest[w_idx + 7:].strip()):
            return u.inv(tid, "bad_input")
        has_uk = uk in col_names
        has_ts = tc in col_names
        cfg = f"config(materialized='incremental',incremental_strategy='merge',unique_key='{uk}')"
        filt = f"{tc}>=dateadd(day,-{lb},max({tc}))"
        joiner = " AND " if has_where else " WHERE "
        return {
            "task_id": tid,
            "status": "valid",
            "col_count": len(col_names),
            "src_table": src_tbl,
            "has_unique_key": has_uk,
            "has_ts_col": has_ts,
            "merge_safe": has_uk and has_ts,
            "merge_sql": cfg + " | " + s + joiner + filt,
        }

    def fn_render_dbt_orph(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nt = u.int_in(d["nod_tot"], 1, 20000)
        rc = u.int_in(d["ref_cnt"], 0, 20000)
        ec = u.int_in(d["exp_cnt"], 0, 20000)
        tc = u.int_in(d["tst_cnt"], 0, 20000)
        if None in (nt, rc, ec, tc) or rc + ec > nt or tc > nt:
            return u.inv(tid, "bad_input")
        orph = nt - rc - ec
        tpct = u.div_he(tc * 100, nt)
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_cnt": orph,
            "tested_pct": tpct,
            "dag_clean": orph == 0,
        }

    def fn_render_dbt_mf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        def _clean(v):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return None
            s = v.strip()
            if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return None
            return s
        def _ok_id(x):
            return bool(x) and len(x) <= 64 and all(c.isalnum() or c == "_" for c in x) and (x[0].isalpha() or x[0] == "_")
        ms = _clean(d["model_spec"])
        ks = _clean(d["kpi_spec"])
        if ms is None or ks is None:
            return u.inv(tid, "bad_input")
        mk = {}
        for seg in ms.split(";"):
            ent = seg.strip()
            if not ent or "=" not in ent:
                return u.inv(tid, "bad_input")
            k, v = ent.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in mk:
                return u.inv(tid, "bad_input")
            mk[k] = v
        if set(mk.keys()) != {"name", "model", "entities", "dims"}:
            return u.inv(tid, "bad_input")
        if not _ok_id(mk["name"]) or not _ok_id(mk["model"]):
            return u.inv(tid, "bad_input")
        ents = []
        ent_seen = set()
        has_pri = False
        for tok in mk["entities"].split(","):
            p = tok.strip().split("|")
            if len(p) != 2 or not _ok_id(p[0].strip()) or p[1].strip() not in ("primary", "foreign", "unique"):
                return u.inv(tid, "bad_input")
            ec, ek = p[0].strip(), p[1].strip()
            if ec in ent_seen:
                return u.inv(tid, "bad_input")
            ent_seen.add(ec)
            if ek == "primary":
                has_pri = True
            ents.append(f"{ec}:{ek}")
        dims = []
        dim_seen = set()
        has_time = False
        for tok in mk["dims"].split(","):
            p = tok.strip().split("|")
            if len(p) != 2 or not _ok_id(p[0].strip()) or p[1].strip() not in ("time", "categorical"):
                return u.inv(tid, "bad_input")
            dc, dk = p[0].strip(), p[1].strip()
            if dc in dim_seen:
                return u.inv(tid, "bad_input")
            dim_seen.add(dc)
            if dk == "time":
                has_time = True
            dims.append(f"{dc}:{dk}")
        msrs = []
        m_seen = set()
        for seg in ks.split(";"):
            ent = seg.strip()
            if not ent:
                return u.inv(tid, "bad_input")
            cols = ent.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            kv = {}
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                kk, vv = col.split("=", 1)
                kk, vv = kk.strip(), vv.strip()
                if not kk or not vv or kk in kv:
                    return u.inv(tid, "bad_input")
                kv[kk] = vv
            if set(kv.keys()) != {"metric", "agg", "expr"}:
                return u.inv(tid, "bad_input")
            if not _ok_id(kv["metric"]) or kv["metric"] in m_seen or kv["agg"] not in ("sum", "count", "avg") or not _ok_id(kv["expr"]):
                return u.inv(tid, "bad_input")
            m_seen.add(kv["metric"])
            msrs.append(f"{kv['metric']}:{kv['agg']}({kv['expr']})")
        if not (1 <= len(msrs) <= 20):
            return u.inv(tid, "bad_input")
        ents.sort()
        dims.sort()
        msrs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "entity_cnt": len(ents),
            "dim_cnt": len(dims),
            "measure_cnt": len(msrs),
            "mf_valid": has_pri and has_time and len(msrs) >= 1,
            "semantic_yaml": f"semantic_model={mk['name']};model=ref('{mk['model']}');entities={','.join(ents)};dims={','.join(dims)};measures={','.join(msrs)}",
        }

    RENDER_FNS = {
        "std-crosswalk-code-remapping": fn_render_xwalk_mp,
        "std-dbt-exposures-lineage-yaml": fn_render_dbt_exp,
        "std-dbt-incremental-merge-sql": fn_render_dbt_inc,
        "std-dbt-manifest-orphan-audit": fn_render_dbt_orph,
        "std-dbt-metricflow-semantic-yaml": fn_render_dbt_mf,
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
