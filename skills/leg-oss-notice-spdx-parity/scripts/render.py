#!/usr/bin/env python3
"""Deterministic renderer for leg-oss-notice-spdx-parity."""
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

    def fn_render_spdx_not(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["sbom_pkgs"], 1, 10000)
        np = u.int_in(d["not_pkgs"], 0, 10000)
        so = u.int_in(d["spdx_ok"], 0, 10000)
        en = u.int_in(d["extra_not"], 0, 10000)
        if None in (sp, np, so, en) or np > sp or so > sp:
            return u.inv(tid, "bad_input")
        mn = sp - np
        bps = u.div_he(so * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_not": mn,
            "spdx_bps": bps,
            "parity_ok": mn == 0 and so == sp and en == 0,
        }

    def fn_render_pwd_63b(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mn = u.int_in(d["min_len"], 4, 64)
        mx = u.int_in(d["max_len"], 8, 256)
        rd = u.int_in(d["rot_days"], 0, 3650)
        bc = u.int_in(d["breach_chk"], 0, 100)
        if None in (mn, mx, rd, bc) or mn > mx:
            return u.inv(tid, "bad_input")
        lok = mn >= 8 and mx >= 64
        nfr = rd == 0
        return {
            "task_id": tid,
            "status": "valid",
            "len_ok": lok,
            "no_forced_rot": nfr,
            "nist_ok": lok and nfr and bc >= 1,
        }

    def fn_render_pat_leak(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["drafts_cnt"], 1, 2000)
        ph = u.int_in(d["prompt_hits"], 0, 5000)
        el = u.int_in(d["ext_llm"], 0, 5000)
        br = u.int_in(d["bar_risk"], 0, 2000)
        if None in (dc, ph, el, br) or el > ph or br > dc:
            return u.inv(tid, "bad_input")
        ih = ph - el
        la = el > 0 or br > 0
        return {
            "task_id": tid,
            "status": "valid",
            "int_hits": ih,
            "leak_alert": la,
            "guard_pass": not la,
        }

    def fn_render_pat_ffl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["filings"], 1, 1000)
        fd = u.int_in(d["ffl_done"], 0, 1000)
        ec = u.int_in(d["eccn_cnt"], 0, 1000)
        wd = u.int_in(d["wait_days"], 0, 365)
        if None in (fl, fd, ec, wd) or fd > fl or ec > fl:
            return u.inv(tid, "bad_input")
        pf = fl - fd
        clr = pf == 0 and (ec == 0 or wd >= 180)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_ffl": pf,
            "clear_ok": clr,
        }

    def fn_render_pat_dep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["inv_cnt"], 1, 1000)
        pp = u.int_in(d["pend_pat"], 0, 5000)
        ad = u.int_in(d["asgn_done"], 0, 5000)
        ei = u.int_in(d["exit_int"], 0, 1000)
        if None in (ic, pp, ad, ei) or ad > pp or ei > ic:
            return u.inv(tid, "bad_input")
        ua = pp - ad
        me = ic - ei
        return {
            "task_id": tid,
            "status": "valid",
            "unassigned": ua,
            "miss_exit": me,
            "lock_pass": ua == 0 and me == 0,
        }

    RENDER_FNS = {
        "leg-oss-notice-spdx-parity": fn_render_spdx_not,
        "leg-password-policy-nist80063b": fn_render_pwd_63b,
        "leg-patent-draft-ai-leak-guard": fn_render_pat_leak,
        "leg-patent-ffl-export-clear": fn_render_pat_ffl,
        "leg-patent-inventor-depart-qa": fn_render_pat_dep,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "pat_vlt": "leg-patent-it-airgap-vault-qa",
        "pat_log": "leg-patent-license-audit-logs",
        "pat_tsa": "leg-patent-ts-hmac-ledger-qa",
        "pci_scr": "leg-pci-643-script-integrity",
        "pci_aoc": "leg-pci-aoc-responsibility-map",
    }

    def fn_render_pat_vlt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uc = u.int_in(d["usr_cnt"], 1, 5000)
        up = u.int_in(d["us_pers"], 0, 5000)
        ea = u.int_in(d["ext_acls"], 0, 5000)
        mc = u.int_in(d["mfa_cnt"], 0, 5000)
        if None in (uc, up, ea, mc) or up > uc or mc > uc:
            return u.inv(tid, "bad_input")
        nu = uc - up
        nm = uc - mc
        return {
            "task_id": tid,
            "status": "valid",
            "non_us": nu,
            "no_mfa": nm,
            "itar_pass": nu == 0 and ea == 0 and nm == 0,
        }

    def fn_render_pat_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bill_calls"], 0, 10**7)
        lc = u.int_in(d["log_calls"], 0, 10**7)
        sf = u.int_in(d["sig_fail"], 0, 10**6)
        uc = u.int_in(d["unit_cts"], 1, 10000)
        if None in (bc, lc, sf, uc):
            return u.inv(tid, "bad_input")
        ur = max(0, lc - bc)
        owed = ur * uc
        return {
            "task_id": tid,
            "status": "valid",
            "under_rep": ur,
            "owed_cts": owed,
            "tamper_flag": ur > 0 or sf > 0,
        }

    def fn_render_pat_tsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["recs_cnt"], 1, 10000)
        to = u.int_in(d["tsa_ok"], 0, 10000)
        ho = u.int_in(d["hmac_ok"], 0, 10000)
        ds = u.int_in(d["drift_sec"], 0, 3600)
        if None in (rc, to, ho, ds) or to > rc or ho > rc:
            return u.inv(tid, "bad_input")
        bt = rc - to
        bh = rc - ho
        return {
            "task_id": tid,
            "status": "valid",
            "bad_tsa": bt,
            "bad_hmac": bh,
            "ledger_ok": bt == 0 and bh == 0 and ds <= 60,
        }

    def fn_render_pci_scr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ss, cs = d["scripts_spec"], d["csp_spec"]
        for raw in (ss, cs):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if not (1 <= len(raw.strip()) <= 2000) or any(ord(c) < 32 or ord(c) == 127 for c in raw):
                return u.inv(tid, "bad_input")
        seen = set()
        uninv = []
        no_sri = []
        recs = [p.strip() for p in ss.strip().split("|")]
        if not recs or len(recs) > 200 or any(not p for p in recs):
            return u.inv(tid, "bad_input")
        for rec in recs:
            kv = {}
            for item in rec.split(";"):
                item = item.strip()
                if "=" not in item:
                    return u.inv(tid, "bad_input")
                k, v = item.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"src", "inv", "sri"}:
                return u.inv(tid, "bad_input")
            src, inv_s, sri_s = kv["src"], kv["inv"], kv["sri"]
            if len(src) > 64 or " " in src or src in seen:
                return u.inv(tid, "bad_input")
            inv_b = u.csv_bool(inv_s)
            if inv_b is None or sri_s not in ("sha256", "sha384", "sha512", "none"):
                return u.inv(tid, "bad_input")
            seen.add(src)
            if not inv_b:
                uninv.append(src)
            if sri_s == "none":
                no_sri.append(src)
        ckv = {}
        for item in cs.strip().split(";"):
            item = item.strip()
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in ckv:
                return u.inv(tid, "bad_input")
            ckv[k] = v
        if set(ckv.keys()) != {"script_src", "hdr_mon"}:
            return u.inv(tid, "bad_input")
        hdr_b = u.csv_bool(ckv["hdr_mon"])
        toks = [t.strip() for t in ckv["script_src"].split(",") if t.strip()]
        if hdr_b is None or not toks:
            return u.inv(tid, "bad_input")
        unsafe_csp = any(t in ("unsafe-inline", "unsafe-eval", "*") for t in toks)
        uninv.sort()
        no_sri.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "script_count": len(seen),
            "uninventoried": uninv,
            "missing_sri": no_sri,
            "unsafe_csp": unsafe_csp,
            "hdr_monitored": hdr_b,
            "pci_pass": (not uninv) and (not no_sri) and (not unsafe_csp) and hdr_b,
        }

    def fn_render_pci_aoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pv = u.int_in(d["pci_ver"], 30, 45)
        rt = u.int_in(d["req_tot"], 1, 500)
        rc = u.int_in(d["req_cov"], 0, 500)
        ad = u.int_in(d["age_days"], 0, 1000)
        if None in (pv, rt, rc, ad) or rc > rt:
            return u.inv(tid, "bad_input")
        gap = rt - rc
        bps = u.div_he(rc * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "req_gap": gap,
            "cov_bps": bps,
            "aoc_pass": pv >= 40 and gap == 0 and ad <= 365,
        }

    RENDER_FNS = {
        "leg-patent-it-airgap-vault-qa": fn_render_pat_vlt,
        "leg-patent-license-audit-logs": fn_render_pat_log,
        "leg-patent-ts-hmac-ledger-qa": fn_render_pat_tsa,
        "leg-pci-643-script-integrity": fn_render_pci_scr,
        "leg-pci-aoc-responsibility-map": fn_render_pci_aoc,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "prv_dom": "leg-privileged-domain-allowlist",
        "svc_key": "leg-privileged-service-acct-key",
        "po_prg": "leg-protective-order-purge-qa",
        "rns_ofc": "leg-ransomware-ofac-sanction-qa",
        "ropa_30": "leg-ropa-art30-processor-lint",
    }

    def fn_render_prv_dom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["msg_cnt"], 1, 100000)
        ch = u.int_in(d["cnsl_hits"], 0, 100000)
        sc = u.int_in(d["scr_cnt"], 0, 100000)
        fn = u.int_in(d["false_neg"], 0, 10000)
        if None in (mc, ch, sc, fn) or ch > mc or sc > mc:
            return u.inv(tid, "bad_input")
        ms = max(0, ch - sc)
        bps = u.div_he(min(sc, ch) * 10000, ch) if ch > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "miss_scr": ms,
            "scr_bps": bps,
            "priv_pass": ms == 0 and fn == 0,
        }

    def fn_render_svc_key(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["accts_cnt"], 1, 10000)
        sk = u.int_in(d["stat_keys"], 0, 10000)
        no = u.int_in(d["no_owner"], 0, 10000)
        ok = u.int_in(d["old_keys"], 0, 10000)
        if None in (ac, sk, no, ok) or no > ac or ok > sk:
            return u.inv(tid, "bad_input")
        rk = sk + no
        bps = u.div_he((ac - no) * 10000, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_cnt": rk,
            "clean_bps": bps,
            "sa_pass": sk == 0 and no == 0,
        }

    def fn_render_po_prg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["vend_cnt"], 1, 1000)
        cc = u.int_in(d["cert_cnt"], 0, 1000)
        lo = u.int_in(d["log_ok"], 0, 1000)
        lc = u.int_in(d["late_cnt"], 0, 1000)
        if None in (vc, cc, lo, lc) or cc > vc or lo > vc or lc > vc:
            return u.inv(tid, "bad_input")
        mc = vc - cc
        ml = vc - lo
        return {
            "task_id": tid,
            "status": "valid",
            "miss_cert": mc,
            "miss_log": ml,
            "po_pass": mc == 0 and ml == 0 and lc == 0,
        }

    def fn_render_rns_ofc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wh = u.int_in(d["wal_hits"], 0, 500)
        sh = u.int_in(d["str_hits"], 0, 500)
        sd = u.int_in(d["sdn_hits"], 0, 500)
        du = u.int_in(d["dem_usd"], 0, 10**8)
        if None in (wh, sh, sd, du):
            return u.inv(tid, "bad_input")
        ms = wh + sh + sd
        return {
            "task_id": tid,
            "status": "valid",
            "match_sum": ms,
            "ofac_block": ms > 0,
            "clear_pay": ms == 0,
        }

    def fn_render_ropa_30(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["act_cnt"], 1, 2000)
        co = u.int_in(d["ctrl_ok"], 0, 2000)
        ca = u.int_in(d["cat_ok"], 0, 2000)
        xf = u.int_in(d["xfer_ok"], 0, 2000)
        if None in (ac, co, ca, xf) or co > ac or ca > ac or xf > ac:
            return u.inv(tid, "bad_input")
        gs = (ac - co) + (ac - ca) + (ac - xf)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "art30_pass": gs == 0,
        }

    RENDER_FNS = {
        "leg-privileged-domain-allowlist": fn_render_prv_dom,
        "leg-privileged-service-acct-key": fn_render_svc_key,
        "leg-protective-order-purge-qa": fn_render_po_prg,
        "leg-ransomware-ofac-sanction-qa": fn_render_rns_ofc,
        "leg-ropa-art30-processor-lint": fn_render_ropa_30,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sbom_vx": "leg-sbom-vex-exploit-status",
        "sca_90d": "leg-sca-subpoena-90d-preserve",
        "seal_df": "leg-sealed-vs-public-leak-diff",
        "sec_8k": "leg-sec-8k-item105-clock",
        "wp_lock": "leg-sec-audit-workpaper-lock",
    }

    def fn_render_sbom_vx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cve_tot"], 0, 10000)
        na = u.int_in(d["not_aff"], 0, 10000)
        fc = u.int_in(d["fixed_cnt"], 0, 10000)
        kc = u.int_in(d["kev_cnt"], 0, 10000)
        if None in (ct, na, fc, kc) or na + fc > ct:
            return u.inv(tid, "bad_input")
        act = ct - na - fc
        p0 = min(act, kc)
        return {
            "task_id": tid,
            "status": "valid",
            "active_cve": act,
            "p0_queue": p0,
            "vex_pass": act == 0,
        }

    def fn_render_sca_90d(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ad = u.int_in(d["age_days"], 0, 1000)
        ec = u.int_in(d["ext_cnt"], 0, 5)
        pc = u.int_in(d["purged_cnt"], 0, 1000)
        oq = u.int_in(d["open_req"], 0, 1000)
        if None in (ad, ec, pc, oq):
            return u.inv(tid, "bad_input")
        lim = 90 + ec * 90
        ov = max(0, ad - lim)
        return {
            "task_id": tid,
            "status": "valid",
            "limit_days": lim,
            "over_days": ov,
            "must_purge": ov > 0 and oq > 0,
        }

    def fn_render_seal_df(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sec_toks"], 1, 5000)
        rt = u.int_in(d["red_toks"], 0, 5000)
        mh = u.int_in(d["meta_hits"], 0, 1000)
        el = u.int_in(d["exh_leak"], 0, 1000)
        if None in (st, rt, mh, el) or rt > st:
            return u.inv(tid, "bad_input")
        lk = st - rt
        tl = lk + mh + el
        return {
            "task_id": tid,
            "status": "valid",
            "leaked_tok": lk,
            "tot_leaks": tl,
            "seal_pass": tl == 0,
        }

    def fn_render_sec_8k(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["bus_days"], 0, 100)
        ag = u.int_in(d["ag_delay"], 0, 100)
        fc = u.int_in(d["filed_cnt"], 0, 10)
        ed = u.int_in(d["ext_days"], 0, 60)
        if None in (bd, ag, fc, ed):
            return u.inv(tid, "bad_input")
        due = 4 + (ed if ag > 0 else 0)
        rem = max(0, due - bd)
        return {
            "task_id": tid,
            "status": "valid",
            "due_days": due,
            "rem_days": rem,
            "overdue": bd > due and fc == 0,
        }

    def fn_render_wp_lock(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wc = u.int_in(d["wp_cnt"], 1, 5000)
        lc = u.int_in(d["locked_c"], 0, 5000)
        ed = u.int_in(d["elap_days"], 0, 365)
        pm = u.int_in(d["post_mod"], 0, 5000)
        if None in (wc, lc, ed, pm) or lc > wc:
            return u.inv(tid, "bad_input")
        un = wc - lc
        rem = max(0, 45 - ed)
        return {
            "task_id": tid,
            "status": "valid",
            "unlocked": un,
            "rem_days": rem,
            "as1215_ok": un == 0 and ed <= 45 and pm == 0,
        }

    RENDER_FNS = {
        "leg-sbom-vex-exploit-status": fn_render_sbom_vx,
        "leg-sca-subpoena-90d-preserve": fn_render_sca_90d,
        "leg-sealed-vs-public-leak-diff": fn_render_seal_df,
        "leg-sec-8k-item105-clock": fn_render_sec_8k,
        "leg-sec-audit-workpaper-lock": fn_render_wp_lock,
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
