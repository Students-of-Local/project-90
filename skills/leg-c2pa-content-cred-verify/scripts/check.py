#!/usr/bin/env python3
"""Clean-room independent verifier for leg-c2pa-content-cred-verify."""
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
  "leg-c2pa-content-cred-verify": "leg-c2pa-content-cred-verify",
  "leg-court-api-pacer-credential": "leg-court-api-pacer-credential",
  "leg-court-evidence-codec-gate": "leg-court-evidence-codec-gate",
  "leg-csrd-esrs-evidence-index": "leg-csrd-esrs-evidence-index",
  "leg-cyber-escrow-key-ceremony": "leg-cyber-escrow-key-ceremony",
  "leg-data-destruction-cert-audit": "leg-data-destruction-cert-audit",
  "leg-data-lineage-orphan-egress": "leg-data-lineage-orphan-egress",
  "leg-data-localization-routing": "leg-data-localization-routing",
  "leg-database-masking-policy-lint": "leg-database-masking-policy-lint",
  "leg-dc-physical-sec-addendum": "leg-dc-physical-sec-addendum",
  "leg-ddos-waf-uptime-contract": "leg-ddos-waf-uptime-contract",
  "leg-dpa-breach-jurisdiction-map": "leg-dpa-breach-jurisdiction-map",
  "leg-dr-failover-report-verify": "leg-dr-failover-report-verify",
  "leg-dsar-erasure-dag-plan": "leg-dsar-erasure-dag-plan",
  "leg-dsar-portability-export": "leg-dsar-portability-export",
  "leg-ediscovery-vendor-transfer": "leg-ediscovery-vendor-transfer",
  "leg-fedramp-conmon-sla-check": "leg-fedramp-conmon-sla-check",
  "leg-frcp52-filing-privacy-scan": "leg-frcp52-filing-privacy-scan",
  "leg-git-cla-signed-commit-audit": "leg-git-cla-signed-commit-audit",
  "leg-github-org-2fa-repo-audit": "leg-github-org-2fa-repo-audit"
}
REQ_FIELDS = {
  "leg-c2pa-content-cred-verify": [
    "assets_cnt",
    "signed_cnt",
    "valid_sig",
    "tamper_cnt"
  ],
  "leg-court-api-pacer-credential": [
    "accts_cnt",
    "vault_cnt",
    "plain_sec",
    "rot_days"
  ],
  "leg-court-evidence-codec-gate": [
    "files_cnt",
    "codec_ok",
    "av_hits",
    "hash_ok"
  ],
  "leg-csrd-esrs-evidence-index": [
    "dp_req",
    "dp_done",
    "evid_cnt",
    "rev_done"
  ],
  "leg-cyber-escrow-key-ceremony": [
    "quorum_m",
    "holders_n",
    "witness_cnt",
    "hsm_cnt"
  ],
  "leg-data-destruction-cert-audit": [
    "media_cnt",
    "purged_cnt",
    "signed_cnt",
    "days_late"
  ],
  "leg-data-lineage-orphan-egress": [
    "sinks_cnt",
    "ropa_cnt",
    "pii_sinks",
    "orph_cnt"
  ],
  "leg-data-localization-routing": [
    "ten_cnt",
    "match_cnt",
    "xborder",
    "rep_cnt"
  ],
  "leg-database-masking-policy-lint": [
    "pii_cols",
    "mask_cols",
    "admin_byp",
    "views_cnt"
  ],
  "leg-dc-physical-sec-addendum": [
    "cctv_days",
    "badge_days",
    "soc_mo",
    "escort_req"
  ],
  "leg-ddos-waf-uptime-contract": [
    "cap_gbps",
    "ttm_sec",
    "up_bps",
    "waf_rules"
  ],
  "leg-dpa-breach-jurisdiction-map": [
    "ctrl_req",
    "ctrl_met",
    "subp_cnt",
    "notice_h"
  ],
  "leg-dr-failover-report-verify": [
    "act_rto",
    "sla_rto",
    "act_rpo",
    "sla_rpo"
  ],
  "leg-dsar-erasure-dag-plan": [
    "tbl_cnt",
    "fk_edges",
    "cyc_cnt",
    "purged_t"
  ],
  "leg-dsar-portability-export": [
    "flds_exp",
    "flds_req",
    "prop_leak",
    "other_usr"
  ],
  "leg-ediscovery-vendor-transfer": [
    "files_tx",
    "pgp_cnt",
    "sha_ok",
    "tls_ver"
  ],
  "leg-fedramp-conmon-sla-check": [
    "scan_days",
    "high_days",
    "mod_days",
    "low_days"
  ],
  "leg-frcp52-filing-privacy-scan": [
    "ssn_hits",
    "dob_hits",
    "minor_hits",
    "acct_hits"
  ],
  "leg-git-cla-signed-commit-audit": [
    "comm_cnt",
    "signed_c",
    "cla_ok",
    "unk_auth"
  ],
  "leg-github-org-2fa-repo-audit": [
    "mems_cnt",
    "mfa_cnt",
    "repos_cnt",
    "prot_cnt",
    "pub_forks"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-c2pa-content-cred-verify": [
    "assets_cnt",
    "signed_cnt",
    "tamper_cnt",
    "valid_sig"
  ],
  "leg-court-api-pacer-credential": [
    "accts_cnt",
    "plain_sec",
    "rot_days",
    "vault_cnt"
  ],
  "leg-court-evidence-codec-gate": [
    "av_hits",
    "codec_ok",
    "files_cnt",
    "hash_ok"
  ],
  "leg-csrd-esrs-evidence-index": [
    "dp_done",
    "dp_req",
    "evid_cnt",
    "rev_done"
  ],
  "leg-cyber-escrow-key-ceremony": [
    "holders_n",
    "hsm_cnt",
    "quorum_m",
    "witness_cnt"
  ],
  "leg-data-destruction-cert-audit": [
    "days_late",
    "media_cnt",
    "purged_cnt",
    "signed_cnt"
  ],
  "leg-data-lineage-orphan-egress": [
    "orph_cnt",
    "pii_sinks",
    "ropa_cnt",
    "sinks_cnt"
  ],
  "leg-data-localization-routing": [
    "match_cnt",
    "rep_cnt",
    "ten_cnt",
    "xborder"
  ],
  "leg-database-masking-policy-lint": [
    "admin_byp",
    "mask_cols",
    "pii_cols",
    "views_cnt"
  ],
  "leg-dc-physical-sec-addendum": [
    "badge_days",
    "cctv_days",
    "escort_req",
    "soc_mo"
  ],
  "leg-ddos-waf-uptime-contract": [
    "cap_gbps",
    "ttm_sec",
    "up_bps",
    "waf_rules"
  ],
  "leg-dpa-breach-jurisdiction-map": [
    "ctrl_met",
    "ctrl_req",
    "notice_h",
    "subp_cnt"
  ],
  "leg-dr-failover-report-verify": [
    "act_rpo",
    "act_rto",
    "sla_rpo",
    "sla_rto"
  ],
  "leg-dsar-erasure-dag-plan": [
    "cyc_cnt",
    "fk_edges",
    "purged_t",
    "tbl_cnt"
  ],
  "leg-dsar-portability-export": [
    "flds_exp",
    "flds_req",
    "other_usr",
    "prop_leak"
  ],
  "leg-ediscovery-vendor-transfer": [
    "files_tx",
    "pgp_cnt",
    "sha_ok",
    "tls_ver"
  ],
  "leg-fedramp-conmon-sla-check": [
    "high_days",
    "low_days",
    "mod_days",
    "scan_days"
  ],
  "leg-frcp52-filing-privacy-scan": [
    "acct_hits",
    "dob_hits",
    "minor_hits",
    "ssn_hits"
  ],
  "leg-git-cla-signed-commit-audit": [
    "cla_ok",
    "comm_cnt",
    "signed_c",
    "unk_auth"
  ],
  "leg-github-org-2fa-repo-audit": [
    "mems_cnt",
    "mfa_cnt",
    "prot_cnt",
    "pub_forks",
    "repos_cnt"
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

    def fn_check_c2pa_vfy(tid, d, u):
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
        a = u.int_in(d["assets_cnt"], 1, 10000)
        s = u.int_in(d["signed_cnt"], 0, 10000)
        v = u.int_in(d["valid_sig"], 0, 10000)
        t = u.int_in(d["tamper_cnt"], 0, 10000)
        if any(x is None for x in (a, s, v, t)) or s > a or v > s or t > a:
            return u.inv(tid, "bad_input")
        gap = a - s
        rate = rhe(v * 10000, a)
        ok = (a - v + t) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_cnt": gap,
            "sig_bps": rate,
            "prov_pass": ok,
        }

    def fn_check_pcr_cred(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["accts_cnt"], 1, 500)
        v = u.int_in(d["vault_cnt"], 0, 500)
        p = u.int_in(d["plain_sec"], 0, 500)
        r = u.int_in(d["rot_days"], 1, 3650)
        if any(x is None for x in (n, v, p, r)) or v > n:
            return u.inv(tid, "bad_input")
        uv = n - v
        ok_r = r < 91
        return {
            "task_id": tid,
            "status": "valid",
            "unvaulted": uv,
            "rot_ok": ok_r,
            "hygiene_ok": (uv + p) == 0 and ok_r,
        }

    def fn_check_evd_cod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_cnt"], 1, 10000)
        c = u.int_in(d["codec_ok"], 0, 10000)
        a = u.int_in(d["av_hits"], 0, 10000)
        h = u.int_in(d["hash_ok"], 0, 10000)
        if any(x is None for x in (f, c, a, h)) or c > f or h > f:
            return u.inv(tid, "bad_input")
        d1 = f - c
        d2 = f - h
        return {
            "task_id": tid,
            "status": "valid",
            "bad_codec": d1,
            "miss_hash": d2,
            "admissible": (d1 + d2 + a) == 0,
        }

    def fn_check_csrd_idx(tid, d, u):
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
        q = u.int_in(d["dp_req"], 1, 5000)
        n = u.int_in(d["dp_done"], 0, 5000)
        e = u.int_in(d["evid_cnt"], 0, 5000)
        r = u.int_in(d["rev_done"], 0, 5000)
        if any(x is None for x in (q, n, e, r)) or n > q or e > n or r > n:
            return u.inv(tid, "bad_input")
        left = q - n
        pct = rhe(n * 10000, q)
        rdy = (left + (q - e) + (q - r)) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "dp_gap": left,
            "cov_bps": pct,
            "audit_rdy": rdy,
        }

    def fn_check_key_cer(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["quorum_m"], 1, 20)
        n = u.int_in(d["holders_n"], 1, 30)
        w = u.int_in(d["witness_cnt"], 0, 20)
        h = u.int_in(d["hsm_cnt"], 0, 20)
        if any(x is None for x in (m, n, w, h)) or m > n:
            return u.inv(tid, "bad_input")
        tol = n - m
        ok_q = (m > 1) and (n > 2)
        return {
            "task_id": tid,
            "status": "valid",
            "fault_tol": tol,
            "quorum_ok": ok_q,
            "cer_pass": ok_q and (w > 1) and (h > 0),
        }

    CHECK_FNS = {
        "leg-c2pa-content-cred-verify": fn_check_c2pa_vfy,
        "leg-court-api-pacer-credential": fn_check_pcr_cred,
        "leg-court-evidence-codec-gate": fn_check_evd_cod,
        "leg-csrd-esrs-evidence-index": fn_check_csrd_idx,
        "leg-cyber-escrow-key-ceremony": fn_check_key_cer,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_dest_crt(tid, d, u):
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
        m = u.int_in(d["media_cnt"], 1, 10000)
        p = u.int_in(d["purged_cnt"], 0, 10000)
        s = u.int_in(d["signed_cnt"], 0, 10000)
        l = u.int_in(d["days_late"], 0, 3650)
        if any(x is None for x in (m, p, s, l)) or p > m or s > m:
            return u.inv(tid, "bad_input")
        rem = m - p
        rate = rhe(s * 10000, m)
        return {
            "task_id": tid,
            "status": "valid",
            "unpurged": rem,
            "cert_bps": rate,
            "nist_pass": (rem + (m - s) + l) == 0,
        }

    def fn_check_lin_egr(tid, d, u):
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
        s = u.int_in(d["sinks_cnt"], 1, 5000)
        r = u.int_in(d["ropa_cnt"], 0, 5000)
        p = u.int_in(d["pii_sinks"], 0, 5000)
        o = u.int_in(d["orph_cnt"], 0, 5000)
        if any(x is None for x in (s, r, p, o)) or r > s or p > s or o > s:
            return u.inv(tid, "bad_input")
        gap = s - r
        pct = rhe(r * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "undecl": gap,
            "ropa_bps": pct,
            "egress_ok": (gap + o) == 0,
        }

    def fn_check_loc_rte(tid, d, u):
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
        t = u.int_in(d["ten_cnt"], 1, 10000)
        m = u.int_in(d["match_cnt"], 0, 10000)
        x = u.int_in(d["xborder"], 0, 10000)
        r = u.int_in(d["rep_cnt"], 0, 10000)
        if any(v is None for v in (t, m, x, r)) or m > t:
            return u.inv(tid, "bad_input")
        bad = t - m
        pct = rhe(m * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "mismatch": bad,
            "local_bps": pct,
            "res_pass": (bad + x) == 0,
        }

    def fn_check_db_mask(tid, d, u):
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
        p = u.int_in(d["pii_cols"], 1, 10000)
        m = u.int_in(d["mask_cols"], 0, 10000)
        a = u.int_in(d["admin_byp"], 0, 500)
        v = u.int_in(d["views_cnt"], 0, 5000)
        if any(x is None for x in (p, m, a, v)) or m > p:
            return u.inv(tid, "bad_input")
        exp_c = p - m
        rate = rhe(m * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "unmasked": exp_c,
            "mask_bps": rate,
            "ddl_pass": (exp_c + a) == 0,
        }

    def fn_check_dc_phys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cctv_days"], 1, 3650)
        b = u.int_in(d["badge_days"], 1, 3650)
        s = u.int_in(d["soc_mo"], 1, 60)
        e = u.int_in(d["escort_req"], 0, 100)
        if any(x is None for x in (c, b, s, e)):
            return u.inv(tid, "bad_input")
        v1 = c > 89
        v2 = b > 364
        v3 = s < 13
        return {
            "task_id": tid,
            "status": "valid",
            "cctv_ok": v1,
            "badge_ok": v2,
            "soc_ok": v3,
            "dc_pass": v1 and v2 and v3 and (e >= 1),
        }

    CHECK_FNS = {
        "leg-data-destruction-cert-audit": fn_check_dest_crt,
        "leg-data-lineage-orphan-egress": fn_check_lin_egr,
        "leg-data-localization-routing": fn_check_loc_rte,
        "leg-database-masking-policy-lint": fn_check_db_mask,
        "leg-dc-physical-sec-addendum": fn_check_dc_phys,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_ddos_sla(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["cap_gbps"], 10, 100000)
        t = u.int_in(d["ttm_sec"], 1, 3600)
        b = u.int_in(d["up_bps"], 9000, 10000)
        w = u.int_in(d["waf_rules"], 0, 10000)
        if any(x is None for x in (g, t, b, w)):
            return u.inv(tid, "bad_input")
        c1 = g > 999
        c2 = t < 31
        c3 = b > 9989
        return {
            "task_id": tid,
            "status": "valid",
            "cap_ok": c1,
            "ttm_ok": c2,
            "up_ok": c3,
            "edge_pass": c1 and c2 and c3 and (w >= 1),
        }

    def fn_check_dpa_toms(tid, d, u):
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
        r = u.int_in(d["ctrl_req"], 1, 500)
        m = u.int_in(d["ctrl_met"], 0, 500)
        s = u.int_in(d["subp_cnt"], 0, 500)
        h = u.int_in(d["notice_h"], 1, 720)
        if any(x is None for x in (r, m, s, h)) or m > r:
            return u.inv(tid, "bad_input")
        left = r - m
        pct = rhe(m * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_gap": left,
            "cov_bps": pct,
            "dpa_pass": (left == 0) and (h < 49),
        }

    def fn_check_dr_fail(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["act_rto"], 1, 100000)
        b = u.int_in(d["sla_rto"], 1, 100000)
        c = u.int_in(d["act_rpo"], 0, 100000)
        e = u.int_in(d["sla_rpo"], 1, 100000)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        g1 = a - b if a > b else 0
        g2 = c - e if c > e else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rto_gap": g1,
            "rpo_gap": g2,
            "dr_pass": (g1 + g2) == 0,
        }

    def fn_check_dsar_dag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tbl_cnt"], 1, 5000)
        f = u.int_in(d["fk_edges"], 0, 20000)
        c = u.int_in(d["cyc_cnt"], 0, 500)
        p = u.int_in(d["purged_t"], 0, 5000)
        if any(x is None for x in (t, f, c, p)) or p > t:
            return u.inv(tid, "bad_input")
        left = t - p
        acyc = c == 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_tbl": left,
            "dag_valid": acyc,
            "erasure_ok": (c + left) == 0,
        }

    def fn_check_dsar_exp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["flds_exp"], 0, 5000)
        r = u.int_in(d["flds_req"], 1, 5000)
        p = u.int_in(d["prop_leak"], 0, 1000)
        o = u.int_in(d["other_usr"], 0, 1000)
        if any(x is None for x in (e, r, p, o)):
            return u.inv(tid, "bad_input")
        gap = r - e if r > e else 0
        return {
            "task_id": tid,
            "status": "valid",
            "miss_flds": gap,
            "art20_pass": (gap + p + o) == 0,
        }

    CHECK_FNS = {
        "leg-ddos-waf-uptime-contract": fn_check_ddos_sla,
        "leg-dpa-breach-jurisdiction-map": fn_check_dpa_toms,
        "leg-dr-failover-report-verify": fn_check_dr_fail,
        "leg-dsar-erasure-dag-plan": fn_check_dsar_dag,
        "leg-dsar-portability-export": fn_check_dsar_exp,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_edisc_tx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_tx"], 1, 10000)
        p = u.int_in(d["pgp_cnt"], 0, 10000)
        s = u.int_in(d["sha_ok"], 0, 10000)
        v = u.int_in(d["tls_ver"], 10, 15)
        if any(x is None for x in (f, p, s, v)) or p > f or s > f:
            return u.inv(tid, "bad_input")
        d1 = f - p
        d2 = f - s
        return {
            "task_id": tid,
            "status": "valid",
            "unenc": d1,
            "bad_sha": d2,
            "tx_pass": (d1 + d2) == 0 and (v > 11),
        }

    def fn_check_fed_con(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["scan_days"], 1, 365)
        h = u.int_in(d["high_days"], 1, 365)
        m = u.int_in(d["mod_days"], 1, 365)
        l = u.int_in(d["low_days"], 1, 730)
        if any(x is None for x in (s, h, m, l)):
            return u.inv(tid, "bad_input")
        c1 = s < 31
        c2 = h < 31
        c3 = m < 91
        return {
            "task_id": tid,
            "status": "valid",
            "scan_ok": c1,
            "high_ok": c2,
            "mod_ok": c3,
            "conmon_ok": c1 and c2 and c3 and (l < 181),
        }

    def fn_check_frcp_scn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["ssn_hits"], 0, 5000)
        b = u.int_in(d["dob_hits"], 0, 5000)
        c = u.int_in(d["minor_hits"], 0, 5000)
        e = u.int_in(d["acct_hits"], 0, 5000)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        sm = sum((a, b, c, e))
        return {
            "task_id": tid,
            "status": "valid",
            "tot_hits": sm,
            "redact_req": sm >= 1,
            "filing_ok": not (sm >= 1),
        }

    def fn_check_git_cla(tid, d, u):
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
        c = u.int_in(d["comm_cnt"], 1, 50000)
        s = u.int_in(d["signed_c"], 0, 50000)
        l = u.int_in(d["cla_ok"], 0, 50000)
        k = u.int_in(d["unk_auth"], 0, 50000)
        if any(x is None for x in (c, s, l, k)) or s > c or l > c or k > c:
            return u.inv(tid, "bad_input")
        gap = c - s
        rate = rhe(s * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "unsig": gap,
            "sig_bps": rate,
            "repo_pass": (gap + (c - l) + k) == 0,
        }

    def fn_check_gh_org(tid, d, u):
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
        m = u.int_in(d["mems_cnt"], 1, 10000)
        f = u.int_in(d["mfa_cnt"], 0, 10000)
        r = u.int_in(d["repos_cnt"], 1, 10000)
        p = u.int_in(d["prot_cnt"], 0, 10000)
        k = u.int_in(d["pub_forks"], 0, 5000)
        if any(x is None for x in (m, f, r, p, k)) or f > m or p > r:
            return u.inv(tid, "bad_input")
        d1 = m - f
        d2 = r - p
        pct = rhe(f * 10000, m)
        return {
            "task_id": tid,
            "status": "valid",
            "no_mfa": d1,
            "unprot": d2,
            "mfa_bps": pct,
            "org_pass": (d1 + d2 + k) == 0,
        }

    CHECK_FNS = {
        "leg-ediscovery-vendor-transfer": fn_check_edisc_tx,
        "leg-fedramp-conmon-sla-check": fn_check_fed_con,
        "leg-frcp52-filing-privacy-scan": fn_check_frcp_scn,
        "leg-git-cla-signed-commit-audit": fn_check_git_cla,
        "leg-github-org-2fa-repo-audit": fn_check_gh_org,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Published media assets + C2PA JUMBF manifest dump to provenance signature": "leg-c2pa-content-cred-verify",
  "Litigation docket-sync service config JSON to PACER/ECF secret-hygiene": "leg-court-api-pacer-credential",
  "Trial multimedia evidence folder ffprobe + ClamAV dump to court-spec QA": "leg-court-evidence-codec-gate",
  "CSRD sustainability disclosure matrix to ESRS datapoint & audit trail": "leg-csrd-esrs-evidence-index",
  "Enterprise KMS/HSM custody agreement to quorum M-of-N & audit-witness JSON": "leg-cyber-escrow-key-ceremony",
  "Signed vendor deletion certificate + offboarding spec to NIST 800-88 check": "leg-data-destruction-cert-audit",
  "OpenLineage/dbt lineage graph JSON + RoPA sinks to undeclared egress": "leg-data-lineage-orphan-egress",
  "Tenant residency map + S3/DB region config to PIPL/DPDP/EU routing JSON": "leg-data-localization-routing",
  "Snowflake/Postgres dynamic masking DDL to unmasked PII-column gap audit": "leg-database-masking-policy-lint",
  "Colocation/datacenter MSA text to SOC 2, badge-log & CCTV SLA JSON": "leg-dc-physical-sec-addendum",
  "CDN/edge security contract text to DDoS mitigation Tbps, TTM & WAF JSON": "leg-ddos-waf-uptime-contract",
  "Vendor DPA security schedule to TOMs & technical-control annex audit": "leg-dpa-breach-jurisdiction-map",
  "Vendor annual DR test report + contract RTO/RPO to SLA pass/fail JSON": "leg-dr-failover-report-verify",
  "Microservice schema map + deletion request to FK-ordered purge DAG JSON": "leg-dsar-erasure-dag-plan",
  "Art. 20 user-data export JSON + schema spec to proprietary-leak audit": "leg-dsar-portability-export",
  "Opposing/vendor SFTP production transfer logs to PGP/TLS & SHA256 audit": "leg-ediscovery-vendor-transfer",
  "Gov-cloud MSA ConMon addendum to monthly scan & POA&M SLA JSON": "leg-fedramp-conmon-sla-check",
  "Court brief & exhibit PDF text to FRCP 5.2 SSN/DOB/minor/account scan": "leg-frcp52-filing-privacy-scan",
  "Enterprise repo commit log + GPG/SSH signer roster to unsigned/unknown": "leg-git-cla-signed-commit-audit",
  "GitHub org member & repo settings JSON to 2FA, branch-prot & fork audit": "leg-github-org-2fa-repo-audit"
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
