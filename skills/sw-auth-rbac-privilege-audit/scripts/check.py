#!/usr/bin/env python3
"""Clean-room independent verifier for sw-auth-rbac-privilege-audit."""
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
  "sw-auth-rbac-privilege-audit": "sw-auth-rbac-privilege-audit",
  "sw-auth-scim-patch-schema": "sw-auth-scim-patch-schema",
  "sw-auth-session-cookie-lint": "sw-auth-session-cookie-lint",
  "sw-auth-tenant-filter-ast-check": "sw-auth-tenant-filter-ast-check",
  "sw-auth-totp-otpauth-verify": "sw-auth-totp-otpauth-verify",
  "sw-auth-webhook-ssrf-cidr-guard": "sw-auth-webhook-ssrf-cidr-guard",
  "sw-db-advisory-lock-namespace": "sw-db-advisory-lock-namespace",
  "sw-db-avro-schema-compat-check": "sw-db-avro-schema-compat-check",
  "sw-db-cascade-blast-radius": "sw-db-cascade-blast-radius",
  "sw-db-clickhouse-order-key-audit": "sw-db-clickhouse-order-key-audit",
  "sw-db-conn-uri-tls-audit": "sw-db-conn-uri-tls-audit",
  "sw-db-destructive-ddl-guard": "sw-db-destructive-ddl-guard",
  "sw-db-duckdb-parquet-evolution": "sw-db-duckdb-parquet-evolution",
  "sw-db-enum-to-lookup-table": "sw-db-enum-to-lookup-table",
  "sw-db-fk-missing-index-audit": "sw-db-fk-missing-index-audit",
  "sw-db-keyset-pagination-rewrite": "sw-db-keyset-pagination-rewrite",
  "sw-db-migration-chain-checksum": "sw-db-migration-chain-checksum",
  "sw-db-money-timestamp-schema-lint": "sw-db-money-timestamp-schema-lint",
  "sw-db-mysql-utf8mb4-audit": "sw-db-mysql-utf8mb4-audit",
  "sw-db-pg-partition-bounds-audit": "sw-db-pg-partition-bounds-audit"
}
REQ_FIELDS = {
  "sw-auth-rbac-privilege-audit": [
    "rol_tot",
    "wild_cnt",
    "adm_cnt",
    "sod_viol"
  ],
  "sw-auth-scim-patch-schema": [
    "patch_raw"
  ],
  "sw-auth-session-cookie-lint": [
    "cookies",
    "max_ttl_sec"
  ],
  "sw-auth-tenant-filter-ast-check": [
    "sql_raw",
    "tenant_tables"
  ],
  "sw-auth-totp-otpauth-verify": [
    "dig_cnt",
    "per_sec",
    "skew_win",
    "sha_ok"
  ],
  "sw-auth-webhook-ssrf-cidr-guard": [
    "dst_tot",
    "deny_hit",
    "dns_reb",
    "tls_ok"
  ],
  "sw-db-advisory-lock-namespace": [
    "ns_id",
    "ent_id",
    "col_cnt",
    "to_ms"
  ],
  "sw-db-avro-schema-compat-check": [
    "old_avsc",
    "new_avsc"
  ],
  "sw-db-cascade-blast-radius": [
    "fk_raw",
    "target_table"
  ],
  "sw-db-clickhouse-order-key-audit": [
    "tables"
  ],
  "sw-db-conn-uri-tls-audit": [
    "uri_tot",
    "ver_full",
    "pw_mask",
    "to_ok"
  ],
  "sw-db-destructive-ddl-guard": [
    "sql_raw"
  ],
  "sw-db-duckdb-parquet-evolution": [
    "fil_tot",
    "col_add",
    "typ_brk",
    "null_ok"
  ],
  "sw-db-enum-to-lookup-table": [
    "ddl_raw"
  ],
  "sw-db-fk-missing-index-audit": [
    "ddl_raw"
  ],
  "sw-db-keyset-pagination-rewrite": [
    "sql_raw"
  ],
  "sw-db-migration-chain-checksum": [
    "migrations"
  ],
  "sw-db-money-timestamp-schema-lint": [
    "ddl_raw"
  ],
  "sw-db-mysql-utf8mb4-audit": [
    "schema"
  ],
  "sw-db-pg-partition-bounds-audit": [
    "prt_tot",
    "ovlp_cnt",
    "gap_cnt",
    "def_prt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-auth-rbac-privilege-audit": [
    "adm_cnt",
    "rol_tot",
    "sod_viol",
    "wild_cnt"
  ],
  "sw-auth-scim-patch-schema": [
    "patch_raw"
  ],
  "sw-auth-session-cookie-lint": [
    "cookies",
    "max_ttl_sec"
  ],
  "sw-auth-tenant-filter-ast-check": [
    "sql_raw",
    "tenant_tables"
  ],
  "sw-auth-totp-otpauth-verify": [
    "dig_cnt",
    "per_sec",
    "sha_ok",
    "skew_win"
  ],
  "sw-auth-webhook-ssrf-cidr-guard": [
    "deny_hit",
    "dns_reb",
    "dst_tot",
    "tls_ok"
  ],
  "sw-db-advisory-lock-namespace": [
    "col_cnt",
    "ent_id",
    "ns_id",
    "to_ms"
  ],
  "sw-db-avro-schema-compat-check": [
    "new_avsc",
    "old_avsc"
  ],
  "sw-db-cascade-blast-radius": [
    "fk_raw",
    "target_table"
  ],
  "sw-db-clickhouse-order-key-audit": [
    "tables"
  ],
  "sw-db-conn-uri-tls-audit": [
    "pw_mask",
    "to_ok",
    "uri_tot",
    "ver_full"
  ],
  "sw-db-destructive-ddl-guard": [
    "sql_raw"
  ],
  "sw-db-duckdb-parquet-evolution": [
    "col_add",
    "fil_tot",
    "null_ok",
    "typ_brk"
  ],
  "sw-db-enum-to-lookup-table": [
    "ddl_raw"
  ],
  "sw-db-fk-missing-index-audit": [
    "ddl_raw"
  ],
  "sw-db-keyset-pagination-rewrite": [
    "sql_raw"
  ],
  "sw-db-migration-chain-checksum": [
    "migrations"
  ],
  "sw-db-money-timestamp-schema-lint": [
    "ddl_raw"
  ],
  "sw-db-mysql-utf8mb4-audit": [
    "schema"
  ],
  "sw-db-pg-partition-bounds-audit": [
    "def_prt",
    "gap_cnt",
    "ovlp_cnt",
    "prt_tot"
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
        "rbac_aud": "sw-auth-rbac-privilege-audit",
        "scim_pt": "sw-auth-scim-patch-schema",
        "ses_ck": "sw-auth-session-cookie-lint",
        "ten_ast": "sw-auth-tenant-filter-ast-check",
        "totp_vr": "sw-auth-totp-otpauth-verify",
    }

    def fn_check_rbac_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rol_tot"], 1, 5000)
        w = u.int_in(d["wild_cnt"], 0, 5000)
        a = u.int_in(d["adm_cnt"], 0, 5000)
        s = u.int_in(d["sod_viol"], 0, 5000)
        if any(x is None for x in (r, w, a, s)) or w > r or a > r or s > r:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        pct = rhe(a * 100, r)
        return {
            "task_id": tid,
            "status": "valid",
            "admin_pct": pct,
            "rbac_clean": not (w >= 1) and not (s >= 1) and not (pct > 10),
        }

    def fn_check_scim_pt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["patch_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if len(rows) < 2 or not rows[0].startswith("schema="):
            return u.inv(tid, "bad_input")
        s_ok = rows[0][7:].strip() == "urn:ietf:params:scim:api:messages:2.0:PatchOp"
        issues = set()
        if not s_ok:
            issues.add("bad_scim_schema")
        nop = 0
        for r in rows[1:]:
            mp = {}
            for tok in r.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if "op" not in mp or not set(mp).issubset({"op", "path", "val"}):
                return u.inv(tid, "bad_input")
            nop += 1
            ov = mp["op"].lower()
            pv = mp.get("path", "")
            vv = mp.get("val", "")
            if ov not in ("add", "remove", "replace"):
                issues.add("invalid_patch_op")
            if ov == "remove" and not pv:
                issues.add("remove_missing_path")
            if ov in ("add", "replace") and not vv:
                issues.add("missing_patch_val")
            base = pv.split(".")[0].split("[")[0].lower()
            if base in ("id", "meta", "externalid"):
                issues.add("immutable_attr_patch")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "op_count": nop,
            "schema_ok": s_ok,
            "findings": out_f,
            "scim_valid": not out_f,
        }

    def fn_check_ses_ck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cookies"], 220)
        cap = u.int_in(d["max_ttl_sec"], 60, 604800)
        if txt is None or cap is None:
            return u.inv(tid, "bad_input")
        names = set()
        s_bad = []
        h_bad = []
        ss_bad = []
        t_bad = []
        n = 0
        for rec in txt.split("|"):
            toks = [x.strip() for x in rec.strip().split(";") if x.strip()]
            if not toks:
                return u.inv(tid, "bad_input")
            eq0 = toks[0].find("=")
            if eq0 <= 0:
                return u.inv(tid, "bad_input")
            nm, vl = toks[0][:eq0].strip(), toks[0][eq0 + 1:].strip()
            if not nm or not vl or nm in names or any(not (c.isalnum() or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            sec = False
            ho = False
            ss = ""
            ttl = -1
            for t in toks[1:]:
                tl = t.lower()
                if tl == "secure":
                    sec = True
                elif tl == "httponly":
                    ho = True
                else:
                    eq = t.find("=")
                    if eq <= 0:
                        return u.inv(tid, "bad_input")
                    k, v = t[:eq].strip().lower(), t[eq + 1:].strip()
                    if k == "samesite":
                        vlw = v.lower()
                        if vlw not in ("strict", "lax", "none"):
                            return u.inv(tid, "bad_input")
                        ss = vlw
                    elif k == "max-age":
                        iv = u.csv_int(v, 0, 31536000)
                        if iv is None:
                            return u.inv(tid, "bad_input")
                        ttl = iv
                    elif k in ("path", "domain"):
                        if not v or " " in v:
                            return u.inv(tid, "bad_input")
                    else:
                        return u.inv(tid, "bad_input")
            names.add(nm)
            n += 1
            if not sec:
                s_bad.append(nm)
            if not ho:
                h_bad.append(nm)
            if not ss or (ss == "none" and not sec):
                ss_bad.append(nm)
            if ttl < 0 or ttl > cap:
                t_bad.append(nm)
        if n < 1:
            return u.inv(tid, "bad_input")
        s_bad.sort()
        h_bad.sort()
        ss_bad.sort()
        t_bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cookie_count": n,
            "no_secure": s_bad,
            "no_httponly": h_bad,
            "bad_samesite": ss_bad,
            "excessive_ttl": t_bad,
            "hardened": not (s_bad or h_bad or ss_bad or t_bad),
        }

    def fn_check_ten_ast(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        stxt = u.str_id(d["sql_raw"], 220)
        ttxt = u.str_id(d["tenant_tables"], 120)
        if stxt is None or ttxt is None:
            return u.inv(tid, "bad_input")
        tset = {x.strip().lower() for x in ttxt.split(",") if x.strip()}
        if not tset:
            return u.inv(tid, "bad_input")
        nq = 0
        ns = 0
        nu = 0
        issues = set()
        for seg in stxt.split("|"):
            s = seg.strip()
            if not s:
                continue
            w = [p.lower() for p in s.split()]
            if len(w) < 3:
                return u.inv(tid, "bad_input")
            tb = ""
            if w[0] == "select":
                if "from" not in w:
                    return u.inv(tid, "bad_input")
                idx = w.index("from")
                if idx + 1 >= len(w):
                    return u.inv(tid, "bad_input")
                tb = w[idx + 1].strip(",;")
            elif w[0] == "update":
                tb = w[1].strip(",;")
            elif w[0] == "delete" and w[1] == "from":
                tb = w[2].strip(",;")
            else:
                return u.inv(tid, "bad_input")
            if not tb:
                return u.inv(tid, "bad_input")
            nq += 1
            if tb not in tset:
                ns += 1
                continue
            lo = s.lower()
            wp = lo.find(" where ")
            if wp == -1:
                nu += 1
                issues.add("missing_tenant_filter")
                continue
            pred = lo[wp + 7:]
            if " or 1=1" in pred or "tenant_id is not null" in pred:
                nu += 1
                issues.add("tenant_filter_bypass")
            elif "tenant_id=" in pred or "tenant_id =" in pred:
                ns += 1
            else:
                nu += 1
                issues.add("missing_tenant_filter")
        if nq == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": nq,
            "scoped_count": ns,
            "unscoped_count": nu,
            "findings": out_f,
            "tenant_safe": not out_f,
        }

    def fn_check_totp_vr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dg = u.int_in(d["dig_cnt"], 6, 8)
        p = u.int_in(d["per_sec"], 15, 120)
        w = u.int_in(d["skew_win"], 0, 5)
        s = u.int_in(d["sha_ok"], 0, 1)
        if any(x is None for x in (dg, p, w, s)):
            return u.inv(tid, "bad_input")
        span = p + 2 * w * p
        good_d = dg == 6 or dg == 8
        return {
            "task_id": tid,
            "status": "valid",
            "window_sec": span,
            "totp_ok": good_d and (p == 30) and not (w > 1) and (s > 0),
        }

    CHECK_FNS = {
        "sw-auth-rbac-privilege-audit": fn_check_rbac_aud,
        "sw-auth-scim-patch-schema": fn_check_scim_pt,
        "sw-auth-session-cookie-lint": fn_check_ses_ck,
        "sw-auth-tenant-filter-ast-check": fn_check_ten_ast,
        "sw-auth-totp-otpauth-verify": fn_check_totp_vr,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ssrf_gd": "sw-auth-webhook-ssrf-cidr-guard",
        "adv_lck": "sw-db-advisory-lock-namespace",
        "avr_cmp": "sw-db-avro-schema-compat-check",
        "cas_rad": "sw-db-cascade-blast-radius",
        "ch_ord": "sw-db-clickhouse-order-key-audit",
    }

    def fn_check_ssrf_gd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["dst_tot"], 1, 5000)
        h = u.int_in(d["deny_hit"], 0, 5000)
        r = u.int_in(d["dns_reb"], 0, 5000)
        o = u.int_in(d["tls_ok"], 0, 5000)
        if any(x is None for x in (t, h, r, o)) or h > t or r > t or o > t:
            return u.inv(tid, "bad_input")
        bad = h + r + t - o
        return {
            "task_id": tid,
            "status": "valid",
            "hazard_cnt": bad,
            "ssrf_safe": not (bad >= 1),
        }

    def fn_check_adv_lck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["ns_id"], 1, 65535)
        e = u.int_in(d["ent_id"], 1, 2147483647)
        c = u.int_in(d["col_cnt"], 0, 100)
        t = u.int_in(d["to_ms"], 100, 600000)
        if any(x is None for x in (n, e, c, t)):
            return u.inv(tid, "bad_input")
        k64 = n * 4294967296 + e
        return {
            "task_id": tid,
            "status": "valid",
            "lock_key_64": k64,
            "lock_clean": not (c >= 1) and not (t > 30000),
        }

    def fn_check_avr_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        otxt = u.str_id(d["old_avsc"], 220)
        ntxt = u.str_id(d["new_avsc"], 220)
        if otxt is None or ntxt is None:
            return u.inv(tid, "bad_input")
        types = ("int", "long", "float", "double", "string", "bytes", "boolean")
        widen = {
            ("int", "long"), ("int", "float"), ("int", "double"),
            ("long", "float"), ("long", "double"), ("float", "double"),
            ("string", "bytes"), ("bytes", "string"),
        }

        def _read(txt):
            mp = {}
            for tok in txt.split("|"):
                s = tok.strip()
                cl = s.find(":")
                if cl <= 0:
                    return None
                k, v = s[:cl].strip(), s[cl + 1:].strip()
                eq = v.find("=")
                if eq >= 0:
                    t, hd = v[:eq].strip().lower(), bool(v[eq + 1:].strip())
                else:
                    t, hd = v.lower(), False
                if not k or t not in types or k in mp:
                    return None
                mp[k] = (t, hd)
            return mp if mp else None

        om = _read(otxt)
        nm = _read(ntxt)
        if om is None or nm is None:
            return u.inv(tid, "bad_input")
        bk = True
        fw = True
        issues = set()
        for k, (nt, nd) in nm.items():
            if k not in om:
                if not nd:
                    bk = False
                    issues.add("new_field_no_default")
            else:
                ot = om[k][0]
                if ot != nt:
                    if (ot, nt) in widen:
                        if (nt, ot) not in widen:
                            fw = False
                            issues.add("type_widened_not_forward")
                    else:
                        bk = False
                        fw = False
                        issues.add("incompatible_type_change")
        for k, (_, od) in om.items():
            if k not in nm and not od:
                fw = False
                issues.add("removed_field_no_default")
        return {
            "task_id": tid,
            "status": "valid",
            "old_fields": len(om),
            "new_fields": len(nm),
            "backward_ok": bk,
            "forward_ok": fw,
            "full_compat": bk and fw,
            "findings": sorted(issues),
        }

    def fn_check_cas_rad(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["fk_raw"], 220)
        root = u.str_id(d["target_table"], 48)
        if txt is None or root is None:
            return u.inv(tid, "bad_input")
        graph = {}
        ne = 0
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if set(mp) != {"child", "parent", "act"} or mp["act"] not in ("CASCADE", "RESTRICT", "SET_NULL"):
                return u.inv(tid, "bad_input")
            ne += 1
            if mp["act"] == "CASCADE":
                graph.setdefault(mp["parent"], []).append(mp["child"])
        if ne == 0:
            return u.inv(tid, "bad_input")
        dist = {root: 0}
        frontier = [root]
        while frontier:
            node = frontier.pop(0)
            for ch in graph.get(node, []):
                if ch not in dist:
                    dist[ch] = dist[node] + 1
                    frontier.append(ch)
        # Independent Kahn topological sort over reachable subgraph to detect directed cycles
        reach_nodes = set(dist.keys())
        indeg = {n: 0 for n in reach_nodes}
        for u_n in reach_nodes:
            for v_n in graph.get(u_n, []):
                if v_n in indeg:
                    indeg[v_n] += 1
        zero_q = [n for n, deg in indeg.items() if deg == 0]
        done_n = 0
        while zero_q:
            cur_n = zero_q.pop()
            done_n += 1
            for v_n in graph.get(cur_n, []):
                if v_n in indeg:
                    indeg[v_n] -= 1
                    if indeg[v_n] == 0:
                        zero_q.append(v_n)
        loop = done_n < len(reach_nodes)
        hit = sorted(k for k in dist if k != root)
        deep = max(dist.values())
        return {
            "task_id": tid,
            "status": "valid",
            "edge_count": ne,
            "cascaded_tables": hit,
            "blast_count": len(hit),
            "max_depth": deep,
            "has_cycle": loop,
            "delete_safe": (not hit) and (not loop),
        }

    def fn_check_ch_ord(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tables"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ok_eng = ("MergeTree", "ReplacingMergeTree", "SummingMergeTree", "AggregatingMergeTree")
        tbls = set()
        bp = []
        wk = []
        mt = []
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 5:
                return u.inv(tid, "bad_input")
            tn, eg, oc, fc, td_s = (x.strip() for x in ps)
            td = u.csv_int(td_s, 0, 3650)
            if not tn or tn in tbls or eg not in ok_eng or not fc or td is None:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c == "_") for c in tn) or any(not (c.isalnum() or c == "_") for c in fc):
                return u.inv(tid, "bad_input")
            olist = [x.strip() for x in oc.split(",") if x.strip()]
            if not olist or any(any(not (c.isalnum() or c == "_") for c in x) for x in olist):
                return u.inv(tid, "bad_input")
            tbls.add(tn)
            n += 1
            if olist[0] != fc:
                bp.append(tn)
            if len(olist) >= 5 or len(set(olist)) < len(olist):
                wk.append(tn)
            if td < 1:
                mt.append(tn)
        if n < 1:
            return u.inv(tid, "bad_input")
        bp.sort()
        wk.sort()
        mt.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": n,
            "bad_prefix": bp,
            "wide_order_key": wk,
            "missing_ttl": mt,
            "audit_ok": not (bp or wk or mt),
        }

    CHECK_FNS = {
        "sw-auth-webhook-ssrf-cidr-guard": fn_check_ssrf_gd,
        "sw-db-advisory-lock-namespace": fn_check_adv_lck,
        "sw-db-avro-schema-compat-check": fn_check_avr_cmp,
        "sw-db-cascade-blast-radius": fn_check_cas_rad,
        "sw-db-clickhouse-order-key-audit": fn_check_ch_ord,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "uri_tls": "sw-db-conn-uri-tls-audit",
        "ddl_grd": "sw-db-destructive-ddl-guard",
        "ddb_par": "sw-db-duckdb-parquet-evolution",
        "enu_lkp": "sw-db-enum-to-lookup-table",
        "fk_idx": "sw-db-fk-missing-index-audit",
    }

    def fn_check_uri_tls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["uri_tot"], 1, 1000)
        v = u.int_in(d["ver_full"], 0, 1000)
        p = u.int_in(d["pw_mask"], 0, 1000)
        o = u.int_in(d["to_ok"], 0, 1000)
        if any(x is None for x in (t, v, p, o)) or v > t or p > t or o > t:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (v + p + o)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "tls_pass": not (tot >= 1),
        }

    def fn_check_ddl_grd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["sql_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        qs = [x.strip() for x in txt.split(";") if x.strip()]
        if not qs:
            return u.inv(tid, "bad_input")
        nd = 0
        issues = set()
        for q in qs:
            u_s = " ".join(q.upper().split())
            haz = False
            if any(k in u_s for k in ("DROP TABLE", "DROP COLUMN", "DROP DATABASE")):
                issues.add("drop_table_or_col")
                haz = True
            if u_s.startswith("TRUNCATE "):
                issues.add("truncate_table")
                haz = True
            if u_s.startswith("DELETE FROM ") and " WHERE " not in u_s:
                issues.add("delete_without_where")
                haz = True
            if u_s.startswith("UPDATE ") and " SET " in u_s and " WHERE " not in u_s:
                issues.add("update_without_where")
                haz = True
            if u_s.startswith(("CREATE INDEX ", "CREATE UNIQUE INDEX ")) and "CONCURRENTLY" not in u_s:
                issues.add("non_concurrent_index")
            if haz:
                nd += 1
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(qs),
            "destr_count": nd,
            "findings": out_f,
            "ddl_safe": not out_f,
        }

    def fn_check_ddb_par(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fil_tot"], 1, 10000)
        c = u.int_in(d["col_add"], 0, 500)
        t = u.int_in(d["typ_brk"], 0, 500)
        n = u.int_in(d["null_ok"], 0, 1)
        if any(x is None for x in (f, c, t, n)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "union_by_name": not (c <= 0),
            "evo_safe": not (t >= 1) and (n > 0),
        }

    def fn_check_enu_lkp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["ddl_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        norm = " ".join(txt.split())
        u_s = norm.upper()
        pos = u_s.find(" AS ENUM (")
        if not u_s.startswith("CREATE TYPE ") or pos <= 12 or not norm.endswith(")"):
            return u.inv(tid, "bad_input")
        nm = norm[12:pos].strip().lower()
        if not nm or any(not (ch.isalnum() or ch == "_") for ch in nm):
            return u.inv(tid, "bad_input")
        body = norm[pos + 10:-1].strip()
        if not body:
            return u.inv(tid, "bad_input")
        items = []
        uniq = []
        seen = set()
        for p in body.split(","):
            t = p.strip()
            if len(t) < 3 or t[0] != "'" or t[-1] != "'":
                return u.inv(tid, "bad_input")
            val = t[1:-1]
            if not val or "'" in val or ";" in val or "--" in val:
                return u.inv(tid, "bad_input")
            items.append(val)
            if val not in seen:
                seen.add(val)
                uniq.append(val)
        ndup = len(items) - len(uniq)
        tbl = nm + "_lookup"
        sql_out = "CREATE TABLE " + tbl + " (code TEXT PRIMARY KEY); INSERT INTO " + tbl + " VALUES " + ", ".join("('" + x + "')" for x in uniq) + ";"
        return {
            "task_id": tid,
            "status": "valid",
            "type_name": nm,
            "lookup_table": tbl,
            "value_count": len(items),
            "dup_values": ndup,
            "create_sql": sql_out,
            "lkp_ready": (ndup == 0) and (len(items) > 0),
        }

    def fn_check_fk_idx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["ddl_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        fk_list = []
        idx_set = set()
        for blk in txt.split("|"):
            s = " ".join(blk.strip().split())
            if not s:
                continue
            u_s = s.upper()
            if u_s.startswith("CREATE TABLE "):
                p1, p2 = s.find("("), s.rfind(")")
                if p1 <= 13 or p2 <= p1:
                    return u.inv(tid, "bad_input")
                tb = s[13:p1].strip().lower()
                seg_list = []
                cur_seg = []
                lvl = 0
                for ch in s[p1 + 1:p2]:
                    if ch == "(":
                        lvl += 1
                        cur_seg.append(ch)
                    elif ch == ")":
                        lvl -= 1
                        if lvl < 0:
                            return u.inv(tid, "bad_input")
                        cur_seg.append(ch)
                    elif ch == "," and lvl == 0:
                        seg_list.append("".join(cur_seg))
                        cur_seg = []
                    else:
                        cur_seg.append(ch)
                if lvl != 0:
                    return u.inv(tid, "bad_input")
                seg_list.append("".join(cur_seg))
                for part in seg_list:
                    pr = part.strip()
                    pr_u = pr.upper()
                    if " REFERENCES " in pr_u:
                        if "FOREIGN KEY" in pr_u:
                            fki = pr_u.find("FOREIGN KEY")
                            lp_f = pr.find("(", fki)
                            rp_f = pr.find(")", lp_f) if lp_f >= 0 else -1
                            if lp_f < 0 or rp_f <= lp_f + 1:
                                return u.inv(tid, "bad_input")
                            col_nm = pr[lp_f + 1:rp_f].split(",")[0].strip().lower()
                            if not col_nm:
                                return u.inv(tid, "bad_input")
                        else:
                            col_nm = pr.split()[0].lower()
                        fk_list.append((tb, col_nm))
            elif u_s.startswith(("CREATE INDEX ", "CREATE UNIQUE INDEX ")):
                oi = u_s.find(" ON ")
                p1 = s.find("(", oi) if oi > 0 else -1
                p2 = s.find(")", p1) if p1 > 0 else -1
                if p1 < 0 or p2 < 0:
                    return u.inv(tid, "bad_input")
                tb = s[oi + 4:p1].strip().lower()
                c0 = s[p1 + 1:p2].split(",")[0].strip().lower()
                idx_set.add((tb, c0))
            else:
                return u.inv(tid, "bad_input")
        if not fk_list:
            return u.inv(tid, "bad_input")
        miss_fk = sorted(t + "." + c for t, c in fk_list if (t, c) not in idx_set)
        return {
            "task_id": tid,
            "status": "valid",
            "fk_count": len(fk_list),
            "indexed_count": len(fk_list) - len(miss_fk),
            "missing_count": len(miss_fk),
            "unindexed_fks": miss_fk,
            "fk_healthy": not miss_fk,
        }

    CHECK_FNS = {
        "sw-db-conn-uri-tls-audit": fn_check_uri_tls,
        "sw-db-destructive-ddl-guard": fn_check_ddl_grd,
        "sw-db-duckdb-parquet-evolution": fn_check_ddb_par,
        "sw-db-enum-to-lookup-table": fn_check_enu_lkp,
        "sw-db-fk-missing-index-audit": fn_check_fk_idx,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "kset_pg": "sw-db-keyset-pagination-rewrite",
        "mig_chk": "sw-db-migration-chain-checksum",
        "mon_ts": "sw-db-money-timestamp-schema-lint",
        "my_utf8": "sw-db-mysql-utf8mb4-audit",
        "pg_part": "sw-db-pg-partition-bounds-audit",
    }

    def fn_check_kset_pg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["sql_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        norm = " ".join(txt.split())
        u_s = norm.upper()
        pf = u_s.find(" FROM ")
        po = u_s.find(" ORDER BY ", pf + 6) if pf > 0 else -1
        pl = u_s.find(" LIMIT ", po + 10) if po > 0 else -1
        if not u_s.startswith("SELECT ") or pf < 0 or po < 0 or pl < 0:
            return u.inv(tid, "bad_input")
        tb_toks = norm[pf + 6:po].strip().split()
        if not tb_toks:
            return u.inv(tid, "bad_input")
        tb = tb_toks[0].lower()
        ob = norm[po + 10:pl].strip()
        tail = norm[pl + 7:].strip()
        off = 0
        off_i = tail.upper().find(" OFFSET ")
        if off_i >= 0:
            lv_s, ov_s = tail[:off_i].strip(), tail[off_i + 8:].strip()
            if not u.digits(lv_s) or not u.digits(ov_s):
                return u.inv(tid, "bad_input")
            lv, off = int(lv_s), int(ov_s)
        else:
            if not u.digits(tail):
                return u.inv(tid, "bad_input")
            lv = int(tail)
        ocols = []
        dset = set()
        for seg in ob.split(","):
            p = seg.strip().split()
            if len(p) not in (1, 2):
                return u.inv(tid, "bad_input")
            dr = p[1].upper() if len(p) == 2 else "ASC"
            if dr not in ("ASC", "DESC"):
                return u.inv(tid, "bad_input")
            ocols.append(p[0].lower())
            dset.add(dr)
        if not ocols or len(dset) != 1:
            return u.inv(tid, "bad_input")
        tie = ("id" in ocols) or ocols[-1].endswith("_id")
        cmp_s = "<" if "DESC" in dset else ">"
        ph = ", ".join("$" + str(j + 1) for j in range(len(ocols)))
        wh = "(" + ", ".join(ocols) + ") " + cmp_s + " (" + ph + ")"
        return {
            "task_id": tid,
            "status": "valid",
            "table_name": tb,
            "limit_val": lv,
            "offset_val": off,
            "order_cols": ocols,
            "has_tiebreaker": tie,
            "keyset_where": wh,
            "keyset_ok": (off == 0) and tie,
        }

    def fn_check_mig_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["migrations"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        hx = "0123456789abcdef"
        recs = []
        seen = set()
        for item in txt.split("|"):
            ps = item.strip().split(";")
            if len(ps) != 4:
                return u.inv(tid, "bad_input")
            rv, pr, ws, ac = (x.strip() for x in ps)
            if not rv or not pr or rv == "root" or rv in seen:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in rv) or any(not (c.isalnum() or c in "_-") for c in pr):
                return u.inv(tid, "bad_input")
            if len(ws) != 8 or len(ac) != 8 or any(c not in hx for c in ws + ac):
                return u.inv(tid, "bad_input")
            seen.add(rv)
            recs.append((rv, pr, ws, ac))
        if not recs:
            return u.inv(tid, "bad_input")
        bp = []
        cm = []
        parents_used = set()
        child_map = {}
        root_ids = []
        for rv, pr, ws, ac in recs:
            if pr == "root":
                root_ids.append(rv)
            elif pr not in seen or pr == rv:
                bp.append(rv)
            else:
                parents_used.add(pr)
                child_map.setdefault(pr, []).append(rv)
            if ws != ac:
                cm.append(rv)
        connected = False
        if len(root_ids) == 1:
            q_r = [root_ids[0]]
            vis_r = {root_ids[0]}
            while q_r:
                cur = q_r.pop(0)
                for ch_r in child_map.get(cur, []):
                    if ch_r not in vis_r:
                        vis_r.add(ch_r)
                        q_r.append(ch_r)
            connected = len(vis_r) == len(seen)
        tips = sorted(seen - parents_used)
        bp.sort()
        cm.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "migration_count": len(recs),
            "broken_parents": bp,
            "checksum_mismatches": cm,
            "branch_heads": tips,
            "chain_ok": len(bp) == 0 and len(cm) == 0 and len(root_ids) == 1 and len(tips) == 1 and connected,
        }

    def fn_check_mon_ts(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["ddl_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        norm = " ".join(txt.split())
        u_s = norm.upper()
        p1, p2 = norm.find("("), norm.rfind(")")
        if not u_s.startswith("CREATE TABLE ") or p1 <= 13 or p2 <= p1:
            return u.inv(tid, "bad_input")
        nc = 0
        nfm = 0
        nnt = 0
        issues = set()
        parts_c = []
        acc_c = []
        lvl_c = 0
        for ch in norm[p1 + 1:p2]:
            if ch == "(":
                lvl_c += 1
                acc_c.append(ch)
            elif ch == ")":
                lvl_c -= 1
                if lvl_c < 0:
                    return u.inv(tid, "bad_input")
                acc_c.append(ch)
            elif ch == "," and lvl_c == 0:
                parts_c.append("".join(acc_c))
                acc_c = []
            else:
                acc_c.append(ch)
        if lvl_c != 0:
            return u.inv(tid, "bad_input")
        parts_c.append("".join(acc_c))
        for part in parts_c:
            w = part.strip().split()
            if len(w) < 2:
                return u.inv(tid, "bad_input")
            nm = w[0].lower()
            tp = w[1].upper()
            btp = tp.split("(", 1)[0]
            full = " ".join(w[1:]).upper()
            nc += 1
            if any(m in nm for m in ("price", "amount", "cost", "total", "balance", "fee", "usd", "tax")) and btp in ("FLOAT", "REAL", "DOUBLE", "FLOAT4", "FLOAT8"):
                nfm += 1
                issues.add("float_money_col")
            if btp == "DATETIME" or (btp == "TIMESTAMP" and "WITH TIME ZONE" not in full):
                nnt += 1
                issues.add("naive_timestamp_col")
        if nc == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "col_count": nc,
            "float_money_count": nfm,
            "naive_ts_count": nnt,
            "findings": out_f,
            "schema_safe": not out_f,
        }

    def fn_check_my_utf8(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["schema"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        tbls = set()
        l_cs = []
        b_cl = []
        o_px = []
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 4:
                return u.inv(tid, "bad_input")
            tn, chs, cln, vl_s = (x.strip() for x in ps)
            vl = u.csv_int(vl_s, 0, 1000)
            if not tn or tn in tbls or not chs or not cln or vl is None:
                return u.inv(tid, "bad_input")
            if any(any(not (c.isalnum() or c == "_") for c in tok) for tok in (tn, chs, cln)):
                return u.inv(tid, "bad_input")
            tbls.add(tn)
            n += 1
            if chs.lower() != "utf8mb4":
                l_cs.append(tn)
            if cln.lower()[:8] != "utf8mb4_":
                b_cl.append(tn)
            if vl * 4 > 767:
                o_px.append(tn)
        if n < 1:
            return u.inv(tid, "bad_input")
        l_cs.sort()
        b_cl.sort()
        o_px.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": n,
            "legacy_charsets": l_cs,
            "bad_collations": b_cl,
            "oversized_prefixes": o_px,
            "utf8mb4_ok": not (l_cs or b_cl or o_px),
        }

    def fn_check_pg_part(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prt_tot"], 1, 5000)
        o = u.int_in(d["ovlp_cnt"], 0, 5000)
        g = u.int_in(d["gap_cnt"], 0, 5000)
        f = u.int_in(d["def_prt"], 0, 1)
        if any(x is None for x in (p, o, g, f)) or o > p or g > p:
            return u.inv(tid, "bad_input")
        bad = o + g
        return {
            "task_id": tid,
            "status": "valid",
            "bound_issues": bad,
            "part_valid": not (bad >= 1) and (f > 0),
        }

    CHECK_FNS = {
        "sw-db-keyset-pagination-rewrite": fn_check_kset_pg,
        "sw-db-migration-chain-checksum": fn_check_mig_chk,
        "sw-db-money-timestamp-schema-lint": fn_check_mon_ts,
        "sw-db-mysql-utf8mb4-audit": fn_check_my_utf8,
        "sw-db-pg-partition-bounds-audit": fn_check_pg_part,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "RBAC role-inheritance + resource ACL JSON to escalation & dead-role audit": "sw-auth-rbac-privilege-audit",
  "SCIM 2.0 User/Group JSON + PATCH ops to RFC 7643/7644 schema audit": "sw-auth-scim-patch-schema",
  "Set-Cookie response headers + auth config to cookie hardening audit": "sw-auth-session-cookie-lint",
  "Multi-tenant ORM/SQL queries AST to missing tenant_id predicate scan": "sw-auth-tenant-filter-ast-check",
  "MFA issuer, account & policy spec to RFC 6238 otpauth:// & test vectors": "sw-auth-totp-otpauth-verify",
  "Outbound webhook URL allowlist & CIDR policy to SSRF bypass test suite": "sw-auth-webhook-ssrf-cidr-guard",
  "Service advisory lock usages to collision-free 64-bit key namespace map": "sw-db-advisory-lock-namespace",
  "Old vs new Apache Avro .avsc schemas to BACKWARD/FORWARD compat verdict": "sw-db-avro-schema-compat-check",
  "SQL foreign-key graph to ON DELETE CASCADE transitive blast-radius map": "sw-db-cascade-blast-radius",
  "ClickHouse MergeTree DDL + query filters to ORDER BY & TTL check": "sw-db-clickhouse-order-key-audit",
  "Database DSN/URI strings (with redacted passwords) to TLS & timeout lint": "sw-db-conn-uri-tls-audit",
  "Pending SQL migration scripts to DROP/TRUNCATE/DELETE-without-WHERE gate": "sw-db-destructive-ddl-guard",
  "Historical vs new Parquet/DuckDB column schemas to safe widening audit": "sw-db-duckdb-parquet-evolution",
  "Postgres CREATE TYPE ... AS ENUM DDL to zero-lock lookup-table SQL": "sw-db-enum-to-lookup-table",
  "SQL CREATE TABLE & CREATE INDEX DDL to unindexed foreign-key report": "sw-db-fk-missing-index-audit",
  "SQL SELECT ... ORDER BY ... OFFSET query to deterministic keyset SQL": "sw-db-keyset-pagination-rewrite",
  "Alembic/Flyway/Goose migration files to revision DAG & gap audit": "sw-db-migration-chain-checksum",
  "SQL schema DDL to float-currency & naive-TIMESTAMP anti-pattern audit": "sw-db-money-timestamp-schema-lint",
  "MySQL schema dump to legacy utf8mb3 & 767-byte index prefix audit": "sw-db-mysql-utf8mb4-audit",
  "Postgres RANGE/LIST partition DDL to gap, overlap & default-bloat audit": "sw-db-pg-partition-bounds-audit"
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
