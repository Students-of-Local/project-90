#!/usr/bin/env python3
"""Clean-room independent verifier for leg-subpoena-cloud-tenant-audit."""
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
  "leg-subpoena-cloud-tenant-audit": "leg-subpoena-cloud-tenant-audit",
  "leg-subprocessor-list-diff": "leg-subprocessor-list-diff",
  "leg-subsidiary-bank-sig-rbac": "leg-subsidiary-bank-sig-rbac",
  "leg-support-access-pam-check": "leg-support-access-pam-check",
  "leg-tcf-gpp-string-decode": "leg-tcf-gpp-string-decode",
  "leg-telemetry-pii-scrub-clause": "leg-telemetry-pii-scrub-clause",
  "leg-terraform-state-secret-lint": "leg-terraform-state-secret-lint",
  "leg-tls-cert-ct-log-monitor": "leg-tls-cert-ct-log-monitor",
  "leg-trade-secret-vendor-nda-map": "leg-trade-secret-vendor-nda-map",
  "leg-trademark-appstore-clone": "leg-trademark-appstore-clone",
  "leg-trademark-social-handle-qa": "leg-trademark-social-handle-qa",
  "leg-travel-rule-payload-lint": "leg-travel-rule-payload-lint",
  "leg-vendor-breach-ioc-sweep": "leg-vendor-breach-ioc-sweep",
  "leg-vendor-pentest-attest-audit": "leg-vendor-pentest-attest-audit",
  "leg-waf-rule-exception-audit": "leg-waf-rule-exception-audit",
  "leg-webhook-ssrf-egress-audit": "leg-webhook-ssrf-egress-audit",
  "leg-wiki-slack-secret-sweep": "leg-wiki-slack-secret-sweep",
  "oauth-scope-audit": "oauth-scope-audit",
  "onet-10834-monitor-follow-actions-cases-violations": "onet-10834-monitor-follow-actions-cases-violations",
  "onet-10846-analyze-implement-state-federal-local": "onet-10846-analyze-implement-state-federal-local"
}
REQ_FIELDS = {
  "leg-subpoena-cloud-tenant-audit": [
    "cust_req",
    "cust_exp",
    "err_items",
    "hash_ok"
  ],
  "leg-subprocessor-list-diff": [
    "old_cnt",
    "new_cnt",
    "added_cnt",
    "not_days"
  ],
  "leg-subsidiary-bank-sig-rbac": [
    "sig_cnt",
    "auth_cnt",
    "unauth_c",
    "dual_req"
  ],
  "leg-support-access-pam-check": [
    "jit_hrs",
    "appr_req",
    "log_days",
    "stand_adm"
  ],
  "leg-tcf-gpp-string-decode": [
    "str_tot",
    "v22_cnt",
    "purp_ok",
    "bad_vend"
  ],
  "leg-telemetry-pii-scrub-clause": [
    "samp_bps",
    "ret_days",
    "scrub_cl",
    "no_train"
  ],
  "leg-terraform-state-secret-lint": [
    "tf_resources"
  ],
  "leg-tls-cert-ct-log-monitor": [
    "ct_certs",
    "auth_ca",
    "wild_c",
    "exp_cnt"
  ],
  "leg-trade-secret-vendor-nda-map": [
    "vend_cnt",
    "nda_cnt",
    "cad_acls",
    "exp_nda"
  ],
  "leg-trademark-appstore-clone": [
    "list_cnt",
    "off_cnt",
    "clone_cnt",
    "dl_k"
  ],
  "leg-trademark-social-handle-qa": [
    "tm_cnt",
    "own_hnd",
    "imp_cnt",
    "ver_cnt"
  ],
  "leg-travel-rule-payload-lint": [
    "tx_cnt",
    "over_thr",
    "orig_ok",
    "bene_ok"
  ],
  "leg-vendor-breach-ioc-sweep": [
    "ioc_cnt",
    "dns_hits",
    "idp_hits",
    "blk_cnt"
  ],
  "leg-vendor-pentest-attest-audit": [
    "age_days",
    "crit_open",
    "high_open",
    "retest_ok"
  ],
  "leg-waf-rule-exception-audit": [
    "exc_cnt",
    "broad_p",
    "exp_wvr",
    "no_tkt"
  ],
  "leg-webhook-ssrf-egress-audit": [
    "ep_cnt",
    "priv_blk",
    "meta_blk",
    "https_cnt"
  ],
  "leg-wiki-slack-secret-sweep": [
    "docs_scn",
    "cred_hits",
    "ssn_hits",
    "tok_hits"
  ],
  "oauth-scope-audit": [
    "req_scp",
    "grnt_scp",
    "adm_scp",
    "wild_scp"
  ],
  "onet-10834-monitor-follow-actions-cases-violations": [
    "cases_tot",
    "closed_c",
    "overdue_c",
    "rpt_rev"
  ],
  "onet-10846-analyze-implement-state-federal-local": [
    "fed_req",
    "fed_met",
    "st_req",
    "st_met"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-subpoena-cloud-tenant-audit": [
    "cust_exp",
    "cust_req",
    "err_items",
    "hash_ok"
  ],
  "leg-subprocessor-list-diff": [
    "added_cnt",
    "new_cnt",
    "not_days",
    "old_cnt"
  ],
  "leg-subsidiary-bank-sig-rbac": [
    "auth_cnt",
    "dual_req",
    "sig_cnt",
    "unauth_c"
  ],
  "leg-support-access-pam-check": [
    "appr_req",
    "jit_hrs",
    "log_days",
    "stand_adm"
  ],
  "leg-tcf-gpp-string-decode": [
    "bad_vend",
    "purp_ok",
    "str_tot",
    "v22_cnt"
  ],
  "leg-telemetry-pii-scrub-clause": [
    "no_train",
    "ret_days",
    "samp_bps",
    "scrub_cl"
  ],
  "leg-terraform-state-secret-lint": [
    "tf_resources"
  ],
  "leg-tls-cert-ct-log-monitor": [
    "auth_ca",
    "ct_certs",
    "exp_cnt",
    "wild_c"
  ],
  "leg-trade-secret-vendor-nda-map": [
    "cad_acls",
    "exp_nda",
    "nda_cnt",
    "vend_cnt"
  ],
  "leg-trademark-appstore-clone": [
    "clone_cnt",
    "dl_k",
    "list_cnt",
    "off_cnt"
  ],
  "leg-trademark-social-handle-qa": [
    "imp_cnt",
    "own_hnd",
    "tm_cnt",
    "ver_cnt"
  ],
  "leg-travel-rule-payload-lint": [
    "bene_ok",
    "orig_ok",
    "over_thr",
    "tx_cnt"
  ],
  "leg-vendor-breach-ioc-sweep": [
    "blk_cnt",
    "dns_hits",
    "idp_hits",
    "ioc_cnt"
  ],
  "leg-vendor-pentest-attest-audit": [
    "age_days",
    "crit_open",
    "high_open",
    "retest_ok"
  ],
  "leg-waf-rule-exception-audit": [
    "broad_p",
    "exc_cnt",
    "exp_wvr",
    "no_tkt"
  ],
  "leg-webhook-ssrf-egress-audit": [
    "ep_cnt",
    "https_cnt",
    "meta_blk",
    "priv_blk"
  ],
  "leg-wiki-slack-secret-sweep": [
    "cred_hits",
    "docs_scn",
    "ssn_hits",
    "tok_hits"
  ],
  "oauth-scope-audit": [
    "adm_scp",
    "grnt_scp",
    "req_scp",
    "wild_scp"
  ],
  "onet-10834-monitor-follow-actions-cases-violations": [
    "cases_tot",
    "closed_c",
    "overdue_c",
    "rpt_rev"
  ],
  "onet-10846-analyze-implement-state-federal-local": [
    "fed_met",
    "fed_req",
    "st_met",
    "st_req"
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
        "sub_edis": "leg-subpoena-cloud-tenant-audit",
        "subp_dif": "leg-subprocessor-list-diff",
        "bnk_sig": "leg-subsidiary-bank-sig-rbac",
        "sup_pam": "leg-support-access-pam-check",
        "tcf_gpp": "leg-tcf-gpp-string-decode",
    }

    def fn_check_sub_edis(tid, d, u):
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
        r = u.int_in(d["cust_req"], 1, 5000)
        e = u.int_in(d["cust_exp"], 0, 5000)
        err = u.int_in(d["err_items"], 0, 10000)
        h = u.int_in(d["hash_ok"], 0, 100)
        if any(x is None for x in (r, e, err, h)) or e > r:
            return u.inv(tid, "bad_input")
        gap = r - e
        pct = rhe(e * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_cust": gap,
            "exp_bps": pct,
            "scope_ok": (gap + err) == 0 and (h > 0),
        }

    def fn_check_subp_dif(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["old_cnt"], 0, 1000)
        n = u.int_in(d["new_cnt"], 0, 1000)
        a = u.int_in(d["added_cnt"], 0, 1000)
        t = u.int_in(d["not_days"], 0, 365)
        if any(x is None for x in (o, n, a, t)) or a > n:
            return u.inv(tid, "bad_input")
        drop = (o + a) - n if (o + a) > n else 0
        ok = True if a == 0 else t > 29
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cnt": drop,
            "win_ok": ok,
            "diff_pass": ok,
        }

    def fn_check_bnk_sig(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sig_cnt"], 1, 1000)
        a = u.int_in(d["auth_cnt"], 0, 1000)
        b = u.int_in(d["unauth_c"], 0, 1000)
        r = u.int_in(d["dual_req"], 0, 100)
        if any(x is None for x in (s, a, b, r)) or (a + b) > s:
            return u.inv(tid, "bad_input")
        unk = s - (a + b)
        return {
            "task_id": tid,
            "status": "valid",
            "unver": unk,
            "rbac_pass": (b + unk) == 0 and (r > 0),
        }

    def fn_check_sup_pam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        j = u.int_in(d["jit_hrs"], 1, 168)
        a = u.int_in(d["appr_req"], 0, 100)
        l = u.int_in(d["log_days"], 1, 3650)
        s = u.int_in(d["stand_adm"], 0, 500)
        if any(x is None for x in (j, a, l, s)):
            return u.inv(tid, "bad_input")
        c1 = j < 9
        c2 = l > 364
        return {
            "task_id": tid,
            "status": "valid",
            "jit_ok": c1,
            "log_ok": c2,
            "pam_pass": c1 and c2 and (a > 0) and (s == 0),
        }

    def fn_check_tcf_gpp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["str_tot"], 1, 10000)
        v = u.int_in(d["v22_cnt"], 0, 10000)
        p = u.int_in(d["purp_ok"], 0, 10000)
        b = u.int_in(d["bad_vend"], 0, 10000)
        if any(x is None for x in (t, v, p, b)) or v > t or p > t:
            return u.inv(tid, "bad_input")
        d1 = t - v
        d2 = t - p
        return {
            "task_id": tid,
            "status": "valid",
            "old_ver": d1,
            "purp_gap": d2,
            "tcf_pass": (d1 + d2 + b) == 0,
        }

    CHECK_FNS = {
        "leg-subpoena-cloud-tenant-audit": fn_check_sub_edis,
        "leg-subprocessor-list-diff": fn_check_subp_dif,
        "leg-subsidiary-bank-sig-rbac": fn_check_bnk_sig,
        "leg-support-access-pam-check": fn_check_sup_pam,
        "leg-tcf-gpp-string-decode": fn_check_tcf_gpp,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "tel_pii": "leg-telemetry-pii-scrub-clause",
        "tf_sec": "leg-terraform-state-secret-lint",
        "ct_mon": "leg-tls-cert-ct-log-monitor",
        "nda_map": "leg-trade-secret-vendor-nda-map",
        "app_cln": "leg-trademark-appstore-clone",
    }

    def fn_check_tel_pii(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["samp_bps"], 1, 10000)
        r = u.int_in(d["ret_days"], 1, 3650)
        c = u.int_in(d["scrub_cl"], 0, 100)
        t = u.int_in(d["no_train"], 0, 100)
        if any(x is None for x in (s, r, c, t)):
            return u.inv(tid, "bad_input")
        ok_r = r < 91
        return {
            "task_id": tid,
            "status": "valid",
            "ret_ok": ok_r,
            "tel_pass": ok_r and (c > 0) and (t > 0),
        }

    def fn_check_tf_sec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["tf_resources"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        body = val.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in body.split(";") if x.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        cred_names = ("password", "secret", "api_key", "token", "private_key")
        ids = set()
        bad_res = set()
        errs = set()
        for rec in recs:
            cols = [c.strip() for c in rec.split("|")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            rt, rn, kv_raw = cols
            if not rt or not rn or not kv_raw or (" " in rt) or (" " in rn) or ("\t" in rt) or ("\t" in rn):
                return u.inv(tid, "bad_input")
            full = f"{rt}.{rn}"
            if full in ids:
                return u.inv(tid, "bad_input")
            ids.add(full)
            kv = {}
            for item in kv_raw.split(","):
                seg = item.strip()
                if "=" not in seg:
                    return u.inv(tid, "bad_input")
                k, v = seg.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not kv:
                return u.inv(tid, "bad_input")
            found = False
            for k, v in kv.items():
                if k.lower() in cred_names and (not v.startswith("var.")) and (v != "redacted"):
                    errs.add("plaintext_cred")
                    found = True
            if rt == "aws_db_instance" and kv.get("storage_encrypted") != "true":
                errs.add("unencrypted_rds")
                found = True
            if rt == "aws_s3_bucket" and kv.get("acl") in ("public-read", "public-read-write"):
                errs.add("public_bucket")
                found = True
            if found:
                bad_res.add(rn)
        return {
            "task_id": tid,
            "status": "valid",
            "resource_count": len(recs),
            "flagged_resources": sorted(bad_res),
            "finding_codes": sorted(errs),
            "tf_pass": not errs,
        }

    def fn_check_ct_mon(tid, d, u):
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
        c = u.int_in(d["ct_certs"], 1, 10000)
        a = u.int_in(d["auth_ca"], 0, 10000)
        w = u.int_in(d["wild_c"], 0, 10000)
        e = u.int_in(d["exp_cnt"], 0, 10000)
        if any(x is None for x in (c, a, w, e)) or a > c or w > c or e > c:
            return u.inv(tid, "bad_input")
        bad = c - a
        rate = rhe(a * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "rogue_cnt": bad,
            "auth_bps": rate,
            "ct_pass": (bad + e) == 0,
        }

    def fn_check_nda_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vend_cnt"], 1, 2000)
        n = u.int_in(d["nda_cnt"], 0, 2000)
        c = u.int_in(d["cad_acls"], 0, 2000)
        e = u.int_in(d["exp_nda"], 0, 2000)
        if any(x is None for x in (v, n, c, e)) or n > v or c > v or e > n:
            return u.inv(tid, "bad_input")
        live = n - e
        gap = c - live if c > live else 0
        return {
            "task_id": tid,
            "status": "valid",
            "act_nda": live,
            "unprot_cad": gap,
            "nda_pass": (gap + e) == 0,
        }

    def fn_check_app_cln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["list_cnt"], 1, 5000)
        o = u.int_in(d["off_cnt"], 0, 5000)
        c = u.int_in(d["clone_cnt"], 0, 5000)
        k = u.int_in(d["dl_k"], 0, 10**6)
        if any(x is None for x in (l, o, c, k)) or (o + c) > l:
            return u.inv(tid, "bad_input")
        rem = l - (o + c)
        hi = (c >= 1) and (k > 9)
        return {
            "task_id": tid,
            "status": "valid",
            "unk_cnt": rem,
            "high_imp": hi,
            "store_ok": not (c >= 1),
        }

    CHECK_FNS = {
        "leg-telemetry-pii-scrub-clause": fn_check_tel_pii,
        "leg-terraform-state-secret-lint": fn_check_tf_sec,
        "leg-tls-cert-ct-log-monitor": fn_check_ct_mon,
        "leg-trade-secret-vendor-nda-map": fn_check_nda_map,
        "leg-trademark-appstore-clone": fn_check_app_cln,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "soc_hnd": "leg-trademark-social-handle-qa",
        "fatf_tr": "leg-travel-rule-payload-lint",
        "ioc_swp": "leg-vendor-breach-ioc-sweep",
        "pt_att": "leg-vendor-pentest-attest-audit",
        "waf_exc": "leg-waf-rule-exception-audit",
    }

    def fn_check_soc_hnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tm_cnt"], 1, 1000)
        o = u.int_in(d["own_hnd"], 0, 1000)
        i = u.int_in(d["imp_cnt"], 0, 1000)
        v = u.int_in(d["ver_cnt"], 0, 1000)
        if any(x is None for x in (t, o, i, v)) or o > t or v > o:
            return u.inv(tid, "bad_input")
        d1 = t - o
        d2 = o - v
        return {
            "task_id": tid,
            "status": "valid",
            "unclaimed": d1,
            "unver": d2,
            "brand_ok": (d1 + d2 + i) == 0,
        }

    def fn_check_fatf_tr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tx_cnt"], 1, 10000)
        r = u.int_in(d["over_thr"], 0, 10000)
        o = u.int_in(d["orig_ok"], 0, 10000)
        b = u.int_in(d["bene_ok"], 0, 10000)
        if any(x is None for x in (t, r, o, b)) or r > t or o > r or b > r:
            return u.inv(tid, "bad_input")
        g1 = r - o
        g2 = r - b
        return {
            "task_id": tid,
            "status": "valid",
            "miss_orig": g1,
            "miss_bene": g2,
            "fatf_pass": (g1 + g2) == 0,
        }

    def fn_check_ioc_swp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["ioc_cnt"], 1, 10000)
        n = u.int_in(d["dns_hits"], 0, 10000)
        p = u.int_in(d["idp_hits"], 0, 10000)
        b = u.int_in(d["blk_cnt"], 0, 10000)
        if any(x is None for x in (i, n, p, b)) or b > i:
            return u.inv(tid, "bad_input")
        sm = n + p
        open_i = i - b
        return {
            "task_id": tid,
            "status": "valid",
            "tot_hits": sm,
            "unblk": open_i,
            "exposed": sm >= 1,
            "sweep_ok": (sm + open_i) == 0,
        }

    def fn_check_pt_att(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["age_days"], 0, 3650)
        c = u.int_in(d["crit_open"], 0, 500)
        h = u.int_in(d["high_open"], 0, 500)
        r = u.int_in(d["retest_ok"], 0, 100)
        if any(x is None for x in (a, c, h, r)):
            return u.inv(tid, "bad_input")
        fresh = a < 366
        sev = c + h
        return {
            "task_id": tid,
            "status": "valid",
            "rec_ok": fresh,
            "open_sev": sev,
            "pt_pass": fresh and (sev == 0) and (r > 0),
        }

    def fn_check_waf_exc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exc_cnt"], 0, 5000)
        b = u.int_in(d["broad_p"], 0, 5000)
        w = u.int_in(d["exp_wvr"], 0, 5000)
        t = u.int_in(d["no_tkt"], 0, 5000)
        if any(x is None for x in (e, b, w, t)) or b > e or w > e or t > e:
            return u.inv(tid, "bad_input")
        tot = sum((b, w, t))
        return {
            "task_id": tid,
            "status": "valid",
            "bad_sum": tot,
            "waf_pass": not (tot >= 1),
        }

    CHECK_FNS = {
        "leg-trademark-social-handle-qa": fn_check_soc_hnd,
        "leg-travel-rule-payload-lint": fn_check_fatf_tr,
        "leg-vendor-breach-ioc-sweep": fn_check_ioc_swp,
        "leg-vendor-pentest-attest-audit": fn_check_pt_att,
        "leg-waf-rule-exception-audit": fn_check_waf_exc,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "ssrf_eg": "leg-webhook-ssrf-egress-audit",
        "wki_swp": "leg-wiki-slack-secret-sweep",
        "oau_scp": "oauth-scope-audit",
        "viol_fu": "onet-10834-monitor-follow-actions-cases-violations",
        "pret_rq": "onet-10846-analyze-implement-state-federal-local",
    }

    def fn_check_ssrf_eg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ep_cnt"], 1, 5000)
        p = u.int_in(d["priv_blk"], 0, 5000)
        m = u.int_in(d["meta_blk"], 0, 5000)
        h = u.int_in(d["https_cnt"], 0, 5000)
        if any(x is None for x in (e, p, m, h)) or p > e or m > e or h > e:
            return u.inv(tid, "bad_input")
        g1 = 2 * e - (p + m)
        g2 = e - h
        return {
            "task_id": tid,
            "status": "valid",
            "ssrf_gap": g1,
            "http_cnt": g2,
            "ssrf_pass": (g1 + g2) == 0,
        }

    def fn_check_wki_swp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["docs_scn"], 1, 100000)
        c = u.int_in(d["cred_hits"], 0, 5000)
        s = u.int_in(d["ssn_hits"], 0, 5000)
        t = u.int_in(d["tok_hits"], 0, 5000)
        if any(x is None for x in (n, c, s, t)):
            return u.inv(tid, "bad_input")
        sm = sum((c, s, t))
        return {
            "task_id": tid,
            "status": "valid",
            "tot_leaks": sm,
            "clean_ok": not (sm >= 1),
        }

    def fn_check_oau_scp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_scp"], 1, 200)
        g = u.int_in(d["grnt_scp"], 1, 200)
        a = u.int_in(d["adm_scp"], 0, 100)
        w = u.int_in(d["wild_scp"], 0, 100)
        if any(x is None for x in (r, g, a, w)):
            return u.inv(tid, "bad_input")
        ex = g - r if g > r else 0
        return {
            "task_id": tid,
            "status": "valid",
            "over_scp": ex,
            "min_pass": (ex + a + w) == 0,
        }

    def fn_check_viol_fu(tid, d, u):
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
        t = u.int_in(d["cases_tot"], 1, 5000)
        c = u.int_in(d["closed_c"], 0, 5000)
        o = u.int_in(d["overdue_c"], 0, 5000)
        r = u.int_in(d["rpt_rev"], 0, 5000)
        if any(x is None for x in (t, c, o, r)) or c > t or o > (t - c) or r > t:
            return u.inv(tid, "bad_input")
        rem = t - c
        rate = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "open_c": rem,
            "close_bps": rate,
            "fu_pass": (o + (t - r)) == 0,
        }

    def fn_check_pret_rq(tid, d, u):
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
        a = u.int_in(d["fed_req"], 1, 200)
        b = u.int_in(d["fed_met"], 0, 200)
        c = u.int_in(d["st_req"], 1, 200)
        e = u.int_in(d["st_met"], 0, 200)
        if any(x is None for x in (a, b, c, e)) or b > a or e > c:
            return u.inv(tid, "bad_input")
        tot_r = a + c
        tot_m = b + e
        gap = tot_r - tot_m
        pct = rhe(tot_m * 10000, tot_r)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_gap": gap,
            "comp_bps": pct,
            "pret_ok": not (gap >= 1),
        }

    CHECK_FNS = {
        "leg-webhook-ssrf-egress-audit": fn_check_ssrf_eg,
        "leg-wiki-slack-secret-sweep": fn_check_wki_swp,
        "oauth-scope-audit": fn_check_oau_scp,
        "onet-10834-monitor-follow-actions-cases-violations": fn_check_viol_fu,
        "onet-10846-analyze-implement-state-federal-local": fn_check_pret_rq,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Microsoft 365 / Google Workspace eDiscovery export manifest to scope parity": "leg-subpoena-cloud-tenant-audit",
  "Old vs updated subprocessor JSON + notice date to objection-window table": "leg-subprocessor-list-diff",
  "Global bank portal signer matrix vs board banking-resolution consents": "leg-subsidiary-bank-sig-rbac",
  "Vendor support addendum text to customer-tenant PAM & consent-gate JSON": "leg-support-access-pam-check",
  "IAB TCF v2.2 TCString / GPP string batch to purpose-bit & vendor audit": "leg-tcf-gpp-string-decode",
  "Telemetry/APM vendor contract text to PII scrubbing & sampling guarantee": "leg-telemetry-pii-scrub-clause",
  "Terraform state/plan JSON to plaintext credential & unencrypted RDS flags": "leg-terraform-state-secret-lint",
  "Certificate Transparency (CT) log JSON vs authorized CA list to rogue cert": "leg-tls-cert-ct-log-monitor",
  "Hardware/ODM vendor BOM & CAD portal ACLs to executed mutual-NDA gate": "leg-trade-secret-vendor-nda-map",
  "App Store / Play Store scraped listing JSON vs official bundle IDs diff": "leg-trademark-appstore-clone",
  "Registered trademark portfolio + official social handles JSON to hijack QA": "leg-trademark-social-handle-qa",
  "VASP crypto transfer batch JSON to FATF Travel Rule field audit": "leg-travel-rule-payload-lint",
  "Third-party breach advisory IOCs + DNS/IdP logs to exposure triage JSON": "leg-vendor-breach-ioc-sweep",
  "Vendor pentest summary letter + contract SLA to recency & finding audit": "leg-vendor-pentest-attest-audit",
  "WAF bypass/exclusion config JSON to broad-path & expired waiver report": "leg-waf-rule-exception-audit",
  "Webhook dispatcher config & allowlist to RFC1918/metadata SSRF gap JSON": "leg-webhook-ssrf-egress-audit",
  "Confluence/Jira/Slack JSON export to credential, SSN & bearer-leak JSON": "leg-wiki-slack-secret-sweep",
  "App OAuth/API integration spec to minimal required scopes JSON": "oauth-scope-audit",
  "Monitor follow-up actions in cases where violations were found, and review compliance monitoring reports": "onet-10834-monitor-follow-actions-cases-violations",
  "Analyze and implement state, federal or local requirements as necessary to maintain approved pretreatment": "onet-10846-analyze-implement-state-federal-local"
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
