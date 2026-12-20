#!/usr/bin/env python3
"""Clean-room independent verifier for sw-api-openapi-server-env-lint."""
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
  "sw-api-openapi-server-env-lint": "sw-api-openapi-server-env-lint",
  "sw-api-persisted-graphql-hashes": "sw-api-persisted-graphql-hashes",
  "sw-api-problem-json-catalog": "sw-api-problem-json-catalog",
  "sw-api-protobuf-wellknown-lint": "sw-api-protobuf-wellknown-lint",
  "sw-api-redis-cluster-hashslot": "sw-api-redis-cluster-hashslot",
  "sw-api-redis-lua-atomicity-lint": "sw-api-redis-lua-atomicity-lint",
  "sw-api-rest-method-idempotency": "sw-api-rest-method-idempotency",
  "sw-api-retry-thundering-herd-sim": "sw-api-retry-thundering-herd-sim",
  "sw-api-sdk-pagination-test-gen": "sw-api-sdk-pagination-test-gen",
  "sw-api-sdk-retry-error-matrix": "sw-api-sdk-retry-error-matrix",
  "sw-api-sqlite-fts5-query-sanitize": "sw-api-sqlite-fts5-query-sanitize",
  "sw-api-sse-stream-contract": "sw-api-sse-stream-contract",
  "sw-api-usage-metering-dedupe": "sw-api-usage-metering-dedupe",
  "sw-api-webauthn-rp-policy": "sw-api-webauthn-rp-policy",
  "sw-api-webhook-delivery-ip-cidr": "sw-api-webhook-delivery-ip-cidr",
  "sw-api-webhook-secret-rotation": "sw-api-webhook-secret-rotation",
  "sw-auth-api-key-checksum-spec": "sw-auth-api-key-checksum-spec",
  "sw-auth-mtls-san-acl-map": "sw-auth-mtls-san-acl-map",
  "sw-auth-oauth21-pkce-audit": "sw-auth-oauth21-pkce-audit",
  "sw-auth-oidc-jwks-lint": "sw-auth-oidc-jwks-lint"
}
REQ_FIELDS = {
  "sw-api-openapi-server-env-lint": [
    "servers_spec",
    "schemes_spec"
  ],
  "sw-api-persisted-graphql-hashes": [
    "ops_spec"
  ],
  "sw-api-problem-json-catalog": [
    "catalog_raw"
  ],
  "sw-api-protobuf-wellknown-lint": [
    "proto_spec"
  ],
  "sw-api-redis-cluster-hashslot": [
    "keys_raw"
  ],
  "sw-api-redis-lua-atomicity-lint": [
    "lua_raw",
    "max_ms"
  ],
  "sw-api-rest-method-idempotency": [
    "routes_raw"
  ],
  "sw-api-retry-thundering-herd-sim": [
    "sim_spec"
  ],
  "sw-api-sdk-pagination-test-gen": [
    "pages_raw"
  ],
  "sw-api-sdk-retry-error-matrix": [
    "errors_raw"
  ],
  "sw-api-sqlite-fts5-query-sanitize": [
    "query_raw",
    "max_terms"
  ],
  "sw-api-sse-stream-contract": [
    "evt_tot",
    "id_ok",
    "ka_sec",
    "rty_ms"
  ],
  "sw-api-usage-metering-dedupe": [
    "raw_evt",
    "dup_evt",
    "late_evt",
    "unit_c"
  ],
  "sw-api-webauthn-rp-policy": [
    "policy_spec"
  ],
  "sw-api-webhook-delivery-ip-cidr": [
    "cidrs_raw"
  ],
  "sw-api-webhook-secret-rotation": [
    "act_keys",
    "ovlp_hr",
    "old_age",
    "max_age"
  ],
  "sw-auth-api-key-checksum-spec": [
    "keys_raw"
  ],
  "sw-auth-mtls-san-acl-map": [
    "acl_raw",
    "trust_domain"
  ],
  "sw-auth-oauth21-pkce-audit": [
    "client_spec"
  ],
  "sw-auth-oidc-jwks-lint": [
    "jwks_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-api-openapi-server-env-lint": [
    "schemes_spec",
    "servers_spec"
  ],
  "sw-api-persisted-graphql-hashes": [
    "ops_spec"
  ],
  "sw-api-problem-json-catalog": [
    "catalog_raw"
  ],
  "sw-api-protobuf-wellknown-lint": [
    "proto_spec"
  ],
  "sw-api-redis-cluster-hashslot": [
    "keys_raw"
  ],
  "sw-api-redis-lua-atomicity-lint": [
    "lua_raw",
    "max_ms"
  ],
  "sw-api-rest-method-idempotency": [
    "routes_raw"
  ],
  "sw-api-retry-thundering-herd-sim": [
    "sim_spec"
  ],
  "sw-api-sdk-pagination-test-gen": [
    "pages_raw"
  ],
  "sw-api-sdk-retry-error-matrix": [
    "errors_raw"
  ],
  "sw-api-sqlite-fts5-query-sanitize": [
    "max_terms",
    "query_raw"
  ],
  "sw-api-sse-stream-contract": [
    "evt_tot",
    "id_ok",
    "ka_sec",
    "rty_ms"
  ],
  "sw-api-usage-metering-dedupe": [
    "dup_evt",
    "late_evt",
    "raw_evt",
    "unit_c"
  ],
  "sw-api-webauthn-rp-policy": [
    "policy_spec"
  ],
  "sw-api-webhook-delivery-ip-cidr": [
    "cidrs_raw"
  ],
  "sw-api-webhook-secret-rotation": [
    "act_keys",
    "max_age",
    "old_age",
    "ovlp_hr"
  ],
  "sw-auth-api-key-checksum-spec": [
    "keys_raw"
  ],
  "sw-auth-mtls-san-acl-map": [
    "acl_raw",
    "trust_domain"
  ],
  "sw-auth-oauth21-pkce-audit": [
    "client_spec"
  ],
  "sw-auth-oidc-jwks-lint": [
    "jwks_raw"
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
        "oas_env": "sw-api-openapi-server-env-lint",
        "gql_apq": "sw-api-persisted-graphql-hashes",
        "prob_cat": "sw-api-problem-json-catalog",
        "proto_wkt": "sw-api-protobuf-wellknown-lint",
        "redis_slot": "sw-api-redis-cluster-hashslot"
    }

    def fn_check_oas_env(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            s_raw, c_raw = d["servers_spec"], d["schemes_spec"]
            for txt in (s_raw, c_raw):
                if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                    return u.inv(tid, "bad_input")
                if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                    return u.inv(tid, "bad_input")
                st = txt.strip()
                if len(st) < 1 or len(st) > 2000:
                    return u.inv(tid, "bad_input")
            s_chunks = s_raw.strip().split("|")
            if len(s_chunks) > 100:
                return u.inv(tid, "bad_input")
            seen_e = set()
            plain = []
            dev_h = []
            for ch in s_chunks:
                c = ch.strip()
                if not c:
                    return u.inv(tid, "bad_input")
                mp = {}
                for tok in c.split(";"):
                    t = tok.strip()
                    pos = t.find("=")
                    if pos <= 0:
                        return u.inv(tid, "bad_input")
                    fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                    if not fk or not fv or fk in mp:
                        return u.inv(tid, "bad_input")
                    mp[fk] = fv
                if len(mp) != 2 or "env" not in mp or "url" not in mp:
                    return u.inv(tid, "bad_input")
                en, ur = mp["env"], mp["url"]
                if len(en) > 24 or " " in en or en in seen_e or " " in ur:
                    return u.inv(tid, "bad_input")
                if ur.startswith("https://"):
                    body_u = ur[8:]
                elif ur.startswith("http://"):
                    body_u = ur[7:]
                else:
                    return u.inv(tid, "bad_input")
                h = body_u.split("/", 1)[0].split(":", 1)[0].lower()
                if not h:
                    return u.inv(tid, "bad_input")
                seen_e.add(en)
                if ur.startswith("http://"):
                    plain.append(en)
                if h in ("localhost", "127.0.0.1", "0.0.0.0") or h.endswith(".local"):
                    dev_h.append(en)
            sc_set = set()
            if c_raw.strip() != "none":
                c_chunks = c_raw.strip().split("|")
                if len(c_chunks) > 50:
                    return u.inv(tid, "bad_input")
                for ch in c_chunks:
                    c = ch.strip()
                    if not c:
                        return u.inv(tid, "bad_input")
                    mp = {}
                    for tok in c.split(";"):
                        t = tok.strip()
                        pos = t.find("=")
                        if pos <= 0:
                            return u.inv(tid, "bad_input")
                        fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                        if not fk or not fv or fk in mp:
                            return u.inv(tid, "bad_input")
                        mp[fk] = fv
                    if len(mp) != 2 or "name" not in mp or "type" not in mp:
                        return u.inv(tid, "bad_input")
                    nm, tp = mp["name"], mp["type"]
                    if len(nm) > 32 or " " in nm or nm in sc_set or tp not in ("http", "apiKey", "oauth2", "openIdConnect"):
                        return u.inv(tid, "bad_input")
                    sc_set.add(nm)
            return {
                "task_id": tid,
                "status": "valid",
                "server_count": len(seen_e),
                "scheme_count": len(sc_set),
                "http_envs": sorted(plain),
                "dev_host_envs": sorted(dev_h),
                "env_clean": (len(plain) == 0) and (len(dev_h) == 0) and (len(sc_set) >= 1),
            }

    def fn_check_gql_apq(tid, d, u):
            import hashlib
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            absent = [k for k in req if d.get(k) is None]
            if absent:
                return u.need(tid, absent)
            txt = d["ops_spec"]
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            body = txt.strip()
            if len(body) < 1 or len(body) > 2000:
                return u.inv(tid, "bad_input")
            chunks = body.split("|")
            if len(chunks) > 100:
                return u.inv(tid, "bad_input")
            names = set()
            mut_n = 0
            out = []
            for ch in chunks:
                c = ch.strip()
                if not c:
                    return u.inv(tid, "bad_input")
                mp = {}
                for tok in c.split(";"):
                    t = tok.strip()
                    pos = t.find("=")
                    if pos <= 0:
                        return u.inv(tid, "bad_input")
                    fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                    if not fk or not fv or fk in mp:
                        return u.inv(tid, "bad_input")
                    mp[fk] = fv
                if len(mp) != 2 or "op" not in mp or "body" not in mp:
                    return u.inv(tid, "bad_input")
                nm = mp["op"]
                gql = " ".join(mp["body"].split())
                if len(nm) > 32 or " " in nm or nm in names:
                    return u.inv(tid, "bad_input")
                sp = gql.find(" ")
                if sp <= 0 or gql[:sp] not in ("query", "mutation", "subscription"):
                    return u.inv(tid, "bad_input")
                depth = 0
                opened = False
                for ch_g in gql:
                    if ch_g == "{":
                        depth += 1
                        opened = True
                    elif ch_g == "}":
                        depth -= 1
                        if depth < 0:
                            return u.inv(tid, "bad_input")
                if (not opened) or depth != 0:
                    return u.inv(tid, "bad_input")
                names.add(nm)
                if gql[:sp] == "mutation":
                    mut_n += 1
                hx = hashlib.sha256(gql.encode("ascii")).hexdigest()
                out.append(nm + "=" + hx)
            out.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "op_count": len(names),
                "mutation_count": mut_n,
                "allowlist": out,
                "all_queries": mut_n == 0,
            }

    def fn_check_prob_cat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["catalog_raw"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in txt.split(";")]
        if len(parts) < 2 or len(parts) > 9 or parts[0][:5] != "base=":
            return u.inv(tid, "bad_input")
        burl = parts[0][5:].strip()
        if burl[:8] != "https://" or burl.endswith("/") or not (12 <= len(burl) <= 60) or " " in burl:
            return u.inv(tid, "bad_input")
        c_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")
        s_ch = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        clss = set()
        slgs = []
        bad_s = n4 = n5 = 0
        out_u = []
        for row in parts[1:]:
            cols = row.split("|")
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            cn, sg, ss, tt = [x.strip() for x in cols]
            if not (2 <= len(cn) <= 28) or not set(cn).issubset(c_ch) or cn in clss:
                return u.inv(tid, "bad_input")
            if not (2 <= len(sg) <= 24) or sg[0] == "-" or sg[-1] == "-" or not set(sg).issubset(s_ch):
                return u.inv(tid, "bad_input")
            if len(ss) != 3 or not u.digits(ss) or not (1 <= len(tt) <= 40):
                return u.inv(tid, "bad_input")
            code = int(ss)
            if code < 100 or code > 599:
                return u.inv(tid, "bad_input")
            clss.add(cn)
            slgs.append(sg)
            if code < 400:
                bad_s += 1
            elif code < 500:
                n4 += 1
            else:
                n5 += 1
            out_u.append(f"{burl}/{sg}")
        dups = len(slgs) - len(set(slgs))
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(out_u),
            "dup_slugs": dups,
            "bad_status": bad_s,
            "client_err_count": n4,
            "server_err_count": n5,
            "type_uris": out_u,
            "catalog_ok": dups == 0 and bad_s == 0,
        }

    def fn_check_pb_wkt(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            absent = [k for k in req if d.get(k) is None]
            if absent:
                return u.need(tid, absent)
            txt = d["proto_spec"]
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            body = txt.strip()
            if len(body) < 1 or len(body) > 2000:
                return u.inv(tid, "bad_input")
            chunks = body.split("|")
            if len(chunks) > 200:
                return u.inv(tid, "bad_input")
            types_ok = {"string", "int32", "int64", "bool", "bytes", "Timestamp", "Duration"}
            mn_set = set()
            id_set = set()
            good = 0
            fix = []
            for ch in chunks:
                c = ch.strip()
                if not c:
                    return u.inv(tid, "bad_input")
                mp = {}
                for tok in c.split(";"):
                    t = tok.strip()
                    pos = t.find("=")
                    if pos <= 0:
                        return u.inv(tid, "bad_input")
                    fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                    if not fk or not fv or fk in mp:
                        return u.inv(tid, "bad_input")
                    mp[fk] = fv
                if len(mp) != 4 or not all(k in mp for k in ("msg", "type", "name", "num")):
                    return u.inv(tid, "bad_input")
                m0, t0, n0 = mp["msg"], mp["type"], mp["name"]
                tag = u.csv_int(mp["num"], 1, 536870911)
                if tag is None or t0 not in types_ok or len(m0) > 32 or len(n0) > 32 or " " in m0 or " " in n0:
                    return u.inv(tid, "bad_input")
                if (m0, n0) in mn_set or (m0, tag) in id_set:
                    return u.inv(tid, "bad_input")
                mn_set.add((m0, n0))
                id_set.add((m0, tag))
                if t0 == "Timestamp" or t0 == "Duration":
                    good += 1
                elif t0 == "string":
                    ln = n0.lower()
                    if ln == "timestamp" or any(ln.endswith(sf) for sf in ("_at", "_date", "_time", "_ts")):
                        fix.append(m0 + "." + n0 + "->google.protobuf.Timestamp")
                    elif ln == "duration" or any(ln.endswith(sf) for sf in ("_dur", "_duration", "_ttl", "_timeout")):
                        fix.append(m0 + "." + n0 + "->google.protobuf.Duration")
            fix.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "field_count": len(mn_set),
                "wkt_count": good,
                "patches": fix,
                "wkt_clean": len(fix) == 0,
            }

    def fn_check_redis_slot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["keys_raw"], 210)
        if txt is None or any(ord(ch) <= 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        items = txt.split("|")
        if len(items) < 1 or len(items) > 12 or any(len(k) < 1 or len(k) > 48 for k in items):
            return u.inv(tid, "bad_input")
        res_slots = []
        tag_n = 0
        for key in items:
            lb = key.find("{")
            sub = key
            if lb != -1:
                rb = key.find("}", lb + 1)
                if rb != -1 and rb > lb + 1:
                    sub = key[lb + 1 : rb]
                    tag_n += 1
            rem = 0
            for ch in sub:
                rem ^= ord(ch) << 8
                for _ in range(8):
                    if rem & 32768:
                        rem = ((rem << 1) ^ 4129) & 65535
                    else:
                        rem = (rem << 1) & 65535
            res_slots.append(rem % 16384)
        u_cnt = len(set(res_slots))
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(items),
            "slots": res_slots,
            "unique_slots": u_cnt,
            "tagged_count": tag_n,
            "cross_slot": u_cnt > 1,
            "same_slot": u_cnt == 1,
        }

    CHECK_FNS = {
        'sw-api-openapi-server-env-lint': fn_check_oas_env,
        'sw-api-persisted-graphql-hashes': fn_check_gql_apq,
        'sw-api-problem-json-catalog': fn_check_prob_cat,
        'sw-api-protobuf-wellknown-lint': fn_check_pb_wkt,
        'sw-api-redis-cluster-hashslot': fn_check_redis_slot,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "lua_lint": "sw-api-redis-lua-atomicity-lint",
        "rest_idemp": "sw-api-rest-method-idempotency",
        "herd_sim": "sw-api-retry-thundering-herd-sim",
        "pag_gen": "sw-api-sdk-pagination-test-gen",
        "retry_mat": "sw-api-sdk-retry-error-matrix"
    }

    def fn_check_lua_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["lua_raw"], 210)
        lim = u.int_in(d["max_ms"], 1, 5000)
        if txt is None or lim is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in txt.split(";")]
        if len(parts) < 2 or len(parts) > 11 or parts[0][:7] != "est_ms=":
            return u.inv(tid, "bad_input")
        ms_s = parts[0][7:].strip()
        if not u.digits(ms_s) or (len(ms_s) > 1 and ms_s[0] == "0"):
            return u.inv(tid, "bad_input")
        ems = int(ms_s)
        if ems < 1 or ems > 10000:
            return u.inv(tid, "bad_input")
        body = parts[1:]
        if any(len(ln) == 0 for ln in body):
            return u.inv(tid, "bad_input")
        bad_nd = ("math.random", "os.time", "TIME", "RANDOMKEY", "SRANDMEMBER")
        w_cmds = ("'SET'", "'DEL'", "'INCR'", "'HSET'", "'LPUSH'", "'RPUSH'", "'ZADD'", "'EXPIRE'")
        has_k = False
        nd_n = dk_n = w_n = 0
        for st in body:
            if "KEYS[" in st:
                has_k = True
            if any(t in st for t in bad_nd):
                nd_n += 1
            if ("redis.call(" in st or "redis.pcall(" in st) and ("KEYS[" not in st):
                dk_n += 1
            if any(w in st for w in w_cmds):
                w_n += 1
        b_ok = ems <= lim
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(body),
            "est_ms": ems,
            "uses_keys": has_k,
            "nondet_hits": nd_n,
            "dynamic_key_hits": dk_n,
            "write_cmds": w_n,
            "budget_ok": b_ok,
            "atomic_ok": has_k and nd_n == 0 and dk_n == 0 and b_ok,
        }

    def fn_check_rest_idemp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["routes_raw"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split("|")]
        if len(items) < 1 or len(items) > 10:
            return u.inv(tid, "bad_input")
        all_m = {"GET", "HEAD", "OPTIONS", "PUT", "DELETE", "POST", "PATCH"}
        ok_p = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789/_:{}-")
        s_cnt = u_cnt = ni_cnt = bs_cnt = 0
        for it in items:
            bits = it.split("~")
            if len(bits) != 5:
                return u.inv(tid, "bad_input")
            vb, pt, mt, ip, bd = [x.strip() for x in bits]
            if vb not in all_m or not (1 <= len(pt) <= 40) or pt[0] != "/" or not set(pt).issubset(ok_p):
                return u.inv(tid, "bad_input")
            if mt not in ("0", "1") or ip not in ("0", "1") or bd not in ("0", "1"):
                return u.inv(tid, "bad_input")
            if vb in ("GET", "HEAD", "OPTIONS"):
                s_cnt += 1
                if mt == "1":
                    u_cnt += 1
                if bd == "1":
                    bs_cnt += 1
            if vb in ("GET", "HEAD", "OPTIONS", "PUT", "DELETE") and ip == "0":
                ni_cnt += 1
        return {
            "task_id": tid,
            "status": "valid",
            "route_count": len(items),
            "safe_routes": s_cnt,
            "unsafe_safe_verbs": u_cnt,
            "non_idemp_violations": ni_cnt,
            "body_on_safe": bs_cnt,
            "verbs_ok": (u_cnt == 0) and (ni_cnt == 0) and (bs_cnt == 0),
        }

    def fn_check_herd_sim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["sim_spec"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"clients", "retries", "base_ms", "jitter", "cap_x100"}:
            return u.inv(tid, "bad_input")
        j_bps = {"none": 10000, "equal": 5000, "full": 2500, "decorr": 2000}
        jm = mp["jitter"]
        if jm not in j_bps:
            return u.inv(tid, "bad_input")
        nums = {}
        for k, lo, hi in (("clients", 1, 100000), ("retries", 0, 10), ("base_ms", 10, 60000), ("cap_x100", 100, 2000)):
            t = mp[k]
            if not u.digits(t) or (len(t) > 1 and t[0] == "0"):
                return u.inv(tid, "bad_input")
            v = int(t)
            if v < lo or v > hi:
                return u.inv(tid, "bad_input")
            nums[k] = v
        c = nums["clients"]
        r = nums["retries"]
        b = nums["base_ms"]
        pk = c + u.div_he(c * r * j_bps[jm], 10000)
        sg = u.div_he(pk * 100, c)
        return {
            "task_id": tid,
            "status": "valid",
            "total_requests": c + c * r,
            "peak_requests": pk,
            "surge_x100": sg,
            "max_backoff_ms": b * (2 ** r),
            "jitter": jm,
            "herd_safe": (jm != "none") and (sg <= nums["cap_x100"]),
        }

    def fn_check_pag_gen(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["pages_raw"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in txt.split(";")]
        if len(parts) < 3 or len(parts) > 14 or parts[0][:5] != "mode=" or parts[1][:10] != "max_pages=":
            return u.inv(tid, "bad_input")
        md = parts[0][5:].strip()
        ms = parts[1][10:].strip()
        if md not in ("cursor", "link") or not u.digits(ms) or (len(ms) > 1 and ms[0] == "0"):
            return u.inv(tid, "bad_input")
        cap = int(ms)
        if cap < 1 or cap > 100:
            return u.inv(tid, "bad_input")
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        tbl = {}
        start = None
        for row in parts[2:]:
            cols = row.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            p_id, cnt_s, nx = [c.strip() for c in cols]
            if not (1 <= len(p_id) <= 16) or not set(p_id).issubset(ok_ch) or p_id in tbl:
                return u.inv(tid, "bad_input")
            if not u.digits(cnt_s) or (len(cnt_s) > 1 and cnt_s[0] == "0"):
                return u.inv(tid, "bad_input")
            cnt = int(cnt_s)
            if cnt > 1000:
                return u.inv(tid, "bad_input")
            if nx != "-" and (not (1 <= len(nx) <= 16) or not set(nx).issubset(ok_ch)):
                return u.inv(tid, "bad_input")
            tbl[p_id] = (cnt, nx)
            if start is None:
                start = p_id
        seen = set()
        node = start
        steps = items = empties = 0
        cyc = dng = capped = False
        while True:
            seen.add(node)
            cnt, nx = tbl[node]
            steps += 1
            items += cnt
            if cnt == 0:
                empties += 1
            if nx == "-":
                break
            elif nx in seen:
                cyc = True
                break
            elif nx not in tbl:
                dng = True
                break
            elif steps == cap:
                capped = True
                break
            node = nx
        return {
            "task_id": tid,
            "status": "valid",
            "mode": md,
            "pages_walked": steps,
            "total_items": items,
            "empty_pages": empties,
            "has_cycle": cyc,
            "dangling_next": dng,
            "hit_cap": capped,
            "terminates_cleanly": not (cyc or dng or capped),
        }

    def fn_check_retry_mat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["errors_raw"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split("|")]
        if len(items) < 1 or len(items) > 12:
            return u.inv(tid, "bad_input")
        g_valid = {"OK", "CANCELLED", "UNKNOWN", "INVALID_ARGUMENT", "DEADLINE_EXCEEDED", "NOT_FOUND", "PERMISSION_DENIED", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "INTERNAL"}
        n_valid = {"TIMEOUT", "CONN_RESET", "DNS_FAIL", "TLS_FAIL"}
        uniq = set()
        rcodes = []
        bo_n = 0
        for it in items:
            bits = it.split("~")
            if len(bits) != 3:
                return u.inv(tid, "bad_input")
            p, c, i = [x.strip() for x in bits]
            if p not in ("http", "grpc", "net") or i not in ("0", "1") or (p, c, i) in uniq:
                return u.inv(tid, "bad_input")
            uniq.add((p, c, i))
            can_r = False
            if p == "http":
                if len(c) != 3 or not u.digits(c) or int(c) < 100 or int(c) > 599:
                    return u.inv(tid, "bad_input")
                hc = int(c)
                if hc == 429:
                    can_r = True
                    bo_n += 1
                elif hc in (408, 500, 502, 503, 504) and i == "1":
                    can_r = True
            elif p == "grpc":
                if c not in g_valid:
                    return u.inv(tid, "bad_input")
                if c == "RESOURCE_EXHAUSTED":
                    can_r = True
                    bo_n += 1
                elif c in ("UNAVAILABLE", "DEADLINE_EXCEEDED") and i == "1":
                    can_r = True
            else:
                if c not in n_valid:
                    return u.inv(tid, "bad_input")
                if c == "DNS_FAIL":
                    can_r = True
                elif c in ("TIMEOUT", "CONN_RESET") and i == "1":
                    can_r = True
            if can_r:
                rcodes.append(f"{p}:{c}")
        tot = len(items)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": tot,
            "retryable_count": len(rcodes),
            "non_retryable_count": tot - len(rcodes),
            "backoff_required": bo_n,
            "retry_codes": sorted(rcodes),
        }

    CHECK_FNS = {
        'sw-api-redis-lua-atomicity-lint': fn_check_lua_lint,
        'sw-api-rest-method-idempotency': fn_check_rest_idemp,
        'sw-api-retry-thundering-herd-sim': fn_check_herd_sim,
        'sw-api-sdk-pagination-test-gen': fn_check_pag_gen,
        'sw-api-sdk-retry-error-matrix': fn_check_retry_mat,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "fts5_san": "sw-api-sqlite-fts5-query-sanitize",
        "sse_ctr": "sw-api-sse-stream-contract",
        "usg_dedup": "sw-api-usage-metering-dedupe",
        "webauthn_pol": "sw-api-webauthn-rp-policy",
        "wh_cidr": "sw-api-webhook-delivery-ip-cidr"
    }

    def fn_check_fts5_san(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["query_raw"], 140)
        lim = u.int_in(d["max_terms"], 1, 20)
        if txt is None or lim is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")
        kw = {"and", "or", "not", "near"}
        rem_ch = 0
        cur = []
        raw_toks = []
        for ch in txt:
            if ch in ok:
                cur.append(ch.lower())
            else:
                if ch != " ":
                    rem_ch += 1
                if cur:
                    raw_toks.append("".join(cur))
                    cur = []
        if cur:
            raw_toks.append("".join(cur))
        op_cnt = 0
        dedup = []
        for tk in raw_toks:
            if tk in kw:
                op_cnt += 1
            elif tk not in dedup:
                dedup.append(tk)
        is_tr = len(dedup) > lim
        final = dedup[:lim]
        return {
            "task_id": tid,
            "status": "valid",
            "term_count": len(final),
            "stripped_chars": rem_ch,
            "operators_stripped": op_cnt,
            "truncated": is_tr,
            "safe_match": " AND ".join(final),
            "has_terms": bool(final),
        }

    def fn_check_sse_ct(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            absent = [k for k in req if d.get(k) is None]
            if absent:
                return u.need(tid, absent)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            e = u.int_in(d["evt_tot"], 1, 100000)
            i = u.int_in(d["id_ok"], 0, 100000)
            k = u.int_in(d["ka_sec"], 1, 300)
            r = u.int_in(d["rty_ms"], 100, 60000)
            if any(x is None for x in (e, i, k, r)) or i > e:
                return u.inv(tid, "bad_input")
            miss_i = e - i
            return {
                "task_id": tid,
                "status": "valid",
                "id_gaps": miss_i,
                "sse_ok": not (miss_i >= 1) and not (k > 30) and not (r > 10000),
            }

    def fn_check_usg_ded(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            r = u.int_in(d["raw_evt"], 1, 10**7)
            dp = u.int_in(d["dup_evt"], 0, 10**7)
            l = u.int_in(d["late_evt"], 0, 10**7)
            c = u.int_in(d["unit_c"], 1, 10000)
            if any(x is None for x in (r, dp, l, c)) or dp + l > r:
                return u.inv(tid, "bad_input")
            net = r - (dp + l)
            tot = net * c
            return {
                "task_id": tid,
                "status": "valid",
                "billable_evt": net,
                "bill_cents": tot,
            }

    def fn_check_webauthn_pol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["policy_spec"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"rp_id", "origins", "attestation", "resident_key", "chal_bits", "timeout_ms"}:
            return u.inv(tid, "bad_input")
        rpid = mp["rp_id"]
        hc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        if rpid != "localhost":
            ps = rpid.split(".")
            if len(rpid) > 64 or len(ps) < 2 or any(not (1 <= len(p) <= 63) or p[0] == "-" or p[-1] == "-" or not set(p).issubset(hc) for p in ps):
                return u.inv(tid, "bad_input")
        if mp["attestation"] not in ("none", "indirect", "direct", "enterprise") or mp["resident_key"] not in ("required", "preferred", "discouraged"):
            return u.inv(tid, "bad_input")
        cbs, tms = mp["chal_bits"], mp["timeout_ms"]
        if not u.digits(cbs) or (len(cbs) > 1 and cbs[0] == "0") or not u.digits(tms) or (len(tms) > 1 and tms[0] == "0"):
            return u.inv(tid, "bad_input")
        bits, ms = int(cbs), int(tms)
        if bits < 32 or bits > 512 or (bits & 7) != 0 or ms < 5000 or ms > 600000:
            return u.inv(tid, "bad_input")
        olist = [x.strip() for x in mp["origins"].split(",")]
        if len(olist) < 1 or len(olist) > 6:
            return u.inv(tid, "bad_input")
        bad = 0
        for org in olist:
            pos = org.find("://")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            sc, bd = org[:pos], org[pos + 3:]
            if sc not in ("http", "https") or not bd or "/" in bd:
                return u.inv(tid, "bad_input")
            col = bd.find(":")
            if col >= 0:
                host, pts = bd[:col], bd[col + 1:]
                if not u.digits(pts) or (len(pts) > 1 and pts[0] == "0") or not (1 <= int(pts) <= 65535):
                    return u.inv(tid, "bad_input")
            else:
                host = bd
            if not host or not set(host).issubset(hc | {"."}):
                return u.inv(tid, "bad_input")
            ok_s = (sc == "https") or (sc == "http" and host == "localhost")
            ok_d = (host == rpid) or host.endswith("." + rpid)
            if not (ok_s and ok_d):
                bad += 1
        pk = mp["resident_key"] == "required"
        en = bits >= 128
        to = 30000 <= ms <= 300000
        return {
            "task_id": tid,
            "status": "valid",
            "rp_id": rpid,
            "origin_count": len(olist),
            "bad_origins": bad,
            "chal_bits": bits,
            "passkey_ready": pk,
            "entropy_ok": en,
            "timeout_ok": to,
            "policy_ok": (bad == 0) and en and to and pk,
        }

    def fn_check_wh_cidr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["cidrs_raw"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        parts = [x.strip() for x in txt.split(",")]
        if len(parts) < 1 or len(parts) > 12:
            return u.inv(tid, "bad_input")
        unal = 0
        ranges = []
        for item in parts:
            sl = item.find("/")
            if sl >= 0:
                ips, ps = item[:sl], item[sl + 1:]
                if not u.digits(ps) or (len(ps) > 1 and ps[0] == "0"):
                    return u.inv(tid, "bad_input")
                pl = int(ps)
                if pl > 32:
                    return u.inv(tid, "bad_input")
            else:
                ips, pl = item, 32
            oc = ips.split(".")
            if len(oc) != 4:
                return u.inv(tid, "bad_input")
            ip_i = 0
            for o in oc:
                if not u.digits(o) or (len(o) > 1 and o[0] == "0"):
                    return u.inv(tid, "bad_input")
                v = int(o)
                if v > 255:
                    return u.inv(tid, "bad_input")
                ip_i = ip_i * 256 + v
            size = 1 << (32 - pl)
            base = (ip_i // size) * size
            if base != ip_i:
                unal += 1
            ranges.append((base, base + size - 1))
        ranges.sort()
        m_rng = []
        for s, e in ranges:
            if m_rng and s <= m_rng[-1][1] + 1:
                m_rng[-1] = (m_rng[-1][0], max(m_rng[-1][1], e))
            else:
                m_rng.append((s, e))
        out = []
        ips_sum = 0
        for s, e in m_rng:
            ips_sum += (e - s + 1)
            pos = s
            while pos <= e:
                span = e - pos + 1
                k = 0
                while k < 32 and (1 << (k + 1)) <= span and (pos % (1 << (k + 1))) == 0:
                    k += 1
                a, b, c, dd = (pos >> 24) & 255, (pos >> 16) & 255, (pos >> 8) & 255, pos & 255
                out.append(f"{a}.{b}.{c}.{dd}/{32 - k}")
                pos += 1 << k
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": len(parts),
            "unaligned_inputs": unal,
            "output_count": len(out),
            "total_ips": ips_sum,
            "reduced_by": len(parts) - len(out),
            "cidrs": out,
        }

    CHECK_FNS = {
        'sw-api-sqlite-fts5-query-sanitize': fn_check_fts5_san,
        'sw-api-sse-stream-contract': fn_check_sse_ct,
        'sw-api-usage-metering-dedupe': fn_check_usg_ded,
        'sw-api-webauthn-rp-policy': fn_check_webauthn_pol,
        'sw-api-webhook-delivery-ip-cidr': fn_check_wh_cidr,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "wh_rot": "sw-api-webhook-secret-rotation",
        "apikey_crc": "sw-auth-api-key-checksum-spec",
        "mtls_acl": "sw-auth-mtls-san-acl-map",
        "oauth21_aud": "sw-auth-oauth21-pkce-audit",
        "oidc_jwks": "sw-auth-oidc-jwks-lint"
    }

    def fn_check_wh_rot(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            req = REQ_FIELDS[tid]
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            if set(d) - set(req):
                return u.inv(tid, "bad_input")
            k = u.int_in(d["act_keys"], 1, 10)
            h = u.int_in(d["ovlp_hr"], 0, 720)
            a = u.int_in(d["old_age"], 0, 3650)
            m = u.int_in(d["max_age"], 1, 3650)
            if any(x is None for x in (k, h, a, m)):
                return u.inv(tid, "bad_input")
            over = a - m if a > m else 0
            return {
                "task_id": tid,
                "status": "valid",
                "over_age_days": over,
                "rot_safe": not (k > 2) and not (h < 24) and not (over >= 1),
            }

    def fn_check_apikey_crc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["keys_raw"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in txt.split(";")]
        if len(parts) != 3 or parts[0][:7] != "prefix=" or parts[1][:8] != "pay_len=":
            return u.inv(tid, "bad_input")
        pref = parts[0][7:].strip()
        ps = parts[1][8:].strip()
        ok_p = set("abcdefghijklmnopqrstuvwxyz0123456789_")
        if not (2 <= len(pref) <= 12) or pref[-1] != "_" or not set(pref).issubset(ok_p):
            return u.inv(tid, "bad_input")
        if not u.digits(ps) or (len(ps) > 1 and ps[0] == "0"):
            return u.inv(tid, "bad_input")
        pl = int(ps)
        if pl < 4 or pl > 32:
            return u.inv(tid, "bad_input")
        ks = [x.strip() for x in parts[2].split("|")]
        if len(ks) < 1 or len(ks) > 8 or any(not x or " " in x for x in ks):
            return u.inv(tid, "bad_input")
        an = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
        hl = set("0123456789abcdef")
        ok_n = b_p = b_l = b_c = 0
        for k in ks:
            if k[: len(pref)] != pref:
                b_p += 1
                continue
            tail = k[len(pref) :]
            us = tail.rfind("_")
            if us < 0:
                b_l += 1
                continue
            body, cs = tail[:us], tail[us + 1 :]
            if len(body) != pl or not set(body).issubset(an):
                b_l += 1
                continue
            reg = 0xFFFFFFFF
            for ch in pref + body:
                reg ^= ord(ch)
                for _ in range(8):
                    if reg & 1:
                        reg = (reg >> 1) ^ 0xEDB88320
                    else:
                        reg >>= 1
            want = f"{(reg ^ 0xFFFFFFFF) & 0xFFFFFFFF:08x}"
            if len(cs) != 8 or not set(cs).issubset(hl) or cs != want:
                b_c += 1
                continue
            ok_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "prefix": pref,
            "key_count": len(ks),
            "valid_keys": ok_n,
            "bad_prefix": b_p,
            "bad_length": b_l,
            "bad_checksum": b_c,
            "all_valid": ok_n == len(ks),
        }

    def fn_check_mtls_acl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        a_txt = u.str_id(d["acl_raw"], 210)
        tdom = u.str_id(d["trust_domain"], 48)
        if a_txt is None or tdom is None:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) > 126 for ch in a_txt) or any(ord(ch) < 32 or ord(ch) > 126 for ch in tdom):
            return u.inv(tid, "bad_input")
        dc = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        dl = tdom.split(".")
        if len(tdom) < 3 or len(dl) < 2 or any(not (1 <= len(x) <= 63) or x[0] == "-" or x[-1] == "-" or not set(x).issubset(dc) for x in dl):
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in a_txt.split("|")]
        if len(items) < 1 or len(items) > 8:
            return u.inv(tid, "bad_input")
        ok_m = {"GET", "POST", "PUT", "DELETE", "PATCH", "ALL"}
        ok_p = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789/_-.*")
        f_n = w_n = 0
        wl_s = set()
        for it in items:
            bits = it.split("~")
            if len(bits) != 3:
                return u.inv(tid, "bad_input")
            su, mv, pt = [x.strip() for x in bits]
            if su[:9] != "spiffe://" or len(su) > 80 or " " in su:
                return u.inv(tid, "bad_input")
            rest = su[9:]
            sl = rest.find("/")
            if sl <= 0 or sl == len(rest) - 1:
                return u.inv(tid, "bad_input")
            dm, wp = rest[:sl], rest[sl + 1 :]
            if ".." in wp or "//" in wp or not set(dm).issubset(dc | {"."}):
                return u.inv(tid, "bad_input")
            if mv not in ok_m or not (1 <= len(pt) <= 40) or pt[0] != "/" or not set(pt).issubset(ok_p):
                return u.inv(tid, "bad_input")
            if dm != tdom:
                f_n += 1
            else:
                wl_s.add(wp)
            if mv == "ALL" or "*" in pt:
                w_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(items),
            "foreign_trust_count": f_n,
            "wildcard_rules": w_n,
            "workloads": sorted(wl_s),
            "zero_trust_ok": (f_n == 0) and (w_n == 0),
        }

    def fn_check_oauth21(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["client_spec"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"client_type", "grants", "pkce", "redirects"}:
            return u.inv(tid, "bad_input")
        ct, pk = mp["client_type"], mp["pkce"]
        if ct not in ("public", "confidential") or pk not in ("S256", "plain", "none"):
            return u.inv(tid, "bad_input")
        valid_g = {"authorization_code", "refresh_token", "client_credentials", "implicit", "password"}
        g_list = [x.strip() for x in mp["grants"].split(",")]
        if len(g_list) < 1 or len(g_list) > 5 or len(set(g_list)) != len(g_list) or not set(g_list).issubset(valid_g):
            return u.inv(tid, "bad_input")
        r_list = [x.strip() for x in mp["redirects"].split(",")]
        if len(r_list) < 1 or len(r_list) > 5:
            return u.inv(tid, "bad_input")
        bad_u = 0
        for ru in r_list:
            pos = ru.find("://")
            if pos <= 0 or " " in ru:
                return u.inv(tid, "bad_input")
            sc, bd = ru[:pos], ru[pos + 3:]
            if sc not in ("http", "https") or not bd:
                return u.inv(tid, "bad_input")
            sl = bd.find("/")
            net = bd[:sl] if sl >= 0 else bd
            hp = net.find("#")
            if hp >= 0:
                net = net[:hp]
            cp = net.find(":")
            host = net[:cp] if cp >= 0 else net
            if not host:
                return u.inv(tid, "bad_input")
            if ("#" in ru) or ("*" in ru) or (sc == "http" and host not in ("localhost", "127.0.0.1")):
                bad_u += 1
        bad_g = sorted(g for g in g_list if g in ("implicit", "password"))
        ok_pk = True if "authorization_code" not in g_list else (pk == "S256")
        pcc = (ct == "public") and ("client_credentials" in g_list)
        return {
            "task_id": tid,
            "status": "valid",
            "client_type": ct,
            "grant_count": len(g_list),
            "forbidden_grants": bad_g,
            "pkce_ok": ok_pk,
            "bad_redirects": bad_u,
            "public_cc_violation": pcc,
            "oauth21_ok": len(bad_g) == 0 and ok_pk and bad_u == 0 and not pcc,
        }

    def fn_check_oidc_jwks(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["jwks_raw"], 210)
        if txt is None or any(ord(ch) < 32 or ord(ch) > 126 for ch in txt):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in txt.split(";")]
        if len(parts) < 2 or len(parts) > 9 or parts[0][:7] != "issuer=":
            return u.inv(tid, "bad_input")
        issuer = parts[0][7:].strip()
        if not (issuer[:8] == "https://" or issuer[:7] == "http://") or issuer.endswith("/") or not (10 <= len(issuer) <= 60) or " " in issuer:
            return u.inv(tid, "bad_input")
        ok_k = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        v_kty = {"RSA", "EC", "OKP", "oct"}
        v_use = {"sig", "enc", "none"}
        v_alg = {"RS256", "RS384", "RS512", "ES256", "ES384", "EdDSA", "HS256", "none"}
        k_ids = []
        s_cnt = w_cnt = 0
        for row in parts[1:]:
            cols = row.split("|")
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            kd, kt, us, al, b_s = [c.strip() for c in cols]
            if not (1 <= len(kd) <= 24) or not set(kd).issubset(ok_k):
                return u.inv(tid, "bad_input")
            if kt not in v_kty or us not in v_use or al not in v_alg:
                return u.inv(tid, "bad_input")
            if not u.digits(b_s) or (len(b_s) > 1 and b_s[0] == "0"):
                return u.inv(tid, "bad_input")
            nb = int(b_s)
            if nb < 128 or nb > 8192:
                return u.inv(tid, "bad_input")
            k_ids.append(kd)
            if us == "sig":
                s_cnt += 1
            is_w = (kt == "oct") or (al in ("HS256", "none")) or (kt == "RSA" and nb < 2048) or (kt == "EC" and nb < 256) or (us == "none")
            if is_w:
                w_cnt += 1
        dup_n = len(k_ids) - len(set(k_ids))
        tls = issuer[:8] == "https://"
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(k_ids),
            "sig_keys": s_cnt,
            "dup_kids": dup_n,
            "weak_keys": w_cnt,
            "https_issuer": tls,
            "jwks_ok": tls and dup_n == 0 and w_cnt == 0 and s_cnt >= 1,
        }

    CHECK_FNS = {
        'sw-api-webhook-secret-rotation': fn_check_wh_rot,
        'sw-auth-api-key-checksum-spec': fn_check_apikey_crc,
        'sw-auth-mtls-san-acl-map': fn_check_mtls_acl,
        'sw-auth-oauth21-pkce-audit': fn_check_oauth21,
        'sw-auth-oidc-jwks-lint': fn_check_oidc_jwks,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "OpenAPI servers[] URLs & securitySchemes to mixed-scheme & dev-host lint": "sw-api-openapi-server-env-lint",
  "Client GraphQL .graphql operation files to SHA-256 APQ allowlist JSON": "sw-api-persisted-graphql-hashes",
  "Backend exception classes to RFC 9457 problem+json type registry": "sw-api-problem-json-catalog",
  "Proto3 messages with string dates/durations to Well-Known Types patch": "sw-api-protobuf-wellknown-lint",
  "Multi-key Redis MGET/MSET/Lua key templates to 16384 hash-slot audit": "sw-api-redis-cluster-hashslot",
  "Redis EVAL/EVALSHA Lua scripts to dynamic-key & non-determinism audit": "sw-api-redis-lua-atomicity-lint",
  "API route table + handlers to HTTP verb safety & semantics lint": "sw-api-rest-method-idempotency",
  "Client retry count, concurrency & jitter spec to peak surge factor": "sw-api-retry-thundering-herd-sim",
  "Cursor/Link-header API spec to SDK paginator termination unit tests": "sw-api-sdk-pagination-test-gen",
  "HTTP/gRPC status & transport errors to SDK retryability policy table": "sw-api-sdk-retry-error-matrix",
  "Raw user search strings to safe SQLite FTS5 MATCH expression builder": "sw-api-sqlite-fts5-query-sanitize",
  "Streaming event spec to SSE text/event-stream framing & resume check": "sw-api-sse-stream-contract",
  "Raw API usage events JSONL to deduplicated tenant billing rollup": "sw-api-usage-metering-dedupe",
  "WebAuthn/Passkey server config JSON to RP-ID, origin & challenge QA": "sw-api-webauthn-rp-policy",
  "Published webhook egress IP list JSON to minimal aggregated CIDR blocks": "sw-api-webhook-delivery-ip-cidr",
  "Dual-secret webhook verifier code + rotation policy to overlap audit": "sw-api-webhook-secret-rotation",
  "API key prefix, payload length & CRC32 rule to parser & test vectors": "sw-auth-api-key-checksum-spec",
  "SPIFFE/mTLS client SAN URIs + service routes to zero-trust ACL JSON": "sw-auth-mtls-san-acl-map",
  "OAuth 2.1 client config JSON to PKCE S256 & redirect_uri security audit": "sw-auth-oauth21-pkce-audit",
  "OIDC discovery + JWKS public JSON to kid, alg & key-use lint JSON": "sw-auth-oidc-jwks-lint"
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
