#!/usr/bin/env python3
"""Clean-room independent verifier for sw-py-pydantic-v1-to-v2."""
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
  "sw-py-pydantic-v1-to-v2": "sw-py-pydantic-v1-to-v2",
  "sw-py-pytest-fixture-scope-audit": "sw-py-pytest-fixture-scope-audit",
  "sw-py-req-vs-lock-hash-audit": "sw-py-req-vs-lock-hash-audit",
  "sw-py-sql-string-to-query-const": "sw-py-sql-string-to-query-const",
  "sw-py-star-import-expand": "sw-py-star-import-expand",
  "sw-py-tox-pyproject-matrix-sync": "sw-py-tox-pyproject-matrix-sync",
  "sw-regex-redos-safety-scan": "sw-regex-redos-safety-scan",
  "sw-runtime-pin-files-sync": "sw-runtime-pin-files-sync",
  "sw-rust-buildrs-rerun-check": "sw-rust-buildrs-rerun-check",
  "sw-rust-cargo-lock-dup-audit": "sw-rust-cargo-lock-dup-audit",
  "sw-rust-doc-intralink-audit": "sw-rust-doc-intralink-audit",
  "sw-rust-edition-2024-idioms": "sw-rust-edition-2024-idioms",
  "sw-rust-feature-flag-unify": "sw-rust-feature-flag-unify",
  "sw-rust-lib-unwrap-audit": "sw-rust-lib-unwrap-audit",
  "sw-rust-msrv-toolchain-sync": "sw-rust-msrv-toolchain-sync",
  "sw-rust-public-api-must-use": "sw-rust-public-api-must-use",
  "sw-rust-serde-default-rename-audit": "sw-rust-serde-default-rename-audit",
  "sw-rust-unsafe-safety-comment": "sw-rust-unsafe-safety-comment",
  "sw-sbom-cyclonedx-lock-parity": "sw-sbom-cyclonedx-lock-parity",
  "sw-spdx-license-compat-matrix": "sw-spdx-license-compat-matrix"
}
REQ_FIELDS = {
  "sw-py-pydantic-v1-to-v2": [
    "src"
  ],
  "sw-py-pytest-fixture-scope-audit": [
    "conftest",
    "tests"
  ],
  "sw-py-req-vs-lock-hash-audit": [
    "pkgs",
    "unpinned",
    "no_hash"
  ],
  "sw-py-sql-string-to-query-const": [
    "py_src"
  ],
  "sw-py-star-import-expand": [
    "mod_name",
    "exports",
    "src"
  ],
  "sw-py-tox-pyproject-matrix-sync": [
    "pyproject",
    "tox_envlist"
  ],
  "sw-regex-redos-safety-scan": [
    "patterns"
  ],
  "sw-runtime-pin-files-sync": [
    "tool_versions",
    "mise_toml",
    "dot_files"
  ],
  "sw-rust-buildrs-rerun-check": [
    "reads",
    "env_look",
    "rerun_emit"
  ],
  "sw-rust-cargo-lock-dup-audit": [
    "crates",
    "dup_crates",
    "extra_vers",
    "max_dups"
  ],
  "sw-rust-doc-intralink-audit": [
    "links",
    "broken",
    "pub_items"
  ],
  "sw-rust-edition-2024-idioms": [
    "rs_src"
  ],
  "sw-rust-feature-flag-unify": [
    "features"
  ],
  "sw-rust-lib-unwrap-audit": [
    "rs_src"
  ],
  "sw-rust-msrv-toolchain-sync": [
    "cargo_toml",
    "toolchain_toml",
    "ci_yaml"
  ],
  "sw-rust-public-api-must-use": [
    "pub_fns",
    "miss_must",
    "miss_nonex"
  ],
  "sw-rust-serde-default-rename-audit": [
    "structs",
    "case_err",
    "flat_err"
  ],
  "sw-rust-unsafe-safety-comment": [
    "unsafe_blk",
    "with_doc",
    "impl_unsf"
  ],
  "sw-sbom-cyclonedx-lock-parity": [
    "lock_pkgs",
    "sbom_purls"
  ],
  "sw-spdx-license-compat-matrix": [
    "deps",
    "compat_cnt",
    "conflict_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-py-pydantic-v1-to-v2": [
    "src"
  ],
  "sw-py-pytest-fixture-scope-audit": [
    "conftest",
    "tests"
  ],
  "sw-py-req-vs-lock-hash-audit": [
    "no_hash",
    "pkgs",
    "unpinned"
  ],
  "sw-py-sql-string-to-query-const": [
    "py_src"
  ],
  "sw-py-star-import-expand": [
    "exports",
    "mod_name",
    "src"
  ],
  "sw-py-tox-pyproject-matrix-sync": [
    "pyproject",
    "tox_envlist"
  ],
  "sw-regex-redos-safety-scan": [
    "patterns"
  ],
  "sw-runtime-pin-files-sync": [
    "dot_files",
    "mise_toml",
    "tool_versions"
  ],
  "sw-rust-buildrs-rerun-check": [
    "env_look",
    "reads",
    "rerun_emit"
  ],
  "sw-rust-cargo-lock-dup-audit": [
    "crates",
    "dup_crates",
    "extra_vers",
    "max_dups"
  ],
  "sw-rust-doc-intralink-audit": [
    "broken",
    "links",
    "pub_items"
  ],
  "sw-rust-edition-2024-idioms": [
    "rs_src"
  ],
  "sw-rust-feature-flag-unify": [
    "features"
  ],
  "sw-rust-lib-unwrap-audit": [
    "rs_src"
  ],
  "sw-rust-msrv-toolchain-sync": [
    "cargo_toml",
    "ci_yaml",
    "toolchain_toml"
  ],
  "sw-rust-public-api-must-use": [
    "miss_must",
    "miss_nonex",
    "pub_fns"
  ],
  "sw-rust-serde-default-rename-audit": [
    "case_err",
    "flat_err",
    "structs"
  ],
  "sw-rust-unsafe-safety-comment": [
    "impl_unsf",
    "unsafe_blk",
    "with_doc"
  ],
  "sw-sbom-cyclonedx-lock-parity": [
    "lock_pkgs",
    "sbom_purls"
  ],
  "sw-spdx-license-compat-matrix": [
    "compat_cnt",
    "conflict_cnt",
    "deps"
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
        "pyd_v2": "sw-py-pydantic-v1-to-v2",
        "pyt_fix": "sw-py-pytest-fixture-scope-audit",
        "py_lock": "sw-py-req-vs-lock-hash-audit",
        "py_sql": "sw-py-sql-string-to-query-const",
        "py_star": "sw-py-star-import-expand",
    }

    def fn_check_pyd_v2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("|") if s.strip()]
        has_bm = False
        for s in segs:
            if s[:6] == "class " and "BaseModel" in s:
                has_bm = True
                break
        if not segs or not has_bm:
            return u.inv(tid, "bad_input")
        cmap = (
            ("orm_mode=True", "from_attributes=True"),
            ("allow_mutation=False", "frozen=True"),
            ("anystr_strip_whitespace=True", "str_strip_whitespace=True"),
            ("allow_population_by_field_name=True", "populate_by_name=True"),
            ("extra='forbid'", "extra='forbid'"),
        )
        mmap = (
            (".dict(", ".model_dump("),
            (".json(", ".model_dump_json("),
            (".parse_obj(", ".model_validate("),
            (".schema(", ".model_json_schema("),
            (".copy(", ".model_copy("),
        )
        cfg_mode = False
        ce = []
        vr = 0
        mr = 0
        edits = []
        for s in segs:
            if s[:12] == "class Config":
                cfg_mode = True
                continue
            if cfg_mode and (s[0] in ("@", ".") or s[:4] == "def " or s[:6] == "class "):
                cfg_mode = False
            if cfg_mode:
                ns = "".join(c for c in s if c != " ")
                for k_c, v_c in cmap:
                    if ns == k_c:
                        ce.append(v_c)
                        break
            if s[:11] == "@validator(":
                vr += 1
                edits.append("@field_validator(" + s[11:])
            elif s[:15] == "@root_validator":
                vr += 1
                edits.append("@model_validator(mode='after')")
            for om, nm in mmap:
                if om in s:
                    mr += 1
                    edits.append(om + "->" + nm)
        if ce:
            edits = ["model_config=ConfigDict(" + ",".join(ce) + ")"] + edits
        return {
            "task_id": tid,
            "status": "valid",
            "config_entries": ce,
            "validator_rewrites": vr,
            "method_rewrites": mr,
            "v2_patch": edits,
            "ready_v2": (len(ce) + vr + mr) == 0,
        }

    def fn_check_pyt_fix(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c_raw = u.str_id(d["conftest"], 220)
        t_raw = u.str_id(d["tests"], 220)
        if c_raw is None or t_raw is None:
            return u.inv(tid, "bad_input")
        order = ("function", "class", "module", "package", "session")
        f_scope = {}
        f_deps = {}
        for item in c_raw.split("|"):
            s = item.strip()
            eq = s.find("=")
            lp = s.find("(")
            if eq <= 0 or lp <= eq or not s.endswith(")"):
                return u.inv(tid, "bad_input")
            nm = s[:eq].strip()
            sc = s[eq + 1:lp].strip()
            if not nm or nm in f_scope or sc not in order:
                return u.inv(tid, "bad_input")
            body = s[lp + 1:-1].strip()
            f_scope[nm] = order.index(sc)
            f_deps[nm] = [p.strip() for p in body.split(",") if p.strip()] if body else []
        if not f_scope:
            return u.inv(tid, "bad_input")
        roots = set()
        for t in t_raw.split("|"):
            ts = t.strip()
            lp = ts.find("(")
            if lp <= 0 or not ts.endswith(")"):
                return u.inv(tid, "bad_input")
            if not ts[:lp].strip():
                return u.inv(tid, "bad_input")
            inner = ts[lp + 1:-1].strip()
            if inner:
                for arg in inner.split(","):
                    if arg.strip():
                        roots.add(arg.strip())
        reach = set()
        queue = [r for r in roots if r in f_scope]
        idx = 0
        while idx < len(queue):
            k = queue[idx]
            idx += 1
            if k in reach:
                continue
            reach.add(k)
            for dp in f_deps[k]:
                if dp in f_scope and dp not in reach:
                    queue.append(dp)
        bad_scope = []
        bad_ref = []
        for k in f_scope:
            for dp in f_deps[k]:
                if dp not in f_scope:
                    bad_ref.append(k + "->" + dp)
                elif f_scope[k] > f_scope[dp]:
                    bad_scope.append(k + ">" + dp)
        un = sorted(k for k in f_scope if k not in reach)
        bad_scope.sort()
        bad_ref.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "fixture_count": len(f_scope),
            "unused_fixtures": un,
            "scope_mismatches": bad_scope,
            "unknown_deps": bad_ref,
            "clean": len(un) == 0 and len(bad_scope) == 0 and len(bad_ref) == 0,
        }

    def fn_check_py_lock(tid, d, u):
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
        p = u.int_in(d["pkgs"], 1, 10**6)
        r = u.int_in(d["unpinned"], 0, 10**6)
        h = u.int_in(d["no_hash"], 0, 10**6)
        if any(x is None for x in (p, r, h)) or r > p or h > p:
            return u.inv(tid, "bad_input")
        bad = h + r
        ratio = he(10000 * bad, p)
        return {
            "task_id": tid,
            "status": "valid",
            "risky_cnt": bad,
            "risk_bps": ratio,
            "locked": bad <= 0,
        }

    def fn_check_py_sql(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["py_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in raw.split("|") if p.strip()]
        if not parts:
            return u.inv(tid, "bad_input")
        fn_now = ""
        fnames = []
        cnames = []
        params = 0
        bad_i = 0
        for s in parts:
            if s[:4] == "def " and "(" in s:
                fn_now = s[4:s.index("(")].strip()
                if not fn_now or not all(ch.isalnum() or ch == "_" for ch in fn_now):
                    return u.inv(tid, "bad_input")
            elif s[:4] == "sql=" and fn_now:
                body = s[4:].strip()
                if body[:2] == "f'" or ".format(" in body or " + " in body:
                    bad_i += 1
                up = body.upper()
                if not ("SELECT " in up or "INSERT " in up or "UPDATE " in up or "DELETE " in up):
                    return u.inv(tid, "bad_input")
                fnames.append(fn_now + ".sql")
                cnames.append(fn_now.upper() + "_SQL")
                params += body.count("%s") + body.count("?")
                n = len(body)
                j = 0
                while j < n:
                    ch = body[j]
                    if ch == ":" and j + 1 < n and (body[j + 1].isalpha() or body[j + 1] == "_"):
                        params += 1
                        j += 2
                        while j < n and (body[j].isalnum() or body[j] == "_"):
                            j += 1
                    elif ch == "$" and j + 1 < n and "0" <= body[j + 1] <= "9":
                        params += 1
                        j += 2
                        while j < n and "0" <= body[j] <= "9":
                            j += 1
                    else:
                        j += 1
            else:
                return u.inv(tid, "bad_input")
        if not fnames:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": len(fnames),
            "loader_names": fnames,
            "const_names": cnames,
            "param_count": params,
            "unsafe_interp": bad_i,
            "extract_ok": bad_i == 0,
        }

    def fn_check_py_star(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        mn = u.str_id(d["mod_name"], 60)
        ex = u.str_id(d["exports"], 200)
        sc = u.str_id(d["src"], 220)
        if any(x is None for x in (mn, ex, sc)):
            return u.inv(tid, "bad_input")
        if not all(c.isalnum() or c in "._" for c in mn):
            return u.inv(tid, "bad_input")
        exp_set = set()
        for seg in ex.split(","):
            sym = seg.strip()
            if not sym or sym in exp_set or not all(c.isalnum() or c == "_" for c in sym):
                return u.inv(tid, "bad_input")
            exp_set.add(sym)
        if not exp_set:
            return u.inv(tid, "bad_input")
        needle = "from " + mn + " import *"
        lns = [x.strip() for x in sc.split("|") if x.strip()]
        if needle not in lns:
            return u.inv(tid, "bad_input")
        ids = set()
        for ln in lns:
            if ln == needle:
                continue
            h = ln.find("#")
            body = ln[:h] if h >= 0 else ln
            in_sq = False
            buf = []
            for c in body:
                if c == "'":
                    if buf:
                        w = "".join(buf)
                        if not ("0" <= w[0] <= "9"):
                            ids.add(w)
                        buf = []
                    in_sq = not in_sq
                elif not in_sq and (c.isalnum() or c == "_"):
                    buf.append(c)
                else:
                    if buf:
                        w = "".join(buf)
                        if not ("0" <= w[0] <= "9"):
                            ids.add(w)
                        buf = []
            if buf:
                w = "".join(buf)
                if not ("0" <= w[0] <= "9"):
                    ids.add(w)
        u_syms = sorted(exp_set & ids)
        r_syms = sorted(exp_set - ids)
        out_imp = ("from " + mn + " import " + ", ".join(u_syms)) if u_syms else ""
        return {
            "task_id": tid,
            "status": "valid",
            "used_symbols": u_syms,
            "unused_exports": r_syms,
            "explicit_import": out_imp,
            "used_count": len(u_syms),
            "expanded_ok": len(u_syms) > 0,
        }

    CHECK_FNS = {
        "sw-py-pydantic-v1-to-v2": fn_check_pyd_v2,
        "sw-py-pytest-fixture-scope-audit": fn_check_pyt_fix,
        "sw-py-req-vs-lock-hash-audit": fn_check_py_lock,
        "sw-py-sql-string-to-query-const": fn_check_py_sql,
        "sw-py-star-import-expand": fn_check_py_star,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "py_tox": "sw-py-tox-pyproject-matrix-sync",
        "re_dos": "sw-regex-redos-safety-scan",
        "rt_pin": "sw-runtime-pin-files-sync",
        "rs_bld": "sw-rust-buildrs-rerun-check",
        "rs_dup": "sw-rust-cargo-lock-dup-audit",
    }

    def fn_check_py_tox(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p_str = u.str_id(d["pyproject"], 120)
        t_str = u.str_id(d["tox_envlist"], 120)
        if p_str is None or t_str is None:
            return u.inv(tid, "bad_input")
        prefix = "requires-python="
        if p_str[:len(prefix)] != prefix:
            return u.inv(tid, "bad_input")
        expr = p_str[len(prefix):].strip()
        if not expr:
            return u.inv(tid, "bad_input")
        cands = [8, 9, 10, 11, 12, 13, 14]
        for seg in expr.split(","):
            s = seg.strip()
            if not s:
                return u.inv(tid, "bad_input")
            if s[:2] in (">=", "<=", "!=", "=="):
                op, rest = s[:2], s[2:].strip()
            elif s[:1] in (">", "<"):
                op, rest = s[:1], s[1:].strip()
            else:
                return u.inv(tid, "bad_input")
            dot = rest.find(".")
            if dot <= 0 or "." in rest[dot + 1:]:
                return u.inv(tid, "bad_input")
            a_s, b_s = rest[:dot], rest[dot + 1:]
            if not (u.digits(a_s) and u.digits(b_s)):
                return u.inv(tid, "bad_input")
            if int(a_s) != 3 or not (7 <= int(b_s) <= 15):
                return u.inv(tid, "bad_input")
            num = int(b_s)
            if op == ">=":
                cands = [x for x in cands if x >= num]
            elif op == ">":
                cands = [x for x in cands if x > num]
            elif op == "<=":
                cands = [x for x in cands if x <= num]
            elif op == "<":
                cands = [x for x in cands if x < num]
            elif op == "!=":
                cands = [x for x in cands if x != num]
            else:
                cands = [x for x in cands if x == num]
        if not cands:
            return u.inv(tid, "bad_input")

        def tok_num(tok):
            s = tok.strip()
            if s[:3] == "py3" and u.digits(s[3:]):
                n = int(s[3:])
                return n if 7 <= n <= 15 else None
            if s[:2] == "3." and u.digits(s[2:]):
                n = int(s[2:])
                return n if 7 <= n <= 15 else None
            return None

        tnums = set()
        for item in t_str.split(","):
            it = item.strip()
            if not it:
                return u.inv(tid, "bad_input")
            dash = it.find("-")
            if dash >= 0:
                lo = tok_num(it[:dash])
                hi = tok_num(it[dash + 1:])
                if lo is None or hi is None or lo > hi:
                    return u.inv(tid, "bad_input")
                for k in range(lo, hi + 1):
                    tnums.add(k)
            else:
                val = tok_num(it)
                if val is None:
                    return u.inv(tid, "bad_input")
                tnums.add(val)
        if not tnums:
            return u.inv(tid, "bad_input")
        p_set = set(cands)
        miss_v = [f"3.{x}" for x in sorted(p_set - tnums)]
        bad_v = [f"3.{x}" for x in sorted(tnums - p_set)]
        return {
            "task_id": tid,
            "status": "valid",
            "pyproject_versions": [f"3.{x}" for x in sorted(p_set)],
            "tox_versions": [f"3.{x}" for x in sorted(tnums)],
            "missing_in_tox": miss_v,
            "unsupported_in_tox": bad_v,
            "in_sync": len(miss_v) == 0 and len(bad_v) == 0,
        }

    def fn_check_re_dos(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["patterns"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        recs = []
        names = set()
        for chunk in txt.split(";"):
            c = chunk.strip()
            eq = c.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            nm, rx = c[:eq].strip(), c[eq + 1:].strip()
            if not nm or not rx or nm in names:
                return u.inv(tid, "bad_input")
            names.add(nm)
            recs.append((nm, rx))
        if not recs:
            return u.inv(tid, "bad_input")

        def quant_end(rx, idx):
            if idx >= len(rx):
                return -1
            if rx[idx] in ("+", "*"):
                return idx + 1
            if rx[idx] == "{":
                end = rx.find("}", idx + 1)
                if end > idx + 1 and "," in rx[idx + 1:end]:
                    a, b = rx[idx + 1:end].split(",", 1)
                    if (a == "" or u.digits(a)) and (b == "" or (u.digits(b) and int(b) >= 2)):
                        return end + 1
            return -1

        bad_ids = []
        nq = 0
        bq = 0
        aq = 0
        for nm, rx in recs:
            cc = False
            grp = []
            f_n = f_b = f_a = False
            pos = 0
            ln = len(rx)
            while pos < ln:
                ch = rx[pos]
                if ch == "\\":
                    if not cc and pos + 1 < ln and rx[pos + 1] in "123456789":
                        if quant_end(rx, pos + 2) != -1:
                            f_b = True
                    pos += 2
                    continue
                if cc:
                    if ch == "]":
                        cc = False
                    pos += 1
                    continue
                if ch == "[":
                    cc = True
                    pos += 1
                    continue
                if ch == "(":
                    grp.append({"q": False, "a": False})
                    pos += 1
                    continue
                if ch == "|" and grp:
                    grp[-1]["a"] = True
                    pos += 1
                    continue
                if ch == ")":
                    if not grp:
                        return u.inv(tid, "bad_input")
                    top = grp.pop()
                    qe = quant_end(rx, pos + 1)
                    if qe != -1:
                        if top["q"]:
                            f_n = True
                        if top["a"]:
                            f_a = True
                        if grp:
                            grp[-1]["q"] = True
                        pos = qe
                    else:
                        if grp and top["q"]:
                            grp[-1]["q"] = True
                        pos += 1
                    continue
                qe = quant_end(rx, pos)
                if qe != -1:
                    if grp:
                        grp[-1]["q"] = True
                    pos = qe
                    continue
                pos += 1
            if grp or cc:
                return u.inv(tid, "bad_input")
            nq += 1 if f_n else 0
            bq += 1 if f_b else 0
            aq += 1 if f_a else 0
            if f_n or f_b or f_a:
                bad_ids.append(nm)
        bad_ids.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pattern_count": len(recs),
            "vulnerable_ids": bad_ids,
            "nested_quant_count": nq,
            "backref_count": bq,
            "overlap_alt_count": aq,
            "safe": not bad_ids,
        }

    def fn_check_rt_pin(tid, d, u):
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
        s1 = u.str_id(d["tool_versions"], 160)
        s2 = u.str_id(d["mise_toml"], 160)
        s3 = u.str_id(d["dot_files"], 160)
        if any(x is None for x in (s1, s2, s3)):
            return u.inv(tid, "bad_input")
        dot_map = {"nvmrc": "node", "python_version": "python", "ruby_version": "ruby", "go_version": "go"}

        def read_map(s, use_dot):
            res = {}
            for tok in s.split(";"):
                t = tok.strip()
                eq = t.find("=")
                if eq <= 0:
                    return None
                k = t[:eq].strip().lower()
                v = t[eq + 1:].strip()
                if not k or not v:
                    return None
                if use_dot and k in dot_map:
                    k = dot_map[k]
                if len(v) > 1 and v[0] == "v" and "0" <= v[1] <= "9":
                    v = v[1:]
                if k in res:
                    return None
                res[k] = v
            return res if res else None

        a = read_map(s1, False)
        b = read_map(s2, False)
        c = read_map(s3, True)
        if a is None or b is None or c is None:
            return u.inv(tid, "bad_input")
        tools = sorted(set(a.keys()) | set(b.keys()) | set(c.keys()))
        ok_t = []
        bad_t = []
        for tl in tools:
            seen_v = {src[tl] for src in (a, b, c) if tl in src}
            if len(seen_v) == 1:
                ok_t.append(tl)
            else:
                bad_t.append(tl)
        return {
            "task_id": tid,
            "status": "valid",
            "tool_count": len(tools),
            "synced_tools": ok_t,
            "drifted_tools": bad_t,
            "sync_bps": he(10000 * len(ok_t), len(tools)),
            "all_synced": len(bad_t) == 0,
        }

    def fn_check_rs_bld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reads"], 0, 10000)
        e = u.int_in(d["env_look"], 0, 10000)
        m = u.int_in(d["rerun_emit"], 0, 20000)
        if any(v is None for v in (r, e, m)):
            return u.inv(tid, "bad_input")
        tot = e + r
        short = tot - m if tot > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "needed_emit": tot,
            "missing_emit": short,
            "clean": short <= 0,
        }

    def fn_check_rs_dup(tid, d, u):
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
        c = u.int_in(d["crates"], 1, 10**5)
        p = u.int_in(d["dup_crates"], 0, 10**5)
        e = u.int_in(d["extra_vers"], 0, 10**5)
        m = u.int_in(d["max_dups"], 0, 10**5)
        if any(x is None for x in (c, p, e, m)) or p > c:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * p, c)
        exc = p - m if p > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "dup_bps": rate,
            "over_cap": exc,
            "extra_vers": e,
            "pass_cap": not (p > m),
        }

    CHECK_FNS = {
        "sw-py-tox-pyproject-matrix-sync": fn_check_py_tox,
        "sw-regex-redos-safety-scan": fn_check_re_dos,
        "sw-runtime-pin-files-sync": fn_check_rt_pin,
        "sw-rust-buildrs-rerun-check": fn_check_rs_bld,
        "sw-rust-cargo-lock-dup-audit": fn_check_rs_dup,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "rs_doc": "sw-rust-doc-intralink-audit",
        "rs_ed24": "sw-rust-edition-2024-idioms",
        "rs_feat": "sw-rust-feature-flag-unify",
        "rs_unw": "sw-rust-lib-unwrap-audit",
        "rs_msrv": "sw-rust-msrv-toolchain-sync",
    }

    def fn_check_rs_doc(tid, d, u):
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
        l = u.int_in(d["links"], 1, 10**6)
        b = u.int_in(d["broken"], 0, 10**6)
        p = u.int_in(d["pub_items"], 1, 10**6)
        if any(x is None for x in (l, b, p)) or b > l:
            return u.inv(tid, "bad_input")
        good = l - b
        rate = rhe(10000 * good, l)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_links": good,
            "valid_bps": rate,
            "doc_clean": b <= 0,
        }

    def fn_check_rs_ed24(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["rs_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lns = [x.strip() for x in raw.split("|") if x.strip()]
        has_item = False
        for s in lns:
            if s[:3] == "fn " or s[:7] == "pub fn " or s[:6] == "trait " or s[:10] == "pub trait " or s[:14] == "#[async_trait]":
                has_item = True
                break
        if not lns or not has_item:
            return u.inv(tid, "bad_input")
        le = 0
        rp = 0
        gk = 0
        for s in lns:
            if s[:6] == "match ":
                if ("Some(" in s and ("None => return" in s or "None => break" in s)) or ("Ok(" in s and "Err(" in s and "=> return" in s):
                    le += 1
            if "#[async_trait]" in s or "Pin<Box<dyn Future" in s or "Box<dyn Iterator" in s:
                rp += 1
            k = 0
            m = len(s)
            while k < m:
                if s[k].isalpha() or s[k] == "_":
                    end = k + 1
                    while end < m and (s[end].isalnum() or s[end] == "_"):
                        end += 1
                    if s[k:end] == "gen" and (k < 2 or s[k - 2:k] != "r#"):
                        gk += 1
                    k = end
                else:
                    k += 1
        out_s = []
        if le > 0:
            out_s.append("use_let_else")
        if rp > 0:
            out_s.append("use_rpitit")
        if gk > 0:
            out_s.append("escape_r#gen")
        return {
            "task_id": tid,
            "status": "valid",
            "let_else_hits": le,
            "rpitit_hits": rp,
            "gen_kw_hits": gk,
            "suggestions": out_s,
            "migrated": le == 0 and rp == 0 and gk == 0,
        }

    def fn_check_rs_feat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["features"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        cr_set = set()
        ft_set = set()
        na = []
        sl = []
        for item in txt.split("|"):
            s = item.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            head = s[:eq].strip()
            tail = s[eq + 1:].strip()
            dot = head.find(".")
            if dot <= 0:
                return u.inv(tid, "bad_input")
            c_nm = head[:dot].strip()
            f_nm = head[dot + 1:].strip()
            if not c_nm or not f_nm or (c_nm, f_nm) in ft_set:
                return u.inv(tid, "bad_input")
            ft_set.add((c_nm, f_nm))
            cr_set.add(c_nm)
            if f_nm[:3] == "no_" or f_nm[:8] == "disable_" or f_nm[:8] == "without_" or f_nm[:5] == "skip_":
                na.append(c_nm + "." + f_nm)
            deps = [p.strip() for p in tail.split(",") if p.strip()] if tail else []
            if f_nm != "default" and f_nm != "std":
                for dp in deps:
                    if dp == "std" or dp[-4:] == "/std":
                        sl.append(c_nm + "." + f_nm)
                        break
        if not ft_set:
            return u.inv(tid, "bad_input")
        na.sort()
        sl.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "crate_count": len(cr_set),
            "feature_count": len(ft_set),
            "non_additive": na,
            "std_leaks": sl,
            "clean": len(na) == 0 and len(sl) == 0,
        }

    def fn_check_rs_unw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["rs_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("|") if s.strip()]
        if not segs or not any("fn " in s for s in segs):
            return u.inv(tid, "bad_input")
        pend_test = False
        t_blk = False
        depth = 0
        fn_nm = "module"
        c_u = 0
        c_e = 0
        c_p = 0
        c_ign = 0
        hots = []
        for s in segs:
            if s[:12] == "#[cfg(test)]":
                pend_test = True
                continue
            if pend_test and not t_blk:
                if "{" in s:
                    t_blk = True
                    depth = s.count("{") - s.count("}")
                    if depth <= 0:
                        t_blk = False
                        pend_test = False
                    continue
            if t_blk:
                c_ign += s.count(".unwrap()") + s.count(".expect(") + s.count("panic!(") + s.count("todo!(") + s.count("unimplemented!(")
                depth += s.count("{") - s.count("}")
                if depth <= 0:
                    t_blk = False
                    pend_test = False
                continue
            pos = s.find("fn ")
            if pos >= 0:
                lp = s.find("(", pos)
                if lp > pos + 3:
                    cand = s[pos + 3:lp].strip()
                    if cand:
                        fn_nm = cand
            nu = s.count(".unwrap()")
            ne = s.count(".expect(")
            np_ = s.count("panic!(") + s.count("todo!(") + s.count("unimplemented!(")
            if nu or ne or np_:
                c_u += nu
                c_e += ne
                c_p += np_
                if fn_nm not in hots:
                    hots.append(fn_nm)
        hots.sort()
        total = c_u + c_e + c_p
        return {
            "task_id": tid,
            "status": "valid",
            "unwrap_count": c_u,
            "expect_count": c_e,
            "panic_macro_count": c_p,
            "total_hotspots": total,
            "hotspot_fns": hots,
            "ignored_in_tests": c_ign,
            "clean": total == 0,
        }

    def fn_check_rs_msrv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s1 = u.str_id(d["cargo_toml"], 80)
        s2 = u.str_id(d["toolchain_toml"], 80)
        s3 = u.str_id(d["ci_yaml"], 120)
        if any(x is None for x in (s1, s2, s3)):
            return u.inv(tid, "bad_input")

        def to_minor(tok):
            arr = tok.strip().split(".")
            if len(arr) < 2 or len(arr) > 3:
                return None
            for a in arr:
                if not u.digits(a):
                    return None
            if int(arr[0]) != 1:
                return None
            mn = int(arr[1])
            return mn if 50 <= mn <= 150 else None

        if s1[:13] != "rust-version=" or s2[:8] != "channel=" or s3[:11] != "toolchains=":
            return u.inv(tid, "bad_input")
        c_m = to_minor(s1[13:])
        t_m = to_minor(s2[8:])
        c_list = []
        for item in s3[11:].split(","):
            v = to_minor(item)
            if v is None:
                return u.inv(tid, "bad_input")
            c_list.append(v)
        if c_m is None or t_m is None or not c_list:
            return u.inv(tid, "bad_input")
        ci_lo = sorted(c_list)[0]
        span = max(c_m, t_m, ci_lo) - min(c_m, t_m, ci_lo)
        return {
            "task_id": tid,
            "status": "valid",
            "cargo_minor": c_m,
            "toolchain_minor": t_m,
            "ci_min_minor": ci_lo,
            "drift_minor": span,
            "ci_tests_msrv": c_m in set(c_list),
            "aligned": span == 0,
        }

    CHECK_FNS = {
        "sw-rust-doc-intralink-audit": fn_check_rs_doc,
        "sw-rust-edition-2024-idioms": fn_check_rs_ed24,
        "sw-rust-feature-flag-unify": fn_check_rs_feat,
        "sw-rust-lib-unwrap-audit": fn_check_rs_unw,
        "sw-rust-msrv-toolchain-sync": fn_check_rs_msrv,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "rs_api": "sw-rust-public-api-must-use",
        "rs_srd": "sw-rust-serde-default-rename-audit",
        "rs_unsf": "sw-rust-unsafe-safety-comment",
        "sbom_cdx": "sw-sbom-cyclonedx-lock-parity",
        "spdx_mat": "sw-spdx-license-compat-matrix",
    }

    def fn_check_rs_api(tid, d, u):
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
        p = u.int_in(d["pub_fns"], 1, 10**5)
        m = u.int_in(d["miss_must"], 0, 10**5)
        n = u.int_in(d["miss_nonex"], 0, 10**5)
        if any(x is None for x in (p, m, n)):
            return u.inv(tid, "bad_input")
        tot = n + m
        rate = rhe(10000 * tot, p)
        return {
            "task_id": tid,
            "status": "valid",
            "api_gaps": tot,
            "gap_bps": rate,
            "complete": tot <= 0,
        }

    def fn_check_rs_srd(tid, d, u):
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
        s = u.int_in(d["structs"], 1, 10**5)
        c = u.int_in(d["case_err"], 0, 10**5)
        f = u.int_in(d["flat_err"], 0, 10**5)
        if any(v is None for v in (s, c, f)):
            return u.inv(tid, "bad_input")
        bad = f + c
        pct = he(10000 * bad, s)
        return {
            "task_id": tid,
            "status": "valid",
            "issues": bad,
            "issue_bps": pct,
            "clean": bad <= 0,
        }

    def fn_check_rs_unsf(tid, d, u):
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
        b = u.int_in(d["unsafe_blk"], 1, 10**5)
        w = u.int_in(d["with_doc"], 0, 2 * 10**5)
        i = u.int_in(d["impl_unsf"], 0, 10**5)
        if any(x is None for x in (b, w, i)):
            return u.inv(tid, "bad_input")
        all_u = i + b
        if w > all_u:
            return u.inv(tid, "bad_input")
        miss_d = all_u - w
        rate = rhe(10000 * w, all_u)
        return {
            "task_id": tid,
            "status": "valid",
            "total_unsafe": all_u,
            "missing_doc": miss_d,
            "cov_bps": rate,
        }

    def fn_check_sbom_cdx(tid, d, u):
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
        l_s = u.str_id(d["lock_pkgs"], 220)
        s_s = u.str_id(d["sbom_purls"], 220)
        if l_s is None or s_s is None:
            return u.inv(tid, "bad_input")
        lset = set()
        for part in l_s.split("|"):
            p = part.strip()
            sl = p.find("/")
            at = p.find("@", sl + 1) if sl > 0 else -1
            if sl <= 0 or at <= sl + 1 or at >= len(p) - 1 or " " in p:
                return u.inv(tid, "bad_input")
            lset.add(p[:sl].lower() + p[sl:])
        if not lset:
            return u.inv(tid, "bad_input")
        sset = set()
        bads = []
        for part in s_s.split("|"):
            p = part.strip()
            if not p:
                return u.inv(tid, "bad_input")
            if p[:4] != "pkg:" or " " in p:
                bads.append(p)
                continue
            b = p[4:]
            sl = b.find("/")
            at = b.find("@", sl + 1) if sl > 0 else -1
            if sl <= 0 or at <= sl + 1 or at >= len(b) - 1:
                bads.append(p)
                continue
            sset.add(b[:sl].lower() + b[sl:])
        miss_l = sorted(x for x in lset if x not in sset)
        ext_l = sorted(x for x in sset if x not in lset)
        bads.sort()
        hits = len(lset) - len(miss_l)
        return {
            "task_id": tid,
            "status": "valid",
            "lock_count": len(lset),
            "missing_in_sbom": miss_l,
            "extra_in_sbom": ext_l,
            "bad_purls": bads,
            "cov_bps": he(10000 * hits, len(lset)),
            "parity_ok": len(miss_l) == 0 and len(ext_l) == 0 and len(bads) == 0,
        }

    def fn_check_spdx_mat(tid, d, u):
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
        n = u.int_in(d["deps"], 1, 10**6)
        ok = u.int_in(d["compat_cnt"], 0, 10**6)
        bad = u.int_in(d["conflict_cnt"], 0, 10**6)
        if any(x is None for x in (n, ok, bad)) or bad + ok > n:
            return u.inv(tid, "bad_input")
        rem = n - (ok + bad)
        pct = rhe(10000 * ok, n)
        return {
            "task_id": tid,
            "status": "valid",
            "unknown_cnt": rem,
            "compat_bps": pct,
            "cleared": (bad + rem) == 0,
        }

    CHECK_FNS = {
        "sw-rust-public-api-must-use": fn_check_rs_api,
        "sw-rust-serde-default-rename-audit": fn_check_rs_srd,
        "sw-rust-unsafe-safety-comment": fn_check_rs_unsf,
        "sw-sbom-cyclonedx-lock-parity": fn_check_sbom_cdx,
        "sw-spdx-license-compat-matrix": fn_check_spdx_mat,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Pydantic v1 BaseModel AST to v2 ConfigDict & field_validator patch": "sw-py-pydantic-v1-to-v2",
  "conftest.py & test files AST to unused & scope-mismatch fixture audit": "sw-py-pytest-fixture-scope-audit",
  "requirements.txt + uv.lock / poetry.lock to unpinned & hashless audit": "sw-py-req-vs-lock-hash-audit",
  "Inline multiline SQL strings in Python functions to typed .sql loader": "sw-py-sql-string-to-query-const",
  "from mod import * Python AST + target module exports to explicit imports": "sw-py-star-import-expand",
  "pyproject.toml requires-python vs tox.ini / noxfile.py to version drift": "sw-py-tox-pyproject-matrix-sync",
  "Source repo regex literals to nested-quantifier ReDoS vulnerability scan": "sw-regex-redos-safety-scan",
  ".tool-versions, mise.toml, .nvmrc & .python-version to drift audit": "sw-runtime-pin-files-sync",
  "Rust build.rs file reads & env lookups to missing cargo:rerun-if-changed": "sw-rust-buildrs-rerun-check",
  "Cargo.lock package graph to multi-version duplicate crate bloat report": "sw-rust-cargo-lock-dup-audit",
  "Rust crate public items + doc comments to broken intra-doc link report": "sw-rust-doc-intralink-audit",
  "Rust 2018/2021 module AST to let-else & RPITIT 2024 idiom suggestions": "sw-rust-edition-2024-idioms",
  "Workspace Cargo.toml feature declarations to no_std & additive lint": "sw-rust-feature-flag-unify",
  "Rust library crate AST (excluding tests) to panic/unwrap hotspot list": "sw-rust-lib-unwrap-audit",
  "Cargo.toml rust-version vs rust-toolchain.toml & CI YAML to MSRV drift": "sw-rust-msrv-toolchain-sync",
  "Rust public library signatures to missing #[must_use] & #[non_exhaustive]": "sw-rust-public-api-must-use",
  "Rust #[derive(Serialize, Deserialize)] structs to casing & flatten lint": "sw-rust-serde-default-rename-audit",
  "Rust unsafe blocks & impls to missing // SAFETY: invariant audit JSON": "sw-rust-unsafe-safety-comment",
  "Package lockfile + CycloneDX SBOM JSON to missing-component & PURL check": "sw-sbom-cyclonedx-lock-parity",
  "Project SPDX license + dependency license list to linking compat table": "sw-spdx-license-compat-matrix"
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
