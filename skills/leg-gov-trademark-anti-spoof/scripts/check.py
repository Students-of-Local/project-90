#!/usr/bin/env python3
"""Clean-room independent verifier for leg-gov-trademark-anti-spoof."""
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

    def fn_check_tm_spf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        brand = u.str_id(d["brand_domain"], 80)
        dmarc_txt = u.str_id(d["brand_dmarc"], 160)
        look_txt = u.str_id(d["lookalikes_spec"], 220)
        if any(x is None for x in (brand, dmarc_txt, look_txt)):
            return u.inv(tid, "bad_input")
        brand = brand.lower()
        if "." not in brand or " " in brand:
            return u.inv(tid, "bad_domain")
        kv = {}
        for tok in dmarc_txt.split(";"):
            t = tok.strip()
            if not t:
                continue
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_dmarc")
            kv[t[:eq].strip().lower()] = t[eq + 1:].strip().lower()
        if kv.get("v") != "dmarc1" or kv.get("p") not in {"none", "quarantine", "reject"}:
            return u.inv(tid, "bad_dmarc")
        pct_val = u.csv_int(kv.get("pct", "100"), 0, 100)
        if pct_val is None:
            return u.inv(tid, "bad_dmarc")
        enf = (kv["p"] == "reject") and (pct_val == 100)
        td_list = []
        mon_n = 0
        for item in look_txt.split("|"):
            cols = [c.strip().lower() for c in item.split(",")]
            if len(cols) != 4:
                return u.inv(tid, "bad_lookalike")
            host, mx, spf, dp = cols
            if "." not in host or host == brand or mx not in ("mx", "nomx") or spf not in ("spf", "nospf") or dp not in ("reject", "quarantine", "none"):
                return u.inv(tid, "bad_lookalike")
            active_spoof = (mx == "mx") or (spf == "spf" and dp != "reject")
            if active_spoof:
                td_list.append(host)
            else:
                mon_n += 1
        td_list.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "brand_domain": brand,
            "brand_dmarc_policy": kv["p"],
            "brand_dmarc_enforced": enf,
            "takedown_domains": td_list,
            "takedown_count": len(td_list),
            "monitor_count": mon_n,
            "high_risk": (len(td_list) >= 1) or (not enf),
        }

    def fn_check_gpc_hdr(tid, d, u):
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
        r = u.int_in(d["req_cnt"], 1, 10000)
        h = u.int_in(d["hon_cnt"], 0, 10000)
        t = u.int_in(d["track_fired"], 0, 10000)
        s = u.int_in(d["sale_flag"], 0, 100)
        if any(x is None for x in (r, h, t, s)) or h > r:
            return u.inv(tid, "bad_input")
        drop = r - h
        pct = rhe(h * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "ignored": drop,
            "hon_bps": pct,
            "gpc_pass": (drop + t + s) == 0,
        }

    def fn_check_rma_wip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["drives_cnt"], 1, 5000)
        r = u.int_in(d["retain_cnt"], 0, 5000)
        w = u.int_in(d["wiped_cnt"], 0, 5000)
        c = u.int_in(d["cert_cnt"], 0, 5000)
        if any(x is None for x in (n, r, w, c)) or (r + w) > n or c > w:
            return u.inv(tid, "bad_input")
        raw = n - (r + w)
        no_c = w - c
        return {
            "task_id": tid,
            "status": "valid",
            "exposed": raw,
            "uncert": no_c,
            "rma_pass": (raw + no_c) == 0,
        }

    def fn_check_hip_baa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["baa_days"], 1, 180)
        b = u.int_in(d["basa_days"], 1, 180)
        r = u.int_in(d["req_cl"], 1, 200)
        m = u.int_in(d["met_cl"], 0, 200)
        if any(x is None for x in (a, b, r, m)) or m > r:
            return u.inv(tid, "bad_input")
        miss_c = r - m
        tm_ok = not (b > a)
        return {
            "task_id": tid,
            "status": "valid",
            "cl_gap": miss_c,
            "clock_ok": tm_ok,
            "parity_ok": (miss_c == 0) and tm_ok,
        }

    def fn_check_dev_hld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["dep_cnt"], 1, 5000)
        h = u.int_in(d["hold_cnt"], 0, 5000)
        q = u.int_in(d["wipe_q"], 0, 5000)
        b = u.int_in(d["blocked_w"], 0, 5000)
        if any(x is None for x in (p, h, q, b)) or h > p or b > q:
            return u.inv(tid, "bad_input")
        rk = h - b if h > b else 0
        ok_w = q - b
        return {
            "task_id": tid,
            "status": "valid",
            "at_risk": rk,
            "safe_wipe": ok_w,
            "hold_pass": not (rk >= 1),
        }

    CHECK_FNS = {
        "leg-gov-trademark-anti-spoof": fn_check_tm_spf,
        "leg-gpc-optout-header-audit": fn_check_gpc_hdr,
        "leg-hardware-rma-media-sanitize": fn_check_rma_wip,
        "leg-hipaa-basa-flowdown-audit": fn_check_hip_baa,
        "leg-hold-departing-device-hold": fn_check_dev_hld,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "idp_baa": "leg-identity-federation-baa-check",
        "iso_pim": "leg-iso27701-pims-crosswalk",
        "k8s_pss": "leg-k8s-pss-cis-audit",
        "k8s_rbc": "leg-k8s-rbac-wildcard-audit",
        "kyb_ubo": "leg-kyb-ubo-25pct-rollup",
    }

    def fn_check_idp_baa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["log_days"], 1, 3650)
        m = u.int_in(d["mfa_pct"], 0, 100)
        s = u.int_in(d["scim_min"], 1, 1440)
        b = u.int_in(d["baa_cl"], 0, 100)
        if any(x is None for x in (l, m, s, b)):
            return u.inv(tid, "bad_input")
        c1 = l > 364
        c2 = m > 99
        c3 = s < 16
        return {
            "task_id": tid,
            "status": "valid",
            "log_ok": c1,
            "mfa_ok": c2,
            "scim_ok": c3,
            "idp_pass": c1 and c2 and c3 and (b > 0),
        }

    def fn_check_iso_pim(tid, d, u):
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
        r1 = u.int_in(d["a_req"], 1, 200)
        m1 = u.int_in(d["a_met"], 0, 200)
        r2 = u.int_in(d["b_req"], 1, 200)
        m2 = u.int_in(d["b_met"], 0, 200)
        if any(x is None for x in (r1, m1, r2, m2)) or m1 > r1 or m2 > r2:
            return u.inv(tid, "bad_input")
        tot_r = r1 + r2
        tot_m = m1 + m2
        rem = tot_r - tot_m
        pct = rhe(tot_m * 10000, tot_r)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_gap": rem,
            "cov_bps": pct,
            "pims_pass": not (rem >= 1),
        }

    def fn_check_k8s_pss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["workload_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        n_pods = 0
        tot_v = 0
        bad_p = []
        tags = set()
        names = set()
        for seg in txt.split("|"):
            fields = {}
            for item in seg.split(";"):
                s = item.strip()
                if not s:
                    continue
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_yaml")
                fields[s[:eq].strip()] = s[eq + 1:].strip()
            nm = fields.get("pod", "")
            if not nm or nm in names:
                return u.inv(tid, "bad_yaml")
            names.add(nm)
            n_pods += 1
            errs = []
            if fields.get("privileged", "false").lower() == "true":
                errs.append("privileged_container")
            if fields.get("runAsNonRoot", "false").lower() != "true":
                errs.append("runs_as_root")
            if fields.get("allowPrivilegeEscalation", "true").lower() != "false":
                errs.append("priv_escalation")
            drop_set = {x.strip().upper() for x in fields.get("capsDrop", "").split(",") if x.strip()}
            if "ALL" not in drop_set:
                errs.append("caps_not_dropped")
            if fields.get("seccomp", "") not in {"RuntimeDefault", "Localhost"}:
                errs.append("bad_seccomp")
            if errs:
                bad_p.append(nm)
                tot_v += len(errs)
                for e in errs:
                    tags.add(e)
        if n_pods == 0:
            return u.inv(tid, "bad_yaml")
        bad_p.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pod_count": n_pods,
            "violation_count": tot_v,
            "failing_pods": bad_p,
            "findings": sorted(tags),
            "pss_pass": tot_v == 0,
        }

    def fn_check_k8s_rbc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["rbac_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        r_cnt = 0
        b_cnt = 0
        w_list = []
        ca_list = []
        issues = set()
        for seg in txt.split("|"):
            obj = {}
            for part in seg.split(";"):
                p = part.strip()
                if not p:
                    continue
                eq = p.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_yaml")
                obj[p[:eq].strip()] = p[eq + 1:].strip()
            kd = obj.get("kind", "")
            nm = obj.get("name", "")
            if not nm or kd not in {"ClusterRole", "Role", "ClusterRoleBinding", "RoleBinding"}:
                return u.inv(tid, "bad_yaml")
            if kd in {"ClusterRole", "Role"}:
                r_cnt += 1
                vs = [z.strip() for z in obj.get("verbs", "").split(",") if z.strip()]
                rs = [z.strip() for z in obj.get("resources", "").split(",") if z.strip()]
                if not vs or not rs:
                    return u.inv(tid, "bad_yaml")
                bad_w = False
                if "*" in vs:
                    issues.add("wildcard_verb")
                    bad_w = True
                if "*" in rs:
                    issues.add("wildcard_resource")
                    bad_w = True
                if "secrets" in rs:
                    issues.add("secrets_access")
                if bad_w:
                    w_list.append(nm)
            else:
                b_cnt += 1
                rr = obj.get("role", "")
                sb = obj.get("subject", "")
                if not rr or not sb:
                    return u.inv(tid, "bad_yaml")
                if rr == "cluster-admin":
                    ca_list.append(sb)
                    issues.add("cluster_admin_bound")
                if sb in {"system:anonymous", "system:unauthenticated"}:
                    issues.add("anon_binding")
        if r_cnt + b_cnt == 0:
            return u.inv(tid, "bad_yaml")
        return {
            "task_id": tid,
            "status": "valid",
            "role_count": r_cnt,
            "binding_count": b_cnt,
            "wildcard_roles": sorted(w_list),
            "cluster_admin_subjects": sorted(ca_list),
            "findings": sorted(issues),
            "rbac_pass": len(issues) == 0,
        }

    def fn_check_kyb_ubo(tid, d, u):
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
        b0 = u.int_in(d["dir_bps"], 0, 10000)
        b1 = u.int_in(d["l1_bps"], 0, 10000)
        b2 = u.int_in(d["l2_bps"], 0, 10000)
        k = u.int_in(d["kyc_done"], 0, 100)
        if any(x is None for x in (b0, b1, b2, k)):
            return u.inv(tid, "bad_input")
        in_b = rhe(b1 * b2, 10000)
        tot = b0 + in_b
        if tot > 10000:
            return u.inv(tid, "bad_input")
        flag = tot > 2499
        ok = True if not flag else k > 0
        return {
            "task_id": tid,
            "status": "valid",
            "indir_bps": in_b,
            "eff_bps": tot,
            "is_ubo": flag,
            "ubo_ok": ok,
        }

    CHECK_FNS = {
        "leg-identity-federation-baa-check": fn_check_idp_baa,
        "leg-iso27701-pims-crosswalk": fn_check_iso_pim,
        "leg-k8s-pss-cis-audit": fn_check_k8s_pss,
        "leg-k8s-rbac-wildcard-audit": fn_check_k8s_rbc,
        "leg-kyb-ubo-25pct-rollup": fn_check_kyb_ubo,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "eln_hsh": "leg-lab-notebook-eln-hash-qa",
        "llm_pii": "leg-llm-guardrail-pii-eval",
        "log_msk": "leg-log-schema-pii-mask-lint",
        "vdr_gap": "leg-ma-cyber-dd-vdr-gap-audit",
        "mc_rmf": "leg-model-card-nist-ai-rmf",
    }

    def fn_check_eln_hsh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ent_cnt"], 1, 10000)
        w = u.int_in(d["wit_cnt"], 0, 10000)
        h = u.int_in(d["hash_ok"], 0, 10000)
        l = u.int_in(d["late_d"], 0, 3650)
        if any(x is None for x in (e, w, h, l)) or w > e or h > e:
            return u.inv(tid, "bad_input")
        d1 = e - w
        d2 = e - h
        return {
            "task_id": tid,
            "status": "valid",
            "unwit": d1,
            "bad_hash": d2,
            "eln_pass": (d1 + d2 + l) == 0,
        }

    def fn_check_llm_pii(tid, d, u):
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
        t = u.int_in(d["tests_cnt"], 1, 50000)
        p = u.int_in(d["pii_leak"], 0, 50000)
        s = u.int_in(d["sec_leak"], 0, 50000)
        r = u.int_in(d["ref_ok"], 0, 50000)
        if any(x is None for x in (t, p, s, r)) or p > t or s > t or r > t:
            return u.inv(tid, "bad_input")
        lk = p + s
        rate = rhe(r * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_leak": lk,
            "ref_bps": rate,
            "eval_pass": (lk == 0) and (rate > 9499),
        }

    def fn_check_log_msk(tid, d, u):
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
        f = u.int_in(d["flds_cnt"], 1, 5000)
        s = u.int_in(d["sens_cnt"], 0, 5000)
        m = u.int_in(d["mask_cnt"], 0, 5000)
        r = u.int_in(d["raw_hits"], 0, 5000)
        if any(x is None for x in (f, s, m, r)) or s > f or m > s:
            return u.inv(tid, "bad_input")
        gap = s - m
        pct = 10000 if s == 0 else rhe(m * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "unmasked": gap,
            "mask_bps": pct,
            "log_pass": (gap + r) == 0,
        }

    def fn_check_vdr_gap(tid, d, u):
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
        r = u.int_in(d["req_docs"], 1, 2000)
        p = u.int_in(d["up_docs"], 0, 2000)
        q0 = u.int_in(d["p0_req"], 0, 500)
        u0 = u.int_in(d["p0_up"], 0, 500)
        if any(x is None for x in (r, p, q0, u0)) or p > r or q0 > r or u0 > q0:
            return u.inv(tid, "bad_input")
        g_all = r - p
        g_p0 = q0 - u0
        rate = rhe(p * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_all": g_all,
            "miss_p0": g_p0,
            "cov_bps": rate,
            "vdr_pass": (g_p0 == 0) and (rate > 8999),
        }

    def fn_check_mc_rmf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["card_md"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        found = {}
        active = ""
        titled = False
        for part in txt.split("|"):
            p = part.strip()
            if not p:
                continue
            if p.startswith("# ") and p[2:].strip():
                titled = True
                active = ""
            elif p.startswith("## ") and p[3:].strip():
                active = p[3:].strip().lower()
                if active not in found:
                    found[active] = False
            elif active:
                found[active] = True
        if not titled or len(found) == 0:
            return u.inv(tid, "bad_markdown")
        n_list = ["evaluation", "intended use", "limitations", "risk management"]
        i_list = ["data provenance", "governance", "human oversight", "monitoring"]
        gn = [x for x in n_list if not found.get(x, False)]
        gi = [x for x in i_list if not found.get(x, False)]
        ok_n = (len(n_list) - len(gn)) + (len(i_list) - len(gi))
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "section_count": len(found),
            "missing_nist": gn,
            "missing_iso": gi,
            "coverage_bps": rhe(ok_n * 10000, 8),
            "card_pass": (len(gn) + len(gi)) == 0,
        }

    CHECK_FNS = {
        "leg-lab-notebook-eln-hash-qa": fn_check_eln_hsh,
        "leg-llm-guardrail-pii-eval": fn_check_llm_pii,
        "leg-log-schema-pii-mask-lint": fn_check_log_msk,
        "leg-ma-cyber-dd-vdr-gap-audit": fn_check_vdr_gap,
        "leg-model-card-nist-ai-rmf": fn_check_mc_rmf,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "soc_sla": "leg-mssp-soc-escalation-sla",
        "pki_exp": "leg-mtls-ca-expiry-inventory",
        "nist_53": "leg-nist-800-53-baseline-lint",
        "oss_gate": "leg-oss-cve-license-dual-gate",
        "oss_frk": "leg-oss-fork-license-drift-qa",
    }

    def fn_check_soc_sla(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["p1_min"], 1, 1440)
        b = u.int_in(d["p2_min"], 1, 1440)
        c = u.int_in(d["p3_hrs"], 1, 168)
        e = u.int_in(d["p4_hrs"], 1, 336)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        k1 = a < 16
        k2 = b < 61
        k3 = c < 5
        return {
            "task_id": tid,
            "status": "valid",
            "p1_ok": k1,
            "p2_ok": k2,
            "p3_ok": k3,
            "soc_pass": k1 and k2 and k3 and (e < 25),
        }

    def fn_check_pki_exp(tid, d, u):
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
        c = u.int_in(d["certs_cnt"], 1, 50000)
        e = u.int_in(d["exp_30d"], 0, 50000)
        w = u.int_in(d["weak_alg"], 0, 50000)
        r = u.int_in(d["rev_cnt"], 0, 50000)
        if any(x is None for x in (c, e, w, r)) or e > c or w > c or r > c:
            return u.inv(tid, "bad_input")
        bad = e + w
        ok_c = c - bad if c > bad else 0
        rate = rhe(ok_c * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "action_cnt": bad,
            "health_bps": rate,
            "pki_pass": not (bad >= 1),
        }

    def fn_check_nist_53(tid, d, u):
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
        t = u.int_in(d["ctrl_tot"], 1, 2000)
        i = u.int_in(d["ctrl_imp"], 0, 2000)
        g = u.int_in(d["param_gap"], 0, 2000)
        p = u.int_in(d["poam_cnt"], 0, 2000)
        if any(x is None for x in (t, i, g, p)) or i > t:
            return u.inv(tid, "bad_input")
        left = t - i
        pct = rhe(i * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unimp": left,
            "imp_bps": pct,
            "ato_rdy": (left + g) == 0,
        }

    def fn_check_oss_gate(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["deps_add"], 0, 5000)
        c = u.int_in(d["crit_cve"], 0, 500)
        h = u.int_in(d["high_cve"], 0, 500)
        g = u.int_in(d["gpl_cnt"], 0, 500)
        if any(x is None for x in (a, c, h, g)):
            return u.inv(tid, "bad_input")
        bc = c + g
        return {
            "task_id": tid,
            "status": "valid",
            "block_cnt": bc,
            "warn_cnt": h,
            "ci_pass": not (bc >= 1),
        }

    def fn_check_oss_frk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_mod"], 1, 10000)
        h = u.int_in(d["hdr_strip"], 0, 10000)
        l = u.int_in(d["lic_chg"], 0, 100)
        n = u.int_in(d["not_miss"], 0, 1000)
        if any(x is None for x in (f, h, l, n)) or h > f:
            return u.inv(tid, "bad_input")
        tot = sum((h, l, n))
        return {
            "task_id": tid,
            "status": "valid",
            "drift_sum": tot,
            "fork_pass": tot == 0,
        }

    CHECK_FNS = {
        "leg-mssp-soc-escalation-sla": fn_check_soc_sla,
        "leg-mtls-ca-expiry-inventory": fn_check_pki_exp,
        "leg-nist-800-53-baseline-lint": fn_check_nist_53,
        "leg-oss-cve-license-dual-gate": fn_check_oss_gate,
        "leg-oss-fork-license-drift-qa": fn_check_oss_frk,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Brand email domain + lookalike domain DMARC/MX telemetry to takedown": "leg-gov-trademark-anti-spoof",
  "HAR capture + consent state log to Sec-GPC: 1 signal compliance report": "leg-gpc-optout-header-audit",
  "Enterprise hardware warranty/RMA text to drive-retention & wipe JSON": "leg-hardware-rma-media-sanitize",
  "Prime HIPAA BAA vs subcontractor BASA text to 45 CFR 164.502 parity JSON": "leg-hipaa-basa-flowdown-audit",
  "HR offboarding roster + legal-hold list + ITAM wipe queue to wipe block": "leg-hold-departing-device-hold",
  "IdP enterprise contract + security addendum to directory & audit JSON": "leg-identity-federation-baa-check",
  "ISO 27701 PIMS matrix JSON to Controller/Processor Annex A/B audit": "leg-iso27701-pims-crosswalk",
  "Kubernetes cluster workloads YAML to Pod Security Standards Restricted diff": "leg-k8s-pss-cis-audit",
  "ClusterRole/RoleBinding YAML dump to wildcard verbs & cluster-admin audit": "leg-k8s-rbac-wildcard-audit",
  "Corporate multi-layer ownership DAG JSON to >=25% FinCEN UBO rollup": "leg-kyb-ubo-25pct-rollup",
  "Electronic Lab Notebook (ELN) invention entries JSON to witness & hash QA": "leg-lab-notebook-eln-hash-qa",
  "LLM prompt/response test log JSONL to PII/secret leakage & refusal check": "leg-llm-guardrail-pii-eval",
  "Structured logging JSON schemas + sample logs to unmasked secret/PII lint": "leg-log-schema-pii-mask-lint",
  "M&A target cyber diligence VDR index vs requested checklist to missing QA": "leg-ma-cyber-dd-vdr-gap-audit",
  "LLM/ML model card Markdown to NIST AI RMF & ISO 42001 section-gap JSON": "leg-model-card-nist-ai-rmf",
  "Managed SOC/MDR contract text to P1-P4 alert triage & containment JSON": "leg-mssp-soc-escalation-sla",
  "Service mesh / PKI cert inventory JSON to <30d expiry & weak-algo audit": "leg-mtls-ca-expiry-inventory",
  "NIST SP 800-53 Rev 5 control JSON + baseline spec to parameter gap audit": "leg-nist-800-53-baseline-lint",
  "PR dependency diff (Cargo.lock/package-lock) to license + CVE CI gate": "leg-oss-cve-license-dual-gate",
  "Internal OSS fork commits + upstream LICENSE diff to header-strip check": "leg-oss-fork-license-drift-qa"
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
