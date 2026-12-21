#!/usr/bin/env python3
"""Deterministic renderer for onet-21449-prepare-reports-evaluations-recommendations-decis."""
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

    def fn_render_eval_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sr = u.int_in(d["sec_req"], 1, 100)
        sd = u.int_in(d["sec_done"], 0, 100)
        rc = u.int_in(d["rec_cnt"], 0, 200)
        ac = u.int_in(d["appr_cnt"], 0, 200)
        if None in (sr, sd, rc, ac) or sd > sr or ac > rc:
            return u.inv(tid, "bad_input")
        sg = sr - sd
        pr = rc - ac
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gap": sg,
            "pend_rec": pr,
            "rpt_rdy": sg == 0 and pr == 0,
        }

    def fn_render_brd_viol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["viol_tot"], 1, 1000)
        fc = u.int_in(d["filed_c"], 0, 1000)
        sh = u.int_in(d["sev_hi"], 0, 1000)
        do = u.int_in(d["days_old"], 0, 365)
        if None in (vt, fc, sh, do) or fc > vt or sh > vt:
            return u.inv(tid, "bad_input")
        uf = vt - fc
        bps = u.div_he(fc * 10000, vt)
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled": uf,
            "file_bps": bps,
            "sla_ok": uf == 0 and do <= 15,
        }

    def fn_render_lic_iss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        es = u.int_in(d["exam_scr"], 0, 100)
        ms = u.int_in(d["min_scr"], 50, 100)
        ch = u.int_in(d["ce_hrs"], 0, 200)
        bg = u.int_in(d["bg_clear"], 0, 100)
        if None in (es, ms, ch, bg):
            return u.inv(tid, "bad_input")
        sg = max(0, ms - es)
        cok = ch >= 20
        return {
            "task_id": tid,
            "status": "valid",
            "scr_gap": sg,
            "ce_ok": cok,
            "issue_ok": sg == 0 and cok and bg >= 1,
        }

    def fn_render_lic_fee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["lic_cnt"], 1, 10000)
        fc = u.int_in(d["fee_cts"], 100, 10**6)
        lt = u.int_in(d["late_cnt"], 0, 10000)
        pc = u.int_in(d["pen_cts"], 0, 10**5)
        pd = u.int_in(d["paid_cts"], 0, 10**10)
        if None in (lc, fc, lt, pc, pd) or lt > lc:
            return u.inv(tid, "bad_input")
        due = lc * fc + lt * pc
        bal = max(0, due - pd)
        return {
            "task_id": tid,
            "status": "valid",
            "due_cts": due,
            "bal_cts": bal,
            "paid_full": pd >= due,
        }

    def fn_render_not_corr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dec_cnt"], 1, 5000)
        sc = u.int_in(d["sent_cnt"], 0, 5000)
        ai = u.int_in(d["app_inc"], 0, 5000)
        dl = u.int_in(d["days_lag"], 0, 180)
        if None in (dc, sc, ai, dl) or sc > dc or ai > sc:
            return u.inv(tid, "bad_input")
        us = dc - sc
        na = sc - ai
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": us,
            "no_app": na,
            "corr_ok": us == 0 and na == 0 and dl <= 10,
        }

    RENDER_FNS = {
        "onet-21449-prepare-reports-evaluations-recommendations-decis": fn_render_eval_rpt,
        "onet-21450-report-law-regulation-violations-boards": fn_render_brd_viol,
        "onet-21452-issue-licenses-individuals-meeting-standards": fn_render_lic_iss,
        "onet-21453-collect-fees-licenses": fn_render_lic_fee,
        "onet-21457-prepare-correspondence-inform-concerned-parties": fn_render_not_corr,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_net_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["ctrl_tot"], 1, 500)
        co = u.int_in(d["ctrl_ok"], 0, 500)
        cf = u.int_in(d["crit_f"], 0, 500)
        hf = u.int_in(d["hi_f"], 0, 500)
        if None in (ct, co, cf, hf) or co > ct:
            return u.inv(tid, "bad_input")
        cg = ct - co
        bps = u.div_he(co * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_gap": cg,
            "pass_bps": bps,
            "aud_pass": cg == 0 and cf == 0 and hf == 0,
        }

    def fn_render_pen_proc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["ap_tot"], 1, 2000)
        ap = u.int_in(d["ap_test"], 0, 2000)
        ra = u.int_in(d["rogue_ap"], 0, 500)
        w3 = u.int_in(d["wpa3_cnt"], 0, 2000)
        if None in (at, ap, ra, w3) or ap > at or w3 > at:
            return u.inv(tid, "bad_input")
        un = at - ap
        lg = at - w3
        return {
            "task_id": tid,
            "status": "valid",
            "untested": un,
            "legacy_ap": lg,
            "wifi_ok": un == 0 and ra == 0 and lg == 0,
        }

    def fn_render_fix_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["find_tot"], 1, 5000)
        fc = u.int_in(d["fixed_c"], 0, 5000)
        ro = u.int_in(d["retest_ok"], 0, 5000)
        sm = u.int_in(d["sla_miss"], 0, 5000)
        if None in (ft, fc, ro, sm) or fc > ft or ro > fc:
            return u.inv(tid, "bad_input")
        of = ft - fc
        uf = fc - ro
        bps = u.div_he(ro * 10000, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "open_f": of,
            "unver_f": uf,
            "fix_bps": bps,
            "rpt_pass": of == 0 and uf == 0 and sm == 0,
        }

    def fn_render_av_upd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["ep_tot"], 1, 50000)
        ec = u.int_in(d["ep_curr"], 0, 50000)
        sh = u.int_in(d["sig_hrs"], 0, 720)
        ca = u.int_in(d["crit_adv"], 0, 100)
        if None in (et, ec, sh, ca) or ec > et:
            return u.inv(tid, "bad_input")
        st = et - ec
        bps = u.div_he(ec * 10000, et)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_ep": st,
            "curr_bps": bps,
            "upd_req": st > 0 or sh > 24 or ca > 0,
        }

    def fn_render_file_acl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["files_tot"], 1, 50000)
        ao = u.int_in(d["acl_ok"], 0, 50000)
        pe = u.int_in(d["pub_exp"], 0, 50000)
        ah = u.int_in(d["anm_hits"], 0, 50000)
        if None in (ft, ao, pe, ah) or ao > ft or pe > ft:
            return u.inv(tid, "bad_input")
        ba = ft - ao
        bps = u.div_he(ao * 10000, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_acl": ba,
            "acl_bps": bps,
            "guard_ok": ba == 0 and pe == 0 and ah == 0,
        }

    RENDER_FNS = {
        "onet-21746-conduct-network-security-audits-established": fn_render_net_aud,
        "onet-21752-develop-security-penetration-testing-wireless": fn_render_pen_proc,
        "onet-21762-prepare-submit-reports-describing-results": fn_render_fix_rpt,
        "onet-5316-monitor-current-reports-computer-viruses": fn_render_av_upd,
        "onet-5319-monitor-use-data-files-regulate": fn_render_file_acl,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_rsk_tst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sys_cnt"], 1, 2000)
        tc = u.int_in(d["tested_c"], 0, 2000)
        hr = u.int_in(d["hi_risk"], 0, 2000)
        mc = u.int_in(d["mit_cnt"], 0, 2000)
        if None in (sc, tc, hr, mc) or tc > sc or mc > hr:
            return u.inv(tid, "bad_input")
        un = sc - tc
        um = hr - mc
        return {
            "task_id": tid,
            "status": "valid",
            "untested": un,
            "unmit": um,
            "rsk_pass": un == 0 and um == 0,
        }

    def fn_render_sec_emg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pol_tot"], 1, 500)
        pc = u.int_in(d["pol_cur"], 0, 500)
        dy = u.int_in(d["drills_yr"], 0, 50)
        gc = u.int_in(d["gap_cnt"], 0, 500)
        if None in (pt, pc, dy, gc) or pc > pt:
            return u.inv(tid, "bad_input")
        sp = pt - pc
        return {
            "task_id": tid,
            "status": "valid",
            "stale_pol": sp,
            "emg_pass": sp == 0 and dy >= 2 and gc == 0,
        }

    def fn_render_arc_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["std_tot"], 1, 500)
        sa = u.int_in(d["std_adp"], 0, 500)
        eo = u.int_in(d["exc_open"], 0, 500)
        rd = u.int_in(d["rev_days"], 0, 3650)
        if None in (st, sa, eo, rd) or sa > st:
            return u.inv(tid, "bad_input")
        ua = st - sa
        bps = u.div_he(sa * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "unadp": ua,
            "adp_bps": bps,
            "arc_pass": ua == 0 and eo == 0 and rd <= 365,
        }

    def fn_render_rec_mgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["box_tot"], 1, 50000)
        ib = u.int_in(d["idx_box"], 0, 50000)
        rm = u.int_in(d["ret_miss"], 0, 50000)
        rs = u.int_in(d["ret_sec"], 1, 86400)
        if None in (bt, ib, rm, rs) or ib > bt or rm > bt:
            return u.inv(tid, "bad_input")
        ui = bt - ib
        sok = rs <= 300
        return {
            "task_id": tid,
            "status": "valid",
            "unidx": ui,
            "sla_ok": sok,
            "rm_pass": ui == 0 and rm == 0 and sok,
        }

    def fn_render_trn_man(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["staff_tot"], 1, 10000)
        tc = u.int_in(d["trained_c"], 0, 10000)
        mr = u.int_in(d["man_req"], 1, 200)
        mp = u.int_in(d["man_pub"], 0, 200)
        if None in (st, tc, mr, mp) or tc > st or mp > mr:
            return u.inv(tid, "bad_input")
        ut = st - tc
        bps = u.div_he(tc * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "untrained": ut,
            "trn_bps": bps,
            "trn_pass": ut == 0 and mp == mr,
        }

    RENDER_FNS = {
        "onet-5320-perform-risk-assessments-execute-tests": fn_render_rsk_tst,
        "onet-5322-document-computer-security-emergency-measures": fn_render_sec_emg,
        "onet-7211-develop-implement-policies-standards-architectural": fn_render_arc_pol,
        "onet-7279-develop-implement-records-management-program": fn_render_rec_mgt,
        "onet-7283-prepare-manuals-train-use-new": fn_render_trn_man,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_enc_sys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kb = u.int_in(d["key_bits"], 64, 4096)
        ib = u.int_in(d["iv_bits"], 32, 256)
        mb = u.int_in(d["mac_bits"], 64, 512)
        wc = u.int_in(d["weak_cnt"], 0, 500)
        if None in (kb, ib, mb, wc):
            return u.inv(tid, "bad_input")
        kok = kb >= 256
        iok = ib >= 96
        mok = mb >= 128
        return {
            "task_id": tid,
            "status": "valid",
            "key_ok": kok,
            "iv_ok": iok,
            "mac_ok": mok,
            "enc_pass": kok and iok and mok and wc == 0,
        }

    def fn_render_cmp_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["roles_tot"], 1, 2000)
        mo = u.int_in(d["mkt_ok"], 0, 2000)
        eg = u.int_in(d["eq_gaps"], 0, 2000)
        bb = u.int_in(d["ben_bps"], 0, 10000)
        if None in (rt, mo, eg, bb) or mo > rt:
            return u.inv(tid, "bad_input")
        bm = rt - mo
        bps = u.div_he(mo * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "below_mkt": bm,
            "mkt_bps": bps,
            "cmp_pass": bm == 0 and eg == 0 and bb >= 1500,
        }

    def fn_render_pii_red(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        text = d["text"]
        if type(text) is not str or not text.strip() or len(text) > 4000:
            return u.inv(tid, "bad_text")
        if any((ord(c) < 32 and c not in ("\n", "\t")) or ord(c) == 127 for c in text):
            return u.inv(tid, "bad_text")
        rtypes = d["redact_types"]
        valid_kinds = ("email", "phone", "ssn", "ipv4")
        if type(rtypes) is not list or not (1 <= len(rtypes) <= 4):
            return u.inv(tid, "bad_policy")
        enabled = set()
        for rt in rtypes:
            if type(rt) is not str or rt not in valid_kinds or rt in enabled:
                return u.inv(tid, "bad_policy")
            enabled.add(rt)

        def is_d(ch):
            return "0" <= ch <= "9"

        def is_a(ch):
            return ("a" <= ch <= "z") or ("A" <= ch <= "Z")

        def is_an(ch):
            return is_a(ch) or is_d(ch)

        def is_eloc(ch):
            return is_an(ch) or ch in "._%+-"

        def match_email(s, i):
            n = len(s)
            if i > 0 and (is_an(s[i - 1]) or s[i - 1] == "@" or (s[i - 1] in "._%+-" and i >= 2 and is_an(s[i - 2]))):
                return -1
            if not is_an(s[i]):
                return -1
            j = i
            while j < n and is_eloc(s[j]) and j - i <= 64:
                j += 1
            if j <= i or j >= n or s[j] != "@" or not is_an(s[j - 1]):
                return -1
            if ".." in s[i:j]:
                return -1
            dstart = j + 1
            k = dstart
            while k < n and (is_an(s[k]) or s[k] in ".-"):
                k += 1
            while k > dstart and s[k - 1] == ".":
                k -= 1
            dom = s[dstart:k]
            if not dom or len(dom) > 253 or "." not in dom:
                return -1
            labels = dom.split(".")
            if len(labels) < 2:
                return -1
            for lbl in labels:
                if not (1 <= len(lbl) <= 63) or not is_an(lbl[0]) or not is_an(lbl[-1]):
                    return -1
                if any(not (is_an(c) or c == "-") for c in lbl):
                    return -1
            tld = labels[-1]
            if not (2 <= len(tld) <= 16) or not all(is_a(c) for c in tld):
                return -1
            if k < n and (s[k] == "@" or is_an(s[k])):
                return -1
            return k

        def match_ssn(s, i):
            n = len(s)
            if i > 0 and (is_an(s[i - 1]) or s[i - 1] == "-"):
                return -1
            if i + 11 > n or s[i + 3] != "-" or s[i + 6] != "-":
                return -1
            if not (u.digits(s[i : i + 3]) and u.digits(s[i + 4 : i + 6]) and u.digits(s[i + 7 : i + 11])):
                return -1
            if i + 11 < n and (is_an(s[i + 11]) or s[i + 11] == "-"):
                return -1
            return i + 11

        def match_ipv4(s, i):
            n = len(s)
            if i > 0 and (is_an(s[i - 1]) or s[i - 1] == "."):
                return -1
            pos = i
            for idx in range(4):
                seg_start = pos
                while pos < n and is_d(s[pos]) and pos - seg_start < 3:
                    pos += 1
                seg = s[seg_start:pos]
                if not seg or (len(seg) > 1 and seg[0] == "0") or int(seg) > 255:
                    return -1
                if idx < 3:
                    if pos >= n or s[pos] != ".":
                        return -1
                    pos += 1
            if pos < n and (is_an(s[pos]) or (s[pos] == "." and pos + 1 < n and is_d(s[pos + 1]))):
                return -1
            return pos

        def match_phone(s, i):
            n = len(s)
            if s.startswith("+1-", i) and i + 15 <= n:
                if i > 0 and is_an(s[i - 1]):
                    return -1
                if s[i + 6] == "-" and s[i + 10] == "-" and u.digits(s[i + 3 : i + 6]) and u.digits(s[i + 7 : i + 10]) and u.digits(s[i + 11 : i + 15]):
                    if i + 15 == n or (not is_an(s[i + 15]) and s[i + 15] != "-"):
                        return i + 15
            if s[i] == "(" and i + 14 <= n:
                if i > 0 and is_an(s[i - 1]):
                    return -1
                if s[i + 4 : i + 6] == ") " and s[i + 9] == "-" and u.digits(s[i + 1 : i + 4]) and u.digits(s[i + 6 : i + 9]) and u.digits(s[i + 10 : i + 14]):
                    if i + 14 == n or (not is_an(s[i + 14]) and s[i + 14] != "-"):
                        return i + 14
            if i + 12 <= n:
                if i > 0 and (is_an(s[i - 1]) or s[i - 1] == "-"):
                    return -1
                if s[i + 3] == "-" and s[i + 7] == "-" and u.digits(s[i : i + 3]) and u.digits(s[i + 4 : i + 7]) and u.digits(s[i + 8 : i + 12]):
                    if i + 12 == n or (not is_an(s[i + 12]) and s[i + 12] != "-"):
                        return i + 12
            return -1

        def scan_spans(s):
            spans = []
            i, n = 0, len(s)
            while i < n:
                end = -1
                kind = ""
                if "email" in enabled:
                    e = match_email(s, i)
                    if e > i:
                        end, kind = e, "email"
                if end == -1 and "ssn" in enabled:
                    e = match_ssn(s, i)
                    if e > i:
                        end, kind = e, "ssn"
                if end == -1 and "ipv4" in enabled:
                    e = match_ipv4(s, i)
                    if e > i:
                        end, kind = e, "ipv4"
                if end == -1 and "phone" in enabled:
                    e = match_phone(s, i)
                    if e > i:
                        end, kind = e, "phone"
                if end > i:
                    spans.append((i, end, kind))
                    i = end
                else:
                    i += 1
            return spans

        spans = scan_spans(text)
        prefix = {"email": "EMAIL", "phone": "PHONE", "ssn": "SSN", "ipv4": "IPV4"}
        counters = {"email": 0, "phone": 0, "ssn": 0, "ipv4": 0}
        val_to_tok = {}
        audit_order = []
        audit_by_tok = {}
        pieces = []
        cur = 0
        for st, en, kind in spans:
            if st > cur:
                pieces.append(text[cur:st])
            raw_val = text[st:en]
            key = (kind, raw_val)
            tok = val_to_tok.get(key)
            if tok is None:
                counters[kind] += 1
                tok = f"[{prefix[kind]}_{counters[kind]}]"
                val_to_tok[key] = tok
                entry = {"token": tok, "kind": kind, "count": 1, "length": len(raw_val)}
                audit_order.append(entry)
                audit_by_tok[tok] = entry
            else:
                audit_by_tok[tok]["count"] += 1
            pieces.append(tok)
            cur = en
        if cur < len(text):
            pieces.append(text[cur:])
        redacted = "".join(pieces)
        rem_hits = len(scan_spans(redacted))
        return {
            "task_id": tid,
            "status": "valid",
            "redacted_text": redacted,
            "audit_map": audit_order,
            "redacted_count": len(spans),
            "unique_tokens": len(audit_order),
            "remaining_hits": rem_hits,
            "clean": rem_hits == 0,
        }

    def fn_render_pkg_adv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        eco = d["ecosystem"]
        if type(eco) is not str or eco not in ("npm", "cargo", "pip"):
            return u.inv(tid, "bad_ecosystem")
        advs = d["advisories"]
        if type(advs) is not list or not (1 <= len(advs) <= 50):
            return u.inv(tid, "bad_advisories")

        def parse_semver(s):
            if type(s) is not str or not s or len(s) > 32:
                return None
            parts = s.split(".")
            if len(parts) != 3:
                return None
            nums = []
            for p in parts:
                if not u.digits(p) or (len(p) > 1 and p[0] == "0") or len(p) > 6:
                    return None
                nums.append(int(p))
            return (nums[0], nums[1], nums[2])

        def valid_pkg(ecosystem, name):
            if not name or len(name) > 60 or ".." in name or name.startswith("-"):
                return False
            if ecosystem == "npm":
                if name.startswith("@"):
                    if name.count("/") != 1:
                        return False
                    sc, nm = name[1:].split("/", 1)
                    if not sc or not nm:
                        return False
                    for part in (sc, nm):
                        if not (("a" <= part[0] <= "z") or ("0" <= part[0] <= "9")):
                            return False
                        if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "._-") for c in part):
                            return False
                    return True
                if "/" in name or not (("a" <= name[0] <= "z") or ("0" <= name[0] <= "9")):
                    return False
                return all(("a" <= c <= "z") or ("0" <= c <= "9") or c in "._-" for c in name)
            if ecosystem == "cargo":
                if not (("A" <= name[0] <= "Z") or ("a" <= name[0] <= "z")):
                    return False
                return all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-" for c in name)
            # pip
            def _alnum(c):
                return ("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9")
            if not (_alnum(name[0]) and _alnum(name[-1])):
                return False
            return all(_alnum(c) or c in "._-" for c in name)

        sev_rank = {"critical": 4, "high": 3, "moderate": 2, "low": 1}
        act_rank = {"safe_upgrade": 0, "major_upgrade": 1, "pin_or_mitigate": 2}
        req_keys = {"id", "pkg", "severity", "installed", "patched"}
        seen_pairs = set()
        by_pkg = {}
        urgent = False
        for item in advs:
            if type(item) is not dict or set(item.keys()) != req_keys:
                return u.inv(tid, "bad_advisory")
            aid = u.str_id(item["id"], 40)
            pkg = u.str_id(item["pkg"], 60)
            sev = item["severity"]
            if aid is None or pkg is None or not valid_pkg(eco, pkg) or type(sev) is not str or sev not in sev_rank:
                return u.inv(tid, "bad_advisory")
            if (aid, pkg) in seen_pairs:
                return u.inv(tid, "dup_advisory")
            seen_pairs.add((aid, pkg))
            inst_s = item["installed"]
            pat_s = item["patched"]
            inst_v = parse_semver(inst_s)
            if inst_v is None or type(pat_s) is not str:
                return u.inv(tid, "bad_version")
            pat_v = None
            if pat_s != "":
                pat_v = parse_semver(pat_s)
                if pat_v is None or pat_v <= inst_v:
                    return u.inv(tid, "bad_version")
            if sev == "critical":
                urgent = True
            grp = by_pkg.get(pkg)
            if grp is None:
                by_pkg[pkg] = {
                    "installed": inst_s,
                    "inst_v": inst_v,
                    "max_sev": sev,
                    "ids": [aid],
                    "pat_vs": [pat_v],
                }
            else:
                if grp["installed"] != inst_s:
                    return u.inv(tid, "version_conflict")
                if sev_rank[sev] > sev_rank[grp["max_sev"]]:
                    grp["max_sev"] = sev
                grp["ids"].append(aid)
                grp["pat_vs"].append(pat_v)

        plan = []
        safe_cnt = 0
        maj_cnt = 0
        unfix_cnt = 0
        for pkg, info in by_pkg.items():
            if any(v is None for v in info["pat_vs"]):
                target_s = ""
                action = "pin_or_mitigate"
                cmd = ""
                unfix_cnt += 1
            else:
                best = max(info["pat_vs"])
                target_s = f"{best[0]}.{best[1]}.{best[2]}"
                if best[0] > info["inst_v"][0]:
                    action = "major_upgrade"
                    maj_cnt += 1
                else:
                    action = "safe_upgrade"
                    safe_cnt += 1
                if eco == "npm":
                    cmd = f"npm install {pkg}@{target_s}"
                elif eco == "cargo":
                    cmd = f"cargo update -p {pkg} --precise {target_s}"
                else:
                    cmd = f"pip install {pkg}=={target_s}"
            plan.append({
                "pkg": pkg,
                "installed": info["installed"],
                "target_version": target_s,
                "action": action,
                "max_severity": info["max_sev"],
                "advisory_ids": sorted(info["ids"]),
                "command": cmd,
            })
        plan.sort(key=lambda x: (-sev_rank[x["max_severity"]], act_rank[x["action"]], x["pkg"]))
        return {
            "task_id": tid,
            "status": "valid",
            "ecosystem": eco,
            "advisory_count": len(advs),
            "package_count": len(plan),
            "safe_upgrade_count": safe_cnt,
            "major_upgrade_count": maj_cnt,
            "unfixed_count": unfix_cnt,
            "urgent": urgent,
            "upgrade_plan": plan,
        }

    def fn_render_srf_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        runs = d["runs"]
        sups = d["suppressions"]
        if type(runs) is not list or not (1 <= len(runs) <= 10):
            return u.inv(tid, "bad_runs")
        if type(sups) is not list or len(sups) > 50:
            return u.inv(tid, "bad_suppressions")
        sup_set = set()
        for sp in sups:
            sv = u.str_id(sp, 240)
            if sv is None:
                return u.inv(tid, "bad_suppressions")
            sup_set.add(sv)

        lvl_rank = {"error": 3, "warning": 2, "note": 1}
        run_keys = {"tool", "results"}
        res_keys = {"rule_id", "level", "uri", "line", "message"}
        seen_tools = set()
        merged = {}
        raw_total = 0
        for run in runs:
            if type(run) is not dict or set(run.keys()) != run_keys:
                return u.inv(tid, "bad_run")
            tool = u.str_id(run["tool"], 40)
            if tool is None:
                return u.inv(tid, "bad_run")
            if tool in seen_tools:
                return u.inv(tid, "dup_tool")
            seen_tools.add(tool)
            results = run["results"]
            if type(results) is not list or len(results) > 50:
                return u.inv(tid, "bad_results")
            raw_total += len(results)
            if raw_total > 200:
                return u.inv(tid, "bad_results")
            for res in results:
                if type(res) is not dict or set(res.keys()) != res_keys:
                    return u.inv(tid, "bad_result")
                rid = u.str_id(res["rule_id"], 60)
                lvl = res["level"]
                uri_raw = u.str_id(res["uri"], 160)
                line = u.int_in(res["line"], 1, 1000000)
                msg = u.str_id(res["message"], 200)
                if rid is None or type(lvl) is not str or lvl not in lvl_rank or uri_raw is None or line is None or msg is None or "|" in rid or "|" in uri_raw:
                    return u.inv(tid, "bad_result")
                norm = uri_raw.replace("\\", "/")
                while norm.startswith("./"):
                    norm = norm[2:]
                segs = norm.split("/")
                if not norm or norm.startswith("/") or any(sg in ("", ".", "..") for sg in segs):
                    return u.inv(tid, "bad_result")
                fp = f"{rid}|{norm}|{line}"
                rec = merged.get(fp)
                if rec is None:
                    merged[fp] = {
                        "fingerprint": fp,
                        "rule_id": rid,
                        "level": lvl,
                        "uri": norm,
                        "line": line,
                        "tools": {tool},
                        "occurrences": 1,
                        "message": msg,
                    }
                else:
                    rec["tools"].add(tool)
                    rec["occurrences"] += 1
                    if lvl_rank[lvl] > lvl_rank[rec["level"]]:
                        rec["level"] = lvl
                    if msg < rec["message"]:
                        rec["message"] = msg

        uniq_cnt = len(merged)
        dups_rem = raw_total - uniq_cnt
        sup_cnt = 0
        queue = []
        for fp, rec in merged.items():
            if fp in sup_set:
                sup_cnt += 1
            else:
                queue.append({
                    "fingerprint": rec["fingerprint"],
                    "rule_id": rec["rule_id"],
                    "level": rec["level"],
                    "uri": rec["uri"],
                    "line": rec["line"],
                    "tools": sorted(rec["tools"]),
                    "occurrences": rec["occurrences"],
                    "message": rec["message"],
                })
        queue.sort(key=lambda x: (-lvl_rank[x["level"]], -len(x["tools"]), x["uri"], x["line"], x["rule_id"]))
        err_act = sum(1 for x in queue if x["level"] == "error")
        bps = u.div_he(dups_rem * 10000, raw_total) if raw_total > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "raw_findings": raw_total,
            "unique_findings": uniq_cnt,
            "duplicates_removed": dups_rem,
            "suppressed_count": sup_cnt,
            "active_count": len(queue),
            "error_active_count": err_act,
            "dedup_bps": bps,
            "triage_queue": queue,
        }

    RENDER_FNS = {
        "onet-7375-design-analyze-decipher-encryption-designed": fn_render_enc_sys,
        "onet-988-analyze-modify-compensation-benefits-policies": fn_render_cmp_pol,
        "pii-text-redactor": fn_render_pii_red,
        "pkg-advisory-triage": fn_render_pkg_adv,
        "sarif-findings-dedupe": fn_render_srf_dup,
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
