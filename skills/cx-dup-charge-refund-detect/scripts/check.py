#!/usr/bin/env python3
"""Clean-room independent verifier for cx-dup-charge-refund-detect."""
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
  "cx-dup-charge-refund-detect": "cx-dup-charge-refund-detect",
  "cx-email-reply-alias-spf-audit": "cx-email-reply-alias-spf-audit",
  "cx-export-backup-expiry-check": "cx-export-backup-expiry-check",
  "cx-fcr-7day-reopen-audit": "cx-fcr-7day-reopen-audit",
  "cx-field-dispatch-packet-qa": "cx-field-dispatch-packet-qa",
  "cx-firmware-log-version-extract": "cx-firmware-log-version-extract",
  "cx-follow-sun-shift-handoff": "cx-follow-sun-shift-handoff",
  "cx-hipaa-baa-phi-gate-check": "cx-hipaa-baa-phi-gate-check",
  "cx-hub-holiday-calendar-audit": "cx-hub-holiday-calendar-audit",
  "cx-incident-comms-fact-sync": "cx-incident-comms-fact-sync",
  "cx-ofac-sanctions-hit-triage": "cx-ofac-sanctions-hit-triage",
  "cx-onboarding-step-email-fill": "cx-onboarding-step-email-fill",
  "cx-oncall-rotation-fair-check": "cx-oncall-rotation-fair-check",
  "cx-org-hierarchy-sla-rollup": "cx-org-hierarchy-sla-rollup",
  "cx-outage-impacted-tenant-list": "cx-outage-impacted-tenant-list",
  "cx-outage-ticket-spike-group": "cx-outage-ticket-spike-group",
  "cx-owner-transfer-auth-check": "cx-owner-transfer-auth-check",
  "cx-pause-clock-resolution-calc": "cx-pause-clock-resolution-calc",
  "cx-pci-pan-ticket-redactor": "cx-pci-pan-ticket-redactor",
  "cx-phish-brand-header-triage": "cx-phish-brand-header-triage"
}
REQ_FIELDS = {
  "cx-dup-charge-refund-detect": [
    "amt_a",
    "amt_b",
    "gap_sec",
    "same_card"
  ],
  "cx-email-reply-alias-spf-audit": [
    "spf_ok",
    "dkim_ok",
    "fwd_ok"
  ],
  "cx-export-backup-expiry-check": [
    "sha_match",
    "age_hrs",
    "max_hrs"
  ],
  "cx-fcr-7day-reopen-audit": [
    "solved_cnt",
    "reopen_7d"
  ],
  "cx-field-dispatch-packet-qa": [
    "has_ser",
    "has_parts",
    "has_access",
    "has_win"
  ],
  "cx-firmware-log-version-extract": [
    "cur_maj",
    "cur_min",
    "min_maj",
    "min_min"
  ],
  "cx-follow-sun-shift-handoff": [
    "sev1_cnt",
    "sev2_cnt",
    "acked_cnt"
  ],
  "cx-hipaa-baa-phi-gate-check": [
    "has_phi",
    "baa_signed",
    "quarantined"
  ],
  "cx-hub-holiday-calendar-audit": [
    "hubs_cnt",
    "cal_hubs",
    "missing_dates"
  ],
  "cx-incident-comms-fact-sync": [
    "eta_banner",
    "eta_email",
    "eta_macro"
  ],
  "cx-ofac-sanctions-hit-triage": [
    "name_bps",
    "dob_match",
    "ctry_match"
  ],
  "cx-onboarding-step-email-fill": [
    "steps_tot",
    "steps_done",
    "day_num"
  ],
  "cx-oncall-rotation-fair-check": [
    "roster_spec"
  ],
  "cx-org-hierarchy-sla-rollup": [
    "parent_ent",
    "sub_ent",
    "sla_min"
  ],
  "cx-outage-impacted-tenant-list": [
    "req_tot",
    "err_5xx",
    "min_err_bps"
  ],
  "cx-outage-ticket-spike-group": [
    "cur_15m",
    "base_15m",
    "mult_x10"
  ],
  "cx-owner-transfer-auth-check": [
    "dom_ok",
    "bill_ok",
    "cur_signed"
  ],
  "cx-pause-clock-resolution-calc": [
    "audit_log"
  ],
  "cx-pci-pan-ticket-redactor": [
    "pan"
  ],
  "cx-phish-brand-header-triage": [
    "spf_pass",
    "dkim_pass",
    "dmarc_pass"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-dup-charge-refund-detect": [
    "amt_a",
    "amt_b",
    "gap_sec",
    "same_card"
  ],
  "cx-email-reply-alias-spf-audit": [
    "dkim_ok",
    "fwd_ok",
    "spf_ok"
  ],
  "cx-export-backup-expiry-check": [
    "age_hrs",
    "max_hrs",
    "sha_match"
  ],
  "cx-fcr-7day-reopen-audit": [
    "reopen_7d",
    "solved_cnt"
  ],
  "cx-field-dispatch-packet-qa": [
    "has_access",
    "has_parts",
    "has_ser",
    "has_win"
  ],
  "cx-firmware-log-version-extract": [
    "cur_maj",
    "cur_min",
    "min_maj",
    "min_min"
  ],
  "cx-follow-sun-shift-handoff": [
    "acked_cnt",
    "sev1_cnt",
    "sev2_cnt"
  ],
  "cx-hipaa-baa-phi-gate-check": [
    "baa_signed",
    "has_phi",
    "quarantined"
  ],
  "cx-hub-holiday-calendar-audit": [
    "cal_hubs",
    "hubs_cnt",
    "missing_dates"
  ],
  "cx-incident-comms-fact-sync": [
    "eta_banner",
    "eta_email",
    "eta_macro"
  ],
  "cx-ofac-sanctions-hit-triage": [
    "ctry_match",
    "dob_match",
    "name_bps"
  ],
  "cx-onboarding-step-email-fill": [
    "day_num",
    "steps_done",
    "steps_tot"
  ],
  "cx-oncall-rotation-fair-check": [
    "roster_spec"
  ],
  "cx-org-hierarchy-sla-rollup": [
    "parent_ent",
    "sla_min",
    "sub_ent"
  ],
  "cx-outage-impacted-tenant-list": [
    "err_5xx",
    "min_err_bps",
    "req_tot"
  ],
  "cx-outage-ticket-spike-group": [
    "base_15m",
    "cur_15m",
    "mult_x10"
  ],
  "cx-owner-transfer-auth-check": [
    "bill_ok",
    "cur_signed",
    "dom_ok"
  ],
  "cx-pause-clock-resolution-calc": [
    "audit_log"
  ],
  "cx-pci-pan-ticket-redactor": [
    "pan"
  ],
  "cx-phish-brand-header-triage": [
    "dkim_pass",
    "dmarc_pass",
    "spf_pass"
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
        "dup_chg": "cx-dup-charge-refund-detect",
        "spf_dkm": "cx-email-reply-alias-spf-audit",
        "exp_url": "cx-export-backup-expiry-check",
        "fcr_7d": "cx-fcr-7day-reopen-audit",
        "fld_dsp": "cx-field-dispatch-packet-qa",
    }

    def fn_check_dupc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["amt_a"], 1, 10**9)
        b = u.int_in(d["amt_b"], 1, 10**9)
        g = u.int_in(d["gap_sec"], 0, 86400)
        s = d["same_card"]
        if any(x is None for x in (a, b, g)) or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        ok = (a == b) and (g < 301) and s
        return {
            "task_id": tid,
            "status": "valid",
            "is_dup": ok,
            "refund_cents": b if ok else 0,
        }

    def fn_check_spf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s, k, f = d["spf_ok"], d["dkim_ok"], d["fwd_ok"]
        if not (isinstance(s, bool) and isinstance(k, bool) and isinstance(f, bool)):
            return u.inv(tid, "bad_input")
        au = s and k
        return {
            "task_id": tid,
            "status": "valid",
            "auth_pass": au,
            "alias_ready": au and f,
        }

    def fn_check_expu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["sha_match"]
        a = u.int_in(d["age_hrs"], 0, 2000)
        m = u.int_in(d["max_hrs"], 1, 720)
        if not isinstance(s, bool) or a is None or m is None:
            return u.inv(tid, "bad_input")
        ex = a > m
        return {
            "task_id": tid,
            "status": "valid",
            "expired": ex,
            "download_ok": s and (not ex),
        }

    def fn_check_fcr(tid, d, u):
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
        s = u.int_in(d["solved_cnt"], 1, 100000)
        r = u.int_in(d["reopen_7d"], 0, 100000)
        if s is None or r is None or r > s:
            return u.inv(tid, "bad_input")
        tf = s - r
        return {
            "task_id": tid,
            "status": "valid",
            "true_fcr": tf,
            "fcr_bps": rhe(tf * 10000, s),
        }

    def fn_check_fdsp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        vals = (d["has_ser"], d["has_parts"], d["has_access"], d["has_win"])
        if not all(isinstance(v, bool) for v in vals):
            return u.inv(tid, "bad_input")
        m = sum(1 for v in vals if v)
        return {
            "task_id": tid,
            "status": "valid",
            "checks_met": m,
            "dispatch_go": m == 4,
        }

    CHECK_FNS = {
        "cx-dup-charge-refund-detect": fn_check_dupc,
        "cx-email-reply-alias-spf-audit": fn_check_spf,
        "cx-export-backup-expiry-check": fn_check_expu,
        "cx-fcr-7day-reopen-audit": fn_check_fcr,
        "cx-field-dispatch-packet-qa": fn_check_fdsp,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "fw_ver": "cx-firmware-log-version-extract",
        "fts_ho": "cx-follow-sun-shift-handoff",
        "phi_gt": "cx-hipaa-baa-phi-gate-check",
        "hol_qa": "cx-hub-holiday-calendar-audit",
        "inc_sy": "cx-incident-comms-fact-sync",
    }

    def fn_check_fwv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["cur_maj"], 0, 99)
        b = u.int_in(d["cur_min"], 0, 999)
        c = u.int_in(d["min_maj"], 0, 99)
        e = u.int_in(d["min_min"], 0, 999)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        ge = (a > c) or (a == c and b >= e)
        return {
            "task_id": tid,
            "status": "valid",
            "meets_min": ge,
            "upgrade_req": not ge,
        }

    def fn_check_fts(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["sev1_cnt"], 0, 100)
        b = u.int_in(d["sev2_cnt"], 0, 500)
        c = u.int_in(d["acked_cnt"], 0, 600)
        if any(x is None for x in (a, b, c)) or c > (a + b):
            return u.inv(tid, "bad_input")
        t = a + b
        rem = t - c
        return {
            "task_id": tid,
            "status": "valid",
            "open_crit": t,
            "unacked": rem,
            "handoff_clean": rem == 0,
        }

    def fn_check_phi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p, b, q = d["has_phi"], d["baa_signed"], d["quarantined"]
        if not (isinstance(p, bool) and isinstance(b, bool) and isinstance(q, bool)):
            return u.inv(tid, "bad_input")
        nq = p and (not b)
        return {
            "task_id": tid,
            "status": "valid",
            "quarantine_req": nq,
            "hipaa_ok": True if (not nq or q) else False,
        }

    def fn_check_hol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hubs_cnt"], 1, 50)
        c = u.int_in(d["cal_hubs"], 0, 50)
        m = u.int_in(d["missing_dates"], 0, 500)
        if any(x is None for x in (h, c, m)) or c > h:
            return u.inv(tid, "bad_input")
        gap = h - c
        return {
            "task_id": tid,
            "status": "valid",
            "uncovered_hubs": gap,
            "cal_complete": gap == 0 and m == 0,
        }

    def fn_check_inc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["eta_banner"], 1, 1440)
        b = u.int_in(d["eta_email"], 1, 1440)
        c = u.int_in(d["eta_macro"], 1, 1440)
        if any(x is None for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        hi = a if a >= b and a >= c else (b if b >= c else c)
        lo = a if a <= b and a <= c else (b if b <= c else c)
        df = hi - lo
        return {
            "task_id": tid,
            "status": "valid",
            "eta_drift_min": df,
            "parity_ok": df == 0,
        }

    CHECK_FNS = {
        "cx-firmware-log-version-extract": fn_check_fwv,
        "cx-follow-sun-shift-handoff": fn_check_fts,
        "cx-hipaa-baa-phi-gate-check": fn_check_phi,
        "cx-hub-holiday-calendar-audit": fn_check_hol,
        "cx-incident-comms-fact-sync": fn_check_inc,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "ofac_ht": "cx-ofac-sanctions-hit-triage",
        "onb_em": "cx-onboarding-step-email-fill",
        "oncall": "cx-oncall-rotation-fair-check",
        "org_sla": "cx-org-hierarchy-sla-rollup",
        "out_ten": "cx-outage-impacted-tenant-list",
    }

    def fn_check_ofac(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["name_bps"], 0, 10000)
        db = d["dob_match"]
        ct = d["ctry_match"]
        if n is None or not isinstance(db, bool) or not isinstance(ct, bool):
            return u.inv(tid, "bad_input")
        hit = (n >= 9000) and (db or ct)
        return {
            "task_id": tid,
            "status": "valid",
            "escalate_comp": hit,
            "false_pos": not hit,
        }

    def fn_check_onb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["steps_tot"], 1, 50)
        dn = u.int_in(d["steps_done"], 0, 50)
        dy = u.int_in(d["day_num"], 1, 60)
        if any(x is None for x in (t, dn, dy)) or dn > t:
            return u.inv(tid, "bad_input")
        left = t - dn
        return {
            "task_id": tid,
            "status": "valid",
            "rem_steps": left,
            "send_nudge": (dy >= 3) and (left >= 1),
        }

    def fn_check_onc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["roster_spec"]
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
        if len(mp) != 4 or not all(k in mp for k in ("start", "days", "eng", "pto")):
            return u.inv(tid, "bad_input")
        sdate = u.parse_date(mp["start"])
        ndays = u.csv_int(mp["days"], 1, 14)
        if sdate is None or ndays is None:
            return u.inv(tid, "bad_input")
        roster = [x.strip() for x in mp["eng"].split(",")]
        if len(roster) < 1 or len(roster) > 10:
            return u.inv(tid, "bad_input")
        seen_e = set()
        for nm in roster:
            if len(nm) < 1 or len(nm) > 20 or nm in seen_e:
                return u.inv(tid, "bad_input")
            for c in nm:
                if not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-"):
                    return u.inv(tid, "bad_input")
            seen_e.add(nm)
        off_map = set()
        if mp["pto"] != "none":
            toks = mp["pto"].split(",")
            if len(toks) < 1 or len(toks) > 20:
                return u.inv(tid, "bad_input")
            for tk in toks:
                t = tk.strip()
                ai = t.find("@")
                if ai <= 0 or t.find("@", ai + 1) != -1:
                    return u.inv(tid, "bad_input")
                who = t[:ai]
                dt = u.parse_date(t[ai + 1:])
                if who not in seen_e or dt is None:
                    return u.inv(tid, "bad_input")
                off_map.add((who, dt.toordinal()))
        ptr = 0
        last = None
        streak = 0
        best_streak = 0
        gaps = 0
        vevs = []
        ord0 = sdate.toordinal()
        m = len(roster)
        for step in range(ndays):
            day_ord = ord0 + step
            cands = []
            for k in range(m):
                idx = (ptr + k) % m
                if (roster[idx], day_ord) not in off_map:
                    cands.append(idx)
            if not cands:
                gaps += 1
                last = None
                streak = 0
                continue
            pick = cands[0]
            if len(cands) > 1 and roster[pick] == last and streak >= 2:
                for idx in cands[1:]:
                    if roster[idx] != last:
                        pick = idx
                        break
            name = roster[pick]
            streak = (streak + 1) if name == last else 1
            last = name
            if streak > best_streak:
                best_streak = streak
            ptr = (pick + 1) % m
            dd = sdate.fromordinal(day_ord)
            ymd = dd.isoformat().replace("-", "")
            vevs.append("BEGIN:VEVENT|DTSTART=" + ymd + "|SUMMARY=ONCALL-" + name + "|END:VEVENT")
        return {
            "task_id": tid,
            "status": "valid",
            "assigned_days": len(vevs),
            "unfilled_days": gaps,
            "max_consec": best_streak,
            "fair_roster": (gaps == 0) and (best_streak <= 2),
            "ics_vevents": vevs,
        }

    def fn_check_org(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p, s = d["parent_ent"], d["sub_ent"]
        m = u.int_in(d["sla_min"], 15, 2880)
        if not isinstance(p, bool) or not isinstance(s, bool) or m is None:
            return u.inv(tid, "bad_input")
        en = p or s
        sla = (60 if m > 60 else m) if en else m
        return {
            "task_id": tid,
            "status": "valid",
            "ent_entitled": en,
            "eff_sla_min": sla,
        }

    def fn_check_outt(tid, d, u):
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
        r = u.int_in(d["req_tot"], 1, 10**8)
        e = u.int_in(d["err_5xx"], 0, 10**8)
        m = u.int_in(d["min_err_bps"], 1, 10000)
        if any(x is None for x in (r, e, m)) or e > r:
            return u.inv(tid, "bad_input")
        bps = rhe(e * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "err_bps": bps,
            "impacted": bps >= m,
        }

    CHECK_FNS = {
        "cx-ofac-sanctions-hit-triage": fn_check_ofac,
        "cx-onboarding-step-email-fill": fn_check_onb,
        "cx-oncall-rotation-fair-check": fn_check_onc,
        "cx-org-hierarchy-sla-rollup": fn_check_org,
        "cx-outage-impacted-tenant-list": fn_check_outt,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "spk_grp": "cx-outage-ticket-spike-group",
        "own_trf": "cx-owner-transfer-auth-check",
        "clk_res": "cx-pause-clock-resolution-calc",
        "pci_pan": "cx-pci-pan-ticket-redactor",
        "phish_h": "cx-phish-brand-header-triage",
    }

    def fn_check_spk(tid, d, u):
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
        c = u.int_in(d["cur_15m"], 0, 100000)
        b = u.int_in(d["base_15m"], 1, 100000)
        m = u.int_in(d["mult_x10"], 15, 200)
        if any(x is None for x in (c, b, m)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ratio_x10": rhe(c * 10, b),
            "is_spike": (c * 10) >= (b * m),
        }

    def fn_check_own(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a, b, c = d["dom_ok"], d["bill_ok"], d["cur_signed"]
        if not (isinstance(a, bool) and isinstance(b, bool) and isinstance(c, bool)):
            return u.inv(tid, "bad_input")
        cnt = (1 if a else 0) + (1 if b else 0) + (1 if c else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "proofs_met": cnt,
            "transfer_ok": cnt == 3,
        }

    def fn_check_clk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["audit_log"]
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
        if len(mp) != 2 or "sla" not in mp or "events" not in mp:
            return u.inv(tid, "bad_input")
        sla_lim = u.csv_int(mp["sla"], 1, 100000)
        if sla_lim is None:
            return u.inv(tid, "bad_input")
        rows = mp["events"].split(",")
        n = len(rows)
        if n < 2 or n > 30:
            return u.inv(tid, "bad_input")
        times = []
        states = []
        for i, r in enumerate(rows):
            tok = r.strip()
            ai = tok.find("@")
            if ai <= 0 or tok.find("@", ai + 1) != -1:
                return u.inv(tid, "bad_input")
            tm = u.csv_int(tok[:ai], 0, 1000000)
            st = tok[ai + 1:]
            if tm is None or st not in {"open", "pending_customer", "resolved"}:
                return u.inv(tid, "bad_input")
            if times and tm <= times[-1]:
                return u.inv(tid, "bad_input")
            if i == 0 and st != "open":
                return u.inv(tid, "bad_input")
            if i == n - 1:
                if st != "resolved":
                    return u.inv(tid, "bad_input")
            elif st == "resolved":
                return u.inv(tid, "bad_input")
            times.append(tm)
            states.append(st)
        act_m = 0
        hld_m = 0
        for i in range(n - 1):
            span = times[i + 1] - times[i]
            if states[i] == "pending_customer":
                hld_m += span
            else:
                act_m += span
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": act_m + hld_m,
            "active_min": act_m,
            "cust_hold_min": hld_m,
            "sla_met": act_m <= sla_lim,
        }

    def fn_check_pan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["pan"]
        if type(s) is not str or len(s) < 13 or len(s) > 19 or any(ch < "0" or ch > "9" for ch in s):
            return u.inv(tid, "bad_input")
        acc = 0
        dbl = False
        for ch in s[::-1]:
            v = int(ch)
            if dbl:
                v = v + v
                if v >= 10:
                    v -= 9
            acc += v
            dbl = not dbl
        ok = (acc % 10) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "luhn_ok": ok,
            "redact": ok,
            "last4": s[len(s) - 4:],
        }

    def fn_check_phs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s, k, dm = d["spf_pass"], d["dkim_pass"], d["dmarc_pass"]
        if not (isinstance(s, bool) and isinstance(k, bool) and isinstance(dm, bool)):
            return u.inv(tid, "bad_input")
        cnt = int(s) + int(k) + int(dm)
        v = "authentic" if cnt == 3 else ("spoof" if cnt == 0 else "suspicious")
        return {
            "task_id": tid,
            "status": "valid",
            "verdict": v,
            "block_sender": cnt == 0,
        }

    CHECK_FNS = {
        "cx-outage-ticket-spike-group": fn_check_spk,
        "cx-owner-transfer-auth-check": fn_check_own,
        "cx-pause-clock-resolution-calc": fn_check_clk,
        "cx-pci-pan-ticket-redactor": fn_check_pan,
        "cx-phish-brand-header-triage": fn_check_phs,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Customer billing ticket + gateway charge log to accidental double-charge verify": "cx-dup-charge-refund-detect",
  "Helpdesk inbound/outbound brand email domain config to SPF/DKIM/forwarding QA": "cx-email-reply-alias-spf-audit",
  "Customer account export request log to SHA-256 digest & 7-day signed URL QA": "cx-export-backup-expiry-check",
  "Resolved ticket log + customer follow-up contacts to strict 7-day FCR accuracy": "cx-fcr-7day-reopen-audit",
  "Field technician dispatch ticket JSON to serial, parts, site access & window QA": "cx-field-dispatch-packet-qa",
  "Diagnostic device support bundle logs to firmware SemVer & min-version check": "cx-firmware-log-version-extract",
  "US/EU/APAC shift-end open Sev1/Sev2 tickets to structured follow-the-sun handoff": "cx-follow-sun-shift-handoff",
  "Healthcare tenant ticket attachment check + CRM BAA flag to PHI quarantine gate": "cx-hipaa-baa-phi-gate-check",
  "Regional support hub SLA holiday JSON across US/UK/DE/JP/AU to missing-date QA": "cx-hub-holiday-calendar-audit",
  "Status-page banner, customer outage email & ticket macro to 3-way fact parity": "cx-incident-comms-fact-sync",
  "Sanctions screening hold queue (DOB/country/name) to false-positive clearance": "cx-ofac-sanctions-hit-triage",
  "Workspace setup telemetry JSON to personalized Day-3 onboarding nudge email": "cx-onboarding-step-email-fill",
  "Tier-3 engineering escalation roster + PTO dates to conflict-free rotation .ics": "cx-oncall-rotation-fair-check",
  "Parent-subsidiary org tree JSON to inherited Enterprise support SLA entitlement": "cx-org-hierarchy-sla-rollup",
  "API gateway 5xx error logs during outage window to impacted tenant SLA ledger": "cx-outage-impacted-tenant-list",
  "Live incoming ticket stream + rolling 15-min baseline to incident spike cluster": "cx-outage-ticket-spike-group",
  "Workspace admin ownership-transfer ticket + domain/billing proof to sign-off gate": "cx-owner-transfer-auth-check",
  "Ticket status-transition audit log to active-agent vs pending-customer hold time": "cx-pause-clock-resolution-calc",
  "Helpdesk ticket comments & log attachments to Luhn-verified credit-card scrubber": "cx-pci-pan-ticket-redactor",
  "User-reported phishing email headers (Authentication-Results) to spoof verdict": "cx-phish-brand-header-triage"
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
