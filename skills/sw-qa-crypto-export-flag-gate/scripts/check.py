#!/usr/bin/env python3
"""Clean-room independent verifier for sw-qa-crypto-export-flag-gate."""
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
  "sw-qa-crypto-export-flag-gate": "sw-qa-crypto-export-flag-gate",
  "sw-qa-cve-reachability-triage": "sw-qa-cve-reachability-triage",
  "sw-qa-db-query-plan-regression-gate": "sw-qa-db-query-plan-regression-gate",
  "sw-qa-db-rollback-roundtrip-test": "sw-qa-db-rollback-roundtrip-test",
  "sw-qa-deser-nminus1-compat-suite": "sw-qa-deser-nminus1-compat-suite",
  "sw-qa-docs-code-snippet-compile": "sw-qa-docs-code-snippet-compile",
  "sw-qa-dst-leapday-date-vectors": "sw-qa-dst-leapday-date-vectors",
  "sw-qa-expand-contract-migration-qa": "sw-qa-expand-contract-migration-qa",
  "sw-qa-feature-flag-combo-matrix": "sw-qa-feature-flag-combo-matrix",
  "sw-qa-float-ulp-boundary-vectors": "sw-qa-float-ulp-boundary-vectors",
  "sw-qa-fsm-transition-coverage": "sw-qa-fsm-transition-coverage",
  "sw-qa-orphan-test-fixture-prune": "sw-qa-orphan-test-fixture-prune",
  "sw-qa-path-traversal-fuzz-vectors": "sw-qa-path-traversal-fuzz-vectors",
  "sw-qa-perf-flame-diff-hotspot": "sw-qa-perf-flame-diff-hotspot",
  "sw-qa-playwright-trace-flaky-diff": "sw-qa-playwright-trace-flaky-diff",
  "sw-qa-release-checksum-gpg-verify": "sw-qa-release-checksum-gpg-verify",
  "sw-qa-release-cherrypick-parity": "sw-qa-release-cherrypick-parity",
  "sw-qa-release-notes-breaking-audit": "sw-qa-release-notes-breaking-audit",
  "sw-qa-rollback-runbook-verify": "sw-qa-rollback-runbook-verify",
  "sw-qa-schema-fuzz-corrupt-corpus": "sw-qa-schema-fuzz-corrupt-corpus"
}
REQ_FIELDS = {
  "sw-qa-crypto-export-flag-gate": [
    "deps_n",
    "enc_cnt",
    "exm_cnt",
    "max_enc"
  ],
  "sw-qa-cve-reachability-triage": [
    "cves_n",
    "reach_n",
    "crit_n",
    "max_crit"
  ],
  "sw-qa-db-query-plan-regression-gate": [
    "base_ms",
    "pr_ms",
    "scans_n",
    "lim_bps"
  ],
  "sw-qa-db-rollback-roundtrip-test": [
    "migrations"
  ],
  "sw-qa-deser-nminus1-compat-suite": [
    "cases_n",
    "fwd_ok",
    "bwd_ok",
    "min_bps"
  ],
  "sw-qa-docs-code-snippet-compile": [
    "snips_n",
    "pass_n",
    "skip_n",
    "min_bps"
  ],
  "sw-qa-dst-leapday-date-vectors": [
    "dst_n",
    "leap_n",
    "epch_n",
    "min_tot"
  ],
  "sw-qa-expand-contract-migration-qa": [
    "exp_n",
    "bf_n",
    "sw_n",
    "ctr_n"
  ],
  "sw-qa-feature-flag-combo-matrix": [
    "flags_n",
    "mux_n",
    "dep_n",
    "max_cmb"
  ],
  "sw-qa-float-ulp-boundary-vectors": [
    "vecs_n",
    "nan_n",
    "inf_n",
    "ulp_max"
  ],
  "sw-qa-fsm-transition-coverage": [
    "edges_n",
    "hit_n",
    "grds_n",
    "min_bps"
  ],
  "sw-qa-orphan-test-fixture-prune": [
    "fixture_tree",
    "test_refs"
  ],
  "sw-qa-path-traversal-fuzz-vectors": [
    "dot_n",
    "sym_n",
    "blk_n",
    "tot_n"
  ],
  "sw-qa-perf-flame-diff-hotspot": [
    "base_stacks",
    "pr_stacks",
    "cap_bps"
  ],
  "sw-qa-playwright-trace-flaky-diff": [
    "pass_trace",
    "fail_trace"
  ],
  "sw-qa-release-checksum-gpg-verify": [
    "sha_log",
    "gpg_log"
  ],
  "sw-qa-release-cherrypick-parity": [
    "blk_n",
    "mrg_n",
    "cfl_n",
    "max_gap"
  ],
  "sw-qa-release-notes-breaking-audit": [
    "prs_n",
    "doc_n",
    "maj_n",
    "min_bps"
  ],
  "sw-qa-rollback-runbook-verify": [
    "steps_n",
    "ver_n",
    "rto_min",
    "sla_min"
  ],
  "sw-qa-schema-fuzz-corrupt-corpus": [
    "schema_spec"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-qa-crypto-export-flag-gate": [
    "deps_n",
    "enc_cnt",
    "exm_cnt",
    "max_enc"
  ],
  "sw-qa-cve-reachability-triage": [
    "crit_n",
    "cves_n",
    "max_crit",
    "reach_n"
  ],
  "sw-qa-db-query-plan-regression-gate": [
    "base_ms",
    "lim_bps",
    "pr_ms",
    "scans_n"
  ],
  "sw-qa-db-rollback-roundtrip-test": [
    "migrations"
  ],
  "sw-qa-deser-nminus1-compat-suite": [
    "bwd_ok",
    "cases_n",
    "fwd_ok",
    "min_bps"
  ],
  "sw-qa-docs-code-snippet-compile": [
    "min_bps",
    "pass_n",
    "skip_n",
    "snips_n"
  ],
  "sw-qa-dst-leapday-date-vectors": [
    "dst_n",
    "epch_n",
    "leap_n",
    "min_tot"
  ],
  "sw-qa-expand-contract-migration-qa": [
    "bf_n",
    "ctr_n",
    "exp_n",
    "sw_n"
  ],
  "sw-qa-feature-flag-combo-matrix": [
    "dep_n",
    "flags_n",
    "max_cmb",
    "mux_n"
  ],
  "sw-qa-float-ulp-boundary-vectors": [
    "inf_n",
    "nan_n",
    "ulp_max",
    "vecs_n"
  ],
  "sw-qa-fsm-transition-coverage": [
    "edges_n",
    "grds_n",
    "hit_n",
    "min_bps"
  ],
  "sw-qa-orphan-test-fixture-prune": [
    "fixture_tree",
    "test_refs"
  ],
  "sw-qa-path-traversal-fuzz-vectors": [
    "blk_n",
    "dot_n",
    "sym_n",
    "tot_n"
  ],
  "sw-qa-perf-flame-diff-hotspot": [
    "base_stacks",
    "cap_bps",
    "pr_stacks"
  ],
  "sw-qa-playwright-trace-flaky-diff": [
    "fail_trace",
    "pass_trace"
  ],
  "sw-qa-release-checksum-gpg-verify": [
    "gpg_log",
    "sha_log"
  ],
  "sw-qa-release-cherrypick-parity": [
    "blk_n",
    "cfl_n",
    "max_gap",
    "mrg_n"
  ],
  "sw-qa-release-notes-breaking-audit": [
    "doc_n",
    "maj_n",
    "min_bps",
    "prs_n"
  ],
  "sw-qa-rollback-runbook-verify": [
    "rto_min",
    "sla_min",
    "steps_n",
    "ver_n"
  ],
  "sw-qa-schema-fuzz-corrupt-corpus": [
    "schema_spec"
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
        "cry_exp": "sw-qa-crypto-export-flag-gate",
        "cve_tri": "sw-qa-cve-reachability-triage",
        "qpl_reg": "sw-qa-db-query-plan-regression-gate",
        "rbt_mig": "sw-qa-db-rollback-roundtrip-test",
        "dsk_cmp": "sw-qa-deser-nminus1-compat-suite",
    }

    def fn_check_cry(tid, d, u):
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
        n = u.int_in(d["deps_n"], 1, 50000)
        e = u.int_in(d["enc_cnt"], 0, 50000)
        x = u.int_in(d["exm_cnt"], 0, 50000)
        m = u.int_in(d["max_enc"], 0, 50000)
        if any(v is None for v in (n, e, x, m)) or e > n or x > e:
            return u.inv(tid, "bad_input")
        rem = e - x
        rate = rhe(rem * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["net_enc"] = rem
        res["enc_bps"] = rate
        res["gate_pass"] = m >= rem
        return res

    def fn_check_cve(tid, d, u):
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
        c = u.int_in(d["cves_n"], 1, 10000)
        r = u.int_in(d["reach_n"], 0, 10000)
        k = u.int_in(d["crit_n"], 0, 10000)
        m = u.int_in(d["max_crit"], 0, 10000)
        if any(v is None for v in (c, r, k, m)) or r > c or k > r:
            return u.inv(tid, "bad_input")
        pct = rhe(r * 10000, c)
        idle = c - r
        out = {"task_id": tid, "status": "valid"}
        out["reach_bps"] = pct
        out["unreach_n"] = idle
        out["block_rel"] = m < k
        return out

    def fn_check_qpl(tid, d, u):
        def rhe(n, q):
            neg = n < 0
            m = -n if neg else n
            a, b = divmod(m, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r if neg else r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_ms"], 1, 10**6)
        p = u.int_in(d["pr_ms"], 1, 10**6)
        s = u.int_in(d["scans_n"], 0, 5000)
        l = u.int_in(d["lim_bps"], 100, 50000)
        if any(v is None for v in (b, p, s, l)):
            return u.inv(tid, "bad_input")
        diff = p - b
        rate = rhe(diff * 10000, b)
        res = {"task_id": tid, "status": "valid"}
        res["delta_ms"] = diff
        res["delta_bps"] = rate
        res["plan_alert"] = (rate > l) or (s != 0)
        return res

    def fn_check_rbt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["migrations"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        def _decode_sql(stmt):
            toks = stmt.split()
            u_t = [t.upper() for t in toks]
            if len(toks) == 3 and u_t[:2] == ["CREATE", "TABLE"]:
                return ("CT", toks[2].lower())
            if len(toks) == 3 and u_t[:2] == ["DROP", "TABLE"]:
                return ("DT", toks[2].lower())
            if len(toks) == 5 and u_t[:4] == ["DROP", "TABLE", "IF", "EXISTS"]:
                return ("DT", toks[4].lower())
            if len(toks) == 3 and u_t[:2] == ["ADD", "COLUMN"] and "." in toks[2]:
                return ("AC", toks[2].lower())
            if len(toks) == 3 and u_t[:2] == ["DROP", "COLUMN"] and "." in toks[2]:
                return ("DC", toks[2].lower())
            return None
        items = [p.strip() for p in body.split(";")]
        if len(items) < 1 or len(items) > 40:
            return u.inv(tid, "bad_input")
        vers = {}
        for it in items:
            if not it:
                return u.inv(tid, "bad_input")
            parts = it.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            v_id, side, q = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if not u.digits(v_id) or len(v_id) > 8 or side not in ("up", "down"):
                return u.inv(tid, "bad_input")
            op = _decode_sql(q)
            if op is None:
                return u.inv(tid, "bad_input")
            slot = vers.setdefault(v_id, {})
            if side in slot:
                return u.inv(tid, "bad_input")
            slot[side] = op
        miss_p = []
        bad_p = []
        for v_id in sorted(vers):
            pair = vers[v_id]
            if len(pair) < 2:
                miss_p.append(v_id)
            else:
                u_op, d_op = pair["up"], pair["down"]
                if not ((u_op[0] == "CT" and d_op[0] == "DT" and u_op[1] == d_op[1]) or (u_op[0] == "AC" and d_op[0] == "DC" and u_op[1] == d_op[1])):
                    bad_p.append(v_id)
        return {
            "task_id": tid,
            "status": "valid",
            "version_count": len(vers),
            "unpaired_vers": miss_p,
            "non_idempotent_vers": bad_p,
            "idempotent": len(miss_p) == 0 and len(bad_p) == 0,
        }

    def fn_check_dsk(tid, d, u):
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
        n = u.int_in(d["cases_n"], 1, 20000)
        f = u.int_in(d["fwd_ok"], 0, 20000)
        b = u.int_in(d["bwd_ok"], 0, 20000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (n, f, b, m)) or f > n or b > n:
            return u.inv(tid, "bad_input")
        lo = f if f <= b else b
        rate = rhe(lo * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["min_ok"] = lo
        res["compat_bps"] = rate
        res["skew_pass"] = rate >= m
        return res

    CHECK_FNS = {
        "sw-qa-crypto-export-flag-gate": fn_check_cry,
        "sw-qa-cve-reachability-triage": fn_check_cve,
        "sw-qa-db-query-plan-regression-gate": fn_check_qpl,
        "sw-qa-db-rollback-roundtrip-test": fn_check_rbt,
        "sw-qa-deser-nminus1-compat-suite": fn_check_dsk,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "doc_snp": "sw-qa-docs-code-snippet-compile",
        "dst_vec": "sw-qa-dst-leapday-date-vectors",
        "exp_mig": "sw-qa-expand-contract-migration-qa",
        "flg_mat": "sw-qa-feature-flag-combo-matrix",
        "ulp_vec": "sw-qa-float-ulp-boundary-vectors",
    }

    def fn_check_doc(tid, d, u):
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
        s = u.int_in(d["snips_n"], 1, 50000)
        p = u.int_in(d["pass_n"], 0, 50000)
        k = u.int_in(d["skip_n"], 0, 50000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (s, p, k, m)) or p + k > s or s == k:
            return u.inv(tid, "bad_input")
        act = s - k
        rate = rhe(p * 10000, act)
        res = {"task_id": tid, "status": "valid"}
        res["run_n"] = act
        res["pass_bps"] = rate
        res["docs_ok"] = m <= rate
        return res

    def fn_check_dst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["dst_n"], 0, 5000)
        b = u.int_in(d["leap_n"], 0, 5000)
        c = u.int_in(d["epch_n"], 0, 5000)
        m = u.int_in(d["min_tot"], 1, 15000)
        if any(v is None for v in (a, b, c, m)):
            return u.inv(tid, "bad_input")
        sm = c + b + a
        df = m - sm if m > sm else 0
        out = {"task_id": tid, "status": "valid"}
        out["total_vec"] = sm
        out["short_n"] = df
        out["cov_ok"] = (sm >= m) and (a >= 1) and (b >= 1) and (c >= 1)
        return out

    def fn_check_exm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exp_n"], 1, 5000)
        b = u.int_in(d["bf_n"], 0, 5000)
        s = u.int_in(d["sw_n"], 0, 5000)
        c = u.int_in(d["ctr_n"], 0, 5000)
        if any(v is None for v in (e, b, s, c)):
            return u.inv(tid, "bad_input")
        sm = e + b + s + c
        rem = s - c if s > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["steps_n"] = sm
        res["rem_ctr"] = rem
        res["order_ok"] = (e >= b) and (b >= s) and (s >= c)
        return res

    def fn_check_flg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flags_n"], 1, 16)
        x = u.int_in(d["mux_n"], 0, 500)
        p = u.int_in(d["dep_n"], 0, 500)
        m = u.int_in(d["max_cmb"], 1, 100000)
        if any(v is None for v in (f, x, p, m)):
            return u.inv(tid, "bad_input")
        pw = 2 ** f
        dif = pw - (x + p)
        net = dif if dif > 1 else 1
        out = {"task_id": tid, "status": "valid"}
        out["raw_cmb"] = pw
        out["net_cmb"] = net
        out["within_cap"] = m >= net
        return out

    def fn_check_ulp(tid, d, u):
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
        v = u.int_in(d["vecs_n"], 1, 50000)
        a = u.int_in(d["nan_n"], 0, 50000)
        b = u.int_in(d["inf_n"], 0, 50000)
        m = u.int_in(d["ulp_max"], 0, 1000)
        if any(x is None for x in (v, a, b, m)) or a + b > v:
            return u.inv(tid, "bad_input")
        tot = a + b
        rate = rhe(tot * 10000, v)
        res = {"task_id": tid, "status": "valid"}
        res["spec_n"] = tot
        res["spec_bps"] = rate
        res["ulp_ok"] = (m <= 2) and (tot >= 4)
        return res

    CHECK_FNS = {
        "sw-qa-docs-code-snippet-compile": fn_check_doc,
        "sw-qa-dst-leapday-date-vectors": fn_check_dst,
        "sw-qa-expand-contract-migration-qa": fn_check_exm,
        "sw-qa-feature-flag-combo-matrix": fn_check_flg,
        "sw-qa-float-ulp-boundary-vectors": fn_check_ulp,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "fsm_cov": "sw-qa-fsm-transition-coverage",
        "orp_fix": "sw-qa-orphan-test-fixture-prune",
        "pth_fuz": "sw-qa-path-traversal-fuzz-vectors",
        "flm_hot": "sw-qa-perf-flame-diff-hotspot",
        "pw_flk": "sw-qa-playwright-trace-flaky-diff",
    }

    def fn_check_fsm(tid, d, u):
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
        e = u.int_in(d["edges_n"], 1, 50000)
        h = u.int_in(d["hit_n"], 0, 50000)
        g = u.int_in(d["grds_n"], 0, 10000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (e, h, g, m)) or h > e:
            return u.inv(tid, "bad_input")
        rate = rhe(h * 10000, e)
        rem = e - h
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rate
        res["uncov_n"] = rem
        res["full_cov"] = m <= rate
        return res

    def fn_check_orp(tid, d, u):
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
        def _chk_s(val):
            if type(val) is not str or not val.isascii() or "\n" in val or "\r" in val:
                return None
            t = val.strip()
            if len(t) < 1 or len(t) > 2000:
                return None
            for ch in t:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return t
        def _ok_rel(p):
            if len(p) < 1 or len(p) > 80 or p[0] == "/" or ".." in p or any(c.isspace() for c in p):
                return False
            return all(c.isalnum() or c in "_-./" for c in p)
        f_txt = _chk_s(d["fixture_tree"])
        r_txt = _chk_s(d["test_refs"])
        if f_txt is None or r_txt is None:
            return u.inv(tid, "bad_input")
        f_rows = [p.strip() for p in f_txt.split(";")]
        if len(f_rows) < 1 or len(f_rows) > 40:
            return u.inv(tid, "bad_input")
        sizes = {}
        for row in f_rows:
            if not row:
                return u.inv(tid, "bad_input")
            bits = row.split("|")
            if len(bits) != 2:
                return u.inv(tid, "bad_input")
            a, b = bits[0].strip(), bits[1].strip()
            if not a.startswith("path=") or not b.startswith("kb="):
                return u.inv(tid, "bad_input")
            pn, sz_s = a[5:].strip(), b[3:].strip()
            if not _ok_rel(pn) or pn in sizes or not u.digits(sz_s):
                return u.inv(tid, "bad_input")
            sz = int(sz_s)
            if sz < 1 or sz > 100000:
                return u.inv(tid, "bad_input")
            sizes[pn] = sz
        r_rows = [p.strip() for p in r_txt.split(";")]
        if len(r_rows) < 1 or len(r_rows) > 40:
            return u.inv(tid, "bad_input")
        used = set()
        tests = set()
        for row in r_rows:
            if not row:
                return u.inv(tid, "bad_input")
            bits = row.split("|")
            if len(bits) != 2:
                return u.inv(tid, "bad_input")
            a, b = bits[0].strip(), bits[1].strip()
            if not a.startswith("test=") or not b.startswith("refs="):
                return u.inv(tid, "bad_input")
            tn, rs = a[5:].strip(), b[5:].strip()
            if not _ok_rel(tn) or tn in tests or not rs:
                return u.inv(tid, "bad_input")
            tests.add(tn)
            if rs != "none":
                for tok in rs.split(","):
                    p = tok.strip()
                    if not _ok_rel(p):
                        return u.inv(tid, "bad_input")
                    used.add(p)
        orp_l = sorted(set(sizes) - used)
        dng_l = sorted(used - set(sizes))
        o_kb = sum(sizes[k] for k in orp_l)
        t_kb = sum(sizes.values())
        return {
            "task_id": tid,
            "status": "valid",
            "fixture_count": len(sizes),
            "orphan_files": orp_l,
            "dangling_refs": dng_l,
            "orphan_kb": o_kb,
            "save_bps": rhe(o_kb * 10000, t_kb),
            "prune_req": len(orp_l) >= 1,
        }

    def fn_check_pth(tid, d, u):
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
        x = u.int_in(d["dot_n"], 0, 10000)
        y = u.int_in(d["sym_n"], 0, 10000)
        b = u.int_in(d["blk_n"], 0, 20000)
        t = u.int_in(d["tot_n"], 1, 20000)
        if any(v is None for v in (x, y, b, t)) or x + y > t or b > t:
            return u.inv(tid, "bad_input")
        leak = t - b
        rate = rhe(b * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["escape_n"] = leak
        res["block_bps"] = rate
        res["safe_all"] = b == t
        return res

    def fn_check_flm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        bs = u.str_id(d["base_stacks"], 360)
        ps = u.str_id(d["pr_stacks"], 360)
        lim_bps = u.int_in(d["cap_bps"], 100, 50000)
        if bs is None or ps is None or lim_bps is None:
            return u.inv(tid, "bad_input")
        parsed = []
        for blob in (bs, ps):
            items = blob.split("|")
            if len(items) < 1 or len(items) > 20:
                return u.inv(tid, "bad_input")
            acc = {}
            total = 0
            for item in items:
                ln = item.strip()
                sp = ln.rfind(" ")
                if sp <= 0:
                    return u.inv(tid, "bad_input")
                path_s, n_s = ln[:sp], ln[sp + 1:]
                n_v = u.csv_int(n_s, 1, 10000000)
                if n_v is None:
                    return u.inv(tid, "bad_input")
                segs = path_s.split(";")
                if len(segs) < 1 or len(segs) > 12:
                    return u.inv(tid, "bad_input")
                for seg in segs:
                    if not seg or any(not (ch.isascii() and (ch.isalnum() or ch in "_.:/-")) for ch in seg):
                        return u.inv(tid, "bad_input")
                top = segs[-1]
                acc[top] = acc.get(top, 0) + n_v
                total += n_v
            parsed.append((acc, total))
        (b_acc, b_sum), (p_acc, p_sum) = parsed
        diff = p_sum - b_sum
        bps = u.div_he(10000 * diff, b_sum)
        hot_name = "none"
        hot_val = 0
        all_leaves = sorted(set(b_acc.keys()) | set(p_acc.keys()))
        for lf in all_leaves:
            lv = p_acc.get(lf, 0) - b_acc.get(lf, 0)
            if lv > hot_val:
                hot_val = lv
                hot_name = lf
        return {
            "task_id": tid,
            "status": "valid",
            "base_total": b_sum,
            "pr_total": p_sum,
            "delta_samples": diff,
            "delta_bps": bps,
            "top_hotspot": hot_name,
            "hotspot_delta": hot_val,
            "regressed": bps > lim_bps,
        }

    def fn_check_pwf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        pt = u.str_id(d["pass_trace"], 360)
        ft = u.str_id(d["fail_trace"], 360)
        if pt is None or ft is None:
            return u.inv(tid, "bad_input")
        traces = []
        for raw_t in (pt, ft):
            parts = raw_t.split("|")
            if len(parts) < 1 or len(parts) > 20:
                return u.inv(tid, "bad_input")
            seq = []
            for part in parts:
                fs = [x.strip() for x in part.strip().split(";")]
                if len(fs) != 3:
                    return u.inv(tid, "bad_input")
                knd, tg, res = fs
                if knd not in ("net", "console", "action"):
                    return u.inv(tid, "bad_input")
                if len(tg) < 1 or len(tg) > 80 or any(not (c.isascii() and (c.isalnum() or c in "_.:/#=?&+-")) for c in tg):
                    return u.inv(tid, "bad_input")
                if len(res) < 1 or len(res) > 40 or any(not (c.isascii() and (c.isalnum() or c in "_.:/-")) for c in res):
                    return u.inv(tid, "bad_input")
                seq.append((knd, tg, res))
            traces.append(seq)
        p_seq, f_seq = traces
        common = min(len(p_seq), len(f_seq))
        idx = 0
        while idx < common and p_seq[idx] == f_seq[idx]:
            idx += 1
        if idx < common:
            first_i = idx
            d_tgt = f_seq[idx][1]
            d_out = f_seq[idx][2]
        elif len(f_seq) > len(p_seq):
            first_i = common
            d_tgt = f_seq[common][1]
            d_out = f_seq[common][2]
        elif len(p_seq) > len(f_seq):
            first_i = common
            d_tgt = p_seq[common][1]
            d_out = "missing"
        else:
            first_i = -1
            d_tgt = "none"
            d_out = "none"
        n_err = 0
        c_err = 0
        for knd, _tg, res in f_seq:
            if knd == "net":
                if res == "timeout" or (u.digits(res) and len(res) <= 4 and int(res) >= 400):
                    n_err += 1
            elif knd == "console" and res == "err":
                c_err += 1
        return {
            "task_id": tid,
            "status": "valid",
            "pass_events": len(p_seq),
            "fail_events": len(f_seq),
            "first_div_idx": first_i,
            "diverged_target": d_tgt,
            "fail_outcome": d_out,
            "fail_net_errors": n_err,
            "fail_console_errors": c_err,
            "diverged": first_i >= 0,
        }

    CHECK_FNS = {
        "sw-qa-fsm-transition-coverage": fn_check_fsm,
        "sw-qa-orphan-test-fixture-prune": fn_check_orp,
        "sw-qa-path-traversal-fuzz-vectors": fn_check_pth,
        "sw-qa-perf-flame-diff-hotspot": fn_check_flm,
        "sw-qa-playwright-trace-flaky-diff": fn_check_pwf,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "gpg_chk": "sw-qa-release-checksum-gpg-verify",
        "chp_par": "sw-qa-release-cherrypick-parity",
        "brk_aud": "sw-qa-release-notes-breaking-audit",
        "rbk_vfy": "sw-qa-rollback-runbook-verify",
        "sfz_crp": "sw-qa-schema-fuzz-corrupt-corpus",
    }

    def fn_check_gpg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        slog = u.str_id(d["sha_log"], 360)
        glog = u.str_id(d["gpg_log"], 360)
        if slog is None or glog is None:
            return u.inv(tid, "bad_input")
        s_lines = slog.split("|")
        g_lines = glog.split("|")
        if not (1 <= len(s_lines) <= 20) or not (1 <= len(g_lines) <= 20):
            return u.inv(tid, "bad_input")
        sha_tbl = {}
        for ln in s_lines:
            s = ln.strip()
            sep = s.find(": ")
            if sep <= 0:
                return u.inv(tid, "bad_input")
            fn = s[:sep].strip()
            st = s[sep + 2:].strip()
            if len(fn) < 1 or len(fn) > 80 or ".." in fn or fn in sha_tbl:
                return u.inv(tid, "bad_input")
            if any(not (c.isascii() and (c.isalnum() or c in "._-")) for c in fn):
                return u.inv(tid, "bad_input")
            if st not in ("OK", "FAILED", "MISSING"):
                return u.inv(tid, "bad_input")
            sha_tbl[fn] = st
        gpg_tbl = {}
        for ln in g_lines:
            ps = [x.strip() for x in ln.strip().split(";")]
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            fn, sg, ks = ps
            if len(fn) < 1 or len(fn) > 80 or ".." in fn or fn in gpg_tbl:
                return u.inv(tid, "bad_input")
            if any(not (c.isascii() and (c.isalnum() or c in "._-")) for c in fn):
                return u.inv(tid, "bad_input")
            if sg not in ("GOODSIG", "BADSIG", "ERRSIG") or ks not in ("VALID", "EXPIRED", "REVOKED"):
                return u.inv(tid, "bad_input")
            gpg_tbl[fn] = (sg, ks)
        s_bad = sorted(k for k, v in sha_tbl.items() if v != "OK")
        g_bad = sorted(k for k in sha_tbl if k not in gpg_tbl or gpg_tbl[k] != ("GOODSIG", "VALID"))
        e_sig = sorted(k for k in gpg_tbl if k not in sha_tbl)
        rev_n = sum(1 for _sg, ks in gpg_tbl.values() if ks == "REVOKED")
        return {
            "task_id": tid,
            "status": "valid",
            "artifact_count": len(sha_tbl),
            "sha_failed": s_bad,
            "gpg_failed": g_bad,
            "extra_sigs": e_sig,
            "revoked_count": rev_n,
            "pub_ok": len(s_bad) == 0 and len(g_bad) == 0 and len(e_sig) == 0 and rev_n == 0,
        }

    def fn_check_chp(tid, d, u):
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
        b = u.int_in(d["blk_n"], 1, 5000)
        m = u.int_in(d["mrg_n"], 0, 5000)
        c = u.int_in(d["cfl_n"], 0, 5000)
        x = u.int_in(d["max_gap"], 0, 5000)
        if any(v is None for v in (b, m, c, x)) or m > b or c > b:
            return u.inv(tid, "bad_input")
        rem = b - m
        pct = rhe(m * 10000, b)
        out = {"task_id": tid, "status": "valid"}
        out["gap_n"] = rem
        out["parity_bps"] = pct
        out["cut_ok"] = (rem <= x) and (c == 0)
        return out

    def fn_check_brk(tid, d, u):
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
        p = u.int_in(d["prs_n"], 1, 5000)
        k = u.int_in(d["doc_n"], 0, 5000)
        j = u.int_in(d["maj_n"], 1, 5000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (p, k, j, m)) or k > p or j > p:
            return u.inv(tid, "bad_input")
        gap = p - k
        rate = rhe(k * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["undoc_n"] = gap
        res["doc_bps"] = rate
        res["notes_ok"] = m <= rate
        return res

    def fn_check_rbk(tid, d, u):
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
        s = u.int_in(d["steps_n"], 1, 500)
        v = u.int_in(d["ver_n"], 0, 500)
        r = u.int_in(d["rto_min"], 1, 1440)
        l = u.int_in(d["sla_min"], 1, 1440)
        if any(x is None for x in (s, v, r, l)) or v > s:
            return u.inv(tid, "bad_input")
        pct = rhe(v * 10000, s)
        df = l - r
        out = {"task_id": tid, "status": "valid"}
        out["ver_bps"] = pct
        out["sla_buf"] = df
        out["ready_ok"] = (v == s) and (l >= r)
        return out

    def fn_check_sfz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["schema_spec"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        items = [p.strip() for p in body.split(";")]
        if len(items) < 1 or len(items) > 15:
            return u.inv(tid, "bad_input")
        defs = {}
        for it in items:
            if not it:
                return u.inv(tid, "bad_input")
            bits = it.split("|")
            if len(bits) != 3:
                return u.inv(tid, "bad_input")
            rd = {}
            for b in bits:
                idx = b.find("=")
                if idx <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = b[:idx].strip(), b[idx + 1:].strip()
                if not kk or not vv or kk in rd:
                    return u.inv(tid, "bad_input")
                rd[kk] = vv
            if set(rd) != {"field", "type", "req"}:
                return u.inv(tid, "bad_input")
            nm, ty, rq = rd["field"], rd["type"], rd["req"]
            if len(nm) > 40 or nm in defs or not (nm[0].isalpha() or nm[0] == "_"):
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c == "_") for c in nm):
                return u.inv(tid, "bad_input")
            if ty not in ("int", "str", "bool") or rq not in ("true", "false"):
                return u.inv(tid, "bad_input")
            defs[nm] = (ty, rq == "true")
        corpus = ["empty_obj", "truncated_eof"]
        r_cnt = 0
        for nm, (ty, req_f) in defs.items():
            corpus.append("wrong_type:" + nm)
            if req_f:
                r_cnt += 1
                corpus.append("missing_req:" + nm)
            if ty == "int":
                corpus.append("int_overflow:" + nm)
            if ty == "str":
                corpus.append("oversize_str:" + nm)
        corpus.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(defs),
            "required_count": r_cnt,
            "vector_count": len(corpus),
            "vectors": corpus,
        }

    CHECK_FNS = {
        "sw-qa-release-checksum-gpg-verify": fn_check_gpg,
        "sw-qa-release-cherrypick-parity": fn_check_chp,
        "sw-qa-release-notes-breaking-audit": fn_check_brk,
        "sw-qa-rollback-runbook-verify": fn_check_rbk,
        "sw-qa-schema-fuzz-corrupt-corpus": fn_check_sfz,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Dependency crypto inventory + release manifest to export-compliance gate": "sw-qa-crypto-export-flag-gate",
  "OSV/npm-audit JSON + source import graph to reachable-CVE priority queue": "sw-qa-cve-reachability-triage",
  "Baseline vs PR SQLite/Postgres query EXPLAIN costs to plan-flip alert": "sw-qa-db-query-plan-regression-gate",
  "SQL up/down migration directory to clean up->down->up idempotency check": "sw-qa-db-rollback-roundtrip-test",
  "vN and vN-1 wire payload schemas to rolling-deploy skew test fixtures": "sw-qa-deser-nminus1-compat-suite",
  "README/docs fenced code blocks (py/rs/ts/json/sh) to syntax-check report": "sw-qa-docs-code-snippet-compile",
  "Date/scheduler utility spec to DST, leap-day & epoch boundary vectors": "sw-qa-dst-leapday-date-vectors",
  "Multi-phase DB migration PRs to expand/backfill/switch/contract order check": "sw-qa-expand-contract-migration-qa",
  "Active feature flags + mutex/dep constraints to valid combo test matrix": "sw-qa-feature-flag-combo-matrix",
  "Numeric math/pricing function spec to NaN, Inf, -0.0 & rounding vectors": "sw-qa-float-ulp-boundary-vectors",
  "State machine JSON spec (states/events/guards) to full edge-cover suite": "sw-qa-fsm-transition-coverage",
  "tests/fixtures tree + test AST file refs to unreferenced fixture list": "sw-qa-orphan-test-fixture-prune",
  "File-path / archive-extractor parser spec to traversal & symlink vectors": "sw-qa-path-traversal-fuzz-vectors",
  "Base vs PR folded CPU/alloc profile stacks to top regression frames": "sw-qa-perf-flame-diff-hotspot",
  "Pass vs fail Playwright trace network & console JSONL to first diverged call": "sw-qa-playwright-trace-flaky-diff",
  "Release dist/ artifacts + SHA256SUMS + .asc verify log to publish gate": "sw-qa-release-checksum-gpg-verify",
  "Release-blocker issue list vs release branch git log to unmerged gap JSON": "sw-qa-release-cherrypick-parity",
  "SemVer major bump PRs + draft release notes to undocumented breaking diff": "sw-qa-release-notes-breaking-audit",
  "Release ticket + deployment artifacts to rollback readiness gate JSON": "sw-qa-rollback-runbook-verify",
  "JSON Schema / Proto descriptor to parser crash-resistance fuzz corpus": "sw-qa-schema-fuzz-corrupt-corpus"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
