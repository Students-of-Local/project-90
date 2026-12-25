#!/usr/bin/env python3
"""Deterministic renderer for sec-npm-lockfile-integrity."""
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

    def fn_render_npm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        pkgs = d["packages"]
        ahost = u.str_id(d["allowed_host"], 80)
        if type(pkgs) is not list or not pkgs or len(pkgs) > 25 or ahost is None:
            return u.inv(tid, "bad_input")
        ah_l = ahost.lower()
        http_p, foreign_p, weak_p = [], [], []
        for rec in pkgs:
            s = u.str_id(rec, 140)
            if s is None:
                return u.inv(tid, "bad_pkg")
            cols = s.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_pkg")
            nm, url, integ = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if not nm or not url:
                return u.inv(tid, "bad_pkg")
            ul = url.lower()
            if ul.startswith("http://"):
                http_p.append(nm)
                rest = ul[7:]
            elif ul.startswith("https://"):
                rest = ul[8:]
            else:
                return u.inv(tid, "bad_pkg")
            host = rest.split("/", 1)[0]
            if host != ah_l:
                foreign_p.append(nm)
            il = integ.lower()
            if not (il.startswith("sha512-") or il.startswith("sha384-")) or len(il) < 10:
                weak_p.append(nm)
        http_p = sorted(set(http_p))
        foreign_p = sorted(set(foreign_p))
        weak_p = sorted(set(weak_p))
        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(pkgs),
            "http_pkgs": http_p,
            "foreign_pkgs": foreign_p,
            "weak_hash_pkgs": weak_p,
            "clean_lock": not http_p and not foreign_p and not weak_p,
        }

    def fn_render_oau(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clients"], 1, 50000)
        pk = u.int_in(d["pkce_ok"], 0, 50000)
        wr = u.int_in(d["wild_redir"], 0, 50000)
        hr = u.int_in(d["http_redir"], 0, 50000)
        if None in (cl, pk, wr, hr) or pk > cl:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pk * 10000, cl)
        bad_r = wr + hr
        return {
            "task_id": tid,
            "status": "valid",
            "pkce_bps": pbps,
            "bad_redirs": bad_r,
            "compliant": pk == cl and bad_r == 0,
        }

    def fn_render_okt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["apps"], 1, 50000)
        mf = u.int_in(d["mfa_apps"], 0, 50000)
        sh = u.int_in(d["sess_hrs"], 1, 720)
        mh = u.int_in(d["max_hrs"], 1, 720)
        if None in (ap, mf, sh, mh) or mf > ap:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mf * 10000, ap)
        over = max(0, sh - mh)
        return {
            "task_id": tid,
            "status": "valid",
            "mfa_bps": mbps,
            "excess_hrs": over,
            "compliant": mf == ap and over == 0,
        }

    def fn_render_oap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        gsec = u.str_id(d["global_sec"], 40)
        eps = d["endpoints"]
        pub = d["public_allow"]
        if gsec is None or type(eps) is not list or not eps or len(eps) > 25 or type(pub) is not list or len(pub) > 25:
            return u.inv(tid, "bad_input")
        if any(u.str_id(p, 80) is None for p in pub):
            return u.inv(tid, "bad_input")
        pub_set = set(pub)
        METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
        unauth = []
        admin_open = []
        for rec in eps:
            s = u.str_id(rec, 100)
            if s is None:
                return u.inv(tid, "bad_ep")
            cols = s.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_ep")
            mth, pth, ov = cols[0].strip().upper(), cols[1].strip(), cols[2].strip()
            if mth not in METHODS or not pth.startswith("/") or not ov:
                return u.inv(tid, "bad_ep")
            eff = gsec if ov.lower() == "inherit" else ov
            if eff.lower() == "none":
                tag = f"{mth} {pth}"
                if pth.startswith("/admin"):
                    admin_open.append(tag)
                if pth not in pub_set:
                    unauth.append(tag)
        unauth = sorted(set(unauth))
        admin_open = sorted(set(admin_open))
        return {
            "task_id": tid,
            "status": "valid",
            "endpoint_count": len(eps),
            "unauth_endpoints": unauth,
            "admin_open": admin_open,
            "compliant": not unauth and not admin_open,
        }

    def fn_render_osv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["vulns"], 1, 100000)
        fx = u.int_in(d["fixable"], 0, 100000)
        cr = u.int_in(d["crit_cnt"], 0, 100000)
        sd = u.int_in(d["sla_days"], 1, 365)
        if None in (vl, fx, cr, sd) or fx > vl or cr > vl:
            return u.inv(tid, "bad_input")
        unfix = vl - fx
        fbps = u.div_he(fx * 10000, vl)
        return {
            "task_id": tid,
            "status": "valid",
            "unfixable": unfix,
            "fixable_bps": fbps,
            "urgent": cr > 0 and sd <= 14,
        }

    RENDER_FNS = {
        "sec-npm-lockfile-integrity": fn_render_npm,
        "sec-oauth-pkce-redirect-lint": fn_render_oau,
        "sec-okta-app-policy-audit": fn_render_okt,
        "sec-openapi-auth-coverage": fn_render_oap,
        "sec-osv-scanner-triage": fn_render_osv,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "pam_pwq": "sec-pam-pwquality-audit",
        "pci_pan": "sec-pci-pan-luhn-scan",
        "pem_key": "sec-pem-private-key-leak",
        "pen_cvs": "sec-pentest-finding-cvss-map",
        "pip_pin": "sec-pip-hash-pin-audit",
    }

    def fn_render_pam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf"], 220)
        if raw is None:
            return u.inv(tid, "bad_conf")
        kv = {}
        for seg in raw.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_conf")
            k, v = seg.split("=", 1)
            vs = v.strip()
            neg = vs.startswith("-")
            body = vs[1:] if neg else vs
            if not u.digits(body):
                return u.inv(tid, "bad_conf")
            kv[k.strip().lower()] = -int(body) if neg else int(body)
        if "minlen" not in kv or "deny" not in kv or "unlock_time" not in kv:
            return u.inv(tid, "bad_conf")
        ml = kv["minlen"]
        dn = kv["deny"]
        ut = kv["unlock_time"]
        mc = kv.get("minclass", 0)
        creds_ok = all(kv.get(ck, 0) <= -1 for ck in ("dcredit", "ucredit", "lcredit", "ocredit"))
        findings = []
        if ml < 14:
            findings.append("short_len")
        if mc < 4 and not creds_ok:
            findings.append("weak_class")
        if dn < 1 or dn > 5:
            findings.append("bad_deny")
        if 0 < ut < 900 or ut < 0:
            findings.append("short_lock")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "minlen": ml,
            "deny": dn,
            "findings": findings,
            "cis_pass": len(findings) == 0,
        }

    def fn_render_pan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["rows_scan"], 1, 10**9)
        lh = u.int_in(d["luhn_hits"], 0, 10**7)
        mk = u.int_in(d["masked_ok"], 0, 10**7)
        tk = u.int_in(d["token_ok"], 0, 10**7)
        if None in (rs, lh, mk, tk) or mk + tk > lh:
            return u.inv(tid, "bad_input")
        exposed = lh - mk - tk
        ppm = u.div_he(exposed * 1000000, rs)
        return {
            "task_id": tid,
            "status": "valid",
            "exposed_pans": exposed,
            "expose_ppm": ppm,
            "pci_clean": exposed == 0,
        }

    def fn_render_pem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        files = d["files"]
        if type(files) is not list or not files or len(files) > 25:
            return u.inv(tid, "bad_input")
        leaks = []
        enc_n = 0
        for rec in files:
            s = u.str_id(rec, 120)
            if s is None:
                return u.inv(tid, "bad_file")
            cols = s.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_file")
            pth, hdr, ef = cols[0].strip(), cols[1].strip().upper(), cols[2].strip().lower()
            if not pth or ef not in ("true", "false"):
                return u.inv(tid, "bad_file")
            is_priv = "PRIVATE KEY" in hdr
            if not is_priv:
                continue
            if ef == "true":
                enc_n += 1
            else:
                parts = []
                for seg in pth.replace("\\", "/").split("/"):
                    if not seg or seg == ".":
                        continue
                    if seg == "..":
                        if parts and parts[-1] != "..":
                            parts.pop()
                        else:
                            parts.append("..")
                    else:
                        parts.append(seg)
                norm_p = ("/" if pth.startswith("/") else "") + "/".join(parts)
                if not norm_p.startswith(("tests/", "fixtures/")):
                    leaks.append(pth)
        leaks = sorted(set(leaks))
        return {
            "task_id": tid,
            "status": "valid",
            "scanned_count": len(files),
            "live_leaks": leaks,
            "encrypted_count": enc_n,
            "repo_clean": len(leaks) == 0,
        }

    def fn_render_pen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["findings"], 1, 50000)
        mc = u.int_in(d["mapped_cwe"], 0, 50000)
        ch = u.int_in(d["crit_high"], 0, 50000)
        so = u.int_in(d["sla_open"], 0, 50000)
        if None in (fn, mc, ch, so) or mc > fn or ch > fn or so > fn:
            return u.inv(tid, "bad_input")
        unmap = fn - mc
        mbps = u.div_he(mc * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped_cwe": unmap,
            "mapped_bps": mbps,
            "ready_signoff": unmap == 0 and ch == 0 and so == 0,
        }

    def fn_render_pip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["req_pkgs"], 1, 100000)
        ho = u.int_in(d["hashed_ok"], 0, 100000)
        ci = u.int_in(d["custom_idx"], 0, 1000)
        up = u.int_in(d["unpinned"], 0, 100000)
        if None in (rp, ho, ci, up) or ho > rp or up > rp:
            return u.inv(tid, "bad_input")
        unh = rp - ho
        hbps = u.div_he(ho * 10000, rp)
        return {
            "task_id": tid,
            "status": "valid",
            "unhashed_pkgs": unh,
            "hash_bps": hbps,
            "compliant": unh == 0 and ci == 0 and up == 0,
        }

    RENDER_FNS = {
        "sec-pam-pwquality-audit": fn_render_pam,
        "sec-pci-pan-luhn-scan": fn_render_pan,
        "sec-pem-private-key-leak": fn_render_pem,
        "sec-pentest-finding-cvss-map": fn_render_pen,
        "sec-pip-hash-pin-audit": fn_render_pip,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pg_grt": "sec-postgres-grant-privilege",
        "rgx_rds": "sec-regex-redos-audit",
        "sml_clm": "sec-saml-assertion-claims",
        "sbm_prl": "sec-sbom-cpe-purl-validate",
        "scm_tok": "sec-scim-bearer-scope-audit",
    }

    def fn_render_pgg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rl = u.int_in(d["roles"], 1, 50000)
        sr = u.int_in(d["super_r"], 0, 50000)
        pw = u.int_in(d["pub_writes"], 0, 50000)
        ms = u.int_in(d["max_super"], 0, 1000)
        if None in (rl, sr, pw, ms) or sr > rl:
            return u.inv(tid, "bad_input")
        ex = max(0, sr - ms)
        sbps = u.div_he(sr * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "super_bps": sbps,
            "excess_super": ex,
            "least_priv": ex == 0 and pw == 0,
        }

    def fn_render_rgx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        pats = d["patterns"]
        if type(pats) is not list or not pats or len(pats) > 20:
            return u.inv(tid, "bad_input")
        risky = []
        findings = set()
        for rec in pats:
            s = u.str_id(rec, 100)
            if s is None or "|" not in s:
                return u.inv(tid, "bad_pat")
            nm, rx = s.split("|", 1)
            nm = nm.strip()
            if not nm or not rx:
                return u.inv(tid, "bad_pat")
            hit = False
            if ".*.*" in rx or ".+.+" in rx:
                findings.add("adj_wild")
                hit = True
            # Parse parenthesized groups for nested quantifiers or overlapping alternations
            stk = []
            esc = False
            in_cc = False
            i, n = 0, len(rx)
            while i < n:
                c = rx[i]
                if esc:
                    esc = False
                    i += 1
                    continue
                if c == "\\":
                    esc = True
                    i += 1
                    continue
                if in_cc:
                    if c == "]":
                        in_cc = False
                    i += 1
                    continue
                if c == "[":
                    in_cc = True
                elif c == "(":
                    stk.append(i)
                elif c == ")" and stk:
                    st_i = stk.pop()
                    body = rx[st_i + 1:i]
                    nxt = rx[i + 1] if i + 1 < n else ""
                    if nxt in ("+", "*", "{"):
                        if "+" in body or "*" in body:
                            findings.add("nested_quant")
                            hit = True
                        if "|" in body:
                            alts = [a for a in body.split("|") if a]
                            for a_i in range(len(alts)):
                                for b_i in range(a_i + 1, len(alts)):
                                    if alts[a_i].startswith(alts[b_i]) or alts[b_i].startswith(alts[a_i]):
                                        findings.add("overlap_alt")
                                        hit = True
                i += 1
            if hit:
                risky.append(nm)
        risky = sorted(set(risky))
        fl = sorted(findings)
        return {
            "task_id": tid,
            "status": "valid",
            "pattern_count": len(pats),
            "risky_patterns": risky,
            "findings": fl,
            "safe_catalog": not risky,
        }

    def fn_render_sml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        xml = u.str_id(d["xml"], 240)
        now = u.parse_date(d["now_date"])
        aud_exp = u.str_id(d["expected_aud"], 80)
        if xml is None or now is None or aud_exp is None or "<Assertion>" not in xml:
            return u.inv(tid, "bad_input")

        def tag_v(src, t):
            a = src.find(f"<{t}>")
            if a == -1:
                return ""
            b = src.find(f"</{t}>", a + len(t) + 2)
            return src[a + len(t) + 2:b].strip() if b != -1 else ""

        def attr_v(src, k):
            tok = k + "="
            a = src.find(tok)
            if a == -1:
                return ""
            p = a + len(tok)
            if p >= len(src) or src[p] not in "'\"":
                return ""
            q = src[p]
            e = src.find(q, p + 1)
            return src[p + 1:e].strip() if e != -1 else ""

        sig = tag_v(xml, "SignatureValue")
        aud = tag_v(xml, "Audience")
        nb = u.parse_date(attr_v(xml, "NotBefore"))
        na = u.parse_date(attr_v(xml, "NotOnOrAfter"))
        if nb is None or na is None:
            return u.inv(tid, "bad_xml")
        findings = []
        if not sig:
            findings.append("no_sig")
        if nb >= na:
            findings.append("bad_window")
        elif now < nb:
            findings.append("not_yet")
        elif now >= na:
            findings.append("expired")
        if aud != aud_exp:
            findings.append("bad_aud")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "signed": bool(sig),
            "audience_ok": aud == aud_exp,
            "findings": findings,
            "valid_assertion": len(findings) == 0,
        }

    def fn_render_sbm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cp = u.int_in(d["comps"], 1, 200000)
        po = u.int_in(d["purl_ok"], 0, 200000)
        co = u.int_in(d["cpe_ok"], 0, 200000)
        dp = u.int_in(d["dup_comps"], 0, 200000)
        if None in (cp, po, co, dp) or po > cp or co > cp or dp > cp:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(po * 10000, cp)
        cbps = u.div_he(co * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "purl_bps": pbps,
            "cpe_bps": cbps,
            "sbom_valid": po == cp and co == cp and dp == 0,
        }

    def fn_render_scm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ep = u.int_in(d["eps_cnt"], 1, 5000)
        tl = u.int_in(d["tls_eps"], 0, 5000)
        st = u.int_in(d["scoped_tok"], 0, 5000)
        rd = u.int_in(d["rot_days"], 1, 3650)
        if None in (ep, tl, st, rd) or tl > ep or st > ep:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tl * 10000, ep)
        sbps = u.div_he(st * 10000, ep)
        return {
            "task_id": tid,
            "status": "valid",
            "tls_bps": tbps,
            "scoped_bps": sbps,
            "compliant": tl == ep and st == ep and rd <= 90,
        }

    RENDER_FNS = {
        "sec-postgres-grant-privilege": fn_render_pgg,
        "sec-regex-redos-audit": fn_render_rgx,
        "sec-saml-assertion-claims": fn_render_sml,
        "sec-sbom-cpe-purl-validate": fn_render_sbm,
        "sec-scim-bearer-scope-audit": fn_render_scm,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sec_txt": "sec-security-txt-rfc9116",
        "ses_tmo": "sec-session-timeout-matrix",
        "sgm_lnt": "sec-sigma-rule-schema-lint",
        "sls_prv": "sec-slsa-provenance-audit",
        "soc_evd": "sec-soc2-evidence-matrix",
    }

    def fn_render_stx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fo = u.int_in(d["fields_ok"], 0, 50)
        rf = u.int_in(d["req_fields"], 1, 50)
        ed = u.int_in(d["exp_days"], 0, 1000)
        pg = u.int_in(d["pgp_sigs"], 0, 20)
        if None in (fo, rf, ed, pg) or fo > rf:
            return u.inv(tid, "bad_input")
        missing = rf - fo
        cbps = u.div_he(fo * 10000, rf)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_fields": missing,
            "cov_bps": cbps,
            "rfc_pass": missing == 0 and 1 <= ed <= 365 and pg >= 1,
        }

    def fn_render_ses(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        im = u.int_in(d["idle_min"], 1, 10080)
        am = u.int_in(d["abs_min"], 1, 43200)
        ce = u.int_in(d["csrf_eps"], 0, 50000)
        te = u.int_in(d["total_eps"], 1, 50000)
        if None in (im, am, ce, te) or ce > te or im > am:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ce * 10000, te)
        idle_ov = max(0, im - 30)
        return {
            "task_id": tid,
            "status": "valid",
            "csrf_bps": cbps,
            "idle_excess": idle_ov,
            "compliant": idle_ov == 0 and am <= 480 and ce == te,
        }

    def fn_render_sgm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["rule"], 240)
        if raw is None:
            return u.inv(tid, "bad_rule")
        kv = {}
        for seg in raw.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_rule")
            k, v = seg.split("=", 1)
            kv[k.strip().lower()] = v.strip()
        rid = kv.get("id", "")
        title = kv.get("title", "")
        lvl = kv.get("level", "").lower()
        sels = {x.strip() for x in kv.get("selections", "").split(",") if x.strip()}
        cond = kv.get("condition", "")
        if not rid or not title or not sels or not cond:
            return u.inv(tid, "bad_rule")
        findings = []
        if lvl not in ("informational", "low", "medium", "high", "critical"):
            findings.append("bad_level")
        # Tokenize condition and check paren balance + selection refs
        ctoks = cond.replace("(", " ( ").replace(")", " ) ").split()
        dep = 0
        bad_ast = False
        undef = False
        OPS = {"and", "or", "not", "(", ")"}
        for tk in ctoks:
            if tk == "(":
                dep += 1
            elif tk == ")":
                dep -= 1
                if dep < 0:
                    bad_ast = True
            elif tk.lower() not in OPS:
                if tk not in sels:
                    undef = True
        if dep != 0 or bad_ast:
            findings.append("bad_ast")
        if undef:
            findings.append("undef_sel")
        tags = [t.strip().lower() for t in kv.get("tags", "").split(",") if t.strip()]
        has_tech = False
        bad_tag = False
        for tg in tags:
            if not tg.startswith("attack."):
                bad_tag = True
            else:
                rest = tg[7:]
                if rest.startswith("t") and len(rest) >= 5 and u.digits(rest[1:5]):
                    has_tech = True
        if bad_tag or not has_tech:
            findings.append("bad_mitre")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "rule_id": rid,
            "findings": findings,
            "lint_pass": len(findings) == 0,
        }

    def fn_render_sls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["builds"], 1, 100000)
        sb = u.int_in(d["signed_b"], 0, 100000)
        ps = u.int_in(d["pinned_src"], 0, 100000)
        lv = u.int_in(d["slsa_lvl"], 0, 4)
        if None in (bd, sb, ps, lv) or sb > bd or ps > bd:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sb * 10000, bd)
        pbps = u.div_he(ps * 10000, bd)
        return {
            "task_id": tid,
            "status": "valid",
            "signed_bps": sbps,
            "pinned_bps": pbps,
            "slsa_pass": sb == bd and ps == bd and lv >= 3,
        }

    def fn_render_soc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["controls"], 1, 5000)
        fe = u.int_in(d["fresh_evd"], 0, 5000)
        se = u.int_in(d["stale_evd"], 0, 5000)
        ma = u.int_in(d["max_age_d"], 1, 730)
        if None in (ct, fe, se, ma) or fe + se > ct:
            return u.inv(tid, "bad_input")
        miss_ev = ct - fe - se
        fbps = u.div_he(fe * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_evd": miss_ev,
            "fresh_bps": fbps,
            "audit_ready": miss_ev == 0 and se == 0 and ma <= 365,
        }

    RENDER_FNS = {
        "sec-security-txt-rfc9116": fn_render_stx,
        "sec-session-timeout-matrix": fn_render_ses,
        "sec-sigma-rule-schema-lint": fn_render_sgm,
        "sec-slsa-provenance-audit": fn_render_sls,
        "sec-soc2-evidence-matrix": fn_render_soc,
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
