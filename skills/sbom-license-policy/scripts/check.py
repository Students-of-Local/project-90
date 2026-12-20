#!/usr/bin/env python3
"""Clean-room independent verifier for sbom-license-policy."""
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
  "sbom-license-policy": "sbom-license-policy",
  "sec-age-ssh-recipient-audit": "sec-age-ssh-recipient-audit",
  "sec-api-key-prefix-format": "sec-api-key-prefix-format",
  "sec-auditd-syscall-extract": "sec-auditd-syscall-extract",
  "sec-authlog-bruteforce-triage": "sec-authlog-bruteforce-triage",
  "sec-aws-cognito-pool-audit": "sec-aws-cognito-pool-audit",
  "sec-aws-ebs-rds-encrypt-audit": "sec-aws-ebs-rds-encrypt-audit",
  "sec-aws-iam-boundary-check": "sec-aws-iam-boundary-check",
  "sec-aws-iam-trust-policy-audit": "sec-aws-iam-trust-policy-audit",
  "sec-aws-scp-guardrail-lint": "sec-aws-scp-guardrail-lint",
  "sec-aws-secrets-rotation-cfg": "sec-aws-secrets-rotation-cfg",
  "sec-aws-sg-unrestricted": "sec-aws-sg-unrestricted",
  "sec-aws-sts-session-policy": "sec-aws-sts-session-policy",
  "sec-azure-blob-sas-audit": "sec-azure-blob-sas-audit",
  "sec-azure-nsg-priority-audit": "sec-azure-nsg-priority-audit",
  "sec-azure-rbac-custom-role": "sec-azure-rbac-custom-role",
  "sec-binary-hardening-checksec": "sec-binary-hardening-checksec",
  "sec-bug-bounty-scope-check": "sec-bug-bounty-scope-check",
  "sec-caa-dns-record-audit": "sec-caa-dns-record-audit",
  "sec-cargo-deny-advisory": "sec-cargo-deny-advisory"
}
REQ_FIELDS = {
  "sbom-license-policy": [
    "pkgs_tot",
    "allow_cnt",
    "copy_cnt",
    "unk_cnt"
  ],
  "sec-age-ssh-recipient-audit": [
    "keys_tot",
    "ed_cnt",
    "rsa_weak",
    "bad_fmt"
  ],
  "sec-api-key-prefix-format": [
    "ent_bits",
    "pref_len",
    "chk_bits",
    "tot_len"
  ],
  "sec-auditd-syscall-extract": [
    "ev_tot",
    "exec_cnt",
    "sens_rd",
    "root_esc"
  ],
  "sec-authlog-bruteforce-triage": [
    "fail_cnt",
    "uniq_ips",
    "succ_aft",
    "root_ok"
  ],
  "sec-aws-cognito-pool-audit": [
    "min_len",
    "mfa_pct",
    "sym_req",
    "num_req"
  ],
  "sec-aws-ebs-rds-encrypt-audit": [
    "vols_tot",
    "vols_enc",
    "dbs_tot",
    "dbs_enc"
  ],
  "sec-aws-iam-boundary-check": [
    "pol_act",
    "bnd_act",
    "eff_act",
    "deny_act"
  ],
  "sec-aws-iam-trust-policy-audit": [
    "roles_tot",
    "ext_id_ok",
    "src_arn",
    "wild_prn"
  ],
  "sec-aws-scp-guardrail-lint": [
    "size_b",
    "deny_cnt",
    "ou_cov",
    "ou_tot"
  ],
  "sec-aws-secrets-rotation-cfg": [
    "sec_tot",
    "rot_on",
    "max_days",
    "stale_cnt"
  ],
  "sec-aws-sg-unrestricted": [
    "rules_tot",
    "open_ssh",
    "open_rdp",
    "open_db"
  ],
  "sec-aws-sts-session-policy": [
    "dur_sec",
    "max_sec",
    "pol_bytes",
    "wild_cnt"
  ],
  "sec-azure-blob-sas-audit": [
    "tok_tot",
    "https_ok",
    "max_hrs",
    "acct_sas"
  ],
  "sec-azure-nsg-priority-audit": [
    "rules_cnt",
    "coll_cnt",
    "shad_cnt",
    "any_allow"
  ],
  "sec-azure-rbac-custom-role": [
    "roles_cnt",
    "wild_act",
    "root_scp",
    "not_act"
  ],
  "sec-binary-hardening-checksec": [
    "checksec_rpt"
  ],
  "sec-bug-bounty-scope-check": [
    "tgts_tot",
    "in_scp",
    "oos_cnt",
    "wild_cnt"
  ],
  "sec-caa-dns-record-audit": [
    "doms_tot",
    "caa_ok",
    "iodef_ok",
    "unk_ca"
  ],
  "sec-cargo-deny-advisory": [
    "audit_spec"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sbom-license-policy": [
    "allow_cnt",
    "copy_cnt",
    "pkgs_tot",
    "unk_cnt"
  ],
  "sec-age-ssh-recipient-audit": [
    "bad_fmt",
    "ed_cnt",
    "keys_tot",
    "rsa_weak"
  ],
  "sec-api-key-prefix-format": [
    "chk_bits",
    "ent_bits",
    "pref_len",
    "tot_len"
  ],
  "sec-auditd-syscall-extract": [
    "ev_tot",
    "exec_cnt",
    "root_esc",
    "sens_rd"
  ],
  "sec-authlog-bruteforce-triage": [
    "fail_cnt",
    "root_ok",
    "succ_aft",
    "uniq_ips"
  ],
  "sec-aws-cognito-pool-audit": [
    "mfa_pct",
    "min_len",
    "num_req",
    "sym_req"
  ],
  "sec-aws-ebs-rds-encrypt-audit": [
    "dbs_enc",
    "dbs_tot",
    "vols_enc",
    "vols_tot"
  ],
  "sec-aws-iam-boundary-check": [
    "bnd_act",
    "deny_act",
    "eff_act",
    "pol_act"
  ],
  "sec-aws-iam-trust-policy-audit": [
    "ext_id_ok",
    "roles_tot",
    "src_arn",
    "wild_prn"
  ],
  "sec-aws-scp-guardrail-lint": [
    "deny_cnt",
    "ou_cov",
    "ou_tot",
    "size_b"
  ],
  "sec-aws-secrets-rotation-cfg": [
    "max_days",
    "rot_on",
    "sec_tot",
    "stale_cnt"
  ],
  "sec-aws-sg-unrestricted": [
    "open_db",
    "open_rdp",
    "open_ssh",
    "rules_tot"
  ],
  "sec-aws-sts-session-policy": [
    "dur_sec",
    "max_sec",
    "pol_bytes",
    "wild_cnt"
  ],
  "sec-azure-blob-sas-audit": [
    "acct_sas",
    "https_ok",
    "max_hrs",
    "tok_tot"
  ],
  "sec-azure-nsg-priority-audit": [
    "any_allow",
    "coll_cnt",
    "rules_cnt",
    "shad_cnt"
  ],
  "sec-azure-rbac-custom-role": [
    "not_act",
    "roles_cnt",
    "root_scp",
    "wild_act"
  ],
  "sec-binary-hardening-checksec": [
    "checksec_rpt"
  ],
  "sec-bug-bounty-scope-check": [
    "in_scp",
    "oos_cnt",
    "tgts_tot",
    "wild_cnt"
  ],
  "sec-caa-dns-record-audit": [
    "caa_ok",
    "doms_tot",
    "iodef_ok",
    "unk_ca"
  ],
  "sec-cargo-deny-advisory": [
    "audit_spec"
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
        "sbm_lic": "sbom-license-policy",
        "ssh_rec": "sec-age-ssh-recipient-audit",
        "api_key": "sec-api-key-prefix-format",
        "aud_sys": "sec-auditd-syscall-extract",
        "ssh_bf": "sec-authlog-bruteforce-triage",
    }

    def fn_check_sbm_lic(tid, d, u):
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
        t = u.int_in(d["pkgs_tot"], 1, 10000)
        a = u.int_in(d["allow_cnt"], 0, 10000)
        c = u.int_in(d["copy_cnt"], 0, 10000)
        k = u.int_in(d["unk_cnt"], 0, 10000)
        if any(x is None for x in (t, a, c, k)) or (a + c + k) > t:
            return u.inv(tid, "bad_input")
        rem = t - (a + c + k)
        rate = rhe(a * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "other_cnt": rem,
            "allow_bps": rate,
            "lic_pass": (c + k) == 0,
        }

    def fn_check_ssh_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["keys_tot"], 1, 5000)
        e = u.int_in(d["ed_cnt"], 0, 5000)
        w = u.int_in(d["rsa_weak"], 0, 5000)
        b = u.int_in(d["bad_fmt"], 0, 5000)
        if any(x is None for x in (t, e, w, b)) or (e + w + b) > t:
            return u.inv(tid, "bad_input")
        rsa_ok = t - (e + w + b)
        return {
            "task_id": tid,
            "status": "valid",
            "strong_rsa": rsa_ok,
            "key_pass": (w + b) == 0,
        }

    def fn_check_api_key(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ent_bits"], 32, 512)
        p = u.int_in(d["pref_len"], 0, 32)
        c = u.int_in(d["chk_bits"], 0, 64)
        t = u.int_in(d["tot_len"], 16, 256)
        if any(x is None for x in (e, p, c, t)):
            return u.inv(tid, "bad_input")
        c1 = e > 127
        c2 = p > 2
        c3 = c > 15
        return {
            "task_id": tid,
            "status": "valid",
            "ent_ok": c1,
            "pref_ok": c2,
            "chk_ok": c3,
            "key_pass": c1 and c2 and c3 and (t > 31),
        }

    def fn_check_aud_sys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ev_tot"], 1, 100000)
        e = u.int_in(d["exec_cnt"], 0, 50000)
        s = u.int_in(d["sens_rd"], 0, 50000)
        r = u.int_in(d["root_esc"], 0, 5000)
        if any(x is None for x in (t, e, s, r)) or e > t:
            return u.inv(tid, "bad_input")
        al = s + r
        return {
            "task_id": tid,
            "status": "valid",
            "alert_cnt": al,
            "crit_flag": r >= 1,
            "host_ok": not (al >= 1),
        }

    def fn_check_ssh_bf(tid, d, u):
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
        f = u.int_in(d["fail_cnt"], 0, 100000)
        i = u.int_in(d["uniq_ips"], 0, 10000)
        s = u.int_in(d["succ_aft"], 0, 5000)
        r = u.int_in(d["root_ok"], 0, 1000)
        if any(x is None for x in (f, i, s, r)):
            return u.inv(tid, "bad_input")
        per = 0 if i == 0 else rhe(f, i)
        pwn = (s + r) > 0
        return {
            "task_id": tid,
            "status": "valid",
            "avg_ip": per,
            "compromise": pwn,
            "bf_alert": pwn or (f > 49),
        }

    CHECK_FNS = {
        "sbom-license-policy": fn_check_sbm_lic,
        "sec-age-ssh-recipient-audit": fn_check_ssh_rec,
        "sec-api-key-prefix-format": fn_check_api_key,
        "sec-auditd-syscall-extract": fn_check_aud_sys,
        "sec-authlog-bruteforce-triage": fn_check_ssh_bf,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "cog_aud": "sec-aws-cognito-pool-audit",
        "ebs_enc": "sec-aws-ebs-rds-encrypt-audit",
        "iam_bnd": "sec-aws-iam-boundary-check",
        "iam_trs": "sec-aws-iam-trust-policy-audit",
        "aws_scp": "sec-aws-scp-guardrail-lint",
    }

    def fn_check_cog_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["min_len"], 6, 99)
        m = u.int_in(d["mfa_pct"], 0, 100)
        s = u.int_in(d["sym_req"], 0, 100)
        n = u.int_in(d["num_req"], 0, 100)
        if any(x is None for x in (l, m, s, n)):
            return u.inv(tid, "bad_input")
        c1 = l > 11
        c2 = m > 99
        return {
            "task_id": tid,
            "status": "valid",
            "len_ok": c1,
            "mfa_ok": c2,
            "pool_pass": c1 and c2 and (s > 0) and (n > 0),
        }

    def fn_check_ebs_enc(tid, d, u):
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
        v1 = u.int_in(d["vols_tot"], 1, 10000)
        v2 = u.int_in(d["vols_enc"], 0, 10000)
        b1 = u.int_in(d["dbs_tot"], 1, 5000)
        b2 = u.int_in(d["dbs_enc"], 0, 5000)
        if any(x is None for x in (v1, v2, b1, b2)) or v2 > v1 or b2 > b1:
            return u.inv(tid, "bad_input")
        g1 = v1 - v2
        g2 = b1 - b2
        rate = rhe((v2 + b2) * 10000, v1 + b1)
        return {
            "task_id": tid,
            "status": "valid",
            "unenc_vol": g1,
            "unenc_db": g2,
            "enc_bps": rate,
            "enc_pass": (g1 + g2) == 0,
        }

    def fn_check_iam_bnd(tid, d, u):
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
        p = u.int_in(d["pol_act"], 1, 5000)
        b = u.int_in(d["bnd_act"], 0, 5000)
        e = u.int_in(d["eff_act"], 0, 5000)
        n = u.int_in(d["deny_act"], 0, 5000)
        if any(x is None for x in (p, b, e, n)) or e > p:
            return u.inv(tid, "bad_input")
        cut = p - e
        pct = rhe(e * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "blocked_a": cut,
            "eff_bps": pct,
            "bnd_ok": (b >= 1) and not (e > b),
        }

    def fn_check_iam_trs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["roles_tot"], 1, 5000)
        e = u.int_in(d["ext_id_ok"], 0, 5000)
        a = u.int_in(d["src_arn"], 0, 5000)
        w = u.int_in(d["wild_prn"], 0, 5000)
        if any(x is None for x in (r, e, a, w)) or e > r or a > r or w > r:
            return u.inv(tid, "bad_input")
        d1 = r - e
        d2 = r - a
        return {
            "task_id": tid,
            "status": "valid",
            "no_eid": d1,
            "no_arn": d2,
            "trust_ok": (d1 + d2 + w) == 0,
        }

    def fn_check_aws_scp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["size_b"], 10, 10000)
        n = u.int_in(d["deny_cnt"], 0, 500)
        c = u.int_in(d["ou_cov"], 0, 500)
        t = u.int_in(d["ou_tot"], 1, 500)
        if any(x is None for x in (s, n, c, t)) or c > t:
            return u.inv(tid, "bad_input")
        ok_s = s < 5121
        gap = t - c
        return {
            "task_id": tid,
            "status": "valid",
            "size_ok": ok_s,
            "uncov_ou": gap,
            "scp_pass": ok_s and (n > 0) and (gap == 0),
        }

    CHECK_FNS = {
        "sec-aws-cognito-pool-audit": fn_check_cog_aud,
        "sec-aws-ebs-rds-encrypt-audit": fn_check_ebs_enc,
        "sec-aws-iam-boundary-check": fn_check_iam_bnd,
        "sec-aws-iam-trust-policy-audit": fn_check_iam_trs,
        "sec-aws-scp-guardrail-lint": fn_check_aws_scp,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "sec_rot": "sec-aws-secrets-rotation-cfg",
        "aws_sg": "sec-aws-sg-unrestricted",
        "sts_ses": "sec-aws-sts-session-policy",
        "az_sas": "sec-azure-blob-sas-audit",
        "az_nsg": "sec-azure-nsg-priority-audit",
    }

    def fn_check_sec_rot(tid, d, u):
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
        t = u.int_in(d["sec_tot"], 1, 5000)
        r = u.int_in(d["rot_on"], 0, 5000)
        m = u.int_in(d["max_days"], 1, 3650)
        s = u.int_in(d["stale_cnt"], 0, 5000)
        if any(x is None for x in (t, r, m, s)) or r > t or s > t:
            return u.inv(tid, "bad_input")
        gap = t - r
        rate = rhe(r * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "no_rot": gap,
            "rot_bps": rate,
            "rot_pass": (gap + s) == 0 and (m < 91),
        }

    def fn_check_aws_sg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["rules_tot"], 1, 10000)
        a = u.int_in(d["open_ssh"], 0, 5000)
        b = u.int_in(d["open_rdp"], 0, 5000)
        c = u.int_in(d["open_db"], 0, 5000)
        if any(x is None for x in (t, a, b, c)):
            return u.inv(tid, "bad_input")
        sm = sum((a, b, c))
        return {
            "task_id": tid,
            "status": "valid",
            "sens_open": sm,
            "sg_pass": not (sm >= 1),
        }

    def fn_check_sts_ses(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["dur_sec"], 900, 43200)
        m = u.int_in(d["max_sec"], 900, 43200)
        p = u.int_in(d["pol_bytes"], 10, 5000)
        w = u.int_in(d["wild_cnt"], 0, 500)
        if any(x is None for x in (s, m, p, w)):
            return u.inv(tid, "bad_input")
        c1 = not (s > m)
        c2 = p < 2049
        return {
            "task_id": tid,
            "status": "valid",
            "dur_ok": c1,
            "sz_ok": c2,
            "sts_pass": c1 and c2 and (w == 0),
        }

    def fn_check_az_sas(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tok_tot"], 1, 5000)
        h = u.int_in(d["https_ok"], 0, 5000)
        m = u.int_in(d["max_hrs"], 1, 8760)
        a = u.int_in(d["acct_sas"], 0, 5000)
        if any(x is None for x in (t, h, m, a)) or h > t or a > t:
            return u.inv(tid, "bad_input")
        bad = t - h
        ok_e = m < 25
        return {
            "task_id": tid,
            "status": "valid",
            "http_tok": bad,
            "exp_ok": ok_e,
            "sas_pass": (bad + a) == 0 and ok_e,
        }

    def fn_check_az_nsg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rules_cnt"], 1, 5000)
        c = u.int_in(d["coll_cnt"], 0, 5000)
        s = u.int_in(d["shad_cnt"], 0, 5000)
        a = u.int_in(d["any_allow"], 0, 5000)
        if any(x is None for x in (r, c, s, a)) or c > r or s > r:
            return u.inv(tid, "bad_input")
        tot = sum((c, s, a))
        return {
            "task_id": tid,
            "status": "valid",
            "err_sum": tot,
            "nsg_pass": not (tot >= 1),
        }

    CHECK_FNS = {
        "sec-aws-secrets-rotation-cfg": fn_check_sec_rot,
        "sec-aws-sg-unrestricted": fn_check_aws_sg,
        "sec-aws-sts-session-policy": fn_check_sts_ses,
        "sec-azure-blob-sas-audit": fn_check_az_sas,
        "sec-azure-nsg-priority-audit": fn_check_az_nsg,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "az_rbc": "sec-azure-rbac-custom-role",
        "elf_chk": "sec-binary-hardening-checksec",
        "bb_scp": "sec-bug-bounty-scope-check",
        "caa_dns": "sec-caa-dns-record-audit",
        "crg_dny": "sec-cargo-deny-advisory",
    }

    def fn_check_az_rbc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["roles_cnt"], 1, 2000)
        w = u.int_in(d["wild_act"], 0, 2000)
        s = u.int_in(d["root_scp"], 0, 2000)
        n = u.int_in(d["not_act"], 0, 2000)
        if any(x is None for x in (r, w, s, n)) or w > r or s > r:
            return u.inv(tid, "bad_input")
        bad = w + s
        return {
            "task_id": tid,
            "status": "valid",
            "bad_roles": bad,
            "rbac_pass": not (bad >= 1),
        }

    def fn_check_elf_chk(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["checksec_rpt"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        rows = body.split("|")
        if len(rows) < 1 or len(rows) > 30:
            return u.inv(tid, "bad_input")
        names = set()
        ok_sum = 0
        bad_b = []
        for raw_r in rows:
            r = raw_r.strip()
            ai = r.find("@")
            if ai <= 0 or r.find("@", ai + 1) != -1:
                return u.inv(tid, "bad_input")
            bn = r[:ai]
            if len(bn) > 32 or bn in names:
                return u.inv(tid, "bad_input")
            for c in bn:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-."):
                    return u.inv(tid, "bad_input")
            mp = {}
            for item in r[ai + 1:].split(","):
                ep = item.find("=")
                if ep <= 0:
                    return u.inv(tid, "bad_input")
                k = item[:ep].strip()
                v = item[ep + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if len(mp) != 4 or not all(k in mp for k in ("nx", "relro", "pie", "canary")):
                return u.inv(tid, "bad_input")
            if mp["nx"] not in {"yes", "no"} or mp["relro"] not in {"full", "partial", "no"} or mp["pie"] not in {"yes", "no"} or mp["canary"] not in {"yes", "no"}:
                return u.inv(tid, "bad_input")
            names.add(bn)
            c_ok = int(mp["nx"] == "yes") + int(mp["relro"] == "full") + int(mp["pie"] == "yes") + int(mp["canary"] == "yes")
            ok_sum += c_ok
            if c_ok != 4:
                bad_b.append(bn)
        tot_ch = len(rows) * 4
        gap = tot_ch - ok_sum
        return {
            "task_id": tid,
            "status": "valid",
            "bin_count": len(rows),
            "gap_sum": gap,
            "score_bps": rhe(ok_sum * 10000, tot_ch),
            "weak_bins": sorted(bad_b),
            "elf_pass": gap == 0,
        }

    def fn_check_bb_scp(tid, d, u):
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
        t = u.int_in(d["tgts_tot"], 1, 5000)
        i = u.int_in(d["in_scp"], 0, 5000)
        o = u.int_in(d["oos_cnt"], 0, 5000)
        w = u.int_in(d["wild_cnt"], 0, 5000)
        if any(x is None for x in (t, i, o, w)) or (i + o) > t:
            return u.inv(tid, "bad_input")
        rem = t - (i + o)
        pct = rhe(i * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unk_tgt": rem,
            "safe_bps": pct,
            "scope_ok": (o + rem) == 0,
        }

    def fn_check_caa_dns(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["doms_tot"], 1, 5000)
        c = u.int_in(d["caa_ok"], 0, 5000)
        i = u.int_in(d["iodef_ok"], 0, 5000)
        k = u.int_in(d["unk_ca"], 0, 5000)
        if any(x is None for x in (t, c, i, k)) or c > t or i > t:
            return u.inv(tid, "bad_input")
        g1 = t - c
        g2 = t - i
        return {
            "task_id": tid,
            "status": "valid",
            "no_caa": g1,
            "no_iodef": g2,
            "caa_pass": (g1 + g2 + k) == 0,
        }

    def fn_check_crg_dny(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["audit_spec"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in body.split(";"):
            it = seg.strip()
            ep = it.find("=")
            if ep <= 0:
                return u.inv(tid, "bad_input")
            k = it[:ep].strip()
            v = it[ep + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if len(mp) != 4 or not all(k in mp for k in ("crates", "advisories", "yanked", "ignore")):
            return u.inv(tid, "bad_input")
        cr_n = u.csv_int(mp["crates"], 1, 5000)
        if cr_n is None:
            return u.inv(tid, "bad_input")
        advs = {}
        if mp["advisories"] != "none":
            rows = mp["advisories"].split(",")
            if len(rows) < 1 or len(rows) > 30:
                return u.inv(tid, "bad_input")
            for r in rows:
                tok = r.strip()
                ai = tok.find("@")
                si = tok.find("/")
                if ai <= 0 or si <= ai + 1 or tok.find("@", ai + 1) != -1 or tok.find("/", si + 1) != -1:
                    return u.inv(tid, "bad_input")
                aid = tok[:ai]
                cn = tok[ai + 1:si]
                sv = tok[si + 1:]
                if aid[:8] != "RUSTSEC-" or len(aid) < 10 or len(aid) > 24 or aid in advs:
                    return u.inv(tid, "bad_input")
                for c in aid:
                    if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c == "-"):
                        return u.inv(tid, "bad_input")
                if len(cn) < 1 or len(cn) > 32:
                    return u.inv(tid, "bad_input")
                for c in cn:
                    if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                        return u.inv(tid, "bad_input")
                if sv not in {"low", "medium", "high", "critical"}:
                    return u.inv(tid, "bad_input")
                advs[aid] = sv
        ynk = set()
        if mp["yanked"] != "none":
            yrows = mp["yanked"].split(",")
            if len(yrows) < 1 or len(yrows) > 30:
                return u.inv(tid, "bad_input")
            for yr in yrows:
                y = yr.strip()
                if len(y) < 1 or len(y) > 32 or y in ynk:
                    return u.inv(tid, "bad_input")
                for c in y:
                    if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                        return u.inv(tid, "bad_input")
                ynk.add(y)
        igns = set()
        if mp["ignore"] != "none":
            irows = mp["ignore"].split(",")
            if len(irows) < 1 or len(irows) > 30:
                return u.inv(tid, "bad_input")
            for ir in irows:
                ig = ir.strip()
                if ig[:8] != "RUSTSEC-" or len(ig) < 10 or len(ig) > 24 or ig in igns:
                    return u.inv(tid, "bad_input")
                for c in ig:
                    if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c == "-"):
                        return u.inv(tid, "bad_input")
                igns.add(ig)
        unign = sorted(k for k in advs if k not in igns)
        hi_c = 0
        for k in unign:
            if advs[k] == "high" or advs[k] == "critical":
                hi_c += 1
        return {
            "task_id": tid,
            "status": "valid",
            "crates_checked": cr_n,
            "open_advisories": unign,
            "high_crit_open": hi_c,
            "yanked_crates": sorted(ynk),
            "deny_pass": (len(unign) + len(ynk)) == 0,
        }

    CHECK_FNS = {
        "sec-azure-rbac-custom-role": fn_check_az_rbc,
        "sec-binary-hardening-checksec": fn_check_elf_chk,
        "sec-bug-bounty-scope-check": fn_check_bb_scp,
        "sec-caa-dns-record-audit": fn_check_caa_dns,
        "sec-cargo-deny-advisory": fn_check_crg_dny,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "CycloneDX/SPDX SBOM to allowed/copyleft license audit": "sbom-license-policy",
  "age & SSH public-key list to format & weak-algorithm audit": "sec-age-ssh-recipient-audit",
  "API key format spec to entropy, prefix & checksum validator": "sec-api-key-prefix-format",
  "Linux auditd ausearch log to sensitive file & execve register": "sec-auditd-syscall-extract",
  "Linux /var/log/auth.log to SSH brute-force & compromise check": "sec-authlog-bruteforce-triage",
  "AWS Cognito UserPool JSON to MFA & password-policy check": "sec-aws-cognito-pool-audit",
  "Cloud disk & DB inventory JSON to unencrypted-at-rest audit": "sec-aws-ebs-rds-encrypt-audit",
  "IAM role policy + boundary JSON to effective-action diff": "sec-aws-iam-boundary-check",
  "AWS IAM role trust policy JSON to confused-deputy audit": "sec-aws-iam-trust-policy-audit",
  "AWS Organizations SCP JSON to size & guardrail lint": "sec-aws-scp-guardrail-lint",
  "AWS Secrets Manager inventory JSON to rotation SLA audit": "sec-aws-secrets-rotation-cfg",
  "AWS Security Group JSON to 0.0.0.0/0 sensitive-port audit": "sec-aws-sg-unrestricted",
  "STS AssumeRole spec & inline policy to bounded session JSON": "sec-aws-sts-session-policy",
  "Azure Storage & SAS policy JSON to HTTPS & expiry check": "sec-azure-blob-sas-audit",
  "Azure NSG rules JSON to priority collision & shadow audit": "sec-azure-nsg-priority-audit",
  "Azure custom RBAC role JSON to wildcard & scope audit": "sec-azure-rbac-custom-role",
  "ELF checksec JSON report to NX/RELRO/PIE/Canary scorecard": "sec-binary-hardening-checksec",
  "Target host/URL list + program scope JSON to safe target table": "sec-bug-bounty-scope-check",
  "Domain CAA DNS records to authorized CA & iodef policy audit": "sec-caa-dns-record-audit",
  "cargo-audit JSON + deny.toml to RustSec & yank triage JSON": "sec-cargo-deny-advisory"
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
