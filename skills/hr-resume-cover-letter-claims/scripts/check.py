#!/usr/bin/env python3
"""Clean-room independent verifier for hr-resume-cover-letter-claims."""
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

    def fn_check_cl_claims(tid, d, u):
        if type(d) is not dict or set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        cs, rs = d["claims_spec"], d["resume_skills"]
        if type(cs) is not str or type(rs) is not str or not cs.strip() or not rs.strip() or len(cs) > 500 or len(rs) > 500:
            return u.inv(tid, "bad_input")
        skills = set()
        for x in rs.split("|"):
            s = x.strip().lower()
            if not s or " " in s:
                return u.inv(tid, "bad_input")
            skills.add(s)
        ids = set()
        ok_n = 0
        bad_ids = []
        for item in cs.split("|"):
            t = item.strip()
            if "=" not in t:
                return u.inv(tid, "bad_input")
            k, v = t.split("=", 1)
            k, v = k.strip(), v.strip().lower()
            if not k or not v or k in ids or " " in k or " " in v:
                return u.inv(tid, "bad_input")
            ids.add(k)
            if v in skills:
                ok_n += 1
            else:
                bad_ids.append(k)
        n = len(ids)
        if n < 1 or n > 50:
            return u.inv(tid, "bad_input")
        bad_ids.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_claims": n,
            "supported_cnt": ok_n,
            "unsupported_ids": bad_ids,
            "backed_bps": u.div_he(ok_n * 10000, n),
            "claims_verified": len(bad_ids) == 0,
        }

    def fn_check_mgmt_span(tid, d, u):
        if type(d) is not dict or set(d) - {"job_blocks"}:
            return u.inv(tid, "bad_shape")
        if d.get("job_blocks") is None:
            return u.need(tid, ["job_blocks"])
        txt = d["job_blocks"]
        if type(txt) is not str or not txt.strip() or len(txt) > 500:
            return u.inv(tid, "bad_input")
        dirs, orgs, buds = [], [], []
        for rec in txt.split("|"):
            cols = [c.strip() for c in rec.split(";")]
            if len(cols) != 4 or not cols[0]:
                return u.inv(tid, "bad_input")
            mp = {}
            for c in cols[1:]:
                if "=" not in c:
                    return u.inv(tid, "bad_input")
                k, v = c.split("=", 1)
                mp[k.strip()] = v.strip()
            if set(mp) != {"dir", "org", "budg_k"}:
                return u.inv(tid, "bad_input")
            if not all(_is_uint(mp[k]) for k in ("dir", "org", "budg_k")):
                return u.inv(tid, "bad_input")
            a, b, c_k = int(mp["dir"]), int(mp["org"]), int(mp["budg_k"])
            if a < 1 or a > 100 or b < 1 or b > 50000 or c_k < 0 or c_k > 10000000 or a > b:
                return u.inv(tid, "bad_input")
            dirs.append(a)
            orgs.append(b)
            buds.append(c_k)
        if not dirs or len(dirs) > 20:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "role_count": len(dirs),
            "max_direct": max(dirs),
            "max_org": max(orgs),
            "max_budget_k": max(buds),
            "exec_scope": max(orgs) >= 25 and max(buds) >= 2000,
        }

    def fn_check_cv_lang(tid, d, u):
        if type(d) is not dict or set(d) - {"cv_sections"}:
            return u.inv(tid, "bad_shape")
        if d.get("cv_sections") is None:
            return u.need(tid, ["cv_sections"])
        raw = d["cv_sections"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        cts = {"EN": 0, "ES": 0, "FR": 0, "MIX": 0, "UNT": 0}
        total = 0
        for piece in raw.split("|"):
            p = piece.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            h, b = p.split("=", 1)
            h, b = h.strip(), b.strip()
            if not h or not b:
                return u.inv(tid, "bad_input")
            total += 1
            if "/" in h:
                lg, rest = h.split("/", 1)
                lg = lg.strip().upper()
                if lg not in ("EN", "ES", "FR", "MIX") or not rest.strip():
                    return u.inv(tid, "bad_input")
                cts[lg] += 1
            else:
                cts["UNT"] += 1
        if total < 1 or total > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "block_count": total,
            "en_cnt": cts["EN"],
            "es_cnt": cts["ES"],
            "fr_cnt": cts["FR"],
            "mixed_cnt": cts["MIX"],
            "untagged_cnt": cts["UNT"],
            "split_clean": cts["MIX"] == 0 and cts["UNT"] == 0,
        }

    def fn_check_pat_inv(tid, d, u):
        if type(d) is not dict or set(d) - {"patent_lines"}:
            return u.inv(tid, "bad_shape")
        if d.get("patent_lines") is None:
            return u.need(tid, ["patent_lines"])
        raw = d["patent_lines"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        offs = {"US": 0, "EP": 0, "WO": 0}
        sts = {"granted": 0, "pending": 0, "expired": 0}
        seen = set()
        for row in raw.split("|"):
            cols = [c.strip() for c in row.split(";")]
            if len(cols) != 2:
                return u.inv(tid, "bad_input")
            num, st = cols[0].upper(), cols[1].lower()
            if len(num) < 7 or len(num) > 12 or num[:2] not in offs or not _is_uint(num[2:]) or st not in sts or num in seen:
                return u.inv(tid, "bad_input")
            seen.add(num)
            offs[num[:2]] += 1
            sts[st] += 1
        tot = len(seen)
        if tot < 1 or tot > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "patent_count": tot,
            "us_cnt": offs["US"],
            "ep_cnt": offs["EP"],
            "wo_cnt": offs["WO"],
            "granted_cnt": sts["granted"],
            "pending_cnt": sts["pending"],
            "granted_bps": u.div_he(sts["granted"] * 10000, tot),
            "has_granted": sts["granted"] > 0,
        }

    def fn_check_port_lnk(tid, d, u):
        if type(d) is not dict or set(d) - {"links_spec"}:
            return u.inv(tid, "bad_shape")
        if d.get("links_spec") is None:
            return u.need(tid, ["links_spec"])
        raw = d["links_spec"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        n = hc = vc = ic = gc = 0
        for item in raw.split("|"):
            s = item.strip()
            if "=" not in s:
                return u.inv(tid, "bad_input")
            k, url = s.split("=", 1)
            k, url = k.strip().lower(), url.strip()
            if k not in ("github", "linkedin", "site", "paper") or not url or " " in url:
                return u.inv(tid, "bad_input")
            n += 1
            if k == "github":
                gc += 1
            if url.startswith("https://"):
                hc += 1
                host = url[8:].split("/", 1)[0].lower()
            elif url.startswith("http://"):
                host = url[7:].split("/", 1)[0].lower()
            else:
                host = ""
            if host and "." in host and not host.startswith(".") and not host.endswith(".") and ".." not in host:
                vc += 1
            else:
                ic += 1
        if n < 1 or n > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "link_count": n,
            "https_cnt": hc,
            "valid_domain_cnt": vc,
            "invalid_domain_cnt": ic,
            "github_cnt": gc,
            "links_healthy": ic == 0 and hc == n,
        }

    CHECK_FNS = {
        "hr-resume-cover-letter-claims": fn_check_cl_claims,
        "hr-resume-management-span-parse": fn_check_mgmt_span,
        "hr-resume-multilingual-cv-split": fn_check_cv_lang,
        "hr-resume-patent-inventor-extract": fn_check_pat_inv,
        "hr-resume-portfolio-links-audit": fn_check_port_lnk,
    }
    return CHECK_FNS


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

    def fn_check_tc_bias(tid, d, u):
        if type(d) is not dict or set(d) - {"punches"}:
            return u.inv(tid, "bad_shape")
        if d.get("punches") is None:
            return u.need(tid, ["punches"])
        txt = d["punches"]
        if type(txt) is not str or not txt.strip() or len(txt) > 500:
            return u.inv(tid, "bad_input")
        rs, rds = [], []
        for item in txt.split("|"):
            ab = [x.strip() for x in item.split(",")]
            if len(ab) != 2 or not (_is_uint(ab[0]) and _is_uint(ab[1])):
                return u.inv(tid, "bad_input")
            a, b = int(ab[0]), int(ab[1])
            if a < 60 or a > 1440 or b < 60 or b > 1440:
                return u.inv(tid, "bad_input")
            rs.append(a)
            rds.append(b)
        if not rs or len(rs) > 30:
            return u.inv(tid, "bad_input")
        rt, dt = sum(rs), sum(rds)
        dif = dt - rt
        bps = u.div_he((dif if dif >= 0 else -dif) * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "shift_count": len(rs),
            "raw_total_min": rt,
            "rnd_total_min": dt,
            "net_bias_min": dif,
            "abs_bias_bps": bps,
            "flsa_neutral": dif >= 0 or bps <= 50,
        }

    def fn_check_tc_dst(tid, d, u):
        if type(d) is not dict or set(d) - {"shift_spec"}:
            return u.inv(tid, "bad_shape")
        if d.get("shift_spec") is None:
            return u.need(tid, ["shift_spec"])
        raw = d["shift_spec"]
        if type(raw) is not str or not raw.strip() or len(raw) > 200:
            return u.inv(tid, "bad_input")
        mp = {}
        for item in raw.split(";"):
            t = item.strip()
            if "=" not in t:
                return u.inv(tid, "bad_input")
            k, v = t.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"start", "end", "dst", "meal_min"}:
            return u.inv(tid, "bad_input")
        s_m = _parse_hhmm(mp["start"])
        e_m = _parse_hhmm(mp["end"])
        dm = {"spring": -60, "fall": 60, "none": 0}
        dk = mp["dst"].lower()
        if s_m is None or e_m is None or dk not in dm or not _is_uint(mp["meal_min"]):
            return u.inv(tid, "bad_input")
        brk = int(mp["meal_min"])
        if brk > 120:
            return u.inv(tid, "bad_input")
        wall = (e_m - s_m) if e_m > s_m else (1440 - s_m + e_m)
        shf = dm[dk]
        if wall < 120 or wall > 1440 or brk >= wall + shf:
            return u.inv(tid, "bad_input")
        net = wall + shf - brk
        return {
            "task_id": tid,
            "status": "valid",
            "wall_min": wall,
            "dst_shift_min": shf,
            "paid_min": net,
            "ot_triggered": net >= 481,
        }

    def fn_check_oncall_h(tid, d, u):
        if type(d) is not dict or set(d) - {"rota_history"}:
            return u.inv(tid, "bad_shape")
        if d.get("rota_history") is None:
            return u.need(tid, ["rota_history"])
        raw = d["rota_history"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        mp = {}
        for item in raw.split("|"):
            t = item.strip()
            if "=" not in t:
                return u.inv(tid, "bad_input")
            k, v = t.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in mp or " " in k or not _is_uint(v) or int(v) > 50:
                return u.inv(tid, "bad_input")
            mp[k] = int(v)
        tot = sum(mp.values())
        if len(mp) < 2 or len(mp) > 20 or tot == 0:
            return u.inv(tid, "bad_input")
        lo, hi = min(mp.values()), max(mp.values())
        pick = min(k for k, v in mp.items() if v == lo)
        return {
            "task_id": tid,
            "status": "valid",
            "engineer_count": len(mp),
            "total_holidays": tot,
            "min_assigned": lo,
            "max_assigned": hi,
            "load_spread": hi - lo,
            "next_assignee": pick,
            "rota_balanced": (hi - lo) <= 1,
        }

    def fn_check_fair_ww(tid, d, u):
        if type(d) is not dict or set(d) - {"shifts_log"}:
            return u.inv(tid, "bad_shape")
        if d.get("shifts_log") is None:
            return u.need(tid, ["shifts_log"])
        raw = d["shifts_log"]
        if type(raw) is not str or not raw.strip() or len(raw) > 500:
            return u.inv(tid, "bad_input")
        ids = set()
        oc = uc = ev = 0
        for row in raw.split("|"):
            cols = [c.strip() for c in row.split(";")]
            if len(cols) != 3 or not cols[0] or cols[0] in ids:
                return u.inv(tid, "bad_input")
            mp = {}
            for c in cols[1:]:
                if "=" not in c:
                    return u.inv(tid, "bad_input")
                k, v = c.split("=", 1)
                mp[k.strip()] = v.strip().lower()
            if set(mp) != {"pt_offered", "ext"} or mp["pt_offered"] not in ("yes", "no") or mp["ext"] not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            ids.add(cols[0])
            if mp["pt_offered"] == "yes":
                oc += 1
            else:
                uc += 1
                if mp["ext"] == "yes":
                    ev += 1
        n = len(ids)
        if n < 1 or n > 30:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_shifts": n,
            "offered_pt_cnt": oc,
            "unoffered_cnt": uc,
            "ext_without_offer_cnt": ev,
            "offered_bps": u.div_he(oc * 10000, n),
            "fww_compliant": uc == 0 and ev == 0,
        }

    def fn_check_swap_elg(tid, d, u):
        if type(d) is not dict or set(d) - {"swap_spec"}:
            return u.inv(tid, "bad_shape")
        if d.get("swap_spec") is None:
            return u.need(tid, ["swap_spec"])
        raw = d["swap_spec"]
        if type(raw) is not str or not raw.strip() or len(raw) > 300:
            return u.inv(tid, "bad_input")
        mp = {}
        for item in raw.split(";"):
            t = item.strip()
            if "=" not in t:
                return u.inv(tid, "bad_input")
            k, v = t.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"req_skills", "target_skills", "target_wk_hrs", "shift_hrs", "rest_hrs"}:
            return u.inv(tid, "bad_input")
        rs = {x.strip().lower() for x in mp["req_skills"].split(",") if x.strip()}
        ts = {x.strip().lower() for x in mp["target_skills"].split(",") if x.strip()}
        if not rs or not ts or not all(_is_uint(mp[k]) for k in ("target_wk_hrs", "shift_hrs", "rest_hrs")):
            return u.inv(tid, "bad_input")
        wh, sh, rh = int(mp["target_wk_hrs"]), int(mp["shift_hrs"]), int(mp["rest_hrs"])
        if wh > 80 or sh < 1 or sh > 16 or rh > 72:
            return u.inv(tid, "bad_input")
        nw = wh + sh
        ot = nw <= 40
        rg = rh >= 10
        sm = rs.issubset(ts)
        return {
            "task_id": tid,
            "status": "valid",
            "new_wk_hrs": nw,
            "no_overtime": ot,
            "rest_gap_ok": rg,
            "skills_match": sm,
            "swap_approved": ot and rg and sm,
        }

    CHECK_FNS = {
        "hr-timecard-rounding-bias-audit": fn_check_tc_bias,
        "hr-timecard-timezone-dst-shift": fn_check_tc_dst,
        "hr-wfm-oncall-holiday-fairness": fn_check_oncall_h,
        "hr-wfm-predictive-right-to-hours": fn_check_fair_ww,
        "hr-wfm-shift-swap-eligibility": fn_check_swap_elg,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "corp_int": "onet-15967-analyze-corporate-intelligence-data-identify",
        "emp_data": "onet-18853-analyze-employment-data-prepare-required",
        "hr_docs": "onet-18863-maintain-update-human-resources-documents",
        "emp_evnt": "onet-18866-prepare-maintain-employment-records-events",
        "new_ori": "onet-18870-schedule-conduct-new-employee-orientations",
    }

    def fn_check_corp_int(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["signals"], 1, 50000)
        ok_s = u.int_in(d["verified"], 0, 50000)
        pri = u.int_in(d["high_prio"], 0, 50000)
        if any(v is None for v in (tot, ok_s, pri)) or ok_s > tot or pri > ok_s:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - ok_s
        bps = rhe(ok_s * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_signals": rem,
            "verified_bps": bps,
            "brief_ready": rem == 0,
        }

    def fn_check_emp_data(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        beg = u.int_in(d["headcount"], 1, 500000)
        out_n = u.int_in(d["exits_n"], 0, 500000)
        in_n = u.int_in(d["hires_n"], 0, 500000)
        if any(v is None for v in (beg, out_n, in_n)) or out_n > beg:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        end_n = beg + in_n - out_n
        bps = rhe(out_n * 10000, beg)
        return {
            "task_id": tid,
            "status": "valid",
            "ending_headcount": end_n,
            "attrition_bps": bps,
            "net_growth": in_n > out_n,
        }

    def fn_check_hr_docs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["policies"], 1, 10000)
        cur = u.int_in(d["updated"], 0, 10000)
        exp = u.int_in(d["expired"], 0, 10000)
        if any(v is None for v in (tot, cur, exp)) or cur + exp > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (cur + exp)
        bps = rhe(cur * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "due_for_review": rem,
            "current_bps": bps,
            "handbook_current": (exp == 0) and (rem == 0),
        }

    def fn_check_emp_evnt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["events"], 1, 50000)
        log = u.int_in(d["logged"], 0, 50000)
        lat = u.int_in(d["late_log"], 0, 50000)
        if any(v is None for v in (tot, log, lat)) or log > tot or lat > log:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - log
        bps = rhe((log - lat) * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_events": gap,
            "ontime_bps": bps,
            "records_clean": (gap == 0) and (lat == 0),
        }

    def fn_check_new_ori(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["new_hires"], 1, 10000)
        sch = u.int_in(d["scheduled"], 0, 10000)
        att = u.int_in(d["attended"], 0, 10000)
        if any(v is None for v in (tot, sch, att)) or sch > tot or att > sch:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - sch
        bps = rhe(att * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unscheduled_hires": gap,
            "attended_bps": bps,
            "cohort_onboarded": att == tot,
        }

    CHECK_FNS = {
        "onet-15967-analyze-corporate-intelligence-data-identify": fn_check_corp_int,
        "onet-18853-analyze-employment-data-prepare-required": fn_check_emp_data,
        "onet-18863-maintain-update-human-resources-documents": fn_check_hr_docs,
        "onet-18866-prepare-maintain-employment-records-events": fn_check_emp_evnt,
        "onet-18870-schedule-conduct-new-employee-orientations": fn_check_new_ori,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sel_crit": "onet-18874-evaluate-recruitment-selection-criteria-conforman",
        "app_qual": "onet-18876-review-evaluate-applicant-qualifications-eligibil",
        "trn_prog": "onet-20474-design-plan-organize-direct-orientation",
        "comp_adm": "onet-23985-develop-administer-compensation-programs-merit",
        "job_cls": "onet-3351-evaluate-job-positions-determining-classification",
    }

    def fn_check_sel_crit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        a_r = u.int_in(d["rate_a_bps"], 1, 10000)
        b_r = u.int_in(d["rate_b_bps"], 1, 10000)
        smp = u.int_in(d["sample_n"], 10, 100000)
        if any(v is None for v in (a_r, b_r, smp)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        mn = a_r if a_r < b_r else b_r
        mx = b_r if a_r < b_r else a_r
        bps = rhe(mn * 10000, mx)
        return {
            "task_id": tid,
            "status": "valid",
            "impact_ratio_bps": bps,
            "four_fifths_pass": bps >= 8000,
        }

    def fn_check_app_qual(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["applicants"], 1, 50000)
        lic = u.int_in(d["lic_valid"], 0, 50000)
        ok_q = u.int_in(d["qual_met"], 0, 50000)
        if any(v is None for v in (tot, lic, ok_q)) or lic > tot or ok_q > lic:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rej = tot - ok_q
        bps = rhe(ok_q * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "ineligible_count": rej,
            "eligible_bps": bps,
            "pool_has_candidates": ok_q > 0,
        }

    def fn_check_trn_prog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["enrolled"], 1, 50000)
        don = u.int_in(d["completed"], 0, 50000)
        pas = u.int_in(d["pass_quiz"], 0, 50000)
        if any(v is None for v in (tot, don, pas)) or don > tot or pas > don:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - don
        bps = rhe(pas * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "incomplete_count": rem,
            "certified_bps": bps,
            "target_met": bps >= 8500,
        }

    def fn_check_comp_adm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bdg = u.int_in(d["budget_usd"], 1000, 100000000)
        alc = u.int_in(d["alloc_usd"], 0, 100000000)
        cnt = u.int_in(d["eligible_n"], 1, 50000)
        if any(v is None for v in (bdg, alc, cnt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        lft = bdg - alc
        avg = rhe(alc, cnt)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_usd": lft,
            "avg_award_usd": avg,
            "within_pool": alc <= bdg,
        }

    def fn_check_job_cls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sal = u.int_in(d["sal_wk_cts"], 10000, 5000000)
        flr = u.int_in(d["flsa_floor"], 40000, 500000)
        dut = u.int_in(d["duties_ok"], 0, 1)
        if any(v is None for v in (sal, flr, dut)):
            return u.inv(tid, "bad_input")
        s_ok = sal >= flr
        return {
            "task_id": tid,
            "status": "valid",
            "salary_test_pass": s_ok,
            "flsa_exempt": s_ok and (dut == 1),
        }

    CHECK_FNS = {
        "onet-18874-evaluate-recruitment-selection-criteria-conforman": fn_check_sel_crit,
        "onet-18876-review-evaluate-applicant-qualifications-eligibil": fn_check_app_qual,
        "onet-20474-design-plan-organize-direct-orientation": fn_check_trn_prog,
        "onet-23985-develop-administer-compensation-programs-merit": fn_check_comp_adm,
        "onet-3351-evaluate-job-positions-determining-classification": fn_check_job_cls,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Cover letter prose vs structured resume JSON to unsupported-claim flags": "hr-resume-cover-letter-claims",
  "Leadership resume job blocks to max team size & budget ownership JSON": "hr-resume-management-span-parse",
  "Bilingual EN/ES/FR resume text to language-tagged section blocks JSON": "hr-resume-multilingual-cv-split",
  "R&D candidate CV patent section to USPTO/EP/WO number & status JSON": "hr-resume-patent-inventor-extract",
  "Candidate resume & cover letter URLs to typed link & domain-valid JSON": "hr-resume-portfolio-links-audit",
  "Raw clock punches vs rounded payroll hours to FLSA neutrality proof": "hr-timecard-rounding-bias-audit",
  "Overnight shift punches across Spring/Fall DST switch to exact paid hrs": "hr-timecard-timezone-dst-shift",
  "On-call engineering/clinical rotation history to balanced holiday rota": "hr-wfm-oncall-holiday-fairness",
  "Open shifts list + existing part-time staff to Fair Workweek offer log": "hr-wfm-predictive-right-to-hours",
  "Employee shift-swap request pairs to skill, OT & rest-gap approval": "hr-wfm-shift-swap-eligibility",
  "Analyze corporate intelligence data to identify trends, patterns": "onet-15967-analyze-corporate-intelligence-data-identify",
  "Analyze employment-related data and prepare required reports": "onet-18853-analyze-employment-data-prepare-required",
  "Maintain and update human resources documents": "onet-18863-maintain-update-human-resources-documents",
  "Prepare or maintain employment records related to events": "onet-18866-prepare-maintain-employment-records-events",
  "Schedule or conduct new employee orientations": "onet-18870-schedule-conduct-new-employee-orientations",
  "Evaluate recruitment or selection criteria to ensure conformance to professional, statistical": "onet-18874-evaluate-recruitment-selection-criteria-conforman",
  "Review and evaluate applicant qualifications or eligibility for specified licensing": "onet-18876-review-evaluate-applicant-qualifications-eligibil",
  "Design, plan, organize, or direct orientation and training programs for employees or customers": "onet-20474-design-plan-organize-direct-orientation",
  "Develop and administer compensation programs, such as merit or incentive pay": "onet-23985-develop-administer-compensation-programs-merit",
  "Evaluate job positions, determining classification, exempt or non-exempt status, and salary": "onet-3351-evaluate-job-positions-determining-classification"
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
