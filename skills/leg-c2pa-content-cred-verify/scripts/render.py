#!/usr/bin/env python3
"""Deterministic renderer for leg-c2pa-content-cred-verify."""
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

    def fn_render_c2pa_vfy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["assets_cnt"], 1, 10000)
        sc = u.int_in(d["signed_cnt"], 0, 10000)
        vs = u.int_in(d["valid_sig"], 0, 10000)
        tc = u.int_in(d["tamper_cnt"], 0, 10000)
        if None in (ac, sc, vs, tc) or sc > ac or vs > sc or tc > ac:
            return u.inv(tid, "bad_input")
        un = ac - sc
        bps = u.div_he(vs * 10000, ac)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_cnt": un,
            "sig_bps": bps,
            "prov_pass": un == 0 and vs == sc and tc == 0,
        }

    def fn_render_pcr_cred(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["accts_cnt"], 1, 500)
        vc = u.int_in(d["vault_cnt"], 0, 500)
        ps = u.int_in(d["plain_sec"], 0, 500)
        rd = u.int_in(d["rot_days"], 1, 3650)
        if None in (ac, vc, ps, rd) or vc > ac:
            return u.inv(tid, "bad_input")
        unv = ac - vc
        rok = rd <= 90
        return {
            "task_id": tid,
            "status": "valid",
            "unvaulted": unv,
            "rot_ok": rok,
            "hygiene_ok": unv == 0 and ps == 0 and rok,
        }

    def fn_render_evd_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["files_cnt"], 1, 10000)
        co = u.int_in(d["codec_ok"], 0, 10000)
        ah = u.int_in(d["av_hits"], 0, 10000)
        ho = u.int_in(d["hash_ok"], 0, 10000)
        if None in (fc, co, ah, ho) or co > fc or ho > fc:
            return u.inv(tid, "bad_input")
        bc = fc - co
        mh = fc - ho
        return {
            "task_id": tid,
            "status": "valid",
            "bad_codec": bc,
            "miss_hash": mh,
            "admissible": bc == 0 and ah == 0 and mh == 0,
        }

    def fn_render_csrd_idx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["dp_req"], 1, 5000)
        dn = u.int_in(d["dp_done"], 0, 5000)
        ev = u.int_in(d["evid_cnt"], 0, 5000)
        rv = u.int_in(d["rev_done"], 0, 5000)
        if None in (rq, dn, ev, rv) or dn > rq or ev > dn or rv > dn:
            return u.inv(tid, "bad_input")
        gap = rq - dn
        bps = u.div_he(dn * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "dp_gap": gap,
            "cov_bps": bps,
            "audit_rdy": gap == 0 and ev == rq and rv == rq,
        }

    def fn_render_key_cer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qm = u.int_in(d["quorum_m"], 1, 20)
        hn = u.int_in(d["holders_n"], 1, 30)
        wc = u.int_in(d["witness_cnt"], 0, 20)
        hc = u.int_in(d["hsm_cnt"], 0, 20)
        if None in (qm, hn, wc, hc) or qm > hn:
            return u.inv(tid, "bad_input")
        ft = hn - qm
        qok = qm >= 2 and hn >= 3
        return {
            "task_id": tid,
            "status": "valid",
            "fault_tol": ft,
            "quorum_ok": qok,
            "cer_pass": qok and wc >= 2 and hc >= 1,
        }

    RENDER_FNS = {
        "leg-c2pa-content-cred-verify": fn_render_c2pa_vfy,
        "leg-court-api-pacer-credential": fn_render_pcr_cred,
        "leg-court-evidence-codec-gate": fn_render_evd_cod,
        "leg-csrd-esrs-evidence-index": fn_render_csrd_idx,
        "leg-cyber-escrow-key-ceremony": fn_render_key_cer,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_dest_crt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["media_cnt"], 1, 10000)
        pc = u.int_in(d["purged_cnt"], 0, 10000)
        sc = u.int_in(d["signed_cnt"], 0, 10000)
        dl = u.int_in(d["days_late"], 0, 3650)
        if None in (mc, pc, sc, dl) or pc > mc or sc > mc:
            return u.inv(tid, "bad_input")
        unp = mc - pc
        bps = u.div_he(sc * 10000, mc)
        return {
            "task_id": tid,
            "status": "valid",
            "unpurged": unp,
            "cert_bps": bps,
            "nist_pass": unp == 0 and sc == mc and dl == 0,
        }

    def fn_render_lin_egr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sinks_cnt"], 1, 5000)
        rc = u.int_in(d["ropa_cnt"], 0, 5000)
        ps = u.int_in(d["pii_sinks"], 0, 5000)
        oc = u.int_in(d["orph_cnt"], 0, 5000)
        if None in (sc, rc, ps, oc) or rc > sc or ps > sc or oc > sc:
            return u.inv(tid, "bad_input")
        und = sc - rc
        bps = u.div_he(rc * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "undecl": und,
            "ropa_bps": bps,
            "egress_ok": und == 0 and oc == 0,
        }

    def fn_render_loc_rte(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["ten_cnt"], 1, 10000)
        mc = u.int_in(d["match_cnt"], 0, 10000)
        xb = u.int_in(d["xborder"], 0, 10000)
        rc = u.int_in(d["rep_cnt"], 0, 10000)
        if None in (tc, mc, xb, rc) or mc > tc:
            return u.inv(tid, "bad_input")
        mm = tc - mc
        bps = u.div_he(mc * 10000, tc)
        return {
            "task_id": tid,
            "status": "valid",
            "mismatch": mm,
            "local_bps": bps,
            "res_pass": mm == 0 and xb == 0,
        }

    def fn_render_db_mask(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pii_cols"], 1, 10000)
        mc = u.int_in(d["mask_cols"], 0, 10000)
        ab = u.int_in(d["admin_byp"], 0, 500)
        vc = u.int_in(d["views_cnt"], 0, 5000)
        if None in (pc, mc, ab, vc) or mc > pc:
            return u.inv(tid, "bad_input")
        unm = pc - mc
        bps = u.div_he(mc * 10000, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "unmasked": unm,
            "mask_bps": bps,
            "ddl_pass": unm == 0 and ab == 0,
        }

    def fn_render_dc_phys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = u.int_in(d["cctv_days"], 1, 3650)
        bd = u.int_in(d["badge_days"], 1, 3650)
        sm = u.int_in(d["soc_mo"], 1, 60)
        er = u.int_in(d["escort_req"], 0, 100)
        if None in (cd, bd, sm, er):
            return u.inv(tid, "bad_input")
        cok = cd >= 90
        bok = bd >= 365
        sok = sm <= 12
        return {
            "task_id": tid,
            "status": "valid",
            "cctv_ok": cok,
            "badge_ok": bok,
            "soc_ok": sok,
            "dc_pass": cok and bok and sok and er > 0,
        }

    RENDER_FNS = {
        "leg-data-destruction-cert-audit": fn_render_dest_crt,
        "leg-data-lineage-orphan-egress": fn_render_lin_egr,
        "leg-data-localization-routing": fn_render_loc_rte,
        "leg-database-masking-policy-lint": fn_render_db_mask,
        "leg-dc-physical-sec-addendum": fn_render_dc_phys,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_ddos_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cg = u.int_in(d["cap_gbps"], 10, 100000)
        ts = u.int_in(d["ttm_sec"], 1, 3600)
        ub = u.int_in(d["up_bps"], 9000, 10000)
        wr = u.int_in(d["waf_rules"], 0, 10000)
        if None in (cg, ts, ub, wr):
            return u.inv(tid, "bad_input")
        cok = cg >= 1000
        tok = ts <= 30
        uok = ub >= 9990
        return {
            "task_id": tid,
            "status": "valid",
            "cap_ok": cok,
            "ttm_ok": tok,
            "up_ok": uok,
            "edge_pass": cok and tok and uok and wr > 0,
        }

    def fn_render_dpa_toms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["ctrl_req"], 1, 500)
        mt = u.int_in(d["ctrl_met"], 0, 500)
        sp = u.int_in(d["subp_cnt"], 0, 500)
        nh = u.int_in(d["notice_h"], 1, 720)
        if None in (rq, mt, sp, nh) or mt > rq:
            return u.inv(tid, "bad_input")
        gap = rq - mt
        bps = u.div_he(mt * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_gap": gap,
            "cov_bps": bps,
            "dpa_pass": gap == 0 and nh <= 48,
        }

    def fn_render_dr_fail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["act_rto"], 1, 100000)
        sr = u.int_in(d["sla_rto"], 1, 100000)
        ap = u.int_in(d["act_rpo"], 0, 100000)
        sp = u.int_in(d["sla_rpo"], 1, 100000)
        if None in (ar, sr, ap, sp):
            return u.inv(tid, "bad_input")
        tg = max(0, ar - sr)
        pg = max(0, ap - sp)
        return {
            "task_id": tid,
            "status": "valid",
            "rto_gap": tg,
            "rpo_gap": pg,
            "dr_pass": tg == 0 and pg == 0,
        }

    def fn_render_dsar_dag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tbl_cnt"], 1, 5000)
        fe = u.int_in(d["fk_edges"], 0, 20000)
        cc = u.int_in(d["cyc_cnt"], 0, 500)
        pt = u.int_in(d["purged_t"], 0, 5000)
        if None in (tc, fe, cc, pt) or pt > tc:
            return u.inv(tid, "bad_input")
        rem = tc - pt
        dv = cc == 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_tbl": rem,
            "dag_valid": dv,
            "erasure_ok": dv and rem == 0,
        }

    def fn_render_dsar_exp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fe = u.int_in(d["flds_exp"], 0, 5000)
        fr = u.int_in(d["flds_req"], 1, 5000)
        pl = u.int_in(d["prop_leak"], 0, 1000)
        ou = u.int_in(d["other_usr"], 0, 1000)
        if None in (fe, fr, pl, ou):
            return u.inv(tid, "bad_input")
        mf = max(0, fr - fe)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_flds": mf,
            "art20_pass": mf == 0 and pl == 0 and ou == 0,
        }

    RENDER_FNS = {
        "leg-ddos-waf-uptime-contract": fn_render_ddos_sla,
        "leg-dpa-breach-jurisdiction-map": fn_render_dpa_toms,
        "leg-dr-failover-report-verify": fn_render_dr_fail,
        "leg-dsar-erasure-dag-plan": fn_render_dsar_dag,
        "leg-dsar-portability-export": fn_render_dsar_exp,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_edisc_tx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["files_tx"], 1, 10000)
        pg = u.int_in(d["pgp_cnt"], 0, 10000)
        sh = u.int_in(d["sha_ok"], 0, 10000)
        tv = u.int_in(d["tls_ver"], 10, 15)
        if None in (ft, pg, sh, tv) or pg > ft or sh > ft:
            return u.inv(tid, "bad_input")
        un = ft - pg
        bs = ft - sh
        return {
            "task_id": tid,
            "status": "valid",
            "unenc": un,
            "bad_sha": bs,
            "tx_pass": un == 0 and bs == 0 and tv >= 12,
        }

    def fn_render_fed_con(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sd = u.int_in(d["scan_days"], 1, 365)
        hd = u.int_in(d["high_days"], 1, 365)
        md = u.int_in(d["mod_days"], 1, 365)
        ld = u.int_in(d["low_days"], 1, 730)
        if None in (sd, hd, md, ld):
            return u.inv(tid, "bad_input")
        sok = sd <= 30
        hok = hd <= 30
        mok = md <= 90
        return {
            "task_id": tid,
            "status": "valid",
            "scan_ok": sok,
            "high_ok": hok,
            "mod_ok": mok,
            "conmon_ok": sok and hok and mok and ld <= 180,
        }

    def fn_render_frcp_scn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["ssn_hits"], 0, 5000)
        db = u.int_in(d["dob_hits"], 0, 5000)
        mn = u.int_in(d["minor_hits"], 0, 5000)
        ac = u.int_in(d["acct_hits"], 0, 5000)
        if None in (sn, db, mn, ac):
            return u.inv(tid, "bad_input")
        tot = sn + db + mn + ac
        return {
            "task_id": tid,
            "status": "valid",
            "tot_hits": tot,
            "redact_req": tot > 0,
            "filing_ok": tot == 0,
        }

    def fn_render_git_cla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["comm_cnt"], 1, 50000)
        sc = u.int_in(d["signed_c"], 0, 50000)
        co = u.int_in(d["cla_ok"], 0, 50000)
        ua = u.int_in(d["unk_auth"], 0, 50000)
        if None in (cc, sc, co, ua) or sc > cc or co > cc or ua > cc:
            return u.inv(tid, "bad_input")
        un = cc - sc
        bps = u.div_he(sc * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "unsig": un,
            "sig_bps": bps,
            "repo_pass": un == 0 and co == cc and ua == 0,
        }

    def fn_render_gh_org(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["mems_cnt"], 1, 10000)
        mf = u.int_in(d["mfa_cnt"], 0, 10000)
        rc = u.int_in(d["repos_cnt"], 1, 10000)
        pc = u.int_in(d["prot_cnt"], 0, 10000)
        pf = u.int_in(d["pub_forks"], 0, 5000)
        if None in (mc, mf, rc, pc, pf) or mf > mc or pc > rc:
            return u.inv(tid, "bad_input")
        nm = mc - mf
        up = rc - pc
        bps = u.div_he(mf * 10000, mc)
        return {
            "task_id": tid,
            "status": "valid",
            "no_mfa": nm,
            "unprot": up,
            "mfa_bps": bps,
            "org_pass": nm == 0 and up == 0 and pf == 0,
        }

    RENDER_FNS = {
        "leg-ediscovery-vendor-transfer": fn_render_edisc_tx,
        "leg-fedramp-conmon-sla-check": fn_render_fed_con,
        "leg-frcp52-filing-privacy-scan": fn_render_frcp_scn,
        "leg-git-cla-signed-commit-audit": fn_render_git_cla,
        "leg-github-org-2fa-repo-audit": fn_render_gh_org,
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
