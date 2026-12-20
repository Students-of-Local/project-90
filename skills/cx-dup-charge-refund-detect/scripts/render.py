#!/usr/bin/env python3
"""Deterministic renderer for cx-dup-charge-refund-detect."""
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

    def fn_render_dupc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        aa = u.int_in(d["amt_a"], 1, 10**9)
        ab = u.int_in(d["amt_b"], 1, 10**9)
        gs = u.int_in(d["gap_sec"], 0, 86400)
        sc = d["same_card"]
        if None in (aa, ab, gs) or type(sc) is not bool:
            return u.inv(tid, "bad_input")
        dup = (aa == ab) and (gs <= 300) and sc
        return {
            "task_id": tid,
            "status": "valid",
            "is_dup": dup,
            "refund_cents": ab if dup else 0,
        }

    def fn_render_spf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["spf_ok"], d["dkim_ok"], d["fwd_ok"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "auth_pass": a and b,
            "alias_ready": a and b and c,
        }

    def fn_render_expu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = d["sha_match"]
        ah = u.int_in(d["age_hrs"], 0, 2000)
        mh = u.int_in(d["max_hrs"], 1, 720)
        if type(sm) is not bool or None in (ah, mh):
            return u.inv(tid, "bad_input")
        exp = ah > mh
        return {
            "task_id": tid,
            "status": "valid",
            "expired": exp,
            "download_ok": sm and (not exp),
        }

    def fn_render_fcr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["solved_cnt"], 1, 100000)
        ro = u.int_in(d["reopen_7d"], 0, 100000)
        if None in (sc, ro) or ro > sc:
            return u.inv(tid, "bad_input")
        true_fcr = sc - ro
        bps = u.div_he(true_fcr * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "true_fcr": true_fcr,
            "fcr_bps": bps,
        }

    def fn_render_fdsp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c, e = d["has_ser"], d["has_parts"], d["has_access"], d["has_win"]
        if any(type(x) is not bool for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        cnt = int(a) + int(b) + int(c) + int(e)
        return {
            "task_id": tid,
            "status": "valid",
            "checks_met": cnt,
            "dispatch_go": cnt == 4,
        }

    RENDER_FNS = {
        "cx-dup-charge-refund-detect": fn_render_dupc,
        "cx-email-reply-alias-spf-audit": fn_render_spf,
        "cx-export-backup-expiry-check": fn_render_expu,
        "cx-fcr-7day-reopen-audit": fn_render_fcr,
        "cx-field-dispatch-packet-qa": fn_render_fdsp,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "fw_ver": "cx-firmware-log-version-extract",
        "fts_ho": "cx-follow-sun-shift-handoff",
        "phi_gt": "cx-hipaa-baa-phi-gate-check",
        "hol_qa": "cx-hub-holiday-calendar-audit",
        "inc_sy": "cx-incident-comms-fact-sync",
    }

    def fn_render_fwv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cmj = u.int_in(d["cur_maj"], 0, 99)
        cmn = u.int_in(d["cur_min"], 0, 999)
        mmj = u.int_in(d["min_maj"], 0, 99)
        mmn = u.int_in(d["min_min"], 0, 999)
        if None in (cmj, cmn, mmj, mmn):
            return u.inv(tid, "bad_input")
        ok = (cmj, cmn) >= (mmj, mmn)
        return {
            "task_id": tid,
            "status": "valid",
            "meets_min": ok,
            "upgrade_req": not ok,
        }

    def fn_render_fts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        s1 = u.int_in(d["sev1_cnt"], 0, 100)
        s2 = u.int_in(d["sev2_cnt"], 0, 500)
        ak = u.int_in(d["acked_cnt"], 0, 600)
        if None in (s1, s2, ak) or ak > s1 + s2:
            return u.inv(tid, "bad_input")
        tot = s1 + s2
        unack = tot - ak
        return {
            "task_id": tid,
            "status": "valid",
            "open_crit": tot,
            "unacked": unack,
            "handoff_clean": unack == 0,
        }

    def fn_render_phi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hp, bs, qr = d["has_phi"], d["baa_signed"], d["quarantined"]
        if any(type(x) is not bool for x in (hp, bs, qr)):
            return u.inv(tid, "bad_input")
        need_q = hp and (not bs)
        return {
            "task_id": tid,
            "status": "valid",
            "quarantine_req": need_q,
            "hipaa_ok": (not need_q) or qr,
        }

    def fn_render_hol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hb = u.int_in(d["hubs_cnt"], 1, 50)
        ch = u.int_in(d["cal_hubs"], 0, 50)
        md = u.int_in(d["missing_dates"], 0, 500)
        if None in (hb, ch, md) or ch > hb:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uncovered_hubs": hb - ch,
            "cal_complete": (ch == hb) and (md == 0),
        }

    def fn_render_inc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eb = u.int_in(d["eta_banner"], 1, 1440)
        ee = u.int_in(d["eta_email"], 1, 1440)
        em = u.int_in(d["eta_macro"], 1, 1440)
        if None in (eb, ee, em):
            return u.inv(tid, "bad_input")
        drift = max(eb, ee, em) - min(eb, ee, em)
        return {
            "task_id": tid,
            "status": "valid",
            "eta_drift_min": drift,
            "parity_ok": drift == 0,
        }

    RENDER_FNS = {
        "cx-firmware-log-version-extract": fn_render_fwv,
        "cx-follow-sun-shift-handoff": fn_render_fts,
        "cx-hipaa-baa-phi-gate-check": fn_render_phi,
        "cx-hub-holiday-calendar-audit": fn_render_hol,
        "cx-incident-comms-fact-sync": fn_render_inc,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "ofac_ht": "cx-ofac-sanctions-hit-triage",
        "onb_em": "cx-onboarding-step-email-fill",
        "oncall": "cx-oncall-rotation-fair-check",
        "org_sla": "cx-org-hierarchy-sla-rollup",
        "out_ten": "cx-outage-impacted-tenant-list",
    }

    def fn_render_ofac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nb = u.int_in(d["name_bps"], 0, 10000)
        dm = d["dob_match"]
        cm = d["ctry_match"]
        if nb is None or type(dm) is not bool or type(cm) is not bool:
            return u.inv(tid, "bad_input")
        escalate = (nb >= 9000) and (dm or cm)
        return {
            "task_id": tid,
            "status": "valid",
            "escalate_comp": escalate,
            "false_pos": not escalate,
        }

    def fn_render_onb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps_tot"], 1, 50)
        sd = u.int_in(d["steps_done"], 0, 50)
        dn = u.int_in(d["day_num"], 1, 60)
        if None in (st, sd, dn) or sd > st:
            return u.inv(tid, "bad_input")
        rem = st - sd
        return {
            "task_id": tid,
            "status": "valid",
            "rem_steps": rem,
            "send_nudge": (dn >= 3) and (rem > 0),
        }

    def fn_render_onc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["roster_spec"]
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
        if set(kv.keys()) != {"start", "days", "eng", "pto"}:
            return u.inv(tid, "bad_input")
        st_dt = u.parse_date(kv["start"])
        days = u.csv_int(kv["days"], 1, 14)
        if st_dt is None or days is None:
            return u.inv(tid, "bad_input")
        engs = [e.strip() for e in kv["eng"].split(",")]
        if not (1 <= len(engs) <= 10) or len(set(engs)) != len(engs):
            return u.inv(tid, "bad_input")
        for e in engs:
            if not (1 <= len(e) <= 20) or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-") for c in e):
                return u.inv(tid, "bad_input")
        eng_set = set(engs)
        pto_set = set()
        if kv["pto"] != "none":
            p_items = [p.strip() for p in kv["pto"].split(",")]
            if not (1 <= len(p_items) <= 20):
                return u.inv(tid, "bad_input")
            for pi in p_items:
                if pi.count("@") != 1:
                    return u.inv(tid, "bad_input")
                en, ds = pi.split("@", 1)
                pd = u.parse_date(ds)
                if en not in eng_set or pd is None:
                    return u.inv(tid, "bad_input")
                pto_set.add((en, pd.toordinal()))
        cur = 0
        prev = None
        consec = 0
        max_consec = 0
        unfilled = 0
        evs = []
        base_ord = st_dt.toordinal()
        n_eng = len(engs)
        for i in range(days):
            cur_ord = base_ord + i
            avail = [idx for idx in range(n_eng) if (engs[(cur + idx) % n_eng], cur_ord) not in pto_set]
            if not avail:
                unfilled += 1
                prev = None
                consec = 0
                continue
            chosen_idx = None
            for off in avail:
                idx = (cur + off) % n_eng
                cand = engs[idx]
                if cand == prev and consec >= 2 and len(avail) > 1:
                    continue
                chosen_idx = idx
                break
            if chosen_idx is None:
                chosen_idx = (cur + avail[0]) % n_eng
            who = engs[chosen_idx]
            consec = consec + 1 if who == prev else 1
            prev = who
            if consec > max_consec:
                max_consec = consec
            cur = (chosen_idx + 1) % n_eng
            dt_obj = st_dt.fromordinal(cur_ord)
            ymd = f"{dt_obj.year:04d}{dt_obj.month:02d}{dt_obj.day:02d}"
            evs.append(f"BEGIN:VEVENT|DTSTART={ymd}|SUMMARY=ONCALL-{who}|END:VEVENT")
        return {
            "task_id": tid,
            "status": "valid",
            "assigned_days": len(evs),
            "unfilled_days": unfilled,
            "max_consec": max_consec,
            "fair_roster": unfilled == 0 and max_consec <= 2,
            "ics_vevents": evs,
        }

    def fn_render_org(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pe = d["parent_ent"]
        se = d["sub_ent"]
        sm = u.int_in(d["sla_min"], 15, 2880)
        if type(pe) is not bool or type(se) is not bool or sm is None:
            return u.inv(tid, "bad_input")
        eff_ent = pe or se
        eff_sla = min(sm, 60) if eff_ent else sm
        return {
            "task_id": tid,
            "status": "valid",
            "ent_entitled": eff_ent,
            "eff_sla_min": eff_sla,
        }

    def fn_render_outt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["req_tot"], 1, 10**8)
        e5 = u.int_in(d["err_5xx"], 0, 10**8)
        mb = u.int_in(d["min_err_bps"], 1, 10000)
        if None in (rt, e5, mb) or e5 > rt:
            return u.inv(tid, "bad_input")
        err_bps = u.div_he(e5 * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "err_bps": err_bps,
            "impacted": err_bps >= mb,
        }

    RENDER_FNS = {
        "cx-ofac-sanctions-hit-triage": fn_render_ofac,
        "cx-onboarding-step-email-fill": fn_render_onb,
        "cx-oncall-rotation-fair-check": fn_render_onc,
        "cx-org-hierarchy-sla-rollup": fn_render_org,
        "cx-outage-impacted-tenant-list": fn_render_outt,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "spk_grp": "cx-outage-ticket-spike-group",
        "own_trf": "cx-owner-transfer-auth-check",
        "clk_res": "cx-pause-clock-resolution-calc",
        "pci_pan": "cx-pci-pan-ticket-redactor",
        "phish_h": "cx-phish-brand-header-triage",
    }

    def fn_render_spk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["cur_15m"], 0, 100000)
        bm = u.int_in(d["base_15m"], 1, 100000)
        mx = u.int_in(d["mult_x10"], 15, 200)
        if None in (cm, bm, mx):
            return u.inv(tid, "bad_input")
        ratio_x10 = u.div_he(cm * 10, bm)
        return {
            "task_id": tid,
            "status": "valid",
            "ratio_x10": ratio_x10,
            "is_spike": cm * 10 >= bm * mx,
        }

    def fn_render_own(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["dom_ok"], d["bill_ok"], d["cur_signed"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "proofs_met": int(a) + int(b) + int(c),
            "transfer_ok": a and b and c,
        }

    def fn_render_clk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["audit_log"]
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
        if set(kv.keys()) != {"sla", "events"}:
            return u.inv(tid, "bad_input")
        sla = u.csv_int(kv["sla"], 1, 100000)
        if sla is None:
            return u.inv(tid, "bad_input")
        ev_parts = [e.strip() for e in kv["events"].split(",")]
        if not (2 <= len(ev_parts) <= 30):
            return u.inv(tid, "bad_input")
        parsed = []
        for idx, ep in enumerate(ev_parts):
            if ep.count("@") != 1:
                return u.inv(tid, "bad_input")
            ts_s, st = ep.split("@", 1)
            ts = u.csv_int(ts_s, 0, 1000000)
            if ts is None or st not in ("open", "pending_customer", "resolved"):
                return u.inv(tid, "bad_input")
            if parsed and ts <= parsed[-1][0]:
                return u.inv(tid, "bad_input")
            if idx == 0 and st != "open":
                return u.inv(tid, "bad_input")
            if idx == len(ev_parts) - 1 and st != "resolved":
                return u.inv(tid, "bad_input")
            if idx < len(ev_parts) - 1 and st == "resolved":
                return u.inv(tid, "bad_input")
            parsed.append((ts, st))
        active = 0
        hold = 0
        for i in range(len(parsed) - 1):
            dt_m = parsed[i + 1][0] - parsed[i][0]
            if parsed[i][1] == "open":
                active += dt_m
            else:
                hold += dt_m
        return {
            "task_id": tid,
            "status": "valid",
            "total_min": parsed[-1][0] - parsed[0][0],
            "active_min": active,
            "cust_hold_min": hold,
            "sla_met": active <= sla,
        }

    def fn_render_pan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = d["pan"]
        if not isinstance(pn, str) or not (13 <= len(pn) <= 19) or any(not ("0" <= ch <= "9") for ch in pn):
            return u.inv(tid, "bad_input")
        digs = [ord(c) - 48 for c in reversed(pn)]
        tot = 0
        for i, dg in enumerate(digs):
            if i % 2 == 1:
                x = dg * 2
                tot += x - 9 if x > 9 else x
            else:
                tot += dg
        luhn = (tot % 10) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "luhn_ok": luhn,
            "redact": luhn,
            "last4": pn[-4:],
        }

    def fn_render_phs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["spf_pass"], d["dkim_pass"], d["dmarc_pass"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        if a and b and c:
            vd = "authentic"
        elif (not c) and (not a) and (not b):
            vd = "spoof"
        else:
            vd = "suspicious"
        return {
            "task_id": tid,
            "status": "valid",
            "verdict": vd,
            "block_sender": vd == "spoof",
        }

    RENDER_FNS = {
        "cx-outage-ticket-spike-group": fn_render_spk,
        "cx-owner-transfer-auth-check": fn_render_own,
        "cx-pause-clock-resolution-calc": fn_render_clk,
        "cx-pci-pan-ticket-redactor": fn_render_pan,
        "cx-phish-brand-header-triage": fn_render_phs,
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
