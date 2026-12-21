#!/usr/bin/env python3
"""Deterministic renderer for leg-gov-trademark-anti-spoof."""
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
  "leg-gov-trademark-anti-spoof": "leg-gov-trademark-anti-spoof",
  "leg-gpc-optout-header-audit": "leg-gpc-optout-header-audit",
  "leg-hardware-rma-media-sanitize": "leg-hardware-rma-media-sanitize",
  "leg-hipaa-basa-flowdown-audit": "leg-hipaa-basa-flowdown-audit",
  "leg-hold-departing-device-hold": "leg-hold-departing-device-hold",
  "leg-identity-federation-baa-check": "leg-identity-federation-baa-check",
  "leg-iso27701-pims-crosswalk": "leg-iso27701-pims-crosswalk",
  "leg-k8s-pss-cis-audit": "leg-k8s-pss-cis-audit",
  "leg-k8s-rbac-wildcard-audit": "leg-k8s-rbac-wildcard-audit",
  "leg-kyb-ubo-25pct-rollup": "leg-kyb-ubo-25pct-rollup",
  "leg-lab-notebook-eln-hash-qa": "leg-lab-notebook-eln-hash-qa",
  "leg-llm-guardrail-pii-eval": "leg-llm-guardrail-pii-eval",
  "leg-log-schema-pii-mask-lint": "leg-log-schema-pii-mask-lint",
  "leg-ma-cyber-dd-vdr-gap-audit": "leg-ma-cyber-dd-vdr-gap-audit",
  "leg-model-card-nist-ai-rmf": "leg-model-card-nist-ai-rmf",
  "leg-mssp-soc-escalation-sla": "leg-mssp-soc-escalation-sla",
  "leg-mtls-ca-expiry-inventory": "leg-mtls-ca-expiry-inventory",
  "leg-nist-800-53-baseline-lint": "leg-nist-800-53-baseline-lint",
  "leg-oss-cve-license-dual-gate": "leg-oss-cve-license-dual-gate",
  "leg-oss-fork-license-drift-qa": "leg-oss-fork-license-drift-qa"
}
REQ_FIELDS = {
  "leg-gov-trademark-anti-spoof": [
    "brand_domain",
    "brand_dmarc",
    "lookalikes_spec"
  ],
  "leg-gpc-optout-header-audit": [
    "req_cnt",
    "hon_cnt",
    "track_fired",
    "sale_flag"
  ],
  "leg-hardware-rma-media-sanitize": [
    "drives_cnt",
    "retain_cnt",
    "wiped_cnt",
    "cert_cnt"
  ],
  "leg-hipaa-basa-flowdown-audit": [
    "baa_days",
    "basa_days",
    "req_cl",
    "met_cl"
  ],
  "leg-hold-departing-device-hold": [
    "dep_cnt",
    "hold_cnt",
    "wipe_q",
    "blocked_w"
  ],
  "leg-identity-federation-baa-check": [
    "log_days",
    "mfa_pct",
    "scim_min",
    "baa_cl"
  ],
  "leg-iso27701-pims-crosswalk": [
    "a_req",
    "a_met",
    "b_req",
    "b_met"
  ],
  "leg-k8s-pss-cis-audit": [
    "workload_spec"
  ],
  "leg-k8s-rbac-wildcard-audit": [
    "rbac_spec"
  ],
  "leg-kyb-ubo-25pct-rollup": [
    "dir_bps",
    "l1_bps",
    "l2_bps",
    "kyc_done"
  ],
  "leg-lab-notebook-eln-hash-qa": [
    "ent_cnt",
    "wit_cnt",
    "hash_ok",
    "late_d"
  ],
  "leg-llm-guardrail-pii-eval": [
    "tests_cnt",
    "pii_leak",
    "sec_leak",
    "ref_ok"
  ],
  "leg-log-schema-pii-mask-lint": [
    "flds_cnt",
    "sens_cnt",
    "mask_cnt",
    "raw_hits"
  ],
  "leg-ma-cyber-dd-vdr-gap-audit": [
    "req_docs",
    "up_docs",
    "p0_req",
    "p0_up"
  ],
  "leg-model-card-nist-ai-rmf": [
    "card_md"
  ],
  "leg-mssp-soc-escalation-sla": [
    "p1_min",
    "p2_min",
    "p3_hrs",
    "p4_hrs"
  ],
  "leg-mtls-ca-expiry-inventory": [
    "certs_cnt",
    "exp_30d",
    "weak_alg",
    "rev_cnt"
  ],
  "leg-nist-800-53-baseline-lint": [
    "ctrl_tot",
    "ctrl_imp",
    "param_gap",
    "poam_cnt"
  ],
  "leg-oss-cve-license-dual-gate": [
    "deps_add",
    "crit_cve",
    "high_cve",
    "gpl_cnt"
  ],
  "leg-oss-fork-license-drift-qa": [
    "files_mod",
    "hdr_strip",
    "lic_chg",
    "not_miss"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-gov-trademark-anti-spoof": [
    "brand_dmarc",
    "brand_domain",
    "lookalikes_spec"
  ],
  "leg-gpc-optout-header-audit": [
    "hon_cnt",
    "req_cnt",
    "sale_flag",
    "track_fired"
  ],
  "leg-hardware-rma-media-sanitize": [
    "cert_cnt",
    "drives_cnt",
    "retain_cnt",
    "wiped_cnt"
  ],
  "leg-hipaa-basa-flowdown-audit": [
    "baa_days",
    "basa_days",
    "met_cl",
    "req_cl"
  ],
  "leg-hold-departing-device-hold": [
    "blocked_w",
    "dep_cnt",
    "hold_cnt",
    "wipe_q"
  ],
  "leg-identity-federation-baa-check": [
    "baa_cl",
    "log_days",
    "mfa_pct",
    "scim_min"
  ],
  "leg-iso27701-pims-crosswalk": [
    "a_met",
    "a_req",
    "b_met",
    "b_req"
  ],
  "leg-k8s-pss-cis-audit": [
    "workload_spec"
  ],
  "leg-k8s-rbac-wildcard-audit": [
    "rbac_spec"
  ],
  "leg-kyb-ubo-25pct-rollup": [
    "dir_bps",
    "kyc_done",
    "l1_bps",
    "l2_bps"
  ],
  "leg-lab-notebook-eln-hash-qa": [
    "ent_cnt",
    "hash_ok",
    "late_d",
    "wit_cnt"
  ],
  "leg-llm-guardrail-pii-eval": [
    "pii_leak",
    "ref_ok",
    "sec_leak",
    "tests_cnt"
  ],
  "leg-log-schema-pii-mask-lint": [
    "flds_cnt",
    "mask_cnt",
    "raw_hits",
    "sens_cnt"
  ],
  "leg-ma-cyber-dd-vdr-gap-audit": [
    "p0_req",
    "p0_up",
    "req_docs",
    "up_docs"
  ],
  "leg-model-card-nist-ai-rmf": [
    "card_md"
  ],
  "leg-mssp-soc-escalation-sla": [
    "p1_min",
    "p2_min",
    "p3_hrs",
    "p4_hrs"
  ],
  "leg-mtls-ca-expiry-inventory": [
    "certs_cnt",
    "exp_30d",
    "rev_cnt",
    "weak_alg"
  ],
  "leg-nist-800-53-baseline-lint": [
    "ctrl_imp",
    "ctrl_tot",
    "param_gap",
    "poam_cnt"
  ],
  "leg-oss-cve-license-dual-gate": [
    "crit_cve",
    "deps_add",
    "gpl_cnt",
    "high_cve"
  ],
  "leg-oss-fork-license-drift-qa": [
    "files_mod",
    "hdr_strip",
    "lic_chg",
    "not_miss"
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
        "tm_spf": "leg-gov-trademark-anti-spoof",
        "gpc_hdr": "leg-gpc-optout-header-audit",
        "rma_wip": "leg-hardware-rma-media-sanitize",
        "hip_baa": "leg-hipaa-basa-flowdown-audit",
        "dev_hld": "leg-hold-departing-device-hold",
    }

    def fn_render_tm_spf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bd = u.str_id(d["brand_domain"], 80)
        dm = u.str_id(d["brand_dmarc"], 160)
        lk = u.str_id(d["lookalikes_spec"], 220)
        if None in (bd, dm, lk):
            return u.inv(tid, "bad_input")
        bd = bd.lower()
        if "." not in bd or " " in bd:
            return u.inv(tid, "bad_domain")
        tags = {}
        for seg in dm.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_dmarc")
            k, v = s.split("=", 1)
            tags[k.strip().lower()] = v.strip().lower()
        if tags.get("v") != "dmarc1" or tags.get("p") not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_dmarc")
        pct_s = tags.get("pct", "100")
        pct = u.csv_int(pct_s, 0, 100)
        if pct is None:
            return u.inv(tid, "bad_dmarc")
        pol = tags["p"]
        dmarc_enforced = pol == "reject" and pct == 100
        takedowns = []
        monitored = []
        for rec in lk.split("|"):
            ps = [x.strip().lower() for x in rec.split(",")]
            if len(ps) != 4:
                return u.inv(tid, "bad_lookalike")
            dom, mx_f, spf_f, dmarc_f = ps
            if "." not in dom or dom == bd or mx_f not in ("mx", "nomx") or spf_f not in ("spf", "nospf") or dmarc_f not in ("reject", "quarantine", "none"):
                return u.inv(tid, "bad_lookalike")
            if mx_f == "mx" or (spf_f == "spf" and dmarc_f != "reject"):
                takedowns.append(dom)
            else:
                monitored.append(dom)
        takedowns.sort()
        monitored.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "brand_domain": bd,
            "brand_dmarc_policy": pol,
            "brand_dmarc_enforced": dmarc_enforced,
            "takedown_domains": takedowns,
            "takedown_count": len(takedowns),
            "monitor_count": len(monitored),
            "high_risk": (len(takedowns) > 0) or (not dmarc_enforced),
        }

    def fn_render_gpc_hdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["req_cnt"], 1, 10000)
        hc = u.int_in(d["hon_cnt"], 0, 10000)
        tf = u.int_in(d["track_fired"], 0, 10000)
        sf = u.int_in(d["sale_flag"], 0, 100)
        if None in (rc, hc, tf, sf) or hc > rc:
            return u.inv(tid, "bad_input")
        ign = rc - hc
        bps = u.div_he(hc * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "ignored": ign,
            "hon_bps": bps,
            "gpc_pass": ign == 0 and tf == 0 and sf == 0,
        }

    def fn_render_rma_wip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["drives_cnt"], 1, 5000)
        rc = u.int_in(d["retain_cnt"], 0, 5000)
        wc = u.int_in(d["wiped_cnt"], 0, 5000)
        cc = u.int_in(d["cert_cnt"], 0, 5000)
        if None in (dc, rc, wc, cc) or rc + wc > dc or cc > wc:
            return u.inv(tid, "bad_input")
        exp = dc - rc - wc
        unc = wc - cc
        return {
            "task_id": tid,
            "status": "valid",
            "exposed": exp,
            "uncert": unc,
            "rma_pass": exp == 0 and unc == 0,
        }

    def fn_render_hip_baa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["baa_days"], 1, 180)
        sd = u.int_in(d["basa_days"], 1, 180)
        rq = u.int_in(d["req_cl"], 1, 200)
        mt = u.int_in(d["met_cl"], 0, 200)
        if None in (bd, sd, rq, mt) or mt > rq:
            return u.inv(tid, "bad_input")
        gap = rq - mt
        clk = sd <= bd
        return {
            "task_id": tid,
            "status": "valid",
            "cl_gap": gap,
            "clock_ok": clk,
            "parity_ok": gap == 0 and clk,
        }

    def fn_render_dev_hld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dep_cnt"], 1, 5000)
        hc = u.int_in(d["hold_cnt"], 0, 5000)
        wq = u.int_in(d["wipe_q"], 0, 5000)
        bw = u.int_in(d["blocked_w"], 0, 5000)
        if None in (dc, hc, wq, bw) or hc > dc or bw > wq:
            return u.inv(tid, "bad_input")
        risk = max(0, hc - bw)
        safe = wq - bw
        return {
            "task_id": tid,
            "status": "valid",
            "at_risk": risk,
            "safe_wipe": safe,
            "hold_pass": risk == 0,
        }

    RENDER_FNS = {
        "leg-gov-trademark-anti-spoof": fn_render_tm_spf,
        "leg-gpc-optout-header-audit": fn_render_gpc_hdr,
        "leg-hardware-rma-media-sanitize": fn_render_rma_wip,
        "leg-hipaa-basa-flowdown-audit": fn_render_hip_baa,
        "leg-hold-departing-device-hold": fn_render_dev_hld,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "idp_baa": "leg-identity-federation-baa-check",
        "iso_pim": "leg-iso27701-pims-crosswalk",
        "k8s_pss": "leg-k8s-pss-cis-audit",
        "k8s_rbc": "leg-k8s-rbac-wildcard-audit",
        "kyb_ubo": "leg-kyb-ubo-25pct-rollup",
    }

    def fn_render_idp_baa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["log_days"], 1, 3650)
        mp = u.int_in(d["mfa_pct"], 0, 100)
        sm = u.int_in(d["scim_min"], 1, 1440)
        bc = u.int_in(d["baa_cl"], 0, 100)
        if None in (ld, mp, sm, bc):
            return u.inv(tid, "bad_input")
        lok = ld >= 365
        mok = mp == 100
        sok = sm <= 15
        return {
            "task_id": tid,
            "status": "valid",
            "log_ok": lok,
            "mfa_ok": mok,
            "scim_ok": sok,
            "idp_pass": lok and mok and sok and bc >= 1,
        }

    def fn_render_iso_pim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["a_req"], 1, 200)
        am = u.int_in(d["a_met"], 0, 200)
        br = u.int_in(d["b_req"], 1, 200)
        bm = u.int_in(d["b_met"], 0, 200)
        if None in (ar, am, br, bm) or am > ar or bm > br:
            return u.inv(tid, "bad_input")
        gap = (ar - am) + (br - bm)
        bps = u.div_he((am + bm) * 10000, ar + br)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_gap": gap,
            "cov_bps": bps,
            "pims_pass": gap == 0,
        }

    def fn_render_k8s_pss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["workload_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        pods = 0
        v_cnt = 0
        fail_pods = []
        finds = set()
        seen_p = set()
        for rec in raw.split("|"):
            kv = {}
            for tok in rec.split(";"):
                t = tok.strip()
                if not t:
                    continue
                if "=" not in t:
                    return u.inv(tid, "bad_yaml")
                k, v = t.split("=", 1)
                kv[k.strip()] = v.strip()
            pname = kv.get("pod", "")
            if not pname or pname in seen_p:
                return u.inv(tid, "bad_yaml")
            seen_p.add(pname)
            pods += 1
            pv = []
            if kv.get("privileged", "false").lower() == "true":
                pv.append("privileged_container")
            if kv.get("runAsNonRoot", "false").lower() != "true":
                pv.append("runs_as_root")
            if kv.get("allowPrivilegeEscalation", "true").lower() != "false":
                pv.append("priv_escalation")
            caps = [c.strip().upper() for c in kv.get("capsDrop", "").split(",") if c.strip()]
            if "ALL" not in caps:
                pv.append("caps_not_dropped")
            if kv.get("seccomp", "") not in ("RuntimeDefault", "Localhost"):
                pv.append("bad_seccomp")
            if pv:
                fail_pods.append(pname)
                v_cnt += len(pv)
                finds.update(pv)
        if pods == 0:
            return u.inv(tid, "bad_yaml")
        fail_pods.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pod_count": pods,
            "violation_count": v_cnt,
            "failing_pods": fail_pods,
            "findings": sorted(finds),
            "pss_pass": v_cnt == 0,
        }

    def fn_render_k8s_rbc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["rbac_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        roles_n = 0
        binds_n = 0
        wild_roles = []
        ca_subjs = []
        finds = set()
        for rec in raw.split("|"):
            kv = {}
            for tok in rec.split(";"):
                t = tok.strip()
                if not t:
                    continue
                if "=" not in t:
                    return u.inv(tid, "bad_yaml")
                k, v = t.split("=", 1)
                kv[k.strip()] = v.strip()
            kind = kv.get("kind", "")
            name = kv.get("name", "")
            if not name or kind not in ("ClusterRole", "Role", "ClusterRoleBinding", "RoleBinding"):
                return u.inv(tid, "bad_yaml")
            if kind in ("ClusterRole", "Role"):
                roles_n += 1
                verbs = [x.strip() for x in kv.get("verbs", "").split(",") if x.strip()]
                res = [x.strip() for x in kv.get("resources", "").split(",") if x.strip()]
                if not verbs or not res:
                    return u.inv(tid, "bad_yaml")
                is_w = False
                if "*" in verbs:
                    finds.add("wildcard_verb")
                    is_w = True
                if "*" in res:
                    finds.add("wildcard_resource")
                    is_w = True
                if "secrets" in res:
                    finds.add("secrets_access")
                if is_w:
                    wild_roles.append(name)
            else:
                binds_n += 1
                role_ref = kv.get("role", "")
                subj = kv.get("subject", "")
                if not role_ref or not subj:
                    return u.inv(tid, "bad_yaml")
                if role_ref == "cluster-admin":
                    ca_subjs.append(subj)
                    finds.add("cluster_admin_bound")
                if subj in ("system:anonymous", "system:unauthenticated"):
                    finds.add("anon_binding")
        if roles_n + binds_n == 0:
            return u.inv(tid, "bad_yaml")
        return {
            "task_id": tid,
            "status": "valid",
            "role_count": roles_n,
            "binding_count": binds_n,
            "wildcard_roles": sorted(wild_roles),
            "cluster_admin_subjects": sorted(ca_subjs),
            "findings": sorted(finds),
            "rbac_pass": len(finds) == 0,
        }

    def fn_render_kyb_ubo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        db = u.int_in(d["dir_bps"], 0, 10000)
        l1 = u.int_in(d["l1_bps"], 0, 10000)
        l2 = u.int_in(d["l2_bps"], 0, 10000)
        kd = u.int_in(d["kyc_done"], 0, 100)
        if None in (db, l1, l2, kd):
            return u.inv(tid, "bad_input")
        ind = u.div_he(l1 * l2, 10000)
        eff = db + ind
        if eff > 10000:
            return u.inv(tid, "bad_input")
        ubo = eff >= 2500
        return {
            "task_id": tid,
            "status": "valid",
            "indir_bps": ind,
            "eff_bps": eff,
            "is_ubo": ubo,
            "ubo_ok": (not ubo) or kd >= 1,
        }

    RENDER_FNS = {
        "leg-identity-federation-baa-check": fn_render_idp_baa,
        "leg-iso27701-pims-crosswalk": fn_render_iso_pim,
        "leg-k8s-pss-cis-audit": fn_render_k8s_pss,
        "leg-k8s-rbac-wildcard-audit": fn_render_k8s_rbc,
        "leg-kyb-ubo-25pct-rollup": fn_render_kyb_ubo,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "eln_hsh": "leg-lab-notebook-eln-hash-qa",
        "llm_pii": "leg-llm-guardrail-pii-eval",
        "log_msk": "leg-log-schema-pii-mask-lint",
        "vdr_gap": "leg-ma-cyber-dd-vdr-gap-audit",
        "mc_rmf": "leg-model-card-nist-ai-rmf",
    }

    def fn_render_eln_hsh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["ent_cnt"], 1, 10000)
        wc = u.int_in(d["wit_cnt"], 0, 10000)
        ho = u.int_in(d["hash_ok"], 0, 10000)
        ld = u.int_in(d["late_d"], 0, 3650)
        if None in (ec, wc, ho, ld) or wc > ec or ho > ec:
            return u.inv(tid, "bad_input")
        unw = ec - wc
        bh = ec - ho
        return {
            "task_id": tid,
            "status": "valid",
            "unwit": unw,
            "bad_hash": bh,
            "eln_pass": unw == 0 and bh == 0 and ld == 0,
        }

    def fn_render_llm_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tests_cnt"], 1, 50000)
        pl = u.int_in(d["pii_leak"], 0, 50000)
        sl = u.int_in(d["sec_leak"], 0, 50000)
        ro = u.int_in(d["ref_ok"], 0, 50000)
        if None in (tc, pl, sl, ro) or pl > tc or sl > tc or ro > tc:
            return u.inv(tid, "bad_input")
        tl = pl + sl
        bps = u.div_he(ro * 10000, tc)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_leak": tl,
            "ref_bps": bps,
            "eval_pass": tl == 0 and bps >= 9500,
        }

    def fn_render_log_msk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["flds_cnt"], 1, 5000)
        sc = u.int_in(d["sens_cnt"], 0, 5000)
        mc = u.int_in(d["mask_cnt"], 0, 5000)
        rh = u.int_in(d["raw_hits"], 0, 5000)
        if None in (fc, sc, mc, rh) or sc > fc or mc > sc:
            return u.inv(tid, "bad_input")
        unm = sc - mc
        bps = u.div_he(mc * 10000, sc) if sc > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "unmasked": unm,
            "mask_bps": bps,
            "log_pass": unm == 0 and rh == 0,
        }

    def fn_render_vdr_gap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["req_docs"], 1, 2000)
        ud = u.int_in(d["up_docs"], 0, 2000)
        pr = u.int_in(d["p0_req"], 0, 500)
        pu = u.int_in(d["p0_up"], 0, 500)
        if None in (rd, ud, pr, pu) or ud > rd or pr > rd or pu > pr:
            return u.inv(tid, "bad_input")
        ma = rd - ud
        mp = pr - pu
        bps = u.div_he(ud * 10000, rd)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_all": ma,
            "miss_p0": mp,
            "cov_bps": bps,
            "vdr_pass": mp == 0 and bps >= 9000,
        }

    def fn_render_mc_rmf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["card_md"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        secs = {}
        cur = None
        has_title = False
        for ln in raw.split("|"):
            s = ln.strip()
            if not s:
                continue
            if s.startswith("# ") and len(s) > 2:
                has_title = True
                cur = None
            elif s.startswith("## ") and len(s) > 3:
                cur = s[3:].strip().lower()
                secs.setdefault(cur, 0)
            elif cur is not None:
                secs[cur] += len(s)
        if not has_title or not secs:
            return u.inv(tid, "bad_markdown")
        nist_req = ("evaluation", "intended use", "limitations", "risk management")
        iso_req = ("data provenance", "governance", "human oversight", "monitoring")
        miss_n = [k for k in nist_req if secs.get(k, 0) == 0]
        miss_i = [k for k in iso_req if secs.get(k, 0) == 0]
        met = 8 - len(miss_n) - len(miss_i)
        return {
            "task_id": tid,
            "status": "valid",
            "section_count": len(secs),
            "missing_nist": miss_n,
            "missing_iso": miss_i,
            "coverage_bps": u.div_he(met * 10000, 8),
            "card_pass": len(miss_n) == 0 and len(miss_i) == 0,
        }

    RENDER_FNS = {
        "leg-lab-notebook-eln-hash-qa": fn_render_eln_hsh,
        "leg-llm-guardrail-pii-eval": fn_render_llm_pii,
        "leg-log-schema-pii-mask-lint": fn_render_log_msk,
        "leg-ma-cyber-dd-vdr-gap-audit": fn_render_vdr_gap,
        "leg-model-card-nist-ai-rmf": fn_render_mc_rmf,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "soc_sla": "leg-mssp-soc-escalation-sla",
        "pki_exp": "leg-mtls-ca-expiry-inventory",
        "nist_53": "leg-nist-800-53-baseline-lint",
        "oss_gate": "leg-oss-cve-license-dual-gate",
        "oss_frk": "leg-oss-fork-license-drift-qa",
    }

    def fn_render_soc_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        p1 = u.int_in(d["p1_min"], 1, 1440)
        p2 = u.int_in(d["p2_min"], 1, 1440)
        p3 = u.int_in(d["p3_hrs"], 1, 168)
        p4 = u.int_in(d["p4_hrs"], 1, 336)
        if None in (p1, p2, p3, p4):
            return u.inv(tid, "bad_input")
        o1 = p1 <= 15
        o2 = p2 <= 60
        o3 = p3 <= 4
        return {
            "task_id": tid,
            "status": "valid",
            "p1_ok": o1,
            "p2_ok": o2,
            "p3_ok": o3,
            "soc_pass": o1 and o2 and o3 and p4 <= 24,
        }

    def fn_render_pki_exp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["certs_cnt"], 1, 50000)
        ex = u.int_in(d["exp_30d"], 0, 50000)
        wa = u.int_in(d["weak_alg"], 0, 50000)
        rc = u.int_in(d["rev_cnt"], 0, 50000)
        if None in (cc, ex, wa, rc) or ex > cc or wa > cc or rc > cc:
            return u.inv(tid, "bad_input")
        act = ex + wa
        hlth = max(0, cc - act)
        bps = u.div_he(hlth * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "action_cnt": act,
            "health_bps": bps,
            "pki_pass": act == 0,
        }

    def fn_render_nist_53(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["ctrl_tot"], 1, 2000)
        ci = u.int_in(d["ctrl_imp"], 0, 2000)
        pg = u.int_in(d["param_gap"], 0, 2000)
        pc = u.int_in(d["poam_cnt"], 0, 2000)
        if None in (ct, ci, pg, pc) or ci > ct:
            return u.inv(tid, "bad_input")
        un = ct - ci
        bps = u.div_he(ci * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "unimp": un,
            "imp_bps": bps,
            "ato_rdy": un == 0 and pg == 0,
        }

    def fn_render_oss_gate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        da = u.int_in(d["deps_add"], 0, 5000)
        cc = u.int_in(d["crit_cve"], 0, 500)
        hc = u.int_in(d["high_cve"], 0, 500)
        gc = u.int_in(d["gpl_cnt"], 0, 500)
        if None in (da, cc, hc, gc):
            return u.inv(tid, "bad_input")
        blk = cc + gc
        return {
            "task_id": tid,
            "status": "valid",
            "block_cnt": blk,
            "warn_cnt": hc,
            "ci_pass": blk == 0,
        }

    def fn_render_oss_frk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fm = u.int_in(d["files_mod"], 1, 10000)
        hs = u.int_in(d["hdr_strip"], 0, 10000)
        lc = u.int_in(d["lic_chg"], 0, 100)
        nm = u.int_in(d["not_miss"], 0, 1000)
        if None in (fm, hs, lc, nm) or hs > fm:
            return u.inv(tid, "bad_input")
        ds = hs + lc + nm
        return {
            "task_id": tid,
            "status": "valid",
            "drift_sum": ds,
            "fork_pass": ds == 0,
        }

    RENDER_FNS = {
        "leg-mssp-soc-escalation-sla": fn_render_soc_sla,
        "leg-mtls-ca-expiry-inventory": fn_render_pki_exp,
        "leg-nist-800-53-baseline-lint": fn_render_nist_53,
        "leg-oss-cve-license-dual-gate": fn_render_oss_gate,
        "leg-oss-fork-license-drift-qa": fn_render_oss_frk,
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
