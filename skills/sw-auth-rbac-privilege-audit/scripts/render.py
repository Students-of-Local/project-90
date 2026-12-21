#!/usr/bin/env python3
"""Deterministic renderer for sw-auth-rbac-privilege-audit."""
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

    def fn_render_rbac_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rol_tot"], 1, 5000)
        wc = u.int_in(d["wild_cnt"], 0, 5000)
        ac = u.int_in(d["adm_cnt"], 0, 5000)
        sv = u.int_in(d["sod_viol"], 0, 5000)
        if None in (rt, wc, ac, sv) or wc > rt or ac > rt or sv > rt:
            return u.inv(tid, "bad_input")
        apct = u.div_he(ac * 100, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "admin_pct": apct,
            "rbac_clean": wc == 0 and sv == 0 and apct <= 10,
        }

    def fn_render_scim_pt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["patch_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("|") if s.strip()]
        if len(segs) < 2 or not segs[0].startswith("schema="):
            return u.inv(tid, "bad_input")
        sch = segs[0].split("=", 1)[1].strip()
        scim_uri = "urn:ietf:params:scim:api:messages:2.0:PatchOp"
        finds = set()
        sch_ok = sch == scim_uri
        if not sch_ok:
            finds.add("bad_scim_schema")
        immut = {"id", "meta", "externalid"}
        op_n = 0
        for seg in segs[1:]:
            kv = {}
            for part in seg.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if "op" not in kv or not set(kv).issubset({"op", "path", "val"}):
                return u.inv(tid, "bad_input")
            op_n += 1
            op = kv["op"].lower()
            pth = kv.get("path", "")
            val = kv.get("val", "")
            if op not in ("add", "remove", "replace"):
                finds.add("invalid_patch_op")
            if op == "remove" and not pth:
                finds.add("remove_missing_path")
            if op in ("add", "replace") and not val:
                finds.add("missing_patch_val")
            root_attr = pth.split(".", 1)[0].split("[", 1)[0].lower()
            if root_attr in immut:
                finds.add("immutable_attr_patch")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "op_count": op_n,
            "schema_ok": sch_ok,
            "findings": flist,
            "scim_valid": len(flist) == 0,
        }

    def fn_render_ses_ck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cookies"], 220)
        lim = u.int_in(d["max_ttl_sec"], 60, 604800)
        if raw is None or lim is None:
            return u.inv(tid, "bad_input")
        seen = set()
        no_sec = []
        no_ho = []
        bad_ss = []
        exc_ttl = []
        cnt = 0
        for seg in raw.split("|"):
            parts = [p.strip() for p in seg.strip().split(";") if p.strip()]
            if not parts or "=" not in parts[0]:
                return u.inv(tid, "bad_input")
            cname, cval = parts[0].split("=", 1)
            cname, cval = cname.strip(), cval.strip()
            if not cname or not cval or cname in seen or not all(ch.isalnum() or ch in "_-" for ch in cname):
                return u.inv(tid, "bad_input")
            has_sec = False
            has_ho = False
            ss_val = None
            max_age = None
            for attr in parts[1:]:
                al = attr.lower()
                if al == "secure":
                    has_sec = True
                elif al == "httponly":
                    has_ho = True
                elif "=" in attr:
                    ak, av = attr.split("=", 1)
                    akl, avs = ak.strip().lower(), av.strip()
                    if akl == "samesite":
                        if avs.lower() not in ("strict", "lax", "none"):
                            return u.inv(tid, "bad_input")
                        ss_val = avs.lower()
                    elif akl == "max-age":
                        ma = u.csv_int(avs, 0, 31536000)
                        if ma is None:
                            return u.inv(tid, "bad_input")
                        max_age = ma
                    elif akl in ("path", "domain"):
                        if not avs or " " in avs:
                            return u.inv(tid, "bad_input")
                    else:
                        return u.inv(tid, "bad_input")
                else:
                    return u.inv(tid, "bad_input")
            seen.add(cname)
            cnt += 1
            if not has_sec:
                no_sec.append(cname)
            if not has_ho:
                no_ho.append(cname)
            if ss_val is None or (ss_val == "none" and not has_sec):
                bad_ss.append(cname)
            if max_age is None or max_age > lim:
                exc_ttl.append(cname)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        no_sec.sort()
        no_ho.sort()
        bad_ss.sort()
        exc_ttl.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cookie_count": cnt,
            "no_secure": no_sec,
            "no_httponly": no_ho,
            "bad_samesite": bad_ss,
            "excessive_ttl": exc_ttl,
            "hardened": (not no_sec) and (not no_ho) and (not bad_ss) and (not exc_ttl),
        }

    def fn_render_ten_ast(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sraw = u.str_id(d["sql_raw"], 220)
        traw = u.str_id(d["tenant_tables"], 120)
        if sraw is None or traw is None:
            return u.inv(tid, "bad_input")
        ttbls = {t.strip().lower() for t in traw.split(",") if t.strip()}
        if not ttbls:
            return u.inv(tid, "bad_input")
        qcnt = 0
        scoped = 0
        unscoped = 0
        finds = set()
        for q in sraw.split("|"):
            s = q.strip()
            if not s:
                continue
            toks = s.split()
            if len(toks) < 3:
                return u.inv(tid, "bad_input")
            lo = s.lower()
            low_t = [t.lower() for t in toks]
            tbl = ""
            if low_t[0] == "select" and "from" in low_t:
                fi = low_t.index("from")
                if fi + 1 < len(low_t):
                    tbl = low_t[fi + 1].strip(",;")
            elif low_t[0] == "update":
                tbl = low_t[1].strip(",;")
            elif low_t[0] == "delete" and len(low_t) >= 3 and low_t[1] == "from":
                tbl = low_t[2].strip(",;")
            else:
                return u.inv(tid, "bad_input")
            if not tbl:
                return u.inv(tid, "bad_input")
            qcnt += 1
            if tbl not in ttbls:
                scoped += 1
                continue
            wpos = lo.find(" where ")
            if wpos < 0:
                unscoped += 1
                finds.add("missing_tenant_filter")
                continue
            wcl = lo[wpos + 7:]
            if " or 1=1" in wcl or "tenant_id is not null" in wcl:
                unscoped += 1
                finds.add("tenant_filter_bypass")
            elif "tenant_id =" in wcl or "tenant_id=" in wcl:
                scoped += 1
            else:
                unscoped += 1
                finds.add("missing_tenant_filter")
        if qcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": qcnt,
            "scoped_count": scoped,
            "unscoped_count": unscoped,
            "findings": flist,
            "tenant_safe": len(flist) == 0,
        }

    def fn_render_totp_vr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dig_cnt"], 6, 8)
        ps = u.int_in(d["per_sec"], 15, 120)
        sw = u.int_in(d["skew_win"], 0, 5)
        so = u.int_in(d["sha_ok"], 0, 1)
        if None in (dc, ps, sw, so):
            return u.inv(tid, "bad_input")
        tol = (2 * sw + 1) * ps
        return {
            "task_id": tid,
            "status": "valid",
            "window_sec": tol,
            "totp_ok": dc in (6, 8) and ps == 30 and sw <= 1 and so == 1,
        }

    RENDER_FNS = {
        "sw-auth-rbac-privilege-audit": fn_render_rbac_aud,
        "sw-auth-scim-patch-schema": fn_render_scim_pt,
        "sw-auth-session-cookie-lint": fn_render_ses_ck,
        "sw-auth-tenant-filter-ast-check": fn_render_ten_ast,
        "sw-auth-totp-otpauth-verify": fn_render_totp_vr,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ssrf_gd": "sw-auth-webhook-ssrf-cidr-guard",
        "adv_lck": "sw-db-advisory-lock-namespace",
        "avr_cmp": "sw-db-avro-schema-compat-check",
        "cas_rad": "sw-db-cascade-blast-radius",
        "ch_ord": "sw-db-clickhouse-order-key-audit",
    }

    def fn_render_ssrf_gd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["dst_tot"], 1, 5000)
        dh = u.int_in(d["deny_hit"], 0, 5000)
        dr = u.int_in(d["dns_reb"], 0, 5000)
        to = u.int_in(d["tls_ok"], 0, 5000)
        if None in (dt, dh, dr, to) or dh > dt or dr > dt or to > dt:
            return u.inv(tid, "bad_input")
        haz = dh + dr + (dt - to)
        return {
            "task_id": tid,
            "status": "valid",
            "hazard_cnt": haz,
            "ssrf_safe": haz == 0,
        }

    def fn_render_adv_lck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ni = u.int_in(d["ns_id"], 1, 65535)
        ei = u.int_in(d["ent_id"], 1, 2147483647)
        cc = u.int_in(d["col_cnt"], 0, 100)
        tm = u.int_in(d["to_ms"], 100, 600000)
        if None in (ni, ei, cc, tm):
            return u.inv(tid, "bad_input")
        key = (ni << 32) | ei
        return {
            "task_id": tid,
            "status": "valid",
            "lock_key_64": key,
            "lock_clean": cc == 0 and tm <= 30000,
        }

    def fn_render_avr_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oraw = u.str_id(d["old_avsc"], 220)
        nraw = u.str_id(d["new_avsc"], 220)
        if oraw is None or nraw is None:
            return u.inv(tid, "bad_input")
        valid_t = {"int", "long", "float", "double", "string", "bytes", "boolean"}
        promo = {
            ("int", "long"), ("int", "float"), ("int", "double"),
            ("long", "float"), ("long", "double"), ("float", "double"),
            ("string", "bytes"), ("bytes", "string"),
        }

        def _pf(raw):
            out = {}
            for seg in raw.split("|"):
                s = seg.strip()
                if ":" not in s:
                    return None
                nm, rest = s.split(":", 1)
                nm = nm.strip()
                if "=" in rest:
                    tp, df = rest.split("=", 1)
                    has_d = bool(df.strip())
                else:
                    tp, has_d = rest, False
                tp = tp.strip().lower()
                if not nm or tp not in valid_t or nm in out:
                    return None
                out[nm] = (tp, has_d)
            return out if out else None

        old_f = _pf(oraw)
        new_f = _pf(nraw)
        if old_f is None or new_f is None:
            return u.inv(tid, "bad_input")
        back_ok = True
        fwd_ok = True
        finds = set()
        for nm, (ntp, nhd) in new_f.items():
            if nm not in old_f:
                if not nhd:
                    back_ok = False
                    finds.add("new_field_no_default")
            else:
                otp, _ = old_f[nm]
                if otp != ntp:
                    if (otp, ntp) in promo:
                        if (ntp, otp) not in promo:
                            fwd_ok = False
                            finds.add("type_widened_not_forward")
                    else:
                        back_ok = False
                        fwd_ok = False
                        finds.add("incompatible_type_change")
        for nm, (_, ohd) in old_f.items():
            if nm not in new_f and not ohd:
                fwd_ok = False
                finds.add("removed_field_no_default")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "old_fields": len(old_f),
            "new_fields": len(new_f),
            "backward_ok": back_ok,
            "forward_ok": fwd_ok,
            "full_compat": back_ok and fwd_ok,
            "findings": flist,
        }

    def fn_render_cas_rad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["fk_raw"], 220)
        tgt = u.str_id(d["target_table"], 48)
        if raw is None or tgt is None:
            return u.inv(tid, "bad_input")
        adj = {}
        ecnt = 0
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"child", "parent", "act"} or kv["act"] not in ("CASCADE", "RESTRICT", "SET_NULL"):
                return u.inv(tid, "bad_input")
            ecnt += 1
            if kv["act"] == "CASCADE":
                adj.setdefault(kv["parent"], []).append(kv["child"])
        if ecnt == 0:
            return u.inv(tid, "bad_input")
        visited = {tgt}
        q = [(tgt, 0)]
        casc = set()
        max_d = 0
        while q:
            cur, dep = q.pop(0)
            for nxt in adj.get(cur, ()):
                if nxt in visited:
                    continue
                visited.add(nxt)
                casc.add(nxt)
                nd = dep + 1
                if nd > max_d:
                    max_d = nd
                q.append((nxt, nd))
        # Directed cycle detection (3-color iterative DFS) on subgraph reachable from tgt
        state = {node: 0 for node in visited}
        cyc = False
        for start in visited:
            if state[start] != 0:
                continue
            stk = [(start, 0)]
            state[start] = 1
            while stk:
                nd, idx = stk[-1]
                nbrs = adj.get(nd, ())
                if idx < len(nbrs):
                    stk[-1] = (nd, idx + 1)
                    nb = nbrs[idx]
                    if nb not in state:
                        continue
                    if state[nb] == 1:
                        cyc = True
                        break
                    if state[nb] == 0:
                        state[nb] = 1
                        stk.append((nb, 0))
                else:
                    state[nd] = 2
                    stk.pop()
            if cyc:
                break
        clist = sorted(casc)
        return {
            "task_id": tid,
            "status": "valid",
            "edge_count": ecnt,
            "cascaded_tables": clist,
            "blast_count": len(clist),
            "max_depth": max_d,
            "has_cycle": cyc,
            "delete_safe": len(clist) == 0 and not cyc,
        }

    def fn_render_ch_ord(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tables"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        engines = {"MergeTree", "ReplacingMergeTree", "SummingMergeTree", "AggregatingMergeTree"}
        seen = set()
        bad_pref = []
        wide = []
        no_ttl = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            tbl, eng, ord_s, flt, ttl_s = cols
            ttl = u.csv_int(ttl_s, 0, 3650)
            if not tbl or tbl in seen or eng not in engines or not flt or ttl is None:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch == "_" for ch in tbl) or not all(ch.isalnum() or ch == "_" for ch in flt):
                return u.inv(tid, "bad_input")
            okeys = [c.strip() for c in ord_s.split(",") if c.strip()]
            if not okeys or any(not all(ch.isalnum() or ch == "_" for ch in c) for c in okeys):
                return u.inv(tid, "bad_input")
            seen.add(tbl)
            cnt += 1
            if okeys[0] != flt:
                bad_pref.append(tbl)
            if len(okeys) > 4 or len(set(okeys)) != len(okeys):
                wide.append(tbl)
            if ttl == 0:
                no_ttl.append(tbl)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        bad_pref.sort()
        wide.sort()
        no_ttl.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": cnt,
            "bad_prefix": bad_pref,
            "wide_order_key": wide,
            "missing_ttl": no_ttl,
            "audit_ok": (not bad_pref) and (not wide) and (not no_ttl),
        }

    RENDER_FNS = {
        "sw-auth-webhook-ssrf-cidr-guard": fn_render_ssrf_gd,
        "sw-db-advisory-lock-namespace": fn_render_adv_lck,
        "sw-db-avro-schema-compat-check": fn_render_avr_cmp,
        "sw-db-cascade-blast-radius": fn_render_cas_rad,
        "sw-db-clickhouse-order-key-audit": fn_render_ch_ord,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "uri_tls": "sw-db-conn-uri-tls-audit",
        "ddl_grd": "sw-db-destructive-ddl-guard",
        "ddb_par": "sw-db-duckdb-parquet-evolution",
        "enu_lkp": "sw-db-enum-to-lookup-table",
        "fk_idx": "sw-db-fk-missing-index-audit",
    }

    def fn_render_uri_tls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ut = u.int_in(d["uri_tot"], 1, 1000)
        vf = u.int_in(d["ver_full"], 0, 1000)
        pm = u.int_in(d["pw_mask"], 0, 1000)
        to = u.int_in(d["to_ok"], 0, 1000)
        if None in (ut, vf, pm, to) or vf > ut or pm > ut or to > ut:
            return u.inv(tid, "bad_input")
        gp = (ut - vf) + (ut - pm) + (ut - to)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "tls_pass": gp == 0,
        }

    def fn_render_ddl_grd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["sql_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        stmts = [s.strip() for s in raw.split(";") if s.strip()]
        if not stmts:
            return u.inv(tid, "bad_input")
        destr = 0
        finds = set()
        for st in stmts:
            up = " ".join(st.upper().split())
            bad = False
            if "DROP TABLE" in up or "DROP COLUMN" in up or "DROP DATABASE" in up:
                finds.add("drop_table_or_col")
                bad = True
            if up.startswith("TRUNCATE "):
                finds.add("truncate_table")
                bad = True
            if up.startswith("DELETE FROM ") and " WHERE " not in up:
                finds.add("delete_without_where")
                bad = True
            if up.startswith("UPDATE ") and " SET " in up and " WHERE " not in up:
                finds.add("update_without_where")
                bad = True
            if up.startswith("CREATE INDEX ") or up.startswith("CREATE UNIQUE INDEX "):
                if "CONCURRENTLY" not in up:
                    finds.add("non_concurrent_index")
            if bad:
                destr += 1
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(stmts),
            "destr_count": destr,
            "findings": flist,
            "ddl_safe": len(flist) == 0,
        }

    def fn_render_ddb_par(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fil_tot"], 1, 10000)
        ca = u.int_in(d["col_add"], 0, 500)
        tb = u.int_in(d["typ_brk"], 0, 500)
        no = u.int_in(d["null_ok"], 0, 1)
        if None in (ft, ca, tb, no):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "union_by_name": ca > 0,
            "evo_safe": tb == 0 and no == 1,
        }

    def fn_render_enu_lkp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["ddl_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        s = " ".join(raw.split())
        up = s.upper()
        if not up.startswith("CREATE TYPE ") or " AS ENUM (" not in up or not s.endswith(")"):
            return u.inv(tid, "bad_input")
        ae = up.find(" AS ENUM (")
        tname = s[12:ae].strip().lower()
        if not tname or any(not (c.isalnum() or c == "_") for c in tname):
            return u.inv(tid, "bad_input")
        inner = s[ae + 10:-1].strip()
        if not inner:
            return u.inv(tid, "bad_input")
        vals = []
        for tok in inner.split(","):
            v = tok.strip()
            if len(v) < 3 or not (v.startswith("'") and v.endswith("'")):
                return u.inv(tid, "bad_input")
            body = v[1:-1]
            if not body or "'" in body or ";" in body or "--" in body:
                return u.inv(tid, "bad_input")
            vals.append(body)
        dups = len(vals) - len(set(vals))
        lkp = f"{tname}_lookup"
        ins = ", ".join(f"('{v}')" for v in dict.fromkeys(vals))
        sql = f"CREATE TABLE {lkp} (code TEXT PRIMARY KEY); INSERT INTO {lkp} VALUES {ins};"
        return {
            "task_id": tid,
            "status": "valid",
            "type_name": tname,
            "lookup_table": lkp,
            "value_count": len(vals),
            "dup_values": dups,
            "create_sql": sql,
            "lkp_ready": dups == 0 and len(vals) >= 1,
        }

    def fn_render_fk_idx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["ddl_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        fks = []
        indexed = set()
        for seg in raw.split("|"):
            s = " ".join(seg.strip().split())
            if not s:
                continue
            up = s.upper()
            if up.startswith("CREATE TABLE "):
                lp = s.find("(")
                rp = s.rfind(")")
                if lp <= 13 or rp <= lp:
                    return u.inv(tid, "bad_input")
                tname = s[13:lp].strip().lower()
                cols = s[lp + 1:rp]
                cdefs = []
                buf = []
                dep = 0
                for ch in cols:
                    if ch == "(":
                        dep += 1
                        buf.append(ch)
                    elif ch == ")":
                        dep -= 1
                        if dep < 0:
                            return u.inv(tid, "bad_input")
                        buf.append(ch)
                    elif ch == "," and dep == 0:
                        cdefs.append("".join(buf))
                        buf = []
                    else:
                        buf.append(ch)
                if dep != 0:
                    return u.inv(tid, "bad_input")
                cdefs.append("".join(buf))
                for cdef in cdefs:
                    cd = cdef.strip()
                    up_cd = cd.upper()
                    if " REFERENCES " in up_cd:
                        if "FOREIGN KEY" in up_cd:
                            fk_i = up_cd.find("FOREIGN KEY")
                            f_lp = cd.find("(", fk_i)
                            f_rp = cd.find(")", f_lp) if f_lp >= 0 else -1
                            if f_lp < 0 or f_rp <= f_lp + 1:
                                return u.inv(tid, "bad_input")
                            cname = cd[f_lp + 1:f_rp].split(",")[0].strip().lower()
                            if not cname:
                                return u.inv(tid, "bad_input")
                        else:
                            cname = cd.split()[0].lower()
                        fks.append((tname, cname))
            elif up.startswith("CREATE INDEX ") or up.startswith("CREATE UNIQUE INDEX "):
                on_i = up.find(" ON ")
                lp = s.find("(", on_i)
                rp = s.find(")", lp)
                if on_i < 0 or lp < 0 or rp < 0:
                    return u.inv(tid, "bad_input")
                tname = s[on_i + 4:lp].strip().lower()
                first_c = s[lp + 1:rp].split(",")[0].strip().lower()
                indexed.add((tname, first_c))
            else:
                return u.inv(tid, "bad_input")
        if not fks:
            return u.inv(tid, "bad_input")
        unidx = sorted(f"{t}.{c}" for t, c in fks if (t, c) not in indexed)
        idx_n = len(fks) - len(unidx)
        return {
            "task_id": tid,
            "status": "valid",
            "fk_count": len(fks),
            "indexed_count": idx_n,
            "missing_count": len(unidx),
            "unindexed_fks": unidx,
            "fk_healthy": len(unidx) == 0,
        }

    RENDER_FNS = {
        "sw-db-conn-uri-tls-audit": fn_render_uri_tls,
        "sw-db-destructive-ddl-guard": fn_render_ddl_grd,
        "sw-db-duckdb-parquet-evolution": fn_render_ddb_par,
        "sw-db-enum-to-lookup-table": fn_render_enu_lkp,
        "sw-db-fk-missing-index-audit": fn_render_fk_idx,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "kset_pg": "sw-db-keyset-pagination-rewrite",
        "mig_chk": "sw-db-migration-chain-checksum",
        "mon_ts": "sw-db-money-timestamp-schema-lint",
        "my_utf8": "sw-db-mysql-utf8mb4-audit",
        "pg_part": "sw-db-pg-partition-bounds-audit",
    }

    def fn_render_kset_pg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["sql_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        s = " ".join(raw.split())
        up = s.upper()
        if not up.startswith("SELECT ") or " FROM " not in up or " ORDER BY " not in up or " LIMIT " not in up:
            return u.inv(tid, "bad_input")
        fi = up.find(" FROM ")
        oi = up.find(" ORDER BY ", fi + 6) if fi >= 0 else -1
        li = up.find(" LIMIT ", oi + 10) if oi >= 0 else -1
        if oi < 0 or li < 0:
            return u.inv(tid, "bad_input")
        tbl_parts = s[fi + 6:oi].strip().split()
        if not tbl_parts:
            return u.inv(tid, "bad_input")
        tbl = tbl_parts[0].lower()
        ob_str = s[oi + 10:li].strip()
        lim_tail = s[li + 7:].strip()
        off_val = 0
        if " OFFSET " in lim_tail.upper():
            op = lim_tail.upper().find(" OFFSET ")
            ls = lim_tail[:op].strip()
            os_ = lim_tail[op + 8:].strip()
            if not (u.digits(ls) and u.digits(os_)):
                return u.inv(tid, "bad_input")
            lim_val = int(ls)
            off_val = int(os_)
        else:
            if not u.digits(lim_tail):
                return u.inv(tid, "bad_input")
            lim_val = int(lim_tail)
        cols = []
        dirs = set()
        for part in ob_str.split(","):
            toks = part.strip().split()
            if not toks or len(toks) > 2:
                return u.inv(tid, "bad_input")
            cn = toks[0].lower()
            dr = toks[1].upper() if len(toks) == 2 else "ASC"
            if dr not in ("ASC", "DESC"):
                return u.inv(tid, "bad_input")
            cols.append(cn)
            dirs.add(dr)
        if not cols or len(dirs) != 1:
            return u.inv(tid, "bad_input")
        has_tie = "id" in cols or cols[-1].endswith("_id")
        op_cmp = "<" if next(iter(dirs)) == "DESC" else ">"
        params = ", ".join(f"${i + 1}" for i in range(len(cols)))
        kw = f"({', '.join(cols)}) {op_cmp} ({params})"
        return {
            "task_id": tid,
            "status": "valid",
            "table_name": tbl,
            "limit_val": lim_val,
            "offset_val": off_val,
            "order_cols": cols,
            "has_tiebreaker": has_tie,
            "keyset_where": kw,
            "keyset_ok": off_val == 0 and has_tie,
        }

    def fn_render_mig_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["migrations"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        hex_c = set("0123456789abcdef")
        rows = []
        revs = set()
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            rev, par, wsha, asha = cols
            if not rev or not par or rev == "root" or rev in revs:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch in "_-" for ch in rev) or not all(ch.isalnum() or ch in "_-" for ch in par):
                return u.inv(tid, "bad_input")
            if len(wsha) != 8 or len(asha) != 8 or not set(wsha).issubset(hex_c) or not set(asha).issubset(hex_c):
                return u.inv(tid, "bad_input")
            revs.add(rev)
            rows.append((rev, par, wsha, asha))
        if not rows:
            return u.inv(tid, "bad_input")
        broken = []
        bad_chk = []
        has_child = set()
        children = {}
        root_revs = []
        for rev, par, wsha, asha in rows:
            if par == "root":
                root_revs.append(rev)
            elif par not in revs or par == rev:
                broken.append(rev)
            else:
                has_child.add(par)
                children.setdefault(par, []).append(rev)
            if wsha != asha:
                bad_chk.append(rev)
        all_reached = False
        if len(root_revs) == 1:
            seen_walk = {root_revs[0]}
            stk_w = [root_revs[0]]
            while stk_w:
                cur_r = stk_w.pop()
                for nxt_r in children.get(cur_r, ()):
                    if nxt_r not in seen_walk:
                        seen_walk.add(nxt_r)
                        stk_w.append(nxt_r)
            all_reached = len(seen_walk) == len(revs)
        heads = sorted(r for r in revs if r not in has_child)
        broken.sort()
        bad_chk.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "migration_count": len(rows),
            "broken_parents": broken,
            "checksum_mismatches": bad_chk,
            "branch_heads": heads,
            "chain_ok": (not broken) and (not bad_chk) and len(root_revs) == 1 and len(heads) == 1 and all_reached,
        }

    def fn_render_mon_ts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["ddl_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        s = " ".join(raw.split())
        up = s.upper()
        lp = s.find("(")
        rp = s.rfind(")")
        if not up.startswith("CREATE TABLE ") or lp <= 13 or rp <= lp:
            return u.inv(tid, "bad_input")
        money_k = ("price", "amount", "cost", "total", "balance", "fee", "usd", "tax")
        float_t = {"FLOAT", "REAL", "DOUBLE", "FLOAT4", "FLOAT8"}
        ccnt = 0
        fm = 0
        nts = 0
        finds = set()
        cdefs = []
        buf = []
        dep = 0
        for ch in s[lp + 1:rp]:
            if ch == "(":
                dep += 1
                buf.append(ch)
            elif ch == ")":
                dep -= 1
                if dep < 0:
                    return u.inv(tid, "bad_input")
                buf.append(ch)
            elif ch == "," and dep == 0:
                cdefs.append("".join(buf))
                buf = []
            else:
                buf.append(ch)
        if dep != 0:
            return u.inv(tid, "bad_input")
        cdefs.append("".join(buf))
        for cdef in cdefs:
            toks = cdef.strip().split()
            if len(toks) < 2:
                return u.inv(tid, "bad_input")
            cname = toks[0].lower()
            ctype = toks[1].upper()
            base_t = ctype.split("(", 1)[0]
            rest = " ".join(toks[1:]).upper()
            ccnt += 1
            if any(k in cname for k in money_k) and base_t in float_t:
                fm += 1
                finds.add("float_money_col")
            if (base_t == "TIMESTAMP" and "WITH TIME ZONE" not in rest) or base_t == "DATETIME":
                nts += 1
                finds.add("naive_timestamp_col")
        if ccnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "col_count": ccnt,
            "float_money_count": fm,
            "naive_ts_count": nts,
            "findings": flist,
            "schema_safe": len(flist) == 0,
        }

    def fn_render_my_utf8(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["schema"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = set()
        leg = []
        bcol = []
        over = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            tbl, cs, col, vlen_s = cols
            vlen = u.csv_int(vlen_s, 0, 1000)
            if not tbl or tbl in seen or not cs or not col or vlen is None:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch == "_" for ch in tbl) or not all(ch.isalnum() or ch == "_" for ch in cs) or not all(ch.isalnum() or ch == "_" for ch in col):
                return u.inv(tid, "bad_input")
            seen.add(tbl)
            cnt += 1
            if cs.lower() != "utf8mb4":
                leg.append(tbl)
            if not col.lower().startswith("utf8mb4_"):
                bcol.append(tbl)
            if vlen > 191:
                over.append(tbl)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        leg.sort()
        bcol.sort()
        over.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "table_count": cnt,
            "legacy_charsets": leg,
            "bad_collations": bcol,
            "oversized_prefixes": over,
            "utf8mb4_ok": (not leg) and (not bcol) and (not over),
        }

    def fn_render_pg_part(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["prt_tot"], 1, 5000)
        oc = u.int_in(d["ovlp_cnt"], 0, 5000)
        gc = u.int_in(d["gap_cnt"], 0, 5000)
        dp = u.int_in(d["def_prt"], 0, 1)
        if None in (pt, oc, gc, dp) or oc > pt or gc > pt:
            return u.inv(tid, "bad_input")
        iss = oc + gc
        return {
            "task_id": tid,
            "status": "valid",
            "bound_issues": iss,
            "part_valid": iss == 0 and dp == 1,
        }

    RENDER_FNS = {
        "sw-db-keyset-pagination-rewrite": fn_render_kset_pg,
        "sw-db-migration-chain-checksum": fn_render_mig_chk,
        "sw-db-money-timestamp-schema-lint": fn_render_mon_ts,
        "sw-db-mysql-utf8mb4-audit": fn_render_my_utf8,
        "sw-db-pg-partition-bounds-audit": fn_render_pg_part,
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
