#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21449-prepare-reports-evaluations-recommendations-decis."""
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
  "onet-21449-prepare-reports-evaluations-recommendations-decis": "onet-21449-prepare-reports-evaluations-recommendations-decis",
  "onet-21450-report-law-regulation-violations-boards": "onet-21450-report-law-regulation-violations-boards",
  "onet-21452-issue-licenses-individuals-meeting-standards": "onet-21452-issue-licenses-individuals-meeting-standards",
  "onet-21453-collect-fees-licenses": "onet-21453-collect-fees-licenses",
  "onet-21457-prepare-correspondence-inform-concerned-parties": "onet-21457-prepare-correspondence-inform-concerned-parties",
  "onet-21746-conduct-network-security-audits-established": "onet-21746-conduct-network-security-audits-established",
  "onet-21752-develop-security-penetration-testing-wireless": "onet-21752-develop-security-penetration-testing-wireless",
  "onet-21762-prepare-submit-reports-describing-results": "onet-21762-prepare-submit-reports-describing-results",
  "onet-5316-monitor-current-reports-computer-viruses": "onet-5316-monitor-current-reports-computer-viruses",
  "onet-5319-monitor-use-data-files-regulate": "onet-5319-monitor-use-data-files-regulate",
  "onet-5320-perform-risk-assessments-execute-tests": "onet-5320-perform-risk-assessments-execute-tests",
  "onet-5322-document-computer-security-emergency-measures": "onet-5322-document-computer-security-emergency-measures",
  "onet-7211-develop-implement-policies-standards-architectural": "onet-7211-develop-implement-policies-standards-architectural",
  "onet-7279-develop-implement-records-management-program": "onet-7279-develop-implement-records-management-program",
  "onet-7283-prepare-manuals-train-use-new": "onet-7283-prepare-manuals-train-use-new",
  "onet-7375-design-analyze-decipher-encryption-designed": "onet-7375-design-analyze-decipher-encryption-designed",
  "onet-988-analyze-modify-compensation-benefits-policies": "onet-988-analyze-modify-compensation-benefits-policies",
  "pii-text-redactor": "pii-text-redactor",
  "pkg-advisory-triage": "pkg-advisory-triage",
  "sarif-findings-dedupe": "sarif-findings-dedupe"
}
REQ_FIELDS = {
  "onet-21449-prepare-reports-evaluations-recommendations-decis": [
    "sec_req",
    "sec_done",
    "rec_cnt",
    "appr_cnt"
  ],
  "onet-21450-report-law-regulation-violations-boards": [
    "viol_tot",
    "filed_c",
    "sev_hi",
    "days_old"
  ],
  "onet-21452-issue-licenses-individuals-meeting-standards": [
    "exam_scr",
    "min_scr",
    "ce_hrs",
    "bg_clear"
  ],
  "onet-21453-collect-fees-licenses": [
    "lic_cnt",
    "fee_cts",
    "late_cnt",
    "pen_cts",
    "paid_cts"
  ],
  "onet-21457-prepare-correspondence-inform-concerned-parties": [
    "dec_cnt",
    "sent_cnt",
    "app_inc",
    "days_lag"
  ],
  "onet-21746-conduct-network-security-audits-established": [
    "ctrl_tot",
    "ctrl_ok",
    "crit_f",
    "hi_f"
  ],
  "onet-21752-develop-security-penetration-testing-wireless": [
    "ap_tot",
    "ap_test",
    "rogue_ap",
    "wpa3_cnt"
  ],
  "onet-21762-prepare-submit-reports-describing-results": [
    "find_tot",
    "fixed_c",
    "retest_ok",
    "sla_miss"
  ],
  "onet-5316-monitor-current-reports-computer-viruses": [
    "ep_tot",
    "ep_curr",
    "sig_hrs",
    "crit_adv"
  ],
  "onet-5319-monitor-use-data-files-regulate": [
    "files_tot",
    "acl_ok",
    "pub_exp",
    "anm_hits"
  ],
  "onet-5320-perform-risk-assessments-execute-tests": [
    "sys_cnt",
    "tested_c",
    "hi_risk",
    "mit_cnt"
  ],
  "onet-5322-document-computer-security-emergency-measures": [
    "pol_tot",
    "pol_cur",
    "drills_yr",
    "gap_cnt"
  ],
  "onet-7211-develop-implement-policies-standards-architectural": [
    "std_tot",
    "std_adp",
    "exc_open",
    "rev_days"
  ],
  "onet-7279-develop-implement-records-management-program": [
    "box_tot",
    "idx_box",
    "ret_miss",
    "ret_sec"
  ],
  "onet-7283-prepare-manuals-train-use-new": [
    "staff_tot",
    "trained_c",
    "man_req",
    "man_pub"
  ],
  "onet-7375-design-analyze-decipher-encryption-designed": [
    "key_bits",
    "iv_bits",
    "mac_bits",
    "weak_cnt"
  ],
  "onet-988-analyze-modify-compensation-benefits-policies": [
    "roles_tot",
    "mkt_ok",
    "eq_gaps",
    "ben_bps"
  ],
  "pii-text-redactor": [
    "text",
    "redact_types"
  ],
  "pkg-advisory-triage": [
    "ecosystem",
    "advisories"
  ],
  "sarif-findings-dedupe": [
    "runs",
    "suppressions"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21449-prepare-reports-evaluations-recommendations-decis": [
    "appr_cnt",
    "rec_cnt",
    "sec_done",
    "sec_req"
  ],
  "onet-21450-report-law-regulation-violations-boards": [
    "days_old",
    "filed_c",
    "sev_hi",
    "viol_tot"
  ],
  "onet-21452-issue-licenses-individuals-meeting-standards": [
    "bg_clear",
    "ce_hrs",
    "exam_scr",
    "min_scr"
  ],
  "onet-21453-collect-fees-licenses": [
    "fee_cts",
    "late_cnt",
    "lic_cnt",
    "paid_cts",
    "pen_cts"
  ],
  "onet-21457-prepare-correspondence-inform-concerned-parties": [
    "app_inc",
    "days_lag",
    "dec_cnt",
    "sent_cnt"
  ],
  "onet-21746-conduct-network-security-audits-established": [
    "crit_f",
    "ctrl_ok",
    "ctrl_tot",
    "hi_f"
  ],
  "onet-21752-develop-security-penetration-testing-wireless": [
    "ap_test",
    "ap_tot",
    "rogue_ap",
    "wpa3_cnt"
  ],
  "onet-21762-prepare-submit-reports-describing-results": [
    "find_tot",
    "fixed_c",
    "retest_ok",
    "sla_miss"
  ],
  "onet-5316-monitor-current-reports-computer-viruses": [
    "crit_adv",
    "ep_curr",
    "ep_tot",
    "sig_hrs"
  ],
  "onet-5319-monitor-use-data-files-regulate": [
    "acl_ok",
    "anm_hits",
    "files_tot",
    "pub_exp"
  ],
  "onet-5320-perform-risk-assessments-execute-tests": [
    "hi_risk",
    "mit_cnt",
    "sys_cnt",
    "tested_c"
  ],
  "onet-5322-document-computer-security-emergency-measures": [
    "drills_yr",
    "gap_cnt",
    "pol_cur",
    "pol_tot"
  ],
  "onet-7211-develop-implement-policies-standards-architectural": [
    "exc_open",
    "rev_days",
    "std_adp",
    "std_tot"
  ],
  "onet-7279-develop-implement-records-management-program": [
    "box_tot",
    "idx_box",
    "ret_miss",
    "ret_sec"
  ],
  "onet-7283-prepare-manuals-train-use-new": [
    "man_pub",
    "man_req",
    "staff_tot",
    "trained_c"
  ],
  "onet-7375-design-analyze-decipher-encryption-designed": [
    "iv_bits",
    "key_bits",
    "mac_bits",
    "weak_cnt"
  ],
  "onet-988-analyze-modify-compensation-benefits-policies": [
    "ben_bps",
    "eq_gaps",
    "mkt_ok",
    "roles_tot"
  ],
  "pii-text-redactor": [
    "redact_types",
    "text"
  ],
  "pkg-advisory-triage": [
    "advisories",
    "ecosystem"
  ],
  "sarif-findings-dedupe": [
    "runs",
    "suppressions"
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

    def fn_check_eval_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["sec_req"], 1, 100)
        s = u.int_in(d["sec_done"], 0, 100)
        c = u.int_in(d["rec_cnt"], 0, 200)
        a = u.int_in(d["appr_cnt"], 0, 200)
        if any(x is None for x in (r, s, c, a)) or s > r or a > c:
            return u.inv(tid, "bad_input")
        d1 = r - s
        d2 = c - a
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gap": d1,
            "pend_rec": d2,
            "rpt_rdy": (d1 + d2) == 0,
        }

    def fn_check_brd_viol(tid, d, u):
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
        t = u.int_in(d["viol_tot"], 1, 1000)
        f = u.int_in(d["filed_c"], 0, 1000)
        h = u.int_in(d["sev_hi"], 0, 1000)
        o = u.int_in(d["days_old"], 0, 365)
        if any(x is None for x in (t, f, h, o)) or f > t or h > t:
            return u.inv(tid, "bad_input")
        rem = t - f
        rate = rhe(f * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled": rem,
            "file_bps": rate,
            "sla_ok": (rem == 0) and (o < 16),
        }

    def fn_check_lic_iss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exam_scr"], 0, 100)
        m = u.int_in(d["min_scr"], 50, 100)
        h = u.int_in(d["ce_hrs"], 0, 200)
        b = u.int_in(d["bg_clear"], 0, 100)
        if any(x is None for x in (e, m, h, b)):
            return u.inv(tid, "bad_input")
        gap = m - e if m > e else 0
        ok_h = h > 19
        return {
            "task_id": tid,
            "status": "valid",
            "scr_gap": gap,
            "ce_ok": ok_h,
            "issue_ok": (gap == 0) and ok_h and (b > 0),
        }

    def fn_check_lic_fee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["lic_cnt"], 1, 10000)
        f = u.int_in(d["fee_cts"], 100, 10**6)
        l = u.int_in(d["late_cnt"], 0, 10000)
        p = u.int_in(d["pen_cts"], 0, 10**5)
        q = u.int_in(d["paid_cts"], 0, 10**10)
        if any(x is None for x in (n, f, l, p, q)) or l > n:
            return u.inv(tid, "bad_input")
        tot = n * f + l * p
        rem = tot - q if tot > q else 0
        return {
            "task_id": tid,
            "status": "valid",
            "due_cts": tot,
            "bal_cts": rem,
            "paid_full": not (q < tot),
        }

    def fn_check_not_corr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["dec_cnt"], 1, 5000)
        s = u.int_in(d["sent_cnt"], 0, 5000)
        a = u.int_in(d["app_inc"], 0, 5000)
        l = u.int_in(d["days_lag"], 0, 180)
        if any(x is None for x in (n, s, a, l)) or s > n or a > s:
            return u.inv(tid, "bad_input")
        g1 = n - s
        g2 = s - a
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": g1,
            "no_app": g2,
            "corr_ok": (g1 + g2) == 0 and (l < 11),
        }

    CHECK_FNS = {
        "onet-21449-prepare-reports-evaluations-recommendations-decis": fn_check_eval_rpt,
        "onet-21450-report-law-regulation-violations-boards": fn_check_brd_viol,
        "onet-21452-issue-licenses-individuals-meeting-standards": fn_check_lic_iss,
        "onet-21453-collect-fees-licenses": fn_check_lic_fee,
        "onet-21457-prepare-correspondence-inform-concerned-parties": fn_check_not_corr,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_net_aud(tid, d, u):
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
        t = u.int_in(d["ctrl_tot"], 1, 500)
        o = u.int_in(d["ctrl_ok"], 0, 500)
        c = u.int_in(d["crit_f"], 0, 500)
        h = u.int_in(d["hi_f"], 0, 500)
        if any(x is None for x in (t, o, c, h)) or o > t:
            return u.inv(tid, "bad_input")
        gap = t - o
        rate = rhe(o * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_gap": gap,
            "pass_bps": rate,
            "aud_pass": (gap + c + h) == 0,
        }

    def fn_check_pen_proc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ap_tot"], 1, 2000)
        s = u.int_in(d["ap_test"], 0, 2000)
        r = u.int_in(d["rogue_ap"], 0, 500)
        w = u.int_in(d["wpa3_cnt"], 0, 2000)
        if any(x is None for x in (t, s, r, w)) or s > t or w > t:
            return u.inv(tid, "bad_input")
        d1 = t - s
        d2 = t - w
        return {
            "task_id": tid,
            "status": "valid",
            "untested": d1,
            "legacy_ap": d2,
            "wifi_ok": (d1 + d2 + r) == 0,
        }

    def fn_check_fix_rpt(tid, d, u):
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
        t = u.int_in(d["find_tot"], 1, 5000)
        f = u.int_in(d["fixed_c"], 0, 5000)
        r = u.int_in(d["retest_ok"], 0, 5000)
        s = u.int_in(d["sla_miss"], 0, 5000)
        if any(x is None for x in (t, f, r, s)) or f > t or r > f:
            return u.inv(tid, "bad_input")
        g1 = t - f
        g2 = f - r
        pct = rhe(r * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "open_f": g1,
            "unver_f": g2,
            "fix_bps": pct,
            "rpt_pass": (g1 + g2 + s) == 0,
        }

    def fn_check_av_upd(tid, d, u):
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
        t = u.int_in(d["ep_tot"], 1, 50000)
        c = u.int_in(d["ep_curr"], 0, 50000)
        h = u.int_in(d["sig_hrs"], 0, 720)
        a = u.int_in(d["crit_adv"], 0, 100)
        if any(x is None for x in (t, c, h, a)) or c > t:
            return u.inv(tid, "bad_input")
        old = t - c
        rate = rhe(c * 10000, t)
        need = not (old == 0 and h < 25 and a == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_ep": old,
            "curr_bps": rate,
            "upd_req": need,
        }

    def fn_check_file_acl(tid, d, u):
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
        t = u.int_in(d["files_tot"], 1, 50000)
        a = u.int_in(d["acl_ok"], 0, 50000)
        p = u.int_in(d["pub_exp"], 0, 50000)
        h = u.int_in(d["anm_hits"], 0, 50000)
        if any(x is None for x in (t, a, p, h)) or a > t or p > t:
            return u.inv(tid, "bad_input")
        gap = t - a
        pct = rhe(a * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_acl": gap,
            "acl_bps": pct,
            "guard_ok": (gap + p + h) == 0,
        }

    CHECK_FNS = {
        "onet-21746-conduct-network-security-audits-established": fn_check_net_aud,
        "onet-21752-develop-security-penetration-testing-wireless": fn_check_pen_proc,
        "onet-21762-prepare-submit-reports-describing-results": fn_check_fix_rpt,
        "onet-5316-monitor-current-reports-computer-viruses": fn_check_av_upd,
        "onet-5319-monitor-use-data-files-regulate": fn_check_file_acl,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_rsk_tst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sys_cnt"], 1, 2000)
        t = u.int_in(d["tested_c"], 0, 2000)
        h = u.int_in(d["hi_risk"], 0, 2000)
        m = u.int_in(d["mit_cnt"], 0, 2000)
        if any(x is None for x in (s, t, h, m)) or t > s or m > h:
            return u.inv(tid, "bad_input")
        g1 = s - t
        g2 = h - m
        return {
            "task_id": tid,
            "status": "valid",
            "untested": g1,
            "unmit": g2,
            "rsk_pass": (g1 + g2) == 0,
        }

    def fn_check_sec_emg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["pol_tot"], 1, 500)
        c = u.int_in(d["pol_cur"], 0, 500)
        r = u.int_in(d["drills_yr"], 0, 50)
        g = u.int_in(d["gap_cnt"], 0, 500)
        if any(x is None for x in (t, c, r, g)) or c > t:
            return u.inv(tid, "bad_input")
        old = t - c
        return {
            "task_id": tid,
            "status": "valid",
            "stale_pol": old,
            "emg_pass": (old + g) == 0 and (r > 1),
        }

    def fn_check_arc_pol(tid, d, u):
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
        t = u.int_in(d["std_tot"], 1, 500)
        a = u.int_in(d["std_adp"], 0, 500)
        e = u.int_in(d["exc_open"], 0, 500)
        r = u.int_in(d["rev_days"], 0, 3650)
        if any(x is None for x in (t, a, e, r)) or a > t:
            return u.inv(tid, "bad_input")
        gap = t - a
        rate = rhe(a * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unadp": gap,
            "adp_bps": rate,
            "arc_pass": (gap + e) == 0 and (r < 366),
        }

    def fn_check_rec_mgt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["box_tot"], 1, 50000)
        i = u.int_in(d["idx_box"], 0, 50000)
        m = u.int_in(d["ret_miss"], 0, 50000)
        s = u.int_in(d["ret_sec"], 1, 86400)
        if any(x is None for x in (t, i, m, s)) or i > t or m > t:
            return u.inv(tid, "bad_input")
        gap = t - i
        ok_s = s < 301
        return {
            "task_id": tid,
            "status": "valid",
            "unidx": gap,
            "sla_ok": ok_s,
            "rm_pass": (gap + m) == 0 and ok_s,
        }

    def fn_check_trn_man(tid, d, u):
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
        s = u.int_in(d["staff_tot"], 1, 10000)
        t = u.int_in(d["trained_c"], 0, 10000)
        r = u.int_in(d["man_req"], 1, 200)
        p = u.int_in(d["man_pub"], 0, 200)
        if any(x is None for x in (s, t, r, p)) or t > s or p > r:
            return u.inv(tid, "bad_input")
        gap = s - t
        pct = rhe(t * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "untrained": gap,
            "trn_bps": pct,
            "trn_pass": (gap + (r - p)) == 0,
        }

    CHECK_FNS = {
        "onet-5320-perform-risk-assessments-execute-tests": fn_check_rsk_tst,
        "onet-5322-document-computer-security-emergency-measures": fn_check_sec_emg,
        "onet-7211-develop-implement-policies-standards-architectural": fn_check_arc_pol,
        "onet-7279-develop-implement-records-management-program": fn_check_rec_mgt,
        "onet-7283-prepare-manuals-train-use-new": fn_check_trn_man,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_enc_sys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["key_bits"], 64, 4096)
        i = u.int_in(d["iv_bits"], 32, 256)
        m = u.int_in(d["mac_bits"], 64, 512)
        w = u.int_in(d["weak_cnt"], 0, 500)
        if any(x is None for x in (k, i, m, w)):
            return u.inv(tid, "bad_input")
        c1 = k > 255
        c2 = i > 95
        c3 = m > 127
        return {
            "task_id": tid,
            "status": "valid",
            "key_ok": c1,
            "iv_ok": c2,
            "mac_ok": c3,
            "enc_pass": c1 and c2 and c3 and (w == 0),
        }

    def fn_check_cmp_pol(tid, d, u):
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
        t = u.int_in(d["roles_tot"], 1, 2000)
        m = u.int_in(d["mkt_ok"], 0, 2000)
        e = u.int_in(d["eq_gaps"], 0, 2000)
        b = u.int_in(d["ben_bps"], 0, 10000)
        if any(x is None for x in (t, m, e, b)) or m > t:
            return u.inv(tid, "bad_input")
        gap = t - m
        rate = rhe(m * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "below_mkt": gap,
            "mkt_bps": rate,
            "cmp_pass": (gap + e) == 0 and (b > 1499),
        }

    def fn_check_pii_red(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        raw_txt = d["text"]
        if type(raw_txt) is not str or len(raw_txt) > 4000 or not raw_txt.strip():
            return u.inv(tid, "bad_text")
        for ch in raw_txt:
            oc = ord(ch)
            if oc == 127 or (oc < 32 and ch != "\n" and ch != "\t"):
                return u.inv(tid, "bad_text")
        pol = d["redact_types"]
        allowed_kinds = {"email", "phone", "ssn", "ipv4"}
        if type(pol) is not list or len(pol) == 0 or len(pol) > 4:
            return u.inv(tid, "bad_policy")
        if any(type(x) is not str or x not in allowed_kinds for x in pol) or len(set(pol)) != len(pol):
            return u.inv(tid, "bad_policy")
        active = frozenset(pol)

        def ascii_let(ch):
            return ("A" <= ch <= "Z") or ("a" <= ch <= "z")

        def ascii_dig(ch):
            return "0" <= ch <= "9"

        def ascii_alnum(ch):
            return ascii_let(ch) or ascii_dig(ch)

        def email_local_char(ch):
            return ascii_alnum(ch) or ch in "._%+-"

        def try_email(buf, start):
            ln = len(buf)
            if start > 0 and (ascii_alnum(buf[start - 1]) or buf[start - 1] == "@" or (buf[start - 1] in "._%+-" and start >= 2 and ascii_alnum(buf[start - 2]))):
                return None
            if not ascii_alnum(buf[start]):
                return None
            at_pos = start
            while at_pos < ln and email_local_char(buf[at_pos]) and (at_pos - start) <= 64:
                at_pos += 1
            if at_pos == start or at_pos >= ln or buf[at_pos] != "@":
                return None
            local = buf[start:at_pos]
            if not ascii_alnum(local[-1]) or ".." in local:
                return None
            end = at_pos + 1
            while end < ln and (ascii_alnum(buf[end]) or buf[end] in ".-"):
                end += 1
            while end > at_pos + 1 and buf[end - 1] == ".":
                end -= 1
            host = buf[at_pos + 1 : end]
            if not (1 <= len(host) <= 253) or "." not in host:
                return None
            segs = host.split(".")
            if len(segs) < 2:
                return None
            for sg in segs:
                if not (1 <= len(sg) <= 63) or not ascii_alnum(sg[0]) or not ascii_alnum(sg[-1]):
                    return None
                if any(not (ascii_alnum(c) or c == "-") for c in sg):
                    return None
            if not (2 <= len(segs[-1]) <= 16) or not all(ascii_let(c) for c in segs[-1]):
                return None
            if end < ln and (buf[end] == "@" or ascii_alnum(buf[end])):
                return None
            return end

        def try_ssn(buf, start):
            ln = len(buf)
            if start > 0 and (ascii_alnum(buf[start - 1]) or buf[start - 1] == "-"):
                return None
            end = start + 11
            if end > ln:
                return None
            frag = buf[start:end]
            if frag[3] != "-" or frag[6] != "-":
                return None
            if not all(ascii_dig(frag[idx]) for idx in (0, 1, 2, 4, 5, 7, 8, 9, 10)):
                return None
            if end < ln and (ascii_alnum(buf[end]) or buf[end] == "-"):
                return None
            return end

        def try_ipv4(buf, start):
            ln = len(buf)
            if start > 0 and (ascii_alnum(buf[start - 1]) or buf[start - 1] == "."):
                return None
            cur = start
            octets = []
            for part_i in range(4):
                p0 = cur
                while cur < ln and ascii_dig(buf[cur]) and (cur - p0) < 3:
                    cur += 1
                tok = buf[p0:cur]
                if not tok or (len(tok) > 1 and tok[0] == "0") or int(tok) > 255:
                    return None
                octets.append(tok)
                if part_i < 3:
                    if cur >= ln or buf[cur] != ".":
                        return None
                    cur += 1
            if cur < ln and (ascii_alnum(buf[cur]) or (buf[cur] == "." and cur + 1 < ln and ascii_dig(buf[cur + 1]))):
                return None
            return cur

        def try_phone(buf, start):
            ln = len(buf)
            # +1-DDD-DDD-DDDD
            if start + 15 <= ln and buf[start : start + 3] == "+1-" and buf[start + 6] == "-" and buf[start + 10] == "-":
                if start == 0 or not ascii_alnum(buf[start - 1]):
                    end = start + 15
                    if all(ascii_dig(buf[start + idx]) for idx in (3, 4, 5, 7, 8, 9, 11, 12, 13, 14)):
                        if end == ln or (not ascii_alnum(buf[end]) and buf[end] != "-"):
                            return end
            # (DDD) DDD-DDDD
            if start + 14 <= ln and buf[start] == "(" and buf[start + 4 : start + 6] == ") " and buf[start + 9] == "-":
                if start == 0 or not ascii_alnum(buf[start - 1]):
                    end = start + 14
                    if all(ascii_dig(buf[start + idx]) for idx in (1, 2, 3, 6, 7, 8, 10, 11, 12, 13)):
                        if end == ln or (not ascii_alnum(buf[end]) and buf[end] != "-"):
                            return end
            # DDD-DDD-DDDD
            if start + 12 <= ln and buf[start + 3] == "-" and buf[start + 7] == "-":
                if start == 0 or (not ascii_alnum(buf[start - 1]) and buf[start - 1] != "-"):
                    end = start + 12
                    if all(ascii_dig(buf[start + idx]) for idx in (0, 1, 2, 4, 5, 6, 8, 9, 10, 11)):
                        if end == ln or (not ascii_alnum(buf[end]) and buf[end] != "-"):
                            return end
            return None

        matchers = [
            ("email", try_email),
            ("ssn", try_ssn),
            ("ipv4", try_ipv4),
            ("phone", try_phone),
        ]

        def collect_hits(buf):
            found = []
            idx, total_len = 0, len(buf)
            while idx < total_len:
                matched = None
                for kname, fn in matchers:
                    if kname not in active:
                        continue
                    stop = fn(buf, idx)
                    if stop is not None and stop > idx:
                        matched = (idx, stop, kname)
                        break
                if matched is not None:
                    found.append(matched)
                    idx = matched[1]
                else:
                    idx += 1
            return found

        hits = collect_hits(raw_txt)
        tag_labels = {"email": "EMAIL", "phone": "PHONE", "ssn": "SSN", "ipv4": "IPV4"}
        seq_by_kind = {"email": 0, "phone": 0, "ssn": 0, "ipv4": 0}
        tok_cache = {}
        counts = {}
        order_keys = []
        out_chunks = []
        cursor = 0
        for lo, hi, kname in hits:
            out_chunks.append(raw_txt[cursor:lo])
            val = raw_txt[lo:hi]
            pair = (kname, val)
            if pair not in tok_cache:
                seq_by_kind[kname] += 1
                tok_cache[pair] = f"[{tag_labels[kname]}_{seq_by_kind[kname]}]"
                counts[pair] = 0
                order_keys.append(pair)
            counts[pair] += 1
            out_chunks.append(tok_cache[pair])
            cursor = hi
        out_chunks.append(raw_txt[cursor:])
        cleaned = "".join(out_chunks)
        audit = [
            {"token": tok_cache[pair], "kind": pair[0], "count": counts[pair], "length": len(pair[1])}
            for pair in order_keys
        ]
        leftover = len(collect_hits(cleaned))
        return {
            "task_id": tid,
            "status": "valid",
            "redacted_text": cleaned,
            "audit_map": audit,
            "redacted_count": len(hits),
            "unique_tokens": len(audit),
            "remaining_hits": leftover,
            "clean": leftover == 0,
        }

    def fn_check_pkg_adv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        eco = d["ecosystem"]
        cmd_tpl = {
            "npm": "npm install {pkg}@{ver}",
            "cargo": "cargo update -p {pkg} --precise {ver}",
            "pip": "pip install {pkg}=={ver}",
        }
        if type(eco) is not str or eco not in cmd_tpl:
            return u.inv(tid, "bad_ecosystem")
        raw_advs = d["advisories"]
        if type(raw_advs) is not list or len(raw_advs) == 0 or len(raw_advs) > 50:
            return u.inv(tid, "bad_advisories")

        def ver_tuple(raw):
            if type(raw) is not str or len(raw) == 0 or len(raw) > 32:
                return None
            segs = raw.split(".")
            if len(segs) != 3:
                return None
            out = []
            for sg in segs:
                if not u.digits(sg) or len(sg) > 6 or (len(sg) > 1 and sg[0] == "0"):
                    return None
                out.append(int(sg))
            return (out[0], out[1], out[2])

        def pkg_allowed(ecosystem, nm):
            if not nm or len(nm) > 60 or ".." in nm or nm[0] == "-":
                return False
            if ecosystem == "npm":
                if nm[0] == "@":
                    pieces = nm[1:].split("/")
                    if len(pieces) != 2 or not pieces[0] or not pieces[1]:
                        return False
                    for sg in pieces:
                        if not (("a" <= sg[0] <= "z") or ("0" <= sg[0] <= "9")):
                            return False
                        for ch in sg:
                            if not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "._-"):
                                return False
                    return True
                if "/" in nm or not (("a" <= nm[0] <= "z") or ("0" <= nm[0] <= "9")):
                    return False
                for ch in nm:
                    if not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "._-"):
                        return False
                return True
            if ecosystem == "cargo":
                if not (("A" <= nm[0] <= "Z") or ("a" <= nm[0] <= "z")):
                    return False
                for ch in nm:
                    if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "_-"):
                        return False
                return True
            # pip
            def _an(c):
                return ("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9")
            if not _an(nm[0]) or not _an(nm[-1]):
                return False
            for ch in nm:
                if not (_an(ch) or ch in "._-"):
                    return False
            return True

        sevs = ("low", "moderate", "high", "critical")
        sev_idx_map = {name: i + 1 for i, name in enumerate(sevs)}
        expected_fields = frozenset(("id", "pkg", "severity", "installed", "patched"))
        normalized = []
        pair_guard = set()
        pkg_installed = {}
        for rec in raw_advs:
            if type(rec) is not dict or frozenset(rec.keys()) != expected_fields:
                return u.inv(tid, "bad_advisory")
            aid = u.str_id(rec["id"], 40)
            pkg = u.str_id(rec["pkg"], 60)
            sev = rec["severity"]
            if aid is None or pkg is None or not pkg_allowed(eco, pkg) or type(sev) is not str or sev not in sev_idx_map:
                return u.inv(tid, "bad_advisory")
            if (aid, pkg) in pair_guard:
                return u.inv(tid, "dup_advisory")
            pair_guard.add((aid, pkg))
            iv = ver_tuple(rec["installed"])
            pat_raw = rec["patched"]
            if iv is None or type(pat_raw) is not str:
                return u.inv(tid, "bad_version")
            if pat_raw == "":
                pv = None
            else:
                pv = ver_tuple(pat_raw)
                if pv is None or pv <= iv:
                    return u.inv(tid, "bad_version")
            if pkg in pkg_installed and pkg_installed[pkg] != rec["installed"]:
                return u.inv(tid, "version_conflict")
            pkg_installed[pkg] = rec["installed"]
            normalized.append((aid, pkg, sev_idx_map[sev], rec["installed"], iv, pv))

        buckets = {}
        for row in normalized:
            buckets.setdefault(row[1], []).append(row)

        act_order = {"safe_upgrade": 0, "major_upgrade": 1, "pin_or_mitigate": 2}
        plan_rows = []
        for pkg, rows in buckets.items():
            inst_str = rows[0][3]
            inst_t = rows[0][4]
            top_sev_idx = max(r[2] for r in rows)
            top_sev = sevs[top_sev_idx - 1]
            ids_sorted = sorted(r[0] for r in rows)
            if any(r[5] is None for r in rows):
                tgt, act, cmd = "", "pin_or_mitigate", ""
            else:
                best_t = max(r[5] for r in rows)
                tgt = f"{best_t[0]}.{best_t[1]}.{best_t[2]}"
                act = "major_upgrade" if best_t[0] > inst_t[0] else "safe_upgrade"
                cmd = cmd_tpl[eco].format(pkg=pkg, ver=tgt)
            plan_rows.append({
                "pkg": pkg,
                "installed": inst_str,
                "target_version": tgt,
                "action": act,
                "max_severity": top_sev,
                "advisory_ids": ids_sorted,
                "command": cmd,
            })
        plan_rows.sort(key=lambda r: (-sev_idx_map[r["max_severity"]], act_order[r["action"]], r["pkg"]))
        return {
            "task_id": tid,
            "status": "valid",
            "ecosystem": eco,
            "advisory_count": len(normalized),
            "package_count": len(plan_rows),
            "safe_upgrade_count": sum(1 for r in plan_rows if r["action"] == "safe_upgrade"),
            "major_upgrade_count": sum(1 for r in plan_rows if r["action"] == "major_upgrade"),
            "unfixed_count": sum(1 for r in plan_rows if r["action"] == "pin_or_mitigate"),
            "urgent": any(r[2] == 4 for r in normalized),
            "upgrade_plan": plan_rows,
        }

    def fn_check_srf_dup(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        runs_in = d["runs"]
        sups_in = d["suppressions"]
        if type(runs_in) is not list or len(runs_in) == 0 or len(runs_in) > 10:
            return u.inv(tid, "bad_runs")
        if type(sups_in) is not list or len(sups_in) > 50:
            return u.inv(tid, "bad_suppressions")
        suppressed_fps = set()
        for entry in sups_in:
            clean_sp = u.str_id(entry, 240)
            if clean_sp is None:
                return u.inv(tid, "bad_suppressions")
            suppressed_fps.add(clean_sp)

        lvls = ("note", "warning", "error")
        lvl_idx = {name: i + 1 for i, name in enumerate(lvls)}
        tools_seen = set()
        flat_findings = []
        for run_obj in runs_in:
            if type(run_obj) is not dict or frozenset(run_obj.keys()) != frozenset(("tool", "results")):
                return u.inv(tid, "bad_run")
            tname = u.str_id(run_obj["tool"], 40)
            if tname is None:
                return u.inv(tid, "bad_run")
            if tname in tools_seen:
                return u.inv(tid, "dup_tool")
            tools_seen.add(tname)
            res_list = run_obj["results"]
            if type(res_list) is not list or len(res_list) > 50 or len(flat_findings) + len(res_list) > 200:
                return u.inv(tid, "bad_results")
            for r_obj in res_list:
                if type(r_obj) is not dict or frozenset(r_obj.keys()) != frozenset(("rule_id", "level", "uri", "line", "message")):
                    return u.inv(tid, "bad_result")
                rid = u.str_id(r_obj["rule_id"], 60)
                lv = r_obj["level"]
                raw_u = u.str_id(r_obj["uri"], 160)
                ln_no = u.int_in(r_obj["line"], 1, 1000000)
                msg = u.str_id(r_obj["message"], 200)
                if rid is None or type(lv) is not str or lv not in lvl_idx or raw_u is None or ln_no is None or msg is None or "|" in rid or "|" in raw_u:
                    return u.inv(tid, "bad_result")
                nu = raw_u.replace("\\", "/")
                while nu.startswith("./"):
                    nu = nu[2:]
                parts = nu.split("/")
                if not nu or nu[0] == "/" or any(p == "" or p == "." or p == ".." for p in parts):
                    return u.inv(tid, "bad_result")
                fp = f"{rid}|{nu}|{ln_no}"
                flat_findings.append((fp, tname, rid, lvl_idx[lv], nu, ln_no, msg))

        grouped = {}
        for item in flat_findings:
            grouped.setdefault(item[0], []).append(item)

        raw_cnt = len(flat_findings)
        uniq_cnt = len(grouped)
        dups_cnt = raw_cnt - uniq_cnt
        sup_hits = 0
        triage = []
        for fp, items in grouped.items():
            if fp in suppressed_fps:
                sup_hits += 1
                continue
            top_lvl = lvls[max(x[3] for x in items) - 1]
            triage.append({
                "fingerprint": fp,
                "rule_id": items[0][2],
                "level": top_lvl,
                "uri": items[0][4],
                "line": items[0][5],
                "tools": sorted({x[1] for x in items}),
                "occurrences": len(items),
                "message": min(x[6] for x in items),
            })
        triage.sort(key=lambda r: (-lvl_idx[r["level"]], -len(r["tools"]), r["uri"], r["line"], r["rule_id"]))
        return {
            "task_id": tid,
            "status": "valid",
            "raw_findings": raw_cnt,
            "unique_findings": uniq_cnt,
            "duplicates_removed": dups_cnt,
            "suppressed_count": sup_hits,
            "active_count": len(triage),
            "error_active_count": sum(1 for r in triage if r["level"] == "error"),
            "dedup_bps": 0 if raw_cnt == 0 else rhe(dups_cnt * 10000, raw_cnt),
            "triage_queue": triage,
        }

    CHECK_FNS = {
        "onet-7375-design-analyze-decipher-encryption-designed": fn_check_enc_sys,
        "onet-988-analyze-modify-compensation-benefits-policies": fn_check_cmp_pol,
        "pii-text-redactor": fn_check_pii_red,
        "pkg-advisory-triage": fn_check_pkg_adv,
        "sarif-findings-dedupe": fn_check_srf_dup,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare reports of activities, evaluations, recommendations, or decisions": "onet-21449-prepare-reports-evaluations-recommendations-decis",
  "Report law or regulation violations to appropriate boards or agencies": "onet-21450-report-law-regulation-violations-boards",
  "Issue licenses to individuals meeting standards": "onet-21452-issue-licenses-individuals-meeting-standards",
  "Collect fees for licenses": "onet-21453-collect-fees-licenses",
  "Prepare correspondence to inform concerned parties of licensing decisions or appeals processes": "onet-21457-prepare-correspondence-inform-concerned-parties",
  "Conduct network and security system audits, using established criteria": "onet-21746-conduct-network-security-audits-established",
  "Develop security penetration testing processes": "onet-21752-develop-security-penetration-testing-wireless",
  "Prepare and submit reports describing the results of security fixes": "onet-21762-prepare-submit-reports-describing-results",
  "Monitor current reports of computer viruses to determine when to update virus protection systems": "onet-5316-monitor-current-reports-computer-viruses",
  "Monitor use of data files and regulate access to safeguard information in computer files": "onet-5319-monitor-use-data-files-regulate",
  "Perform risk assessments and execute tests of data processing system": "onet-5320-perform-risk-assessments-execute-tests",
  "Document computer security and emergency measures policies, procedures, and tests": "onet-5322-document-computer-security-emergency-measures",
  "Develop or implement policies, standards, or procedures for the architectural, scientific": "onet-7211-develop-implement-policies-standards-architectural",
  "Develop and implement records management program for filing, protection, and retrieval of records": "onet-7279-develop-implement-records-management-program",
  "Prepare manuals and train workers in use of new forms, reports, procedures or equipment": "onet-7283-prepare-manuals-train-use-new",
  "Design, analyze, and decipher encryption systems designed to transmit military, political, financial": "onet-7375-design-analyze-decipher-encryption-designed",
  "Analyze and modify compensation and benefits policies to establish competitive programs and ensure compliance": "onet-988-analyze-modify-compensation-benefits-policies",
  "Raw text/logs to deterministically PII-redacted output + audit map": "pii-text-redactor",
  "npm/cargo/pip audit JSON to actionable upgrade plan": "pkg-advisory-triage",
  "Multi-scanner SARIF reports to deduplicated triage queue": "sarif-findings-dedupe"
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
