#!/usr/bin/env python3
"""Deterministic renderer for aws-kms-key-policy-lint."""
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

    def fn_render_kms_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["admin_cnt"], 0, 500)
        ws = u.int_in(d["wild_stmts"], 0, 500)
        rs = u.int_in(d["root_stmts"], 0, 50)
        rd = u.int_in(d["rot_days"], 1, 3650)
        if None in (ac, ws, rs, rd):
            return u.inv(tid, "bad_input")
        lockout = rs == 0 and ac == 0
        least_priv = ws == 0
        rot_ok = rd <= 365
        return {
            "task_id": tid,
            "status": "valid",
            "lockout_risk": lockout,
            "least_priv": least_priv,
            "rot_ok": rot_ok,
            "compliant": (not lockout) and least_priv and rot_ok,
        }

    def fn_render_trv_wvr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["crit_cnt"], 0, 10000)
        wc = u.int_in(d["waived_cnt"], 0, 10000)
        ec = u.int_in(d["exp_cnt"], 0, 10000)
        fc = u.int_in(d["fix_cnt"], 0, 10000)
        if None in (cc, wc, ec, fc) or wc > cc or ec > wc or fc > cc:
            return u.inv(tid, "bad_input")
        act_w = wc - ec
        unw = cc - act_w
        fbps = u.div_he(fc * 10000, cc) if cc > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "active_waived": act_w,
            "unwaived": unw,
            "fix_bps": fbps,
            "block_rel": unw > 0,
        }

    def fn_render_cors_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["cors_cfg"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            ent = seg.strip()
            if not ent or "=" not in ent:
                return u.inv(tid, "bad_input")
            k, v = ent.split("=", 1)
            k, v = k.strip().lower(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"origins", "methods", "credentials", "max_age"}:
            return u.inv(tid, "bad_input")
        origs = [o.strip() for o in kv["origins"].split(",")]
        if not origs or any(not o or any(c.isspace() for c in o) for o in origs):
            return u.inv(tid, "bad_input")
        ok_m = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "*"}
        meths = [m.strip().upper() for m in kv["methods"].split(",")]
        if not meths or any(m not in ok_m for m in meths):
            return u.inv(tid, "bad_input")
        cr_s = kv["credentials"].lower()
        if cr_s not in ("true", "false") or not u.digits(kv["max_age"]):
            return u.inv(tid, "bad_input")
        ma = int(kv["max_age"])
        if ma > 864000:
            return u.inv(tid, "bad_input")
        has_w = "*" in origs
        creds = cr_s == "true"
        over = max(0, ma - 86400)
        return {
            "task_id": tid,
            "status": "valid",
            "origin_cnt": len(origs),
            "has_wildcard": has_w,
            "crit_vuln": has_w and creds,
            "age_excess": over,
            "cors_ok": (not has_w) and (over == 0),
        }

    def fn_render_ai_risk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ah = u.int_in(d["annex_hits"], 0, 50)
        dd = u.int_in(d["docs_done"], 0, 200)
        dr = u.int_in(d["docs_req"], 1, 200)
        pc = u.int_in(d["prohib_cnt"], 0, 20)
        if None in (ah, dd, dr, pc) or dd > dr:
            return u.inv(tid, "bad_input")
        gap = dr - dd
        bps = u.div_he(dd * 10000, dr)
        hr = ah > 0
        blk = pc > 0 or (hr and gap > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_gap": gap,
            "doc_bps": bps,
            "high_risk": hr,
            "blocked": blk,
        }

    def fn_render_ds_lic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["src_cnt"], 1, 10000)
        co = u.int_in(d["comm_ok"], 0, 10000)
        oo = u.int_in(d["optout_cnt"], 0, 10000)
        at = u.int_in(d["attrib_cnt"], 0, 10000)
        if None in (sc, co, oo, at) or co > sc or oo > sc or at > sc:
            return u.inv(tid, "bad_input")
        non_c = sc - co
        cln = max(0, co - oo)
        cbps = u.div_he(cln * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "non_comm": non_c,
            "clean_cnt": cln,
            "clean_bps": cbps,
            "train_ok": non_c == 0 and oo == 0,
        }

    RENDER_FNS = {
        "aws-kms-key-policy-lint": fn_render_kms_pol,
        "container-trivy-cve-waiver": fn_render_trv_wvr,
        "cors-config-wildcard-audit": fn_render_cors_aud,
        "leg-ai-act-risk-tier-audit": fn_render_ai_risk,
        "leg-ai-dataset-license-audit": fn_render_ds_lic,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "zdr_aud": "leg-ai-vendor-zdr-risk-audit",
        "ag_rst": "leg-airgap-restore-test-verify",
        "scr_lim": "leg-api-copyright-rate-scrape",
        "gw_mtls": "leg-api-gateway-mtls-sla",
        "bcdr_tst": "leg-bcdr-annual-test-audit",
    }

    def fn_render_zdr_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["ret_days"], 0, 3650)
        to = u.int_in(d["train_opt"], 0, 100)
        it = u.int_in(d["iso_tier"], 1, 4)
        am = u.int_in(d["audit_mo"], 1, 60)
        if None in (rd, to, it, am):
            return u.inv(tid, "bad_input")
        zdr = rd == 0 and to == 0
        iso = it >= 3
        cad = am <= 12
        return {
            "task_id": tid,
            "status": "valid",
            "zdr_met": zdr,
            "iso_ok": iso,
            "cadence_ok": cad,
            "vendor_ok": zdr and iso and cad,
        }

    def fn_render_ag_rst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pm = u.int_in(d["rpo_min"], 0, 100000)
        ps = u.int_in(d["rpo_sla"], 1, 100000)
        tm = u.int_in(d["rto_min"], 0, 100000)
        ts = u.int_in(d["rto_sla"], 1, 100000)
        hf = u.int_in(d["hash_fail"], 0, 10000)
        if None in (pm, ps, tm, ts, hf):
            return u.inv(tid, "bad_input")
        po = max(0, pm - ps)
        to = max(0, tm - ts)
        return {
            "task_id": tid,
            "status": "valid",
            "rpo_over": po,
            "rto_over": to,
            "drill_pass": po == 0 and to == 0 and hf == 0,
        }

    def fn_render_scr_lim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["req_min"], 0, 10**7)
        rc = u.int_in(d["rate_cap"], 1, 10**6)
        rh = u.int_in(d["rob_hits"], 0, 10**6)
        e4 = u.int_in(d["err_429"], 0, 10**6)
        if None in (rm, rc, rh, e4):
            return u.inv(tid, "bad_input")
        ex = max(0, rm - rc)
        bps = u.div_he(rm * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_req": ex,
            "ratio_bps": bps,
            "takedown": ex > 0 or rh > 0,
        }

    def fn_render_gw_mtls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tv = u.int_in(d["tls_ver"], 10, 15)
        tm = u.int_in(d["tok_min"], 1, 1440)
        hb = u.int_in(d["hmac_bits"], 64, 512)
        me = u.int_in(d["mtls_ep"], 0, 500)
        if None in (tv, tm, hb, me):
            return u.inv(tid, "bad_input")
        t_ok = tv >= 12
        k_ok = tm <= 60
        h_ok = hb >= 256
        return {
            "task_id": tid,
            "status": "valid",
            "tls_ok": t_ok,
            "tok_ok": k_ok,
            "hmac_ok": h_ok,
            "sla_pass": t_ok and k_ok and h_ok and me > 0,
        }

    def fn_render_bcdr_tst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gd = u.int_in(d["gap_days"], 0, 3650)
        sd = u.int_in(d["sla_days"], 30, 730)
        of = u.int_in(d["open_find"], 0, 500)
        cf = u.int_in(d["crit_find"], 0, 500)
        if None in (gd, sd, of, cf) or cf > of:
            return u.inv(tid, "bad_input")
        ov = max(0, gd - sd)
        cad = ov == 0
        return {
            "task_id": tid,
            "status": "valid",
            "overdue_d": ov,
            "cadence_ok": cad,
            "audit_pass": cad and cf == 0,
        }

    RENDER_FNS = {
        "leg-ai-vendor-zdr-risk-audit": fn_render_zdr_aud,
        "leg-airgap-restore-test-verify": fn_render_ag_rst,
        "leg-api-copyright-rate-scrape": fn_render_scr_lim,
        "leg-api-gateway-mtls-sla": fn_render_gw_mtls,
        "leg-bcdr-annual-test-audit": fn_render_bcdr_tst,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "bin_lic": "leg-binary-license-embed-audit",
        "bipa_hld": "leg-biometric-bipa-lit-hold",
        "brd_drm": "leg-board-packet-drm-expiry-qa",
        "brd_acl": "leg-board-portal-acl-segregate",
        "typo_dns": "leg-brand-typosquat-dns-triage",
    }

    def fn_render_bin_lic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["sym_dump"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        valid_lic = {"MIT", "Apache-2.0", "BSD-3-Clause", "ISC", "GPL-3.0", "LGPL-2.1", "AGPL-3.0", "UNKNOWN"}
        copyleft_set = {"GPL-3.0", "LGPL-2.1", "AGPL-3.0"}
        seen = set()
        cp_l, unk_l, mnot_l = [], [], []
        segs = [x.strip() for x in s.split(";")]
        if not (1 <= len(segs) <= 40):
            return u.inv(tid, "bad_input")
        for seg in segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            kv = {}
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                k, v = col.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"lib", "lic", "notice"}:
                return u.inv(tid, "bad_input")
            lb, lc, nt = kv["lib"], kv["lic"], kv["notice"]
            if len(lb) > 64 or lb in seen or any(not (c.isalnum() or c in "_.-") for c in lb):
                return u.inv(tid, "bad_input")
            if lc not in valid_lic or nt not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            seen.add(lb)
            if lc in copyleft_set:
                cp_l.append(lb)
            if lc == "UNKNOWN":
                unk_l.append(lb)
            if nt == "no":
                mnot_l.append(lb)
        cp_l.sort()
        unk_l.sort()
        mnot_l.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(seen),
            "copyleft_libs": cp_l,
            "unknown_libs": unk_l,
            "missing_notice_libs": mnot_l,
            "ship_ok": (not cp_l) and (not unk_l) and (not mnot_l),
        }

    def fn_render_bipa_hld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hn = d["hold_notice"]
        cs = d["cron_spec"]
        for v in (hn, cs):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return u.inv(tid, "bad_input")
            st = v.strip()
            if not st or len(st) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in st):
                return u.inv(tid, "bad_input")
        hkv = {}
        for seg in hn.strip().split(";"):
            ent = seg.strip()
            if not ent or "=" not in ent:
                return u.inv(tid, "bad_input")
            k, v = ent.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in hkv:
                return u.inv(tid, "bad_input")
            hkv[k] = v
        if set(hkv.keys()) != {"case", "datasets", "hold_until"}:
            return u.inv(tid, "bad_input")
        if len(hkv["case"]) > 40 or any(not (c.isalnum() or c in "_-") for c in hkv["case"]):
            return u.inv(tid, "bad_input")
        if u.parse_date(hkv["hold_until"]) is None:
            return u.inv(tid, "bad_input")
        ds_set = set()
        for ds in hkv["datasets"].split(","):
            tok = ds.strip()
            if not tok or len(tok) > 40 or any(not (c.isalnum() or c in "_-") for c in tok):
                return u.inv(tid, "bad_input")
            ds_set.add(tok)
        if not ds_set:
            return u.inv(tid, "bad_input")
        seen_j = set()
        cov = 0
        ovr_req = []
        hi_risk = 0
        c_segs = [x.strip() for x in cs.strip().split(";")]
        if not (1 <= len(c_segs) <= 20):
            return u.inv(tid, "bad_input")
        for seg in c_segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            jkv = {}
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                k, v = col.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in jkv:
                    return u.inv(tid, "bad_input")
                jkv[k] = v
            if set(jkv.keys()) != {"job", "dataset", "purge_after_days", "override"}:
                return u.inv(tid, "bad_input")
            jb, jds, pd_s, ov_s = jkv["job"], jkv["dataset"], jkv["purge_after_days"], jkv["override"]
            if len(jb) > 40 or jb in seen_j or any(not (c.isalnum() or c in "_-") for c in jb):
                return u.inv(tid, "bad_input")
            if len(jds) > 40 or any(not (c.isalnum() or c in "_-") for c in jds):
                return u.inv(tid, "bad_input")
            if not u.digits(pd_s) or ov_s not in ("true", "false"):
                return u.inv(tid, "bad_input")
            pd = int(pd_s)
            if not (1 <= pd <= 3650):
                return u.inv(tid, "bad_input")
            seen_j.add(jb)
            if jds in ds_set:
                cov += 1
                if ov_s == "false":
                    ovr_req.append(jb)
                    if pd <= 90:
                        hi_risk += 1
        ovr_req.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "covered_cnt": cov,
            "override_req_jobs": ovr_req,
            "high_risk_cnt": hi_risk,
            "hold_safe": len(ovr_req) == 0,
        }

    def fn_render_brd_drm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["docs_sent"], 1, 5000)
        wm = u.int_in(d["wmark_cnt"], 0, 5000)
        eh = u.int_in(d["exp_hrs"], 1, 720)
        wc = u.int_in(d["wipe_cnt"], 0, 5000)
        if None in (ds, wm, eh, wc) or wm > ds or wc > ds:
            return u.inv(tid, "bad_input")
        unm = ds - wm
        eok = eh <= 72
        return {
            "task_id": tid,
            "status": "valid",
            "unmarked": unm,
            "exp_ok": eok,
            "drm_pass": unm == 0 and eok and wc == ds,
        }

    def fn_render_brd_acl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uc = u.int_in(d["users_cnt"], 1, 2000)
        cc = u.int_in(d["comm_cnt"], 1, 100)
        xg = u.int_in(d["x_grants"], 0, 5000)
        su = u.int_in(d["stale_usr"], 0, 2000)
        if None in (uc, cc, xg, su) or su > uc:
            return u.inv(tid, "bad_input")
        act = uc - su
        seg = xg == 0
        return {
            "task_id": tid,
            "status": "valid",
            "active_usr": act,
            "seg_ok": seg,
            "acl_pass": seg and su == 0,
        }

    def fn_render_typo_dns(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ed = u.int_in(d["edit_dist"], 1, 20)
        mx = u.int_in(d["mx_cnt"], 0, 50)
        tl = u.int_in(d["tls_cnt"], 0, 50)
        ag = u.int_in(d["age_days"], 0, 10000)
        if None in (ed, mx, tl, ag):
            return u.inv(tid, "bad_input")
        pts = (10 if ed <= 2 else 4) + (6 if mx > 0 else 0) + (4 if tl > 0 else 0) + (5 if ag <= 30 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_pts": pts,
            "high_phish": pts >= 15,
            "active_mail": mx > 0,
        }

    RENDER_FNS = {
        "leg-binary-license-embed-audit": fn_render_bin_lic,
        "leg-biometric-bipa-lit-hold": fn_render_bipa_hld,
        "leg-board-packet-drm-expiry-qa": fn_render_brd_drm,
        "leg-board-portal-acl-segregate": fn_render_brd_acl,
        "leg-brand-typosquat-dns-triage": fn_render_typo_dns,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "brch_hld": "leg-breach-litigation-hold-map",
        "brch_clk": "leg-breach-notice-clock-harmonize",
        "brw_trk": "leg-browser-storage-tracker",
        "bb_pol": "leg-bug-bounty-policy-terms",
        "byok_sla": "leg-byok-cmk-kms-sla-extract",
    }

    def fn_render_brch_hld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ah = u.int_in(d["aff_hosts"], 1, 100000)
        sd = u.int_in(d["siem_days"], 1, 3650)
        hd = u.int_in(d["hold_days"], 1, 3650)
        el = u.int_in(d["ext_logs"], 0, 100000)
        if None in (ah, sd, hd, el) or el > ah:
            return u.inv(tid, "bad_input")
        gap = max(0, hd - sd)
        unc = ah - el
        return {
            "task_id": tid,
            "status": "valid",
            "gap_days": gap,
            "uncov_hosts": unc,
            "export_req": gap > 0 or unc > 0,
        }

    def fn_render_brch_clk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mh = u.int_in(d["msa_hrs"], 1, 720)
        dh = u.int_in(d["dpa_hrs"], 1, 720)
        sh = u.int_in(d["sla_hrs"], 1, 720)
        eh = u.int_in(d["elap_hrs"], 0, 1000)
        if None in (mh, dh, sh, eh):
            return u.inv(tid, "bad_input")
        bh = min(mh, dh, sh)
        rem = max(0, bh - eh)
        return {
            "task_id": tid,
            "status": "valid",
            "bind_hrs": bh,
            "rem_hrs": rem,
            "breached": eh > bh,
        }

    def fn_render_brw_trk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["tot_keys"], 0, 10000)
        dk = u.int_in(d["decl_keys"], 0, 10000)
        ik = u.int_in(d["idb_keys"], 0, 10000)
        ph = u.int_in(d["pii_hits"], 0, 10000)
        if None in (tk, dk, ik, ph) or dk > tk:
            return u.inv(tid, "bad_input")
        und = tk - dk
        bps = u.div_he(dk * 10000, tk) if tk > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "undecl": und,
            "decl_bps": bps,
            "audit_pass": und == 0 and ph == 0,
        }

    def fn_render_bb_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["scope_cnt"], 1, 5000)
        ah = u.int_in(d["ack_hrs"], 1, 720)
        td = u.int_in(d["triage_d"], 1, 180)
        mu = u.int_in(d["max_usd"], 0, 10**7)
        if None in (sc, ah, td, mu):
            return u.inv(tid, "bad_input")
        aok = ah <= 48
        tok = td <= 14
        return {
            "task_id": tid,
            "status": "valid",
            "ack_ok": aok,
            "triage_ok": tok,
            "paid_prog": mu > 0,
            "sla_ok": aok and tok,
        }

    def fn_render_byok_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["rot_days"], 1, 3650)
        rm = u.int_in(d["rev_min"], 1, 10080)
        kb = u.int_in(d["key_bits"], 128, 4096)
        hl = u.int_in(d["hsm_lvl"], 1, 4)
        if None in (rd, rm, kb, hl):
            return u.inv(tid, "bad_input")
        r_ok = rd <= 365
        v_ok = rm <= 60
        b_ok = kb >= 256
        f_ok = hl >= 3
        return {
            "task_id": tid,
            "status": "valid",
            "rot_ok": r_ok,
            "rev_ok": v_ok,
            "fips_ok": f_ok,
            "byok_pass": r_ok and v_ok and b_ok and f_ok,
        }

    RENDER_FNS = {
        "leg-breach-litigation-hold-map": fn_render_brch_hld,
        "leg-breach-notice-clock-harmonize": fn_render_brch_clk,
        "leg-browser-storage-tracker": fn_render_brw_trk,
        "leg-bug-bounty-policy-terms": fn_render_bb_pol,
        "leg-byok-cmk-kms-sla-extract": fn_render_byok_sla,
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
