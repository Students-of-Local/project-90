#!/usr/bin/env python3
"""Deterministic renderer for sw-py-pydantic-v1-to-v2."""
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

    def fn_render_pyd_v2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines or not any(ln.startswith("class ") and "BaseModel" in ln for ln in lines):
            return u.inv(tid, "bad_input")
        cfg_map = {
            "orm_mode=True": "from_attributes=True",
            "allow_mutation=False": "frozen=True",
            "anystr_strip_whitespace=True": "str_strip_whitespace=True",
            "allow_population_by_field_name=True": "populate_by_name=True",
            "extra='forbid'": "extra='forbid'",
        }
        meth_map = (
            (".dict(", ".model_dump("),
            (".json(", ".model_dump_json("),
            (".parse_obj(", ".model_validate("),
            (".schema(", ".model_json_schema("),
            (".copy(", ".model_copy("),
        )
        in_cfg = False
        cfg_entries = []
        val_rewrites = 0
        meth_rewrites = 0
        patch = []
        for ln in lines:
            if ln.startswith("class Config"):
                in_cfg = True
                continue
            if in_cfg and (ln.startswith("@") or ln.startswith("def ") or ln.startswith("class ") or ln.startswith(".")):
                in_cfg = False
            if in_cfg:
                compact = ln.replace(" ", "")
                if compact in cfg_map:
                    cfg_entries.append(cfg_map[compact])
            if ln.startswith("@validator("):
                val_rewrites += 1
                patch.append("@field_validator(" + ln[len("@validator("):])
            elif ln.startswith("@root_validator"):
                val_rewrites += 1
                patch.append("@model_validator(mode='after')")
            for old_m, new_m in meth_map:
                if old_m in ln:
                    meth_rewrites += 1
                    patch.append(old_m + "->" + new_m)
        if cfg_entries:
            patch.insert(0, "model_config=ConfigDict(" + ",".join(cfg_entries) + ")")
        total_v1 = len(cfg_entries) + val_rewrites + meth_rewrites
        return {
            "task_id": tid,
            "status": "valid",
            "config_entries": cfg_entries,
            "validator_rewrites": val_rewrites,
            "method_rewrites": meth_rewrites,
            "v2_patch": patch,
            "ready_v2": total_v1 == 0,
        }

    def fn_render_pyt_fix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cf = u.str_id(d["conftest"], 220)
        ts = u.str_id(d["tests"], 220)
        if cf is None or ts is None:
            return u.inv(tid, "bad_input")
        ranks = {"function": 0, "class": 1, "module": 2, "package": 3, "session": 4}
        fixtures = {}
        for entry in cf.split("|"):
            e = entry.strip()
            if not e or "=" not in e or "(" not in e or not e.endswith(")"):
                return u.inv(tid, "bad_input")
            fname, rhs = e.split("=", 1)
            fname = fname.strip()
            lp = rhs.find("(")
            scope = rhs[:lp].strip()
            dep_str = rhs[lp + 1:-1].strip()
            if not fname or fname in fixtures or scope not in ranks:
                return u.inv(tid, "bad_input")
            deps = [x.strip() for x in dep_str.split(",") if x.strip()] if dep_str else []
            fixtures[fname] = (scope, deps)
        if not fixtures:
            return u.inv(tid, "bad_input")
        direct_used = set()
        for t_entry in ts.split("|"):
            te = t_entry.strip()
            if not te or "(" not in te or not te.endswith(")"):
                return u.inv(tid, "bad_input")
            lp = te.find("(")
            tname = te[:lp].strip()
            if not tname:
                return u.inv(tid, "bad_input")
            args_s = te[lp + 1:-1].strip()
            if args_s:
                for a in args_s.split(","):
                    aa = a.strip()
                    if aa:
                        direct_used.add(aa)
        used = set()
        stack = [x for x in direct_used if x in fixtures]
        while stack:
            cur = stack.pop()
            if cur in used:
                continue
            used.add(cur)
            for dp in fixtures[cur][1]:
                if dp in fixtures and dp not in used:
                    stack.append(dp)
        mismatches = []
        unk_deps = []
        for fn, (sc, dps) in fixtures.items():
            for dp in dps:
                if dp not in fixtures:
                    unk_deps.append(fn + "->" + dp)
                elif ranks[sc] > ranks[fixtures[dp][0]]:
                    mismatches.append(fn + ">" + dp)
        unused = sorted(f for f in fixtures if f not in used)
        mismatches.sort()
        unk_deps.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "fixture_count": len(fixtures),
            "unused_fixtures": unused,
            "scope_mismatches": mismatches,
            "unknown_deps": unk_deps,
            "clean": (not unused) and (not mismatches) and (not unk_deps),
        }

    def fn_render_py_lock(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkgs"], 1, 10**6)
        up = u.int_in(d["unpinned"], 0, 10**6)
        nh = u.int_in(d["no_hash"], 0, 10**6)
        if None in (pk, up, nh) or up > pk or nh > pk:
            return u.inv(tid, "bad_input")
        risky = up + nh
        bps = u.div_he(risky * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "risky_cnt": risky,
            "risk_bps": bps,
            "locked": risky == 0,
        }

    def fn_render_py_sql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["py_src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        cur_fn = None
        loaders = []
        consts = []
        p_cnt = 0
        unsafe = 0
        verbs = ("SELECT ", "INSERT ", "UPDATE ", "DELETE ")
        for ln in lines:
            if ln.startswith("def ") and "(" in ln:
                cur_fn = ln[4:ln.find("(")].strip()
                if not cur_fn or any(not (c.isalnum() or c == "_") for c in cur_fn):
                    return u.inv(tid, "bad_input")
            elif ln.startswith("sql=") and cur_fn:
                q = ln[4:].strip()
                if q.startswith("f'") or ".format(" in q or " + " in q:
                    unsafe += 1
                qu = q.upper()
                if not any(v in qu for v in verbs):
                    return u.inv(tid, "bad_input")
                loaders.append(cur_fn + ".sql")
                consts.append(cur_fn.upper() + "_SQL")
                p_cnt += q.count("%s") + q.count("?")
                i = 0
                while i < len(q):
                    if q[i] == ":" and i + 1 < len(q) and (q[i + 1].isalpha() or q[i + 1] == "_"):
                        p_cnt += 1
                        i += 2
                        while i < len(q) and (q[i].isalnum() or q[i] == "_"):
                            i += 1
                        continue
                    if q[i] == "$" and i + 1 < len(q) and "0" <= q[i + 1] <= "9":
                        p_cnt += 1
                        i += 2
                        while i < len(q) and "0" <= q[i] <= "9":
                            i += 1
                        continue
                    i += 1
            else:
                return u.inv(tid, "bad_input")
        if not loaders:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": len(loaders),
            "loader_names": loaders,
            "const_names": consts,
            "param_count": p_cnt,
            "unsafe_interp": unsafe,
            "extract_ok": unsafe == 0,
        }

    def fn_render_py_star(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mname = u.str_id(d["mod_name"], 60)
        exps = u.str_id(d["exports"], 200)
        src = u.str_id(d["src"], 220)
        if None in (mname, exps, src):
            return u.inv(tid, "bad_input")
        if any(not (c.isalnum() or c in "._") for c in mname):
            return u.inv(tid, "bad_input")
        exp_list = []
        for e in exps.split(","):
            es = e.strip()
            if not es or any(not (c.isalnum() or c == "_") for c in es) or es in exp_list:
                return u.inv(tid, "bad_input")
            exp_list.append(es)
        if not exp_list:
            return u.inv(tid, "bad_input")
        star_stmt = "from " + mname + " import *"
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if star_stmt not in lines:
            return u.inv(tid, "bad_input")
        toks = set()
        for ln in lines:
            if ln == star_stmt:
                continue
            code = ln.split("#", 1)[0]
            i = 0
            n = len(code)
            while i < n:
                if code[i] == "'":
                    j = code.find("'", i + 1)
                    i = n if j == -1 else j + 1
                    continue
                if code[i].isalpha() or code[i] == "_":
                    j = i + 1
                    while j < n and (code[j].isalnum() or code[j] == "_"):
                        j += 1
                    toks.add(code[i:j])
                    i = j
                else:
                    i += 1
        used = sorted(s for s in exp_list if s in toks)
        unused = sorted(s for s in exp_list if s not in toks)
        imp = ("from " + mname + " import " + ", ".join(used)) if used else ""
        return {
            "task_id": tid,
            "status": "valid",
            "used_symbols": used,
            "unused_exports": unused,
            "explicit_import": imp,
            "used_count": len(used),
            "expanded_ok": len(used) > 0,
        }

    RENDER_FNS = {
        "sw-py-pydantic-v1-to-v2": fn_render_pyd_v2,
        "sw-py-pytest-fixture-scope-audit": fn_render_pyt_fix,
        "sw-py-req-vs-lock-hash-audit": fn_render_py_lock,
        "sw-py-sql-string-to-query-const": fn_render_py_sql,
        "sw-py-star-import-expand": fn_render_py_star,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "py_tox": "sw-py-tox-pyproject-matrix-sync",
        "re_dos": "sw-regex-redos-safety-scan",
        "rt_pin": "sw-runtime-pin-files-sync",
        "rs_bld": "sw-rust-buildrs-rerun-check",
        "rs_dup": "sw-rust-cargo-lock-dup-audit",
    }

    def fn_render_py_tox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pp = u.str_id(d["pyproject"], 120)
        tx = u.str_id(d["tox_envlist"], 120)
        if pp is None or tx is None:
            return u.inv(tid, "bad_input")
        if pp.startswith("requires-python="):
            spec_s = pp[len("requires-python="):].strip()
        else:
            return u.inv(tid, "bad_input")
        if not spec_s:
            return u.inv(tid, "bad_input")

        def parse_py(v):
            parts = v.strip().split(".")
            if len(parts) != 2 or not u.digits(parts[0]) or not u.digits(parts[1]):
                return None
            mj, mn = int(parts[0]), int(parts[1])
            if mj != 3 or not (7 <= mn <= 15):
                return None
            return mn

        allowed = set(range(8, 15))
        for clause in spec_s.split(","):
            c = clause.strip()
            if not c:
                return u.inv(tid, "bad_input")
            op = ""
            for cand in (">=", "<=", "!=", "==", ">", "<"):
                if c.startswith(cand):
                    op = cand
                    break
            if not op:
                return u.inv(tid, "bad_input")
            mn = parse_py(c[len(op):])
            if mn is None:
                return u.inv(tid, "bad_input")
            if op == ">=":
                allowed = {x for x in allowed if x >= mn}
            elif op == ">":
                allowed = {x for x in allowed if x > mn}
            elif op == "<=":
                allowed = {x for x in allowed if x <= mn}
            elif op == "<":
                allowed = {x for x in allowed if x < mn}
            elif op == "!=":
                allowed.discard(mn)
            elif op == "==":
                allowed = {x for x in allowed if x == mn}
        if not allowed:
            return u.inv(tid, "bad_input")

        def parse_env_tok(tok):
            t = tok.strip()
            if t.startswith("py3") and u.digits(t[3:]):
                v = int(t[3:])
                return v if 7 <= v <= 15 else None
            if t.startswith("3.") and u.digits(t[2:]):
                v = int(t[2:])
                return v if 7 <= v <= 15 else None
            return None

        tox_set = set()
        for part in tx.split(","):
            p = part.strip()
            if not p:
                return u.inv(tid, "bad_input")
            if "-" in p:
                a, b = p.split("-", 1)
                va, vb = parse_env_tok(a), parse_env_tok(b)
                if va is None or vb is None or va > vb:
                    return u.inv(tid, "bad_input")
                for x in range(va, vb + 1):
                    tox_set.add(x)
            else:
                v = parse_env_tok(p)
                if v is None:
                    return u.inv(tid, "bad_input")
                tox_set.add(v)
        if not tox_set:
            return u.inv(tid, "bad_input")
        fmt = lambda s: [f"3.{x}" for x in sorted(s)]
        missing = sorted(allowed - tox_set)
        extra = sorted(tox_set - allowed)
        return {
            "task_id": tid,
            "status": "valid",
            "pyproject_versions": fmt(allowed),
            "tox_versions": fmt(tox_set),
            "missing_in_tox": fmt(missing),
            "unsupported_in_tox": fmt(extra),
            "in_sync": (not missing) and (not extra),
        }

    def fn_render_re_dos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["patterns"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        items = []
        seen = set()
        for seg in raw.split(";"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            pid, pat = s.split("=", 1)
            pid, pat = pid.strip(), pat.strip()
            if not pid or not pat or pid in seen:
                return u.inv(tid, "bad_input")
            seen.add(pid)
            items.append((pid, pat))
        if not items:
            return u.inv(tid, "bad_input")

        def is_unbounded_quant(pat, pos):
            if pos >= len(pat):
                return False, pos
            ch = pat[pos]
            if ch in ("+", "*"):
                return True, pos + 1
            if ch == "{":
                rb = pat.find("}", pos + 1)
                if rb > pos + 1:
                    inner = pat[pos + 1:rb]
                    if "," in inner:
                        lo, hi = inner.split(",", 1)
                        if (not lo or u.digits(lo)) and (not hi or (u.digits(hi) and int(hi) >= 2)):
                            return True, rb + 1
            return False, pos

        vuln = []
        nested_q = 0
        backref_q = 0
        overlap_alt = 0
        for pid, pat in items:
            in_cc = False
            stack = []
            has_n = False
            has_b = False
            has_a = False
            i = 0
            n = len(pat)
            while i < n:
                c = pat[i]
                if c == "\\":
                    if i + 1 < n and not in_cc and "1" <= pat[i + 1] <= "9":
                        uq, _ = is_unbounded_quant(pat, i + 2)
                        if uq:
                            has_b = True
                    i += 2
                    continue
                if in_cc:
                    if c == "]":
                        in_cc = False
                    i += 1
                    continue
                if c == "[":
                    in_cc = True
                    i += 1
                    continue
                if c == "(":
                    stack.append([False, False])
                    i += 1
                    continue
                if c == "|" and stack:
                    stack[-1][1] = True
                    i += 1
                    continue
                if c == ")":
                    if not stack:
                        return u.inv(tid, "bad_input")
                    has_inner_q, has_inner_alt = stack.pop()
                    uq, nxt = is_unbounded_quant(pat, i + 1)
                    if uq:
                        if has_inner_q:
                            has_n = True
                        if has_inner_alt:
                            has_a = True
                        if stack:
                            stack[-1][0] = True
                        i = nxt
                    else:
                        if stack and has_inner_q:
                            stack[-1][0] = True
                        i += 1
                    continue
                uq, nxt = is_unbounded_quant(pat, i)
                if uq:
                    if stack:
                        stack[-1][0] = True
                    i = nxt
                    continue
                i += 1
            if stack or in_cc:
                return u.inv(tid, "bad_input")
            if has_n:
                nested_q += 1
            if has_b:
                backref_q += 1
            if has_a:
                overlap_alt += 1
            if has_n or has_b or has_a:
                vuln.append(pid)
        vuln.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pattern_count": len(items),
            "vulnerable_ids": vuln,
            "nested_quant_count": nested_q,
            "backref_count": backref_q,
            "overlap_alt_count": overlap_alt,
            "safe": len(vuln) == 0,
        }

    def fn_render_rt_pin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tv = u.str_id(d["tool_versions"], 160)
        mt = u.str_id(d["mise_toml"], 160)
        df = u.str_id(d["dot_files"], 160)
        if None in (tv, mt, df):
            return u.inv(tid, "bad_input")
        alias = {"nvmrc": "node", "python_version": "python", "ruby_version": "ruby", "go_version": "go"}

        def parse_kv(raw_s, map_alias):
            out = {}
            for part in raw_s.split(";"):
                p = part.strip()
                if not p or "=" not in p:
                    return None
                k, v = p.split("=", 1)
                k, v = k.strip().lower(), v.strip()
                if not k or not v:
                    return None
                if map_alias:
                    k = alias.get(k, k)
                if v.startswith("v") and len(v) > 1 and "0" <= v[1] <= "9":
                    v = v[1:]
                if k in out:
                    return None
                out[k] = v
            return out if out else None

        m1 = parse_kv(tv, False)
        m2 = parse_kv(mt, False)
        m3 = parse_kv(df, True)
        if None in (m1, m2, m3):
            return u.inv(tid, "bad_input")
        all_tools = sorted(set(m1) | set(m2) | set(m3))
        drifted = []
        synced = []
        for t in all_tools:
            vers = []
            for m in (m1, m2, m3):
                if t in m:
                    vers.append(m[t])
            if len(set(vers)) > 1:
                drifted.append(t)
            else:
                synced.append(t)
        sbps = u.div_he(len(synced) * 10000, len(all_tools))
        return {
            "task_id": tid,
            "status": "valid",
            "tool_count": len(all_tools),
            "synced_tools": synced,
            "drifted_tools": drifted,
            "sync_bps": sbps,
            "all_synced": len(drifted) == 0,
        }

    def fn_render_rs_bld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["reads"], 0, 10000)
        el = u.int_in(d["env_look"], 0, 10000)
        re_ = u.int_in(d["rerun_emit"], 0, 20000)
        if None in (rd, el, re_):
            return u.inv(tid, "bad_input")
        need = rd + el
        gap = max(0, need - re_)
        return {
            "task_id": tid,
            "status": "valid",
            "needed_emit": need,
            "missing_emit": gap,
            "clean": gap == 0,
        }

    def fn_render_rs_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["crates"], 1, 10**5)
        dc = u.int_in(d["dup_crates"], 0, 10**5)
        ev = u.int_in(d["extra_vers"], 0, 10**5)
        md = u.int_in(d["max_dups"], 0, 10**5)
        if None in (cr, dc, ev, md) or dc > cr:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dc * 10000, cr)
        over = max(0, dc - md)
        return {
            "task_id": tid,
            "status": "valid",
            "dup_bps": dbps,
            "over_cap": over,
            "extra_vers": ev,
            "pass_cap": dc <= md,
        }

    RENDER_FNS = {
        "sw-py-tox-pyproject-matrix-sync": fn_render_py_tox,
        "sw-regex-redos-safety-scan": fn_render_re_dos,
        "sw-runtime-pin-files-sync": fn_render_rt_pin,
        "sw-rust-buildrs-rerun-check": fn_render_rs_bld,
        "sw-rust-cargo-lock-dup-audit": fn_render_rs_dup,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "rs_doc": "sw-rust-doc-intralink-audit",
        "rs_ed24": "sw-rust-edition-2024-idioms",
        "rs_feat": "sw-rust-feature-flag-unify",
        "rs_unw": "sw-rust-lib-unwrap-audit",
        "rs_msrv": "sw-rust-msrv-toolchain-sync",
    }

    def fn_render_rs_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lk = u.int_in(d["links"], 1, 10**6)
        bk = u.int_in(d["broken"], 0, 10**6)
        pi = u.int_in(d["pub_items"], 1, 10**6)
        if None in (lk, bk, pi) or bk > lk:
            return u.inv(tid, "bad_input")
        ok = lk - bk
        vbps = u.div_he(ok * 10000, lk)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_links": ok,
            "valid_bps": vbps,
            "doc_clean": bk == 0,
        }

    def fn_render_rs_ed24(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["rs_src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines or not any(
            ln.startswith("fn ") or ln.startswith("pub fn ") or ln.startswith("trait ") or ln.startswith("pub trait ") or ln.startswith("#[async_trait]")
            for ln in lines
        ):
            return u.inv(tid, "bad_input")
        let_else_hits = 0
        rpitit_hits = 0
        gen_kw_hits = 0
        for ln in lines:
            if ln.startswith("match ") and (
                ("Some(" in ln and "None => return" in ln)
                or ("Some(" in ln and "None => break" in ln)
                or ("Ok(" in ln and "Err(" in ln and "=> return" in ln)
            ):
                let_else_hits += 1
            if "#[async_trait]" in ln or "Pin<Box<dyn Future" in ln or "Box<dyn Iterator" in ln:
                rpitit_hits += 1
            # Token scan for bare identifier `gen` (not r#gen)
            i = 0
            n = len(ln)
            while i < n:
                if ln[i].isalpha() or ln[i] == "_":
                    j = i + 1
                    while j < n and (ln[j].isalnum() or ln[j] == "_"):
                        j += 1
                    if ln[i:j] == "gen" and not (i >= 2 and ln[i - 2:i] == "r#"):
                        gen_kw_hits += 1
                    i = j
                else:
                    i += 1
        sugg = []
        if let_else_hits:
            sugg.append("use_let_else")
        if rpitit_hits:
            sugg.append("use_rpitit")
        if gen_kw_hits:
            sugg.append("escape_r#gen")
        return {
            "task_id": tid,
            "status": "valid",
            "let_else_hits": let_else_hits,
            "rpitit_hits": rpitit_hits,
            "gen_kw_hits": gen_kw_hits,
            "suggestions": sugg,
            "migrated": (let_else_hits + rpitit_hits + gen_kw_hits) == 0,
        }

    def fn_render_rs_feat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["features"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        crates = set()
        seen = set()
        non_add = []
        std_leaks = []
        bad_pfx = ("no_", "disable_", "without_", "skip_")
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            lhs, rhs = s.split("=", 1)
            lhs = lhs.strip()
            if "." not in lhs:
                return u.inv(tid, "bad_input")
            cr, ft = lhs.split(".", 1)
            cr, ft = cr.strip(), ft.strip()
            if not cr or not ft or (cr, ft) in seen:
                return u.inv(tid, "bad_input")
            seen.add((cr, ft))
            crates.add(cr)
            deps = [x.strip() for x in rhs.split(",") if x.strip()] if rhs.strip() else []
            if any(ft.startswith(p) for p in bad_pfx):
                non_add.append(cr + "." + ft)
            if ft not in ("default", "std"):
                if any(dp == "std" or dp.endswith("/std") for dp in deps):
                    std_leaks.append(cr + "." + ft)
        if not seen:
            return u.inv(tid, "bad_input")
        non_add.sort()
        std_leaks.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "crate_count": len(crates),
            "feature_count": len(seen),
            "non_additive": non_add,
            "std_leaks": std_leaks,
            "clean": (not non_add) and (not std_leaks),
        }

    def fn_render_rs_unw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["rs_src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines or not any("fn " in ln for ln in lines):
            return u.inv(tid, "bad_input")
        in_test_attr = False
        test_depth = 0
        in_test_block = False
        cur_fn = "module"
        unw = 0
        exp = 0
        pan = 0
        ignored = 0
        hot_fns = set()
        for ln in lines:
            if ln.startswith("#[cfg(test)]"):
                in_test_attr = True
                continue
            if in_test_attr and not in_test_block:
                if "{" in ln:
                    in_test_block = True
                    test_depth = ln.count("{") - ln.count("}")
                    if test_depth <= 0:
                        in_test_block = False
                        in_test_attr = False
                    continue
            if in_test_block:
                ignored += ln.count(".unwrap()") + ln.count(".expect(") + ln.count("panic!(") + ln.count("todo!(") + ln.count("unimplemented!(")
                test_depth += ln.count("{") - ln.count("}")
                if test_depth <= 0:
                    in_test_block = False
                    in_test_attr = False
                continue
            if "fn " in ln and "(" in ln:
                idx = ln.find("fn ")
                nm = ln[idx + 3:ln.find("(", idx)].strip()
                if nm:
                    cur_fn = nm
            u_c = ln.count(".unwrap()")
            e_c = ln.count(".expect(")
            p_c = ln.count("panic!(") + ln.count("todo!(") + ln.count("unimplemented!(")
            if u_c + e_c + p_c > 0:
                unw += u_c
                exp += e_c
                pan += p_c
                hot_fns.add(cur_fn)
        tot = unw + exp + pan
        return {
            "task_id": tid,
            "status": "valid",
            "unwrap_count": unw,
            "expect_count": exp,
            "panic_macro_count": pan,
            "total_hotspots": tot,
            "hotspot_fns": sorted(hot_fns),
            "ignored_in_tests": ignored,
            "clean": tot == 0,
        }

    def fn_render_rs_msrv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.str_id(d["cargo_toml"], 80)
        tt = u.str_id(d["toolchain_toml"], 80)
        cy = u.str_id(d["ci_yaml"], 120)
        if None in (ct, tt, cy):
            return u.inv(tid, "bad_input")

        def parse_ver(vs):
            parts = vs.strip().split(".")
            if len(parts) not in (2, 3) or not all(u.digits(p) for p in parts):
                return None
            mj, mn = int(parts[0]), int(parts[1])
            if mj != 1 or not (50 <= mn <= 150):
                return None
            return mj * 1000 + mn

        if not ct.startswith("rust-version="):
            return u.inv(tid, "bad_input")
        if not tt.startswith("channel="):
            return u.inv(tid, "bad_input")
        if not cy.startswith("toolchains="):
            return u.inv(tid, "bad_input")
        cm = parse_ver(ct[len("rust-version="):])
        tm = parse_ver(tt[len("channel="):])
        ci_vers = []
        for tok in cy[len("toolchains="):].split(","):
            pv = parse_ver(tok)
            if pv is None:
                return u.inv(tid, "bad_input")
            ci_vers.append(pv)
        if cm is None or tm is None or not ci_vers:
            return u.inv(tid, "bad_input")
        ci_min = min(ci_vers)
        hi = max(cm, tm, ci_min)
        lo = min(cm, tm, ci_min)
        return {
            "task_id": tid,
            "status": "valid",
            "cargo_minor": cm - 1000,
            "toolchain_minor": tm - 1000,
            "ci_min_minor": ci_min - 1000,
            "drift_minor": hi - lo,
            "ci_tests_msrv": cm in ci_vers,
            "aligned": cm == tm and cm == ci_min,
        }

    RENDER_FNS = {
        "sw-rust-doc-intralink-audit": fn_render_rs_doc,
        "sw-rust-edition-2024-idioms": fn_render_rs_ed24,
        "sw-rust-feature-flag-unify": fn_render_rs_feat,
        "sw-rust-lib-unwrap-audit": fn_render_rs_unw,
        "sw-rust-msrv-toolchain-sync": fn_render_rs_msrv,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "rs_api": "sw-rust-public-api-must-use",
        "rs_srd": "sw-rust-serde-default-rename-audit",
        "rs_unsf": "sw-rust-unsafe-safety-comment",
        "sbom_cdx": "sw-sbom-cyclonedx-lock-parity",
        "spdx_mat": "sw-spdx-license-compat-matrix",
    }

    def fn_render_rs_api(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pf = u.int_in(d["pub_fns"], 1, 10**5)
        mm = u.int_in(d["miss_must"], 0, 10**5)
        mn = u.int_in(d["miss_nonex"], 0, 10**5)
        if None in (pf, mm, mn):
            return u.inv(tid, "bad_input")
        gaps = mm + mn
        bps = u.div_he(gaps * 10000, pf)
        return {
            "task_id": tid,
            "status": "valid",
            "api_gaps": gaps,
            "gap_bps": bps,
            "complete": gaps == 0,
        }

    def fn_render_rs_srd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["structs"], 1, 10**5)
        ce = u.int_in(d["case_err"], 0, 10**5)
        fe = u.int_in(d["flat_err"], 0, 10**5)
        if None in (st, ce, fe):
            return u.inv(tid, "bad_input")
        iss = ce + fe
        bps = u.div_he(iss * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "issues": iss,
            "issue_bps": bps,
            "clean": iss == 0,
        }

    def fn_render_rs_unsf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ub = u.int_in(d["unsafe_blk"], 1, 10**5)
        wd = u.int_in(d["with_doc"], 0, 2 * 10**5)
        iu = u.int_in(d["impl_unsf"], 0, 10**5)
        if None in (ub, wd, iu) or wd > ub + iu:
            return u.inv(tid, "bad_input")
        tot = ub + iu
        gap = tot - wd
        cbps = u.div_he(wd * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_unsafe": tot,
            "missing_doc": gap,
            "cov_bps": cbps,
        }

    def fn_render_sbom_cdx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lp = u.str_id(d["lock_pkgs"], 220)
        sp = u.str_id(d["sbom_purls"], 220)
        if lp is None or sp is None:
            return u.inv(tid, "bad_input")
        lock_set = set()
        for seg in lp.split("|"):
            s = seg.strip()
            if not s or "/" not in s or "@" not in s:
                return u.inv(tid, "bad_input")
            eco, rest = s.split("/", 1)
            if "@" not in rest:
                return u.inv(tid, "bad_input")
            nm, ver = rest.split("@", 1)
            if not eco or not nm or not ver or " " in s:
                return u.inv(tid, "bad_input")
            lock_set.add(eco.lower() + "/" + nm + "@" + ver)
        if not lock_set:
            return u.inv(tid, "bad_input")
        sbom_valid = set()
        bad_purls = []
        for seg in sp.split("|"):
            s = seg.strip()
            if not s:
                return u.inv(tid, "bad_input")
            if not s.startswith("pkg:") or "/" not in s[4:] or "@" not in s[4:] or " " in s:
                bad_purls.append(s)
                continue
            body = s[4:]
            eco, rest = body.split("/", 1)
            if "@" not in rest:
                bad_purls.append(s)
                continue
            nm, ver = rest.split("@", 1)
            if not eco or not nm or not ver:
                bad_purls.append(s)
                continue
            sbom_valid.add(eco.lower() + "/" + nm + "@" + ver)
        missing = sorted(lock_set - sbom_valid)
        extra = sorted(sbom_valid - lock_set)
        bad_purls.sort()
        matched = len(lock_set & sbom_valid)
        cov = u.div_he(matched * 10000, len(lock_set))
        return {
            "task_id": tid,
            "status": "valid",
            "lock_count": len(lock_set),
            "missing_in_sbom": missing,
            "extra_in_sbom": extra,
            "bad_purls": bad_purls,
            "cov_bps": cov,
            "parity_ok": (not missing) and (not bad_purls) and (not extra),
        }

    def fn_render_spdx_mat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dp = u.int_in(d["deps"], 1, 10**6)
        cc = u.int_in(d["compat_cnt"], 0, 10**6)
        cf = u.int_in(d["conflict_cnt"], 0, 10**6)
        if None in (dp, cc, cf) or cc + cf > dp:
            return u.inv(tid, "bad_input")
        unk = dp - cc - cf
        cbps = u.div_he(cc * 10000, dp)
        return {
            "task_id": tid,
            "status": "valid",
            "unknown_cnt": unk,
            "compat_bps": cbps,
            "cleared": cf == 0 and unk == 0,
        }

    RENDER_FNS = {
        "sw-rust-public-api-must-use": fn_render_rs_api,
        "sw-rust-serde-default-rename-audit": fn_render_rs_srd,
        "sw-rust-unsafe-safety-comment": fn_render_rs_unsf,
        "sw-sbom-cyclonedx-lock-parity": fn_render_sbom_cdx,
        "sw-spdx-license-compat-matrix": fn_render_spdx_mat,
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
