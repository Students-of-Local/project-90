#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-11 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-http-www-auth-challenge": ('scheme', 'realm'),
    "std-ical-vtimezone-rfc5545": ('tzid', 'std_off'),
    "std-ini-windows-systemd-diff": ('dialect', 'dup_keys'),
    "std-ipv4-dotted-quad-validate": ('ip_str', 'is_legacy'),
    "std-iri-rfc3987-to-uri": ('host', 'ascii_only'),
    "std-jcs-rfc8785-canonicalize": ('keys_csv', 'sorted_ok'),
    "std-json-lines-schema-infer": ('rows', 'nullable'),
    "std-json-pointer-rfc6901": ('pointer', 'depth'),
    "std-jsonld-schemaorg-lint": ('ld_type', 'has_ctx'),
    "std-jwk-rfc7517-validate": ('kty', 'has_kid'),
    "std-jwt-claims-temporal-check": ('now_ts', 'exp_ts'),
    "std-npm-semver-range-resolve": ('op', 'ver'),
    "std-ntp-era-timestamp-conv": ('ntp_sec', 'era'),
    "std-oauth2-scope-pkce-check": ('method', 'scopes'),
    "std-opds-atom-feed-validate": ('entries', 'has_rel'),
    "std-otel-trace-span-tree": ('span_cnt', 'root_ok'),
    "std-parquet-thrift-meta-read": ('row_groups', 'codec'),
    "std-pem-x509-headers-audit": ('label', 'b64_ok'),
    "std-pep440-version-sort": ('vers', 'pre_ok'),
    "std-prometheus-openmetrics-lint": ('metric', 'label_cnt'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_auth(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, rm = f["scheme"], f["realm"]
    if sc not in ("Bearer", "Basic", "Digest") or not _ok_text(rm): return _inv(wf)
    return {"task_id": wf, "status": "valid", "scheme": sc, "realm": rm.strip()}

def _r_tz(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tz, off = f["tzid"], f["std_off"]
    if not _ok_text(tz) or not _ok_text(off): return _inv(wf)
    return {"task_id": wf, "status": "valid", "tzid": tz.strip(), "std_off": off.strip()}

def _r_ini(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, dk = f["dialect"], f["dup_keys"]
    if dl not in ("win32", "systemd", "python") or type(dk) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dialect": dl, "dup_allowed": dl == "systemd"}

def _r_ip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ip, lg = f["ip_str"], f["is_legacy"]
    if not _ok_text(ip) or type(lg) is not bool: return _inv(wf)
    octs = ip.strip().split(".")
    strict = len(octs) == 4 and all(_is_digits(o) and len(o) <= 3 and (o == "0" or not o.startswith("0")) and 0 <= int(o) <= 255 for o in octs)
    return {"task_id": wf, "status": "valid", "strict_v4": strict, "needs_norm": lg or not strict}

def _r_iri(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ht, ao = f["host"], f["ascii_only"]
    if not _ok_text(ht) or type(ao) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "host": ht.strip().lower(), "needs_punycode": not ao}

def _r_jcs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ks, ok = _plist(f["keys_csv"]), f["sorted_ok"]
    if not ks or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "key_cnt": len(ks), "is_sorted": ks == sorted(ks, key=lambda s: s.encode("utf-16-be"))}

def _r_jl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rn, nb = f["rows"], f["nullable"]
    if type(rn) is not int or rn <= 0 or type(nb) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rows": rn, "draft": "2020-12", "nullable": nb}

def _r_jp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pt, dp = f["pointer"], f["depth"]
    if not _ok_text(pt) or not pt.strip().startswith("/") or type(dp) is not int or dp < 1: return _inv(wf)
    return {"task_id": wf, "status": "valid", "escaped": ("~0" in pt or "~1" in pt), "depth": dp}

def _r_ld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lt, hc = f["ld_type"], f["has_ctx"]
    if not _ok_text(lt) or type(hc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ld_type": lt.strip(), "ctx_ok": hc}

def _r_jwk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kt, hk = f["kty"], f["has_kid"]
    if kt not in ("RSA", "EC", "OKP") or type(hk) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "kty": kt, "kid_ok": hk}

def _r_jwt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nw, ex = f["now_ts"], f["exp_ts"]
    if type(nw) is not int or type(ex) is not int or nw < 0 or ex < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "expired": nw >= ex, "ttl_sec": max(0, ex - nw)}

def _r_sem(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, v = f["op"], f["ver"]
    if op not in ("^", "~", ">=", "=") or not _ok_text(v): return _inv(wf)
    return {"task_id": wf, "status": "valid", "op": op, "ver": v.strip()}

def _r_ntp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ns, er = f["ntp_sec"], f["era"]
    if type(ns) is not int or type(er) is not int or ns < 0 or ns >= 4294967296 or er < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unix_sec": er * 4294967296 + ns - 2208988800, "era": er}

def _r_pkce(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, sc = f["method"], _plist(f["scopes"])
    if mt not in ("S256", "plain") or not sc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pkce_strong": mt == "S256", "scope_cnt": len(sc)}

def _r_opds(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, hr = f["entries"], f["has_rel"]
    if type(en) is not int or en < 0 or type(hr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "entries": en, "opds_ok": hr}

def _r_otel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, ro = f["span_cnt"], f["root_ok"]
    if type(sc) is not int or sc <= 0 or type(ro) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "span_cnt": sc, "dag_ok": ro}

def _r_pq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rg, cd = f["row_groups"], f["codec"]
    if type(rg) is not int or rg <= 0 or cd not in ("SNAPPY", "ZSTD", "GZIP"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "row_groups": rg, "codec": cd}

def _r_pem(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lb, b6 = f["label"], f["b64_ok"]
    if not _ok_text(lb) or type(b6) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "label": lb.strip().upper(), "valid_pem": b6}

def _r_pep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vs, po = _plist(f["vers"]), f["pre_ok"]
    if not vs or type(po) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ver_cnt": len(vs), "pre_ok": po}

def _r_prom(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, lc = f["metric"], f["label_cnt"]
    if not _ok_text(mt) or type(lc) is not int or lc < 0: return _inv(wf)
    m = mt.strip()
    ok = (
        bool(m)
        and (("a" <= m[0] <= "z") or ("A" <= m[0] <= "Z") or m[0] in ("_", ":"))
        and all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in ("_", ":") for c in m)
    )
    return {"task_id": wf, "status": "valid", "metric_ok": ok, "label_cnt": lc}

HANDLERS = {
    "std-http-www-auth-challenge": _r_auth,
    "std-ical-vtimezone-rfc5545": _r_tz,
    "std-ini-windows-systemd-diff": _r_ini,
    "std-ipv4-dotted-quad-validate": _r_ip,
    "std-iri-rfc3987-to-uri": _r_iri,
    "std-jcs-rfc8785-canonicalize": _r_jcs,
    "std-json-lines-schema-infer": _r_jl,
    "std-json-pointer-rfc6901": _r_jp,
    "std-jsonld-schemaorg-lint": _r_ld,
    "std-jwk-rfc7517-validate": _r_jwk,
    "std-jwt-claims-temporal-check": _r_jwt,
    "std-npm-semver-range-resolve": _r_sem,
    "std-ntp-era-timestamp-conv": _r_ntp,
    "std-oauth2-scope-pkce-check": _r_pkce,
    "std-opds-atom-feed-validate": _r_opds,
    "std-otel-trace-span-tree": _r_otel,
    "std-parquet-thrift-meta-read": _r_pq,
    "std-pem-x509-headers-audit": _r_pem,
    "std-pep440-version-sort": _r_pep,
    "std-prometheus-openmetrics-lint": _r_prom,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        try:
            raw = Path(args[1]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            print("FIX: cannot read input file")
            return 1
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
