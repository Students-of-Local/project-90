#!/usr/bin/env python3
"""Deterministic renderer for leg-sec-proxy-cyber-item1c-qa."""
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

    def fn_render_sec_1c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["claims_cnt"], 1, 500)
        eo = u.int_in(d["evid_ok"], 0, 500)
        bm = u.int_in(d["brd_mtgs"], 0, 50)
        cr = u.int_in(d["ciso_rpt"], 0, 50)
        if None in (cc, eo, bm, cr) or eo > cc:
            return u.inv(tid, "bad_input")
        un = cc - eo
        bps = u.div_he(eo * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "unsup": un,
            "evid_bps": bps,
            "item1c_ok": un == 0 and bm >= 4 and cr >= 4,
        }

    def fn_render_reg_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["aff_cust"], 1, 10**6)
        nt = u.int_in(d["notified"], 0, 10**6)
        ed = u.int_in(d["elap_days"], 0, 365)
        xd = u.int_in(d["ext_days"], 0, 60)
        if None in (ac, nt, ed, xd) or nt > ac:
            return u.inv(tid, "bad_input")
        pnd = ac - nt
        due = 30 + xd
        return {
            "task_id": tid,
            "status": "valid",
            "pending": pnd,
            "due_days": due,
            "sla_pass": pnd == 0 and ed <= due,
        }

    def fn_render_wb_ret(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        aa = u.int_in(d["adv_acts"], 0, 5000)
        wm = u.int_in(d["wb_match"], 0, 5000)
        wd = u.int_in(d["win_days"], 1, 730)
        rd = u.int_in(d["rev_done"], 0, 5000)
        if None in (aa, wm, wd, rd) or wm > aa or rd > wm:
            return u.inv(tid, "bad_input")
        unr = wm - rd
        return {
            "task_id": tid,
            "status": "valid",
            "unrev": unr,
            "retal_risk": wm > 0 and wd <= 180,
            "clear_ok": unr == 0,
        }

    def fn_render_rfc_9116(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ed = u.int_in(d["exp_days"], 0, 1000)
        pg = u.int_in(d["pgp_cnt"], 0, 20)
        cc = u.int_in(d["cntct_cnt"], 0, 20)
        ah = u.int_in(d["ack_hrs"], 1, 720)
        if None in (ed, pg, cc, ah):
            return u.inv(tid, "bad_input")
        eok = 30 <= ed <= 365
        return {
            "task_id": tid,
            "status": "valid",
            "exp_ok": eok,
            "rfc_pass": eok and pg >= 1 and cc >= 1 and ah <= 72,
        }

    def fn_render_sig_dlta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["q_tot"], 1, 1000)
        qm = u.int_in(d["q_match"], 0, 1000)
        hd = u.int_in(d["hi_delta"], 0, 1000)
        wc = u.int_in(d["waiv_cnt"], 0, 1000)
        if None in (qt, qm, hd, wc) or qm > qt or hd > qt - qm:
            return u.inv(tid, "bad_input")
        dl = qt - qm
        bps = u.div_he(qm * 10000, qt)
        return {
            "task_id": tid,
            "status": "valid",
            "deltas": dl,
            "match_bps": bps,
            "sig_pass": hd == 0 and dl <= wc,
        }

    RENDER_FNS = {
        "leg-sec-proxy-cyber-item1c-qa": fn_render_sec_1c,
        "leg-sec-reg-sp-30d-breach": fn_render_reg_sp,
        "leg-sec-whistleblower-retal-log": fn_render_wb_ret,
        "leg-security-md-rfc9116-lint": fn_render_rfc_9116,
        "leg-security-questionnaire-delta": fn_render_sig_dlta,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_shd_ai(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["req_tot"], 1, 10**6)
        ar = u.int_in(d["appr_req"], 0, 10**6)
        ph = u.int_in(d["pii_hits"], 0, 10**6)
        bc = u.int_in(d["blk_cnt"], 0, 10**6)
        if None in (rt, ar, ph, bc) or ar > rt:
            return u.inv(tid, "bad_input")
        un = rt - ar
        bps = u.div_he(ar * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "unappr": un,
            "appr_bps": bps,
            "egress_ok": un == 0 and ph == 0,
        }

    def fn_render_srm_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["ctrl_tot"], 1, 2000)
        cs = u.int_in(d["csp_own"], 0, 2000)
        cu = u.int_in(d["cust_own"], 0, 2000)
        sh = u.int_in(d["shrd_own"], 0, 2000)
        if None in (ct, cs, cu, sh) or cs + cu + sh > ct:
            return u.inv(tid, "bad_input")
        orp = ct - cs - cu - sh
        bps = u.div_he((ct - orp) * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "orphans": orp,
            "cov_bps": bps,
            "srm_pass": orp == 0,
        }

    def fn_render_siem_lh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eh = u.int_in(d["exp_hrs"], 1, 10000)
        ch = u.int_in(d["cov_hrs"], 0, 10000)
        de = u.int_in(d["drop_ev"], 0, 10**6)
        ho = u.int_in(d["hash_ok"], 0, 100)
        if None in (eh, ch, de, ho) or ch > eh:
            return u.inv(tid, "bad_input")
        gap = eh - ch
        bps = u.div_he(ch * 10000, eh)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_hrs": gap,
            "cov_bps": bps,
            "exp_pass": gap == 0 and de == 0 and ho >= 1,
        }

    def fn_render_siem_ret(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hd = u.int_in(d["hot_days"], 1, 3650)
        cd = u.int_in(d["cold_days"], 1, 3650)
        st = u.int_in(d["src_tot"], 1, 500)
        os = u.int_in(d["otel_src"], 0, 500)
        if None in (hd, cd, st, os) or os > st:
            return u.inv(tid, "bad_input")
        hok = hd >= 90
        cok = cd >= 365
        bps = u.div_he(os * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "hot_ok": hok,
            "cold_ok": cok,
            "otel_bps": bps,
            "ret_pass": hok and cok and os == st,
        }

    def fn_render_siem_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ma = u.int_in(d["mtta_min"], 1, 100000)
        sa = u.int_in(d["sla_ack"], 1, 100000)
        mr = u.int_in(d["mttr_min"], 1, 100000)
        sr = u.int_in(d["sla_res"], 1, 100000)
        if None in (ma, sa, mr, sr):
            return u.inv(tid, "bad_input")
        ao = max(0, ma - sa)
        ro = max(0, mr - sr)
        return {
            "task_id": tid,
            "status": "valid",
            "ack_over": ao,
            "res_over": ro,
            "sla_pass": ao == 0 and ro == 0,
        }

    RENDER_FNS = {
        "leg-shadow-ai-egress-audit": fn_render_shd_ai,
        "leg-shared-resp-matrix-audit": fn_render_srm_aud,
        "leg-siem-legal-hold-export-qa": fn_render_siem_lh,
        "leg-siem-log-retention-sla": fn_render_siem_ret,
        "leg-siem-mtta-mttr-sla-audit": fn_render_siem_sla,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_siem_cst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["idx_cnt"], 1, 1000)
        ui = u.int_in(d["under_idx"], 0, 1000)
        gd = u.int_in(d["gb_day"], 1, 100000)
        cg = u.int_in(d["cents_gb"], 1, 10000)
        if None in (ic, ui, gd, cg) or ui > ic:
            return u.inv(tid, "bad_input")
        dc = gd * cg
        return {
            "task_id": tid,
            "status": "valid",
            "day_cents": dc,
            "mo_cents": dc * 30,
            "tier_pass": ui == 0,
        }

    def fn_render_sig_hsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["certs_cnt"], 1, 500)
        hh = u.int_in(d["hsm_held"], 0, 500)
        rh = u.int_in(d["rev_hrs"], 1, 720)
        ec = u.int_in(d["exp_cnt"], 0, 500)
        if None in (cc, hh, rh, ec) or hh > cc or ec > cc:
            return u.inv(tid, "bad_input")
        sk = cc - hh
        rok = rh <= 24
        return {
            "task_id": tid,
            "status": "valid",
            "soft_keys": sk,
            "rev_ok": rok,
            "cust_pass": sk == 0 and rok and ec == 0,
        }

    def fn_render_slsa_add(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slsa_lvl"], 0, 4)
        sc = u.int_in(d["sig_cnt"], 0, 5000)
        ac = u.int_in(d["art_cnt"], 1, 5000)
        ch = u.int_in(d["cve_hrs"], 1, 720)
        if None in (sl, sc, ac, ch) or sc > ac:
            return u.inv(tid, "bad_input")
        un = ac - sc
        cok = ch <= 24
        return {
            "task_id": tid,
            "status": "valid",
            "unsig": un,
            "cve_ok": cok,
            "slsa_pass": sl >= 3 and un == 0 and cok,
        }

    def fn_render_soc2_bg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sess_cnt"], 1, 5000)
        tl = u.int_in(d["tkt_link"], 0, 5000)
        ac = u.int_in(d["appr_cnt"], 0, 5000)
        dm = u.int_in(d["dur_max"], 1, 1440)
        if None in (sc, tl, ac, dm) or tl > sc or ac > sc:
            return u.inv(tid, "bad_input")
        ul = sc - tl
        ua = sc - ac
        return {
            "task_id": tid,
            "status": "valid",
            "unlinked": ul,
            "unappr": ua,
            "bg_pass": ul == 0 and ua == 0 and dm <= 240,
        }

    def fn_render_bom_slsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["art_tot"], 1, 5000)
        po = u.int_in(d["prov_ok"], 0, 5000)
        gd = u.int_in(d["gpl_deps"], 0, 500)
        ud = u.int_in(d["unk_deps"], 0, 500)
        if None in (at, po, gd, ud) or po > at:
            return u.inv(tid, "bad_input")
        mp = at - po
        ir = gd + ud
        return {
            "task_id": tid,
            "status": "valid",
            "miss_prov": mp,
            "ip_risk": ir,
            "ma_pass": mp == 0 and ir == 0,
        }

    RENDER_FNS = {
        "leg-siem-retention-cost-tier": fn_render_siem_cst,
        "leg-signing-cert-hsm-custody": fn_render_sig_hsm,
        "leg-slsa-supplychain-addendum": fn_render_slsa_add,
        "leg-soc2-breakglass-db-audit": fn_render_soc2_bg,
        "leg-software-bom-slsa-provenance": fn_render_bom_slsa,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_sox_rf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        isamp = u.int_in(d["int_samp"], 1, 500)
        rd = u.int_in(d["rem_days"], 1, 365)
        td = u.int_in(d["tot_days"], 30, 366)
        ec = u.int_in(d["exc_cnt"], 0, 500)
        if None in (isamp, rd, td, ec) or rd > td or ec > isamp:
            return u.inv(tid, "bad_input")
        base_rf = max(1, u.div_he(isamp * rd, td))
        rf = base_rf + ec * 2
        return {
            "task_id": tid,
            "status": "valid",
            "rf_samp": rf,
            "tot_samp": isamp + rf,
            "clean_int": ec == 0,
        }

    def fn_render_sox_job(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jr = u.int_in(d["jobs_run"], 1, 100000)
        jf = u.int_in(d["jobs_fail"], 0, 100000)
        to = u.int_in(d["tkt_open"], 0, 100000)
        ro = u.int_in(d["res_ok"], 0, 100000)
        if None in (jr, jf, to, ro) or jf > jr or to > jf or ro > jf:
            return u.inv(tid, "bad_input")
        ut = jf - to
        ur = jf - ro
        return {
            "task_id": tid,
            "status": "valid",
            "untkt": ut,
            "unres": ur,
            "itgc_pass": ut == 0 and ur == 0,
        }

    def fn_render_sso_scm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bu = u.int_in(d["base_usd"], 1, 10**7)
        su = u.int_in(d["sso_usd"], 0, 10**7)
        sm = u.int_in(d["saml_sup"], 0, 100)
        sc = u.int_in(d["scim_sup"], 0, 100)
        if None in (bu, su, sm, sc):
            return u.inv(tid, "bad_input")
        bps = u.div_he(su * 10000, bu)
        nt = su == 0
        return {
            "task_id": tid,
            "status": "valid",
            "tax_bps": bps,
            "no_tax": nt,
            "sso_pass": sm >= 1 and sc >= 1 and nt,
        }

    def fn_render_stg_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tbl_scan"], 1, 5000)
        pr = u.int_in(d["pii_rows"], 0, 10**7)
        so = u.int_in(d["scrub_ok"], 0, 10**7)
        kh = u.int_in(d["key_hits"], 0, 5000)
        if None in (ts, pr, so, kh) or so > pr:
            return u.inv(tid, "bad_input")
        rr = pr - so
        bps = u.div_he(so * 10000, pr) if pr > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "raw_rows": rr,
            "scrub_bps": bps,
            "stg_pass": rr == 0 and kh == 0,
        }

    def fn_render_sub_isa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["prime_cl"], 1, 500)
        sc = u.int_in(d["sub_cl"], 0, 500)
        bp = u.int_in(d["brch_p"], 1, 720)
        bs = u.int_in(d["brch_s"], 1, 720)
        if None in (pc, sc, bp, bs) or sc > pc:
            return u.inv(tid, "bad_input")
        gap = pc - sc
        cok = bs <= bp
        return {
            "task_id": tid,
            "status": "valid",
            "cl_gap": gap,
            "clk_ok": cok,
            "flow_pass": gap == 0 and cok,
        }

    RENDER_FNS = {
        "leg-sox-404-rollforward-calc": fn_render_sox_rf,
        "leg-sox-batch-job-exception": fn_render_sox_job,
        "leg-sso-scim-commitment-check": fn_render_sso_scm,
        "leg-staging-db-pii-scrub-scan": fn_render_stg_pii,
        "leg-subcontractor-isa-flowdown": fn_render_sub_isa,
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
