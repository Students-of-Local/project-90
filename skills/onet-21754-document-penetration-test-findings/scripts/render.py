#!/usr/bin/env python3
"""Deterministic renderer for onet-21754-document-penetration-test-findings."""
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

    def fn_render_pen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["finds_n"], 1, 5000)
        cr = u.int_in(d["crit_n"], 0, 5000)
        fx = u.int_in(d["fixed_n"], 0, 5000)
        rt = u.int_in(d["retest_n"], 0, 5000)
        if None in (fn, cr, fx, rt) or cr > fn or fx > fn or rt > fx:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fx * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "fix_bps": fbps,
            "open_n": fn - fx,
            "signoff": cr == 0 and fx == fn and rt == fn,
        }

    def fn_render_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["ctrls"], 1, 5000)
        pc = u.int_in(d["pass_c"], 0, 5000)
        of = u.int_in(d["open_f"], 0, 5000)
        dd = u.int_in(d["days_due"], 0, 365)
        if None in (ct, pc, of, dd) or pc > ct:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pc * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_c": ct - pc,
            "audit_ok": pc == ct and of == 0,
        }

    def fn_render_blk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["funcs_n"], 1, 5000)
        tf = u.int_in(d["tested_f"], 0, 5000)
        hv = u.int_in(d["high_v"], 0, 5000)
        gl = u.int_in(d["gas_lim"], 21000, 30000000)
        if None in (fn, tf, hv, gl) or tf > fn:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tf * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": tbps,
            "untested": fn - tf,
            "chain_ok": tf == fn and hv == 0,
        }

    def fn_render_pmn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jn = u.int_in(d["jobs_n"], 1, 50000)
        ok = u.int_in(d["ok_jobs"], 0, 50000)
        al = u.int_in(d["alerts"], 0, 50000)
        ub = u.int_in(d["up_bps"], 0, 10000)
        if None in (jn, ok, al, ub) or ok > jn:
            return u.inv(tid, "bad_input")
        obps = u.div_he(ok * 10000, jn)
        return {
            "task_id": tid,
            "status": "valid",
            "job_bps": obps,
            "fail_jobs": jn - ok,
            "ops_ok": ok == jn and al == 0 and ub >= 9950,
        }

    def fn_render_dst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs_n"], 1, 5000)
        vs = u.int_in(d["ver_sp"], 0, 5000)
        rv = u.int_in(d["revs_n"], 0, 50000)
        gp = u.int_in(d["gaps_n"], 0, 5000)
        if None in (sp, vs, rv, gp) or vs > sp:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vs * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "unver_sp": sp - vs,
            "design_ok": vs == sp and gp == 0,
        }

    RENDER_FNS = {
        "onet-21754-document-penetration-test-findings": fn_render_pen,
        "onet-21765-write-audit-reports-communicate-technical": fn_render_aud,
        "onet-21806-assess-blockchain-threats-untested-code": fn_render_blk,
        "onet-3465-test-maintain-monitor-computer-programs": fn_render_pmn,
        "onet-3477-develop-document-revise-design-test": fn_render_dst,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "pw_sel": "playwright-selector-lint",
        "rel_go": "release-gonogo-checklist",
        "a11_rt": "sw-qa-a11y-route-coverage-map",
        "alr_ut": "sw-qa-alert-rule-unit-tests",
        "api_rl": "sw-qa-api-rate-limit-burst-suite",
    }

    def fn_render_pws(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["sels_n"], 1, 50000)
        rn = u.int_in(d["role_n"], 0, 50000)
        br = u.int_in(d["brittle"], 0, 50000)
        xp = u.int_in(d["xpath_n"], 0, 50000)
        if None in (sn, rn, br, xp) or rn + br > sn or xp > br:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rn * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "role_bps": rbps,
            "brittle_cnt": br,
            "sel_ok": br == 0 and xp == 0,
        }

    def fn_render_rgo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gn = u.int_in(d["gates_n"], 1, 500)
        pg = u.int_in(d["pass_g"], 0, 500)
        p0 = u.int_in(d["p0_open"], 0, 500)
        sn = u.int_in(d["sign_n"], 0, 100)
        if None in (gn, pg, p0, sn) or pg > gn:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(pg * 10000, gn)
        return {
            "task_id": tid,
            "status": "valid",
            "gate_bps": gbps,
            "fail_g": gn - pg,
            "go_live": pg == gn and p0 == 0 and sn >= 2,
        }

    def fn_render_a11(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["routes_n"], 1, 5000)
        cr = u.int_in(d["cov_rt"], 0, 5000)
        sv = u.int_in(d["ser_v"], 0, 5000)
        mb = u.int_in(d["min_bps"], 5000, 10000)
        if None in (rn, cr, sv, mb) or cr > rn:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cr * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cbps,
            "uncov_rt": rn - cr,
            "a11y_ok": cbps >= mb and sv == 0,
        }

    def fn_render_alr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["alert_yaml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.strip().split("|") if r.strip()]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        seen = set()
        firing = pending = inactive = 0
        for row in rows:
            kv = {}
            for tok in row.split(","):
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if not ak or not av or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av
            if set(kv.keys()) != {"name", "op", "thr", "for_m", "vals"} or kv["name"] in seen or kv["op"] not in ("gt", "ge", "lt", "le"):
                return u.inv(tid, "bad_input")
            seen.add(kv["name"])
            thr = u.csv_int(kv["thr"], 0, 100000)
            fm = u.csv_int(kv["for_m"], 1, 1440)
            vs = [u.csv_int(x, 0, 100000) for x in kv["vals"].split("/")]
            if thr is None or fm is None or not vs or len(vs) > 20 or any(v is None for v in vs):
                return u.inv(tid, "bad_input")
            op = kv["op"]
            run = 0
            fired = False
            for v in vs:
                hit = (v > thr) if op == "gt" else ((v >= thr) if op == "ge" else ((v < thr) if op == "lt" else (v <= thr)))
                if hit:
                    run += 1
                    if run >= fm:
                        fired = True
                else:
                    run = 0
            if fired:
                firing += 1
            elif run > 0:
                pending += 1
            else:
                inactive += 1
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(rows),
            "firing_count": firing,
            "pending_count": pending,
            "inactive_count": inactive,
            "fixture_count": len(rows) * 2,
            "rules_ok": firing >= 1,
        }

    def fn_render_arl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bn = u.int_in(d["burst_n"], 1, 50000)
        an = u.int_in(d["allow_n"], 0, 50000)
        l4 = u.int_in(d["lim_429"], 0, 50000)
        cn = u.int_in(d["cap_n"], 1, 50000)
        if None in (bn, an, l4, cn) or an + l4 != bn:
            return u.inv(tid, "bad_input")
        exp_a = min(bn, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_allow": exp_a,
            "leak_n": max(0, an - cn),
            "rl_ok": an <= cn and l4 == bn - exp_a,
        }

    RENDER_FNS = {
        "playwright-selector-lint": fn_render_pws,
        "release-gonogo-checklist": fn_render_rgo,
        "sw-qa-a11y-route-coverage-map": fn_render_a11,
        "sw-qa-alert-rule-unit-tests": fn_render_alr,
        "sw-qa-api-rate-limit-burst-suite": fn_render_arl,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "asr_scn": "sw-qa-assertion-free-test-scan",
        "chs_rad": "sw-qa-chaos-blast-radius-lint",
        "ci_ckey": "sw-qa-ci-cache-key-audit",
        "ci_fail": "sw-qa-ci-failure-root-classifier",
        "ci_flkw": "sw-qa-ci-flaky-rerun-waste-audit",
    }

    def fn_render_asr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["test_src"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.strip().split("|") if ln.strip()]
        if not (1 <= len(lines) <= 25):
            return u.inv(tid, "bad_input")
        assert_toks = ("assert ", "assert(", "expect(", "assert_eq!", "assert_ne!", "raises(")
        tests = with_a = zero_a = skipped = 0
        next_skip = False
        for ln in lines:
            if ln in ("@skip", "#[ignore]"):
                next_skip = True
                continue
            is_test = ln.startswith("def test_") or ln.startswith("fn test_") or ln.startswith("it(") or ln.startswith("it.skip(")
            if not is_test:
                return u.inv(tid, "bad_input")
            tests += 1
            if next_skip or ln.startswith("it.skip("):
                skipped += 1
            next_skip = False
            if any(tk in ln for tk in assert_toks):
                with_a += 1
            else:
                zero_a += 1
        if tests == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": tests,
            "with_assert_count": with_a,
            "zero_assert_count": zero_a,
            "skipped_count": skipped,
            "assert_bps": u.div_he(with_a * 10000, tests),
            "scan_ok": zero_a == 0 and skipped == 0,
        }

    def fn_render_chs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["chaos_yaml"]
        mb = u.int_in(d["max_blast_bps"], 100, 5000)
        if mb is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            ak, av = seg.split("=", 1)
            if not ak or not av or ak in kv:
                return u.inv(tid, "bad_input")
            kv[ak] = av
        req_k = {"target", "total_pods", "kill_pods", "max_sec"}
        all_k = req_k | {"abort_metric", "abort_thr_bps", "rollback"}
        if not req_k.issubset(kv.keys()) or not set(kv.keys()).issubset(all_k):
            return u.inv(tid, "bad_input")
        tp = u.csv_int(kv["total_pods"], 1, 10000)
        kp = u.csv_int(kv["kill_pods"], 1, 10000)
        ms = u.csv_int(kv["max_sec"], 10, 3600)
        if None in (tp, kp, ms) or kp > tp:
            return u.inv(tid, "bad_input")
        ab_t = None
        if "abort_thr_bps" in kv:
            ab_t = u.csv_int(kv["abort_thr_bps"], 1, 5000)
            if ab_t is None:
                return u.inv(tid, "bad_input")
        rb = kv.get("rollback", "none")
        if rb not in ("auto", "manual", "none"):
            return u.inv(tid, "bad_input")
        bbps = u.div_he(kp * 10000, tp)
        has_ab = bool(kv.get("abort_metric")) and ab_t is not None
        auto_rb = rb == "auto"
        return {
            "task_id": tid,
            "status": "valid",
            "blast_bps": bbps,
            "surviving_pods": tp - kp,
            "has_abort": has_ab,
            "auto_rollback": auto_rb,
            "chaos_ok": bbps <= mb and has_ab and auto_rb and ms <= 600,
        }

    def fn_render_cky(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kn = u.int_in(d["keys_n"], 1, 5000)
        pn = u.int_in(d["pinned"], 0, 5000)
        hn = u.int_in(d["hits_n"], 0, 50000)
        rn = u.int_in(d["runs_n"], 1, 50000)
        if None in (kn, pn, hn, rn) or pn > kn or hn > rn:
            return u.inv(tid, "bad_input")
        hbps = u.div_he(hn * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "hit_bps": hbps,
            "unpinned": kn - pn,
            "cache_ok": pn == kn and hbps >= 7500,
        }

    def fn_render_cfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["fails_n"], 1, 50000)
        cn = u.int_in(d["cls_n"], 0, 50000)
        in_n = u.int_in(d["inf_n"], 0, 50000)
        cd = u.int_in(d["code_n"], 0, 50000)
        if None in (fn, cn, in_n, cd) or cn > fn or in_n + cd > cn:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cn * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "cls_bps": cbps,
            "uncls_n": fn - cn,
            "triage_ok": cn == fn,
        }

    def fn_render_flw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rr = u.int_in(d["reruns"], 0, 50000)
        me = u.int_in(d["min_ea"], 1, 500)
        tm = u.int_in(d["tot_min"], 1, 10**7)
        mb = u.int_in(d["max_bps"], 10, 5000)
        if None in (rr, me, tm, mb):
            return u.inv(tid, "bad_input")
        wm = rr * me
        wbps = u.div_he(wm * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "waste_min": wm,
            "waste_bps": wbps,
            "budget_ok": wbps <= mb,
        }

    RENDER_FNS = {
        "sw-qa-assertion-free-test-scan": fn_render_asr,
        "sw-qa-chaos-blast-radius-lint": fn_render_chs,
        "sw-qa-ci-cache-key-audit": fn_render_cky,
        "sw-qa-ci-failure-root-classifier": fn_render_cfl,
        "sw-qa-ci-flaky-rerun-waste-audit": fn_render_flw,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "mtx_cov": "sw-qa-ci-matrix-minimal-cover",
        "oid_prm": "sw-qa-ci-oidc-permission-audit",
        "cli_cnt": "sw-qa-cli-contract-tests",
        "cdc_rnd": "sw-qa-codec-roundtrip-suite",
        "pct_cov": "sw-qa-contract-pact-coverage",
    }

    def fn_render_mtx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["pairs_n"], 1, 50000)
        cp = u.int_in(d["cov_p"], 0, 50000)
        jn = u.int_in(d["jobs_n"], 1, 5000)
        mj = u.int_in(d["max_jobs"], 1, 5000)
        if None in (pn, cp, jn, mj) or cp > pn:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cp * 10000, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cbps,
            "job_margin": mj - jn,
            "mat_ok": cp == pn and jn <= mj,
        }

    def fn_render_oid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["wf_yaml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.strip().split("|") if r.strip()]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        seen = set()
        oidc = prt_risk = broad = least = 0
        valid_on = {"push", "tag", "pull_request", "pull_request_target", "workflow_dispatch"}
        for row in rows:
            kv = {}
            for tok in row.split(","):
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if not ak or not av or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av
            if set(kv.keys()) != {"wf", "on", "perms", "ref"} or kv["wf"] in seen or kv["ref"] not in ("sha", "head", "pr_head"):
                return u.inv(tid, "bad_input")
            seen.add(kv["wf"])
            trigs = [t for t in kv["on"].split("+") if t]
            perms = [p for p in kv["perms"].split("+") if p]
            if not trigs or not perms or any(t not in valid_on for t in trigs):
                return u.inv(tid, "bad_input")
            has_write = False
            has_wall = False
            has_oidc = False
            for p in perms:
                if p == "write-all":
                    has_wall = True
                    has_write = True
                elif p == "read-all":
                    continue
                elif ":" in p:
                    sc, lv = p.split(":", 1)
                    if not sc or lv not in ("read", "write", "none"):
                        return u.inv(tid, "bad_input")
                    if lv == "write":
                        has_write = True
                        if sc == "id-token":
                            has_oidc = True
                else:
                    return u.inv(tid, "bad_input")
            if has_oidc:
                oidc += 1
            is_prt = "pull_request_target" in trigs and (kv["ref"] == "pr_head" or has_write)
            is_broad = has_wall or (("pull_request" in trigs or "pull_request_target" in trigs) and "contents:write" in perms)
            if is_prt:
                prt_risk += 1
            if is_broad:
                broad += 1
            if not is_prt and not is_broad:
                least += 1
        return {
            "task_id": tid,
            "status": "valid",
            "wf_count": len(rows),
            "oidc_count": oidc,
            "prt_risk_count": prt_risk,
            "broad_perm_count": broad,
            "least_priv_count": least,
            "oidc_ok": prt_risk == 0 and broad == 0,
        }

    def fn_render_cli(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cmds_n"], 1, 5000)
        pc = u.int_in(d["pass_c"], 0, 5000)
        ee = u.int_in(d["exit_err"], 0, 5000)
        jo = u.int_in(d["json_ok"], 0, 5000)
        if None in (cn, pc, ee, jo) or pc > cn or jo > cn:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pc * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_c": cn - pc,
            "cli_ok": pc == cn and ee == 0 and jo == cn,
        }

    def fn_render_cdc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["vecs_n"], 1, 50000)
        ex = u.int_in(d["exact_n"], 0, 50000)
        ls = u.int_in(d["lossy_n"], 0, 50000)
        er = u.int_in(d["err_n"], 0, 50000)
        if None in (vn, ex, ls, er) or ex + ls + er != vn:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(ex * 10000, vn)
        return {
            "task_id": tid,
            "status": "valid",
            "exact_bps": ebps,
            "bad_vecs": ls + er,
            "rt_ok": ls == 0 and er == 0,
        }

    def fn_render_pct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        oa = d["openapi_routes"]
        pc = d["pact_checks"]
        mb = u.int_in(d["min_bps"], 5000, 10000)
        if mb is None or type(oa) is not str or type(pc) is not str or not oa.isascii() or not pc.isascii():
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in oa + pc):
            return u.inv(tid, "bad_input")
        meths = ("GET", "POST", "PUT", "PATCH", "DELETE")
        routes = set()
        for r in oa.strip().split("|"):
            p = r.strip().split()
            if len(p) != 2 or p[0] not in meths or not p[1].startswith("/"):
                return u.inv(tid, "bad_input")
            key = p[0] + " " + p[1]
            if key in routes:
                return u.inv(tid, "bad_input")
            routes.add(key)
        if not (1 <= len(routes) <= 20):
            return u.inv(tid, "bad_input")
        cov = set()
        ver = set()
        fails = orph = 0
        if pc.strip() != "none":
            for item in pc.strip().split("|"):
                if "=" not in item:
                    return u.inv(tid, "bad_input")
                rk, st = item.split("=", 1)
                p = rk.strip().split()
                st = st.strip()
                if len(p) != 2 or p[0] not in meths or not p[1].startswith("/") or st not in ("pass", "fail"):
                    return u.inv(tid, "bad_input")
                key = p[0] + " " + p[1]
                if key not in routes:
                    orph += 1
                else:
                    cov.add(key)
                    if st == "pass":
                        ver.add(key)
                    else:
                        fails += 1
        vbps = u.div_he(len(ver) * 10000, len(routes))
        return {
            "task_id": tid,
            "status": "valid",
            "route_count": len(routes),
            "covered_routes": len(cov),
            "verified_routes": len(ver),
            "untested_routes": len(routes) - len(cov),
            "failed_pacts": fails,
            "orphan_pacts": orph,
            "cov_bps": vbps,
            "pact_ok": vbps >= mb and fails == 0 and orph == 0,
        }

    RENDER_FNS = {
        "sw-qa-ci-matrix-minimal-cover": fn_render_mtx,
        "sw-qa-ci-oidc-permission-audit": fn_render_oid,
        "sw-qa-cli-contract-tests": fn_render_cli,
        "sw-qa-codec-roundtrip-suite": fn_render_cdc,
        "sw-qa-contract-pact-coverage": fn_render_pct,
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
