#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21754-document-penetration-test-findings."""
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
  "onet-21754-document-penetration-test-findings": "onet-21754-document-penetration-test-findings",
  "onet-21765-write-audit-reports-communicate-technical": "onet-21765-write-audit-reports-communicate-technical",
  "onet-21806-assess-blockchain-threats-untested-code": "onet-21806-assess-blockchain-threats-untested-code",
  "onet-3465-test-maintain-monitor-computer-programs": "onet-3465-test-maintain-monitor-computer-programs",
  "onet-3477-develop-document-revise-design-test": "onet-3477-develop-document-revise-design-test",
  "playwright-selector-lint": "playwright-selector-lint",
  "release-gonogo-checklist": "release-gonogo-checklist",
  "sw-qa-a11y-route-coverage-map": "sw-qa-a11y-route-coverage-map",
  "sw-qa-alert-rule-unit-tests": "sw-qa-alert-rule-unit-tests",
  "sw-qa-api-rate-limit-burst-suite": "sw-qa-api-rate-limit-burst-suite",
  "sw-qa-assertion-free-test-scan": "sw-qa-assertion-free-test-scan",
  "sw-qa-chaos-blast-radius-lint": "sw-qa-chaos-blast-radius-lint",
  "sw-qa-ci-cache-key-audit": "sw-qa-ci-cache-key-audit",
  "sw-qa-ci-failure-root-classifier": "sw-qa-ci-failure-root-classifier",
  "sw-qa-ci-flaky-rerun-waste-audit": "sw-qa-ci-flaky-rerun-waste-audit",
  "sw-qa-ci-matrix-minimal-cover": "sw-qa-ci-matrix-minimal-cover",
  "sw-qa-ci-oidc-permission-audit": "sw-qa-ci-oidc-permission-audit",
  "sw-qa-cli-contract-tests": "sw-qa-cli-contract-tests",
  "sw-qa-codec-roundtrip-suite": "sw-qa-codec-roundtrip-suite",
  "sw-qa-contract-pact-coverage": "sw-qa-contract-pact-coverage"
}
REQ_FIELDS = {
  "onet-21754-document-penetration-test-findings": [
    "finds_n",
    "crit_n",
    "fixed_n",
    "retest_n"
  ],
  "onet-21765-write-audit-reports-communicate-technical": [
    "ctrls",
    "pass_c",
    "open_f",
    "days_due"
  ],
  "onet-21806-assess-blockchain-threats-untested-code": [
    "funcs_n",
    "tested_f",
    "high_v",
    "gas_lim"
  ],
  "onet-3465-test-maintain-monitor-computer-programs": [
    "jobs_n",
    "ok_jobs",
    "alerts",
    "up_bps"
  ],
  "onet-3477-develop-document-revise-design-test": [
    "specs_n",
    "ver_sp",
    "revs_n",
    "gaps_n"
  ],
  "playwright-selector-lint": [
    "sels_n",
    "role_n",
    "brittle",
    "xpath_n"
  ],
  "release-gonogo-checklist": [
    "gates_n",
    "pass_g",
    "p0_open",
    "sign_n"
  ],
  "sw-qa-a11y-route-coverage-map": [
    "routes_n",
    "cov_rt",
    "ser_v",
    "min_bps"
  ],
  "sw-qa-alert-rule-unit-tests": [
    "alert_yaml"
  ],
  "sw-qa-api-rate-limit-burst-suite": [
    "burst_n",
    "allow_n",
    "lim_429",
    "cap_n"
  ],
  "sw-qa-assertion-free-test-scan": [
    "test_src"
  ],
  "sw-qa-chaos-blast-radius-lint": [
    "chaos_yaml",
    "max_blast_bps"
  ],
  "sw-qa-ci-cache-key-audit": [
    "keys_n",
    "pinned",
    "hits_n",
    "runs_n"
  ],
  "sw-qa-ci-failure-root-classifier": [
    "fails_n",
    "cls_n",
    "inf_n",
    "code_n"
  ],
  "sw-qa-ci-flaky-rerun-waste-audit": [
    "reruns",
    "min_ea",
    "tot_min",
    "max_bps"
  ],
  "sw-qa-ci-matrix-minimal-cover": [
    "pairs_n",
    "cov_p",
    "jobs_n",
    "max_jobs"
  ],
  "sw-qa-ci-oidc-permission-audit": [
    "wf_yaml"
  ],
  "sw-qa-cli-contract-tests": [
    "cmds_n",
    "pass_c",
    "exit_err",
    "json_ok"
  ],
  "sw-qa-codec-roundtrip-suite": [
    "vecs_n",
    "exact_n",
    "lossy_n",
    "err_n"
  ],
  "sw-qa-contract-pact-coverage": [
    "openapi_routes",
    "pact_checks",
    "min_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21754-document-penetration-test-findings": [
    "crit_n",
    "finds_n",
    "fixed_n",
    "retest_n"
  ],
  "onet-21765-write-audit-reports-communicate-technical": [
    "ctrls",
    "days_due",
    "open_f",
    "pass_c"
  ],
  "onet-21806-assess-blockchain-threats-untested-code": [
    "funcs_n",
    "gas_lim",
    "high_v",
    "tested_f"
  ],
  "onet-3465-test-maintain-monitor-computer-programs": [
    "alerts",
    "jobs_n",
    "ok_jobs",
    "up_bps"
  ],
  "onet-3477-develop-document-revise-design-test": [
    "gaps_n",
    "revs_n",
    "specs_n",
    "ver_sp"
  ],
  "playwright-selector-lint": [
    "brittle",
    "role_n",
    "sels_n",
    "xpath_n"
  ],
  "release-gonogo-checklist": [
    "gates_n",
    "p0_open",
    "pass_g",
    "sign_n"
  ],
  "sw-qa-a11y-route-coverage-map": [
    "cov_rt",
    "min_bps",
    "routes_n",
    "ser_v"
  ],
  "sw-qa-alert-rule-unit-tests": [
    "alert_yaml"
  ],
  "sw-qa-api-rate-limit-burst-suite": [
    "allow_n",
    "burst_n",
    "cap_n",
    "lim_429"
  ],
  "sw-qa-assertion-free-test-scan": [
    "test_src"
  ],
  "sw-qa-chaos-blast-radius-lint": [
    "chaos_yaml",
    "max_blast_bps"
  ],
  "sw-qa-ci-cache-key-audit": [
    "hits_n",
    "keys_n",
    "pinned",
    "runs_n"
  ],
  "sw-qa-ci-failure-root-classifier": [
    "cls_n",
    "code_n",
    "fails_n",
    "inf_n"
  ],
  "sw-qa-ci-flaky-rerun-waste-audit": [
    "max_bps",
    "min_ea",
    "reruns",
    "tot_min"
  ],
  "sw-qa-ci-matrix-minimal-cover": [
    "cov_p",
    "jobs_n",
    "max_jobs",
    "pairs_n"
  ],
  "sw-qa-ci-oidc-permission-audit": [
    "wf_yaml"
  ],
  "sw-qa-cli-contract-tests": [
    "cmds_n",
    "exit_err",
    "json_ok",
    "pass_c"
  ],
  "sw-qa-codec-roundtrip-suite": [
    "err_n",
    "exact_n",
    "lossy_n",
    "vecs_n"
  ],
  "sw-qa-contract-pact-coverage": [
    "min_bps",
    "openapi_routes",
    "pact_checks"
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
        "pen_fnd": "onet-21754-document-penetration-test-findings",
        "aud_rpt": "onet-21765-write-audit-reports-communicate-technical",
        "blk_thr": "onet-21806-assess-blockchain-threats-untested-code",
        "prg_mon": "onet-3465-test-maintain-monitor-computer-programs",
        "des_tst": "onet-3477-develop-document-revise-design-test",
    }

    def fn_check_pen(tid, d, u):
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
        f = u.int_in(d["finds_n"], 1, 5000)
        c = u.int_in(d["crit_n"], 0, 5000)
        fx = u.int_in(d["fixed_n"], 0, 5000)
        r = u.int_in(d["retest_n"], 0, 5000)
        if any(v is None for v in (f, c, fx, r)) or c > f or fx > f or r > fx:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["fix_bps"] = rhe(fx * 10000, f)
        res["open_n"] = f - fx
        res["signoff"] = (c == 0) and (fx == f) and (r == f)
        return res

    def fn_check_aud(tid, d, u):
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
        c = u.int_in(d["ctrls"], 1, 5000)
        p = u.int_in(d["pass_c"], 0, 5000)
        o = u.int_in(d["open_f"], 0, 5000)
        dy = u.int_in(d["days_due"], 0, 365)
        if any(v is None for v in (c, p, o, dy)) or p > c:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["pass_bps"] = rhe(p * 10000, c)
        out["fail_c"] = c - p
        out["audit_ok"] = (p == c) and (o == 0)
        return out

    def fn_check_blk(tid, d, u):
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
        f = u.int_in(d["funcs_n"], 1, 5000)
        t = u.int_in(d["tested_f"], 0, 5000)
        h = u.int_in(d["high_v"], 0, 5000)
        g = u.int_in(d["gas_lim"], 21000, 30000000)
        if any(v is None for v in (f, t, h, g)) or t > f:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rhe(t * 10000, f)
        res["untested"] = f - t
        res["chain_ok"] = (t == f) and (h == 0)
        return res

    def fn_check_pmn(tid, d, u):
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
        j = u.int_in(d["jobs_n"], 1, 50000)
        o = u.int_in(d["ok_jobs"], 0, 50000)
        a = u.int_in(d["alerts"], 0, 50000)
        up = u.int_in(d["up_bps"], 0, 10000)
        if any(v is None for v in (j, o, a, up)) or o > j:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["job_bps"] = rhe(o * 10000, j)
        out["fail_jobs"] = j - o
        out["ops_ok"] = (o == j) and (a == 0) and (up >= 9950)
        return out

    def fn_check_dst(tid, d, u):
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
        s = u.int_in(d["specs_n"], 1, 5000)
        v = u.int_in(d["ver_sp"], 0, 5000)
        r = u.int_in(d["revs_n"], 0, 50000)
        g = u.int_in(d["gaps_n"], 0, 5000)
        if any(x is None for x in (s, v, r, g)) or v > s:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rhe(v * 10000, s)
        res["unver_sp"] = s - v
        res["design_ok"] = (v == s) and (g == 0)
        return res

    CHECK_FNS = {
        "onet-21754-document-penetration-test-findings": fn_check_pen,
        "onet-21765-write-audit-reports-communicate-technical": fn_check_aud,
        "onet-21806-assess-blockchain-threats-untested-code": fn_check_blk,
        "onet-3465-test-maintain-monitor-computer-programs": fn_check_pmn,
        "onet-3477-develop-document-revise-design-test": fn_check_dst,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "pw_sel": "playwright-selector-lint",
        "rel_go": "release-gonogo-checklist",
        "a11_rt": "sw-qa-a11y-route-coverage-map",
        "alr_ut": "sw-qa-alert-rule-unit-tests",
        "api_rl": "sw-qa-api-rate-limit-burst-suite",
    }

    def fn_check_pws(tid, d, u):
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
        s = u.int_in(d["sels_n"], 1, 50000)
        r = u.int_in(d["role_n"], 0, 50000)
        b = u.int_in(d["brittle"], 0, 50000)
        x = u.int_in(d["xpath_n"], 0, 50000)
        if any(v is None for v in (s, r, b, x)) or r + b > s or x > b:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["role_bps"] = rhe(r * 10000, s)
        res["brittle_cnt"] = b
        res["sel_ok"] = (b == 0) and (x == 0)
        return res

    def fn_check_rgo(tid, d, u):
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
        g = u.int_in(d["gates_n"], 1, 500)
        p = u.int_in(d["pass_g"], 0, 500)
        b = u.int_in(d["p0_open"], 0, 500)
        s = u.int_in(d["sign_n"], 0, 100)
        if any(v is None for v in (g, p, b, s)) or p > g:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["gate_bps"] = rhe(p * 10000, g)
        out["fail_g"] = g - p
        out["go_live"] = (p == g) and (b == 0) and (s >= 2)
        return out

    def fn_check_a11(tid, d, u):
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
        r = u.int_in(d["routes_n"], 1, 5000)
        c = u.int_in(d["cov_rt"], 0, 5000)
        s = u.int_in(d["ser_v"], 0, 5000)
        m = u.int_in(d["min_bps"], 5000, 10000)
        if any(v is None for v in (r, c, s, m)) or c > r:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rate
        res["uncov_rt"] = r - c
        res["a11y_ok"] = (rate >= m) and (s == 0)
        return res

    def fn_check_alr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["alert_yaml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        recs = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        names = set()
        f_n = p_n = i_n = 0
        for rec in recs:
            f = {}
            for seg in rec.split(","):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                fk, fv = seg[:ep], seg[ep + 1:]
                if fk in f:
                    return u.inv(tid, "bad_input")
                f[fk] = fv
            if len(f) != 5 or not {"name", "op", "thr", "for_m", "vals"}.issubset(f) or f["name"] in names or f["op"] not in {"gt", "ge", "lt", "le"}:
                return u.inv(tid, "bad_input")
            names.add(f["name"])
            th = u.csv_int(f["thr"], 0, 100000)
            fm = u.csv_int(f["for_m"], 1, 1440)
            pts = f["vals"].split("/")
            if th is None or fm is None or len(pts) < 1 or len(pts) > 20:
                return u.inv(tid, "bad_input")
            nums = []
            for s in pts:
                val = u.csv_int(s, 0, 100000)
                if val is None:
                    return u.inv(tid, "bad_input")
                nums.append(val)
            streak = 0
            did_fire = False
            op = f["op"]
            for x in nums:
                ok = (op == "gt" and x > th) or (op == "ge" and x >= th) or (op == "lt" and x < th) or (op == "le" and x <= th)
                if ok:
                    streak += 1
                    if streak >= fm:
                        did_fire = True
                else:
                    streak = 0
            if did_fire:
                f_n += 1
            elif streak > 0:
                p_n += 1
            else:
                i_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(recs),
            "firing_count": f_n,
            "pending_count": p_n,
            "inactive_count": i_n,
            "fixture_count": 2 * len(recs),
            "rules_ok": f_n > 0,
        }

    def fn_check_arl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["burst_n"], 1, 50000)
        a = u.int_in(d["allow_n"], 0, 50000)
        l = u.int_in(d["lim_429"], 0, 50000)
        c = u.int_in(d["cap_n"], 1, 50000)
        if any(v is None for v in (b, a, l, c)) or a + l != b:
            return u.inv(tid, "bad_input")
        ea = b if b < c else c
        lk = a - c if a > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["exp_allow"] = ea
        res["leak_n"] = lk
        res["rl_ok"] = (a <= c) and (l == b - ea)
        return res

    CHECK_FNS = {
        "playwright-selector-lint": fn_check_pws,
        "release-gonogo-checklist": fn_check_rgo,
        "sw-qa-a11y-route-coverage-map": fn_check_a11,
        "sw-qa-alert-rule-unit-tests": fn_check_alr,
        "sw-qa-api-rate-limit-burst-suite": fn_check_arl,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "asr_scn": "sw-qa-assertion-free-test-scan",
        "chs_rad": "sw-qa-chaos-blast-radius-lint",
        "ci_ckey": "sw-qa-ci-cache-key-audit",
        "ci_fail": "sw-qa-ci-failure-root-classifier",
        "ci_flkw": "sw-qa-ci-flaky-rerun-waste-audit",
    }

    def fn_check_asr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["test_src"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        rows = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(rows) < 1 or len(rows) > 25:
            return u.inv(tid, "bad_input")
        pats = ("assert ", "assert(", "expect(", "assert_eq!", "assert_ne!", "raises(")
        tot = ok_a = bad_a = sk = 0
        pend_sk = False
        for r in rows:
            if r == "@skip" or r == "#[ignore]":
                pend_sk = True
                continue
            if not (r[:9] == "def test_" or r[:8] == "fn test_" or r[:3] == "it(" or r[:8] == "it.skip("):
                return u.inv(tid, "bad_input")
            tot += 1
            if pend_sk or r[:8] == "it.skip(":
                sk += 1
            pend_sk = False
            has_a = False
            for p in pats:
                if p in r:
                    has_a = True
                    break
            if has_a:
                ok_a += 1
            else:
                bad_a += 1
        if tot == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": tot,
            "with_assert_count": ok_a,
            "zero_assert_count": bad_a,
            "skipped_count": sk,
            "assert_bps": rhe(ok_a * 10000, tot),
            "scan_ok": (bad_a + sk) == 0,
        }

    def fn_check_chs(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lim = u.int_in(d["max_blast_bps"], 100, 5000)
        txt = d["chaos_yaml"]
        if lim is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        cfg = {}
        for part in txt.strip().split("|"):
            ep = part.find("=")
            if ep <= 0 or ep == len(part) - 1:
                return u.inv(tid, "bad_input")
            k, v = part[:ep], part[ep + 1:]
            if k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        must = {"target", "total_pods", "kill_pods", "max_sec"}
        allowed = must | {"abort_metric", "abort_thr_bps", "rollback"}
        if not must.issubset(cfg) or not set(cfg).issubset(allowed):
            return u.inv(tid, "bad_input")
        p = u.csv_int(cfg["total_pods"], 1, 10000)
        k = u.csv_int(cfg["kill_pods"], 1, 10000)
        s = u.csv_int(cfg["max_sec"], 10, 3600)
        if any(v is None for v in (p, k, s)) or k > p:
            return u.inv(tid, "bad_input")
        thr = None
        if "abort_thr_bps" in cfg:
            thr = u.csv_int(cfg["abort_thr_bps"], 1, 5000)
            if thr is None:
                return u.inv(tid, "bad_input")
        rb = cfg.get("rollback", "none")
        if rb not in {"auto", "manual", "none"}:
            return u.inv(tid, "bad_input")
        rate = rhe(k * 10000, p)
        ab_ok = ("abort_metric" in cfg) and (thr is not None)
        rb_ok = rb == "auto"
        return {
            "task_id": tid,
            "status": "valid",
            "blast_bps": rate,
            "surviving_pods": p - k,
            "has_abort": ab_ok,
            "auto_rollback": rb_ok,
            "chaos_ok": (rate <= lim) and ab_ok and rb_ok and (s <= 600),
        }

    def fn_check_cky(tid, d, u):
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
        k = u.int_in(d["keys_n"], 1, 5000)
        p = u.int_in(d["pinned"], 0, 5000)
        h = u.int_in(d["hits_n"], 0, 50000)
        r = u.int_in(d["runs_n"], 1, 50000)
        if any(v is None for v in (k, p, h, r)) or p > k or h > r:
            return u.inv(tid, "bad_input")
        rate = rhe(h * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["hit_bps"] = rate
        res["unpinned"] = k - p
        res["cache_ok"] = (p == k) and (rate >= 7500)
        return res

    def fn_check_cfl(tid, d, u):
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
        f = u.int_in(d["fails_n"], 1, 50000)
        c = u.int_in(d["cls_n"], 0, 50000)
        i = u.int_in(d["inf_n"], 0, 50000)
        cd = u.int_in(d["code_n"], 0, 50000)
        if any(v is None for v in (f, c, i, cd)) or c > f or i + cd > c:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["cls_bps"] = rhe(c * 10000, f)
        out["uncls_n"] = f - c
        out["triage_ok"] = c == f
        return out

    def fn_check_flw(tid, d, u):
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
        r = u.int_in(d["reruns"], 0, 50000)
        m = u.int_in(d["min_ea"], 1, 500)
        t = u.int_in(d["tot_min"], 1, 10**7)
        mx = u.int_in(d["max_bps"], 10, 5000)
        if any(v is None for v in (r, m, t, mx)):
            return u.inv(tid, "bad_input")
        ws = m * r
        rate = rhe(ws * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["waste_min"] = ws
        res["waste_bps"] = rate
        res["budget_ok"] = rate <= mx
        return res

    CHECK_FNS = {
        "sw-qa-assertion-free-test-scan": fn_check_asr,
        "sw-qa-chaos-blast-radius-lint": fn_check_chs,
        "sw-qa-ci-cache-key-audit": fn_check_cky,
        "sw-qa-ci-failure-root-classifier": fn_check_cfl,
        "sw-qa-ci-flaky-rerun-waste-audit": fn_check_flw,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "mtx_cov": "sw-qa-ci-matrix-minimal-cover",
        "oid_prm": "sw-qa-ci-oidc-permission-audit",
        "cli_cnt": "sw-qa-cli-contract-tests",
        "cdc_rnd": "sw-qa-codec-roundtrip-suite",
        "pct_cov": "sw-qa-contract-pact-coverage",
    }

    def fn_check_mtx(tid, d, u):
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
        p = u.int_in(d["pairs_n"], 1, 50000)
        c = u.int_in(d["cov_p"], 0, 50000)
        j = u.int_in(d["jobs_n"], 1, 5000)
        m = u.int_in(d["max_jobs"], 1, 5000)
        if any(v is None for v in (p, c, j, m)) or c > p:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rhe(c * 10000, p)
        res["job_margin"] = m - j
        res["mat_ok"] = (c == p) and (j <= m)
        return res

    def fn_check_oid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["wf_yaml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        recs = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        names = set()
        oid_n = prt_n = brd_n = lp_n = 0
        ok_ev = {"push", "tag", "pull_request", "pull_request_target", "workflow_dispatch"}
        for rec in recs:
            f = {}
            for seg in rec.split(","):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                fk, fv = seg[:ep], seg[ep + 1:]
                if fk in f:
                    return u.inv(tid, "bad_input")
                f[fk] = fv
            if len(f) != 4 or not {"wf", "on", "perms", "ref"}.issubset(f) or f["wf"] in names or f["ref"] not in {"sha", "head", "pr_head"}:
                return u.inv(tid, "bad_input")
            names.add(f["wf"])
            evs = set(x for x in f["on"].split("+") if x)
            pms = [x for x in f["perms"].split("+") if x]
            if not evs or not pms or not evs.issubset(ok_ev):
                return u.inv(tid, "bad_input")
            wrt = wall = idt = False
            for pm in pms:
                if pm == "write-all":
                    wall = True
                    wrt = True
                elif pm == "read-all":
                    pass
                else:
                    cp = pm.find(":")
                    if cp <= 0 or cp == len(pm) - 1:
                        return u.inv(tid, "bad_input")
                    sc, lv = pm[:cp], pm[cp + 1:]
                    if lv not in {"read", "write", "none"}:
                        return u.inv(tid, "bad_input")
                    if lv == "write":
                        wrt = True
                        if sc == "id-token":
                            idt = True
            if idt:
                oid_n += 1
            prt_bad = ("pull_request_target" in evs) and (f["ref"] == "pr_head" or wrt)
            brd_bad = wall or (bool(evs & {"pull_request", "pull_request_target"}) and "contents:write" in pms)
            if prt_bad:
                prt_n += 1
            if brd_bad:
                brd_n += 1
            if (not prt_bad) and (not brd_bad):
                lp_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "wf_count": len(recs),
            "oidc_count": oid_n,
            "prt_risk_count": prt_n,
            "broad_perm_count": brd_n,
            "least_priv_count": lp_n,
            "oidc_ok": (prt_n + brd_n) == 0,
        }

    def fn_check_cli(tid, d, u):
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
        c = u.int_in(d["cmds_n"], 1, 5000)
        p = u.int_in(d["pass_c"], 0, 5000)
        e = u.int_in(d["exit_err"], 0, 5000)
        j = u.int_in(d["json_ok"], 0, 5000)
        if any(v is None for v in (c, p, e, j)) or p > c or j > c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rhe(p * 10000, c)
        res["fail_c"] = c - p
        res["cli_ok"] = (p == c) and (e == 0) and (j == c)
        return res

    def fn_check_cdc(tid, d, u):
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
        v = u.int_in(d["vecs_n"], 1, 50000)
        x = u.int_in(d["exact_n"], 0, 50000)
        l = u.int_in(d["lossy_n"], 0, 50000)
        e = u.int_in(d["err_n"], 0, 50000)
        if any(val is None for val in (v, x, l, e)) or x + l + e != v:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["exact_bps"] = rhe(x * 10000, v)
        out["bad_vecs"] = e + l
        out["rt_ok"] = (l == 0) and (e == 0)
        return out

    def fn_check_pct(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lim = u.int_in(d["min_bps"], 5000, 10000)
        oa = d["openapi_routes"]
        pc = d["pact_checks"]
        if lim is None or type(oa) is not str or type(pc) is not str:
            return u.inv(tid, "bad_input")
        for ch in oa + pc:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        ms = {"GET", "POST", "PUT", "PATCH", "DELETE"}
        rset = set()
        for seg in oa.strip().split("|"):
            toks = seg.strip().split()
            if len(toks) != 2 or toks[0] not in ms or toks[1][:1] != "/":
                return u.inv(tid, "bad_input")
            k = toks[0] + " " + toks[1]
            if k in rset:
                return u.inv(tid, "bad_input")
            rset.add(k)
        if len(rset) < 1 or len(rset) > 20:
            return u.inv(tid, "bad_input")
        cset = set()
        vset = set()
        fn = on = 0
        if pc.strip() != "none":
            for seg in pc.strip().split("|"):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                toks = seg[:ep].strip().split()
                st = seg[ep + 1:].strip()
                if len(toks) != 2 or toks[0] not in ms or toks[1][:1] != "/" or st not in {"pass", "fail"}:
                    return u.inv(tid, "bad_input")
                k = toks[0] + " " + toks[1]
                if k not in rset:
                    on += 1
                else:
                    cset.add(k)
                    if st == "pass":
                        vset.add(k)
                    else:
                        fn += 1
        rate = rhe(len(vset) * 10000, len(rset))
        return {
            "task_id": tid,
            "status": "valid",
            "route_count": len(rset),
            "covered_routes": len(cset),
            "verified_routes": len(vset),
            "untested_routes": len(rset) - len(cset),
            "failed_pacts": fn,
            "orphan_pacts": on,
            "cov_bps": rate,
            "pact_ok": (rate >= lim) and (fn == 0) and (on == 0),
        }

    CHECK_FNS = {
        "sw-qa-ci-matrix-minimal-cover": fn_check_mtx,
        "sw-qa-ci-oidc-permission-audit": fn_check_oid,
        "sw-qa-cli-contract-tests": fn_check_cli,
        "sw-qa-codec-roundtrip-suite": fn_check_cdc,
        "sw-qa-contract-pact-coverage": fn_check_pct,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Document penetration test findings": "onet-21754-document-penetration-test-findings",
  "Write audit reports to communicate technical and procedural findings and recommend solutions": "onet-21765-write-audit-reports-communicate-technical",
  "Assess blockchain threats, such as untested code and unprotected keys": "onet-21806-assess-blockchain-threats-untested-code",
  "Test, maintain, and monitor computer programs and systems": "onet-3465-test-maintain-monitor-computer-programs",
  "Develop, document, and revise system design procedures, test procedures, and quality standards": "onet-3477-develop-document-revise-design-test",
  "Playwright/Cypress test file to brittle-selector & sleep() audit": "playwright-selector-lint",
  "CI checks, P0 bug list & migration flags to Go/No-Go release gate JSON": "release-gonogo-checklist",
  "App route list + Playwright axe test files to untested-route a11y gaps": "sw-qa-a11y-route-coverage-map",
  "Prometheus/Datadog alert YAML thresholds to PromQL unit-test fixtures": "sw-qa-alert-rule-unit-tests",
  "Rate-limit quota spec to burst-allow & HTTP 429 Retry-After test suite": "sw-qa-api-rate-limit-burst-suite",
  "Test suite AST (pytest/Jest/cargo test) to zero-assertion test detector": "sw-qa-assertion-free-test-scan",
  "Chaos/fault-injection experiment YAML to abort-metric & rollback audit": "sw-qa-chaos-blast-radius-lint",
  "CI workflow cache-step configs to lockfile-hash & restore-key drift lint": "sw-qa-ci-cache-key-audit",
  "Failed CI job logs + exit codes to infra vs test-assertion triage JSON": "sw-qa-ci-failure-root-classifier",
  "CI workflow attempt_number > 1 logs to retry-minute waste & root table": "sw-qa-ci-flaky-rerun-waste-audit",
  "OS x Arch x Language x DB CI matrix to pruned redundant-combo plan": "sw-qa-ci-matrix-minimal-cover",
  "CI release workflow YAML triggers to pull_request_target & OIDC audit": "sw-qa-ci-oidc-permission-audit",
  "CLI command help/flags spec to exit-code, stdout/stderr & JSON tests": "sw-qa-cli-contract-tests",
  "Binary/wire serializer spec + edge structs to encode/decode tests": "sw-qa-codec-roundtrip-suite",
  "Provider OpenAPI routes vs Pact interaction files to untested-endpoint map": "sw-qa-contract-pact-coverage"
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
