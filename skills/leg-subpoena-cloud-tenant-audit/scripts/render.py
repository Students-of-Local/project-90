#!/usr/bin/env python3
"""Deterministic renderer for leg-subpoena-cloud-tenant-audit."""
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

    def fn_render_sub_edis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["cust_req"], 1, 5000)
        ce = u.int_in(d["cust_exp"], 0, 5000)
        ei = u.int_in(d["err_items"], 0, 10000)
        ho = u.int_in(d["hash_ok"], 0, 100)
        if None in (cr, ce, ei, ho) or ce > cr:
            return u.inv(tid, "bad_input")
        mc = cr - ce
        bps = u.div_he(ce * 10000, cr)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_cust": mc,
            "exp_bps": bps,
            "scope_ok": mc == 0 and ei == 0 and ho >= 1,
        }

    def fn_render_subp_dif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["old_cnt"], 0, 1000)
        nc = u.int_in(d["new_cnt"], 0, 1000)
        ac = u.int_in(d["added_cnt"], 0, 1000)
        nd = u.int_in(d["not_days"], 0, 365)
        if None in (oc, nc, ac, nd) or ac > nc:
            return u.inv(tid, "bad_input")
        rc = max(0, oc + ac - nc)
        wok = ac == 0 or nd >= 30
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cnt": rc,
            "win_ok": wok,
            "diff_pass": wok,
        }

    def fn_render_bnk_sig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sig_cnt"], 1, 1000)
        ac = u.int_in(d["auth_cnt"], 0, 1000)
        uc = u.int_in(d["unauth_c"], 0, 1000)
        dr = u.int_in(d["dual_req"], 0, 100)
        if None in (sc, ac, uc, dr) or ac + uc > sc:
            return u.inv(tid, "bad_input")
        uv = sc - ac - uc
        return {
            "task_id": tid,
            "status": "valid",
            "unver": uv,
            "rbac_pass": uc == 0 and uv == 0 and dr >= 1,
        }

    def fn_render_sup_pam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jh = u.int_in(d["jit_hrs"], 1, 168)
        ar = u.int_in(d["appr_req"], 0, 100)
        ld = u.int_in(d["log_days"], 1, 3650)
        sa = u.int_in(d["stand_adm"], 0, 500)
        if None in (jh, ar, ld, sa):
            return u.inv(tid, "bad_input")
        jok = jh <= 8
        lok = ld >= 365
        return {
            "task_id": tid,
            "status": "valid",
            "jit_ok": jok,
            "log_ok": lok,
            "pam_pass": jok and lok and ar >= 1 and sa == 0,
        }

    def fn_render_tcf_gpp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["str_tot"], 1, 10000)
        vc = u.int_in(d["v22_cnt"], 0, 10000)
        po = u.int_in(d["purp_ok"], 0, 10000)
        bv = u.int_in(d["bad_vend"], 0, 10000)
        if None in (st, vc, po, bv) or vc > st or po > st:
            return u.inv(tid, "bad_input")
        ov = st - vc
        pg = st - po
        return {
            "task_id": tid,
            "status": "valid",
            "old_ver": ov,
            "purp_gap": pg,
            "tcf_pass": ov == 0 and pg == 0 and bv == 0,
        }

    RENDER_FNS = {
        "leg-subpoena-cloud-tenant-audit": fn_render_sub_edis,
        "leg-subprocessor-list-diff": fn_render_subp_dif,
        "leg-subsidiary-bank-sig-rbac": fn_render_bnk_sig,
        "leg-support-access-pam-check": fn_render_sup_pam,
        "leg-tcf-gpp-string-decode": fn_render_tcf_gpp,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "tel_pii": "leg-telemetry-pii-scrub-clause",
        "tf_sec": "leg-terraform-state-secret-lint",
        "ct_mon": "leg-tls-cert-ct-log-monitor",
        "nda_map": "leg-trade-secret-vendor-nda-map",
        "app_cln": "leg-trademark-appstore-clone",
    }

    def fn_render_tel_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sb = u.int_in(d["samp_bps"], 1, 10000)
        rd = u.int_in(d["ret_days"], 1, 3650)
        sc = u.int_in(d["scrub_cl"], 0, 100)
        nt = u.int_in(d["no_train"], 0, 100)
        if None in (sb, rd, sc, nt):
            return u.inv(tid, "bad_input")
        rok = rd <= 90
        return {
            "task_id": tid,
            "status": "valid",
            "ret_ok": rok,
            "tel_pass": rok and sc >= 1 and nt >= 1,
        }

    def fn_render_tf_sec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["tf_resources"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        entries = [e.strip() for e in s.split(";") if e.strip()]
        if not entries:
            return u.inv(tid, "bad_input")
        secret_keys = {"password", "secret", "api_key", "token", "private_key"}
        seen_res = set()
        flagged = set()
        codes = set()
        for ent in entries:
            parts = [p.strip() for p in ent.split("|")]
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            rtype, rname, attr_s = parts
            if not rtype or not rname or not attr_s or any(c.isspace() for c in rtype) or any(c.isspace() for c in rname):
                return u.inv(tid, "bad_input")
            rkey = rtype + "." + rname
            if rkey in seen_res:
                return u.inv(tid, "bad_input")
            seen_res.add(rkey)
            attrs = {}
            for pair in attr_s.split(","):
                pair = pair.strip()
                if "=" not in pair:
                    return u.inv(tid, "bad_input")
                ak, av = pair.split("=", 1)
                ak, av = ak.strip(), av.strip()
                if not ak or not av or ak in attrs:
                    return u.inv(tid, "bad_input")
                attrs[ak] = av
            if not attrs:
                return u.inv(tid, "bad_input")
            hit = False
            for ak, av in attrs.items():
                if ak.lower() in secret_keys and not av.startswith("var.") and av != "redacted":
                    codes.add("plaintext_cred")
                    hit = True
            if rtype == "aws_db_instance" and attrs.get("storage_encrypted") != "true":
                codes.add("unencrypted_rds")
                hit = True
            if rtype == "aws_s3_bucket" and attrs.get("acl") in ("public-read", "public-read-write"):
                codes.add("public_bucket")
                hit = True
            if hit:
                flagged.add(rname)
        return {
            "task_id": tid,
            "status": "valid",
            "resource_count": len(entries),
            "flagged_resources": sorted(flagged),
            "finding_codes": sorted(codes),
            "tf_pass": len(codes) == 0,
        }

    def fn_render_ct_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["ct_certs"], 1, 10000)
        ac = u.int_in(d["auth_ca"], 0, 10000)
        wc = u.int_in(d["wild_c"], 0, 10000)
        ec = u.int_in(d["exp_cnt"], 0, 10000)
        if None in (cc, ac, wc, ec) or ac > cc or wc > cc or ec > cc:
            return u.inv(tid, "bad_input")
        rg = cc - ac
        bps = u.div_he(ac * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "rogue_cnt": rg,
            "auth_bps": bps,
            "ct_pass": rg == 0 and ec == 0,
        }

    def fn_render_nda_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["vend_cnt"], 1, 2000)
        nc = u.int_in(d["nda_cnt"], 0, 2000)
        ca = u.int_in(d["cad_acls"], 0, 2000)
        en = u.int_in(d["exp_nda"], 0, 2000)
        if None in (vc, nc, ca, en) or nc > vc or ca > vc or en > nc:
            return u.inv(tid, "bad_input")
        an = nc - en
        uc = max(0, ca - an)
        return {
            "task_id": tid,
            "status": "valid",
            "act_nda": an,
            "unprot_cad": uc,
            "nda_pass": uc == 0 and en == 0,
        }

    def fn_render_app_cln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["list_cnt"], 1, 5000)
        oc = u.int_in(d["off_cnt"], 0, 5000)
        cc = u.int_in(d["clone_cnt"], 0, 5000)
        dk = u.int_in(d["dl_k"], 0, 10**6)
        if None in (lc, oc, cc, dk) or oc + cc > lc:
            return u.inv(tid, "bad_input")
        uk = lc - oc - cc
        return {
            "task_id": tid,
            "status": "valid",
            "unk_cnt": uk,
            "high_imp": cc > 0 and dk >= 10,
            "store_ok": cc == 0,
        }

    RENDER_FNS = {
        "leg-telemetry-pii-scrub-clause": fn_render_tel_pii,
        "leg-terraform-state-secret-lint": fn_render_tf_sec,
        "leg-tls-cert-ct-log-monitor": fn_render_ct_mon,
        "leg-trade-secret-vendor-nda-map": fn_render_nda_map,
        "leg-trademark-appstore-clone": fn_render_app_cln,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "soc_hnd": "leg-trademark-social-handle-qa",
        "fatf_tr": "leg-travel-rule-payload-lint",
        "ioc_swp": "leg-vendor-breach-ioc-sweep",
        "pt_att": "leg-vendor-pentest-attest-audit",
        "waf_exc": "leg-waf-rule-exception-audit",
    }

    def fn_render_soc_hnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tm_cnt"], 1, 1000)
        oh = u.int_in(d["own_hnd"], 0, 1000)
        ic = u.int_in(d["imp_cnt"], 0, 1000)
        vc = u.int_in(d["ver_cnt"], 0, 1000)
        if None in (tc, oh, ic, vc) or oh > tc or vc > oh:
            return u.inv(tid, "bad_input")
        uc = tc - oh
        uv = oh - vc
        return {
            "task_id": tid,
            "status": "valid",
            "unclaimed": uc,
            "unver": uv,
            "brand_ok": uc == 0 and ic == 0 and uv == 0,
        }

    def fn_render_fatf_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tx_cnt"], 1, 10000)
        ot = u.int_in(d["over_thr"], 0, 10000)
        oo = u.int_in(d["orig_ok"], 0, 10000)
        bo = u.int_in(d["bene_ok"], 0, 10000)
        if None in (tc, ot, oo, bo) or ot > tc or oo > ot or bo > ot:
            return u.inv(tid, "bad_input")
        mo = ot - oo
        mb = ot - bo
        return {
            "task_id": tid,
            "status": "valid",
            "miss_orig": mo,
            "miss_bene": mb,
            "fatf_pass": mo == 0 and mb == 0,
        }

    def fn_render_ioc_swp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["ioc_cnt"], 1, 10000)
        dh = u.int_in(d["dns_hits"], 0, 10000)
        ih = u.int_in(d["idp_hits"], 0, 10000)
        bc = u.int_in(d["blk_cnt"], 0, 10000)
        if None in (ic, dh, ih, bc) or bc > ic:
            return u.inv(tid, "bad_input")
        th = dh + ih
        ub = ic - bc
        return {
            "task_id": tid,
            "status": "valid",
            "tot_hits": th,
            "unblk": ub,
            "exposed": th > 0,
            "sweep_ok": th == 0 and ub == 0,
        }

    def fn_render_pt_att(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ad = u.int_in(d["age_days"], 0, 3650)
        co = u.int_in(d["crit_open"], 0, 500)
        ho = u.int_in(d["high_open"], 0, 500)
        ro = u.int_in(d["retest_ok"], 0, 100)
        if None in (ad, co, ho, ro):
            return u.inv(tid, "bad_input")
        rok = ad <= 365
        os = co + ho
        return {
            "task_id": tid,
            "status": "valid",
            "rec_ok": rok,
            "open_sev": os,
            "pt_pass": rok and os == 0 and ro >= 1,
        }

    def fn_render_waf_exc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["exc_cnt"], 0, 5000)
        bp = u.int_in(d["broad_p"], 0, 5000)
        ew = u.int_in(d["exp_wvr"], 0, 5000)
        nt = u.int_in(d["no_tkt"], 0, 5000)
        if None in (ec, bp, ew, nt) or bp > ec or ew > ec or nt > ec:
            return u.inv(tid, "bad_input")
        bs = bp + ew + nt
        return {
            "task_id": tid,
            "status": "valid",
            "bad_sum": bs,
            "waf_pass": bs == 0,
        }

    RENDER_FNS = {
        "leg-trademark-social-handle-qa": fn_render_soc_hnd,
        "leg-travel-rule-payload-lint": fn_render_fatf_tr,
        "leg-vendor-breach-ioc-sweep": fn_render_ioc_swp,
        "leg-vendor-pentest-attest-audit": fn_render_pt_att,
        "leg-waf-rule-exception-audit": fn_render_waf_exc,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "ssrf_eg": "leg-webhook-ssrf-egress-audit",
        "wki_swp": "leg-wiki-slack-secret-sweep",
        "oau_scp": "oauth-scope-audit",
        "viol_fu": "onet-10834-monitor-follow-actions-cases-violations",
        "pret_rq": "onet-10846-analyze-implement-state-federal-local",
    }

    def fn_render_ssrf_eg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["ep_cnt"], 1, 5000)
        pb = u.int_in(d["priv_blk"], 0, 5000)
        mb = u.int_in(d["meta_blk"], 0, 5000)
        hc = u.int_in(d["https_cnt"], 0, 5000)
        if None in (ec, pb, mb, hc) or pb > ec or mb > ec or hc > ec:
            return u.inv(tid, "bad_input")
        sg = (ec - pb) + (ec - mb)
        ht = ec - hc
        return {
            "task_id": tid,
            "status": "valid",
            "ssrf_gap": sg,
            "http_cnt": ht,
            "ssrf_pass": sg == 0 and ht == 0,
        }

    def fn_render_wki_swp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["docs_scn"], 1, 100000)
        ch = u.int_in(d["cred_hits"], 0, 5000)
        sh = u.int_in(d["ssn_hits"], 0, 5000)
        th = u.int_in(d["tok_hits"], 0, 5000)
        if None in (ds, ch, sh, th):
            return u.inv(tid, "bad_input")
        tl = ch + sh + th
        return {
            "task_id": tid,
            "status": "valid",
            "tot_leaks": tl,
            "clean_ok": tl == 0,
        }

    def fn_render_oau_scp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["req_scp"], 1, 200)
        gs = u.int_in(d["grnt_scp"], 1, 200)
        as_ = u.int_in(d["adm_scp"], 0, 100)
        ws = u.int_in(d["wild_scp"], 0, 100)
        if None in (rs, gs, as_, ws):
            return u.inv(tid, "bad_input")
        ov = max(0, gs - rs)
        return {
            "task_id": tid,
            "status": "valid",
            "over_scp": ov,
            "min_pass": ov == 0 and as_ == 0 and ws == 0,
        }

    def fn_render_viol_fu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cases_tot"], 1, 5000)
        cc = u.int_in(d["closed_c"], 0, 5000)
        oc = u.int_in(d["overdue_c"], 0, 5000)
        rr = u.int_in(d["rpt_rev"], 0, 5000)
        if None in (ct, cc, oc, rr) or cc > ct or oc > ct - cc or rr > ct:
            return u.inv(tid, "bad_input")
        op = ct - cc
        bps = u.div_he(cc * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "open_c": op,
            "close_bps": bps,
            "fu_pass": oc == 0 and rr == ct,
        }

    def fn_render_pret_rq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.int_in(d["fed_req"], 1, 200)
        fm = u.int_in(d["fed_met"], 0, 200)
        sr = u.int_in(d["st_req"], 1, 200)
        sm = u.int_in(d["st_met"], 0, 200)
        if None in (fr, fm, sr, sm) or fm > fr or sm > sr:
            return u.inv(tid, "bad_input")
        tg = (fr - fm) + (sr - sm)
        bps = u.div_he((fm + sm) * 10000, fr + sr)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_gap": tg,
            "comp_bps": bps,
            "pret_ok": tg == 0,
        }

    RENDER_FNS = {
        "leg-webhook-ssrf-egress-audit": fn_render_ssrf_eg,
        "leg-wiki-slack-secret-sweep": fn_render_wki_swp,
        "oauth-scope-audit": fn_render_oau_scp,
        "onet-10834-monitor-follow-actions-cases-violations": fn_render_viol_fu,
        "onet-10846-analyze-implement-state-federal-local": fn_render_pret_rq,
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
