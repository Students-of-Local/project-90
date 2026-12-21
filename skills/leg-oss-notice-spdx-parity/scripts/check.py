#!/usr/bin/env python3
"""Clean-room independent verifier for leg-oss-notice-spdx-parity."""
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
  "leg-oss-notice-spdx-parity": "leg-oss-notice-spdx-parity",
  "leg-password-policy-nist80063b": "leg-password-policy-nist80063b",
  "leg-patent-draft-ai-leak-guard": "leg-patent-draft-ai-leak-guard",
  "leg-patent-ffl-export-clear": "leg-patent-ffl-export-clear",
  "leg-patent-inventor-depart-qa": "leg-patent-inventor-depart-qa",
  "leg-patent-it-airgap-vault-qa": "leg-patent-it-airgap-vault-qa",
  "leg-patent-license-audit-logs": "leg-patent-license-audit-logs",
  "leg-patent-ts-hmac-ledger-qa": "leg-patent-ts-hmac-ledger-qa",
  "leg-pci-643-script-integrity": "leg-pci-643-script-integrity",
  "leg-pci-aoc-responsibility-map": "leg-pci-aoc-responsibility-map",
  "leg-privileged-domain-allowlist": "leg-privileged-domain-allowlist",
  "leg-privileged-service-acct-key": "leg-privileged-service-acct-key",
  "leg-protective-order-purge-qa": "leg-protective-order-purge-qa",
  "leg-ransomware-ofac-sanction-qa": "leg-ransomware-ofac-sanction-qa",
  "leg-ropa-art30-processor-lint": "leg-ropa-art30-processor-lint",
  "leg-sbom-vex-exploit-status": "leg-sbom-vex-exploit-status",
  "leg-sca-subpoena-90d-preserve": "leg-sca-subpoena-90d-preserve",
  "leg-sealed-vs-public-leak-diff": "leg-sealed-vs-public-leak-diff",
  "leg-sec-8k-item105-clock": "leg-sec-8k-item105-clock",
  "leg-sec-audit-workpaper-lock": "leg-sec-audit-workpaper-lock"
}
REQ_FIELDS = {
  "leg-oss-notice-spdx-parity": [
    "sbom_pkgs",
    "not_pkgs",
    "spdx_ok",
    "extra_not"
  ],
  "leg-password-policy-nist80063b": [
    "min_len",
    "max_len",
    "rot_days",
    "breach_chk"
  ],
  "leg-patent-draft-ai-leak-guard": [
    "drafts_cnt",
    "prompt_hits",
    "ext_llm",
    "bar_risk"
  ],
  "leg-patent-ffl-export-clear": [
    "filings",
    "ffl_done",
    "eccn_cnt",
    "wait_days"
  ],
  "leg-patent-inventor-depart-qa": [
    "inv_cnt",
    "pend_pat",
    "asgn_done",
    "exit_int"
  ],
  "leg-patent-it-airgap-vault-qa": [
    "usr_cnt",
    "us_pers",
    "ext_acls",
    "mfa_cnt"
  ],
  "leg-patent-license-audit-logs": [
    "bill_calls",
    "log_calls",
    "sig_fail",
    "unit_cts"
  ],
  "leg-patent-ts-hmac-ledger-qa": [
    "recs_cnt",
    "tsa_ok",
    "hmac_ok",
    "drift_sec"
  ],
  "leg-pci-643-script-integrity": [
    "scripts_spec",
    "csp_spec"
  ],
  "leg-pci-aoc-responsibility-map": [
    "pci_ver",
    "req_tot",
    "req_cov",
    "age_days"
  ],
  "leg-privileged-domain-allowlist": [
    "msg_cnt",
    "cnsl_hits",
    "scr_cnt",
    "false_neg"
  ],
  "leg-privileged-service-acct-key": [
    "accts_cnt",
    "stat_keys",
    "no_owner",
    "old_keys"
  ],
  "leg-protective-order-purge-qa": [
    "vend_cnt",
    "cert_cnt",
    "log_ok",
    "late_cnt"
  ],
  "leg-ransomware-ofac-sanction-qa": [
    "wal_hits",
    "str_hits",
    "sdn_hits",
    "dem_usd"
  ],
  "leg-ropa-art30-processor-lint": [
    "act_cnt",
    "ctrl_ok",
    "cat_ok",
    "xfer_ok"
  ],
  "leg-sbom-vex-exploit-status": [
    "cve_tot",
    "not_aff",
    "fixed_cnt",
    "kev_cnt"
  ],
  "leg-sca-subpoena-90d-preserve": [
    "age_days",
    "ext_cnt",
    "purged_cnt",
    "open_req"
  ],
  "leg-sealed-vs-public-leak-diff": [
    "sec_toks",
    "red_toks",
    "meta_hits",
    "exh_leak"
  ],
  "leg-sec-8k-item105-clock": [
    "bus_days",
    "ag_delay",
    "filed_cnt",
    "ext_days"
  ],
  "leg-sec-audit-workpaper-lock": [
    "wp_cnt",
    "locked_c",
    "elap_days",
    "post_mod"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-oss-notice-spdx-parity": [
    "extra_not",
    "not_pkgs",
    "sbom_pkgs",
    "spdx_ok"
  ],
  "leg-password-policy-nist80063b": [
    "breach_chk",
    "max_len",
    "min_len",
    "rot_days"
  ],
  "leg-patent-draft-ai-leak-guard": [
    "bar_risk",
    "drafts_cnt",
    "ext_llm",
    "prompt_hits"
  ],
  "leg-patent-ffl-export-clear": [
    "eccn_cnt",
    "ffl_done",
    "filings",
    "wait_days"
  ],
  "leg-patent-inventor-depart-qa": [
    "asgn_done",
    "exit_int",
    "inv_cnt",
    "pend_pat"
  ],
  "leg-patent-it-airgap-vault-qa": [
    "ext_acls",
    "mfa_cnt",
    "us_pers",
    "usr_cnt"
  ],
  "leg-patent-license-audit-logs": [
    "bill_calls",
    "log_calls",
    "sig_fail",
    "unit_cts"
  ],
  "leg-patent-ts-hmac-ledger-qa": [
    "drift_sec",
    "hmac_ok",
    "recs_cnt",
    "tsa_ok"
  ],
  "leg-pci-643-script-integrity": [
    "csp_spec",
    "scripts_spec"
  ],
  "leg-pci-aoc-responsibility-map": [
    "age_days",
    "pci_ver",
    "req_cov",
    "req_tot"
  ],
  "leg-privileged-domain-allowlist": [
    "cnsl_hits",
    "false_neg",
    "msg_cnt",
    "scr_cnt"
  ],
  "leg-privileged-service-acct-key": [
    "accts_cnt",
    "no_owner",
    "old_keys",
    "stat_keys"
  ],
  "leg-protective-order-purge-qa": [
    "cert_cnt",
    "late_cnt",
    "log_ok",
    "vend_cnt"
  ],
  "leg-ransomware-ofac-sanction-qa": [
    "dem_usd",
    "sdn_hits",
    "str_hits",
    "wal_hits"
  ],
  "leg-ropa-art30-processor-lint": [
    "act_cnt",
    "cat_ok",
    "ctrl_ok",
    "xfer_ok"
  ],
  "leg-sbom-vex-exploit-status": [
    "cve_tot",
    "fixed_cnt",
    "kev_cnt",
    "not_aff"
  ],
  "leg-sca-subpoena-90d-preserve": [
    "age_days",
    "ext_cnt",
    "open_req",
    "purged_cnt"
  ],
  "leg-sealed-vs-public-leak-diff": [
    "exh_leak",
    "meta_hits",
    "red_toks",
    "sec_toks"
  ],
  "leg-sec-8k-item105-clock": [
    "ag_delay",
    "bus_days",
    "ext_days",
    "filed_cnt"
  ],
  "leg-sec-audit-workpaper-lock": [
    "elap_days",
    "locked_c",
    "post_mod",
    "wp_cnt"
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
        "spdx_not": "leg-oss-notice-spdx-parity",
        "pwd_63b": "leg-password-policy-nist80063b",
        "pat_leak": "leg-patent-draft-ai-leak-guard",
        "pat_ffl": "leg-patent-ffl-export-clear",
        "pat_dep": "leg-patent-inventor-depart-qa",
    }

    def fn_check_spdx_not(tid, d, u):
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
        s = u.int_in(d["sbom_pkgs"], 1, 10000)
        n = u.int_in(d["not_pkgs"], 0, 10000)
        x = u.int_in(d["spdx_ok"], 0, 10000)
        e = u.int_in(d["extra_not"], 0, 10000)
        if any(v is None for v in (s, n, x, e)) or n > s or x > s:
            return u.inv(tid, "bad_input")
        gap = s - n
        pct = rhe(x * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_not": gap,
            "spdx_bps": pct,
            "parity_ok": (gap + (s - x) + e) == 0,
        }

    def fn_check_pwd_63b(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["min_len"], 4, 64)
        b = u.int_in(d["max_len"], 8, 256)
        r = u.int_in(d["rot_days"], 0, 3650)
        c = u.int_in(d["breach_chk"], 0, 100)
        if any(x is None for x in (a, b, r, c)) or a > b:
            return u.inv(tid, "bad_input")
        ok_l = (a > 7) and (b > 63)
        ok_r = r == 0
        return {
            "task_id": tid,
            "status": "valid",
            "len_ok": ok_l,
            "no_forced_rot": ok_r,
            "nist_ok": ok_l and ok_r and (c > 0),
        }

    def fn_check_pat_leak(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["drafts_cnt"], 1, 2000)
        p = u.int_in(d["prompt_hits"], 0, 5000)
        e = u.int_in(d["ext_llm"], 0, 5000)
        r = u.int_in(d["bar_risk"], 0, 2000)
        if any(x is None for x in (n, p, e, r)) or e > p or r > n:
            return u.inv(tid, "bad_input")
        loc = p - e
        bad = (e + r) > 0
        return {
            "task_id": tid,
            "status": "valid",
            "int_hits": loc,
            "leak_alert": bad,
            "guard_pass": (e + r) == 0,
        }

    def fn_check_pat_ffl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["filings"], 1, 1000)
        dn = u.int_in(d["ffl_done"], 0, 1000)
        e = u.int_in(d["eccn_cnt"], 0, 1000)
        w = u.int_in(d["wait_days"], 0, 365)
        if any(x is None for x in (f, dn, e, w)) or dn > f or e > f:
            return u.inv(tid, "bad_input")
        rem = f - dn
        ok_e = True if e == 0 else w > 179
        return {
            "task_id": tid,
            "status": "valid",
            "pend_ffl": rem,
            "clear_ok": (rem == 0) and ok_e,
        }

    def fn_check_pat_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inv_cnt"], 1, 1000)
        p = u.int_in(d["pend_pat"], 0, 5000)
        a = u.int_in(d["asgn_done"], 0, 5000)
        e = u.int_in(d["exit_int"], 0, 1000)
        if any(x is None for x in (i, p, a, e)) or a > p or e > i:
            return u.inv(tid, "bad_input")
        d1 = p - a
        d2 = i - e
        return {
            "task_id": tid,
            "status": "valid",
            "unassigned": d1,
            "miss_exit": d2,
            "lock_pass": (d1 + d2) == 0,
        }

    CHECK_FNS = {
        "leg-oss-notice-spdx-parity": fn_check_spdx_not,
        "leg-password-policy-nist80063b": fn_check_pwd_63b,
        "leg-patent-draft-ai-leak-guard": fn_check_pat_leak,
        "leg-patent-ffl-export-clear": fn_check_pat_ffl,
        "leg-patent-inventor-depart-qa": fn_check_pat_dep,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "pat_vlt": "leg-patent-it-airgap-vault-qa",
        "pat_log": "leg-patent-license-audit-logs",
        "pat_tsa": "leg-patent-ts-hmac-ledger-qa",
        "pci_scr": "leg-pci-643-script-integrity",
        "pci_aoc": "leg-pci-aoc-responsibility-map",
    }

    def fn_check_pat_vlt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["usr_cnt"], 1, 5000)
        p = u.int_in(d["us_pers"], 0, 5000)
        e = u.int_in(d["ext_acls"], 0, 5000)
        m = u.int_in(d["mfa_cnt"], 0, 5000)
        if any(x is None for x in (n, p, e, m)) or p > n or m > n:
            return u.inv(tid, "bad_input")
        d1 = n - p
        d2 = n - m
        return {
            "task_id": tid,
            "status": "valid",
            "non_us": d1,
            "no_mfa": d2,
            "itar_pass": (d1 + d2 + e) == 0,
        }

    def fn_check_pat_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bill_calls"], 0, 10**7)
        l = u.int_in(d["log_calls"], 0, 10**7)
        s = u.int_in(d["sig_fail"], 0, 10**6)
        c = u.int_in(d["unit_cts"], 1, 10000)
        if any(x is None for x in (b, l, s, c)):
            return u.inv(tid, "bad_input")
        gap = l - b if l > b else 0
        fee = gap * c
        return {
            "task_id": tid,
            "status": "valid",
            "under_rep": gap,
            "owed_cts": fee,
            "tamper_flag": (gap + s) > 0,
        }

    def fn_check_pat_tsa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["recs_cnt"], 1, 10000)
        t = u.int_in(d["tsa_ok"], 0, 10000)
        h = u.int_in(d["hmac_ok"], 0, 10000)
        s = u.int_in(d["drift_sec"], 0, 3600)
        if any(x is None for x in (r, t, h, s)) or t > r or h > r:
            return u.inv(tid, "bad_input")
        d1 = r - t
        d2 = r - h
        return {
            "task_id": tid,
            "status": "valid",
            "bad_tsa": d1,
            "bad_hmac": d2,
            "ledger_ok": (d1 + d2) == 0 and (s < 61),
        }

    def fn_check_pci_scr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_raw, c_raw = d["scripts_spec"], d["csp_spec"]
        for val in (s_raw, c_raw):
            if type(val) is not str or not val.isascii() or "\n" in val or "\r" in val:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in val):
                return u.inv(tid, "bad_input")
            st = val.strip()
            if len(st) < 1 or len(st) > 2000:
                return u.inv(tid, "bad_input")
        rows = s_raw.strip().split("|")
        if len(rows) > 200:
            return u.inv(tid, "bad_input")
        srcs = set()
        miss_inv = []
        miss_sri = []
        for row in rows:
            r = row.strip()
            if not r:
                return u.inv(tid, "bad_input")
            mp = {}
            for seg in r.split(";"):
                sg = seg.strip()
                pos = sg.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = sg[:pos].strip(), sg[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 3 or not all(k in mp for k in ("src", "inv", "sri")):
                return u.inv(tid, "bad_input")
            nm = mp["src"]
            if len(nm) > 64 or " " in nm or nm in srcs:
                return u.inv(tid, "bad_input")
            ib = u.csv_bool(mp["inv"])
            sr = mp["sri"]
            if ib is None or sr not in ("sha256", "sha384", "sha512", "none"):
                return u.inv(tid, "bad_input")
            srcs.add(nm)
            if not ib:
                miss_inv.append(nm)
            if sr == "none":
                miss_sri.append(nm)
        cmp_d = {}
        for seg in c_raw.strip().split(";"):
            sg = seg.strip()
            pos = sg.find("=")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            fk, fv = sg[:pos].strip(), sg[pos + 1 :].strip()
            if not fk or not fv or fk in cmp_d:
                return u.inv(tid, "bad_input")
            cmp_d[fk] = fv
        if len(cmp_d) != 2 or "script_src" not in cmp_d or "hdr_mon" not in cmp_d:
            return u.inv(tid, "bad_input")
        mon = u.csv_bool(cmp_d["hdr_mon"])
        parts = [x.strip() for x in cmp_d["script_src"].split(",") if x.strip()]
        if mon is None or len(parts) == 0:
            return u.inv(tid, "bad_input")
        bad_csp = False
        for p in parts:
            if p in ("unsafe-inline", "unsafe-eval", "*"):
                bad_csp = True
        return {
            "task_id": tid,
            "status": "valid",
            "script_count": len(srcs),
            "uninventoried": sorted(miss_inv),
            "missing_sri": sorted(miss_sri),
            "unsafe_csp": bad_csp,
            "hdr_monitored": mon,
            "pci_pass": (len(miss_inv) == 0) and (len(miss_sri) == 0) and (not bad_csp) and mon,
        }

    def fn_check_pci_aoc(tid, d, u):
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
        v = u.int_in(d["pci_ver"], 30, 45)
        t = u.int_in(d["req_tot"], 1, 500)
        c = u.int_in(d["req_cov"], 0, 500)
        a = u.int_in(d["age_days"], 0, 1000)
        if any(x is None for x in (v, t, c, a)) or c > t:
            return u.inv(tid, "bad_input")
        rem = t - c
        pct = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "req_gap": rem,
            "cov_bps": pct,
            "aoc_pass": (v > 39) and (rem == 0) and (a < 366),
        }

    CHECK_FNS = {
        "leg-patent-it-airgap-vault-qa": fn_check_pat_vlt,
        "leg-patent-license-audit-logs": fn_check_pat_log,
        "leg-patent-ts-hmac-ledger-qa": fn_check_pat_tsa,
        "leg-pci-643-script-integrity": fn_check_pci_scr,
        "leg-pci-aoc-responsibility-map": fn_check_pci_aoc,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "prv_dom": "leg-privileged-domain-allowlist",
        "svc_key": "leg-privileged-service-acct-key",
        "po_prg": "leg-protective-order-purge-qa",
        "rns_ofc": "leg-ransomware-ofac-sanction-qa",
        "ropa_30": "leg-ropa-art30-processor-lint",
    }

    def fn_check_prv_dom(tid, d, u):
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
        m = u.int_in(d["msg_cnt"], 1, 100000)
        c = u.int_in(d["cnsl_hits"], 0, 100000)
        s = u.int_in(d["scr_cnt"], 0, 100000)
        f = u.int_in(d["false_neg"], 0, 10000)
        if any(x is None for x in (m, c, s, f)) or c > m or s > m:
            return u.inv(tid, "bad_input")
        gap = c - s if c > s else 0
        cap = s if s < c else c
        rate = 10000 if c == 0 else rhe(cap * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_scr": gap,
            "scr_bps": rate,
            "priv_pass": (gap + f) == 0,
        }

    def fn_check_svc_key(tid, d, u):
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
        a = u.int_in(d["accts_cnt"], 1, 10000)
        s = u.int_in(d["stat_keys"], 0, 10000)
        n = u.int_in(d["no_owner"], 0, 10000)
        o = u.int_in(d["old_keys"], 0, 10000)
        if any(x is None for x in (a, s, n, o)) or n > a or o > s:
            return u.inv(tid, "bad_input")
        tot = s + n
        pct = rhe((a - n) * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_cnt": tot,
            "clean_bps": pct,
            "sa_pass": tot == 0,
        }

    def fn_check_po_prg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vend_cnt"], 1, 1000)
        c = u.int_in(d["cert_cnt"], 0, 1000)
        l = u.int_in(d["log_ok"], 0, 1000)
        t = u.int_in(d["late_cnt"], 0, 1000)
        if any(x is None for x in (v, c, l, t)) or c > v or l > v or t > v:
            return u.inv(tid, "bad_input")
        g1 = v - c
        g2 = v - l
        return {
            "task_id": tid,
            "status": "valid",
            "miss_cert": g1,
            "miss_log": g2,
            "po_pass": (g1 + g2 + t) == 0,
        }

    def fn_check_rns_ofc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wal_hits"], 0, 500)
        s = u.int_in(d["str_hits"], 0, 500)
        n = u.int_in(d["sdn_hits"], 0, 500)
        m = u.int_in(d["dem_usd"], 0, 10**8)
        if any(x is None for x in (w, s, n, m)):
            return u.inv(tid, "bad_input")
        tot = sum((w, s, n))
        blk = tot >= 1
        return {
            "task_id": tid,
            "status": "valid",
            "match_sum": tot,
            "ofac_block": blk,
            "clear_pay": not blk,
        }

    def fn_check_ropa_30(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["act_cnt"], 1, 2000)
        c = u.int_in(d["ctrl_ok"], 0, 2000)
        t = u.int_in(d["cat_ok"], 0, 2000)
        x = u.int_in(d["xfer_ok"], 0, 2000)
        if any(v is None for v in (a, c, t, x)) or c > a or t > a or x > a:
            return u.inv(tid, "bad_input")
        tot = 3 * a - (c + t + x)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "art30_pass": not (tot >= 1),
        }

    CHECK_FNS = {
        "leg-privileged-domain-allowlist": fn_check_prv_dom,
        "leg-privileged-service-acct-key": fn_check_svc_key,
        "leg-protective-order-purge-qa": fn_check_po_prg,
        "leg-ransomware-ofac-sanction-qa": fn_check_rns_ofc,
        "leg-ropa-art30-processor-lint": fn_check_ropa_30,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sbom_vx": "leg-sbom-vex-exploit-status",
        "sca_90d": "leg-sca-subpoena-90d-preserve",
        "seal_df": "leg-sealed-vs-public-leak-diff",
        "sec_8k": "leg-sec-8k-item105-clock",
        "wp_lock": "leg-sec-audit-workpaper-lock",
    }

    def fn_check_sbom_vx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["cve_tot"], 0, 10000)
        n = u.int_in(d["not_aff"], 0, 10000)
        f = u.int_in(d["fixed_cnt"], 0, 10000)
        k = u.int_in(d["kev_cnt"], 0, 10000)
        if any(x is None for x in (t, n, f, k)) or (n + f) > t:
            return u.inv(tid, "bad_input")
        rem = t - (n + f)
        q0 = rem if rem <= k else k
        return {
            "task_id": tid,
            "status": "valid",
            "active_cve": rem,
            "p0_queue": q0,
            "vex_pass": not (rem >= 1),
        }

    def fn_check_sca_90d(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["age_days"], 0, 1000)
        e = u.int_in(d["ext_cnt"], 0, 5)
        p = u.int_in(d["purged_cnt"], 0, 1000)
        o = u.int_in(d["open_req"], 0, 1000)
        if any(x is None for x in (a, e, p, o)):
            return u.inv(tid, "bad_input")
        cap = 90 * (e + 1)
        past = a - cap if a > cap else 0
        return {
            "task_id": tid,
            "status": "valid",
            "limit_days": cap,
            "over_days": past,
            "must_purge": (past >= 1) and (o >= 1),
        }

    def fn_check_seal_df(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sec_toks"], 1, 5000)
        r = u.int_in(d["red_toks"], 0, 5000)
        m = u.int_in(d["meta_hits"], 0, 1000)
        e = u.int_in(d["exh_leak"], 0, 1000)
        if any(x is None for x in (s, r, m, e)) or r > s:
            return u.inv(tid, "bad_input")
        unr = s - r
        all_l = sum((unr, m, e))
        return {
            "task_id": tid,
            "status": "valid",
            "leaked_tok": unr,
            "tot_leaks": all_l,
            "seal_pass": not (all_l >= 1),
        }

    def fn_check_sec_8k(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bus_days"], 0, 100)
        a = u.int_in(d["ag_delay"], 0, 100)
        f = u.int_in(d["filed_cnt"], 0, 10)
        e = u.int_in(d["ext_days"], 0, 60)
        if any(x is None for x in (b, a, f, e)):
            return u.inv(tid, "bad_input")
        dl = 4
        if a >= 1:
            dl += e
        left = dl - b if dl > b else 0
        return {
            "task_id": tid,
            "status": "valid",
            "due_days": dl,
            "rem_days": left,
            "overdue": (b > dl) and (f == 0),
        }

    def fn_check_wp_lock(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wp_cnt"], 1, 5000)
        l = u.int_in(d["locked_c"], 0, 5000)
        e = u.int_in(d["elap_days"], 0, 365)
        p = u.int_in(d["post_mod"], 0, 5000)
        if any(x is None for x in (w, l, e, p)) or l > w:
            return u.inv(tid, "bad_input")
        opn = w - l
        left = 45 - e if e < 45 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unlocked": opn,
            "rem_days": left,
            "as1215_ok": (opn + p) == 0 and (e < 46),
        }

    CHECK_FNS = {
        "leg-sbom-vex-exploit-status": fn_check_sbom_vx,
        "leg-sca-subpoena-90d-preserve": fn_check_sca_90d,
        "leg-sealed-vs-public-leak-diff": fn_check_seal_df,
        "leg-sec-8k-item105-clock": fn_check_sec_8k,
        "leg-sec-audit-workpaper-lock": fn_check_wp_lock,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Release SBOM JSON vs shipped THIRD-PARTY-NOTICES.txt to attribution QA": "leg-oss-notice-spdx-parity",
  "Auth service config JSON to NIST SP 800-63B compliance diff": "leg-password-policy-nist80063b",
  "Unpublished invention disclosure files + CASB prompt logs to public-bar QA": "leg-patent-draft-ai-leak-guard",
  "Ex-US patent filing queue + inventor citizenship/tech ECCN to FFL gate": "leg-patent-ffl-export-clear",
  "Departing R&D inventor roster + pending patent queue to assignment lock": "leg-patent-inventor-depart-qa",
  "Pre-filing sensitive patent/defense IP vault ACLs to ITAR/EAR isolation": "leg-patent-it-airgap-vault-qa",
  "Metered SDK/API licensee billing telemetry vs signed audit logs to tamper": "leg-patent-license-audit-logs",
  "Defensive publication / timestamped disclosure log to RFC 3161 verify": "leg-patent-ts-hmac-ledger-qa",
  "Checkout HTML/CSP + payment-page script inventory to PCI 6.4.3 / 11.6.1": "leg-pci-643-script-integrity",
  "Payment processor PCI AoC + contract matrix to version & req coverage JSON": "leg-pci-aoc-responsibility-map",
  "eDiscovery corpus email domains + counsel list to auto-priv screen QA": "leg-privileged-domain-allowlist",
  "GCP/Azure/AWS service-account JSON to static-key & ownerless acct audit": "leg-privileged-service-acct-key",
  "Litigation protective-order purge certs + vendor deletion logs to parity": "leg-protective-order-purge-qa",
  "Threat-actor wallet/strain intelligence + OFAC list to ransom sanction": "leg-ransomware-ofac-sanction-qa",
  "Processor RoPA ledger JSON to GDPR Article 30(2) completeness audit": "leg-ropa-art30-processor-lint",
  "CycloneDX SBOM + OpenVEX JSON to active exploitable CVE priority queue": "leg-sbom-vex-exploit-status",
  "Law-enforcement 18 USC 2703(f) preservation log to 90d expiry & purge": "leg-sca-subpoena-90d-preserve",
  "Unredacted sealed brief vs public redacted text to secret-token leak QA": "leg-sealed-vs-public-leak-diff",
  "Cyber materiality determination timestamp + market calendar to 4-day 8-K": "leg-sec-8k-item105-clock",
  "PCAOB AS 1215 audit workpaper freeze log to 45-day documentation lock": "leg-sec-audit-workpaper-lock"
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
