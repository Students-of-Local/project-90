#!/usr/bin/env python3
"""Deterministic renderer for hr-resume-cover-letter-claims."""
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
  "hr-resume-cover-letter-claims": "hr-resume-cover-letter-claims",
  "hr-resume-management-span-parse": "hr-resume-management-span-parse",
  "hr-resume-multilingual-cv-split": "hr-resume-multilingual-cv-split",
  "hr-resume-patent-inventor-extract": "hr-resume-patent-inventor-extract",
  "hr-resume-portfolio-links-audit": "hr-resume-portfolio-links-audit",
  "hr-timecard-rounding-bias-audit": "hr-timecard-rounding-bias-audit",
  "hr-timecard-timezone-dst-shift": "hr-timecard-timezone-dst-shift",
  "hr-wfm-oncall-holiday-fairness": "hr-wfm-oncall-holiday-fairness",
  "hr-wfm-predictive-right-to-hours": "hr-wfm-predictive-right-to-hours",
  "hr-wfm-shift-swap-eligibility": "hr-wfm-shift-swap-eligibility",
  "onet-15967-analyze-corporate-intelligence-data-identify": "onet-15967-analyze-corporate-intelligence-data-identify",
  "onet-18853-analyze-employment-data-prepare-required": "onet-18853-analyze-employment-data-prepare-required",
  "onet-18863-maintain-update-human-resources-documents": "onet-18863-maintain-update-human-resources-documents",
  "onet-18866-prepare-maintain-employment-records-events": "onet-18866-prepare-maintain-employment-records-events",
  "onet-18870-schedule-conduct-new-employee-orientations": "onet-18870-schedule-conduct-new-employee-orientations",
  "onet-18874-evaluate-recruitment-selection-criteria-conforman": "onet-18874-evaluate-recruitment-selection-criteria-conforman",
  "onet-18876-review-evaluate-applicant-qualifications-eligibil": "onet-18876-review-evaluate-applicant-qualifications-eligibil",
  "onet-20474-design-plan-organize-direct-orientation": "onet-20474-design-plan-organize-direct-orientation",
  "onet-23985-develop-administer-compensation-programs-merit": "onet-23985-develop-administer-compensation-programs-merit",
  "onet-3351-evaluate-job-positions-determining-classification": "onet-3351-evaluate-job-positions-determining-classification"
}
REQ_FIELDS = {
  "hr-resume-cover-letter-claims": [
    "claims_spec",
    "resume_skills"
  ],
  "hr-resume-management-span-parse": [
    "job_blocks"
  ],
  "hr-resume-multilingual-cv-split": [
    "cv_sections"
  ],
  "hr-resume-patent-inventor-extract": [
    "patent_lines"
  ],
  "hr-resume-portfolio-links-audit": [
    "links_spec"
  ],
  "hr-timecard-rounding-bias-audit": [
    "punches"
  ],
  "hr-timecard-timezone-dst-shift": [
    "shift_spec"
  ],
  "hr-wfm-oncall-holiday-fairness": [
    "rota_history"
  ],
  "hr-wfm-predictive-right-to-hours": [
    "shifts_log"
  ],
  "hr-wfm-shift-swap-eligibility": [
    "swap_spec"
  ],
  "onet-15967-analyze-corporate-intelligence-data-identify": [
    "signals",
    "verified",
    "high_prio"
  ],
  "onet-18853-analyze-employment-data-prepare-required": [
    "headcount",
    "exits_n",
    "hires_n"
  ],
  "onet-18863-maintain-update-human-resources-documents": [
    "policies",
    "updated",
    "expired"
  ],
  "onet-18866-prepare-maintain-employment-records-events": [
    "events",
    "logged",
    "late_log"
  ],
  "onet-18870-schedule-conduct-new-employee-orientations": [
    "new_hires",
    "scheduled",
    "attended"
  ],
  "onet-18874-evaluate-recruitment-selection-criteria-conforman": [
    "rate_a_bps",
    "rate_b_bps",
    "sample_n"
  ],
  "onet-18876-review-evaluate-applicant-qualifications-eligibil": [
    "applicants",
    "lic_valid",
    "qual_met"
  ],
  "onet-20474-design-plan-organize-direct-orientation": [
    "enrolled",
    "completed",
    "pass_quiz"
  ],
  "onet-23985-develop-administer-compensation-programs-merit": [
    "budget_usd",
    "alloc_usd",
    "eligible_n"
  ],
  "onet-3351-evaluate-job-positions-determining-classification": [
    "sal_wk_cts",
    "flsa_floor",
    "duties_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-resume-cover-letter-claims": [
    "claims_spec",
    "resume_skills"
  ],
  "hr-resume-management-span-parse": [
    "job_blocks"
  ],
  "hr-resume-multilingual-cv-split": [
    "cv_sections"
  ],
  "hr-resume-patent-inventor-extract": [
    "patent_lines"
  ],
  "hr-resume-portfolio-links-audit": [
    "links_spec"
  ],
  "hr-timecard-rounding-bias-audit": [
    "punches"
  ],
  "hr-timecard-timezone-dst-shift": [
    "shift_spec"
  ],
  "hr-wfm-oncall-holiday-fairness": [
    "rota_history"
  ],
  "hr-wfm-predictive-right-to-hours": [
    "shifts_log"
  ],
  "hr-wfm-shift-swap-eligibility": [
    "swap_spec"
  ],
  "onet-15967-analyze-corporate-intelligence-data-identify": [
    "high_prio",
    "signals",
    "verified"
  ],
  "onet-18853-analyze-employment-data-prepare-required": [
    "exits_n",
    "headcount",
    "hires_n"
  ],
  "onet-18863-maintain-update-human-resources-documents": [
    "expired",
    "policies",
    "updated"
  ],
  "onet-18866-prepare-maintain-employment-records-events": [
    "events",
    "late_log",
    "logged"
  ],
  "onet-18870-schedule-conduct-new-employee-orientations": [
    "attended",
    "new_hires",
    "scheduled"
  ],
  "onet-18874-evaluate-recruitment-selection-criteria-conforman": [
    "rate_a_bps",
    "rate_b_bps",
    "sample_n"
  ],
  "onet-18876-review-evaluate-applicant-qualifications-eligibil": [
    "applicants",
    "lic_valid",
    "qual_met"
  ],
  "onet-20474-design-plan-organize-direct-orientation": [
    "completed",
    "enrolled",
    "pass_quiz"
  ],
  "onet-23985-develop-administer-compensation-programs-merit": [
    "alloc_usd",
    "budget_usd",
    "eligible_n"
  ],
  "onet-3351-evaluate-job-positions-determining-classification": [
    "duties_ok",
    "flsa_floor",
    "sal_wk_cts"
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
        "cl_claims": "hr-resume-cover-letter-claims",
        "mgmt_span": "hr-resume-management-span-parse",
        "cv_lang": "hr-resume-multilingual-cv-split",
        "pat_inv": "hr-resume-patent-inventor-extract",
        "port_lnk": "hr-resume-portfolio-links-audit",
    }

    def _is_uint(s):
        return bool(s) and s.isascii() and s.isdigit()

    def fn_render_cl_claims(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cs, rs = d["claims_spec"], d["resume_skills"]
        if type(cs) is not str or type(rs) is not str or not cs.strip() or not rs.strip() or len(cs) > 500 or len(rs) > 500:
            return u.inv(tid, "bad_input")
        rset = set()
        for tok in rs.split("|"):
            t = tok.strip().lower()
            if not t or " " in t:
                return u.inv(tid, "bad_input")
            rset.add(t)
        seen = set()
        sup = 0
        unsup = []
        for seg in cs.split("|"):
            p = seg.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            cid, sk = p.split("=", 1)
            cid, sk = cid.strip(), sk.strip().lower()
            if not cid or not sk or cid in seen or " " in cid or " " in sk:
                return u.inv(tid, "bad_input")
            seen.add(cid)
            if sk in rset:
                sup += 1
            else:
                unsup.append(cid)
        tot = len(seen)
        if tot == 0 or tot > 50:
            return u.inv(tid, "bad_input")
        unsup.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_claims": tot,
            "supported_cnt": sup,
            "unsupported_ids": unsup,
            "backed_bps": u.div_he(sup * 10000, tot),
            "claims_verified": len(unsup) == 0,
        }

    def fn_render_mgmt_span(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("job_blocks") is None:
            return u.need(tid, ["job_blocks"])
        raw = d["job_blocks"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        max_d = max_o = max_b = 0
        cnt = 0
        for blk in raw.split("|"):
            parts = [x.strip() for x in blk.split(";")]
            if len(parts) != 4 or not parts[0]:
                return u.inv(tid, "bad_input")
            kv = {}
            for p in parts[1:]:
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip()] = v.strip()
            if set(kv) != {"dir", "org", "budg_k"}:
                return u.inv(tid, "bad_input")
            if not (_is_uint(kv["dir"]) and _is_uint(kv["org"]) and _is_uint(kv["budg_k"])):
                return u.inv(tid, "bad_input")
            dr, og, bk = int(kv["dir"]), int(kv["org"]), int(kv["budg_k"])
            if not (1 <= dr <= 100 and 1 <= og <= 50000 and 0 <= bk <= 10000000) or dr > og:
                return u.inv(tid, "bad_input")
            cnt += 1
            if dr > max_d:
                max_d = dr
            if og > max_o:
                max_o = og
            if bk > max_b:
                max_b = bk
        if cnt < 1 or cnt > 20:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "role_count": cnt,
            "max_direct": max_d,
            "max_org": max_o,
            "max_budget_k": max_b,
            "exec_scope": max_o >= 25 and max_b >= 2000,
        }

    def fn_render_cv_lang(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("cv_sections") is None:
            return u.need(tid, ["cv_sections"])
        raw = d["cv_sections"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        en = es = fr = mx = unt = 0
        cnt = 0
        for seg in raw.split("|"):
            s = seg.strip()
            if "=" not in s:
                return u.inv(tid, "bad_input")
            hdr, body = s.split("=", 1)
            hdr, body = hdr.strip(), body.strip()
            if not hdr or not body:
                return u.inv(tid, "bad_input")
            cnt += 1
            if "/" in hdr:
                tag, rest = hdr.split("/", 1)
                tag, rest = tag.strip().upper(), rest.strip()
                if not rest or tag not in ("EN", "ES", "FR", "MIX"):
                    return u.inv(tid, "bad_input")
                if tag == "EN":
                    en += 1
                elif tag == "ES":
                    es += 1
                elif tag == "FR":
                    fr += 1
                else:
                    mx += 1
            else:
                unt += 1
        if cnt < 1 or cnt > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "block_count": cnt,
            "en_cnt": en,
            "es_cnt": es,
            "fr_cnt": fr,
            "mixed_cnt": mx,
            "untagged_cnt": unt,
            "split_clean": mx == 0 and unt == 0,
        }

    def fn_render_pat_inv(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("patent_lines") is None:
            return u.need(tid, ["patent_lines"])
        raw = d["patent_lines"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        us = ep = wo = gr = pn = 0
        seen = set()
        for seg in raw.split("|"):
            parts = [x.strip() for x in seg.split(";")]
            if len(parts) != 2:
                return u.inv(tid, "bad_input")
            code, st = parts[0].upper(), parts[1].lower()
            if len(code) < 7 or len(code) > 12 or code[:2] not in ("US", "EP", "WO") or not _is_uint(code[2:]):
                return u.inv(tid, "bad_input")
            if st not in ("granted", "pending", "expired") or code in seen:
                return u.inv(tid, "bad_input")
            seen.add(code)
            off = code[:2]
            if off == "US":
                us += 1
            elif off == "EP":
                ep += 1
            else:
                wo += 1
            if st == "granted":
                gr += 1
            elif st == "pending":
                pn += 1
        tot = len(seen)
        if tot < 1 or tot > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "patent_count": tot,
            "us_cnt": us,
            "ep_cnt": ep,
            "wo_cnt": wo,
            "granted_cnt": gr,
            "pending_cnt": pn,
            "granted_bps": u.div_he(gr * 10000, tot),
            "has_granted": gr >= 1,
        }

    def fn_render_port_lnk(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("links_spec") is None:
            return u.need(tid, ["links_spec"])
        raw = d["links_spec"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        tot = https_c = vdom = idom = gh_c = 0
        for seg in raw.split("|"):
            p = seg.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            kind, url = p.split("=", 1)
            kind, url = kind.strip().lower(), url.strip()
            if kind not in ("github", "linkedin", "site", "paper") or not url or " " in url:
                return u.inv(tid, "bad_input")
            tot += 1
            if kind == "github":
                gh_c += 1
            is_https = url.startswith("https://")
            is_http = url.startswith("http://")
            if is_https:
                https_c += 1
                rest = url[8:]
            elif is_http:
                rest = url[7:]
            else:
                rest = ""
            host = rest.split("/", 1)[0].lower() if rest else ""
            dom_ok = bool(host) and "." in host and not host.startswith(".") and not host.endswith(".") and ".." not in host
            if dom_ok:
                vdom += 1
            else:
                idom += 1
        if tot < 1 or tot > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "link_count": tot,
            "https_cnt": https_c,
            "valid_domain_cnt": vdom,
            "invalid_domain_cnt": idom,
            "github_cnt": gh_c,
            "links_healthy": idom == 0 and https_c == tot,
        }

    RENDER_FNS = {
        "hr-resume-cover-letter-claims": fn_render_cl_claims,
        "hr-resume-management-span-parse": fn_render_mgmt_span,
        "hr-resume-multilingual-cv-split": fn_render_cv_lang,
        "hr-resume-patent-inventor-extract": fn_render_pat_inv,
        "hr-resume-portfolio-links-audit": fn_render_port_lnk,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "tc_bias": "hr-timecard-rounding-bias-audit",
        "tc_dst": "hr-timecard-timezone-dst-shift",
        "oncall_h": "hr-wfm-oncall-holiday-fairness",
        "fair_ww": "hr-wfm-predictive-right-to-hours",
        "swap_elg": "hr-wfm-shift-swap-eligibility",
    }

    def _is_uint(s):
        return bool(s) and s.isascii() and s.isdigit()

    def _parse_hhmm(s):
        if len(s) != 5 or s[2] != ":":
            return None
        hh, mm = s[:2], s[3:]
        if not (_is_uint(hh) and _is_uint(mm)):
            return None
        h, m = int(hh), int(mm)
        if not (0 <= h <= 23 and 0 <= m <= 59):
            return None
        return h * 60 + m

    def fn_render_tc_bias(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("punches") is None:
            return u.need(tid, ["punches"])
        raw = d["punches"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        r_tot = rd_tot = cnt = 0
        for seg in raw.split("|"):
            parts = [x.strip() for x in seg.split(",")]
            if len(parts) != 2 or not (_is_uint(parts[0]) and _is_uint(parts[1])):
                return u.inv(tid, "bad_input")
            rm, rd = int(parts[0]), int(parts[1])
            if not (60 <= rm <= 1440 and 60 <= rd <= 1440):
                return u.inv(tid, "bad_input")
            r_tot += rm
            rd_tot += rd
            cnt += 1
        if cnt < 1 or cnt > 30:
            return u.inv(tid, "bad_input")
        net = rd_tot - r_tot
        bps = u.div_he(abs(net) * 10000, r_tot)
        return {
            "task_id": tid,
            "status": "valid",
            "shift_count": cnt,
            "raw_total_min": r_tot,
            "rnd_total_min": rd_tot,
            "net_bias_min": net,
            "abs_bias_bps": bps,
            "flsa_neutral": net >= 0 or bps <= 50,
        }

    def fn_render_tc_dst(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("shift_spec") is None:
            return u.need(tid, ["shift_spec"])
        raw = d["shift_spec"]
        if type(raw) is not str or not raw.strip() or len(raw) > 200:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"start", "end", "dst", "meal_min"}:
            return u.inv(tid, "bad_input")
        st_m = _parse_hhmm(kv["start"])
        en_m = _parse_hhmm(kv["end"])
        dst_s = kv["dst"].lower()
        if st_m is None or en_m is None or dst_s not in ("spring", "fall", "none") or not _is_uint(kv["meal_min"]):
            return u.inv(tid, "bad_input")
        mm = int(kv["meal_min"])
        if mm > 120:
            return u.inv(tid, "bad_input")
        wm = en_m - st_m + (1440 if en_m <= st_m else 0)
        ds = -60 if dst_s == "spring" else (60 if dst_s == "fall" else 0)
        if wm < 120 or wm > 1440 or mm >= wm + ds:
            return u.inv(tid, "bad_input")
        paid = wm + ds - mm
        return {
            "task_id": tid,
            "status": "valid",
            "wall_min": wm,
            "dst_shift_min": ds,
            "paid_min": paid,
            "ot_triggered": paid > 480,
        }

    def fn_render_oncall_h(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("rota_history") is None:
            return u.need(tid, ["rota_history"])
        raw = d["rota_history"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        counts = {}
        for seg in raw.split("|"):
            p = seg.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            eid, val = p.split("=", 1)
            eid, val = eid.strip(), val.strip()
            if not eid or eid in counts or " " in eid or not _is_uint(val):
                return u.inv(tid, "bad_input")
            n = int(val)
            if n > 50:
                return u.inv(tid, "bad_input")
            counts[eid] = n
        tot = sum(counts.values())
        if len(counts) < 2 or len(counts) > 20 or tot < 1:
            return u.inv(tid, "bad_input")
        mn = min(counts.values())
        mx = max(counts.values())
        nxt = sorted(k for k, v in counts.items() if v == mn)[0]
        spread = mx - mn
        return {
            "task_id": tid,
            "status": "valid",
            "engineer_count": len(counts),
            "total_holidays": tot,
            "min_assigned": mn,
            "max_assigned": mx,
            "load_spread": spread,
            "next_assignee": nxt,
            "rota_balanced": spread <= 1,
        }

    def fn_render_fair_ww(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("shifts_log") is None:
            return u.need(tid, ["shifts_log"])
        raw = d["shifts_log"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        seen = set()
        off_c = unoff_c = ext_viol = 0
        for seg in raw.split("|"):
            parts = [x.strip() for x in seg.split(";")]
            if len(parts) != 3 or not parts[0] or parts[0] in seen:
                return u.inv(tid, "bad_input")
            kv = {}
            for p in parts[1:]:
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip()] = v.strip().lower()
            if set(kv) != {"pt_offered", "ext"} or kv["pt_offered"] not in ("yes", "no") or kv["ext"] not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            seen.add(parts[0])
            if kv["pt_offered"] == "yes":
                off_c += 1
            else:
                unoff_c += 1
                if kv["ext"] == "yes":
                    ext_viol += 1
        tot = len(seen)
        if tot < 1 or tot > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_shifts": tot,
            "offered_pt_cnt": off_c,
            "unoffered_cnt": unoff_c,
            "ext_without_offer_cnt": ext_viol,
            "offered_bps": u.div_he(off_c * 10000, tot),
            "fww_compliant": unoff_c == 0 and ext_viol == 0,
        }

    def fn_render_swap_elg(tid, d, u):
        if not isinstance(d, dict) or any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if d.get("swap_spec") is None:
            return u.need(tid, ["swap_spec"])
        raw = d["swap_spec"]
        if type(raw) is not str or not raw.strip() or len(raw) > 300:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"req_skills", "target_skills", "target_wk_hrs", "shift_hrs", "rest_hrs"}:
            return u.inv(tid, "bad_input")
        req_s = {x.strip().lower() for x in kv["req_skills"].split(",") if x.strip()}
        tgt_s = {x.strip().lower() for x in kv["target_skills"].split(",") if x.strip()}
        if not req_s or not tgt_s:
            return u.inv(tid, "bad_input")
        if not all(_is_uint(kv[k]) for k in ("target_wk_hrs", "shift_hrs", "rest_hrs")):
            return u.inv(tid, "bad_input")
        wh, sh, rh = int(kv["target_wk_hrs"]), int(kv["shift_hrs"]), int(kv["rest_hrs"])
        if not (0 <= wh <= 80 and 1 <= sh <= 16 and 0 <= rh <= 72):
            return u.inv(tid, "bad_input")
        nw = wh + sh
        no_ot = nw <= 40
        rest_ok = rh >= 10
        sk_ok = req_s.issubset(tgt_s)
        return {
            "task_id": tid,
            "status": "valid",
            "new_wk_hrs": nw,
            "no_overtime": no_ot,
            "rest_gap_ok": rest_ok,
            "skills_match": sk_ok,
            "swap_approved": no_ot and rest_ok and sk_ok,
        }

    RENDER_FNS = {
        "hr-timecard-rounding-bias-audit": fn_render_tc_bias,
        "hr-timecard-timezone-dst-shift": fn_render_tc_dst,
        "hr-wfm-oncall-holiday-fairness": fn_render_oncall_h,
        "hr-wfm-predictive-right-to-hours": fn_render_fair_ww,
        "hr-wfm-shift-swap-eligibility": fn_render_swap_elg,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "corp_int": "onet-15967-analyze-corporate-intelligence-data-identify",
        "emp_data": "onet-18853-analyze-employment-data-prepare-required",
        "hr_docs": "onet-18863-maintain-update-human-resources-documents",
        "emp_evnt": "onet-18866-prepare-maintain-employment-records-events",
        "new_ori": "onet-18870-schedule-conduct-new-employee-orientations",
    }

    def fn_render_corp_int(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sg = u.int_in(d["signals"], 1, 50000)
        vr = u.int_in(d["verified"], 0, 50000)
        hp = u.int_in(d["high_prio"], 0, 50000)
        if None in (sg, vr, hp) or vr > sg or hp > vr:
            return u.inv(tid, "bad_input")
        unver = sg - vr
        ver_bps = u.div_he(vr * 10000, sg)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_signals": unver,
            "verified_bps": ver_bps,
            "brief_ready": unver == 0,
        }

    def fn_render_emp_data(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hc = u.int_in(d["headcount"], 1, 500000)
        ex = u.int_in(d["exits_n"], 0, 500000)
        hr = u.int_in(d["hires_n"], 0, 500000)
        if None in (hc, ex, hr) or ex > hc:
            return u.inv(tid, "bad_input")
        net_hc = hc - ex + hr
        attrit_bps = u.div_he(ex * 10000, hc)
        return {
            "task_id": tid,
            "status": "valid",
            "ending_headcount": net_hc,
            "attrition_bps": attrit_bps,
            "net_growth": hr > ex,
        }

    def fn_render_hr_docs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["policies"], 1, 10000)
        up = u.int_in(d["updated"], 0, 10000)
        ex = u.int_in(d["expired"], 0, 10000)
        if None in (pl, up, ex) or up + ex > pl:
            return u.inv(tid, "bad_input")
        due_soon = pl - up - ex
        cur_bps = u.div_he(up * 10000, pl)
        return {
            "task_id": tid,
            "status": "valid",
            "due_for_review": due_soon,
            "current_bps": cur_bps,
            "handbook_current": ex == 0 and due_soon == 0,
        }

    def fn_render_emp_evnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ev = u.int_in(d["events"], 1, 50000)
        lg = u.int_in(d["logged"], 0, 50000)
        lt = u.int_in(d["late_log"], 0, 50000)
        if None in (ev, lg, lt) or lg > ev or lt > lg:
            return u.inv(tid, "bad_input")
        unlogged = ev - lg
        ontime_bps = u.div_he((lg - lt) * 10000, ev)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_events": unlogged,
            "ontime_bps": ontime_bps,
            "records_clean": unlogged == 0 and lt == 0,
        }

    def fn_render_new_ori(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        nh = u.int_in(d["new_hires"], 1, 10000)
        sc = u.int_in(d["scheduled"], 0, 10000)
        at = u.int_in(d["attended"], 0, 10000)
        if None in (nh, sc, at) or sc > nh or at > sc:
            return u.inv(tid, "bad_input")
        unsched = nh - sc
        attend_bps = u.div_he(at * 10000, nh)
        return {
            "task_id": tid,
            "status": "valid",
            "unscheduled_hires": unsched,
            "attended_bps": attend_bps,
            "cohort_onboarded": at == nh,
        }

    RENDER_FNS = {
        "onet-15967-analyze-corporate-intelligence-data-identify": fn_render_corp_int,
        "onet-18853-analyze-employment-data-prepare-required": fn_render_emp_data,
        "onet-18863-maintain-update-human-resources-documents": fn_render_hr_docs,
        "onet-18866-prepare-maintain-employment-records-events": fn_render_emp_evnt,
        "onet-18870-schedule-conduct-new-employee-orientations": fn_render_new_ori,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sel_crit": "onet-18874-evaluate-recruitment-selection-criteria-conforman",
        "app_qual": "onet-18876-review-evaluate-applicant-qualifications-eligibil",
        "trn_prog": "onet-20474-design-plan-organize-direct-orientation",
        "comp_adm": "onet-23985-develop-administer-compensation-programs-merit",
        "job_cls": "onet-3351-evaluate-job-positions-determining-classification",
    }

    def fn_render_sel_crit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ra = u.int_in(d["rate_a_bps"], 1, 10000)
        rb = u.int_in(d["rate_b_bps"], 1, 10000)
        sn = u.int_in(d["sample_n"], 10, 100000)
        if None in (ra, rb, sn):
            return u.inv(tid, "bad_input")
        lo = min(ra, rb)
        hi = max(ra, rb)
        impact_bps = u.div_he(lo * 10000, hi)
        return {
            "task_id": tid,
            "status": "valid",
            "impact_ratio_bps": impact_bps,
            "four_fifths_pass": impact_bps >= 8000,
        }

    def fn_render_app_qual(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ap = u.int_in(d["applicants"], 1, 50000)
        lv = u.int_in(d["lic_valid"], 0, 50000)
        qm = u.int_in(d["qual_met"], 0, 50000)
        if None in (ap, lv, qm) or lv > ap or qm > lv:
            return u.inv(tid, "bad_input")
        inelig = ap - qm
        elig_bps = u.div_he(qm * 10000, ap)
        return {
            "task_id": tid,
            "status": "valid",
            "ineligible_count": inelig,
            "eligible_bps": elig_bps,
            "pool_has_candidates": qm >= 1,
        }

    def fn_render_trn_prog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        en = u.int_in(d["enrolled"], 1, 50000)
        cp = u.int_in(d["completed"], 0, 50000)
        pq = u.int_in(d["pass_quiz"], 0, 50000)
        if None in (en, cp, pq) or cp > en or pq > cp:
            return u.inv(tid, "bad_input")
        dropouts = en - cp
        pass_bps = u.div_he(pq * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "incomplete_count": dropouts,
            "certified_bps": pass_bps,
            "target_met": pass_bps >= 8500,
        }

    def fn_render_comp_adm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bu = u.int_in(d["budget_usd"], 1000, 100000000)
        au = u.int_in(d["alloc_usd"], 0, 100000000)
        el = u.int_in(d["eligible_n"], 1, 50000)
        if None in (bu, au, el):
            return u.inv(tid, "bad_input")
        rem_usd = bu - au
        avg_usd = u.div_he(au, el)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_usd": rem_usd,
            "avg_award_usd": avg_usd,
            "within_pool": rem_usd >= 0,
        }

    def fn_render_job_cls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sw = u.int_in(d["sal_wk_cts"], 10000, 5000000)
        ff = u.int_in(d["flsa_floor"], 40000, 500000)
        du = u.int_in(d["duties_ok"], 0, 1)
        if None in (sw, ff, du):
            return u.inv(tid, "bad_input")
        sal_pass = sw >= ff
        return {
            "task_id": tid,
            "status": "valid",
            "salary_test_pass": sal_pass,
            "flsa_exempt": sal_pass and du == 1,
        }

    RENDER_FNS = {
        "onet-18874-evaluate-recruitment-selection-criteria-conforman": fn_render_sel_crit,
        "onet-18876-review-evaluate-applicant-qualifications-eligibil": fn_render_app_qual,
        "onet-20474-design-plan-organize-direct-orientation": fn_render_trn_prog,
        "onet-23985-develop-administer-compensation-programs-merit": fn_render_comp_adm,
        "onet-3351-evaluate-job-positions-determining-classification": fn_render_job_cls,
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
