#!/usr/bin/env python3
"""Deterministic renderer for sbom-license-policy."""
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

    def fn_render_sbm_lic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pkgs_tot"], 1, 10000)
        ac = u.int_in(d["allow_cnt"], 0, 10000)
        cc = u.int_in(d["copy_cnt"], 0, 10000)
        uc = u.int_in(d["unk_cnt"], 0, 10000)
        if None in (pt, ac, cc, uc) or ac + cc + uc > pt:
            return u.inv(tid, "bad_input")
        oc = pt - ac - cc - uc
        bps = u.div_he(ac * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "other_cnt": oc,
            "allow_bps": bps,
            "lic_pass": cc == 0 and uc == 0,
        }

    def fn_render_ssh_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kt = u.int_in(d["keys_tot"], 1, 5000)
        ec = u.int_in(d["ed_cnt"], 0, 5000)
        rw = u.int_in(d["rsa_weak"], 0, 5000)
        bf = u.int_in(d["bad_fmt"], 0, 5000)
        if None in (kt, ec, rw, bf) or ec + rw + bf > kt:
            return u.inv(tid, "bad_input")
        sr = kt - ec - rw - bf
        return {
            "task_id": tid,
            "status": "valid",
            "strong_rsa": sr,
            "key_pass": rw == 0 and bf == 0,
        }

    def fn_render_api_key(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eb = u.int_in(d["ent_bits"], 32, 512)
        pl = u.int_in(d["pref_len"], 0, 32)
        cb = u.int_in(d["chk_bits"], 0, 64)
        tl = u.int_in(d["tot_len"], 16, 256)
        if None in (eb, pl, cb, tl):
            return u.inv(tid, "bad_input")
        eok = eb >= 128
        pok = pl >= 3
        cok = cb >= 16
        return {
            "task_id": tid,
            "status": "valid",
            "ent_ok": eok,
            "pref_ok": pok,
            "chk_ok": cok,
            "key_pass": eok and pok and cok and tl >= 32,
        }

    def fn_render_aud_sys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["ev_tot"], 1, 100000)
        ec = u.int_in(d["exec_cnt"], 0, 50000)
        sr = u.int_in(d["sens_rd"], 0, 50000)
        re = u.int_in(d["root_esc"], 0, 5000)
        if None in (et, ec, sr, re) or ec > et:
            return u.inv(tid, "bad_input")
        ac = sr + re
        return {
            "task_id": tid,
            "status": "valid",
            "alert_cnt": ac,
            "crit_flag": re > 0,
            "host_ok": ac == 0,
        }

    def fn_render_ssh_bf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fail_cnt"], 0, 100000)
        ui = u.int_in(d["uniq_ips"], 0, 10000)
        sa = u.int_in(d["succ_aft"], 0, 5000)
        ro = u.int_in(d["root_ok"], 0, 1000)
        if None in (fc, ui, sa, ro):
            return u.inv(tid, "bad_input")
        avg = u.div_he(fc, ui) if ui > 0 else 0
        cmp = sa > 0 or ro > 0
        return {
            "task_id": tid,
            "status": "valid",
            "avg_ip": avg,
            "compromise": cmp,
            "bf_alert": fc >= 50 or cmp,
        }

    RENDER_FNS = {
        "sbom-license-policy": fn_render_sbm_lic,
        "sec-age-ssh-recipient-audit": fn_render_ssh_rec,
        "sec-api-key-prefix-format": fn_render_api_key,
        "sec-auditd-syscall-extract": fn_render_aud_sys,
        "sec-authlog-bruteforce-triage": fn_render_ssh_bf,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "cog_aud": "sec-aws-cognito-pool-audit",
        "ebs_enc": "sec-aws-ebs-rds-encrypt-audit",
        "iam_bnd": "sec-aws-iam-boundary-check",
        "iam_trs": "sec-aws-iam-trust-policy-audit",
        "aws_scp": "sec-aws-scp-guardrail-lint",
    }

    def fn_render_cog_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ml = u.int_in(d["min_len"], 6, 99)
        mp = u.int_in(d["mfa_pct"], 0, 100)
        sr = u.int_in(d["sym_req"], 0, 100)
        nr = u.int_in(d["num_req"], 0, 100)
        if None in (ml, mp, sr, nr):
            return u.inv(tid, "bad_input")
        lok = ml >= 12
        mok = mp == 100
        return {
            "task_id": tid,
            "status": "valid",
            "len_ok": lok,
            "mfa_ok": mok,
            "pool_pass": lok and mok and sr >= 1 and nr >= 1,
        }

    def fn_render_ebs_enc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["vols_tot"], 1, 10000)
        ve = u.int_in(d["vols_enc"], 0, 10000)
        dt = u.int_in(d["dbs_tot"], 1, 5000)
        de = u.int_in(d["dbs_enc"], 0, 5000)
        if None in (vt, ve, dt, de) or ve > vt or de > dt:
            return u.inv(tid, "bad_input")
        uv = vt - ve
        ud = dt - de
        bps = u.div_he((ve + de) * 10000, vt + dt)
        return {
            "task_id": tid,
            "status": "valid",
            "unenc_vol": uv,
            "unenc_db": ud,
            "enc_bps": bps,
            "enc_pass": uv == 0 and ud == 0,
        }

    def fn_render_iam_bnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pa = u.int_in(d["pol_act"], 1, 5000)
        ba = u.int_in(d["bnd_act"], 0, 5000)
        ea = u.int_in(d["eff_act"], 0, 5000)
        da = u.int_in(d["deny_act"], 0, 5000)
        if None in (pa, ba, ea, da) or ea > pa:
            return u.inv(tid, "bad_input")
        blk = pa - ea
        bps = u.div_he(ea * 10000, pa)
        return {
            "task_id": tid,
            "status": "valid",
            "blocked_a": blk,
            "eff_bps": bps,
            "bnd_ok": ba > 0 and ea <= ba,
        }

    def fn_render_iam_trs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["roles_tot"], 1, 5000)
        ei = u.int_in(d["ext_id_ok"], 0, 5000)
        sa = u.int_in(d["src_arn"], 0, 5000)
        wp = u.int_in(d["wild_prn"], 0, 5000)
        if None in (rt, ei, sa, wp) or ei > rt or sa > rt or wp > rt:
            return u.inv(tid, "bad_input")
        ne = rt - ei
        na = rt - sa
        return {
            "task_id": tid,
            "status": "valid",
            "no_eid": ne,
            "no_arn": na,
            "trust_ok": ne == 0 and na == 0 and wp == 0,
        }

    def fn_render_aws_scp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sb = u.int_in(d["size_b"], 10, 10000)
        dc = u.int_in(d["deny_cnt"], 0, 500)
        oc = u.int_in(d["ou_cov"], 0, 500)
        ot = u.int_in(d["ou_tot"], 1, 500)
        if None in (sb, dc, oc, ot) or oc > ot:
            return u.inv(tid, "bad_input")
        sok = sb <= 5120
        uo = ot - oc
        return {
            "task_id": tid,
            "status": "valid",
            "size_ok": sok,
            "uncov_ou": uo,
            "scp_pass": sok and dc >= 1 and uo == 0,
        }

    RENDER_FNS = {
        "sec-aws-cognito-pool-audit": fn_render_cog_aud,
        "sec-aws-ebs-rds-encrypt-audit": fn_render_ebs_enc,
        "sec-aws-iam-boundary-check": fn_render_iam_bnd,
        "sec-aws-iam-trust-policy-audit": fn_render_iam_trs,
        "sec-aws-scp-guardrail-lint": fn_render_aws_scp,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "sec_rot": "sec-aws-secrets-rotation-cfg",
        "aws_sg": "sec-aws-sg-unrestricted",
        "sts_ses": "sec-aws-sts-session-policy",
        "az_sas": "sec-azure-blob-sas-audit",
        "az_nsg": "sec-azure-nsg-priority-audit",
    }

    def fn_render_sec_rot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sec_tot"], 1, 5000)
        ro = u.int_in(d["rot_on"], 0, 5000)
        md = u.int_in(d["max_days"], 1, 3650)
        sc = u.int_in(d["stale_cnt"], 0, 5000)
        if None in (st, ro, md, sc) or ro > st or sc > st:
            return u.inv(tid, "bad_input")
        nr = st - ro
        bps = u.div_he(ro * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "no_rot": nr,
            "rot_bps": bps,
            "rot_pass": nr == 0 and md <= 90 and sc == 0,
        }

    def fn_render_aws_sg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rules_tot"], 1, 10000)
        os = u.int_in(d["open_ssh"], 0, 5000)
        or_ = u.int_in(d["open_rdp"], 0, 5000)
        od = u.int_in(d["open_db"], 0, 5000)
        if None in (rt, os, or_, od):
            return u.inv(tid, "bad_input")
        so = os + or_ + od
        return {
            "task_id": tid,
            "status": "valid",
            "sens_open": so,
            "sg_pass": so == 0,
        }

    def fn_render_sts_ses(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["dur_sec"], 900, 43200)
        ms = u.int_in(d["max_sec"], 900, 43200)
        pb = u.int_in(d["pol_bytes"], 10, 5000)
        wc = u.int_in(d["wild_cnt"], 0, 500)
        if None in (ds, ms, pb, wc):
            return u.inv(tid, "bad_input")
        dok = ds <= ms
        sok = pb <= 2048
        return {
            "task_id": tid,
            "status": "valid",
            "dur_ok": dok,
            "sz_ok": sok,
            "sts_pass": dok and sok and wc == 0,
        }

    def fn_render_az_sas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tok_tot"], 1, 5000)
        ho = u.int_in(d["https_ok"], 0, 5000)
        mh = u.int_in(d["max_hrs"], 1, 8760)
        as_ = u.int_in(d["acct_sas"], 0, 5000)
        if None in (tt, ho, mh, as_) or ho > tt or as_ > tt:
            return u.inv(tid, "bad_input")
        ht = tt - ho
        eok = mh <= 24
        return {
            "task_id": tid,
            "status": "valid",
            "http_tok": ht,
            "exp_ok": eok,
            "sas_pass": ht == 0 and eok and as_ == 0,
        }

    def fn_render_az_nsg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rules_cnt"], 1, 5000)
        cc = u.int_in(d["coll_cnt"], 0, 5000)
        sc = u.int_in(d["shad_cnt"], 0, 5000)
        aa = u.int_in(d["any_allow"], 0, 5000)
        if None in (rc, cc, sc, aa) or cc > rc or sc > rc:
            return u.inv(tid, "bad_input")
        es = cc + sc + aa
        return {
            "task_id": tid,
            "status": "valid",
            "err_sum": es,
            "nsg_pass": es == 0,
        }

    RENDER_FNS = {
        "sec-aws-secrets-rotation-cfg": fn_render_sec_rot,
        "sec-aws-sg-unrestricted": fn_render_aws_sg,
        "sec-aws-sts-session-policy": fn_render_sts_ses,
        "sec-azure-blob-sas-audit": fn_render_az_sas,
        "sec-azure-nsg-priority-audit": fn_render_az_nsg,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "az_rbc": "sec-azure-rbac-custom-role",
        "elf_chk": "sec-binary-hardening-checksec",
        "bb_scp": "sec-bug-bounty-scope-check",
        "caa_dns": "sec-caa-dns-record-audit",
        "crg_dny": "sec-cargo-deny-advisory",
    }

    def fn_render_az_rbc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["roles_cnt"], 1, 2000)
        wa = u.int_in(d["wild_act"], 0, 2000)
        rs = u.int_in(d["root_scp"], 0, 2000)
        na = u.int_in(d["not_act"], 0, 2000)
        if None in (rc, wa, rs, na) or wa > rc or rs > rc:
            return u.inv(tid, "bad_input")
        br = wa + rs
        return {
            "task_id": tid,
            "status": "valid",
            "bad_roles": br,
            "rbac_pass": br == 0,
        }

    def fn_render_elf_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["checksec_rpt"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in s.split("|")]
        if not (1 <= len(recs) <= 30):
            return u.inv(tid, "bad_input")
        seen = set()
        passed = 0
        weak = []
        for rec in recs:
            if rec.count("@") != 1:
                return u.inv(tid, "bad_input")
            bn, kv_s = rec.split("@", 1)
            if not (1 <= len(bn) <= 32) or bn in seen or any(not (c.isalnum() or c in "_-.") for c in bn):
                return u.inv(tid, "bad_input")
            kv = {}
            for part in kv_s.split(","):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"nx", "relro", "pie", "canary"}:
                return u.inv(tid, "bad_input")
            if kv["nx"] not in ("yes", "no") or kv["relro"] not in ("full", "partial", "no") or kv["pie"] not in ("yes", "no") or kv["canary"] not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            seen.add(bn)
            ok_n = (1 if kv["nx"] == "yes" else 0) + (1 if kv["relro"] == "full" else 0) + (1 if kv["pie"] == "yes" else 0) + (1 if kv["canary"] == "yes" else 0)
            passed += ok_n
            if ok_n < 4:
                weak.append(bn)
        tot = len(recs) * 4
        gap = tot - passed
        return {
            "task_id": tid,
            "status": "valid",
            "bin_count": len(recs),
            "gap_sum": gap,
            "score_bps": u.div_he(passed * 10000, tot),
            "weak_bins": sorted(weak),
            "elf_pass": gap == 0,
        }

    def fn_render_bb_scp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tgts_tot"], 1, 5000)
        is_ = u.int_in(d["in_scp"], 0, 5000)
        oo = u.int_in(d["oos_cnt"], 0, 5000)
        wc = u.int_in(d["wild_cnt"], 0, 5000)
        if None in (tt, is_, oo, wc) or is_ + oo > tt:
            return u.inv(tid, "bad_input")
        ut = tt - is_ - oo
        bps = u.div_he(is_ * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "unk_tgt": ut,
            "safe_bps": bps,
            "scope_ok": oo == 0 and ut == 0,
        }

    def fn_render_caa_dns(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["doms_tot"], 1, 5000)
        co = u.int_in(d["caa_ok"], 0, 5000)
        io = u.int_in(d["iodef_ok"], 0, 5000)
        uc = u.int_in(d["unk_ca"], 0, 5000)
        if None in (dt, co, io, uc) or co > dt or io > dt:
            return u.inv(tid, "bad_input")
        nc = dt - co
        ni = dt - io
        return {
            "task_id": tid,
            "status": "valid",
            "no_caa": nc,
            "no_iodef": ni,
            "caa_pass": nc == 0 and ni == 0 and uc == 0,
        }

    def fn_render_crg_dny(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["audit_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"crates", "advisories", "yanked", "ignore"}:
            return u.inv(tid, "bad_input")
        cc = u.csv_int(kv["crates"], 1, 5000)
        if cc is None:
            return u.inv(tid, "bad_input")
        adv_map = {}
        if kv["advisories"] != "none":
            aitems = [a.strip() for a in kv["advisories"].split(",")]
            if not (1 <= len(aitems) <= 30):
                return u.inv(tid, "bad_input")
            for ai in aitems:
                if ai.count("@") != 1 or ai.count("/") != 1:
                    return u.inv(tid, "bad_input")
                aid, rest = ai.split("@", 1)
                if "/" not in rest:
                    return u.inv(tid, "bad_input")
                cr, sev = rest.split("/", 1)
                if not aid.startswith("RUSTSEC-") or not (10 <= len(aid) <= 24) or aid in adv_map:
                    return u.inv(tid, "bad_input")
                if any(not (c.isalnum() or c == "-") for c in aid):
                    return u.inv(tid, "bad_input")
                if not (1 <= len(cr) <= 32) or any(not (c.isalnum() or c in "_-") for c in cr):
                    return u.inv(tid, "bad_input")
                if sev not in ("low", "medium", "high", "critical"):
                    return u.inv(tid, "bad_input")
                adv_map[aid] = sev
        yanked = []
        if kv["yanked"] != "none":
            yitems = [y.strip() for y in kv["yanked"].split(",")]
            if not (1 <= len(yitems) <= 30) or len(set(yitems)) != len(yitems):
                return u.inv(tid, "bad_input")
            for y in yitems:
                if not (1 <= len(y) <= 32) or any(not (c.isalnum() or c in "_-") for c in y):
                    return u.inv(tid, "bad_input")
            yanked = sorted(yitems)
        ign_set = set()
        if kv["ignore"] != "none":
            iitems = [x.strip() for x in kv["ignore"].split(",")]
            if not (1 <= len(iitems) <= 30) or len(set(iitems)) != len(iitems):
                return u.inv(tid, "bad_input")
            for x in iitems:
                if not x.startswith("RUSTSEC-") or not (10 <= len(x) <= 24) or any(not (c.isalnum() or c == "-") for c in x):
                    return u.inv(tid, "bad_input")
                ign_set.add(x)
        open_ids = sorted(aid for aid in adv_map if aid not in ign_set)
        hc = sum(1 for aid in open_ids if adv_map[aid] in ("high", "critical"))
        return {
            "task_id": tid,
            "status": "valid",
            "crates_checked": cc,
            "open_advisories": open_ids,
            "high_crit_open": hc,
            "yanked_crates": yanked,
            "deny_pass": len(open_ids) == 0 and len(yanked) == 0,
        }

    RENDER_FNS = {
        "sec-azure-rbac-custom-role": fn_render_az_rbc,
        "sec-binary-hardening-checksec": fn_render_elf_chk,
        "sec-bug-bounty-scope-check": fn_render_bb_scp,
        "sec-caa-dns-record-audit": fn_render_caa_dns,
        "sec-cargo-deny-advisory": fn_render_crg_dny,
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
