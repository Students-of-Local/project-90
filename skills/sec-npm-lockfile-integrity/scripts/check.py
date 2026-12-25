#!/usr/bin/env python3
"""Clean-room independent verifier for sec-npm-lockfile-integrity."""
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
  "sec-npm-lockfile-integrity": "sec-npm-lockfile-integrity",
  "sec-oauth-pkce-redirect-lint": "sec-oauth-pkce-redirect-lint",
  "sec-okta-app-policy-audit": "sec-okta-app-policy-audit",
  "sec-openapi-auth-coverage": "sec-openapi-auth-coverage",
  "sec-osv-scanner-triage": "sec-osv-scanner-triage",
  "sec-pam-pwquality-audit": "sec-pam-pwquality-audit",
  "sec-pci-pan-luhn-scan": "sec-pci-pan-luhn-scan",
  "sec-pem-private-key-leak": "sec-pem-private-key-leak",
  "sec-pentest-finding-cvss-map": "sec-pentest-finding-cvss-map",
  "sec-pip-hash-pin-audit": "sec-pip-hash-pin-audit",
  "sec-postgres-grant-privilege": "sec-postgres-grant-privilege",
  "sec-regex-redos-audit": "sec-regex-redos-audit",
  "sec-saml-assertion-claims": "sec-saml-assertion-claims",
  "sec-sbom-cpe-purl-validate": "sec-sbom-cpe-purl-validate",
  "sec-scim-bearer-scope-audit": "sec-scim-bearer-scope-audit",
  "sec-security-txt-rfc9116": "sec-security-txt-rfc9116",
  "sec-session-timeout-matrix": "sec-session-timeout-matrix",
  "sec-sigma-rule-schema-lint": "sec-sigma-rule-schema-lint",
  "sec-slsa-provenance-audit": "sec-slsa-provenance-audit",
  "sec-soc2-evidence-matrix": "sec-soc2-evidence-matrix"
}
REQ_FIELDS = {
  "sec-npm-lockfile-integrity": [
    "packages",
    "allowed_host"
  ],
  "sec-oauth-pkce-redirect-lint": [
    "clients",
    "pkce_ok",
    "wild_redir",
    "http_redir"
  ],
  "sec-okta-app-policy-audit": [
    "apps",
    "mfa_apps",
    "sess_hrs",
    "max_hrs"
  ],
  "sec-openapi-auth-coverage": [
    "global_sec",
    "endpoints",
    "public_allow"
  ],
  "sec-osv-scanner-triage": [
    "vulns",
    "fixable",
    "crit_cnt",
    "sla_days"
  ],
  "sec-pam-pwquality-audit": [
    "conf"
  ],
  "sec-pci-pan-luhn-scan": [
    "rows_scan",
    "luhn_hits",
    "masked_ok",
    "token_ok"
  ],
  "sec-pem-private-key-leak": [
    "files"
  ],
  "sec-pentest-finding-cvss-map": [
    "findings",
    "mapped_cwe",
    "crit_high",
    "sla_open"
  ],
  "sec-pip-hash-pin-audit": [
    "req_pkgs",
    "hashed_ok",
    "custom_idx",
    "unpinned"
  ],
  "sec-postgres-grant-privilege": [
    "roles",
    "super_r",
    "pub_writes",
    "max_super"
  ],
  "sec-regex-redos-audit": [
    "patterns"
  ],
  "sec-saml-assertion-claims": [
    "xml",
    "now_date",
    "expected_aud"
  ],
  "sec-sbom-cpe-purl-validate": [
    "comps",
    "purl_ok",
    "cpe_ok",
    "dup_comps"
  ],
  "sec-scim-bearer-scope-audit": [
    "eps_cnt",
    "tls_eps",
    "scoped_tok",
    "rot_days"
  ],
  "sec-security-txt-rfc9116": [
    "fields_ok",
    "req_fields",
    "exp_days",
    "pgp_sigs"
  ],
  "sec-session-timeout-matrix": [
    "idle_min",
    "abs_min",
    "csrf_eps",
    "total_eps"
  ],
  "sec-sigma-rule-schema-lint": [
    "rule"
  ],
  "sec-slsa-provenance-audit": [
    "builds",
    "signed_b",
    "pinned_src",
    "slsa_lvl"
  ],
  "sec-soc2-evidence-matrix": [
    "controls",
    "fresh_evd",
    "stale_evd",
    "max_age_d"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-npm-lockfile-integrity": [
    "allowed_host",
    "packages"
  ],
  "sec-oauth-pkce-redirect-lint": [
    "clients",
    "http_redir",
    "pkce_ok",
    "wild_redir"
  ],
  "sec-okta-app-policy-audit": [
    "apps",
    "max_hrs",
    "mfa_apps",
    "sess_hrs"
  ],
  "sec-openapi-auth-coverage": [
    "endpoints",
    "global_sec",
    "public_allow"
  ],
  "sec-osv-scanner-triage": [
    "crit_cnt",
    "fixable",
    "sla_days",
    "vulns"
  ],
  "sec-pam-pwquality-audit": [
    "conf"
  ],
  "sec-pci-pan-luhn-scan": [
    "luhn_hits",
    "masked_ok",
    "rows_scan",
    "token_ok"
  ],
  "sec-pem-private-key-leak": [
    "files"
  ],
  "sec-pentest-finding-cvss-map": [
    "crit_high",
    "findings",
    "mapped_cwe",
    "sla_open"
  ],
  "sec-pip-hash-pin-audit": [
    "custom_idx",
    "hashed_ok",
    "req_pkgs",
    "unpinned"
  ],
  "sec-postgres-grant-privilege": [
    "max_super",
    "pub_writes",
    "roles",
    "super_r"
  ],
  "sec-regex-redos-audit": [
    "patterns"
  ],
  "sec-saml-assertion-claims": [
    "expected_aud",
    "now_date",
    "xml"
  ],
  "sec-sbom-cpe-purl-validate": [
    "comps",
    "cpe_ok",
    "dup_comps",
    "purl_ok"
  ],
  "sec-scim-bearer-scope-audit": [
    "eps_cnt",
    "rot_days",
    "scoped_tok",
    "tls_eps"
  ],
  "sec-security-txt-rfc9116": [
    "exp_days",
    "fields_ok",
    "pgp_sigs",
    "req_fields"
  ],
  "sec-session-timeout-matrix": [
    "abs_min",
    "csrf_eps",
    "idle_min",
    "total_eps"
  ],
  "sec-sigma-rule-schema-lint": [
    "rule"
  ],
  "sec-slsa-provenance-audit": [
    "builds",
    "pinned_src",
    "signed_b",
    "slsa_lvl"
  ],
  "sec-soc2-evidence-matrix": [
    "controls",
    "fresh_evd",
    "max_age_d",
    "stale_evd"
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
        "npm_lck": "sec-npm-lockfile-integrity",
        "oau_pkc": "sec-oauth-pkce-redirect-lint",
        "okt_pol": "sec-okta-app-policy-audit",
        "oap_aut": "sec-openapi-auth-coverage",
        "osv_trg": "sec-osv-scanner-triage",
    }

    def fn_check_npm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["packages"]
        host_ok = u.str_id(d["allowed_host"], 80)
        if type(arr) is not list or len(arr) == 0 or len(arr) > 25 or host_ok is None:
            return u.inv(tid, "bad_input")
        h_exp = host_ok.lower()
        hp, fp, wp = set(), set(), set()
        for item in arr:
            st = u.str_id(item, 140)
            if st is None:
                return u.inv(tid, "bad_pkg")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 3 or not ps[0] or not ps[1]:
                return u.inv(tid, "bad_pkg")
            nm, ul, hsh = ps[0], ps[1].lower(), ps[2].lower()
            if ul.startswith("http://"):
                hp.add(nm)
                dom = ul[7:].split("/", 1)[0]
            elif ul.startswith("https://"):
                dom = ul[8:].split("/", 1)[0]
            else:
                return u.inv(tid, "bad_pkg")
            if dom != h_exp:
                fp.add(nm)
            if len(hsh) < 10 or (not hsh.startswith("sha512-") and not hsh.startswith("sha384-")):
                wp.add(nm)
        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(arr),
            "http_pkgs": sorted(hp),
            "foreign_pkgs": sorted(fp),
            "weak_hash_pkgs": sorted(wp),
            "clean_lock": len(hp) == 0 and len(fp) == 0 and len(wp) == 0,
        }

    def fn_check_oau(tid, d, u):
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
        c = u.int_in(d["clients"], 1, 50000)
        p = u.int_in(d["pkce_ok"], 0, 50000)
        w = u.int_in(d["wild_redir"], 0, 50000)
        h = u.int_in(d["http_redir"], 0, 50000)
        if any(v is None for v in (c, p, w, h)) or p > c:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, c)
        fails = w + h
        out = {"task_id": tid, "status": "valid"}
        out["pkce_bps"] = rate
        out["bad_redirs"] = fails
        out["compliant"] = (p == c) and (fails == 0)
        return out

    def fn_check_okt(tid, d, u):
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
        a = u.int_in(d["apps"], 1, 50000)
        m = u.int_in(d["mfa_apps"], 0, 50000)
        s = u.int_in(d["sess_hrs"], 1, 720)
        x = u.int_in(d["max_hrs"], 1, 720)
        if any(v is None for v in (a, m, s, x)) or m > a:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, a)
        ov = s - x if s > x else 0
        res = {"task_id": tid, "status": "valid"}
        res["mfa_bps"] = rate
        res["excess_hrs"] = ov
        res["compliant"] = (m == a) and (s <= x)
        return res

    def fn_check_oap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        gs = u.str_id(d["global_sec"], 40)
        el, pl = d["endpoints"], d["public_allow"]
        if gs is None or type(el) is not list or len(el) == 0 or len(el) > 25 or type(pl) is not list or len(pl) > 25:
            return u.inv(tid, "bad_input")
        if not all(u.str_id(x, 80) is not None for x in pl):
            return u.inv(tid, "bad_input")
        pset = set(pl)
        ok_m = {"GET", "POST", "PUT", "PATCH", "DELETE"}
        ua, adm = set(), set()
        for item in el:
            st = u.str_id(item, 100)
            if st is None:
                return u.inv(tid, "bad_ep")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 3 or ps[0].upper() not in ok_m or not ps[1].startswith("/") or not ps[2]:
                return u.inv(tid, "bad_ep")
            scheme = gs if ps[2].lower() == "inherit" else ps[2]
            if scheme.lower() == "none":
                label = f"{ps[0].upper()} {ps[1]}"
                if ps[1].startswith("/admin"):
                    adm.add(label)
                if ps[1] not in pset:
                    ua.add(label)
        return {
            "task_id": tid,
            "status": "valid",
            "endpoint_count": len(el),
            "unauth_endpoints": sorted(ua),
            "admin_open": sorted(adm),
            "compliant": len(ua) == 0 and len(adm) == 0,
        }

    def fn_check_osv(tid, d, u):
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
        v = u.int_in(d["vulns"], 1, 100000)
        f = u.int_in(d["fixable"], 0, 100000)
        c = u.int_in(d["crit_cnt"], 0, 100000)
        s = u.int_in(d["sla_days"], 1, 365)
        if any(x is None for x in (v, f, c, s)) or f > v or c > v:
            return u.inv(tid, "bad_input")
        rem = v - f
        rate = rhe(f * 10000, v)
        res = {"task_id": tid, "status": "valid"}
        res["unfixable"] = rem
        res["fixable_bps"] = rate
        res["urgent"] = (c >= 1) and (s <= 14)
        return res

    CHECK_FNS = {
        "sec-npm-lockfile-integrity": fn_check_npm,
        "sec-oauth-pkce-redirect-lint": fn_check_oau,
        "sec-okta-app-policy-audit": fn_check_okt,
        "sec-openapi-auth-coverage": fn_check_oap,
        "sec-osv-scanner-triage": fn_check_osv,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "pam_pwq": "sec-pam-pwquality-audit",
        "pci_pan": "sec-pci-pan-luhn-scan",
        "pem_key": "sec-pem-private-key-leak",
        "pen_cvs": "sec-pentest-finding-cvss-map",
        "pip_pin": "sec-pip-hash-pin-audit",
    }

    def fn_check_pam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["conf"], 220)
        if src is None:
            return u.inv(tid, "bad_conf")
        mp = {}
        for item in src.split("|"):
            s = item.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_conf")
            k, v = s.split("=", 1)
            vs = v.strip()
            sgn = -1 if vs.startswith("-") else 1
            digs = vs[1:] if sgn < 0 else vs
            if not u.digits(digs):
                return u.inv(tid, "bad_conf")
            mp[k.strip().lower()] = sgn * int(digs)
        if not {"minlen", "deny", "unlock_time"}.issubset(mp):
            return u.inv(tid, "bad_conf")
        ml, dn, ut = mp["minlen"], mp["deny"], mp["unlock_time"]
        all4 = mp.get("dcredit", 0) <= -1 and mp.get("ucredit", 0) <= -1 and mp.get("lcredit", 0) <= -1 and mp.get("ocredit", 0) <= -1
        iss = []
        if ml < 14:
            iss.append("short_len")
        if mp.get("minclass", 0) < 4 and not all4:
            iss.append("weak_class")
        if not (1 <= dn <= 5):
            iss.append("bad_deny")
        if ut < 0 or (0 < ut < 900):
            iss.append("short_lock")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "minlen": ml,
            "deny": dn,
            "findings": iss,
            "cis_pass": not iss,
        }

    def fn_check_pan(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rows_scan"], 1, 10**9)
        h = u.int_in(d["luhn_hits"], 0, 10**7)
        m = u.int_in(d["masked_ok"], 0, 10**7)
        t = u.int_in(d["token_ok"], 0, 10**7)
        if any(v is None for v in (r, h, m, t)) or m + t > h:
            return u.inv(tid, "bad_input")
        raw = h - (m + t)
        rate = rhe(raw * 1000000, r)
        out = {"task_id": tid, "status": "valid"}
        out["exposed_pans"] = raw
        out["expose_ppm"] = rate
        out["pci_clean"] = raw == 0
        return out

    def fn_check_pem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["files"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 25:
            return u.inv(tid, "bad_input")
        bad = set()
        ec = 0
        for item in arr:
            st = u.str_id(item, 120)
            if st is None:
                return u.inv(tid, "bad_file")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 3 or not ps[0] or ps[2].lower() not in ("true", "false"):
                return u.inv(tid, "bad_file")
            if "PRIVATE KEY" in ps[1].upper():
                if ps[2].lower() == "true":
                    ec += 1
                else:
                    stk = []
                    for tok in ps[0].replace("\\", "/").split("/"):
                        if not tok or tok == ".":
                            continue
                        if tok == "..":
                            if stk and stk[-1] != "..":
                                stk.pop()
                            else:
                                stk.append("..")
                        else:
                            stk.append(tok)
                    np = ("/" if ps[0].startswith("/") else "") + "/".join(stk)
                    if not (np.startswith("tests/") or np.startswith("fixtures/")):
                        bad.add(ps[0])
        lk = sorted(bad)
        return {
            "task_id": tid,
            "status": "valid",
            "scanned_count": len(arr),
            "live_leaks": lk,
            "encrypted_count": ec,
            "repo_clean": not lk,
        }

    def fn_check_pen(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["findings"], 1, 50000)
        m = u.int_in(d["mapped_cwe"], 0, 50000)
        c = u.int_in(d["crit_high"], 0, 50000)
        s = u.int_in(d["sla_open"], 0, 50000)
        if any(v is None for v in (n, m, c, s)) or max(m, c, s) > n:
            return u.inv(tid, "bad_input")
        gap = n - m
        rate = rhe(m * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["unmapped_cwe"] = gap
        out["mapped_bps"] = rate
        out["ready_signoff"] = (gap == 0) and (c == 0) and (s == 0)
        return out

    def fn_check_pip(tid, d, u):
        def rhe(n, q):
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
        r = u.int_in(d["req_pkgs"], 1, 100000)
        h = u.int_in(d["hashed_ok"], 0, 100000)
        c = u.int_in(d["custom_idx"], 0, 1000)
        p = u.int_in(d["unpinned"], 0, 100000)
        if any(v is None for v in (r, h, c, p)) or h > r or p > r:
            return u.inv(tid, "bad_input")
        miss_h = r - h
        rate = rhe(h * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["unhashed_pkgs"] = miss_h
        res["hash_bps"] = rate
        res["compliant"] = (miss_h == 0) and (c == 0) and (p == 0)
        return res

    CHECK_FNS = {
        "sec-pam-pwquality-audit": fn_check_pam,
        "sec-pci-pan-luhn-scan": fn_check_pan,
        "sec-pem-private-key-leak": fn_check_pem,
        "sec-pentest-finding-cvss-map": fn_check_pen,
        "sec-pip-hash-pin-audit": fn_check_pip,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pg_grt": "sec-postgres-grant-privilege",
        "rgx_rds": "sec-regex-redos-audit",
        "sml_clm": "sec-saml-assertion-claims",
        "sbm_prl": "sec-sbom-cpe-purl-validate",
        "scm_tok": "sec-scim-bearer-scope-audit",
    }

    def fn_check_pgg(tid, d, u):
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
        r = u.int_in(d["roles"], 1, 50000)
        s = u.int_in(d["super_r"], 0, 50000)
        p = u.int_in(d["pub_writes"], 0, 50000)
        m = u.int_in(d["max_super"], 0, 1000)
        if any(v is None for v in (r, s, p, m)) or s > r:
            return u.inv(tid, "bad_input")
        ov = s - m if s > m else 0
        rate = rhe(s * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["super_bps"] = rate
        res["excess_super"] = ov
        res["least_priv"] = (s <= m) and (p == 0)
        return res

    def fn_check_rgx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["patterns"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        bad_n, iss = set(), set()
        for item in arr:
            st = u.str_id(item, 100)
            if st is None or "|" not in st:
                return u.inv(tid, "bad_pat")
            k, rx = st.split("|", 1)
            k = k.strip()
            if not k or not rx:
                return u.inv(tid, "bad_pat")
            flag = False
            if ".*.*" in rx or ".+.+" in rx:
                iss.add("adj_wild")
                flag = True
            opens = []
            bs = cc = False
            for idx, ch in enumerate(rx):
                if bs:
                    bs = False
                elif ch == "\\":
                    bs = True
                elif cc:
                    if ch == "]":
                        cc = False
                elif ch == "[":
                    cc = True
                elif ch == "(":
                    opens.append(idx)
                elif ch == ")" and opens:
                    o = opens.pop()
                    sub = rx[o + 1:idx]
                    after = rx[idx + 1] if idx + 1 < len(rx) else ""
                    if after in ("+", "*", "{"):
                        if "+" in sub or "*" in sub:
                            iss.add("nested_quant")
                            flag = True
                        if "|" in sub:
                            br = [x for x in sub.split("|") if x]
                            for p1 in range(len(br)):
                                for p2 in range(p1 + 1, len(br)):
                                    if br[p1].startswith(br[p2]) or br[p2].startswith(br[p1]):
                                        iss.add("overlap_alt")
                                        flag = True
            if flag:
                bad_n.add(k)
        rn = sorted(bad_n)
        return {
            "task_id": tid,
            "status": "valid",
            "pattern_count": len(arr),
            "risky_patterns": rn,
            "findings": sorted(iss),
            "safe_catalog": len(rn) == 0,
        }

    def fn_check_sml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["xml"], 240)
        dt = u.parse_date(d["now_date"])
        ae = u.str_id(d["expected_aud"], 80)
        if src is None or dt is None or ae is None or "<Assertion>" not in src:
            return u.inv(tid, "bad_input")

        def grab_t(s, nm):
            o = "<" + nm + ">"
            c = "</" + nm + ">"
            i = s.find(o)
            j = s.find(c, i + len(o)) if i >= 0 else -1
            return s[i + len(o):j].strip() if j >= 0 else ""

        def grab_a(s, nm):
            i = s.find(nm + "=")
            if i < 0:
                return ""
            p = i + len(nm) + 1
            if p >= len(s) or s[p] not in "'\"":
                return ""
            j = s.find(s[p], p + 1)
            return s[p + 1:j].strip() if j >= 0 else ""

        sv = grab_t(src, "SignatureValue")
        au = grab_t(src, "Audience")
        d0 = u.parse_date(grab_a(src, "NotBefore"))
        d1 = u.parse_date(grab_a(src, "NotOnOrAfter"))
        if d0 is None or d1 is None:
            return u.inv(tid, "bad_xml")
        iss = []
        if not sv:
            iss.append("no_sig")
        if d0 >= d1:
            iss.append("bad_window")
        elif dt < d0:
            iss.append("not_yet")
        elif dt >= d1:
            iss.append("expired")
        if au != ae:
            iss.append("bad_aud")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "signed": len(sv) > 0,
            "audience_ok": au == ae,
            "findings": iss,
            "valid_assertion": not iss,
        }

    def fn_check_sbm(tid, d, u):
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
        c = u.int_in(d["comps"], 1, 200000)
        p = u.int_in(d["purl_ok"], 0, 200000)
        e = u.int_in(d["cpe_ok"], 0, 200000)
        x = u.int_in(d["dup_comps"], 0, 200000)
        if any(v is None for v in (c, p, e, x)) or max(p, e, x) > c:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, c)
        re_ = rhe(e * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["purl_bps"] = rp
        out["cpe_bps"] = re_
        out["sbom_valid"] = (p == c) and (e == c) and (x == 0)
        return out

    def fn_check_scm(tid, d, u):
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
        e = u.int_in(d["eps_cnt"], 1, 5000)
        t = u.int_in(d["tls_eps"], 0, 5000)
        s = u.int_in(d["scoped_tok"], 0, 5000)
        r = u.int_in(d["rot_days"], 1, 3650)
        if any(v is None for v in (e, t, s, r)) or t > e or s > e:
            return u.inv(tid, "bad_input")
        rt = rhe(t * 10000, e)
        rs = rhe(s * 10000, e)
        res = {"task_id": tid, "status": "valid"}
        res["tls_bps"] = rt
        res["scoped_bps"] = rs
        res["compliant"] = (t == e) and (s == e) and (r <= 90)
        return res

    CHECK_FNS = {
        "sec-postgres-grant-privilege": fn_check_pgg,
        "sec-regex-redos-audit": fn_check_rgx,
        "sec-saml-assertion-claims": fn_check_sml,
        "sec-sbom-cpe-purl-validate": fn_check_sbm,
        "sec-scim-bearer-scope-audit": fn_check_scm,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sec_txt": "sec-security-txt-rfc9116",
        "ses_tmo": "sec-session-timeout-matrix",
        "sgm_lnt": "sec-sigma-rule-schema-lint",
        "sls_prv": "sec-slsa-provenance-audit",
        "soc_evd": "sec-soc2-evidence-matrix",
    }

    def fn_check_stx(tid, d, u):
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
        f = u.int_in(d["fields_ok"], 0, 50)
        r = u.int_in(d["req_fields"], 1, 50)
        e = u.int_in(d["exp_days"], 0, 1000)
        p = u.int_in(d["pgp_sigs"], 0, 20)
        if any(v is None for v in (f, r, e, p)) or f > r:
            return u.inv(tid, "bad_input")
        gap = r - f
        rate = rhe(f * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["missing_fields"] = gap
        res["cov_bps"] = rate
        res["rfc_pass"] = (gap == 0) and (e >= 1) and (e <= 365) and (p >= 1)
        return res

    def fn_check_ses(tid, d, u):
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
        i = u.int_in(d["idle_min"], 1, 10080)
        a = u.int_in(d["abs_min"], 1, 43200)
        c = u.int_in(d["csrf_eps"], 0, 50000)
        t = u.int_in(d["total_eps"], 1, 50000)
        if any(v is None for v in (i, a, c, t)) or c > t or i > a:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, t)
        ov = i - 30 if i > 30 else 0
        out = {"task_id": tid, "status": "valid"}
        out["csrf_bps"] = rate
        out["idle_excess"] = ov
        out["compliant"] = (i <= 30) and (a <= 480) and (c == t)
        return out

    def fn_check_sgm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["rule"], 240)
        if src is None:
            return u.inv(tid, "bad_rule")
        mp = {}
        for p in src.split("|"):
            s = p.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_rule")
            k, v = s.split("=", 1)
            mp[k.strip().lower()] = v.strip()
        rid, tt, cond = mp.get("id", ""), mp.get("title", ""), mp.get("condition", "")
        s_set = {x.strip() for x in mp.get("selections", "").split(",") if x.strip()}
        if not rid or not tt or not s_set or not cond:
            return u.inv(tid, "bad_rule")
        iss = []
        if mp.get("level", "").lower() not in ("informational", "low", "medium", "high", "critical"):
            iss.append("bad_level")
        ws = cond.replace("(", " ( ").replace(")", " ) ").split()
        bal = 0
        ast_ok = True
        sel_ok = True
        for w in ws:
            if w == "(":
                bal += 1
            elif w == ")":
                bal -= 1
                if bal < 0:
                    ast_ok = False
            elif w.lower() not in ("and", "or", "not"):
                if w not in s_set:
                    sel_ok = False
        if bal != 0 or not ast_ok:
            iss.append("bad_ast")
        if not sel_ok:
            iss.append("undef_sel")
        tgs = [x.strip().lower() for x in mp.get("tags", "").split(",") if x.strip()]
        good_t = any(t.startswith("attack.t") and len(t) >= 12 and u.digits(t[8:12]) for t in tgs)
        all_atk = all(t.startswith("attack.") for t in tgs)
        if not all_atk or not good_t:
            iss.append("bad_mitre")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "rule_id": rid,
            "findings": iss,
            "lint_pass": not iss,
        }

    def fn_check_sls(tid, d, u):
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
        b = u.int_in(d["builds"], 1, 100000)
        s = u.int_in(d["signed_b"], 0, 100000)
        p = u.int_in(d["pinned_src"], 0, 100000)
        l = u.int_in(d["slsa_lvl"], 0, 4)
        if any(v is None for v in (b, s, p, l)) or s > b or p > b:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, b)
        rp = rhe(p * 10000, b)
        out = {"task_id": tid, "status": "valid"}
        out["signed_bps"] = rs
        out["pinned_bps"] = rp
        out["slsa_pass"] = (s == b) and (p == b) and (l >= 3)
        return out

    def fn_check_soc(tid, d, u):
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
        c = u.int_in(d["controls"], 1, 5000)
        f = u.int_in(d["fresh_evd"], 0, 5000)
        s = u.int_in(d["stale_evd"], 0, 5000)
        m = u.int_in(d["max_age_d"], 1, 730)
        if any(v is None for v in (c, f, s, m)) or f + s > c:
            return u.inv(tid, "bad_input")
        gap = c - (f + s)
        rate = rhe(f * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["missing_evd"] = gap
        res["fresh_bps"] = rate
        res["audit_ready"] = (gap == 0) and (s == 0) and (m <= 365)
        return res

    CHECK_FNS = {
        "sec-security-txt-rfc9116": fn_check_stx,
        "sec-session-timeout-matrix": fn_check_ses,
        "sec-sigma-rule-schema-lint": fn_check_sgm,
        "sec-slsa-provenance-audit": fn_check_sls,
        "sec-soc2-evidence-matrix": fn_check_soc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "package-lock.json / pnpm-lock.yaml to tarball & hash audit": "sec-npm-lockfile-integrity",
  "OAuth 2.1 client config JSON to PKCE & redirect_uri audit": "sec-oauth-pkce-redirect-lint",
  "IdP sign-on policy JSON to MFA & session-lifetime compliance": "sec-okta-app-policy-audit",
  "OpenAPI 3.x YAML/JSON to unauthenticated endpoint audit": "sec-openapi-auth-coverage",
  "OSV-Scanner JSON + SLA policy to fixable upgrade queue": "sec-osv-scanner-triage",
  "PAM pwquality.conf & faillock.conf to CIS password audit": "sec-pam-pwquality-audit",
  "Database/log sample to unmasked Luhn-valid credit card scan": "sec-pci-pan-luhn-scan",
  "Source tree text scan to leaked PEM/OpenSSH private key report": "sec-pem-private-key-leak",
  "Security finding JSON table to CVSS vector & CWE validation": "sec-pentest-finding-cvss-map",
  "Python requirements.txt / uv.lock to hash-pin & index audit": "sec-pip-hash-pin-audit",
  "PostgreSQL role & GRANT DDL dump to least-privilege audit": "sec-postgres-grant-privilege",
  "Application regex catalog to catastrophic-backtracking audit": "sec-regex-redos-audit",
  "Redacted SAML 2.0 assertion XML to clock & signature audit": "sec-saml-assertion-claims",
  "CycloneDX/SPDX SBOM JSON to purl & CPE 2.3 format audit": "sec-sbom-cpe-purl-validate",
  "SCIM 2.0 provisioning config to TLS, token & schema audit": "sec-scim-bearer-scope-audit",
  "Well-known security.txt draft to RFC 9116 compliance lint": "sec-security-txt-rfc9116",
  "Web app auth settings JSON to idle/absolute session & CSRF audit": "sec-session-timeout-matrix",
  "Sigma SIEM detection YAML to condition AST & MITRE tag lint": "sec-sigma-rule-schema-lint",
  "SLSA v1.0 provenance JSON to builder & source commit check": "sec-slsa-provenance-audit",
  "SOC 2 CC6/CC7/CC8 evidence inventory to stale-proof report": "sec-soc2-evidence-matrix"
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
