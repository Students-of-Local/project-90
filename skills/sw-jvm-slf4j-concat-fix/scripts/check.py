#!/usr/bin/env python3
"""Clean-room independent verifier for sw-jvm-slf4j-concat-fix."""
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
  "sw-jvm-slf4j-concat-fix": "sw-jvm-slf4j-concat-fix",
  "sw-kotlin-bangbang-audit": "sw-kotlin-bangbang-audit",
  "sw-kt-data-class-copy-audit": "sw-kt-data-class-copy-audit",
  "sw-makefile-implicit-rule-audit": "sw-makefile-implicit-rule-audit",
  "sw-nix-flake-input-freshness": "sw-nix-flake-input-freshness",
  "sw-oss-lockfile-license-allowlist": "sw-oss-lockfile-license-allowlist",
  "sw-py-abc-to-protocol-refactor": "sw-py-abc-to-protocol-refactor",
  "sw-py-async-blocking-io-scan": "sw-py-async-blocking-io-scan",
  "sw-py-bare-except-audit": "sw-py-bare-except-audit",
  "sw-py-circular-typecheck-guard": "sw-py-circular-typecheck-guard",
  "sw-py-context-manager-refactor": "sw-py-context-manager-refactor",
  "sw-py-dataclasses-slots-audit": "sw-py-dataclasses-slots-audit",
  "sw-py-dead-private-fn-scan": "sw-py-dead-private-fn-scan",
  "sw-py-deprecation-wrapper-gen": "sw-py-deprecation-wrapper-gen",
  "sw-py-dunder-all-sync": "sw-py-dunder-all-sync",
  "sw-py-import-cycle-finder": "sw-py-import-cycle-finder",
  "sw-py-logging-fstring-to-lazy": "sw-py-logging-fstring-to-lazy",
  "sw-py-mutable-default-fix": "sw-py-mutable-default-fix",
  "sw-py-pathlib-ospath-migrate": "sw-py-pathlib-ospath-migrate",
  "sw-py-pep585-pep604-upgrade": "sw-py-pep585-pep604-upgrade"
}
REQ_FIELDS = {
  "sw-jvm-slf4j-concat-fix": [
    "log_calls",
    "concat_calls",
    "fixed_calls"
  ],
  "sw-kotlin-bangbang-audit": [
    "files",
    "bang_ops",
    "plat_calls",
    "max_bang"
  ],
  "sw-kt-data-class-copy-audit": [
    "classes",
    "var_fields",
    "arr_fields"
  ],
  "sw-makefile-implicit-rule-audit": [
    "targets",
    "phony_miss",
    "race_edges",
    "max_risk"
  ],
  "sw-nix-flake-input-freshness": [
    "inputs",
    "stale_days",
    "max_days",
    "dup_inputs"
  ],
  "sw-oss-lockfile-license-allowlist": [
    "pkgs",
    "unk_cnt",
    "copy_cnt",
    "max_copy"
  ],
  "sw-py-abc-to-protocol-refactor": [
    "abc_cnt",
    "stateful_cnt",
    "methods_tot"
  ],
  "sw-py-async-blocking-io-scan": [
    "async_fns",
    "io_hits",
    "sleep_hits",
    "max_hits"
  ],
  "sw-py-bare-except-audit": [
    "try_blocks",
    "bare_cnt",
    "pass_cnt"
  ],
  "sw-py-circular-typecheck-guard": [
    "cycles",
    "type_only",
    "runtime_cyc"
  ],
  "sw-py-context-manager-refactor": [
    "open_cnt",
    "lock_cnt",
    "with_cnt"
  ],
  "sw-py-dataclasses-slots-audit": [
    "dc_cnt",
    "slotted",
    "mutated"
  ],
  "sw-py-dead-private-fn-scan": [
    "priv_fns",
    "called_fns",
    "avg_loc"
  ],
  "sw-py-deprecation-wrapper-gen": [
    "old_args",
    "new_args",
    "req_args",
    "warn_ver"
  ],
  "sw-py-dunder-all-sync": [
    "pub_syms",
    "listed_syms",
    "stale_syms"
  ],
  "sw-py-import-cycle-finder": [
    "nodes",
    "edges",
    "back_edges",
    "max_cuts"
  ],
  "sw-py-logging-fstring-to-lazy": [
    "log_calls",
    "fstr_calls",
    "extra_keys"
  ],
  "sw-py-mutable-default-fix": [
    "fn_cnt",
    "list_defs",
    "dict_defs"
  ],
  "sw-py-pathlib-ospath-migrate": [
    "os_calls",
    "open_calls",
    "path_calls"
  ],
  "sw-py-pep585-pep604-upgrade": [
    "opt_cnt",
    "col_cnt",
    "mod_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-jvm-slf4j-concat-fix": [
    "concat_calls",
    "fixed_calls",
    "log_calls"
  ],
  "sw-kotlin-bangbang-audit": [
    "bang_ops",
    "files",
    "max_bang",
    "plat_calls"
  ],
  "sw-kt-data-class-copy-audit": [
    "arr_fields",
    "classes",
    "var_fields"
  ],
  "sw-makefile-implicit-rule-audit": [
    "max_risk",
    "phony_miss",
    "race_edges",
    "targets"
  ],
  "sw-nix-flake-input-freshness": [
    "dup_inputs",
    "inputs",
    "max_days",
    "stale_days"
  ],
  "sw-oss-lockfile-license-allowlist": [
    "copy_cnt",
    "max_copy",
    "pkgs",
    "unk_cnt"
  ],
  "sw-py-abc-to-protocol-refactor": [
    "abc_cnt",
    "methods_tot",
    "stateful_cnt"
  ],
  "sw-py-async-blocking-io-scan": [
    "async_fns",
    "io_hits",
    "max_hits",
    "sleep_hits"
  ],
  "sw-py-bare-except-audit": [
    "bare_cnt",
    "pass_cnt",
    "try_blocks"
  ],
  "sw-py-circular-typecheck-guard": [
    "cycles",
    "runtime_cyc",
    "type_only"
  ],
  "sw-py-context-manager-refactor": [
    "lock_cnt",
    "open_cnt",
    "with_cnt"
  ],
  "sw-py-dataclasses-slots-audit": [
    "dc_cnt",
    "mutated",
    "slotted"
  ],
  "sw-py-dead-private-fn-scan": [
    "avg_loc",
    "called_fns",
    "priv_fns"
  ],
  "sw-py-deprecation-wrapper-gen": [
    "new_args",
    "old_args",
    "req_args",
    "warn_ver"
  ],
  "sw-py-dunder-all-sync": [
    "listed_syms",
    "pub_syms",
    "stale_syms"
  ],
  "sw-py-import-cycle-finder": [
    "back_edges",
    "edges",
    "max_cuts",
    "nodes"
  ],
  "sw-py-logging-fstring-to-lazy": [
    "extra_keys",
    "fstr_calls",
    "log_calls"
  ],
  "sw-py-mutable-default-fix": [
    "dict_defs",
    "fn_cnt",
    "list_defs"
  ],
  "sw-py-pathlib-ospath-migrate": [
    "open_calls",
    "os_calls",
    "path_calls"
  ],
  "sw-py-pep585-pep604-upgrade": [
    "col_cnt",
    "mod_cnt",
    "opt_cnt"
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

    def fn_check_slf4j_fix(tid, d, u):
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
        tot = u.int_in(d["log_calls"], 1, 10**7)
        bad = u.int_in(d["concat_calls"], 0, 10**7)
        done = u.int_in(d["fixed_calls"], 0, 10**7)
        if any(x is None for x in (tot, bad, done)):
            return u.inv(tid, "bad_input")
        if bad > tot or done > bad:
            return u.inv(tid, "bad_input")
        left = bad - done
        ratio = rhe(left * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_concat": left,
            "rem_bps": ratio,
            "clean": left <= 0,
        }

    def fn_check_kt_bang(tid, d, u):
        def he(n, q):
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
        f = u.int_in(d["files"], 1, 10**6)
        b = u.int_in(d["bang_ops"], 0, 10**7)
        p = u.int_in(d["plat_calls"], 0, 10**7)
        m = u.int_in(d["max_bang"], 0, 10**7)
        if any(v is None for v in (f, b, p, m)):
            return u.inv(tid, "bad_input")
        tot = p + b
        rate = he(100 * b, f)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_ops": tot,
            "bang_x100": rate,
            "within_cap": not (b > m),
        }

    def fn_check_kt_dcls(tid, d, u):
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
        c = u.int_in(d["classes"], 1, 10**6)
        v = u.int_in(d["var_fields"], 0, 10**7)
        a = u.int_in(d["arr_fields"], 0, 10**7)
        if any(x is None for x in (c, v, a)):
            return u.inv(tid, "bad_input")
        errs = a + v
        per = rhe(errs * 100, c)
        return {
            "task_id": tid,
            "status": "valid",
            "issue_cnt": errs,
            "issue_x100": per,
            "pass_lint": errs <= 0,
        }

    def fn_check_mk_rule(tid, d, u):
        def he(n, q):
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
        t = u.int_in(d["targets"], 1, 10**6)
        p = u.int_in(d["phony_miss"], 0, 10**6)
        r = u.int_in(d["race_edges"], 0, 10**6)
        m = u.int_in(d["max_risk"], 0, 10**7)
        if any(v is None for v in (t, p, r, m)):
            return u.inv(tid, "bad_input")
        sc = r + r + p
        rb = he(sc * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_score": sc,
            "risk_bps": rb,
            "safe": not (sc > m),
        }

    def fn_check_nix_flk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["inputs"], 1, 10000)
        s = u.int_in(d["stale_days"], 0, 10000)
        m = u.int_in(d["max_days"], 1, 3650)
        k_ = u.int_in(d["dup_inputs"], 0, 10000)
        if any(x is None for x in (n, s, m, k_)) or k_ > n:
            return u.inv(tid, "bad_input")
        ov = s - m if s > m else 0
        score = ov + 10 * k_
        ok = (ov == 0) and (k_ == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "over_days": ov,
            "penalty": score,
            "fresh": ok,
        }

    CHECK_FNS = {
        "sw-jvm-slf4j-concat-fix": fn_check_slf4j_fix,
        "sw-kotlin-bangbang-audit": fn_check_kt_bang,
        "sw-kt-data-class-copy-audit": fn_check_kt_dcls,
        "sw-makefile-implicit-rule-audit": fn_check_mk_rule,
        "sw-nix-flake-input-freshness": fn_check_nix_flk,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_oss_lic(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pkgs"], 1, 10**6)
        k = u.int_in(d["unk_cnt"], 0, 10**6)
        c = u.int_in(d["copy_cnt"], 0, 10**6)
        m = u.int_in(d["max_copy"], 0, 10**6)
        if any(x is None for x in (p, k, c, m)) or k + c > p:
            return u.inv(tid, "bad_input")
        bad = c + k
        ok_n = p - bad
        blk = not (k == 0 and c <= m)
        return {
            "task_id": tid,
            "status": "valid",
            "flagged": bad,
            "clean_pkgs": ok_n,
            "blocked": blk,
        }

    def fn_check_py_abc(tid, d, u):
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
        a = u.int_in(d["abc_cnt"], 1, 10**5)
        s = u.int_in(d["stateful_cnt"], 0, 10**5)
        m = u.int_in(d["methods_tot"], 0, 10**7)
        if any(v is None for v in (a, s, m)) or s > a:
            return u.inv(tid, "bad_input")
        cand = a - s
        rate = rhe(10000 * cand, a)
        mean_m = rhe(m, a)
        return {
            "task_id": tid,
            "status": "valid",
            "proto_elig": cand,
            "elig_bps": rate,
            "avg_methods": mean_m,
        }

    def fn_check_py_aio(tid, d, u):
        def he(n, q):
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
        f = u.int_in(d["async_fns"], 1, 10**6)
        i = u.int_in(d["io_hits"], 0, 10**6)
        s = u.int_in(d["sleep_hits"], 0, 10**6)
        m = u.int_in(d["max_hits"], 0, 10**6)
        if any(x is None for x in (f, i, s, m)):
            return u.inv(tid, "bad_input")
        hits = s + i
        ratio = he(hits * 10000, f)
        return {
            "task_id": tid,
            "status": "valid",
            "total_hits": hits,
            "hit_bps": ratio,
            "clean": not (hits > m),
        }

    def fn_check_py_exc(tid, d, u):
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
        t = u.int_in(d["try_blocks"], 1, 10**6)
        b = u.int_in(d["bare_cnt"], 0, 10**6)
        p = u.int_in(d["pass_cnt"], 0, 10**6)
        if any(v is None for v in (t, b, p)):
            return u.inv(tid, "bad_input")
        bad = p + b
        rate = rhe(10000 * bad, t)
        return {
            "task_id": tid,
            "status": "valid",
            "offenders": bad,
            "offender_bps": rate,
            "needs_fix": bad != 0,
        }

    def fn_check_py_cyc(tid, d, u):
        def he(n, q):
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
        c = u.int_in(d["cycles"], 1, 10**5)
        t = u.int_in(d["type_only"], 0, 10**5)
        r = u.int_in(d["runtime_cyc"], 0, 10**5)
        if any(x is None for x in (c, t, r)) or c - t != r:
            return u.inv(tid, "bad_input")
        share = he(t * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "guardable": t,
            "guard_bps": share,
            "all_guardable": r <= 0,
        }

    CHECK_FNS = {
        "sw-oss-lockfile-license-allowlist": fn_check_oss_lic,
        "sw-py-abc-to-protocol-refactor": fn_check_py_abc,
        "sw-py-async-blocking-io-scan": fn_check_py_aio,
        "sw-py-bare-except-audit": fn_check_py_exc,
        "sw-py-circular-typecheck-guard": fn_check_py_cyc,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_py_ctx(tid, d, u):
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
        o = u.int_in(d["open_cnt"], 0, 10**6)
        l = u.int_in(d["lock_cnt"], 0, 10**6)
        w = u.int_in(d["with_cnt"], 1, 10**6)
        if any(x is None for x in (o, l, w)):
            return u.inv(tid, "bad_input")
        raw = l + o
        all_n = w + raw
        cov = rhe(10000 * w, all_n)
        return {
            "task_id": tid,
            "status": "valid",
            "manual_cnt": raw,
            "with_bps": cov,
            "all_managed": raw <= 0,
        }

    def fn_check_py_dc(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["dc_cnt"], 1, 10**5)
        s = u.int_in(d["slotted"], 0, 10**5)
        m = u.int_in(d["mutated"], 0, 10**5)
        if any(v is None for v in (n, s, m)) or s > n or m > n:
            return u.inv(tid, "bad_input")
        need_s = n - s
        can_f = n - m
        rate = he(s * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "add_slots": need_s,
            "freeze_elig": can_f,
            "slot_bps": rate,
        }

    def fn_check_py_dead(tid, d, u):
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
        p = u.int_in(d["priv_fns"], 1, 10**6)
        c = u.int_in(d["called_fns"], 0, 10**6)
        l = u.int_in(d["avg_loc"], 1, 10000)
        if any(x is None for x in (p, c, l)) or c > p:
            return u.inv(tid, "bad_input")
        unused = p - c
        lines = l * unused
        share = rhe(10000 * unused, p)
        return {
            "task_id": tid,
            "status": "valid",
            "dead_fns": unused,
            "dead_loc": lines,
            "dead_bps": share,
        }

    def fn_check_py_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["old_args"], 0, 200)
        n = u.int_in(d["new_args"], 0, 200)
        r = u.int_in(d["req_args"], 0, 200)
        w = u.int_in(d["warn_ver"], 1, 1000)
        if any(v is None for v in (o, n, r, w)) or r > n:
            return u.inv(tid, "bad_input")
        inc = n - o if n > o else 0
        dec = o - n if o > n else 0
        return {
            "task_id": tid,
            "status": "valid",
            "added_args": inc,
            "removed_args": dec,
            "compat_shim": not (r > o),
            "sunset_ver": w + 2,
        }

    def fn_check_py_all(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pub_syms"], 1, 10**5)
        l = u.int_in(d["listed_syms"], 0, 10**5)
        s = u.int_in(d["stale_syms"], 0, 10**5)
        if any(x is None for x in (p, l, s)):
            return u.inv(tid, "bad_input")
        if s > l or (l - s) > p:
            return u.inv(tid, "bad_input")
        kept = l - s
        gap = p - kept
        return {
            "task_id": tid,
            "status": "valid",
            "valid_listed": kept,
            "missing_syms": gap,
            "in_sync": (gap + s) == 0,
        }

    CHECK_FNS = {
        "sw-py-context-manager-refactor": fn_check_py_ctx,
        "sw-py-dataclasses-slots-audit": fn_check_py_dc,
        "sw-py-dead-private-fn-scan": fn_check_py_dead,
        "sw-py-deprecation-wrapper-gen": fn_check_py_dep,
        "sw-py-dunder-all-sync": fn_check_py_all,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_py_imp(tid, d, u):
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
        n = u.int_in(d["nodes"], 1, 10**5)
        e = u.int_in(d["edges"], 1, 10**6)
        b = u.int_in(d["back_edges"], 0, 10**6)
        m = u.int_in(d["max_cuts"], 0, 10**5)
        if any(x is None for x in (n, e, b, m)) or b > e:
            return u.inv(tid, "bad_input")
        keep = e - b
        rate = rhe(10000 * b, e)
        return {
            "task_id": tid,
            "status": "valid",
            "dag_edges": keep,
            "back_bps": rate,
            "cut_ok": not (b > m),
        }

    def fn_check_py_log(tid, d, u):
        def he(n, q):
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
        l = u.int_in(d["log_calls"], 1, 10**6)
        f = u.int_in(d["fstr_calls"], 0, 10**6)
        e = u.int_in(d["extra_keys"], 0, 1000)
        if any(v is None for v in (l, f, e)) or f > l:
            return u.inv(tid, "bad_input")
        good = l - f
        pct = he(good * 10000, l)
        allocs = e * f
        return {
            "task_id": tid,
            "status": "valid",
            "lazy_calls": good,
            "lazy_bps": pct,
            "save_allocs": allocs,
            "clean": f <= 0,
        }

    def fn_check_py_mut(tid, d, u):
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
        f = u.int_in(d["fn_cnt"], 1, 10**6)
        l = u.int_in(d["list_defs"], 0, 10**6)
        k = u.int_in(d["dict_defs"], 0, 10**6)
        if any(x is None for x in (f, l, k)):
            return u.inv(tid, "bad_input")
        errs = k + l
        rate = rhe(10000 * errs, f)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_defs": errs,
            "bad_bps": rate,
            "safe": errs <= 0,
        }

    def fn_check_py_pth(tid, d, u):
        def he(n, q):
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
        o = u.int_in(d["os_calls"], 0, 10**6)
        p = u.int_in(d["open_calls"], 0, 10**6)
        q = u.int_in(d["path_calls"], 1, 10**6)
        if any(v is None for v in (o, p, q)):
            return u.inv(tid, "bad_input")
        old = p + o
        all_c = q + old
        ratio = he(10000 * q, all_c)
        return {
            "task_id": tid,
            "status": "valid",
            "legacy_cnt": old,
            "migrated_bps": ratio,
            "all_pathlib": old <= 0,
        }

    def fn_check_py_pep(tid, d, u):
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
        o = u.int_in(d["opt_cnt"], 0, 10**6)
        c = u.int_in(d["col_cnt"], 0, 10**6)
        m = u.int_in(d["mod_cnt"], 1, 10**5)
        if any(x is None for x in (o, c, m)):
            return u.inv(tid, "bad_input")
        tot = c + o
        avg = rhe(100 * tot, m)
        return {
            "task_id": tid,
            "status": "valid",
            "upgrades": tot,
            "per_mod_x100": avg,
            "modern": tot <= 0,
        }

    CHECK_FNS = {
        "sw-py-import-cycle-finder": fn_check_py_imp,
        "sw-py-logging-fstring-to-lazy": fn_check_py_log,
        "sw-py-mutable-default-fix": fn_check_py_mut,
        "sw-py-pathlib-ospath-migrate": fn_check_py_pth,
        "sw-py-pep585-pep604-upgrade": fn_check_py_pep,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Java/Kotlin logger string-concatenation calls to parameterized {} fix": "sw-jvm-slf4j-concat-fix",
  "Kotlin source tree to !! non-null assertion & platform-type audit": "sw-kotlin-bangbang-audit",
  "Kotlin data class definitions to mutable var & exposed array-field lint": "sw-kt-data-class-copy-audit",
  "GNU Makefile targets & recipes to missing .DELETE_ON_ERROR & race audit": "sw-makefile-implicit-rule-audit",
  "flake.nix inputs + flake.lock JSON to pinned rev & follows audit": "sw-nix-flake-input-freshness",
  "npm/Cargo/uv dependency metadata to unknown & copyleft license gate": "sw-oss-lockfile-license-allowlist",
  "Pure-abstract Python ABC classes to structural typing.Protocol defs": "sw-py-abc-to-protocol-refactor",
  "Python async def AST to synchronous blocking-call offender report": "sw-py-async-blocking-io-scan",
  "Python AST try/except blocks to bare-except & swallowed-error audit": "sw-py-bare-except-audit",
  "Python type-only import cycle report to TYPE_CHECKING + annotations fix": "sw-py-circular-typecheck-guard",
  "Manual open()/lock.acquire() + try/finally blocks to Python with stmt": "sw-py-context-manager-refactor",
  "Python @dataclass definitions to slots=True & frozen=True eligibility": "sw-py-dataclasses-slots-audit",
  "Python repo call-graph AST to unreferenced private helper report": "sw-py-dead-private-fn-scan",
  "Old vs new Python function signatures to @deprecated shim module": "sw-py-deprecation-wrapper-gen",
  "Python module public AST symbols to exact sorted __all__ list": "sw-py-dunder-all-sync",
  "Python package import AST graph to minimal edge-cut cycle breaker": "sw-py-import-cycle-finder",
  "Python logger.info(f'...') AST calls to lazy %s + extra={} formatting": "sw-py-logging-fstring-to-lazy",
  "Python module AST to mutable-default-arg detection & None-guard fix": "sw-py-mutable-default-fix",
  "Legacy os.path / open() Python AST to idiomatic pathlib.Path patch": "sw-py-pathlib-ospath-migrate",
  "Legacy typing.Optional/List Python AST to PEP 585/604 syntax": "sw-py-pep585-pep604-upgrade"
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
