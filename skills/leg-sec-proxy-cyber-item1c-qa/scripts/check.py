#!/usr/bin/env python3
"""Clean-room independent verifier for leg-sec-proxy-cyber-item1c-qa."""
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
  "leg-sec-proxy-cyber-item1c-qa": "leg-sec-proxy-cyber-item1c-qa",
  "leg-sec-reg-sp-30d-breach": "leg-sec-reg-sp-30d-breach",
  "leg-sec-whistleblower-retal-log": "leg-sec-whistleblower-retal-log",
  "leg-security-md-rfc9116-lint": "leg-security-md-rfc9116-lint",
  "leg-security-questionnaire-delta": "leg-security-questionnaire-delta",
  "leg-shadow-ai-egress-audit": "leg-shadow-ai-egress-audit",
  "leg-shared-resp-matrix-audit": "leg-shared-resp-matrix-audit",
  "leg-siem-legal-hold-export-qa": "leg-siem-legal-hold-export-qa",
  "leg-siem-log-retention-sla": "leg-siem-log-retention-sla",
  "leg-siem-mtta-mttr-sla-audit": "leg-siem-mtta-mttr-sla-audit",
  "leg-siem-retention-cost-tier": "leg-siem-retention-cost-tier",
  "leg-signing-cert-hsm-custody": "leg-signing-cert-hsm-custody",
  "leg-slsa-supplychain-addendum": "leg-slsa-supplychain-addendum",
  "leg-soc2-breakglass-db-audit": "leg-soc2-breakglass-db-audit",
  "leg-software-bom-slsa-provenance": "leg-software-bom-slsa-provenance",
  "leg-sox-404-rollforward-calc": "leg-sox-404-rollforward-calc",
  "leg-sox-batch-job-exception": "leg-sox-batch-job-exception",
  "leg-sso-scim-commitment-check": "leg-sso-scim-commitment-check",
  "leg-staging-db-pii-scrub-scan": "leg-staging-db-pii-scrub-scan",
  "leg-subcontractor-isa-flowdown": "leg-subcontractor-isa-flowdown"
}
REQ_FIELDS = {
  "leg-sec-proxy-cyber-item1c-qa": [
    "claims_cnt",
    "evid_ok",
    "brd_mtgs",
    "ciso_rpt"
  ],
  "leg-sec-reg-sp-30d-breach": [
    "aff_cust",
    "notified",
    "elap_days",
    "ext_days"
  ],
  "leg-sec-whistleblower-retal-log": [
    "adv_acts",
    "wb_match",
    "win_days",
    "rev_done"
  ],
  "leg-security-md-rfc9116-lint": [
    "exp_days",
    "pgp_cnt",
    "cntct_cnt",
    "ack_hrs"
  ],
  "leg-security-questionnaire-delta": [
    "q_tot",
    "q_match",
    "hi_delta",
    "waiv_cnt"
  ],
  "leg-shadow-ai-egress-audit": [
    "req_tot",
    "appr_req",
    "pii_hits",
    "blk_cnt"
  ],
  "leg-shared-resp-matrix-audit": [
    "ctrl_tot",
    "csp_own",
    "cust_own",
    "shrd_own"
  ],
  "leg-siem-legal-hold-export-qa": [
    "exp_hrs",
    "cov_hrs",
    "drop_ev",
    "hash_ok"
  ],
  "leg-siem-log-retention-sla": [
    "hot_days",
    "cold_days",
    "src_tot",
    "otel_src"
  ],
  "leg-siem-mtta-mttr-sla-audit": [
    "mtta_min",
    "sla_ack",
    "mttr_min",
    "sla_res"
  ],
  "leg-siem-retention-cost-tier": [
    "idx_cnt",
    "under_idx",
    "gb_day",
    "cents_gb"
  ],
  "leg-signing-cert-hsm-custody": [
    "certs_cnt",
    "hsm_held",
    "rev_hrs",
    "exp_cnt"
  ],
  "leg-slsa-supplychain-addendum": [
    "slsa_lvl",
    "sig_cnt",
    "art_cnt",
    "cve_hrs"
  ],
  "leg-soc2-breakglass-db-audit": [
    "sess_cnt",
    "tkt_link",
    "appr_cnt",
    "dur_max"
  ],
  "leg-software-bom-slsa-provenance": [
    "art_tot",
    "prov_ok",
    "gpl_deps",
    "unk_deps"
  ],
  "leg-sox-404-rollforward-calc": [
    "int_samp",
    "rem_days",
    "tot_days",
    "exc_cnt"
  ],
  "leg-sox-batch-job-exception": [
    "jobs_run",
    "jobs_fail",
    "tkt_open",
    "res_ok"
  ],
  "leg-sso-scim-commitment-check": [
    "base_usd",
    "sso_usd",
    "saml_sup",
    "scim_sup"
  ],
  "leg-staging-db-pii-scrub-scan": [
    "tbl_scan",
    "pii_rows",
    "scrub_ok",
    "key_hits"
  ],
  "leg-subcontractor-isa-flowdown": [
    "prime_cl",
    "sub_cl",
    "brch_p",
    "brch_s"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-sec-proxy-cyber-item1c-qa": [
    "brd_mtgs",
    "ciso_rpt",
    "claims_cnt",
    "evid_ok"
  ],
  "leg-sec-reg-sp-30d-breach": [
    "aff_cust",
    "elap_days",
    "ext_days",
    "notified"
  ],
  "leg-sec-whistleblower-retal-log": [
    "adv_acts",
    "rev_done",
    "wb_match",
    "win_days"
  ],
  "leg-security-md-rfc9116-lint": [
    "ack_hrs",
    "cntct_cnt",
    "exp_days",
    "pgp_cnt"
  ],
  "leg-security-questionnaire-delta": [
    "hi_delta",
    "q_match",
    "q_tot",
    "waiv_cnt"
  ],
  "leg-shadow-ai-egress-audit": [
    "appr_req",
    "blk_cnt",
    "pii_hits",
    "req_tot"
  ],
  "leg-shared-resp-matrix-audit": [
    "csp_own",
    "ctrl_tot",
    "cust_own",
    "shrd_own"
  ],
  "leg-siem-legal-hold-export-qa": [
    "cov_hrs",
    "drop_ev",
    "exp_hrs",
    "hash_ok"
  ],
  "leg-siem-log-retention-sla": [
    "cold_days",
    "hot_days",
    "otel_src",
    "src_tot"
  ],
  "leg-siem-mtta-mttr-sla-audit": [
    "mtta_min",
    "mttr_min",
    "sla_ack",
    "sla_res"
  ],
  "leg-siem-retention-cost-tier": [
    "cents_gb",
    "gb_day",
    "idx_cnt",
    "under_idx"
  ],
  "leg-signing-cert-hsm-custody": [
    "certs_cnt",
    "exp_cnt",
    "hsm_held",
    "rev_hrs"
  ],
  "leg-slsa-supplychain-addendum": [
    "art_cnt",
    "cve_hrs",
    "sig_cnt",
    "slsa_lvl"
  ],
  "leg-soc2-breakglass-db-audit": [
    "appr_cnt",
    "dur_max",
    "sess_cnt",
    "tkt_link"
  ],
  "leg-software-bom-slsa-provenance": [
    "art_tot",
    "gpl_deps",
    "prov_ok",
    "unk_deps"
  ],
  "leg-sox-404-rollforward-calc": [
    "exc_cnt",
    "int_samp",
    "rem_days",
    "tot_days"
  ],
  "leg-sox-batch-job-exception": [
    "jobs_fail",
    "jobs_run",
    "res_ok",
    "tkt_open"
  ],
  "leg-sso-scim-commitment-check": [
    "base_usd",
    "saml_sup",
    "scim_sup",
    "sso_usd"
  ],
  "leg-staging-db-pii-scrub-scan": [
    "key_hits",
    "pii_rows",
    "scrub_ok",
    "tbl_scan"
  ],
  "leg-subcontractor-isa-flowdown": [
    "brch_p",
    "brch_s",
    "prime_cl",
    "sub_cl"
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

    def fn_check_sec_1c(tid, d, u):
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
        c = u.int_in(d["claims_cnt"], 1, 500)
        e = u.int_in(d["evid_ok"], 0, 500)
        m = u.int_in(d["brd_mtgs"], 0, 50)
        r = u.int_in(d["ciso_rpt"], 0, 50)
        if any(x is None for x in (c, e, m, r)) or e > c:
            return u.inv(tid, "bad_input")
        gap = c - e
        pct = rhe(e * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "unsup": gap,
            "evid_bps": pct,
            "item1c_ok": (gap == 0) and (m > 3) and (r > 3),
        }

    def fn_check_reg_sp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["aff_cust"], 1, 10**6)
        n = u.int_in(d["notified"], 0, 10**6)
        e = u.int_in(d["elap_days"], 0, 365)
        x = u.int_in(d["ext_days"], 0, 60)
        if any(v is None for v in (a, n, e, x)) or n > a:
            return u.inv(tid, "bad_input")
        rem = a - n
        cap = 30 + x
        return {
            "task_id": tid,
            "status": "valid",
            "pending": rem,
            "due_days": cap,
            "sla_pass": (rem == 0) and not (e > cap),
        }

    def fn_check_wb_ret(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["adv_acts"], 0, 5000)
        w = u.int_in(d["wb_match"], 0, 5000)
        n = u.int_in(d["win_days"], 1, 730)
        r = u.int_in(d["rev_done"], 0, 5000)
        if any(x is None for x in (a, w, n, r)) or w > a or r > w:
            return u.inv(tid, "bad_input")
        left = w - r
        rk = (w >= 1) and (n < 181)
        return {
            "task_id": tid,
            "status": "valid",
            "unrev": left,
            "retal_risk": rk,
            "clear_ok": not (left >= 1),
        }

    def fn_check_rfc_9116(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exp_days"], 0, 1000)
        p = u.int_in(d["pgp_cnt"], 0, 20)
        c = u.int_in(d["cntct_cnt"], 0, 20)
        h = u.int_in(d["ack_hrs"], 1, 720)
        if any(x is None for x in (e, p, c, h)):
            return u.inv(tid, "bad_input")
        ok_e = (e > 29) and (e < 366)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_ok": ok_e,
            "rfc_pass": ok_e and (p > 0) and (c > 0) and (h < 73),
        }

    def fn_check_sig_dlta(tid, d, u):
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
        t = u.int_in(d["q_tot"], 1, 1000)
        m = u.int_in(d["q_match"], 0, 1000)
        h = u.int_in(d["hi_delta"], 0, 1000)
        w = u.int_in(d["waiv_cnt"], 0, 1000)
        if any(x is None for x in (t, m, h, w)) or m > t or h > (t - m):
            return u.inv(tid, "bad_input")
        diff = t - m
        rate = rhe(m * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "deltas": diff,
            "match_bps": rate,
            "sig_pass": (h == 0) and not (diff > w),
        }

    CHECK_FNS = {
        "leg-sec-proxy-cyber-item1c-qa": fn_check_sec_1c,
        "leg-sec-reg-sp-30d-breach": fn_check_reg_sp,
        "leg-sec-whistleblower-retal-log": fn_check_wb_ret,
        "leg-security-md-rfc9116-lint": fn_check_rfc_9116,
        "leg-security-questionnaire-delta": fn_check_sig_dlta,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_shd_ai(tid, d, u):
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
        t = u.int_in(d["req_tot"], 1, 10**6)
        a = u.int_in(d["appr_req"], 0, 10**6)
        p = u.int_in(d["pii_hits"], 0, 10**6)
        b = u.int_in(d["blk_cnt"], 0, 10**6)
        if any(x is None for x in (t, a, p, b)) or a > t:
            return u.inv(tid, "bad_input")
        shd = t - a
        rate = rhe(a * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unappr": shd,
            "appr_bps": rate,
            "egress_ok": (shd + p) == 0,
        }

    def fn_check_srm_aud(tid, d, u):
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
        t = u.int_in(d["ctrl_tot"], 1, 2000)
        p = u.int_in(d["csp_own"], 0, 2000)
        c = u.int_in(d["cust_own"], 0, 2000)
        s = u.int_in(d["shrd_own"], 0, 2000)
        if any(x is None for x in (t, p, c, s)):
            return u.inv(tid, "bad_input")
        owned = p + c + s
        if owned > t:
            return u.inv(tid, "bad_input")
        gap = t - owned
        pct = rhe(owned * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "orphans": gap,
            "cov_bps": pct,
            "srm_pass": not (gap >= 1),
        }

    def fn_check_siem_lh(tid, d, u):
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
        e = u.int_in(d["exp_hrs"], 1, 10000)
        c = u.int_in(d["cov_hrs"], 0, 10000)
        dr = u.int_in(d["drop_ev"], 0, 10**6)
        h = u.int_in(d["hash_ok"], 0, 100)
        if any(x is None for x in (e, c, dr, h)) or c > e:
            return u.inv(tid, "bad_input")
        miss_h = e - c
        rate = rhe(c * 10000, e)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_hrs": miss_h,
            "cov_bps": rate,
            "exp_pass": (miss_h + dr) == 0 and (h > 0),
        }

    def fn_check_siem_ret(tid, d, u):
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
        h = u.int_in(d["hot_days"], 1, 3650)
        c = u.int_in(d["cold_days"], 1, 3650)
        t = u.int_in(d["src_tot"], 1, 500)
        o = u.int_in(d["otel_src"], 0, 500)
        if any(x is None for x in (h, c, t, o)) or o > t:
            return u.inv(tid, "bad_input")
        v1 = h > 89
        v2 = c > 364
        pct = rhe(o * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "hot_ok": v1,
            "cold_ok": v2,
            "otel_bps": pct,
            "ret_pass": v1 and v2 and ((t - o) == 0),
        }

    def fn_check_siem_sla(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["mtta_min"], 1, 100000)
        b = u.int_in(d["sla_ack"], 1, 100000)
        c = u.int_in(d["mttr_min"], 1, 100000)
        e = u.int_in(d["sla_res"], 1, 100000)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        g1 = a - b if a > b else 0
        g2 = c - e if c > e else 0
        return {
            "task_id": tid,
            "status": "valid",
            "ack_over": g1,
            "res_over": g2,
            "sla_pass": (g1 + g2) == 0,
        }

    CHECK_FNS = {
        "leg-shadow-ai-egress-audit": fn_check_shd_ai,
        "leg-shared-resp-matrix-audit": fn_check_srm_aud,
        "leg-siem-legal-hold-export-qa": fn_check_siem_lh,
        "leg-siem-log-retention-sla": fn_check_siem_ret,
        "leg-siem-mtta-mttr-sla-audit": fn_check_siem_sla,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_siem_cst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["idx_cnt"], 1, 1000)
        un = u.int_in(d["under_idx"], 0, 1000)
        g = u.int_in(d["gb_day"], 1, 100000)
        c = u.int_in(d["cents_gb"], 1, 10000)
        if any(x is None for x in (i, un, g, c)) or un > i:
            return u.inv(tid, "bad_input")
        daily = g * c
        monthly = 30 * daily
        return {
            "task_id": tid,
            "status": "valid",
            "day_cents": daily,
            "mo_cents": monthly,
            "tier_pass": not (un >= 1),
        }

    def fn_check_sig_hsm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["certs_cnt"], 1, 500)
        h = u.int_in(d["hsm_held"], 0, 500)
        r = u.int_in(d["rev_hrs"], 1, 720)
        e = u.int_in(d["exp_cnt"], 0, 500)
        if any(x is None for x in (c, h, r, e)) or h > c or e > c:
            return u.inv(tid, "bad_input")
        sw = c - h
        ok_r = r < 25
        return {
            "task_id": tid,
            "status": "valid",
            "soft_keys": sw,
            "rev_ok": ok_r,
            "cust_pass": (sw + e) == 0 and ok_r,
        }

    def fn_check_slsa_add(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["slsa_lvl"], 0, 4)
        s = u.int_in(d["sig_cnt"], 0, 5000)
        a = u.int_in(d["art_cnt"], 1, 5000)
        h = u.int_in(d["cve_hrs"], 1, 720)
        if any(x is None for x in (l, s, a, h)) or s > a:
            return u.inv(tid, "bad_input")
        gap = a - s
        ok_h = h < 25
        return {
            "task_id": tid,
            "status": "valid",
            "unsig": gap,
            "cve_ok": ok_h,
            "slsa_pass": (l > 2) and (gap == 0) and ok_h,
        }

    def fn_check_soc2_bg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sess_cnt"], 1, 5000)
        t = u.int_in(d["tkt_link"], 0, 5000)
        a = u.int_in(d["appr_cnt"], 0, 5000)
        m = u.int_in(d["dur_max"], 1, 1440)
        if any(x is None for x in (s, t, a, m)) or t > s or a > s:
            return u.inv(tid, "bad_input")
        g1 = s - t
        g2 = s - a
        return {
            "task_id": tid,
            "status": "valid",
            "unlinked": g1,
            "unappr": g2,
            "bg_pass": (g1 + g2) == 0 and (m < 241),
        }

    def fn_check_bom_slsa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["art_tot"], 1, 5000)
        p = u.int_in(d["prov_ok"], 0, 5000)
        g = u.int_in(d["gpl_deps"], 0, 500)
        k = u.int_in(d["unk_deps"], 0, 500)
        if any(x is None for x in (a, p, g, k)) or p > a:
            return u.inv(tid, "bad_input")
        gap = a - p
        rk = g + k
        return {
            "task_id": tid,
            "status": "valid",
            "miss_prov": gap,
            "ip_risk": rk,
            "ma_pass": (gap + rk) == 0,
        }

    CHECK_FNS = {
        "leg-siem-retention-cost-tier": fn_check_siem_cst,
        "leg-signing-cert-hsm-custody": fn_check_sig_hsm,
        "leg-slsa-supplychain-addendum": fn_check_slsa_add,
        "leg-soc2-breakglass-db-audit": fn_check_soc2_bg,
        "leg-software-bom-slsa-provenance": fn_check_bom_slsa,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_sox_rf(tid, d, u):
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
        s = u.int_in(d["int_samp"], 1, 500)
        r = u.int_in(d["rem_days"], 1, 365)
        t = u.int_in(d["tot_days"], 30, 366)
        e = u.int_in(d["exc_cnt"], 0, 500)
        if any(x is None for x in (s, r, t, e)) or r > t or e > s:
            return u.inv(tid, "bad_input")
        pr = rhe(s * r, t)
        if pr < 1:
            pr = 1
        add = pr + 2 * e
        return {
            "task_id": tid,
            "status": "valid",
            "rf_samp": add,
            "tot_samp": s + add,
            "clean_int": not (e >= 1),
        }

    def fn_check_sox_job(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["jobs_run"], 1, 100000)
        f = u.int_in(d["jobs_fail"], 0, 100000)
        t = u.int_in(d["tkt_open"], 0, 100000)
        r = u.int_in(d["res_ok"], 0, 100000)
        if any(x is None for x in (n, f, t, r)) or f > n or t > f or r > f:
            return u.inv(tid, "bad_input")
        g1 = f - t
        g2 = f - r
        return {
            "task_id": tid,
            "status": "valid",
            "untkt": g1,
            "unres": g2,
            "itgc_pass": (g1 + g2) == 0,
        }

    def fn_check_sso_scm(tid, d, u):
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
        b = u.int_in(d["base_usd"], 1, 10**7)
        x = u.int_in(d["sso_usd"], 0, 10**7)
        a = u.int_in(d["saml_sup"], 0, 100)
        c = u.int_in(d["scim_sup"], 0, 100)
        if any(v is None for v in (b, x, a, c)):
            return u.inv(tid, "bad_input")
        pct = rhe(x * 10000, b)
        free = x == 0
        return {
            "task_id": tid,
            "status": "valid",
            "tax_bps": pct,
            "no_tax": free,
            "sso_pass": (a > 0) and (c > 0) and free,
        }

    def fn_check_stg_pii(tid, d, u):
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
        t = u.int_in(d["tbl_scan"], 1, 5000)
        p = u.int_in(d["pii_rows"], 0, 10**7)
        s = u.int_in(d["scrub_ok"], 0, 10**7)
        k = u.int_in(d["key_hits"], 0, 5000)
        if any(x is None for x in (t, p, s, k)) or s > p:
            return u.inv(tid, "bad_input")
        unm = p - s
        rate = 10000 if p == 0 else rhe(s * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "raw_rows": unm,
            "scrub_bps": rate,
            "stg_pass": (unm + k) == 0,
        }

    def fn_check_sub_isa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prime_cl"], 1, 500)
        s = u.int_in(d["sub_cl"], 0, 500)
        a = u.int_in(d["brch_p"], 1, 720)
        b = u.int_in(d["brch_s"], 1, 720)
        if any(x is None for x in (p, s, a, b)) or s > p:
            return u.inv(tid, "bad_input")
        miss_c = p - s
        tm = not (b > a)
        return {
            "task_id": tid,
            "status": "valid",
            "cl_gap": miss_c,
            "clk_ok": tm,
            "flow_pass": (miss_c == 0) and tm,
        }

    CHECK_FNS = {
        "leg-sox-404-rollforward-calc": fn_check_sox_rf,
        "leg-sox-batch-job-exception": fn_check_sox_job,
        "leg-sso-scim-commitment-check": fn_check_sso_scm,
        "leg-staging-db-pii-scrub-scan": fn_check_stg_pii,
        "leg-subcontractor-isa-flowdown": fn_check_sub_isa,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "SEC 10-K Item 1C Cyber Governance draft vs board/CISO minutes to parity": "leg-sec-proxy-cyber-item1c-qa",
  "Broker-dealer/RIA breach log + customer list to Reg S-P 30-day SLA JSON": "leg-sec-reg-sp-30d-breach",
  "HR separation/demotion actions vs anonymous whistleblower log timestamps": "leg-sec-whistleblower-retal-log",
  "Repo /.well-known/security.txt & SECURITY.md to RFC 9116 & SLA lint": "leg-security-md-rfc9116-lint",
  "Vendor CAIQ/SIG responses vs executed ISA text to contradiction report": "leg-security-questionnaire-delta",
  "CASB/proxy egress logs JSONL + approved AI allowlist to unapproved LLM flag": "leg-shadow-ai-egress-audit",
  "Cloud Shared Responsibility Matrix text to orphan-control gap report JSON": "leg-shared-resp-matrix-audit",
  "Splunk/Sentinel legal-hold query export JSONL to zero-gap time coverage": "leg-siem-legal-hold-export-qa",
  "Security addendum logging clause to hot/cold retention & OTel/CEF JSON": "leg-siem-log-retention-sla",
  "SOC alert lifecycle JSONL to severity-tier MTTA/MTTR SLA breach report": "leg-siem-mtta-mttr-sla-audit",
  "Compliance log-retention matrix vs SIEM index config to under-retention": "leg-siem-retention-cost-tier",
  "Code-signing & EV cert audit logs JSON to HSM custody & revocation SLA": "leg-signing-cert-hsm-custody",
  "Software supply-chain addendum to SLSA level, signing & 24h CVE JSON": "leg-slsa-supplychain-addendum",
  "Production DB break-glass session logs vs incident tickets to linkage JSON": "leg-soc2-breakglass-db-audit",
  "Commercial software release manifest + SLSA intoto JSON to M&A IP check": "leg-software-bom-slsa-provenance",
  "Interim control sample logs + FY end date to SOX 404 roll-forward count": "leg-sox-404-rollforward-calc",
  "Quarter batch-scheduler logs + incident tickets to SOX ITGC failure audit": "leg-sox-batch-job-exception",
  "Enterprise SaaS security schedule to SAML/OIDC, SCIM & SSO-tax audit": "leg-sso-scim-commitment-check",
  "Staging/dev DB sample dump + schema to unmasked production PII leak JSON": "leg-staging-db-pii-scrub-scan",
  "Prime vendor ISA vs fourth-party subcontractor addendum to parity diff JSON": "leg-subcontractor-isa-flowdown"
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
