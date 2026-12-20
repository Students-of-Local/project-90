#!/usr/bin/env python3
"""Clean-room independent verifier for onet-7388-design-conduct-evaluate-experimental-operational."""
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

    def fn_check_exp_eval(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n1 = u.int_in(d["trt_n"], 1, 1000000)
        n2 = u.int_in(d["ctl_n"], 1, 1000000)
        h1 = u.int_in(d["trt_hit"], 0, 1000000)
        h2 = u.int_in(d["ctl_hit"], 0, 1000000)
        if any(x is None for x in (n1, n2, h1, h2)) or h1 > n1 or h2 > n2:
            return u.inv(tid, "bad_input")

        def rhe(num, den):
            k, rem = divmod(num, den)
            if 2 * rem > den or (2 * rem == den and (k & 1)):
                k += 1
            return k

        r1 = rhe(h1 * 10000, n1)
        r2 = rhe(h2 * 10000, n2)
        dl = r1 - r2
        return {
            "task_id": tid,
            "status": "valid",
            "trt_bps": r1,
            "ctl_bps": r2,
            "lift_bps": dl,
            "pos_lift": dl >= 1,
        }

    def fn_check_stat_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tbl_tot"], 1, 500)
        c = u.int_in(d["ci_ok"], 0, 500)
        p = u.int_in(d["p_ok"], 0, 500)
        m = u.int_in(d["meth_ok"], 0, 500)
        if any(x is None for x in (t, c, p, m)) or c > t or p > t or m > t:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (c + p + m)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "rpt_ready": not (tot >= 1),
        }

    def fn_check_big_stat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["row_tot"], 1, 10**8)
        o = u.int_in(d["row_ok"], 0, 10**8)
        n = u.int_in(d["nul_cnt"], 0, 10**8)
        p = u.int_in(d["dup_cnt"], 0, 10**8)
        if any(x is None for x in (r, o, n, p)) or o > r or n > r or p > r:
            return u.inv(tid, "bad_input")

        def rhe(num, den):
            k, rem = divmod(num, den)
            if 2 * rem > den or (2 * rem == den and (k & 1)):
                k += 1
            return k

        lost = r - o
        bps = rhe(o * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "dropped_rows": lost,
            "valid_bps": bps,
            "clean_run": not (lost >= 1) and not (n >= 1) and not (p >= 1),
        }

    def fn_check_trnd_id(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["y_start"], -10**6, 10**6)
        b = u.int_in(d["y_end"], -10**6, 10**6)
        p = u.int_in(d["per_cnt"], 1, 1000)
        m = u.int_in(d["min_chg"], 1, 10**6)
        if any(x is None for x in (a, b, p, m)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        diff = b - a
        step = rhe(diff, p)
        mag = diff if diff >= 0 else -diff
        return {
            "task_id": tid,
            "status": "valid",
            "net_chg": diff,
            "slope_per": step,
            "sig_trend": not (mag < m),
        }

    def fn_check_stat_int(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["est_bps"], -10000, 10000)
        s = u.int_in(d["se_bps"], 1, 5000)
        z = u.int_in(d["z_x10"], 10, 40)
        m = u.int_in(d["min_eff"], 1, 10000)
        if any(x is None for x in (e, s, z, m)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        rad = rhe(s * z, 10)
        low = e - rad
        high = e + rad
        mag = e if e >= 0 else -e
        return {
            "task_id": tid,
            "status": "valid",
            "ci_lo_bps": low,
            "ci_hi_bps": high,
            "stat_sig": (low >= 1) or (high <= -1),
            "prac_sig": not (mag < m),
        }

    CHECK_FNS = {
        "onet-7388-design-conduct-evaluate-experimental-operational": fn_check_exp_eval,
        "onet-8953-report-results-statistical-analyses-form": fn_check_stat_rpt,
        "onet-8954-process-large-amounts-data-statistical": fn_check_big_stat,
        "onet-8955-identify-relationships-trends-data-well": fn_check_trnd_id,
        "onet-8956-analyze-interpret-statistical-data-identify": fn_check_stat_int,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dat_prep": "onet-8957-prepare-data-processing-organizing-checking",
        "meth_ev": "onet-8958-evaluate-statistical-methods-used-obtain",
        "res_des": "onet-8961-design-research-projects-apply-valid",
        "prob_inf": "onet-8967-examine-theories-probability-inference-discover",
        "bay_beta": "std-bayes-ab-beta-posterior",
    }

    def fn_check_dat_prep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["col_tot"], 1, 2000)
        t = u.int_in(d["typ_ok"], 0, 2000)
        r = u.int_in(d["rng_ok"], 0, 2000)
        k = u.int_in(d["key_ok"], 0, 2000)
        if any(x is None for x in (c, t, r, k)) or t > c or r > c or k > c:
            return u.inv(tid, "bad_input")
        tot = 3 * c - (t + r + k)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "prep_pass": not (tot >= 1),
        }

    def fn_check_meth_ev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["asm_tot"], 1, 50)
        m = u.int_in(d["asm_met"], 0, 50)
        b = u.int_in(d["bias_flg"], 0, 1)
        n = u.int_in(d["n_size"], 1, 1000000)
        if any(x is None for x in (t, m, b, n)) or m > t:
            return u.inv(tid, "bad_input")
        open_a = t - m
        return {
            "task_id": tid,
            "status": "valid",
            "asm_gaps": open_a,
            "method_valid": not (open_a >= 1) and not (b >= 1) and not (n < 30),
        }

    def fn_check_res_des(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["arm_cnt"], 1, 20)
        n = u.int_in(d["n_arm"], 1, 500000)
        m = u.int_in(d["min_arm"], 1, 500000)
        r = u.int_in(d["rnd_ok"], 0, 1)
        if any(x is None for x in (a, n, m, r)):
            return u.inv(tid, "bad_input")
        all_n = a * n
        pwr = not (n < m)
        return {
            "task_id": tid,
            "status": "valid",
            "total_n": all_n,
            "powered": pwr,
            "design_ok": (a > 1) and pwr and (r > 0),
        }

    def fn_check_prob_inf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pri_bps"], 1, 9999)
        n = u.int_in(d["lik_num"], 1, 10000)
        k = u.int_in(d["lik_den"], 1, 10000)
        e = u.int_in(d["ev_cnt"], 1, 1000)
        if any(x is None for x in (p, n, k, e)):
            return u.inv(tid, "bad_input")

        def rhe(a, b):
            q, rem = divmod(a, b)
            if 2 * rem > b or (2 * rem == b and (q & 1)):
                q += 1
            return q

        top = p * n
        bot = top + (10000 - p) * k
        pbps = rhe(top * 10000, bot)
        return {
            "task_id": tid,
            "status": "valid",
            "post_bps": pbps,
            "shift_bps": pbps - p,
            "favors_h1": pbps >= 5001,
        }

    def fn_check_bay_beta(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["a0_cnt"], 1, 10000)
        b = u.int_in(d["b0_cnt"], 1, 10000)
        s = u.int_in(d["suc_cnt"], 0, 1000000)
        f = u.int_in(d["fail_cnt"], 0, 1000000)
        if any(x is None for x in (a, b, s, f)):
            return u.inv(tid, "bad_input")

        def rhe(num, den):
            k, rem = divmod(num, den)
            if 2 * rem > den or (2 * rem == den and (k & 1)):
                k += 1
            return k

        pa = a + s
        pb = b + f
        avg = rhe(pa * 10000, pa + pb)
        return {
            "task_id": tid,
            "status": "valid",
            "post_alpha": pa,
            "post_beta": pb,
            "mean_bps": avg,
        }

    CHECK_FNS = {
        "onet-8957-prepare-data-processing-organizing-checking": fn_check_dat_prep,
        "onet-8958-evaluate-statistical-methods-used-obtain": fn_check_meth_ev,
        "onet-8961-design-research-projects-apply-valid": fn_check_res_des,
        "onet-8967-examine-theories-probability-inference-discover": fn_check_prob_inf,
        "std-bayes-ab-beta-posterior": fn_check_bay_beta,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "bnd_accr": "std-bond-yield-accrued-act-act",
        "cal_ece": "std-calibration-ece-brier-score",
        "chi_sq": "std-chi-square-contingency-test",
        "co_suf": "std-company-legal-suffix-strip",
        "conf_mtx": "std-confusion-matrix-metrics",
    }

    def fn_check_bnd_accr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["par_c"], 100, 10**9)
        c = u.int_in(d["cpn_bps"], 0, 2500)
        a = u.int_in(d["acc_days"], 0, 366)
        m = u.int_in(d["per_days"], 1, 366)
        if any(x is None for x in (p, c, a, m)) or a > m:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        semi = rhe(p * c, 20000)
        acc = rhe(semi * a, m)
        return {
            "task_id": tid,
            "status": "valid",
            "period_cpn_c": semi,
            "accrued_c": acc,
        }

    def fn_check_cal_ece(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bin_cnt"], 1, 100)
        e = u.int_in(d["err_sum"], 0, 1000000)
        br = u.int_in(d["brier_bps"], 0, 10000)
        c = u.int_in(d["ece_cap"], 1, 10000)
        if any(x is None for x in (b, e, br, c)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        mean_e = rhe(e, b)
        return {
            "task_id": tid,
            "status": "valid",
            "ece_bps": mean_e,
            "cal_pass": not (mean_e > c) and not (br > 2500),
        }

    def fn_check_chi_sq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["obs_a"], 1, 100000)
        b = u.int_in(d["obs_b"], 1, 100000)
        c = u.int_in(d["obs_c"], 1, 100000)
        e = u.int_in(d["obs_d"], 1, 100000)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        r1 = a + b
        r2 = c + e
        c1 = a + c
        c2 = b + e
        n = r1 + r2
        cross = a * e - b * c
        stat = rhe(n * cross * cross * 100, r1 * r2 * c1 * c2)
        return {
            "task_id": tid,
            "status": "valid",
            "n_tot": n,
            "chi2_x100": stat,
            "sig_05": not (stat < 384),
        }

    def fn_check_co_suf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nam_tot"], 1, 50000)
        s = u.int_in(d["strp_ok"], 0, 50000)
        a = u.int_in(d["amb_cnt"], 0, 50000)
        e = u.int_in(d["emp_cnt"], 0, 50000)
        if any(x is None for x in (n, s, a, e)) or s > n or a > n or e > n:
            return u.inv(tid, "bad_input")
        tot = n - s + a + e
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": tot,
            "strip_clean": not (tot >= 1),
        }

    def fn_check_conf_mtx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["tp_cnt"], 1, 1000000)
        b = u.int_in(d["fp_cnt"], 0, 1000000)
        c = u.int_in(d["fn_cnt"], 0, 1000000)
        e = u.int_in(d["tn_cnt"], 0, 1000000)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        p_bps = rhe(a * 10000, a + b)
        r_bps = rhe(a * 10000, a + c)
        f_bps = rhe(20000 * a, 2 * a + b + c)
        return {
            "task_id": tid,
            "status": "valid",
            "prec_bps": p_bps,
            "rec_bps": r_bps,
            "f1_bps": f_bps,
        }

    CHECK_FNS = {
        "std-bond-yield-accrued-act-act": fn_check_bnd_accr,
        "std-calibration-ece-brier-score": fn_check_cal_ece,
        "std-chi-square-contingency-test": fn_check_chi_sq,
        "std-company-legal-suffix-strip": fn_check_co_suf,
        "std-confusion-matrix-metrics": fn_check_conf_mtx,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "xwalk_mp": "std-crosswalk-code-remapping",
        "dbt_exp": "std-dbt-exposures-lineage-yaml",
        "dbt_inc": "std-dbt-incremental-merge-sql",
        "dbt_orph": "std-dbt-manifest-orphan-audit",
        "dbt_mf": "std-dbt-metricflow-semantic-yaml",
    }

    def fn_check_xwalk_mp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["src_tot"], 1, 100000)
        m = u.int_in(d["map_ok"], 0, 100000)
        a = u.int_in(d["amb_cnt"], 0, 100000)
        un = u.int_in(d["unm_cnt"], 0, 100000)
        if any(x is None for x in (s, m, a, un)) or (m + a + un) != s:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        bps = rhe(m * 10000, s)
        bad = s - m
        return {
            "task_id": tid,
            "status": "valid",
            "map_bps": bps,
            "issues_cnt": bad,
            "xwalk_clean": not (bad >= 1),
        }

    def fn_check_dbt_exp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exp_tot"], 1, 5000)
        o = u.int_in(d["own_ok"], 0, 5000)
        p = u.int_in(d["dep_ok"], 0, 5000)
        r = u.int_in(d["url_ok"], 0, 5000)
        if any(x is None for x in (e, o, p, r)) or o > e or p > e or r > e:
            return u.inv(tid, "bad_input")
        tot = 3 * e - (o + p + r)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "exp_valid": not (tot >= 1),
        }

    def fn_check_dbt_inc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        def _is_id(s):
            if type(s) is not str or not s.isascii() or len(s) < 1 or len(s) > 64:
                return False
            if not (s[0].isalpha() or s[0] == "_"):
                return False
            return all(ch.isalnum() or ch == "_" for ch in s)
        ukey = d["unique_key"]
        tcol = d["ts_col"]
        days = u.int_in(d["lookback_days"], 1, 90)
        sql = d["model_sql"]
        if not _is_id(ukey) or not _is_id(tcol) or days is None:
            return u.inv(tid, "bad_input")
        if type(sql) is not str or not sql.isascii() or "\n" in sql or "\r" in sql:
            return u.inv(tid, "bad_input")
        st = sql.strip()
        if len(st) < 1 or len(st) > 2000:
            return u.inv(tid, "bad_input")
        for ch in st:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        if ";" in st or "--" in st or "/*" in st:
            return u.inv(tid, "bad_input")
        upper_s = st.upper()
        if not upper_s.startswith("SELECT "):
            return u.inv(tid, "bad_input")
        pos_from = upper_s.find(" FROM ")
        if pos_from <= 7:
            return u.inv(tid, "bad_input")
        sel_txt = st[7:pos_from].strip()
        if not sel_txt:
            return u.inv(tid, "bad_input")
        cols = []
        for item in sel_txt.split(","):
            tok = item.strip()
            if not tok:
                return u.inv(tid, "bad_input")
            p_as = tok.upper().rfind(" AS ")
            cname = tok[p_as + 4:].strip() if p_as >= 0 else tok.split(".")[-1].strip()
            if not cname or any(c.isspace() for c in cname):
                return u.inv(tid, "bad_input")
            cols.append(cname)
        tail = st[pos_from + 6:].strip()
        p_wh = tail.upper().find(" WHERE ")
        if p_wh >= 0:
            tbl = tail[:p_wh].strip()
            pred = tail[p_wh + 7:].strip()
            if not pred:
                return u.inv(tid, "bad_input")
        else:
            tbl = tail
        if not tbl or any(c.isspace() for c in tbl):
            return u.inv(tid, "bad_input")
        ok_uk = ukey in cols
        ok_ts = tcol in cols
        hdr = f"config(materialized='incremental',incremental_strategy='merge',unique_key='{ukey}')"
        cond = f"{tcol}>=dateadd(day,-{days},max({tcol}))"
        merged = f"{hdr} | {st}{' AND ' if p_wh >= 0 else ' WHERE '}{cond}"
        return {
            "task_id": tid,
            "status": "valid",
            "col_count": len(cols),
            "src_table": tbl,
            "has_unique_key": ok_uk,
            "has_ts_col": ok_ts,
            "merge_safe": ok_uk and ok_ts,
            "merge_sql": merged,
        }

    def fn_check_dbt_orph(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nod_tot"], 1, 20000)
        r = u.int_in(d["ref_cnt"], 0, 20000)
        e = u.int_in(d["exp_cnt"], 0, 20000)
        t = u.int_in(d["tst_cnt"], 0, 20000)
        if any(x is None for x in (n, r, e, t)) or r + e > n or t > n:
            return u.inv(tid, "bad_input")

        def rhe(num, den):
            k, rem = divmod(num, den)
            if 2 * rem > den or (2 * rem == den and (k & 1)):
                k += 1
            return k

        dead = n - (r + e)
        pct = rhe(t * 100, n)
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_cnt": dead,
            "tested_pct": pct,
            "dag_clean": not (dead >= 1),
        }

    def fn_check_dbt_mf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        def _chk_line(val):
            if type(val) is not str or not val.isascii() or "\n" in val or "\r" in val:
                return None
            t = val.strip()
            if len(t) < 1 or len(t) > 2000:
                return None
            for ch in t:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return t
        def _valid_nm(s):
            return len(s) >= 1 and len(s) <= 64 and (s[0].isalpha() or s[0] == "_") and all(c.isalnum() or c == "_" for c in s)
        m_txt = _chk_line(d["model_spec"])
        k_txt = _chk_line(d["kpi_spec"])
        if m_txt is None or k_txt is None:
            return u.inv(tid, "bad_input")
        spec_d = {}
        for chunk in m_txt.split(";"):
            it = chunk.strip()
            idx = it.find("=")
            if idx <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = it[:idx].strip(), it[idx + 1:].strip()
            if not kk or not vv or kk in spec_d:
                return u.inv(tid, "bad_input")
            spec_d[kk] = vv
        if set(spec_d) != {"name", "model", "entities", "dims"}:
            return u.inv(tid, "bad_input")
        sname, smod = spec_d["name"], spec_d["model"]
        if not (_valid_nm(sname) and _valid_nm(smod)):
            return u.inv(tid, "bad_input")
        e_list, e_names = [], set()
        pri_flag = False
        for e_tok in spec_d["entities"].split(","):
            bits = e_tok.strip().split("|")
            if len(bits) != 2:
                return u.inv(tid, "bad_input")
            cn, kind = bits[0].strip(), bits[1].strip()
            if not _valid_nm(cn) or cn in e_names or kind not in ("primary", "foreign", "unique"):
                return u.inv(tid, "bad_input")
            e_names.add(cn)
            if kind == "primary":
                pri_flag = True
            e_list.append(f"{cn}:{kind}")
        d_list, d_names = [], set()
        time_flag = False
        for d_tok in spec_d["dims"].split(","):
            bits = d_tok.strip().split("|")
            if len(bits) != 2:
                return u.inv(tid, "bad_input")
            dn, kind = bits[0].strip(), bits[1].strip()
            if not _valid_nm(dn) or dn in d_names or kind not in ("time", "categorical"):
                return u.inv(tid, "bad_input")
            d_names.add(dn)
            if kind == "time":
                time_flag = True
            d_list.append(f"{dn}:{kind}")
        k_list, k_names = [], set()
        for seg in k_txt.split(";"):
            row = seg.strip()
            if not row:
                return u.inv(tid, "bad_input")
            parts = row.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            kd = {}
            for p in parts:
                pos = p.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                a, b = p[:pos].strip(), p[pos + 1:].strip()
                if not a or not b or a in kd:
                    return u.inv(tid, "bad_input")
                kd[a] = b
            if set(kd) != {"metric", "agg", "expr"}:
                return u.inv(tid, "bad_input")
            mn, ag, ex = kd["metric"], kd["agg"], kd["expr"]
            if not _valid_nm(mn) or mn in k_names or ag not in ("sum", "count", "avg") or not _valid_nm(ex):
                return u.inv(tid, "bad_input")
            k_names.add(mn)
            k_list.append(f"{mn}:{ag}({ex})")
        if len(k_list) < 1 or len(k_list) > 20:
            return u.inv(tid, "bad_input")
        e_s = ",".join(sorted(e_list))
        d_s = ",".join(sorted(d_list))
        m_s = ",".join(sorted(k_list))
        return {
            "task_id": tid,
            "status": "valid",
            "entity_cnt": len(e_list),
            "dim_cnt": len(d_list),
            "measure_cnt": len(k_list),
            "mf_valid": pri_flag and time_flag and (len(k_list) > 0),
            "semantic_yaml": f"semantic_model={sname};model=ref('{smod}');entities={e_s};dims={d_s};measures={m_s}",
        }

    CHECK_FNS = {
        "std-crosswalk-code-remapping": fn_check_xwalk_mp,
        "std-dbt-exposures-lineage-yaml": fn_check_dbt_exp,
        "std-dbt-incremental-merge-sql": fn_check_dbt_inc,
        "std-dbt-manifest-orphan-audit": fn_check_dbt_orph,
        "std-dbt-metricflow-semantic-yaml": fn_check_dbt_mf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Design, conduct, and evaluate experimental operational models in cases where models cannot be developed": "onet-7388-design-conduct-evaluate-experimental-operational",
  "Report results of statistical analyses, including information in the form of graphs, charts, and tables": "onet-8953-report-results-statistical-analyses-form",
  "Process large amounts of data for statistical modeling and graphic analysis, using computers": "onet-8954-process-large-amounts-data-statistical",
  "Identify relationships and trends in data, as well as any factors that could affect the results of research": "onet-8955-identify-relationships-trends-data-well",
  "Analyze and interpret statistical data to identify significant differences": "onet-8956-analyze-interpret-statistical-data-identify",
  "Prepare data for processing by organizing information, checking for inaccuracies": "onet-8957-prepare-data-processing-organizing-checking",
  "Evaluate the statistical methods and procedures used to obtain data to ensure validity, applicability, efficiency": "onet-8958-evaluate-statistical-methods-used-obtain",
  "Design research projects that apply valid scientific techniques": "onet-8961-design-research-projects-apply-valid",
  "Examine theories, such as those of probability and inference": "onet-8967-examine-theories-probability-inference-discover",
  "A/B counts + Beta prior to exact analytical Beta posterior & P(B>A)": "std-bayes-ab-beta-posterior",
  "Fixed-coupon bond specs to ACT/ACT accrued interest, dirty price & YTM": "std-bond-yield-accrued-act-act",
  "Predicted probabilities (p_hat, y) to Brier score, log-loss & 10-bin ECE": "std-calibration-ece-brier-score",
  "R x C contingency table to expected counts, chi-square & Cramér's V": "std-chi-square-contingency-test",
  "Company names stripped of legal entity suffixes (Inc/LLC/GmbH/SA)": "std-company-legal-suffix-strip",
  "Predicted vs actual labels to precision, recall, F1, MCC & macro-avg": "std-confusion-matrix-metrics",
  "Legacy-to-new code crosswalk (1:1 / 1:N / N:1) preserving metric sums": "std-crosswalk-code-remapping",
  "Dashboards & ML consumers + dbt models to valid dbt exposures.yml": "std-dbt-exposures-lineage-yaml",
  "Full-refresh dbt SQL model converted to incremental merge with lookback": "std-dbt-incremental-merge-sql",
  "dbt manifest.json graph audited for untested PKs & orphan models": "std-dbt-manifest-orphan-audit",
  "Fact/dim schemas + KPI definitions to MetricFlow semantic_models YAML": "std-dbt-metricflow-semantic-yaml"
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
