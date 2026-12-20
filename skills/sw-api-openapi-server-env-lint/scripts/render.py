#!/usr/bin/env python3
"""Deterministic renderer for sw-api-openapi-server-env-lint."""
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

    def fn_render_oas_env(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            svs, scs = d["servers_spec"], d["schemes_spec"]
            for raw in (svs, scs):
                if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                    return u.inv(tid, "bad_input")
                if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                    return u.inv(tid, "bad_input")
            srecs = [p.strip() for p in svs.strip().split("|")]
            if not srecs or len(srecs) > 100 or any(not p for p in srecs):
                return u.inv(tid, "bad_input")
            envs = set()
            http_e = []
            dev_e = []
            for rec in srecs:
                kv = {}
                for part in rec.split(";"):
                    part = part.strip()
                    if "=" not in part:
                        return u.inv(tid, "bad_input")
                    k, v = part.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if not k or not v or k in kv:
                        return u.inv(tid, "bad_input")
                    kv[k] = v
                if set(kv.keys()) != {"env", "url"}:
                    return u.inv(tid, "bad_input")
                ev, url = kv["env"], kv["url"]
                if len(ev) > 24 or " " in ev or ev in envs or " " in url or not (url.startswith("https://") or url.startswith("http://")):
                    return u.inv(tid, "bad_input")
                rest = url.split("://", 1)[1]
                host = rest.split("/", 1)[0].split(":", 1)[0].lower()
                if not host:
                    return u.inv(tid, "bad_input")
                envs.add(ev)
                if url.startswith("http://"):
                    http_e.append(ev)
                if host in ("localhost", "127.0.0.1", "0.0.0.0") or host.endswith(".local"):
                    dev_e.append(ev)
            schemes = set()
            if scs.strip() != "none":
                crecs = [p.strip() for p in scs.strip().split("|")]
                if len(crecs) > 50 or any(not p for p in crecs):
                    return u.inv(tid, "bad_input")
                for rec in crecs:
                    kv = {}
                    for part in rec.split(";"):
                        part = part.strip()
                        if "=" not in part:
                            return u.inv(tid, "bad_input")
                        k, v = part.split("=", 1)
                        k, v = k.strip(), v.strip()
                        if not k or not v or k in kv:
                            return u.inv(tid, "bad_input")
                        kv[k] = v
                    if set(kv.keys()) != {"name", "type"}:
                        return u.inv(tid, "bad_input")
                    nm, tp = kv["name"], kv["type"]
                    if len(nm) > 32 or " " in nm or nm in schemes or tp not in ("http", "apiKey", "oauth2", "openIdConnect"):
                        return u.inv(tid, "bad_input")
                    schemes.add(nm)
            return {
                "task_id": tid,
                "status": "valid",
                "server_count": len(envs),
                "scheme_count": len(schemes),
                "http_envs": sorted(http_e),
                "dev_host_envs": sorted(dev_e),
                "env_clean": (not http_e) and (not dev_e) and (len(schemes) > 0),
            }

    def fn_render_gql_apq(tid, d, u):
            import hashlib
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            raw = d["ops_spec"]
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
            recs = [p.strip() for p in raw.strip().split("|")]
            if not recs or len(recs) > 100 or any(not p for p in recs):
                return u.inv(tid, "bad_input")
            seen = set()
            muts = 0
            rows = []
            for rec in recs:
                kv = {}
                for part in rec.split(";"):
                    part = part.strip()
                    if "=" not in part:
                        return u.inv(tid, "bad_input")
                    k, v = part.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if not k or not v or k in kv:
                        return u.inv(tid, "bad_input")
                    kv[k] = v
                if set(kv.keys()) != {"op", "body"}:
                    return u.inv(tid, "bad_input")
                op = kv["op"]
                norm = " ".join(kv["body"].split())
                if len(op) > 32 or " " in op or op in seen:
                    return u.inv(tid, "bad_input")
                if not (norm.startswith("query ") or norm.startswith("mutation ") or norm.startswith("subscription ")):
                    return u.inv(tid, "bad_input")
                bal = 0
                has_b = False
                for c in norm:
                    if c == "{":
                        bal += 1
                        has_b = True
                    elif c == "}":
                        bal -= 1
                        if bal < 0:
                            return u.inv(tid, "bad_input")
                if (not has_b) or bal != 0:
                    return u.inv(tid, "bad_input")
                seen.add(op)
                if norm.startswith("mutation "):
                    muts += 1
                dig = hashlib.sha256(norm.encode("ascii")).hexdigest()
                rows.append(f"{op}={dig}")
            rows.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "op_count": len(seen),
                "mutation_count": muts,
                "allowlist": rows,
                "all_queries": muts == 0,
            }

    def fn_render_prob_cat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["catalog_raw"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in raw.split(";")]
        if len(segs) < 2 or len(segs) > 9 or not segs[0].startswith("base="):
            return u.inv(tid, "bad_input")
        base = segs[0][5:].strip()
        if not base.startswith("https://") or base.endswith("/") or len(base) < 12 or len(base) > 60 or any(c == " " for c in base):
            return u.inv(tid, "bad_input")
        cls_ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")
        slg_ok = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        seen_cls = set()
        seen_slg = set()
        dup_slg = 0
        bad_st = 0
        c4xx = 0
        c5xx = 0
        uris = []
        for seg in segs[1:]:
            pts = seg.split("|")
            if len(pts) != 4:
                return u.inv(tid, "bad_input")
            cls, slg, st_s, ttl = [p.strip() for p in pts]
            if not (2 <= len(cls) <= 28) or any(c not in cls_ok for c in cls) or cls in seen_cls:
                return u.inv(tid, "bad_input")
            if not (2 <= len(slg) <= 24) or slg[0] == "-" or slg[-1] == "-" or any(c not in slg_ok for c in slg):
                return u.inv(tid, "bad_input")
            if not u.digits(st_s) or len(st_s) != 3 or not (1 <= len(ttl) <= 40):
                return u.inv(tid, "bad_input")
            st = int(st_s)
            if not (100 <= st <= 599):
                return u.inv(tid, "bad_input")
            seen_cls.add(cls)
            if slg in seen_slg:
                dup_slg += 1
            seen_slg.add(slg)
            if st < 400:
                bad_st += 1
            elif st < 500:
                c4xx += 1
            else:
                c5xx += 1
            uris.append(base + "/" + slg)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(uris),
            "dup_slugs": dup_slg,
            "bad_status": bad_st,
            "client_err_count": c4xx,
            "server_err_count": c5xx,
            "type_uris": uris,
            "catalog_ok": dup_slg == 0 and bad_st == 0,
        }

    def fn_render_pb_wkt(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            raw = d["proto_spec"]
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
            recs = [p.strip() for p in raw.strip().split("|")]
            if not recs or len(recs) > 200 or any(not p for p in recs):
                return u.inv(tid, "bad_input")
            valid_types = ("string", "int32", "int64", "bool", "bytes", "Timestamp", "Duration")
            seen_nm = set()
            seen_num = set()
            wkt_n = 0
            patches = []
            for rec in recs:
                kv = {}
                for part in rec.split(";"):
                    part = part.strip()
                    if "=" not in part:
                        return u.inv(tid, "bad_input")
                    k, v = part.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if not k or not v or k in kv:
                        return u.inv(tid, "bad_input")
                    kv[k] = v
                if set(kv.keys()) != {"msg", "type", "name", "num"}:
                    return u.inv(tid, "bad_input")
                mg, tp, nm = kv["msg"], kv["type"], kv["name"]
                num = u.csv_int(kv["num"], 1, 536870911)
                if num is None or tp not in valid_types or len(mg) > 32 or len(nm) > 32 or " " in mg or " " in nm:
                    return u.inv(tid, "bad_input")
                if (mg, nm) in seen_nm or (mg, num) in seen_num:
                    return u.inv(tid, "bad_input")
                seen_nm.add((mg, nm))
                seen_num.add((mg, num))
                if tp in ("Timestamp", "Duration"):
                    wkt_n += 1
                elif tp == "string":
                    low = nm.lower()
                    if low == "timestamp" or low.endswith("_at") or low.endswith("_date") or low.endswith("_time") or low.endswith("_ts"):
                        patches.append(f"{mg}.{nm}->google.protobuf.Timestamp")
                    elif low == "duration" or low.endswith("_dur") or low.endswith("_duration") or low.endswith("_ttl") or low.endswith("_timeout"):
                        patches.append(f"{mg}.{nm}->google.protobuf.Duration")
            patches.sort()
            return {
                "task_id": tid,
                "status": "valid",
                "field_count": len(seen_nm),
                "wkt_count": wkt_n,
                "patches": patches,
                "wkt_clean": len(patches) == 0,
            }

    def fn_render_redis_slot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["keys_raw"], 210)
        if raw is None or any(ord(c) <= 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        ks = raw.split("|")
        if not (1 <= len(ks) <= 12) or any(not (1 <= len(k) <= 48) for k in ks):
            return u.inv(tid, "bad_input")
        def _crc16(bs):
            crc = 0
            for b in bs:
                crc ^= b << 8
                for _ in range(8):
                    crc = ((crc << 1) ^ 0x1021) & 0xFFFF if (crc & 0x8000) else ((crc << 1) & 0xFFFF)
            return crc
        slots = []
        tagged = 0
        for k in ks:
            s = k.find("{")
            target = k
            if s >= 0:
                e = k.find("}", s + 1)
                if e > s + 1:
                    target = k[s + 1 : e]
                    tagged += 1
            slots.append(_crc16(target.encode("ascii")) & 0x3FFF)
        uniq = len(set(slots))
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(ks),
            "slots": slots,
            "unique_slots": uniq,
            "tagged_count": tagged,
            "cross_slot": uniq > 1,
            "same_slot": uniq == 1,
        }

    RENDER_FNS = {
        'sw-api-openapi-server-env-lint': fn_render_oas_env,
        'sw-api-persisted-graphql-hashes': fn_render_gql_apq,
        'sw-api-problem-json-catalog': fn_render_prob_cat,
        'sw-api-protobuf-wellknown-lint': fn_render_pb_wkt,
        'sw-api-redis-cluster-hashslot': fn_render_redis_slot,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "lua_lint": "sw-api-redis-lua-atomicity-lint",
        "rest_idemp": "sw-api-rest-method-idempotency",
        "herd_sim": "sw-api-retry-thundering-herd-sim",
        "pag_gen": "sw-api-sdk-pagination-test-gen",
        "retry_mat": "sw-api-sdk-retry-error-matrix"
    }

    def fn_render_lua_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["lua_raw"], 210)
        mx = u.int_in(d["max_ms"], 1, 5000)
        if raw is None or mx is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in raw.split(";")]
        if len(segs) < 2 or len(segs) > 11 or not segs[0].startswith("est_ms="):
            return u.inv(tid, "bad_input")
        es = segs[0][7:].strip()
        if not u.digits(es) or (len(es) > 1 and es[0] == "0"):
            return u.inv(tid, "bad_input")
        est = int(es)
        if not (1 <= est <= 10000):
            return u.inv(tid, "bad_input")
        stmts = segs[1:]
        if any(not s for s in stmts):
            return u.inv(tid, "bad_input")
        ndet_toks = ("math.random", "os.time", "TIME", "RANDOMKEY", "SRANDMEMBER")
        wr_toks = ("'SET'", "'DEL'", "'INCR'", "'HSET'", "'LPUSH'", "'RPUSH'", "'ZADD'", "'EXPIRE'")
        uses_k = any("KEYS[" in s for s in stmts)
        ndet = sum(1 for s in stmts if any(t in s for t in ndet_toks))
        dyn_k = sum(1 for s in stmts if ("redis.call(" in s or "redis.pcall(" in s) and "KEYS[" not in s)
        wr_c = sum(1 for s in stmts if any(w in s for w in wr_toks))
        bud_ok = est <= mx
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(stmts),
            "est_ms": est,
            "uses_keys": uses_k,
            "nondet_hits": ndet,
            "dynamic_key_hits": dyn_k,
            "write_cmds": wr_c,
            "budget_ok": bud_ok,
            "atomic_ok": uses_k and ndet == 0 and dyn_k == 0 and bud_ok,
        }

    def fn_render_rest_idemp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["routes_raw"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split("|")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        verbs = {"GET", "HEAD", "OPTIONS", "PUT", "DELETE", "POST", "PATCH"}
        safe_v = {"GET", "HEAD", "OPTIONS"}
        idemp_v = {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}
        p_ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789/_:{}-")
        safe_n = uns_n = non_id = body_s = 0
        for r in rows:
            pts = r.split("~")
            if len(pts) != 5:
                return u.inv(tid, "bad_input")
            m, pth, mut, idm, bdy = [p.strip() for p in pts]
            if m not in verbs or not (1 <= len(pth) <= 40) or not pth.startswith("/") or any(c not in p_ok for c in pth):
                return u.inv(tid, "bad_input")
            if mut not in ("0", "1") or idm not in ("0", "1") or bdy not in ("0", "1"):
                return u.inv(tid, "bad_input")
            if m in safe_v:
                safe_n += 1
                if mut == "1":
                    uns_n += 1
                if bdy == "1":
                    body_s += 1
            if m in idemp_v and idm == "0":
                non_id += 1
        return {
            "task_id": tid,
            "status": "valid",
            "route_count": len(rows),
            "safe_routes": safe_n,
            "unsafe_safe_verbs": uns_n,
            "non_idemp_violations": non_id,
            "body_on_safe": body_s,
            "verbs_ok": uns_n == 0 and non_id == 0 and body_s == 0,
        }

    def fn_render_herd_sim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["sim_spec"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"clients", "retries", "base_ms", "jitter", "cap_x100"}:
            return u.inv(tid, "bad_input")
        spreads = {"none": 10000, "equal": 5000, "full": 2500, "decorr": 2000}
        jit = kv["jitter"]
        if jit not in spreads:
            return u.inv(tid, "bad_input")
        vals = {}
        for fk, lo, hi in (("clients", 1, 100000), ("retries", 0, 10), ("base_ms", 10, 60000), ("cap_x100", 100, 2000)):
            sv = kv[fk]
            if not u.digits(sv) or (len(sv) > 1 and sv[0] == "0"):
                return u.inv(tid, "bad_input")
            iv = int(sv)
            if not (lo <= iv <= hi):
                return u.inv(tid, "bad_input")
            vals[fk] = iv
        cl, rt, bms, cap = vals["clients"], vals["retries"], vals["base_ms"], vals["cap_x100"]
        tot = cl * (1 + rt)
        peak = cl + u.div_he(cl * rt * spreads[jit], 10000)
        surge = u.div_he(peak * 100, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "total_requests": tot,
            "peak_requests": peak,
            "surge_x100": surge,
            "max_backoff_ms": bms * (1 << rt),
            "jitter": jit,
            "herd_safe": jit != "none" and surge <= cap,
        }

    def fn_render_pag_gen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["pages_raw"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in raw.split(";")]
        if len(segs) < 3 or len(segs) > 14 or not segs[0].startswith("mode=") or not segs[1].startswith("max_pages="):
            return u.inv(tid, "bad_input")
        mode = segs[0][5:].strip()
        mp_s = segs[1][10:].strip()
        if mode not in ("cursor", "link") or not u.digits(mp_s) or (len(mp_s) > 1 and mp_s[0] == "0"):
            return u.inv(tid, "bad_input")
        max_p = int(mp_s)
        if not (1 <= max_p <= 100):
            return u.inv(tid, "bad_input")
        tok_ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        pages = {}
        first_p = None
        for seg in segs[2:]:
            pts = seg.split("|")
            if len(pts) != 3:
                return u.inv(tid, "bad_input")
            pid, ic_s, nxt = [p.strip() for p in pts]
            if not (1 <= len(pid) <= 16) or any(c not in tok_ok for c in pid) or pid in pages:
                return u.inv(tid, "bad_input")
            if not u.digits(ic_s) or (len(ic_s) > 1 and ic_s[0] == "0"):
                return u.inv(tid, "bad_input")
            ic = int(ic_s)
            if not (0 <= ic <= 1000):
                return u.inv(tid, "bad_input")
            if nxt != "-" and (not (1 <= len(nxt) <= 16) or any(c not in tok_ok for c in nxt)):
                return u.inv(tid, "bad_input")
            pages[pid] = (ic, nxt)
            if first_p is None:
                first_p = pid
        vis = set()
        cur = first_p
        walked = tot_it = empty_p = 0
        has_cyc = dang = hit_cap = False
        while cur is not None:
            vis.add(cur)
            ic, nxt = pages[cur]
            walked += 1
            tot_it += ic
            if ic == 0:
                empty_p += 1
            if nxt == "-":
                break
            if nxt in vis:
                has_cyc = True
                break
            if nxt not in pages:
                dang = True
                break
            if walked >= max_p:
                hit_cap = True
                break
            cur = nxt
        return {
            "task_id": tid,
            "status": "valid",
            "mode": mode,
            "pages_walked": walked,
            "total_items": tot_it,
            "empty_pages": empty_p,
            "has_cycle": has_cyc,
            "dangling_next": dang,
            "hit_cap": hit_cap,
            "terminates_cleanly": (not has_cyc) and (not dang) and (not hit_cap),
        }

    def fn_render_retry_mat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["errors_raw"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split("|")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        grpc_all = {"OK", "CANCELLED", "UNKNOWN", "INVALID_ARGUMENT", "DEADLINE_EXCEEDED", "NOT_FOUND", "PERMISSION_DENIED", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "INTERNAL"}
        net_all = {"TIMEOUT", "CONN_RESET", "DNS_FAIL", "TLS_FAIL"}
        seen = set()
        retries = []
        backoff = 0
        for r in rows:
            pts = r.split("~")
            if len(pts) != 3:
                return u.inv(tid, "bad_input")
            pr, cd, idm = [p.strip() for p in pts]
            if pr not in ("http", "grpc", "net") or idm not in ("0", "1"):
                return u.inv(tid, "bad_input")
            if (pr, cd, idm) in seen:
                return u.inv(tid, "bad_input")
            seen.add((pr, cd, idm))
            ok_r = False
            if pr == "http":
                if len(cd) != 3 or not u.digits(cd) or not (100 <= int(cd) <= 599):
                    return u.inv(tid, "bad_input")
                cv = int(cd)
                if cv == 429:
                    ok_r = True
                    backoff += 1
                elif cv in (408, 500, 502, 503, 504) and idm == "1":
                    ok_r = True
            elif pr == "grpc":
                if cd not in grpc_all:
                    return u.inv(tid, "bad_input")
                if cd == "RESOURCE_EXHAUSTED":
                    ok_r = True
                    backoff += 1
                elif cd in ("UNAVAILABLE", "DEADLINE_EXCEEDED") and idm == "1":
                    ok_r = True
            else:
                if cd not in net_all:
                    return u.inv(tid, "bad_input")
                if cd == "DNS_FAIL" or (cd in ("TIMEOUT", "CONN_RESET") and idm == "1"):
                    ok_r = True
            if ok_r:
                retries.append(pr + ":" + cd)
        n = len(rows)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": n,
            "retryable_count": len(retries),
            "non_retryable_count": n - len(retries),
            "backoff_required": backoff,
            "retry_codes": sorted(retries),
        }

    RENDER_FNS = {
        'sw-api-redis-lua-atomicity-lint': fn_render_lua_lint,
        'sw-api-rest-method-idempotency': fn_render_rest_idemp,
        'sw-api-retry-thundering-herd-sim': fn_render_herd_sim,
        'sw-api-sdk-pagination-test-gen': fn_render_pag_gen,
        'sw-api-sdk-retry-error-matrix': fn_render_retry_mat,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "fts5_san": "sw-api-sqlite-fts5-query-sanitize",
        "sse_ctr": "sw-api-sse-stream-contract",
        "usg_dedup": "sw-api-usage-metering-dedupe",
        "webauthn_pol": "sw-api-webauthn-rp-policy",
        "wh_cidr": "sw-api-webhook-delivery-ip-cidr"
    }

    def fn_render_fts5_san(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["query_raw"], 140)
        mt = u.int_in(d["max_terms"], 1, 20)
        if raw is None or mt is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        tok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")
        ops = {"and", "or", "not", "near"}
        stripped = 0
        buf = []
        for c in raw:
            if c in tok_ch:
                buf.append(c.lower())
            elif c == " ":
                buf.append(" ")
            else:
                stripped += 1
                buf.append(" ")
        words = "".join(buf).split()
        ops_n = 0
        uniq = []
        seen = set()
        for w in words:
            if w in ops:
                ops_n += 1
                continue
            if w not in seen:
                seen.add(w)
                uniq.append(w)
        trunc = len(uniq) > mt
        kept = uniq[:mt]
        return {
            "task_id": tid,
            "status": "valid",
            "term_count": len(kept),
            "stripped_chars": stripped,
            "operators_stripped": ops_n,
            "truncated": trunc,
            "safe_match": " AND ".join(kept),
            "has_terms": len(kept) > 0,
        }

    def fn_render_sse_ct(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            et = u.int_in(d["evt_tot"], 1, 100000)
            io = u.int_in(d["id_ok"], 0, 100000)
            ka = u.int_in(d["ka_sec"], 1, 300)
            rm = u.int_in(d["rty_ms"], 100, 60000)
            if None in (et, io, ka, rm) or io > et:
                return u.inv(tid, "bad_input")
            gp = et - io
            return {
                "task_id": tid,
                "status": "valid",
                "id_gaps": gp,
                "sse_ok": gp == 0 and ka <= 30 and rm <= 10000,
            }

    def fn_render_usg_ded(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            re_ = u.int_in(d["raw_evt"], 1, 10**7)
            de = u.int_in(d["dup_evt"], 0, 10**7)
            le = u.int_in(d["late_evt"], 0, 10**7)
            uc = u.int_in(d["unit_c"], 1, 10000)
            if None in (re_, de, le, uc) or de + le > re_:
                return u.inv(tid, "bad_input")
            bill = re_ - de - le
            amt = bill * uc
            return {
                "task_id": tid,
                "status": "valid",
                "billable_evt": bill,
                "bill_cents": amt,
            }

    def fn_render_webauthn_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["policy_spec"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"rp_id", "origins", "attestation", "resident_key", "chal_bits", "timeout_ms"}:
            return u.inv(tid, "bad_input")
        rp = kv["rp_id"]
        h_ok = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        if rp != "localhost":
            ls = rp.split(".")
            if len(rp) > 64 or len(ls) < 2 or any(not (1 <= len(l) <= 63) or l[0] == "-" or l[-1] == "-" or any(c not in h_ok for c in l) for l in ls):
                return u.inv(tid, "bad_input")
        if kv["attestation"] not in ("none", "indirect", "direct", "enterprise") or kv["resident_key"] not in ("required", "preferred", "discouraged"):
            return u.inv(tid, "bad_input")
        cb_s, tm_s = kv["chal_bits"], kv["timeout_ms"]
        if not u.digits(cb_s) or (len(cb_s) > 1 and cb_s[0] == "0") or not u.digits(tm_s) or (len(tm_s) > 1 and tm_s[0] == "0"):
            return u.inv(tid, "bad_input")
        cb, tm = int(cb_s), int(tm_s)
        if not (32 <= cb <= 512) or cb % 8 != 0 or not (5000 <= tm <= 600000):
            return u.inv(tid, "bad_input")
        orgs = [x.strip() for x in kv["origins"].split(",")]
        if not (1 <= len(orgs) <= 6):
            return u.inv(tid, "bad_input")
        bad_o = 0
        for o in orgs:
            if "://" not in o:
                return u.inv(tid, "bad_input")
            sc, body = o.split("://", 1)
            if sc not in ("http", "https") or not body or "/" in body:
                return u.inv(tid, "bad_input")
            if ":" in body:
                oh, op = body.split(":", 1)
                if not u.digits(op) or (len(op) > 1 and op[0] == "0") or not (1 <= int(op) <= 65535):
                    return u.inv(tid, "bad_input")
            else:
                oh = body
            if not oh or any(c not in (h_ok | {"."}) for c in oh):
                return u.inv(tid, "bad_input")
            if not (((sc == "https") or (sc == "http" and oh == "localhost")) and (oh == rp or oh.endswith("." + rp))):
                bad_o += 1
        pk_r = kv["resident_key"] == "required"
        ent_ok = cb >= 128
        t_ok = 30000 <= tm <= 300000
        return {
            "task_id": tid,
            "status": "valid",
            "rp_id": rp,
            "origin_count": len(orgs),
            "bad_origins": bad_o,
            "chal_bits": cb,
            "passkey_ready": pk_r,
            "entropy_ok": ent_ok,
            "timeout_ok": t_ok,
            "policy_ok": bad_o == 0 and ent_ok and t_ok and pk_r,
        }

    def fn_render_wh_cidr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["cidrs_raw"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        toks = [x.strip() for x in raw.split(",")]
        if not (1 <= len(toks) <= 12):
            return u.inv(tid, "bad_input")
        unaligned = 0
        ivals = []
        for t in toks:
            if "/" in t:
                ip_s, p_s = t.split("/", 1)
                if not u.digits(p_s) or (len(p_s) > 1 and p_s[0] == "0"):
                    return u.inv(tid, "bad_input")
                pfx = int(p_s)
                if not (0 <= pfx <= 32):
                    return u.inv(tid, "bad_input")
            else:
                ip_s, pfx = t, 32
            octs = ip_s.split(".")
            if len(octs) != 4:
                return u.inv(tid, "bad_input")
            addr = 0
            for oc in octs:
                if not u.digits(oc) or (len(oc) > 1 and oc[0] == "0") or int(oc) > 255:
                    return u.inv(tid, "bad_input")
                addr = (addr << 8) | int(oc)
            host_mask = (1 << (32 - pfx)) - 1
            if addr & host_mask:
                unaligned += 1
            net = addr & (~host_mask & 0xFFFFFFFF)
            ivals.append((net, net + host_mask))
        ivals.sort()
        merged = []
        for lo, hi in ivals:
            if merged and lo <= merged[-1][1] + 1:
                if hi > merged[-1][1]:
                    merged[-1] = (merged[-1][0], hi)
            else:
                merged.append((lo, hi))
        cidrs = []
        tot_ips = 0
        for lo, hi in merged:
            tot_ips += hi - lo + 1
            cur = lo
            while cur <= hi:
                rem = hi - cur + 1
                step = 1
                bits = 0
                while bits < 32 and (step * 2) <= rem and (cur & (step * 2 - 1)) == 0:
                    step *= 2
                    bits += 1
                p = 32 - bits
                cidrs.append(f"{(cur >> 24) & 255}.{(cur >> 16) & 255}.{(cur >> 8) & 255}.{cur & 255}/{p}")
                cur += step
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": len(toks),
            "unaligned_inputs": unaligned,
            "output_count": len(cidrs),
            "total_ips": tot_ips,
            "reduced_by": len(toks) - len(cidrs),
            "cidrs": cidrs,
        }

    RENDER_FNS = {
        'sw-api-sqlite-fts5-query-sanitize': fn_render_fts5_san,
        'sw-api-sse-stream-contract': fn_render_sse_ct,
        'sw-api-usage-metering-dedupe': fn_render_usg_ded,
        'sw-api-webauthn-rp-policy': fn_render_webauthn_pol,
        'sw-api-webhook-delivery-ip-cidr': fn_render_wh_cidr,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "wh_rot": "sw-api-webhook-secret-rotation",
        "apikey_crc": "sw-auth-api-key-checksum-spec",
        "mtls_acl": "sw-auth-mtls-san-acl-map",
        "oauth21_aud": "sw-auth-oauth21-pkce-audit",
        "oidc_jwks": "sw-auth-oidc-jwks-lint"
    }

    def fn_render_wh_rot(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if miss:
                return u.need(tid, miss)
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_input")
            ak = u.int_in(d["act_keys"], 1, 10)
            oh = u.int_in(d["ovlp_hr"], 0, 720)
            oa = u.int_in(d["old_age"], 0, 3650)
            ma = u.int_in(d["max_age"], 1, 3650)
            if None in (ak, oh, oa, ma):
                return u.inv(tid, "bad_input")
            return {
                "task_id": tid,
                "status": "valid",
                "over_age_days": max(0, oa - ma),
                "rot_safe": ak <= 2 and oh >= 24 and oa <= ma,
            }

    def fn_render_apikey_crc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["keys_raw"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in raw.split(";")]
        if len(segs) != 3 or not segs[0].startswith("prefix=") or not segs[1].startswith("pay_len="):
            return u.inv(tid, "bad_input")
        pfx = segs[0][7:].strip()
        pl_s = segs[1][8:].strip()
        p_ok = set("abcdefghijklmnopqrstuvwxyz0123456789_")
        if not (2 <= len(pfx) <= 12) or not pfx.endswith("_") or any(c not in p_ok for c in pfx):
            return u.inv(tid, "bad_input")
        if not u.digits(pl_s) or (len(pl_s) > 1 and pl_s[0] == "0"):
            return u.inv(tid, "bad_input")
        plen = int(pl_s)
        if not (4 <= plen <= 32):
            return u.inv(tid, "bad_input")
        cands = [x.strip() for x in segs[2].split("|")]
        if not (1 <= len(cands) <= 8) or any(not c or any(ord(ch) <= 32 for ch in c) for c in cands):
            return u.inv(tid, "bad_input")
        def _crc32(s):
            crc = 0xFFFFFFFF
            for ch in s:
                crc ^= ord(ch)
                for _ in range(8):
                    crc = (crc >> 1) ^ 0xEDB88320 if (crc & 1) else (crc >> 1)
            return f"{(crc ^ 0xFFFFFFFF) & 0xFFFFFFFF:08x}"
        alnum = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
        hex_l = set("0123456789abcdef")
        v_n = bp = bl = bc = 0
        for k in cands:
            if not k.startswith(pfx):
                bp += 1
                continue
            rest = k[len(pfx):]
            if "_" not in rest:
                bl += 1
                continue
            pay, chk = rest.rsplit("_", 1)
            if len(pay) != plen or any(c not in alnum for c in pay):
                bl += 1
                continue
            if len(chk) != 8 or any(c not in hex_l for c in chk) or chk != _crc32(pfx + pay):
                bc += 1
                continue
            v_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "prefix": pfx,
            "key_count": len(cands),
            "valid_keys": v_n,
            "bad_prefix": bp,
            "bad_length": bl,
            "bad_checksum": bc,
            "all_valid": v_n == len(cands),
        }

    def fn_render_mtls_acl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["acl_raw"], 210)
        td = u.str_id(d["trust_domain"], 48)
        if raw is None or td is None or any(ord(c) < 32 or ord(c) > 126 for c in raw + td):
            return u.inv(tid, "bad_input")
        d_ok = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        ls = td.split(".")
        if len(td) < 3 or len(ls) < 2 or any(not (1 <= len(l) <= 63) or l[0] == "-" or l[-1] == "-" or any(c not in d_ok for c in l) for l in ls):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split("|")]
        if not (1 <= len(rows) <= 8):
            return u.inv(tid, "bad_input")
        verbs = {"GET", "POST", "PUT", "DELETE", "PATCH", "ALL"}
        p_ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789/_-.*")
        foreign = 0
        wild = 0
        wls = set()
        for r in rows:
            pts = r.split("~")
            if len(pts) != 3:
                return u.inv(tid, "bad_input")
            uri, meth, pth = [p.strip() for p in pts]
            if not uri.startswith("spiffe://") or len(uri) > 80 or " " in uri:
                return u.inv(tid, "bad_input")
            body = uri[9:]
            if "/" not in body:
                return u.inv(tid, "bad_input")
            dom, wpath = body.split("/", 1)
            if not dom or not wpath or ".." in wpath or "//" in wpath or any(c not in (d_ok | {"."}) for c in dom):
                return u.inv(tid, "bad_input")
            if meth not in verbs or not (1 <= len(pth) <= 40) or not pth.startswith("/") or any(c not in p_ok for c in pth):
                return u.inv(tid, "bad_input")
            if dom != td:
                foreign += 1
            else:
                wls.add(wpath)
            if meth == "ALL" or "*" in pth:
                wild += 1
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(rows),
            "foreign_trust_count": foreign,
            "wildcard_rules": wild,
            "workloads": sorted(wls),
            "zero_trust_ok": foreign == 0 and wild == 0,
        }

    def fn_render_oauth21(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["client_spec"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"client_type", "grants", "pkce", "redirects"}:
            return u.inv(tid, "bad_input")
        ctype, pkce = kv["client_type"], kv["pkce"]
        if ctype not in ("public", "confidential") or pkce not in ("S256", "plain", "none"):
            return u.inv(tid, "bad_input")
        g_all = {"authorization_code", "refresh_token", "client_credentials", "implicit", "password"}
        grants = [x.strip() for x in kv["grants"].split(",")]
        if not (1 <= len(grants) <= 5) or len(set(grants)) != len(grants) or any(g not in g_all for g in grants):
            return u.inv(tid, "bad_input")
        reds = [x.strip() for x in kv["redirects"].split(",")]
        if not (1 <= len(reds) <= 5):
            return u.inv(tid, "bad_input")
        bad_r = 0
        for rd in reds:
            if "://" not in rd or " " in rd:
                return u.inv(tid, "bad_input")
            sc, rest = rd.split("://", 1)
            if sc not in ("http", "https") or not rest:
                return u.inv(tid, "bad_input")
            auth = rest.split("/", 1)[0].split("#", 1)[0]
            host = auth.split(":", 1)[0]
            if not host:
                return u.inv(tid, "bad_input")
            if "#" in rd or "*" in rd or (sc == "http" and host not in ("localhost", "127.0.0.1")):
                bad_r += 1
        forb = sorted(g for g in grants if g in ("implicit", "password"))
        pk_ok = (pkce == "S256") if ("authorization_code" in grants) else True
        pub_cc = (ctype == "public") and ("client_credentials" in grants)
        return {
            "task_id": tid,
            "status": "valid",
            "client_type": ctype,
            "grant_count": len(grants),
            "forbidden_grants": forb,
            "pkce_ok": pk_ok,
            "bad_redirects": bad_r,
            "public_cc_violation": pub_cc,
            "oauth21_ok": (not forb) and pk_ok and bad_r == 0 and (not pub_cc),
        }

    def fn_render_oidc_jwks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["jwks_raw"], 210)
        if raw is None or any(ord(c) < 32 or ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in raw.split(";")]
        if len(segs) < 2 or len(segs) > 9 or not segs[0].startswith("issuer="):
            return u.inv(tid, "bad_input")
        iss = segs[0][7:].strip()
        if not (iss.startswith("https://") or iss.startswith("http://")) or iss.endswith("/") or len(iss) < 10 or len(iss) > 60 or " " in iss:
            return u.inv(tid, "bad_input")
        kid_ok = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        ktys = {"RSA", "EC", "OKP", "oct"}
        uses = {"sig", "enc", "none"}
        algs = {"RS256", "RS384", "RS512", "ES256", "ES384", "EdDSA", "HS256", "none"}
        kids = []
        sig_n = 0
        weak_n = 0
        for seg in segs[1:]:
            pts = seg.split("|")
            if len(pts) != 5:
                return u.inv(tid, "bad_input")
            kid, kty, use, alg, bs = [p.strip() for p in pts]
            if not (1 <= len(kid) <= 24) or any(c not in kid_ok for c in kid):
                return u.inv(tid, "bad_input")
            if kty not in ktys or use not in uses or alg not in algs:
                return u.inv(tid, "bad_input")
            if not u.digits(bs) or (len(bs) > 1 and bs[0] == "0"):
                return u.inv(tid, "bad_input")
            bits = int(bs)
            if not (128 <= bits <= 8192):
                return u.inv(tid, "bad_input")
            kids.append(kid)
            if use == "sig":
                sig_n += 1
            if kty == "oct" or alg in ("HS256", "none") or (kty == "RSA" and bits < 2048) or (kty == "EC" and bits < 256) or use == "none":
                weak_n += 1
        dups = len(kids) - len(set(kids))
        is_https = iss.startswith("https://")
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(kids),
            "sig_keys": sig_n,
            "dup_kids": dups,
            "weak_keys": weak_n,
            "https_issuer": is_https,
            "jwks_ok": is_https and dups == 0 and weak_n == 0 and sig_n >= 1,
        }

    RENDER_FNS = {
        'sw-api-webhook-secret-rotation': fn_render_wh_rot,
        'sw-auth-api-key-checksum-spec': fn_render_apikey_crc,
        'sw-auth-mtls-san-acl-map': fn_render_mtls_acl,
        'sw-auth-oauth21-pkce-audit': fn_render_oauth21,
        'sw-auth-oidc-jwks-lint': fn_render_oidc_jwks,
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
