#!/usr/bin/env python3
"""Clean-room independent verifier for rust-serde-struct-gen."""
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

    def fn_check_rsd(tid, d, u):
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
        f = u.int_in(d["fields"], 1, 10000)
        dr = u.int_in(d["derive_ok"], 0, 2000)
        o = u.int_in(d["opt_f"], 0, 10000)
        s = u.int_in(d["structs_n"], 1, 2000)
        if any(v is None for v in (f, dr, o, s)) or dr > s or o > f:
            return u.inv(tid, "bad_input")
        rd = rhe(dr * 10000, s)
        ro = rhe(o * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["derive_bps"] = rd
        res["opt_bps"] = ro
        res["serde_ok"] = dr == s
        return res

    def fn_check_smv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cs = u.str_id(d["constraints"], 200)
        vs = u.str_id(d["versions"], 800)
        if cs is None or vs is None:
            return u.inv(tid, "bad_input")
        def parse_xyz(txt):
            segs = txt.split(".")
            if len(segs) != 3:
                return None
            nums = []
            for sg in segs:
                if not u.digits(sg) or len(sg) > 6 or (len(sg) > 1 and sg[0] == "0"):
                    return None
                nums.append(int(sg))
            return (nums[0], nums[1], nums[2])
        c_items = cs.split(",")
        if len(c_items) < 1 or len(c_items) > 8:
            return u.inv(tid, "bad_spec")
        preds = []
        for item in c_items:
            t = item.strip()
            if t.startswith(">="):
                op, rest = ">=", t[2:].strip()
            elif t.startswith("<="):
                op, rest = "<=", t[2:].strip()
            elif t.startswith(("^", "~", ">", "<", "=")):
                op, rest = t[0], t[1:].strip()
            else:
                return u.inv(tid, "bad_spec")
            tv = parse_xyz(rest)
            if tv is None:
                return u.inv(tid, "bad_spec")
            preds.append((op, tv))
        v_items = vs.split(",")
        if len(v_items) < 1 or len(v_items) > 40:
            return u.inv(tid, "bad_ver")
        seen = set()
        skipped = 0
        hits = []
        for item in v_items:
            raw_v = item.strip()
            if not raw_v or raw_v in seen:
                return u.inv(tid, "bad_ver")
            seen.add(raw_v)
            core = raw_v
            plus_i = core.find("+")
            if plus_i != -1:
                meta = core[plus_i + 1:]
                core = core[:plus_i]
                if not meta:
                    return u.inv(tid, "bad_ver")
                for ch in meta:
                    if not ch.isascii() or not (ch.isalnum() or ch in ".-"):
                        return u.inv(tid, "bad_ver")
            dash_i = core.find("-")
            is_pre = False
            if dash_i != -1:
                pr = core[dash_i + 1:]
                core = core[:dash_i]
                is_pre = True
                if not pr:
                    return u.inv(tid, "bad_ver")
                for seg in pr.split("."):
                    if not seg:
                        return u.inv(tid, "bad_ver")
                    for ch in seg:
                        if not ch.isascii() or not (ch.isalnum() or ch == "-"):
                            return u.inv(tid, "bad_ver")
            xyz = parse_xyz(core)
            if xyz is None:
                return u.inv(tid, "bad_ver")
            if is_pre:
                skipped += 1
                continue
            ok = True
            for op, ref in preds:
                if op == ">=":
                    ok = ok and (xyz >= ref)
                elif op == "<=":
                    ok = ok and (xyz <= ref)
                elif op == ">":
                    ok = ok and (xyz > ref)
                elif op == "<":
                    ok = ok and (xyz < ref)
                elif op == "=":
                    ok = ok and (xyz == ref)
                elif op == "~":
                    ok = ok and (ref <= xyz < (ref[0], ref[1] + 1, 0))
                else:
                    upper = (ref[0] + 1, 0, 0) if ref[0] > 0 else ((0, ref[1] + 1, 0) if ref[1] > 0 else (0, 0, ref[2] + 1))
                    ok = ok and (ref <= xyz < upper)
            if ok:
                hits.append((xyz, raw_v))
        hits.sort()
        top = hits[-1][1] if hits else None
        return {
            "task_id": tid,
            "status": "valid",
            "total_versions": len(v_items),
            "prerelease_skipped": skipped,
            "matched_count": len(hits),
            "highest": top,
            "resolved": top is not None,
        }

    def fn_check_smg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        spec_s = u.str_id(d["change_spec"], 1000)
        if spec_s is None:
            return u.inv(tid, "bad_input")
        banned = frozenset(("select", "insert", "update", "delete", "drop", "alter", "create", "table", "index", "where", "from", "union"))
        sql_t = frozenset(("INTEGER", "TEXT", "REAL", "BLOB", "NUMERIC"))
        def ok_name(nm):
            if not nm or len(nm) > 32 or nm in banned or not nm[0].isascii() or not nm[0].islower():
                return False
            for ch in nm:
                if not ch.isascii() or not (ch.islower() or ("0" <= ch <= "9") or ch == "_"):
                    return False
            return True
        recs = spec_s.split("|")
        if len(recs) < 1 or len(recs) > 12:
            return u.inv(tid, "bad_spec")
        ups = []
        downs = []
        rev_cnt = 0
        for row in recs:
            segs = [x.strip() for x in row.split(":")]
            op_k = segs[0]
            if op_k == "create_table" and len(segs) == 3:
                t_nm, c_raw = segs[1], segs[2]
                if not ok_name(t_nm) or not c_raw:
                    return u.inv(tid, "bad_spec")
                c_seen = set()
                defs = []
                for c_item in c_raw.split(","):
                    w = c_item.strip().split()
                    if len(w) == 2:
                        cn, ct, suf = w[0], w[1].upper(), ""
                    elif len(w) == 4 and w[2].upper() == "NOT" and w[3].upper() == "NULL":
                        cn, ct, suf = w[0], w[1].upper(), " NOT NULL"
                    else:
                        return u.inv(tid, "bad_spec")
                    if not ok_name(cn) or ct not in sql_t or cn in c_seen:
                        return u.inv(tid, "bad_spec")
                    c_seen.add(cn)
                    defs.append(cn + " " + ct + suf)
                ups.append("CREATE TABLE " + t_nm + " (" + ", ".join(defs) + ");")
                downs.append("DROP TABLE IF EXISTS " + t_nm + ";")
                rev_cnt += 1
            elif op_k == "add_col" and len(segs) == 4:
                t_nm, cn, ct = segs[1], segs[2], segs[3].upper()
                if not ok_name(t_nm) or not ok_name(cn) or ct not in sql_t:
                    return u.inv(tid, "bad_spec")
                ups.append(f"ALTER TABLE {t_nm} ADD COLUMN {cn} {ct};")
                downs.append(f"ALTER TABLE {t_nm} DROP COLUMN {cn};")
                rev_cnt += 1
            elif op_k == "create_index" and len(segs) == 4:
                i_nm, t_nm, c_raw = segs[1], segs[2], segs[3]
                if not ok_name(i_nm) or not ok_name(t_nm) or not c_raw:
                    return u.inv(tid, "bad_spec")
                cs = [x.strip() for x in c_raw.split(",")]
                if len(cs) != len(set(cs)) or any(not ok_name(c) for c in cs):
                    return u.inv(tid, "bad_spec")
                ups.append(f"CREATE INDEX {i_nm} ON {t_nm} ({', '.join(cs)});")
                downs.append(f"DROP INDEX IF EXISTS {i_nm};")
                rev_cnt += 1
            elif op_k == "drop_table" and len(segs) == 2:
                t_nm = segs[1]
                if not ok_name(t_nm):
                    return u.inv(tid, "bad_spec")
                ups.append(f"DROP TABLE {t_nm};")
                downs.append(f"-- IRREVERSIBLE: DROP TABLE {t_nm}")
            else:
                return u.inv(tid, "bad_spec")
        return {
            "task_id": tid,
            "status": "valid",
            "op_count": len(recs),
            "reversible_count": rev_cnt,
            "up_sql": ups,
            "down_sql": list(reversed(downs)),
            "fully_reversible": rev_cnt == len(recs),
        }

    def fn_check_sqg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.str_id(d["table"], 48)
        cs = u.str_id(d["cols"], 120)
        fs = u.str_id(d["filters"], 120)
        lm = u.int_in(d["limit"], 1, 1000)
        if any(x is None for x in (t, cs, fs, lm)):
            return u.inv(tid, "bad_input")
        bad_kw = ("drop", "delete", "insert", "update", "alter", "create", "pragma", "attach", "detach", "replace", "vacuum", "exec")
        def valid_id(name):
            if not name or not (name[0] == "_" or ("A" <= name[0] <= "Z") or ("a" <= name[0] <= "z")):
                return False
            for ch in name:
                if not (ch == "_" or ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9")):
                    return False
            return name.lower() not in bad_kw
        if not valid_id(t):
            return u.inv(tid, "bad_input")
        cl = [x.strip() for x in cs.split(",")]
        if not (1 <= len(cl) <= 12) or len(set(cl)) != len(cl) or any(not valid_id(x) for x in cl):
            return u.inv(tid, "bad_input")
        clauses = []
        params = []
        if fs.lower() != "none":
            for item in fs.split(";"):
                ps = item.strip().split()
                if len(ps) != 2:
                    return u.inv(tid, "bad_input")
                col, opr = ps[0], ps[1].upper()
                if not valid_id(col) or opr not in ("=", "!=", "<", "<=", ">", ">=", "LIKE"):
                    return u.inv(tid, "bad_input")
                clauses.append(col + " " + opr + " ?")
                params.append(col)
        q = "SELECT " + ", ".join(cl) + " FROM " + t
        if clauses:
            q = q + " WHERE " + " AND ".join(clauses)
        q = q + f" LIMIT {lm};"
        return {
            "task_id": tid,
            "status": "valid",
            "sql": q,
            "param_cols": params,
            "param_count": len(params),
            "read_only": True,
            "limit": lm,
        }

    def fn_check_spy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["ddl"], 220)
        st = d["style"]
        if raw is None or st not in ("pydantic", "dataclass"):
            return u.inv(tid, "bad_input")
        txt = raw.strip()
        if txt.endswith(";"):
            txt = txt[:-1].strip()
        if not txt.upper().startswith("CREATE TABLE "):
            return u.inv(tid, "bad_input")
        p1, p2 = txt.find("("), txt.rfind(")")
        if p1 <= 13 or p2 <= p1 or txt[p2 + 1:].strip():
            return u.inv(tid, "bad_input")
        tn = txt[13:p1].strip()
        if not tn or any(not (c.isalnum() or c == "_") for c in tn):
            return u.inv(tid, "bad_input")
        cname = "".join(w[:1].upper() + w[1:].lower() for w in tn.split("_") if w) or "Model"
        inner = txt[p1 + 1:p2]
        segs = []
        cur = []
        lvl = 0
        for c in inner:
            if c == "(":
                lvl += 1
                cur.append(c)
            elif c == ")":
                lvl -= 1
                if lvl < 0:
                    return u.inv(tid, "bad_input")
                cur.append(c)
            elif c == "," and lvl == 0:
                segs.append("".join(cur).strip())
                cur = []
            else:
                cur.append(c)
        if lvl != 0:
            return u.inv(tid, "bad_input")
        if cur:
            segs.append("".join(cur).strip())
        if not segs or any(not x for x in segs):
            return u.inv(tid, "bad_input")
        types = {
            "INT": "int", "INTEGER": "int", "BIGINT": "int", "SMALLINT": "int",
            "VARCHAR": "str", "TEXT": "str", "CHAR": "str", "UUID": "str",
            "BOOLEAN": "bool", "BOOL": "bool",
            "DECIMAL": "Decimal", "NUMERIC": "Decimal",
            "FLOAT": "float", "DOUBLE": "float", "REAL": "float",
            "TIMESTAMP": "datetime", "DATETIME": "datetime", "DATE": "date",
            "JSON": "dict", "JSONB": "dict",
        }
        rq, op, names = [], [], set()
        for seg in segs:
            ps = seg.split()
            if len(ps) < 2:
                return u.inv(tid, "bad_input")
            nm = ps[0]
            if nm in names or any(not (c.isalnum() or c == "_") for c in nm):
                return u.inv(tid, "bad_input")
            names.add(nm)
            tp = ps[1].upper()
            lp = tp.find("(")
            bt = tp[:lp] if lp >= 0 else tp
            if bt not in types:
                return u.inv(tid, "bad_input")
            pt = types[bt]
            tail = " ".join(ps[2:]).upper()
            if ("NOT NULL" in tail) or ("PRIMARY KEY" in tail):
                rq.append(f"    {nm}: {pt}")
            else:
                op.append(f"    {nm}: {pt} | None = None")
        hdr = ["@dataclass", f"class {cname}:"] if st == "dataclass" else [f"class {cname}(BaseModel):"]
        return {
            "task_id": tid,
            "status": "valid",
            "class_name": cname,
            "col_count": len(names),
            "nullable_count": len(op),
            "model_lines": hdr + rq + op,
            "models_ok": True,
        }

    CHECK_FNS = {
        "rust-serde-struct-gen": fn_check_rsd,
        "semver-range-resolve": fn_check_smv,
        "sql-migration-ddl": fn_check_smg,
        "sql-query-gen": fn_check_sqg,
        "sql-to-pydantic-models": fn_check_spy,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ast_cpx": "sw-ast-complexity-hotspots",
        "ast_dup": "sw-ast-duplicate-body-hash",
        "bzl_dep": "sw-bazel-unused-deps-audit",
        "cmk_pre": "sw-cmake-preset-toolchain-sync",
        "env_inv": "sw-code-env-read-inventory",
    }

    def fn_check_cpx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["src_tree"], 210)
        lim_cc = u.int_in(d["max_cc"], 1, 50)
        lim_dp = u.int_in(d["max_depth"], 1, 20)
        if any(x is None for x in (txt, lim_cc, lim_dp)):
            return u.inv(tid, "bad_input")
        kws = ("if", "elif", "for", "while", "case", "except", "catch", "and", "or")
        rows = []
        names = set()
        for blk in txt.split("|"):
            t = blk.strip()
            if not t.startswith("fn ") or not t.endswith("}"):
                return u.inv(tid, "bad_input")
            i0 = t.find("{")
            if i0 <= 3:
                return u.inv(tid, "bad_input")
            fn = t[3:i0].strip()
            if not fn or fn in names or any(not (c.isalnum() or c == "_") for c in fn):
                return u.inv(tid, "bad_input")
            names.add(fn)
            bd = t[i0 + 1:-1]
            cur_d = hi_d = 0
            for ch in bd:
                if ch == "{":
                    cur_d += 1
                    if cur_d > hi_d:
                        hi_d = cur_d
                elif ch == "}":
                    cur_d -= 1
                    if cur_d < 0:
                        return u.inv(tid, "bad_input")
            if cur_d != 0:
                return u.inv(tid, "bad_input")
            norm = "".join(c if (c.isalnum() or c == "_") else " " for c in bd)
            cc = 1 + sum(1 for w in norm.split() if w in kws)
            rows.append({"name": fn, "cc": cc, "depth": hi_d})
        if not rows:
            return u.inv(tid, "bad_input")
        hots = sorted([r for r in rows if r["cc"] > lim_cc or r["depth"] > lim_dp], key=lambda r: (-r["cc"], -r["depth"], r["name"]))
        return {
            "task_id": tid,
            "status": "valid",
            "func_count": len(rows),
            "hotspot_count": len(hots),
            "max_seen_cc": max(r["cc"] for r in rows),
            "max_seen_depth": max(r["depth"] for r in rows),
            "hotspots": hots,
            "clean_ast": len(hots) == 0,
        }

    def fn_check_dup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        src = u.str_id(d["funcs_spec"], 2400)
        if src is None:
            return u.inv(tid, "bad_input")
        reserved = frozenset(("return", "if", "else", "for", "while", "let", "var", "const", "and", "or", "not", "true", "false", "null"))
        def ok_id(tok):
            if not tok or len(tok) > 32 or not tok[0].isascii() or not (tok[0].isalpha() or tok[0] == "_"):
                return False
            for ch in tok:
                if not ch.isascii() or not (ch.isalnum() or ch == "_"):
                    return False
            return True
        def scan_body(txt):
            out = []
            pos = 0
            ln = len(txt)
            while pos < ln:
                c = txt[pos]
                if c.isspace():
                    pos += 1
                    continue
                if c.isascii() and (c.isalpha() or c == "_"):
                    k = pos + 1
                    while k < ln and txt[k].isascii() and (txt[k].isalnum() or txt[k] == "_"):
                        k += 1
                    out.append((1, txt[pos:k]))
                    pos = k
                elif "0" <= c <= "9":
                    k = pos + 1
                    while k < ln and "0" <= txt[k] <= "9":
                        k += 1
                    out.append((2, txt[pos:k]))
                    pos = k
                elif pos + 1 < ln and txt[pos:pos + 2] in ("==", "!=", "<=", ">="):
                    out.append((3, txt[pos:pos + 2]))
                    pos += 2
                elif c in "+-*/=<>(),;":
                    out.append((3, c))
                    pos += 1
                else:
                    return None
            return out
        items = src.split("|")
        if len(items) < 1 or len(items) > 20:
            return u.inv(tid, "bad_ast")
        names_seen = set()
        buckets = {}
        for item in items:
            t = item.strip()
            p0 = t.find("(")
            p1 = t.find(")", p0 + 1) if p0 > 0 else -1
            b0 = t.find("{", p1 + 1) if p1 > 0 else -1
            if p0 <= 0 or p1 < 0 or b0 < 0 or not t.endswith("}") or t[p1 + 1:b0].strip():
                return u.inv(tid, "bad_ast")
            fn = t[:p0].strip()
            if not ok_id(fn) or fn in names_seen:
                return u.inv(tid, "bad_ast")
            ps_txt = t[p0 + 1:p1].strip()
            plist = []
            if ps_txt:
                for raw_p in ps_txt.split(","):
                    pn = raw_p.strip()
                    if not ok_id(pn) or pn in reserved or pn in plist:
                        return u.inv(tid, "bad_ast")
                    plist.append(pn)
            if len(plist) > 8:
                return u.inv(tid, "bad_ast")
            b_txt = t[b0 + 1:-1].strip()
            if not b_txt or "{" in b_txt or "}" in b_txt:
                return u.inv(tid, "bad_ast")
            tk = scan_body(b_txt)
            if not tk:
                return u.inv(tid, "bad_ast")
            names_seen.add(fn)
            ren = {}
            for i_p, pn in enumerate(plist):
                ren[pn] = f"$p{i_p}"
            nv = 0
            nx = 0
            canon_t = []
            tot_t = len(tk)
            for idx in range(tot_t):
                knd, val = tk[idx]
                if knd != 1 or val in reserved:
                    canon_t.append(val)
                elif val in ren:
                    canon_t.append(ren[val])
                else:
                    nxt = tk[idx + 1] if idx + 1 < tot_t else (0, "")
                    prv = tk[idx - 1] if idx > 0 else (0, "")
                    if nxt == (3, "("):
                        canon_t.append(val)
                    elif prv in ((1, "let"), (1, "var"), (1, "const")) or nxt == (3, "="):
                        ren[val] = f"$v{nv}"
                        nv += 1
                        canon_t.append(ren[val])
                    else:
                        ren[val] = f"$x{nx}"
                        nx += 1
                        canon_t.append(ren[val])
            sig = f"({len(plist)}):" + " ".join(canon_t)
            buckets.setdefault(sig, []).append(fn)
        cl_list = []
        dups = 0
        for sig, fn_arr in buckets.items():
            if len(fn_arr) > 1:
                sf = sorted(fn_arr)
                cl_list.append({"signature": sig, "functions": sf})
                dups += len(sf)
        cl_list.sort(key=lambda x: x["functions"][0])
        return {
            "task_id": tid,
            "status": "valid",
            "func_count": len(names_seen),
            "unique_bodies": len(buckets),
            "duplicate_count": dups,
            "clusters": cl_list,
            "no_clones": not cl_list,
        }

    def fn_check_bzl(tid, d, u):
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
        dt = u.int_in(d["deps_tot"], 1, 200000)
        x = u.int_in(d["unused_d"], 0, 200000)
        b = u.int_in(d["broad_d"], 0, 200000)
        t = u.int_in(d["targets_n"], 1, 50000)
        if any(v is None for v in (dt, x, b, t)) or x + b > dt:
            return u.inv(tid, "bad_input")
        ok_d = dt - (x + b)
        rate = rhe(ok_d * 10000, dt)
        res = {"task_id": tid, "status": "valid"}
        res["clean_deps"] = ok_d
        res["clean_bps"] = rate
        res["bazel_clean"] = (x == 0) and (b == 0)
        return res

    def fn_check_cmk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p_txt = u.str_id(d["presets"], 240)
        c_txt = u.str_id(d["ci_matrix"], 160)
        if p_txt is None or c_txt is None:
            return u.inv(tid, "bad_input")
        ok_g = ("Ninja", "Ninja Multi-Config", "Unix Makefiles", "Visual Studio 17 2022", "Xcode")
        seen = {}
        bg = set()
        mbt = set()
        for row in p_txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            nm, gn, cvs = cols
            if not nm or any(c.isspace() for c in nm) or nm in seen:
                return u.inv(tid, "bad_input")
            vmap = {}
            if cvs.lower() != "none":
                for it in cvs.split(","):
                    s = it.strip()
                    eq = s.find("=")
                    if eq <= 0:
                        return u.inv(tid, "bad_input")
                    k, v = s[:eq].strip(), s[eq + 1:].strip()
                    if not k or not v or k in vmap:
                        return u.inv(tid, "bad_input")
                    vmap[k] = v
            seen[nm] = gn
            if gn not in ok_g:
                bg.add(nm)
            if gn in ("Ninja", "Unix Makefiles") and "CMAKE_BUILD_TYPE" not in vmap:
                mbt.add(nm)
        ci_list = [x.strip() for x in c_txt.split(",") if x.strip()]
        if not seen or not ci_list:
            return u.inv(tid, "bad_input")
        mp = sorted(set(x for x in ci_list if x not in seen))
        bg_l = sorted(bg)
        mbt_l = sorted(mbt)
        return {
            "task_id": tid,
            "status": "valid",
            "preset_count": len(seen),
            "ci_count": len(ci_list),
            "missing_presets": mp,
            "bad_generators": bg_l,
            "missing_build_type": mbt_l,
            "sync_ok": (len(mp) + len(bg_l) + len(mbt_l)) == 0,
        }

    def fn_check_ein(tid, d, u):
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
        src = u.str_id(d["src_calls"], 210)
        env = u.str_id(d["env_example"], 210)
        if src is None or env is None:
            return u.inv(tid, "bad_input")

        def ok_key(k):
            return bool(k) and k[0] not in "0123456789" and all(("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_" for c in k)

        cv = set()
        prefixes = ("os.getenv('", "os.environ.get('", "os.environ['", "std::env::var('", "env::var('", "process.env['")
        for item in src.split("|"):
            t = item.strip()
            if not t:
                return u.inv(tid, "bad_input")
            got = None
            for p in prefixes:
                if t.startswith(p):
                    e = t.find("'", len(p))
                    if e > len(p):
                        got = t[len(p):e]
                    break
            if got is None and t.startswith("process.env."):
                got = t[len("process.env."):].strip()
            if got is None or not ok_key(got):
                return u.inv(tid, "bad_input")
            cv.add(got)

        ev = set()
        for ln in env.split("|"):
            s = ln.strip()
            if not s or s[0] == "#":
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip()
            if not ok_key(k):
                return u.inv(tid, "bad_input")
            ev.add(k)

        miss = sorted(cv - ev)
        extra = sorted(ev - cv)
        hit = len(cv & ev)
        return {
            "task_id": tid,
            "status": "valid",
            "code_vars": sorted(cv),
            "missing_in_example": miss,
            "unused_in_example": extra,
            "match_bps": rhe(hit * 10000, len(cv)),
            "env_synced": (not miss) and (not extra),
        }

    CHECK_FNS = {
        "sw-ast-complexity-hotspots": fn_check_cpx,
        "sw-ast-duplicate-body-hash": fn_check_dup,
        "sw-bazel-unused-deps-audit": fn_check_bzl,
        "sw-cmake-preset-toolchain-sync": fn_check_cmk,
        "sw-code-env-read-inventory": fn_check_ein,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "cpp_cmk": "sw-cpp-cmake-target-modernize",
        "cpp_dox": "sw-cpp-doxygen-param-sync",
        "cpp_enm": "sw-cpp-enum-class-upgrade",
        "cpp_hdr": "sw-cpp-header-guard-lint",
        "cpp_iwy": "sw-cpp-iwyu-header-audit",
    }

    def fn_check_ctm(tid, d, u):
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
        t = u.int_in(d["targets"], 1, 5000)
        s = u.int_in(d["scoped_t"], 0, 5000)
        g = u.int_in(d["glob_dir"], 0, 5000)
        v = u.int_in(d["cmk_min"], 300, 500)
        if any(x is None for x in (t, s, g, v)) or s > t:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, t)
        old = t - s
        res = {"task_id": tid, "status": "valid"}
        res["scoped_bps"] = rate
        res["legacy_t"] = old
        res["modern_cmk"] = (old == 0) and (g == 0) and (v >= 320)
        return res

    def fn_check_dox(tid, d, u):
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
        f = u.int_in(d["funcs"], 1, 50000)
        p = u.int_in(d["params_n"], 1, 200000)
        dc = u.int_in(d["doc_p"], 0, 200000)
        r = u.int_in(d["ret_ok"], 0, 50000)
        if any(v is None for v in (f, p, dc, r)) or dc > p or r > f:
            return u.inv(tid, "bad_input")
        rp = rhe(dc * 10000, p)
        rr = rhe(r * 10000, f)
        out = {"task_id": tid, "status": "valid"}
        out["param_bps"] = rp
        out["ret_bps"] = rr
        out["dox_synced"] = (dc == p) and (r == f)
        return out

    def fn_check_cen(tid, d, u):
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
        e = u.int_in(d["enums"], 1, 5000)
        s = u.int_in(d["scoped_e"], 0, 5000)
        u_c = u.int_in(d["call_upd"], 0, 100000)
        t = u.int_in(d["calls_tot"], 1, 100000)
        if any(v is None for v in (e, s, u_c, t)) or s > e or u_c > t:
            return u.inv(tid, "bad_input")
        re_ = rhe(s * 10000, e)
        rc = rhe(u_c * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["enum_bps"] = re_
        res["call_bps"] = rc
        res["upgraded"] = (s == e) and (u_c == t)
        return res

    def fn_check_hdr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["headers"], 240)
        if txt is None:
            return u.inv(tid, "bad_input")
        def is_ident(sym):
            if not sym:
                return False
            c0 = sym[0]
            if not (c0 == "_" or ("A" <= c0 <= "Z") or ("a" <= c0 <= "z")):
                return False
            return all(ch == "_" or ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") for ch in sym)
        paths = set()
        g_cnt = {}
        bad = []
        no_ec = []
        rows = txt.split("|")
        for r in rows:
            f = [x.strip() for x in r.split(";")]
            if len(f) != 4:
                return u.inv(tid, "bad_input")
            pth, g1, g2, ec = f
            if not pth or pth[0] == "/" or ".." in pth or any(c.isspace() for c in pth):
                return u.inv(tid, "bad_input")
            if not (pth.endswith(".h") or pth.endswith(".hpp") or pth.endswith(".hh")):
                return u.inv(tid, "bad_input")
            if pth in paths or ec not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            paths.add(pth)
            if (g1 != "none" and not is_ident(g1)) or (g2 != "none" and not is_ident(g2)):
                return u.inv(tid, "bad_input")
            if g1 == "none" or g2 == "none" or g1 != g2:
                bad.append(pth)
            else:
                g_cnt[g1] = g_cnt.get(g1, 0) + 1
            if pth.endswith(".h") and ec != "yes":
                no_ec.append(pth)
        dups = sorted(k for k, n in g_cnt.items() if n >= 2)
        bad.sort()
        no_ec.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "header_count": len(rows),
            "bad_guards": bad,
            "collisions": dups,
            "missing_extern_c": no_ec,
            "guards_clean": (len(bad) + len(dups) + len(no_ec)) == 0,
        }

    def fn_check_iwy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        ts = u.str_id(d["tu_spec"], 600)
        hm = u.str_id(d["header_map"], 1000)
        if ts is None or hm is None:
            return u.inv(tid, "bad_input")
        def hdr_ok(p):
            if not p or len(p) > 64 or p[0] == "/" or ".." in p:
                return False
            for ch in p:
                if not ch.isascii() or not (ch.isalnum() or ch in "._-/"):
                    return False
            return True
        def sym_ok(s):
            if not s or len(s) > 64 or not s[0].isascii() or not (s[0].isalpha() or s[0] == "_"):
                return False
            for ch in s:
                if not ch.isascii() or not (ch.isalnum() or ch in "_:"):
                    return False
            return True
        t_kv = {}
        for row in ts.split("|"):
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_tu")
            kk, vv = row[:eq].strip(), row[eq + 1:].strip()
            if not kk or not vv or kk in t_kv:
                return u.inv(tid, "bad_tu")
            t_kv[kk] = vv
        if frozenset(t_kv.keys()) != frozenset(("file", "includes", "used")):
            return u.inv(tid, "bad_tu")
        src_f = t_kv["file"]
        if not hdr_ok(src_f) or not src_f.endswith((".cc", ".cpp", ".cxx", ".c")):
            return u.inv(tid, "bad_tu")
        inc_set = set()
        if t_kv["includes"] != "none":
            for h in t_kv["includes"].split(","):
                hh = h.strip()
                if not hdr_ok(hh) or hh in inc_set:
                    return u.inv(tid, "bad_tu")
                inc_set.add(hh)
        used_set = set()
        if t_kv["used"] != "none":
            for s in t_kv["used"].split(","):
                ss = s.strip()
                if not sym_ok(ss) or ss in used_set:
                    return u.inv(tid, "bad_tu")
                used_set.add(ss)
        hm_rows = hm.split("|")
        if len(hm_rows) < 1 or len(hm_rows) > 20:
            return u.inv(tid, "bad_map")
        provides = {}
        by_sym = {}
        for row in hm_rows:
            col = row.find(":")
            if col <= 0:
                return u.inv(tid, "bad_map")
            h_nm = row[:col].strip()
            s_raw = row[col + 1:].strip()
            if not hdr_ok(h_nm) or h_nm in provides or not s_raw:
                return u.inv(tid, "bad_map")
            sset = set()
            for tok in s_raw.split(","):
                sn = tok.strip()
                if not sym_ok(sn) or sn in sset:
                    return u.inv(tid, "bad_map")
                sset.add(sn)
                by_sym.setdefault(sn, []).append(h_nm)
            provides[h_nm] = sset
        un_h = sorted(h for h in inc_set if h in provides and not (provides[h] & used_set))
        unk_h = sorted(h for h in inc_set if h not in provides)
        miss_h = set()
        for s in used_set:
            ps = by_sym.get(s)
            if ps and not (inc_set & set(ps)):
                miss_h.add(sorted(ps)[0])
        miss_out = sorted(miss_h)
        return {
            "task_id": tid,
            "status": "valid",
            "file": src_f,
            "include_count": len(inc_set),
            "unused_headers": un_h,
            "missing_headers": miss_out,
            "unknown_headers": unk_h,
            "iwyu_clean": not (un_h or miss_out or unk_h),
        }

    CHECK_FNS = {
        "sw-cpp-cmake-target-modernize": fn_check_ctm,
        "sw-cpp-doxygen-param-sync": fn_check_dox,
        "sw-cpp-enum-class-upgrade": fn_check_cen,
        "sw-cpp-header-guard-lint": fn_check_hdr,
        "sw-cpp-iwyu-header-audit": fn_check_iwy,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "cpp_pkg": "sw-cpp-pkgconfig-pc-verify",
        "cpp_unq": "sw-cpp-raw-new-to-unique-ptr",
        "cpp_pin": "sw-cpp-vcpkg-conan-pin-audit",
        "flg_prn": "sw-dead-feature-branch-prune",
        "dep_sym": "sw-deprecated-symbol-callsites",
    }

    def fn_check_pcv(tid, d, u):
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
        f = u.int_in(d["fields"], 1, 200)
        v = u.int_in(d["valid_f"], 0, 200)
        lo = u.int_in(d["libs_ok"], 0, 1000)
        lt = u.int_in(d["libs_tot"], 1, 1000)
        if any(x is None for x in (f, v, lo, lt)) or v > f or lo > lt:
            return u.inv(tid, "bad_input")
        rf = rhe(v * 10000, f)
        rl = rhe(lo * 10000, lt)
        res = {"task_id": tid, "status": "valid"}
        res["field_bps"] = rf
        res["lib_bps"] = rl
        res["pc_valid"] = (v == f) and (lo == lt)
        return res

    def fn_check_unq(tid, d, u):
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
        r = u.int_in(d["raw_news"], 1, 50000)
        p = u.int_in(d["paired_d"], 0, 50000)
        c = u.int_in(d["conv_ok"], 0, 50000)
        l = u.int_in(d["leaks_n"], 0, 50000)
        if any(v is None for v in (r, p, c, l)) or p > r or c > p or l > r:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, r)
        left = r - c
        out = {"task_id": tid, "status": "valid"}
        out["conv_bps"] = rate
        out["raw_left"] = left
        out["raii_clean"] = (left == 0) and (l == 0)
        return out

    def fn_check_cpn(tid, d, u):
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
        p = u.int_in(d["pkgs"], 1, 50000)
        n = u.int_in(d["pinned_p"], 0, 50000)
        t = u.int_in(d["trip_ok"], 0, 50000)
        a = u.int_in(d["base_age"], 0, 3650)
        if any(v is None for v in (p, n, t, a)) or n > p or t > p:
            return u.inv(tid, "bad_input")
        rn = rhe(n * 10000, p)
        rt = rhe(t * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["pin_bps"] = rn
        res["triplet_bps"] = rt
        res["pins_clean"] = (n == p) and (t == p) and (a <= 180)
        return res

    def fn_check_prn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        fs = u.str_id(d["flags_spec"], 160)
        bs = u.str_id(d["branches_raw"], 210)
        if fs is None or bs is None:
            return u.inv(tid, "bad_input")
        fmap = {}
        for item in fs.split(";"):
            t = item.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not k or v not in ("0", "1", "?") or k in fmap:
                return u.inv(tid, "bad_input")
            fmap[k] = v
        res_s = []
        pn = dn = 0
        for item in bs.split("|"):
            t = item.strip()
            if not t.startswith("if "):
                return u.inv(tid, "bad_input")
            p1 = t.find(" then ")
            if p1 <= 3:
                return u.inv(tid, "bad_input")
            p2 = t.find(" else ", p1 + 6)
            if p2 < 0:
                return u.inv(tid, "bad_input")
            flg, tb, eb = t[3:p1].strip(), t[p1 + 6:p2].strip(), t[p2 + 6:].strip()
            if not flg or not tb or not eb:
                return u.inv(tid, "bad_input")
            val = fmap.get(flg, "?")
            if val == "1":
                res_s.append(tb)
                pn += 1
            elif val == "0":
                res_s.append(eb)
                pn += 1
            else:
                res_s.append("keep(" + flg + ")")
                dn += 1
        return {
            "task_id": tid,
            "status": "valid",
            "branch_count": len(res_s),
            "pruned_count": pn,
            "dynamic_count": dn,
            "pruned_stmts": res_s,
            "all_pruned": dn == 0,
        }

    def fn_check_dsy(tid, d, u):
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
        dm = u.str_id(d["dep_map"], 160)
        cr = u.str_id(d["callsites_raw"], 210)
        if dm is None or cr is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for item in dm.split("|"):
            ar = item.find("=>")
            if ar <= 0:
                return u.inv(tid, "bad_input")
            k, v = item[:ar].strip(), item[ar + 2:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if not mp:
            return u.inv(tid, "bad_input")
        cnt = 0
        rws = []
        sh = set()
        for item in cr.split("|"):
            eq = item.find("=")
            if eq <= 0 or "#" not in item[:eq]:
                return u.inv(tid, "bad_input")
            loc, ex = item[:eq].strip(), item[eq + 1:].strip()
            lp = ex.find("(")
            if not loc or lp <= 0:
                return u.inv(tid, "bad_input")
            cnt += 1
            fn = ex[:lp].strip()
            if fn in mp:
                sh.add(fn)
                rws.append({"loc": loc, "old": fn, "new": mp[fn], "expr": mp[fn] + ex[lp:]})
        return {
            "task_id": tid,
            "status": "valid",
            "total_calls": cnt,
            "matched_calls": len(rws),
            "rewrite_bps": rhe(len(rws) * 10000, cnt),
            "shim_symbols": sorted(sh),
            "rewrites": rws,
        }

    CHECK_FNS = {
        "sw-cpp-pkgconfig-pc-verify": fn_check_pcv,
        "sw-cpp-raw-new-to-unique-ptr": fn_check_unq,
        "sw-cpp-vcpkg-conan-pin-audit": fn_check_cpn,
        "sw-dead-feature-branch-prune": fn_check_prn,
        "sw-deprecated-symbol-callsites": fn_check_dsy,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "JSON samples to compiling Rust serde structs": "rust-serde-struct-gen",
  "SemVer constraints + version list to highest matching release": "semver-range-resolve",
  "Schema change spec to paired up/down SQLite DDL migration": "sql-migration-ddl",
  "Natural language to verified read-only SQLite query": "sql-query-gen",
  "SQL CREATE TABLE DDL to typed Python Pydantic/dataclass models": "sql-to-pydantic-models",
  "Source tree AST functions to cyclomatic & nesting-depth hotspot JSON": "sw-ast-complexity-hotspots",
  "Alpha-normalized function ASTs to structural code-clone cluster JSON": "sw-ast-duplicate-body-hash",
  "BUILD.bazel targets + source imports to unused & over-broad deps list": "sw-bazel-unused-deps-audit",
  "CMakePresets.json + CI matrix to missing generator & cacheVar audit": "sw-cmake-preset-toolchain-sync",
  "Source AST os.getenv/process.env/std::env calls to .env.example sync diff": "sw-code-env-read-inventory",
  "Legacy global CMakeLists.txt to modern target-scoped CMake directives": "sw-cpp-cmake-target-modernize",
  "C++ header declarations + Doxygen comments to @param/@return sync check": "sw-cpp-doxygen-param-sync",
  "Unscoped C++ C-style enums to strongly typed enum class refactor": "sw-cpp-enum-class-upgrade",
  "C/C++ .h/.hpp headers to #ifndef guard collision & extern C audit": "sw-cpp-header-guard-lint",
  "C++ compile_commands.json + #include tree to unused-header report": "sw-cpp-iwyu-header-audit",
  "Build install layout + .pc.in template to validated pkg-config .pc file": "sw-cpp-pkgconfig-pc-verify",
  "C++ local raw new/delete pairs to std::make_unique RAII refactor": "sw-cpp-raw-new-to-unique-ptr",
  "vcpkg.json / conanfile.txt + baseline JSON to unpinned triplet audit": "sw-cpp-vcpkg-conan-pin-audit",
  "Constant-true/false feature flags + source AST to pruned dead-branch diff": "sw-dead-feature-branch-prune",
  "Deprecated API map + repo AST to callsite rewrite & shim plan": "sw-deprecated-symbol-callsites"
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Reply with compact one-line JSON only."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Reply with compact one-line JSON only."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Reply with compact one-line JSON only."]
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
                    if "," in _sv or ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("A quoted value is ONE string: keep commas, semicolons, and pipes inside that string and never turn them into an array.")
            if has_quoted_kw:
                hints.append("Keep a quoted bullet value as a JSON string even when it reads like a keyword or number; never unquote it.")
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings exactly character-for-character (do not shorten them).")
            if has_esc:
                hints.append("Preserve \\n and \\t escapes verbatim; never double-escape them.")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_delim_str or has_pad_or_long_str or has_unbal:
                hints.append("For a quoted bullet, emit only the text between its outer quote marks as the JSON string: never keep quote marks inside the value, never add another pair of quotes or backslashes, and never trim spaces.")
        hints.append("Start your reply with '{' and end with '}'. Reply with compact one-line JSON only (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
    return []

def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: mismatch vs expected for {case_obj.get('id')}"]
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
