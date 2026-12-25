#!/usr/bin/env python3
"""Deterministic renderer for rust-serde-struct-gen."""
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
  "rust-serde-struct-gen": "rust-serde-struct-gen",
  "semver-range-resolve": "semver-range-resolve",
  "sql-migration-ddl": "sql-migration-ddl",
  "sql-query-gen": "sql-query-gen",
  "sql-to-pydantic-models": "sql-to-pydantic-models",
  "sw-ast-complexity-hotspots": "sw-ast-complexity-hotspots",
  "sw-ast-duplicate-body-hash": "sw-ast-duplicate-body-hash",
  "sw-bazel-unused-deps-audit": "sw-bazel-unused-deps-audit",
  "sw-cmake-preset-toolchain-sync": "sw-cmake-preset-toolchain-sync",
  "sw-code-env-read-inventory": "sw-code-env-read-inventory",
  "sw-cpp-cmake-target-modernize": "sw-cpp-cmake-target-modernize",
  "sw-cpp-doxygen-param-sync": "sw-cpp-doxygen-param-sync",
  "sw-cpp-enum-class-upgrade": "sw-cpp-enum-class-upgrade",
  "sw-cpp-header-guard-lint": "sw-cpp-header-guard-lint",
  "sw-cpp-iwyu-header-audit": "sw-cpp-iwyu-header-audit",
  "sw-cpp-pkgconfig-pc-verify": "sw-cpp-pkgconfig-pc-verify",
  "sw-cpp-raw-new-to-unique-ptr": "sw-cpp-raw-new-to-unique-ptr",
  "sw-cpp-vcpkg-conan-pin-audit": "sw-cpp-vcpkg-conan-pin-audit",
  "sw-dead-feature-branch-prune": "sw-dead-feature-branch-prune",
  "sw-deprecated-symbol-callsites": "sw-deprecated-symbol-callsites"
}
REQ_FIELDS = {
  "rust-serde-struct-gen": [
    "fields",
    "derive_ok",
    "opt_f",
    "structs_n"
  ],
  "semver-range-resolve": [
    "constraints",
    "versions"
  ],
  "sql-migration-ddl": [
    "change_spec"
  ],
  "sql-query-gen": ["table", "cols", "filters", "limit"],
  "sql-to-pydantic-models": [
    "ddl",
    "style"
  ],
  "sw-ast-complexity-hotspots": [
    "src_tree",
    "max_cc",
    "max_depth"
  ],
  "sw-ast-duplicate-body-hash": [
    "funcs_spec"
  ],
  "sw-bazel-unused-deps-audit": [
    "deps_tot",
    "unused_d",
    "broad_d",
    "targets_n"
  ],
  "sw-cmake-preset-toolchain-sync": ["presets", "ci_matrix"],
  "sw-code-env-read-inventory": [
    "src_calls",
    "env_example"
  ],
  "sw-cpp-cmake-target-modernize": [
    "targets",
    "scoped_t",
    "glob_dir",
    "cmk_min"
  ],
  "sw-cpp-doxygen-param-sync": [
    "funcs",
    "params_n",
    "doc_p",
    "ret_ok"
  ],
  "sw-cpp-enum-class-upgrade": [
    "enums",
    "scoped_e",
    "call_upd",
    "calls_tot"
  ],
  "sw-cpp-header-guard-lint": ["headers"],
  "sw-cpp-iwyu-header-audit": [
    "tu_spec",
    "header_map"
  ],
  "sw-cpp-pkgconfig-pc-verify": [
    "fields",
    "valid_f",
    "libs_ok",
    "libs_tot"
  ],
  "sw-cpp-raw-new-to-unique-ptr": [
    "raw_news",
    "paired_d",
    "conv_ok",
    "leaks_n"
  ],
  "sw-cpp-vcpkg-conan-pin-audit": [
    "pkgs",
    "pinned_p",
    "trip_ok",
    "base_age"
  ],
  "sw-dead-feature-branch-prune": [
    "flags_spec",
    "branches_raw"
  ],
  "sw-deprecated-symbol-callsites": [
    "dep_map",
    "callsites_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "rust-serde-struct-gen": [
    "derive_ok",
    "fields",
    "opt_f",
    "structs_n"
  ],
  "semver-range-resolve": [
    "constraints",
    "versions"
  ],
  "sql-migration-ddl": [
    "change_spec"
  ],
  "sql-query-gen": ["table", "cols", "filters", "limit"],
  "sql-to-pydantic-models": [
    "ddl",
    "style"
  ],
  "sw-ast-complexity-hotspots": [
    "max_cc",
    "max_depth",
    "src_tree"
  ],
  "sw-ast-duplicate-body-hash": [
    "funcs_spec"
  ],
  "sw-bazel-unused-deps-audit": [
    "broad_d",
    "deps_tot",
    "targets_n",
    "unused_d"
  ],
  "sw-cmake-preset-toolchain-sync": ["presets", "ci_matrix"],
  "sw-code-env-read-inventory": [
    "env_example",
    "src_calls"
  ],
  "sw-cpp-cmake-target-modernize": [
    "cmk_min",
    "glob_dir",
    "scoped_t",
    "targets"
  ],
  "sw-cpp-doxygen-param-sync": [
    "doc_p",
    "funcs",
    "params_n",
    "ret_ok"
  ],
  "sw-cpp-enum-class-upgrade": [
    "call_upd",
    "calls_tot",
    "enums",
    "scoped_e"
  ],
  "sw-cpp-header-guard-lint": ["headers"],
  "sw-cpp-iwyu-header-audit": [
    "header_map",
    "tu_spec"
  ],
  "sw-cpp-pkgconfig-pc-verify": [
    "fields",
    "libs_ok",
    "libs_tot",
    "valid_f"
  ],
  "sw-cpp-raw-new-to-unique-ptr": [
    "conv_ok",
    "leaks_n",
    "paired_d",
    "raw_news"
  ],
  "sw-cpp-vcpkg-conan-pin-audit": [
    "base_age",
    "pinned_p",
    "pkgs",
    "trip_ok"
  ],
  "sw-dead-feature-branch-prune": [
    "branches_raw",
    "flags_spec"
  ],
  "sw-deprecated-symbol-callsites": [
    "callsites_raw",
    "dep_map"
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
        "rst_srd": "rust-serde-struct-gen",
        "smv_res": "semver-range-resolve",
        "sql_mig": "sql-migration-ddl",
        "sql_qry": "sql-query-gen",
        "sql_pyd": "sql-to-pydantic-models",
    }

    def fn_render_rsd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["fields"], 1, 10000)
        do = u.int_in(d["derive_ok"], 0, 2000)
        of = u.int_in(d["opt_f"], 0, 10000)
        sn = u.int_in(d["structs_n"], 1, 2000)
        if None in (fl, do, of, sn) or do > sn or of > fl:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(do * 10000, sn)
        obps = u.div_he(of * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "derive_bps": dbps,
            "opt_bps": obps,
            "serde_ok": do == sn,
        }

    def fn_render_smv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        c_raw = u.str_id(d["constraints"], 200)
        v_raw = u.str_id(d["versions"], 800)
        if None in (c_raw, v_raw):
            return u.inv(tid, "bad_input")
        def _parse_core(s):
            parts = s.split(".")
            if len(parts) != 3:
                return None
            out = []
            for p in parts:
                if not u.digits(p) or len(p) > 6 or (len(p) > 1 and p[0] == "0"):
                    return None
                out.append(int(p))
            return tuple(out)
        clauses = []
        raw_cl = [x.strip() for x in c_raw.split(",")]
        if not (1 <= len(raw_cl) <= 8):
            return u.inv(tid, "bad_spec")
        for cl in raw_cl:
            op = None
            for cand in (">=", "<=", "^", "~", ">", "<", "="):
                if cl.startswith(cand):
                    op = cand
                    body = cl[len(cand):].strip()
                    break
            if op is None:
                return u.inv(tid, "bad_spec")
            ver = _parse_core(body)
            if ver is None:
                return u.inv(tid, "bad_spec")
            clauses.append((op, ver))
        raw_vs = [x.strip() for x in v_raw.split(",")]
        if not (1 <= len(raw_vs) <= 40):
            return u.inv(tid, "bad_ver")
        seen_v = set()
        pre_n = 0
        matched = []
        for vs in raw_vs:
            if not vs or vs in seen_v:
                return u.inv(tid, "bad_ver")
            seen_v.add(vs)
            base = vs
            if "+" in base:
                base, bld = base.split("+", 1)
                if not bld or any(not (c.isascii() and (c.isalnum() or c in ".-")) for c in bld):
                    return u.inv(tid, "bad_ver")
            pre = None
            if "-" in base:
                base, pre = base.split("-", 1)
                if not pre or any((not tok or not all(c.isascii() and (c.isalnum() or c == "-") for c in tok)) for tok in pre.split(".")):
                    return u.inv(tid, "bad_ver")
            vt = _parse_core(base)
            if vt is None:
                return u.inv(tid, "bad_ver")
            if pre is not None:
                pre_n += 1
                continue
            ok = True
            for op, cv in clauses:
                if op == ">=" and not (vt >= cv):
                    ok = False
                elif op == "<=" and not (vt <= cv):
                    ok = False
                elif op == ">" and not (vt > cv):
                    ok = False
                elif op == "<" and not (vt < cv):
                    ok = False
                elif op == "=" and not (vt == cv):
                    ok = False
                elif op == "~":
                    if not (vt >= cv and vt < (cv[0], cv[1] + 1, 0)):
                        ok = False
                elif op == "^":
                    if cv[0] > 0:
                        hi = (cv[0] + 1, 0, 0)
                    elif cv[1] > 0:
                        hi = (0, cv[1] + 1, 0)
                    else:
                        hi = (0, 0, cv[2] + 1)
                    if not (vt >= cv and vt < hi):
                        ok = False
            if ok:
                matched.append((vt, vs))
        matched.sort()
        best = matched[-1][1] if matched else None
        return {
            "task_id": tid,
            "status": "valid",
            "total_versions": len(raw_vs),
            "prerelease_skipped": pre_n,
            "matched_count": len(matched),
            "highest": best,
            "resolved": best is not None,
        }

    def fn_render_smg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["change_spec"], 1000)
        if raw is None:
            return u.inv(tid, "bad_input")
        kw = {"select", "insert", "update", "delete", "drop", "alter", "create", "table", "index", "where", "from", "union"}
        types = {"INTEGER", "TEXT", "REAL", "BLOB", "NUMERIC"}
        def _ident(s):
            return (
                1 <= len(s) <= 32
                and s.isascii()
                and s[0].islower()
                and all(c.islower() or ("0" <= c <= "9") or c == "_" for c in s)
                and s not in kw
            )
        ops = raw.split("|")
        if not (1 <= len(ops) <= 12):
            return u.inv(tid, "bad_spec")
        up_list = []
        down_list = []
        rev_n = 0
        for op in ops:
            parts = [p.strip() for p in op.split(":")]
            kind = parts[0]
            if kind == "create_table" and len(parts) == 3:
                tbl, cols_s = parts[1], parts[2]
                if not _ident(tbl) or not cols_s:
                    return u.inv(tid, "bad_spec")
                col_defs = []
                seen_c = set()
                for cd in cols_s.split(","):
                    toks = cd.strip().split()
                    if len(toks) == 2:
                        cn, ct, nn = toks[0], toks[1].upper(), ""
                    elif len(toks) == 4 and toks[2].upper() == "NOT" and toks[3].upper() == "NULL":
                        cn, ct, nn = toks[0], toks[1].upper(), " NOT NULL"
                    else:
                        return u.inv(tid, "bad_spec")
                    if not _ident(cn) or ct not in types or cn in seen_c:
                        return u.inv(tid, "bad_spec")
                    seen_c.add(cn)
                    col_defs.append(f"{cn} {ct}{nn}")
                up_list.append(f"CREATE TABLE {tbl} ({', '.join(col_defs)});")
                down_list.append(f"DROP TABLE IF EXISTS {tbl};")
                rev_n += 1
            elif kind == "add_col" and len(parts) == 4:
                tbl, cn, ct = parts[1], parts[2], parts[3].upper()
                if not _ident(tbl) or not _ident(cn) or ct not in types:
                    return u.inv(tid, "bad_spec")
                up_list.append(f"ALTER TABLE {tbl} ADD COLUMN {cn} {ct};")
                down_list.append(f"ALTER TABLE {tbl} DROP COLUMN {cn};")
                rev_n += 1
            elif kind == "create_index" and len(parts) == 4:
                idx, tbl, cols_s = parts[1], parts[2], parts[3]
                if not _ident(idx) or not _ident(tbl) or not cols_s:
                    return u.inv(tid, "bad_spec")
                cnames = [x.strip() for x in cols_s.split(",")]
                if not cnames or len(set(cnames)) != len(cnames) or any(not _ident(c) for c in cnames):
                    return u.inv(tid, "bad_spec")
                up_list.append(f"CREATE INDEX {idx} ON {tbl} ({', '.join(cnames)});")
                down_list.append(f"DROP INDEX IF EXISTS {idx};")
                rev_n += 1
            elif kind == "drop_table" and len(parts) == 2:
                tbl = parts[1]
                if not _ident(tbl):
                    return u.inv(tid, "bad_spec")
                up_list.append(f"DROP TABLE {tbl};")
                down_list.append(f"-- IRREVERSIBLE: DROP TABLE {tbl}")
            else:
                return u.inv(tid, "bad_spec")
        down_list.reverse()
        return {
            "task_id": tid,
            "status": "valid",
            "op_count": len(ops),
            "reversible_count": rev_n,
            "up_sql": up_list,
            "down_sql": down_list,
            "fully_reversible": rev_n == len(ops),
        }

    def fn_render_sqg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tbl = u.str_id(d["table"], 48)
        cols_s = u.str_id(d["cols"], 120)
        flt_s = u.str_id(d["filters"], 120)
        lim = u.int_in(d["limit"], 1, 1000)
        if None in (tbl, cols_s, flt_s, lim):
            return u.inv(tid, "bad_input")
        banned = {"drop", "delete", "insert", "update", "alter", "create", "pragma", "attach", "detach", "replace", "vacuum", "exec"}
        def ok_ident(s):
            if not s or not (("A" <= s[0] <= "Z") or ("a" <= s[0] <= "z") or s[0] == "_"):
                return False
            if not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c == "_" for c in s):
                return False
            return s.lower() not in banned
        if not ok_ident(tbl):
            return u.inv(tid, "bad_input")
        cols = [c.strip() for c in cols_s.split(",")]
        if not cols or len(cols) > 12 or any(not ok_ident(c) for c in cols) or len(set(cols)) != len(cols):
            return u.inv(tid, "bad_input")
        ops = {"=", "!=", "<", "<=", ">", ">=", "LIKE"}
        wheres = []
        pcols = []
        if flt_s.lower() != "none":
            for seg in flt_s.split(";"):
                toks = seg.strip().split()
                if len(toks) != 2:
                    return u.inv(tid, "bad_input")
                fc, op = toks[0], toks[1].upper()
                if not ok_ident(fc) or op not in ops:
                    return u.inv(tid, "bad_input")
                wheres.append(f"{fc} {op} ?")
                pcols.append(fc)
        sql = f"SELECT {', '.join(cols)} FROM {tbl}"
        if wheres:
            sql += " WHERE " + " AND ".join(wheres)
        sql += f" LIMIT {lim};"
        return {
            "task_id": tid,
            "status": "valid",
            "sql": sql,
            "param_cols": pcols,
            "param_count": len(pcols),
            "read_only": True,
            "limit": lim,
        }

    def fn_render_spy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ddl = u.str_id(d["ddl"], 220)
        style = d["style"]
        if ddl is None or style not in ("pydantic", "dataclass"):
            return u.inv(tid, "bad_input")
        s = ddl.strip()
        if s.endswith(";"):
            s = s[:-1].strip()
        up = s.upper()
        if not up.startswith("CREATE TABLE "):
            return u.inv(tid, "bad_input")
        lp = s.find("(")
        rp = s.rfind(")")
        if lp <= 13 or rp <= lp or s[rp + 1:].strip():
            return u.inv(tid, "bad_input")
        tname = s[13:lp].strip()
        if not tname or any(not (c.isalnum() or c == "_") for c in tname):
            return u.inv(tid, "bad_input")
        cls_name = "".join(p.capitalize() for p in tname.split("_") if p) or "Model"
        # Split column defs respecting parentheses like DECIMAL(6,2)
        body = s[lp + 1:rp]
        defs = []
        buf = []
        depth = 0
        for ch in body:
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    return u.inv(tid, "bad_input")
                buf.append(ch)
            elif ch == "," and depth == 0:
                defs.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        if depth != 0:
            return u.inv(tid, "bad_input")
        if buf:
            defs.append("".join(buf).strip())
        if not defs or any(not x for x in defs):
            return u.inv(tid, "bad_input")
        tmap = {
            "INT": "int", "INTEGER": "int", "BIGINT": "int", "SMALLINT": "int",
            "VARCHAR": "str", "TEXT": "str", "CHAR": "str", "UUID": "str",
            "BOOLEAN": "bool", "BOOL": "bool",
            "DECIMAL": "Decimal", "NUMERIC": "Decimal",
            "FLOAT": "float", "DOUBLE": "float", "REAL": "float",
            "TIMESTAMP": "datetime", "DATETIME": "datetime", "DATE": "date",
            "JSON": "dict", "JSONB": "dict",
        }
        req_fields = []
        opt_fields = []
        seen = set()
        for df in defs:
            toks = df.split()
            if len(toks) < 2:
                return u.inv(tid, "bad_input")
            cn = toks[0]
            if cn in seen or any(not (c.isalnum() or c == "_") for c in cn):
                return u.inv(tid, "bad_input")
            seen.add(cn)
            raw_t = toks[1].upper()
            base_t = raw_t[:raw_t.find("(")] if "(" in raw_t else raw_t
            if base_t not in tmap:
                return u.inv(tid, "bad_input")
            py_t = tmap[base_t]
            rest_u = " ".join(toks[2:]).upper()
            is_req = ("NOT NULL" in rest_u) or ("PRIMARY KEY" in rest_u)
            if is_req:
                req_fields.append(f"    {cn}: {py_t}")
            else:
                opt_fields.append(f"    {cn}: {py_t} | None = None")
        lines = (["@dataclass", f"class {cls_name}:"] if style == "dataclass" else [f"class {cls_name}(BaseModel):"])
        lines.extend(req_fields + opt_fields)
        out = {
            "task_id": tid,
            "status": "valid",
            "class_name": cls_name,
            "col_count": len(seen),
            "nullable_count": len(opt_fields),
            "model_lines": lines,
            "models_ok": True,
        }
        return out

    RENDER_FNS = {
        "rust-serde-struct-gen": fn_render_rsd,
        "semver-range-resolve": fn_render_smv,
        "sql-migration-ddl": fn_render_smg,
        "sql-query-gen": fn_render_sqg,
        "sql-to-pydantic-models": fn_render_spy,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ast_cpx": "sw-ast-complexity-hotspots",
        "ast_dup": "sw-ast-duplicate-body-hash",
        "bzl_dep": "sw-bazel-unused-deps-audit",
        "cmk_pre": "sw-cmake-preset-toolchain-sync",
        "env_inv": "sw-code-env-read-inventory",
    }

    def fn_render_cpx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["src_tree"], 210)
        mcc = u.int_in(d["max_cc"], 1, 50)
        mdp = u.int_in(d["max_depth"], 1, 20)
        if None in (raw, mcc, mdp):
            return u.inv(tid, "bad_input")
        branch_kws = {"if", "elif", "for", "while", "case", "except", "catch", "and", "or"}
        funcs = []
        seen = set()
        for seg in raw.split("|"):
            s = seg.strip()
            if not s.startswith("fn ") or "{" not in s or not s.endswith("}"):
                return u.inv(tid, "bad_input")
            lb = s.find("{")
            nm = s[3:lb].strip()
            if not nm or nm in seen or any(not (c.isalnum() or c == "_") for c in nm):
                return u.inv(tid, "bad_input")
            seen.add(nm)
            body = s[lb + 1:-1]
            depth = 0
            max_d = 0
            tok_buf = []
            cc = 1
            for ch in body:
                if ch == "{":
                    if tok_buf:
                        if "".join(tok_buf) in branch_kws:
                            cc += 1
                        tok_buf = []
                    depth += 1
                    if depth > max_d:
                        max_d = depth
                elif ch == "}":
                    if tok_buf:
                        if "".join(tok_buf) in branch_kws:
                            cc += 1
                        tok_buf = []
                    depth -= 1
                    if depth < 0:
                        return u.inv(tid, "bad_input")
                elif ch.isalnum() or ch == "_":
                    tok_buf.append(ch)
                else:
                    if tok_buf:
                        if "".join(tok_buf) in branch_kws:
                            cc += 1
                        tok_buf = []
            if tok_buf and "".join(tok_buf) in branch_kws:
                cc += 1
            if depth != 0:
                return u.inv(tid, "bad_input")
            funcs.append({"name": nm, "cc": cc, "depth": max_d})
        if not funcs:
            return u.inv(tid, "bad_input")
        hot = [f for f in funcs if f["cc"] > mcc or f["depth"] > mdp]
        hot.sort(key=lambda f: (-f["cc"], -f["depth"], f["name"]))
        out = {
            "task_id": tid,
            "status": "valid",
            "func_count": len(funcs),
            "hotspot_count": len(hot),
            "max_seen_cc": max(f["cc"] for f in funcs),
            "max_seen_depth": max(f["depth"] for f in funcs),
            "hotspots": hot,
            "clean_ast": len(hot) == 0,
        }
        return out

    def fn_render_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["funcs_spec"], 2400)
        if raw is None:
            return u.inv(tid, "bad_input")
        kws = {"return", "if", "else", "for", "while", "let", "var", "const", "and", "or", "not", "true", "false", "null"}
        def _is_id(s):
            return 1 <= len(s) <= 32 and s.isascii() and (s[0].isalpha() or s[0] == "_") and all(c.isalnum() or c == "_" for c in s)
        def _lex(body):
            toks = []
            i, n = 0, len(body)
            while i < n:
                ch = body[i]
                if ch.isspace():
                    i += 1
                elif ch.isascii() and (ch.isalpha() or ch == "_"):
                    j = i + 1
                    while j < n and body[j].isascii() and (body[j].isalnum() or body[j] == "_"):
                        j += 1
                    toks.append(("ID", body[i:j]))
                    i = j
                elif "0" <= ch <= "9":
                    j = i + 1
                    while j < n and "0" <= body[j] <= "9":
                        j += 1
                    toks.append(("NUM", body[i:j]))
                    i = j
                elif body[i:i + 2] in ("==", "!=", "<=", ">="):
                    toks.append(("OP", body[i:i + 2]))
                    i += 2
                elif ch in "+-*/=<>(),;":
                    toks.append(("OP", ch))
                    i += 1
                else:
                    return None
            return toks
        fdefs = raw.split("|")
        if not (1 <= len(fdefs) <= 20):
            return u.inv(tid, "bad_ast")
        seen_fn = set()
        sig_groups = {}
        for fdef in fdefs:
            s = fdef.strip()
            lp = s.find("(")
            rp = s.find(")", lp + 1) if lp != -1 else -1
            lb = s.find("{", rp + 1) if rp != -1 else -1
            if lp <= 0 or rp == -1 or lb == -1 or not s.endswith("}") or s[rp + 1:lb].strip() != "":
                return u.inv(tid, "bad_ast")
            fname = s[:lp].strip()
            if not _is_id(fname) or fname in seen_fn:
                return u.inv(tid, "bad_ast")
            p_raw = s[lp + 1:rp].strip()
            params = []
            if p_raw:
                for p in p_raw.split(","):
                    ps = p.strip()
                    if not _is_id(ps) or ps in kws or ps in params:
                        return u.inv(tid, "bad_ast")
                    params.append(ps)
            if len(params) > 8:
                return u.inv(tid, "bad_ast")
            body = s[lb + 1:-1].strip()
            if not body or "{" in body or "}" in body:
                return u.inv(tid, "bad_ast")
            toks = _lex(body)
            if not toks:
                return u.inv(tid, "bad_ast")
            seen_fn.add(fname)
            env = {p: f"$p{idx}" for idx, p in enumerate(params)}
            v_cnt = 0
            x_cnt = 0
            norm = []
            nt = len(toks)
            for idx, (kind, val) in enumerate(toks):
                if kind != "ID":
                    norm.append(val)
                    continue
                if val in kws:
                    norm.append(val)
                    continue
                if val in env:
                    norm.append(env[val])
                    continue
                nxt = toks[idx + 1] if idx + 1 < nt else None
                prv = toks[idx - 1] if idx > 0 else None
                if nxt == ("OP", "("):
                    norm.append(val)
                elif (prv == ("ID", "let") or prv == ("ID", "var") or prv == ("ID", "const") or nxt == ("OP", "=")):
                    env[val] = f"$v{v_cnt}"
                    v_cnt += 1
                    norm.append(env[val])
                else:
                    env[val] = f"$x{x_cnt}"
                    x_cnt += 1
                    norm.append(env[val])
            sig = f"({len(params)}):{' '.join(norm)}"
            sig_groups.setdefault(sig, []).append(fname)
        clusters = []
        dup_n = 0
        for sig, names in sig_groups.items():
            if len(names) >= 2:
                sn = sorted(names)
                clusters.append({"signature": sig, "functions": sn})
                dup_n += len(sn)
        clusters.sort(key=lambda c: c["functions"][0])
        return {
            "task_id": tid,
            "status": "valid",
            "func_count": len(seen_fn),
            "unique_bodies": len(sig_groups),
            "duplicate_count": dup_n,
            "clusters": clusters,
            "no_clones": len(clusters) == 0,
        }

    def fn_render_bzl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["deps_tot"], 1, 200000)
        ud = u.int_in(d["unused_d"], 0, 200000)
        bd = u.int_in(d["broad_d"], 0, 200000)
        tn = u.int_in(d["targets_n"], 1, 50000)
        if None in (dt, ud, bd, tn) or ud + bd > dt:
            return u.inv(tid, "bad_input")
        clean_d = dt - ud - bd
        cbps = u.div_he(clean_d * 10000, dt)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_deps": clean_d,
            "clean_bps": cbps,
            "bazel_clean": ud == 0 and bd == 0,
        }

    def fn_render_cmk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ps = u.str_id(d["presets"], 240)
        ci = u.str_id(d["ci_matrix"], 160)
        if ps is None or ci is None:
            return u.inv(tid, "bad_input")
        good_gens = {"Ninja", "Ninja Multi-Config", "Unix Makefiles", "Visual Studio 17 2022", "Xcode"}
        single_cfg = {"Ninja", "Unix Makefiles"}
        defs = {}
        bad_gens = []
        miss_bt = []
        for seg in ps.split("|"):
            parts = seg.strip().split(";")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            name, gen, cv_raw = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if not name or any(c.isspace() for c in name) or name in defs:
                return u.inv(tid, "bad_input")
            cv = {}
            if cv_raw.lower() != "none":
                for kv in cv_raw.split(","):
                    t = kv.strip()
                    if "=" not in t:
                        return u.inv(tid, "bad_input")
                    k, v = t.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if not k or not v or k in cv:
                        return u.inv(tid, "bad_input")
                    cv[k] = v
            defs[name] = (gen, cv)
            if gen not in good_gens:
                bad_gens.append(name)
            if gen in single_cfg and "CMAKE_BUILD_TYPE" not in cv:
                miss_bt.append(name)
        ci_names = [x.strip() for x in ci.split(",") if x.strip()]
        if not defs or not ci_names:
            return u.inv(tid, "bad_input")
        miss_pre = sorted({x for x in ci_names if x not in defs})
        bad_gens = sorted(set(bad_gens))
        miss_bt = sorted(set(miss_bt))
        return {
            "task_id": tid,
            "status": "valid",
            "preset_count": len(defs),
            "ci_count": len(ci_names),
            "missing_presets": miss_pre,
            "bad_generators": bad_gens,
            "missing_build_type": miss_bt,
            "sync_ok": not (miss_pre or bad_gens or miss_bt),
        }

    def fn_render_ein(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.str_id(d["src_calls"], 210)
        ex = u.str_id(d["env_example"], 210)
        if sc is None or ex is None:
            return u.inv(tid, "bad_input")

        def _valid_var(v):
            return bool(v) and all(("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in v) and not ("0" <= v[0] <= "9")

        code_vars = set()
        for stmt in sc.split("|"):
            s = stmt.strip()
            if not s:
                return u.inv(tid, "bad_input")
            var = None
            for pfx in ("os.getenv('", "os.environ.get('", "os.environ['", "std::env::var('", "env::var('", "process.env['"):
                if s.startswith(pfx):
                    rest = s[len(pfx):]
                    q = rest.find("'")
                    if q > 0:
                        var = rest[:q]
                    break
            if var is None and s.startswith("process.env."):
                var = s[12:].strip()
            if var is None or not _valid_var(var):
                return u.inv(tid, "bad_input")
            code_vars.add(var)

        ex_vars = set()
        for line in ex.split("|"):
            ln = line.strip()
            if not ln or ln.startswith("#"):
                continue
            if "=" not in ln:
                return u.inv(tid, "bad_input")
            k = ln.split("=", 1)[0].strip()
            if not _valid_var(k):
                return u.inv(tid, "bad_input")
            ex_vars.add(k)

        missing = sorted(code_vars - ex_vars)
        unused = sorted(ex_vars - code_vars)
        matched = len(code_vars & ex_vars)
        out = {
            "task_id": tid,
            "status": "valid",
            "code_vars": sorted(code_vars),
            "missing_in_example": missing,
            "unused_in_example": unused,
            "match_bps": u.div_he(matched * 10000, len(code_vars)),
            "env_synced": len(missing) == 0 and len(unused) == 0,
        }
        return out

    RENDER_FNS = {
        "sw-ast-complexity-hotspots": fn_render_cpx,
        "sw-ast-duplicate-body-hash": fn_render_dup,
        "sw-bazel-unused-deps-audit": fn_render_bzl,
        "sw-cmake-preset-toolchain-sync": fn_render_cmk,
        "sw-code-env-read-inventory": fn_render_ein,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "cpp_cmk": "sw-cpp-cmake-target-modernize",
        "cpp_dox": "sw-cpp-doxygen-param-sync",
        "cpp_enm": "sw-cpp-enum-class-upgrade",
        "cpp_hdr": "sw-cpp-header-guard-lint",
        "cpp_iwy": "sw-cpp-iwyu-header-audit",
    }

    def fn_render_ctm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tg = u.int_in(d["targets"], 1, 5000)
        st = u.int_in(d["scoped_t"], 0, 5000)
        gd = u.int_in(d["glob_dir"], 0, 5000)
        cm = u.int_in(d["cmk_min"], 300, 500)
        if None in (tg, st, gd, cm) or st > tg:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(st * 10000, tg)
        return {
            "task_id": tid,
            "status": "valid",
            "scoped_bps": sbps,
            "legacy_t": tg - st,
            "modern_cmk": st == tg and gd == 0 and cm >= 320,
        }

    def fn_render_dox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["funcs"], 1, 50000)
        pn = u.int_in(d["params_n"], 1, 200000)
        dp = u.int_in(d["doc_p"], 0, 200000)
        ro = u.int_in(d["ret_ok"], 0, 50000)
        if None in (fn, pn, dp, ro) or dp > pn or ro > fn:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(dp * 10000, pn)
        rbps = u.div_he(ro * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "param_bps": pbps,
            "ret_bps": rbps,
            "dox_synced": dp == pn and ro == fn,
        }

    def fn_render_cen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["enums"], 1, 5000)
        se = u.int_in(d["scoped_e"], 0, 5000)
        cu = u.int_in(d["call_upd"], 0, 100000)
        ct = u.int_in(d["calls_tot"], 1, 100000)
        if None in (en, se, cu, ct) or se > en or cu > ct:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(se * 10000, en)
        cbps = u.div_he(cu * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "enum_bps": ebps,
            "call_bps": cbps,
            "upgraded": se == en and cu == ct,
        }

    def fn_render_hdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["headers"], 240)
        if raw is None:
            return u.inv(tid, "bad_input")
        def ok_mac(s):
            return bool(s) and (("A" <= s[0] <= "Z") or ("a" <= s[0] <= "z") or s[0] == "_") and all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c == "_" for c in s)
        seen_p = set()
        guard_counts = {}
        bad_g = []
        miss_ec = []
        segs = raw.split("|")
        for seg in segs:
            parts = [p.strip() for p in seg.split(";")]
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            path, ifn, dfn, exc = parts
            if not path or path.startswith("/") or ".." in path or any(c.isspace() for c in path):
                return u.inv(tid, "bad_input")
            if not (path.endswith(".h") or path.endswith(".hpp") or path.endswith(".hh")):
                return u.inv(tid, "bad_input")
            if path in seen_p or exc not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            seen_p.add(path)
            if ifn != "none" and not ok_mac(ifn):
                return u.inv(tid, "bad_input")
            if dfn != "none" and not ok_mac(dfn):
                return u.inv(tid, "bad_input")
            if ifn == "none" or dfn == "none" or ifn != dfn:
                bad_g.append(path)
            else:
                guard_counts[ifn] = guard_counts.get(ifn, 0) + 1
            if path.endswith(".h") and exc == "no":
                miss_ec.append(path)
        cols = sorted(k for k, v in guard_counts.items() if v > 1)
        bad_g = sorted(bad_g)
        miss_ec = sorted(miss_ec)
        return {
            "task_id": tid,
            "status": "valid",
            "header_count": len(segs),
            "bad_guards": bad_g,
            "collisions": cols,
            "missing_extern_c": miss_ec,
            "guards_clean": not (bad_g or cols or miss_ec),
        }

    def fn_render_iwy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tu_raw = u.str_id(d["tu_spec"], 600)
        hm_raw = u.str_id(d["header_map"], 1000)
        if None in (tu_raw, hm_raw):
            return u.inv(tid, "bad_input")
        def _ok_hdr(h):
            return (
                1 <= len(h) <= 64
                and not h.startswith("/")
                and ".." not in h
                and all(c.isascii() and (c.isalnum() or c in "._-/") for c in h)
            )
        def _ok_sym(s):
            return (
                1 <= len(s) <= 64
                and s.isascii()
                and (s[0].isalpha() or s[0] == "_")
                and all(c.isalnum() or c in "_:" for c in s)
            )
        tu = {}
        for rec in tu_raw.split("|"):
            if "=" not in rec:
                return u.inv(tid, "bad_tu")
            k, v = rec.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in tu:
                return u.inv(tid, "bad_tu")
            tu[k] = v
        if set(tu.keys()) != {"file", "includes", "used"}:
            return u.inv(tid, "bad_tu")
        fpath = tu["file"]
        if not _ok_hdr(fpath) or not fpath.endswith((".cc", ".cpp", ".cxx", ".c")):
            return u.inv(tid, "bad_tu")
        incs = []
        seen_inc = set()
        if tu["includes"] != "none":
            for h in tu["includes"].split(","):
                hs = h.strip()
                if not _ok_hdr(hs) or hs in seen_inc:
                    return u.inv(tid, "bad_tu")
                seen_inc.add(hs)
                incs.append(hs)
        used = []
        seen_u = set()
        if tu["used"] != "none":
            for s in tu["used"].split(","):
                ss = s.strip()
                if not _ok_sym(ss) or ss in seen_u:
                    return u.inv(tid, "bad_tu")
                seen_u.add(ss)
                used.append(ss)
        hmap = {}
        sym_providers = {}
        hrecs = hm_raw.split("|")
        if not (1 <= len(hrecs) <= 20):
            return u.inv(tid, "bad_map")
        for rec in hrecs:
            if ":" not in rec:
                return u.inv(tid, "bad_map")
            h, syms_s = rec.split(":", 1)
            h, syms_s = h.strip(), syms_s.strip()
            if not _ok_hdr(h) or h in hmap or not syms_s:
                return u.inv(tid, "bad_map")
            s_set = set()
            for s in syms_s.split(","):
                ss = s.strip()
                if not _ok_sym(ss) or ss in s_set:
                    return u.inv(tid, "bad_map")
                s_set.add(ss)
                sym_providers.setdefault(ss, []).append(h)
            hmap[h] = s_set
        unused = sorted(h for h in incs if h in hmap and not (hmap[h] & seen_u))
        unknown = sorted(h for h in incs if h not in hmap)
        missing_set = set()
        for sym in used:
            provs = sym_providers.get(sym)
            if provs and not any(p in seen_inc for p in provs):
                missing_set.add(min(provs))
        missing = sorted(missing_set)
        return {
            "task_id": tid,
            "status": "valid",
            "file": fpath,
            "include_count": len(incs),
            "unused_headers": unused,
            "missing_headers": missing,
            "unknown_headers": unknown,
            "iwyu_clean": not unused and not missing and not unknown,
        }

    RENDER_FNS = {
        "sw-cpp-cmake-target-modernize": fn_render_ctm,
        "sw-cpp-doxygen-param-sync": fn_render_dox,
        "sw-cpp-enum-class-upgrade": fn_render_cen,
        "sw-cpp-header-guard-lint": fn_render_hdr,
        "sw-cpp-iwyu-header-audit": fn_render_iwy,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "cpp_pkg": "sw-cpp-pkgconfig-pc-verify",
        "cpp_unq": "sw-cpp-raw-new-to-unique-ptr",
        "cpp_pin": "sw-cpp-vcpkg-conan-pin-audit",
        "flg_prn": "sw-dead-feature-branch-prune",
        "dep_sym": "sw-deprecated-symbol-callsites",
    }

    def fn_render_pcv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["fields"], 1, 200)
        vf = u.int_in(d["valid_f"], 0, 200)
        lo = u.int_in(d["libs_ok"], 0, 1000)
        lt = u.int_in(d["libs_tot"], 1, 1000)
        if None in (fl, vf, lo, lt) or vf > fl or lo > lt:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(vf * 10000, fl)
        lbps = u.div_he(lo * 10000, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "field_bps": fbps,
            "lib_bps": lbps,
            "pc_valid": vf == fl and lo == lt,
        }

    def fn_render_unq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["raw_news"], 1, 50000)
        pd = u.int_in(d["paired_d"], 0, 50000)
        co = u.int_in(d["conv_ok"], 0, 50000)
        lk = u.int_in(d["leaks_n"], 0, 50000)
        if None in (rn, pd, co, lk) or pd > rn or co > pd or lk > rn:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(co * 10000, rn)
        rem = rn - co
        return {
            "task_id": tid,
            "status": "valid",
            "conv_bps": cbps,
            "raw_left": rem,
            "raii_clean": rem == 0 and lk == 0,
        }

    def fn_render_cpn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkgs"], 1, 50000)
        pp = u.int_in(d["pinned_p"], 0, 50000)
        to = u.int_in(d["trip_ok"], 0, 50000)
        ba = u.int_in(d["base_age"], 0, 3650)
        if None in (pk, pp, to, ba) or pp > pk or to > pk:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pp * 10000, pk)
        tbps = u.div_he(to * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "pin_bps": pbps,
            "triplet_bps": tbps,
            "pins_clean": pp == pk and to == pk and ba <= 180,
        }

    def fn_render_prn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fraw = u.str_id(d["flags_spec"], 160)
        braw = u.str_id(d["branches_raw"], 210)
        if fraw is None or braw is None:
            return u.inv(tid, "bad_input")
        flags = {}
        for seg in fraw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or v not in ("0", "1", "?") or k in flags:
                return u.inv(tid, "bad_input")
            flags[k] = v
        pruned = []
        pruned_n = 0
        dyn_n = 0
        for seg in braw.split("|"):
            s = seg.strip()
            if not s.startswith("if "):
                return u.inv(tid, "bad_input")
            ti = s.find(" then ")
            ei = s.find(" else ", ti + 6) if ti > 3 else -1
            if ti <= 3 or ei < 0:
                return u.inv(tid, "bad_input")
            fn = s[3:ti].strip()
            t_br = s[ti + 6:ei].strip()
            e_br = s[ei + 6:].strip()
            if not fn or not t_br or not e_br:
                return u.inv(tid, "bad_input")
            fv = flags.get(fn, "?")
            if fv == "1":
                pruned.append(t_br)
                pruned_n += 1
            elif fv == "0":
                pruned.append(e_br)
                pruned_n += 1
            else:
                pruned.append(f"keep({fn})")
                dyn_n += 1
        out = {
            "task_id": tid,
            "status": "valid",
            "branch_count": len(pruned),
            "pruned_count": pruned_n,
            "dynamic_count": dyn_n,
            "pruned_stmts": pruned,
            "all_pruned": dyn_n == 0,
        }
        return out

    def fn_render_dsy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.str_id(d["dep_map"], 160)
        cs = u.str_id(d["callsites_raw"], 210)
        if dm is None or cs is None:
            return u.inv(tid, "bad_input")
        rmap = {}
        for seg in dm.split("|"):
            p = seg.strip()
            if "=>" not in p:
                return u.inv(tid, "bad_input")
            o, nw = p.split("=>", 1)
            o, nw = o.strip(), nw.strip()
            if not o or not nw or o in rmap:
                return u.inv(tid, "bad_input")
            rmap[o] = nw
        if not rmap:
            return u.inv(tid, "bad_input")
        tot = 0
        rewrites = []
        shims = set()
        for seg in cs.split("|"):
            p = seg.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            loc, expr = p.split("=", 1)
            loc, expr = loc.strip(), expr.strip()
            lp = expr.find("(")
            if not loc or "#" not in loc or lp <= 0:
                return u.inv(tid, "bad_input")
            callee = expr[:lp].strip()
            if not callee:
                return u.inv(tid, "bad_input")
            tot += 1
            if callee in rmap:
                nw = rmap[callee]
                rewrites.append({"loc": loc, "old": callee, "new": nw, "expr": nw + expr[expr.find("("):]})
                shims.add(callee)
        out = {
            "task_id": tid,
            "status": "valid",
            "total_calls": tot,
            "matched_calls": len(rewrites),
            "rewrite_bps": u.div_he(len(rewrites) * 10000, tot),
            "shim_symbols": sorted(shims),
            "rewrites": rewrites,
        }
        return out

    RENDER_FNS = {
        "sw-cpp-pkgconfig-pc-verify": fn_render_pcv,
        "sw-cpp-raw-new-to-unique-ptr": fn_render_unq,
        "sw-cpp-vcpkg-conan-pin-audit": fn_render_cpn,
        "sw-dead-feature-branch-prune": fn_render_prn,
        "sw-deprecated-symbol-callsites": fn_render_dsy,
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
