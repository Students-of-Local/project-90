#!/usr/bin/env python3
"""Deterministic renderer for sw-jvm-slf4j-concat-fix."""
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

    def fn_render_slf4j_fix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["log_calls"], 1, 10**7)
        cc = u.int_in(d["concat_calls"], 0, 10**7)
        fc = u.int_in(d["fixed_calls"], 0, 10**7)
        if None in (lc, cc, fc) or cc > lc or fc > cc:
            return u.inv(tid, "bad_input")
        rem = cc - fc
        bps = u.div_he(rem * 10000, lc)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_concat": rem,
            "rem_bps": bps,
            "clean": rem == 0,
        }

    def fn_render_kt_bang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 10**6)
        bo = u.int_in(d["bang_ops"], 0, 10**7)
        pc = u.int_in(d["plat_calls"], 0, 10**7)
        mb = u.int_in(d["max_bang"], 0, 10**7)
        if None in (fl, bo, pc, mb):
            return u.inv(tid, "bad_input")
        risk = bo + pc
        density = u.div_he(bo * 100, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_ops": risk,
            "bang_x100": density,
            "within_cap": bo <= mb,
        }

    def fn_render_kt_dcls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["classes"], 1, 10**6)
        vf = u.int_in(d["var_fields"], 0, 10**7)
        af = u.int_in(d["arr_fields"], 0, 10**7)
        if None in (cl, vf, af):
            return u.inv(tid, "bad_input")
        tot = vf + af
        avg = u.div_he(tot * 100, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "issue_cnt": tot,
            "issue_x100": avg,
            "pass_lint": tot == 0,
        }

    def fn_render_mk_rule(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tg = u.int_in(d["targets"], 1, 10**6)
        pm = u.int_in(d["phony_miss"], 0, 10**6)
        re_ = u.int_in(d["race_edges"], 0, 10**6)
        mr = u.int_in(d["max_risk"], 0, 10**7)
        if None in (tg, pm, re_, mr):
            return u.inv(tid, "bad_input")
        risk = pm + re_ * 2
        bps = u.div_he(risk * 10000, tg)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_score": risk,
            "risk_bps": bps,
            "safe": risk <= mr,
        }

    def fn_render_nix_flk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        inp = u.int_in(d["inputs"], 1, 10000)
        sd = u.int_in(d["stale_days"], 0, 10000)
        md = u.int_in(d["max_days"], 1, 3650)
        di = u.int_in(d["dup_inputs"], 0, 10000)
        if None in (inp, sd, md, di) or di > inp:
            return u.inv(tid, "bad_input")
        over = max(0, sd - md)
        pen = over + di * 10
        return {
            "task_id": tid,
            "status": "valid",
            "over_days": over,
            "penalty": pen,
            "fresh": sd <= md and di == 0,
        }

    RENDER_FNS = {
        "sw-jvm-slf4j-concat-fix": fn_render_slf4j_fix,
        "sw-kotlin-bangbang-audit": fn_render_kt_bang,
        "sw-kt-data-class-copy-audit": fn_render_kt_dcls,
        "sw-makefile-implicit-rule-audit": fn_render_mk_rule,
        "sw-nix-flake-input-freshness": fn_render_nix_flk,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_oss_lic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkgs"], 1, 10**6)
        uk = u.int_in(d["unk_cnt"], 0, 10**6)
        cp = u.int_in(d["copy_cnt"], 0, 10**6)
        mc = u.int_in(d["max_copy"], 0, 10**6)
        if None in (pk, uk, cp, mc) or uk + cp > pk:
            return u.inv(tid, "bad_input")
        flagged = uk + cp
        clean = pk - flagged
        return {
            "task_id": tid,
            "status": "valid",
            "flagged": flagged,
            "clean_pkgs": clean,
            "blocked": uk > 0 or cp > mc,
        }

    def fn_render_py_abc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["abc_cnt"], 1, 10**5)
        sc = u.int_in(d["stateful_cnt"], 0, 10**5)
        mt = u.int_in(d["methods_tot"], 0, 10**7)
        if None in (ac, sc, mt) or sc > ac:
            return u.inv(tid, "bad_input")
        elig = ac - sc
        ebps = u.div_he(elig * 10000, ac)
        avgm = u.div_he(mt, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "proto_elig": elig,
            "elig_bps": ebps,
            "avg_methods": avgm,
        }

    def fn_render_py_aio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        af = u.int_in(d["async_fns"], 1, 10**6)
        ih = u.int_in(d["io_hits"], 0, 10**6)
        sh = u.int_in(d["sleep_hits"], 0, 10**6)
        mh = u.int_in(d["max_hits"], 0, 10**6)
        if None in (af, ih, sh, mh):
            return u.inv(tid, "bad_input")
        tot = ih + sh
        bps = u.div_he(tot * 10000, af)
        return {
            "task_id": tid,
            "status": "valid",
            "total_hits": tot,
            "hit_bps": bps,
            "clean": tot <= mh,
        }

    def fn_render_py_exc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["try_blocks"], 1, 10**6)
        bc = u.int_in(d["bare_cnt"], 0, 10**6)
        pc = u.int_in(d["pass_cnt"], 0, 10**6)
        if None in (tb, bc, pc):
            return u.inv(tid, "bad_input")
        off = bc + pc
        bps = u.div_he(off * 10000, tb)
        return {
            "task_id": tid,
            "status": "valid",
            "offenders": off,
            "offender_bps": bps,
            "needs_fix": off > 0,
        }

    def fn_render_py_cyc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cy = u.int_in(d["cycles"], 1, 10**5)
        to = u.int_in(d["type_only"], 0, 10**5)
        rc = u.int_in(d["runtime_cyc"], 0, 10**5)
        if None in (cy, to, rc) or to + rc != cy:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(to * 10000, cy)
        return {
            "task_id": tid,
            "status": "valid",
            "guardable": to,
            "guard_bps": gbps,
            "all_guardable": rc == 0,
        }

    RENDER_FNS = {
        "sw-oss-lockfile-license-allowlist": fn_render_oss_lic,
        "sw-py-abc-to-protocol-refactor": fn_render_py_abc,
        "sw-py-async-blocking-io-scan": fn_render_py_aio,
        "sw-py-bare-except-audit": fn_render_py_exc,
        "sw-py-circular-typecheck-guard": fn_render_py_cyc,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_py_ctx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["open_cnt"], 0, 10**6)
        lc = u.int_in(d["lock_cnt"], 0, 10**6)
        wc = u.int_in(d["with_cnt"], 1, 10**6)
        if None in (oc, lc, wc):
            return u.inv(tid, "bad_input")
        man = oc + lc
        tot = man + wc
        wbps = u.div_he(wc * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "manual_cnt": man,
            "with_bps": wbps,
            "all_managed": man == 0,
        }

    def fn_render_py_dc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dc_cnt"], 1, 10**5)
        sl = u.int_in(d["slotted"], 0, 10**5)
        mu = u.int_in(d["mutated"], 0, 10**5)
        if None in (dc, sl, mu) or sl > dc or mu > dc:
            return u.inv(tid, "bad_input")
        add_sl = dc - sl
        frz = dc - mu
        sbps = u.div_he(sl * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "add_slots": add_sl,
            "freeze_elig": frz,
            "slot_bps": sbps,
        }

    def fn_render_py_dead(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pf = u.int_in(d["priv_fns"], 1, 10**6)
        cf = u.int_in(d["called_fns"], 0, 10**6)
        al = u.int_in(d["avg_loc"], 1, 10000)
        if None in (pf, cf, al) or cf > pf:
            return u.inv(tid, "bad_input")
        dead = pf - cf
        loc = dead * al
        dbps = u.div_he(dead * 10000, pf)
        return {
            "task_id": tid,
            "status": "valid",
            "dead_fns": dead,
            "dead_loc": loc,
            "dead_bps": dbps,
        }

    def fn_render_py_dep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oa = u.int_in(d["old_args"], 0, 200)
        na = u.int_in(d["new_args"], 0, 200)
        ra = u.int_in(d["req_args"], 0, 200)
        wv = u.int_in(d["warn_ver"], 1, 1000)
        if None in (oa, na, ra, wv) or ra > na:
            return u.inv(tid, "bad_input")
        added = max(0, na - oa)
        rem = max(0, oa - na)
        return {
            "task_id": tid,
            "status": "valid",
            "added_args": added,
            "removed_args": rem,
            "compat_shim": ra <= oa,
            "sunset_ver": wv + 2,
        }

    def fn_render_py_all(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ps = u.int_in(d["pub_syms"], 1, 10**5)
        ls = u.int_in(d["listed_syms"], 0, 10**5)
        ss = u.int_in(d["stale_syms"], 0, 10**5)
        if None in (ps, ls, ss) or ss > ls or ls - ss > ps:
            return u.inv(tid, "bad_input")
        valid = ls - ss
        missing = ps - valid
        return {
            "task_id": tid,
            "status": "valid",
            "valid_listed": valid,
            "missing_syms": missing,
            "in_sync": missing == 0 and ss == 0,
        }

    RENDER_FNS = {
        "sw-py-context-manager-refactor": fn_render_py_ctx,
        "sw-py-dataclasses-slots-audit": fn_render_py_dc,
        "sw-py-dead-private-fn-scan": fn_render_py_dead,
        "sw-py-deprecation-wrapper-gen": fn_render_py_dep,
        "sw-py-dunder-all-sync": fn_render_py_all,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_py_imp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["nodes"], 1, 10**5)
        ed = u.int_in(d["edges"], 1, 10**6)
        be = u.int_in(d["back_edges"], 0, 10**6)
        mc = u.int_in(d["max_cuts"], 0, 10**5)
        if None in (nd, ed, be, mc) or be > ed:
            return u.inv(tid, "bad_input")
        dag_e = ed - be
        bps = u.div_he(be * 10000, ed)
        return {
            "task_id": tid,
            "status": "valid",
            "dag_edges": dag_e,
            "back_bps": bps,
            "cut_ok": be <= mc,
        }

    def fn_render_py_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["log_calls"], 1, 10**6)
        fc = u.int_in(d["fstr_calls"], 0, 10**6)
        ek = u.int_in(d["extra_keys"], 0, 1000)
        if None in (lc, fc, ek) or fc > lc:
            return u.inv(tid, "bad_input")
        lazy = lc - fc
        lbps = u.div_he(lazy * 10000, lc)
        return {
            "task_id": tid,
            "status": "valid",
            "lazy_calls": lazy,
            "lazy_bps": lbps,
            "save_allocs": fc * ek,
            "clean": fc == 0,
        }

    def fn_render_py_mut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["fn_cnt"], 1, 10**6)
        ld = u.int_in(d["list_defs"], 0, 10**6)
        dd = u.int_in(d["dict_defs"], 0, 10**6)
        if None in (fn, ld, dd):
            return u.inv(tid, "bad_input")
        bad = ld + dd
        bps = u.div_he(bad * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_defs": bad,
            "bad_bps": bps,
            "safe": bad == 0,
        }

    def fn_render_py_pth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["os_calls"], 0, 10**6)
        op = u.int_in(d["open_calls"], 0, 10**6)
        pc = u.int_in(d["path_calls"], 1, 10**6)
        if None in (oc, op, pc):
            return u.inv(tid, "bad_input")
        leg = oc + op
        tot = leg + pc
        mbps = u.div_he(pc * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "legacy_cnt": leg,
            "migrated_bps": mbps,
            "all_pathlib": leg == 0,
        }

    def fn_render_py_pep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["opt_cnt"], 0, 10**6)
        cc = u.int_in(d["col_cnt"], 0, 10**6)
        mc = u.int_in(d["mod_cnt"], 1, 10**5)
        if None in (oc, cc, mc):
            return u.inv(tid, "bad_input")
        upg = oc + cc
        pm = u.div_he(upg * 100, mc)
        return {
            "task_id": tid,
            "status": "valid",
            "upgrades": upg,
            "per_mod_x100": pm,
            "modern": upg == 0,
        }

    RENDER_FNS = {
        "sw-py-import-cycle-finder": fn_render_py_imp,
        "sw-py-logging-fstring-to-lazy": fn_render_py_log,
        "sw-py-mutable-default-fix": fn_render_py_mut,
        "sw-py-pathlib-ospath-migrate": fn_render_py_pth,
        "sw-py-pep585-pep604-upgrade": fn_render_py_pep,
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
