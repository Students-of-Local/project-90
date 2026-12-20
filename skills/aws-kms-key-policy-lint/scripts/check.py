#!/usr/bin/env python3
"""Clean-room independent verifier for aws-kms-key-policy-lint."""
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
  "aws-kms-key-policy-lint": "aws-kms-key-policy-lint",
  "container-trivy-cve-waiver": "container-trivy-cve-waiver",
  "cors-config-wildcard-audit": "cors-config-wildcard-audit",
  "leg-ai-act-risk-tier-audit": "leg-ai-act-risk-tier-audit",
  "leg-ai-dataset-license-audit": "leg-ai-dataset-license-audit",
  "leg-ai-vendor-zdr-risk-audit": "leg-ai-vendor-zdr-risk-audit",
  "leg-airgap-restore-test-verify": "leg-airgap-restore-test-verify",
  "leg-api-copyright-rate-scrape": "leg-api-copyright-rate-scrape",
  "leg-api-gateway-mtls-sla": "leg-api-gateway-mtls-sla",
  "leg-bcdr-annual-test-audit": "leg-bcdr-annual-test-audit",
  "leg-binary-license-embed-audit": "leg-binary-license-embed-audit",
  "leg-biometric-bipa-lit-hold": "leg-biometric-bipa-lit-hold",
  "leg-board-packet-drm-expiry-qa": "leg-board-packet-drm-expiry-qa",
  "leg-board-portal-acl-segregate": "leg-board-portal-acl-segregate",
  "leg-brand-typosquat-dns-triage": "leg-brand-typosquat-dns-triage",
  "leg-breach-litigation-hold-map": "leg-breach-litigation-hold-map",
  "leg-breach-notice-clock-harmonize": "leg-breach-notice-clock-harmonize",
  "leg-browser-storage-tracker": "leg-browser-storage-tracker",
  "leg-bug-bounty-policy-terms": "leg-bug-bounty-policy-terms",
  "leg-byok-cmk-kms-sla-extract": "leg-byok-cmk-kms-sla-extract"
}
REQ_FIELDS = {
  "aws-kms-key-policy-lint": [
    "admin_cnt",
    "wild_stmts",
    "root_stmts",
    "rot_days"
  ],
  "container-trivy-cve-waiver": [
    "crit_cnt",
    "waived_cnt",
    "exp_cnt",
    "fix_cnt"
  ],
  "cors-config-wildcard-audit": [
    "cors_cfg"
  ],
  "leg-ai-act-risk-tier-audit": [
    "annex_hits",
    "docs_done",
    "docs_req",
    "prohib_cnt"
  ],
  "leg-ai-dataset-license-audit": [
    "src_cnt",
    "comm_ok",
    "optout_cnt",
    "attrib_cnt"
  ],
  "leg-ai-vendor-zdr-risk-audit": [
    "ret_days",
    "train_opt",
    "iso_tier",
    "audit_mo"
  ],
  "leg-airgap-restore-test-verify": [
    "rpo_min",
    "rpo_sla",
    "rto_min",
    "rto_sla",
    "hash_fail"
  ],
  "leg-api-copyright-rate-scrape": [
    "req_min",
    "rate_cap",
    "rob_hits",
    "err_429"
  ],
  "leg-api-gateway-mtls-sla": [
    "tls_ver",
    "tok_min",
    "hmac_bits",
    "mtls_ep"
  ],
  "leg-bcdr-annual-test-audit": [
    "gap_days",
    "sla_days",
    "open_find",
    "crit_find"
  ],
  "leg-binary-license-embed-audit": [
    "sym_dump"
  ],
  "leg-biometric-bipa-lit-hold": [
    "hold_notice",
    "cron_spec"
  ],
  "leg-board-packet-drm-expiry-qa": [
    "docs_sent",
    "wmark_cnt",
    "exp_hrs",
    "wipe_cnt"
  ],
  "leg-board-portal-acl-segregate": [
    "users_cnt",
    "comm_cnt",
    "x_grants",
    "stale_usr"
  ],
  "leg-brand-typosquat-dns-triage": [
    "edit_dist",
    "mx_cnt",
    "tls_cnt",
    "age_days"
  ],
  "leg-breach-litigation-hold-map": [
    "aff_hosts",
    "siem_days",
    "hold_days",
    "ext_logs"
  ],
  "leg-breach-notice-clock-harmonize": [
    "msa_hrs",
    "dpa_hrs",
    "sla_hrs",
    "elap_hrs"
  ],
  "leg-browser-storage-tracker": [
    "tot_keys",
    "decl_keys",
    "idb_keys",
    "pii_hits"
  ],
  "leg-bug-bounty-policy-terms": [
    "scope_cnt",
    "ack_hrs",
    "triage_d",
    "max_usd"
  ],
  "leg-byok-cmk-kms-sla-extract": [
    "rot_days",
    "rev_min",
    "key_bits",
    "hsm_lvl"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "aws-kms-key-policy-lint": [
    "admin_cnt",
    "root_stmts",
    "rot_days",
    "wild_stmts"
  ],
  "container-trivy-cve-waiver": [
    "crit_cnt",
    "exp_cnt",
    "fix_cnt",
    "waived_cnt"
  ],
  "cors-config-wildcard-audit": [
    "cors_cfg"
  ],
  "leg-ai-act-risk-tier-audit": [
    "annex_hits",
    "docs_done",
    "docs_req",
    "prohib_cnt"
  ],
  "leg-ai-dataset-license-audit": [
    "attrib_cnt",
    "comm_ok",
    "optout_cnt",
    "src_cnt"
  ],
  "leg-ai-vendor-zdr-risk-audit": [
    "audit_mo",
    "iso_tier",
    "ret_days",
    "train_opt"
  ],
  "leg-airgap-restore-test-verify": [
    "hash_fail",
    "rpo_min",
    "rpo_sla",
    "rto_min",
    "rto_sla"
  ],
  "leg-api-copyright-rate-scrape": [
    "err_429",
    "rate_cap",
    "req_min",
    "rob_hits"
  ],
  "leg-api-gateway-mtls-sla": [
    "hmac_bits",
    "mtls_ep",
    "tls_ver",
    "tok_min"
  ],
  "leg-bcdr-annual-test-audit": [
    "crit_find",
    "gap_days",
    "open_find",
    "sla_days"
  ],
  "leg-binary-license-embed-audit": [
    "sym_dump"
  ],
  "leg-biometric-bipa-lit-hold": [
    "cron_spec",
    "hold_notice"
  ],
  "leg-board-packet-drm-expiry-qa": [
    "docs_sent",
    "exp_hrs",
    "wipe_cnt",
    "wmark_cnt"
  ],
  "leg-board-portal-acl-segregate": [
    "comm_cnt",
    "stale_usr",
    "users_cnt",
    "x_grants"
  ],
  "leg-brand-typosquat-dns-triage": [
    "age_days",
    "edit_dist",
    "mx_cnt",
    "tls_cnt"
  ],
  "leg-breach-litigation-hold-map": [
    "aff_hosts",
    "ext_logs",
    "hold_days",
    "siem_days"
  ],
  "leg-breach-notice-clock-harmonize": [
    "dpa_hrs",
    "elap_hrs",
    "msa_hrs",
    "sla_hrs"
  ],
  "leg-browser-storage-tracker": [
    "decl_keys",
    "idb_keys",
    "pii_hits",
    "tot_keys"
  ],
  "leg-bug-bounty-policy-terms": [
    "ack_hrs",
    "max_usd",
    "scope_cnt",
    "triage_d"
  ],
  "leg-byok-cmk-kms-sla-extract": [
    "hsm_lvl",
    "key_bits",
    "rev_min",
    "rot_days"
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
        "kms_pol": "aws-kms-key-policy-lint",
        "trv_wvr": "container-trivy-cve-waiver",
        "cors_aud": "cors-config-wildcard-audit",
        "ai_risk": "leg-ai-act-risk-tier-audit",
        "ds_lic": "leg-ai-dataset-license-audit",
    }

    def fn_check_kms_pol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["admin_cnt"], 0, 500)
        w = u.int_in(d["wild_stmts"], 0, 500)
        r = u.int_in(d["root_stmts"], 0, 50)
        t = u.int_in(d["rot_days"], 1, 3650)
        if any(v is None for v in (a, w, r, t)):
            return u.inv(tid, "bad_input")
        lk = (a + r) == 0
        lp = w == 0
        rok = t < 366
        ok = (not lk) and lp and rok
        return {
            "task_id": tid,
            "status": "valid",
            "lockout_risk": lk,
            "least_priv": lp,
            "rot_ok": rok,
            "compliant": ok,
        }

    def fn_check_trv_wvr(tid, d, u):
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
        c = u.int_in(d["crit_cnt"], 0, 10000)
        w = u.int_in(d["waived_cnt"], 0, 10000)
        e = u.int_in(d["exp_cnt"], 0, 10000)
        f = u.int_in(d["fix_cnt"], 0, 10000)
        if any(x is None for x in (c, w, e, f)):
            return u.inv(tid, "bad_input")
        if w > c or e > w or f > c:
            return u.inv(tid, "bad_input")
        aw = w - e
        rem = c - aw
        bps = 0 if c == 0 else rhe(f * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "active_waived": aw,
            "unwaived": rem,
            "fix_bps": bps,
            "block_rel": rem != 0,
        }

    def fn_check_cors_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["cors_cfg"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        cfg = {}
        for item in body.split(";"):
            rec = item.strip()
            pos = rec.find("=")
            if not rec or pos <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = rec[:pos].strip().lower(), rec[pos + 1:].strip()
            if not kk or not vv or kk in cfg:
                return u.inv(tid, "bad_input")
            cfg[kk] = vv
        if set(cfg) != {"origins", "methods", "credentials", "max_age"}:
            return u.inv(tid, "bad_input")
        o_list = []
        for tok in cfg["origins"].split(","):
            o = tok.strip()
            if not o or any(c.isspace() for c in o):
                return u.inv(tid, "bad_input")
            o_list.append(o)
        verbs = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "*")
        for tok in cfg["methods"].split(","):
            if tok.strip().upper() not in verbs:
                return u.inv(tid, "bad_input")
        c_val = cfg["credentials"].lower()
        if c_val not in ("true", "false") or not u.digits(cfg["max_age"]):
            return u.inv(tid, "bad_input")
        age = int(cfg["max_age"])
        if age > 864000:
            return u.inv(tid, "bad_input")
        wild = any(o == "*" for o in o_list)
        cred_on = c_val == "true"
        ex = age - 86400 if age > 86400 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "origin_cnt": len(o_list),
            "has_wildcard": wild,
            "crit_vuln": wild and cred_on,
            "age_excess": ex,
            "cors_ok": (not wild) and (age <= 86400),
        }

    def fn_check_ai_risk(tid, d, u):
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
        h = u.int_in(d["annex_hits"], 0, 50)
        dn = u.int_in(d["docs_done"], 0, 200)
        rq = u.int_in(d["docs_req"], 1, 200)
        pr = u.int_in(d["prohib_cnt"], 0, 20)
        if any(v is None for v in (h, dn, rq, pr)) or dn > rq:
            return u.inv(tid, "bad_input")
        gp = rq - dn
        pct = rhe(dn * 10000, rq)
        is_hr = h >= 1
        is_blk = True if pr >= 1 else (is_hr and gp >= 1)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_gap": gp,
            "doc_bps": pct,
            "high_risk": is_hr,
            "blocked": is_blk,
        }

    def fn_check_ds_lic(tid, d, u):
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
        s = u.int_in(d["src_cnt"], 1, 10000)
        c = u.int_in(d["comm_ok"], 0, 10000)
        o = u.int_in(d["optout_cnt"], 0, 10000)
        a = u.int_in(d["attrib_cnt"], 0, 10000)
        if any(x is None for x in (s, c, o, a)):
            return u.inv(tid, "bad_input")
        if c > s or o > s or a > s:
            return u.inv(tid, "bad_input")
        bad_c = s - c
        good = c - o if c > o else 0
        bps = rhe(good * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "non_comm": bad_c,
            "clean_cnt": good,
            "clean_bps": bps,
            "train_ok": (bad_c + o) == 0,
        }

    CHECK_FNS = {
        "aws-kms-key-policy-lint": fn_check_kms_pol,
        "container-trivy-cve-waiver": fn_check_trv_wvr,
        "cors-config-wildcard-audit": fn_check_cors_aud,
        "leg-ai-act-risk-tier-audit": fn_check_ai_risk,
        "leg-ai-dataset-license-audit": fn_check_ds_lic,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "zdr_aud": "leg-ai-vendor-zdr-risk-audit",
        "ag_rst": "leg-airgap-restore-test-verify",
        "scr_lim": "leg-api-copyright-rate-scrape",
        "gw_mtls": "leg-api-gateway-mtls-sla",
        "bcdr_tst": "leg-bcdr-annual-test-audit",
    }

    def fn_check_zdr_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ret_days"], 0, 3650)
        t = u.int_in(d["train_opt"], 0, 100)
        i = u.int_in(d["iso_tier"], 1, 4)
        m = u.int_in(d["audit_mo"], 1, 60)
        if any(x is None for x in (r, t, i, m)):
            return u.inv(tid, "bad_input")
        zm = (r + t) == 0
        io = i > 2
        co = m < 13
        return {
            "task_id": tid,
            "status": "valid",
            "zdr_met": zm,
            "iso_ok": io,
            "cadence_ok": co,
            "vendor_ok": zm and io and co,
        }

    def fn_check_ag_rst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["rpo_min"], 0, 100000)
        b = u.int_in(d["rpo_sla"], 1, 100000)
        c = u.int_in(d["rto_min"], 0, 100000)
        e = u.int_in(d["rto_sla"], 1, 100000)
        h = u.int_in(d["hash_fail"], 0, 10000)
        if any(v is None for v in (a, b, c, e, h)):
            return u.inv(tid, "bad_input")
        d1 = a - b if a > b else 0
        d2 = c - e if c > e else 0
        ok = (d1 + d2 + h) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "rpo_over": d1,
            "rto_over": d2,
            "drill_pass": ok,
        }

    def fn_check_scr_lim(tid, d, u):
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
        q = u.int_in(d["req_min"], 0, 10**7)
        c = u.int_in(d["rate_cap"], 1, 10**6)
        r = u.int_in(d["rob_hits"], 0, 10**6)
        e = u.int_in(d["err_429"], 0, 10**6)
        if any(x is None for x in (q, c, r, e)):
            return u.inv(tid, "bad_input")
        ov = q - c if q > c else 0
        rt = rhe(q * 10000, c)
        tk = (ov + r) > 0
        return {
            "task_id": tid,
            "status": "valid",
            "excess_req": ov,
            "ratio_bps": rt,
            "takedown": tk,
        }

    def fn_check_gw_mtls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["tls_ver"], 10, 15)
        m = u.int_in(d["tok_min"], 1, 1440)
        b = u.int_in(d["hmac_bits"], 64, 512)
        p = u.int_in(d["mtls_ep"], 0, 500)
        if any(x is None for x in (v, m, b, p)):
            return u.inv(tid, "bad_input")
        v_ok = v > 11
        m_ok = m < 61
        b_ok = b > 255
        all_ok = v_ok and m_ok and b_ok and (p >= 1)
        return {
            "task_id": tid,
            "status": "valid",
            "tls_ok": v_ok,
            "tok_ok": m_ok,
            "hmac_ok": b_ok,
            "sla_pass": all_ok,
        }

    def fn_check_bcdr_tst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gap_days"], 0, 3650)
        s = u.int_in(d["sla_days"], 30, 730)
        o = u.int_in(d["open_find"], 0, 500)
        c = u.int_in(d["crit_find"], 0, 500)
        if any(x is None for x in (g, s, o, c)) or c > o:
            return u.inv(tid, "bad_input")
        late = g - s if g > s else 0
        on_t = late == 0
        return {
            "task_id": tid,
            "status": "valid",
            "overdue_d": late,
            "cadence_ok": on_t,
            "audit_pass": (late + c) == 0,
        }

    CHECK_FNS = {
        "leg-ai-vendor-zdr-risk-audit": fn_check_zdr_aud,
        "leg-airgap-restore-test-verify": fn_check_ag_rst,
        "leg-api-copyright-rate-scrape": fn_check_scr_lim,
        "leg-api-gateway-mtls-sla": fn_check_gw_mtls,
        "leg-bcdr-annual-test-audit": fn_check_bcdr_tst,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "bin_lic": "leg-binary-license-embed-audit",
        "bipa_hld": "leg-biometric-bipa-lit-hold",
        "brd_drm": "leg-board-packet-drm-expiry-qa",
        "brd_acl": "leg-board-portal-acl-segregate",
        "typo_dns": "leg-brand-typosquat-dns-triage",
    }

    def fn_check_bin_lic(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["sym_dump"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        items = [p.strip() for p in body.split(";")]
        if len(items) < 1 or len(items) > 40:
            return u.inv(tid, "bad_input")
        allowed = ("MIT", "Apache-2.0", "BSD-3-Clause", "ISC", "GPL-3.0", "LGPL-2.1", "AGPL-3.0", "UNKNOWN")
        c_set = ("GPL-3.0", "LGPL-2.1", "AGPL-3.0")
        libs = {}
        for it in items:
            if not it:
                return u.inv(tid, "bad_input")
            bits = it.split("|")
            if len(bits) != 3:
                return u.inv(tid, "bad_input")
            row = {}
            for b in bits:
                idx = b.find("=")
                if idx <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = b[:idx].strip(), b[idx + 1:].strip()
                if not kk or not vv or kk in row:
                    return u.inv(tid, "bad_input")
                row[kk] = vv
            if set(row) != {"lib", "lic", "notice"}:
                return u.inv(tid, "bad_input")
            nm, spdx, has_n = row["lib"], row["lic"], row["notice"]
            if len(nm) > 64 or nm in libs or any(not (c.isalnum() or c in "_.-") for c in nm):
                return u.inv(tid, "bad_input")
            if spdx not in allowed or has_n not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            libs[nm] = (spdx, has_n)
        cl = sorted(k for k, v in libs.items() if v[0] in c_set)
        uk = sorted(k for k, v in libs.items() if v[0] == "UNKNOWN")
        mn = sorted(k for k, v in libs.items() if v[1] == "no")
        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(libs),
            "copyleft_libs": cl,
            "unknown_libs": uk,
            "missing_notice_libs": mn,
            "ship_ok": len(cl) + len(uk) + len(mn) == 0,
        }

    def fn_check_bipa_hld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        def _clean(v):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return None
            t = v.strip()
            if len(t) < 1 or len(t) > 2000:
                return None
            for ch in t:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return t
        h_s = _clean(d["hold_notice"])
        c_s = _clean(d["cron_spec"])
        if h_s is None or c_s is None:
            return u.inv(tid, "bad_input")
        h_map = {}
        for p in h_s.split(";"):
            ent = p.strip()
            idx = ent.find("=")
            if not ent or idx <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = ent[:idx].strip(), ent[idx + 1:].strip()
            if not kk or not vv or kk in h_map:
                return u.inv(tid, "bad_input")
            h_map[kk] = vv
        if set(h_map) != {"case", "datasets", "hold_until"}:
            return u.inv(tid, "bad_input")
        if len(h_map["case"]) > 40 or any(not (c.isalnum() or c in "_-") for c in h_map["case"]):
            return u.inv(tid, "bad_input")
        if u.parse_date(h_map["hold_until"]) is None:
            return u.inv(tid, "bad_input")
        held = set()
        for item in h_map["datasets"].split(","):
            ds = item.strip()
            if not ds or len(ds) > 40 or any(not (c.isalnum() or c in "_-") for c in ds):
                return u.inv(tid, "bad_input")
            held.add(ds)
        if not held:
            return u.inv(tid, "bad_input")
        jobs = [p.strip() for p in c_s.split(";")]
        if len(jobs) < 1 or len(jobs) > 20:
            return u.inv(tid, "bad_input")
        j_names = set()
        hit_n = 0
        need_ov = []
        risk_n = 0
        for j in jobs:
            if not j:
                return u.inv(tid, "bad_input")
            bits = j.split("|")
            if len(bits) != 4:
                return u.inv(tid, "bad_input")
            row = {}
            for b in bits:
                idx = b.find("=")
                if idx <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = b[:idx].strip(), b[idx + 1:].strip()
                if not kk or not vv or kk in row:
                    return u.inv(tid, "bad_input")
                row[kk] = vv
            if set(row) != {"job", "dataset", "purge_after_days", "override"}:
                return u.inv(tid, "bad_input")
            jn, ds, pd_t, ov = row["job"], row["dataset"], row["purge_after_days"], row["override"]
            if len(jn) > 40 or jn in j_names or any(not (c.isalnum() or c in "_-") for c in jn):
                return u.inv(tid, "bad_input")
            if len(ds) > 40 or any(not (c.isalnum() or c in "_-") for c in ds):
                return u.inv(tid, "bad_input")
            if not u.digits(pd_t) or ov not in ("true", "false"):
                return u.inv(tid, "bad_input")
            days = int(pd_t)
            if days < 1 or days > 3650:
                return u.inv(tid, "bad_input")
            j_names.add(jn)
            if ds in held:
                hit_n += 1
                if ov == "false":
                    need_ov.append(jn)
                    if days < 91:
                        risk_n += 1
        need_ov.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "covered_cnt": hit_n,
            "override_req_jobs": need_ov,
            "high_risk_cnt": risk_n,
            "hold_safe": not need_ov,
        }

    def fn_check_brd_drm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["docs_sent"], 1, 5000)
        w = u.int_in(d["wmark_cnt"], 0, 5000)
        h = u.int_in(d["exp_hrs"], 1, 720)
        p = u.int_in(d["wipe_cnt"], 0, 5000)
        if any(x is None for x in (s, w, h, p)) or w > s or p > s:
            return u.inv(tid, "bad_input")
        miss_w = s - w
        hr_ok = h < 73
        all_w = (s - p) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "unmarked": miss_w,
            "exp_ok": hr_ok,
            "drm_pass": (miss_w == 0) and hr_ok and all_w,
        }

    def fn_check_brd_acl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        usr = u.int_in(d["users_cnt"], 1, 2000)
        com = u.int_in(d["comm_cnt"], 1, 100)
        xg = u.int_in(d["x_grants"], 0, 5000)
        st = u.int_in(d["stale_usr"], 0, 2000)
        if any(v is None for v in (usr, com, xg, st)) or st > usr:
            return u.inv(tid, "bad_input")
        live = usr - st
        iso = xg == 0
        return {
            "task_id": tid,
            "status": "valid",
            "active_usr": live,
            "seg_ok": iso,
            "acl_pass": (xg + st) == 0,
        }

    def fn_check_typo_dns(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["edit_dist"], 1, 20)
        m = u.int_in(d["mx_cnt"], 0, 50)
        t = u.int_in(d["tls_cnt"], 0, 50)
        a = u.int_in(d["age_days"], 0, 10000)
        if any(x is None for x in (e, m, t, a)):
            return u.inv(tid, "bad_input")
        sc = 4
        if e < 3:
            sc += 6
        if m >= 1:
            sc += 6
        if t >= 1:
            sc += 4
        if a < 31:
            sc += 5
        return {
            "task_id": tid,
            "status": "valid",
            "risk_pts": sc,
            "high_phish": sc > 14,
            "active_mail": m >= 1,
        }

    CHECK_FNS = {
        "leg-binary-license-embed-audit": fn_check_bin_lic,
        "leg-biometric-bipa-lit-hold": fn_check_bipa_hld,
        "leg-board-packet-drm-expiry-qa": fn_check_brd_drm,
        "leg-board-portal-acl-segregate": fn_check_brd_acl,
        "leg-brand-typosquat-dns-triage": fn_check_typo_dns,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "brch_hld": "leg-breach-litigation-hold-map",
        "brch_clk": "leg-breach-notice-clock-harmonize",
        "brw_trk": "leg-browser-storage-tracker",
        "bb_pol": "leg-bug-bounty-policy-terms",
        "byok_sla": "leg-byok-cmk-kms-sla-extract",
    }

    def fn_check_brch_hld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["aff_hosts"], 1, 100000)
        s = u.int_in(d["siem_days"], 1, 3650)
        h = u.int_in(d["hold_days"], 1, 3650)
        e = u.int_in(d["ext_logs"], 0, 100000)
        if any(x is None for x in (a, s, h, e)) or e > a:
            return u.inv(tid, "bad_input")
        gp = h - s if h > s else 0
        un = a - e
        return {
            "task_id": tid,
            "status": "valid",
            "gap_days": gp,
            "uncov_hosts": un,
            "export_req": (gp + un) > 0,
        }

    def fn_check_brch_clk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["msa_hrs"], 1, 720)
        p = u.int_in(d["dpa_hrs"], 1, 720)
        s = u.int_in(d["sla_hrs"], 1, 720)
        e = u.int_in(d["elap_hrs"], 0, 1000)
        if any(v is None for v in (m, p, s, e)):
            return u.inv(tid, "bad_input")
        b = m if m <= p else p
        if s < b:
            b = s
        left = b - e if b > e else 0
        return {
            "task_id": tid,
            "status": "valid",
            "bind_hrs": b,
            "rem_hrs": left,
            "breached": e > b,
        }

    def fn_check_brw_trk(tid, d, u):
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
        t = u.int_in(d["tot_keys"], 0, 10000)
        c = u.int_in(d["decl_keys"], 0, 10000)
        i = u.int_in(d["idb_keys"], 0, 10000)
        p = u.int_in(d["pii_hits"], 0, 10000)
        if any(x is None for x in (t, c, i, p)) or c > t:
            return u.inv(tid, "bad_input")
        u_cnt = t - c
        ratio = 10000 if t == 0 else rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "undecl": u_cnt,
            "decl_bps": ratio,
            "audit_pass": (u_cnt + p) == 0,
        }

    def fn_check_bb_pol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["scope_cnt"], 1, 5000)
        a = u.int_in(d["ack_hrs"], 1, 720)
        t = u.int_in(d["triage_d"], 1, 180)
        m = u.int_in(d["max_usd"], 0, 10**7)
        if any(v is None for v in (s, a, t, m)):
            return u.inv(tid, "bad_input")
        ok1 = a < 49
        ok2 = t < 15
        return {
            "task_id": tid,
            "status": "valid",
            "ack_ok": ok1,
            "triage_ok": ok2,
            "paid_prog": m >= 1,
            "sla_ok": ok1 and ok2,
        }

    def fn_check_byok_sla(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rot_days"], 1, 3650)
        m = u.int_in(d["rev_min"], 1, 10080)
        k = u.int_in(d["key_bits"], 128, 4096)
        h = u.int_in(d["hsm_lvl"], 1, 4)
        if any(x is None for x in (r, m, k, h)):
            return u.inv(tid, "bad_input")
        c1 = r < 366
        c2 = m < 61
        c3 = k > 255
        c4 = h > 2
        return {
            "task_id": tid,
            "status": "valid",
            "rot_ok": c1,
            "rev_ok": c2,
            "fips_ok": c4,
            "byok_pass": c1 and c2 and c3 and c4,
        }

    CHECK_FNS = {
        "leg-breach-litigation-hold-map": fn_check_brch_hld,
        "leg-breach-notice-clock-harmonize": fn_check_brch_clk,
        "leg-browser-storage-tracker": fn_check_brw_trk,
        "leg-bug-bounty-policy-terms": fn_check_bb_pol,
        "leg-byok-cmk-kms-sla-extract": fn_check_byok_sla,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "AWS KMS key policy JSON to lockout-prevention & least-privilege audit": "aws-kms-key-policy-lint",
  "Trivy container scan JSON + waiver policy to expired-waiver & fixable table": "container-trivy-cve-waiver",
  "API gateway CORS config JSON/YAML to credentials+wildcard vulnerability audit": "cors-config-wildcard-audit",
  "AI system spec JSON to EU AI Act Annex III risk-tier & doc checklist": "leg-ai-act-risk-tier-audit",
  "ML training dataset manifest JSON to commercial-use & opt-out compliance": "leg-ai-dataset-license-audit",
  "LLM/AI vendor enterprise agreement to zero-retention & isolation JSON": "leg-ai-vendor-zdr-risk-audit",
  "Immutable backup restore-drill log JSON to RPO/RTO & checksum pass audit": "leg-airgap-restore-test-verify",
  "Public API/CDN access logs + robots.txt/ToS rules to scraper takedown": "leg-api-copyright-rate-scrape",
  "B2B API integration agreement to mTLS, OAuth2 & webhook HMAC rules JSON": "leg-api-gateway-mtls-sla",
  "Vendor business-continuity contract clause + test table to cadence audit": "leg-bcdr-annual-test-audit",
  "Compiled container/binary ELF/PE string & symbol dump to embedded OSS": "leg-binary-license-embed-audit",
  "BIPA/privacy class-action hold notice vs auto-deletion cron to override": "leg-biometric-bipa-lit-hold",
  "Board-meeting PDF distribution log to watermark, offline-expiry & wipe": "leg-board-packet-drm-expiry-qa",
  "Diligent/BoardEffect portal user & committee ACL JSON to privilege audit": "leg-board-portal-acl-segregate",
  "Homoglyph/typosquat domain scan JSON + MX/TLS data to phishing risk tier": "leg-brand-typosquat-dns-triage",
  "Data-breach affected logs + SIEM retention rules to preservation scope": "leg-breach-litigation-hold-map",
  "MSA, DPA & SLA incident clauses to shortest binding notification hours": "leg-breach-notice-clock-harmonize",
  "Playwright localStorage/IndexedDB dump to undeclared tracking keys JSON": "leg-browser-storage-tracker",
  "VDP / Bug Bounty program terms to safe-harbor, in-scope & SLA JSON": "leg-bug-bounty-policy-terms",
  "Cloud encryption schedule text to BYOK/HYOK, rotation & revocation JSON": "leg-byok-cmk-kms-sla-extract"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
