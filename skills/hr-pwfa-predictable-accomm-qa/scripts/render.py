#!/usr/bin/env python3
"""Deterministic renderer for hr-pwfa-predictable-accomm-qa."""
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
        raise ValueError("zero denominator")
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
  "hr-pwfa-predictable-accomm-qa": "hr-pwfa-predictable-accomm-qa",
  "hr-resume-blind-pii-redact": "hr-resume-blind-pii-redact",
  "hr-resume-cdl-dot-endorsements": "hr-resume-cdl-dot-endorsements",
  "hr-resume-clinical-license-parse": "hr-resume-clinical-license-parse",
  "hr-resume-concurrent-roles-flag": "hr-resume-concurrent-roles-flag",
  "hr-resume-finra-crd-extract": "hr-resume-finra-crd-extract",
  "hr-resume-internship-vs-ft-split": "hr-resume-internship-vs-ft-split",
  "hr-resume-language-cefr-map": "hr-resume-language-cefr-map",
  "hr-resume-legal-bar-admissions": "hr-resume-legal-bar-admissions",
  "hr-resume-linkedin-pdf-diff": "hr-resume-linkedin-pdf-diff",
  "hr-resume-rehire-ledger-match": "hr-resume-rehire-ledger-match",
  "hr-resume-sales-quota-extract": "hr-resume-sales-quota-extract",
  "hr-resume-security-clearance-parse": "hr-resume-security-clearance-parse",
  "hr-resume-shift-pref-extract": "hr-resume-shift-pref-extract",
  "hr-resume-skill-recency-matrix": "hr-resume-skill-recency-matrix",
  "hr-screen-recruiter-req-load": "hr-screen-recruiter-req-load",
  "hr-screen-rehire-cooldown-check": "hr-screen-rehire-cooldown-check",
  "hr-screen-shift-coverage-match": "hr-screen-shift-coverage-match",
  "hr-sec125-pretax-taxability-qa": "hr-sec125-pretax-taxability-qa",
  "hr-sep-401k-forceout-cashout-tier": "hr-sep-401k-forceout-cashout-tier"
}
REQ_FIELDS = {
  "hr-pwfa-predictable-accomm-qa": [
    "accommodation",
    "requires_medical_docs",
    "response_days"
  ],
  "hr-resume-blind-pii-redact": [
    "candidate_name",
    "resume_text"
  ],
  "hr-resume-cdl-dot-endorsements": [
    "cdl_class",
    "endorsements",
    "med_card_expiry",
    "safe_driving_years"
  ],
  "hr-resume-clinical-license-parse": [
    "license_type",
    "license_number",
    "state",
    "compact",
    "bls_expiry",
    "acls_expiry",
    "pals_expiry"
  ],
  "hr-resume-concurrent-roles-flag": [
    "positions"
  ],
  "hr-resume-finra-crd-extract": [
    "text",
    "crd",
    "series_csv"
  ],
  "hr-resume-internship-vs-ft-split": [
    "text",
    "roles_csv"
  ],
  "hr-resume-language-cefr-map": [
    "text",
    "languages_csv"
  ],
  "hr-resume-legal-bar-admissions": [
    "text",
    "admissions_csv"
  ],
  "hr-resume-linkedin-pdf-diff": [
    "text",
    "resume_csv",
    "linkedin_csv"
  ],
  "hr-resume-rehire-ledger-match": [
    "separations_csv"
  ],
  "hr-resume-sales-quota-extract": [
    "text"
  ],
  "hr-resume-security-clearance-parse": [
    "text"
  ],
  "hr-resume-shift-pref-extract": [
    "text"
  ],
  "hr-resume-skill-recency-matrix": [
    "roles",
    "skills"
  ],
  "hr-screen-recruiter-req-load": [
    "reqs",
    "caps"
  ],
  "hr-screen-rehire-cooldown-check": [
    "applicant_id",
    "separation_date",
    "separation_code",
    "application_date"
  ],
  "hr-screen-shift-coverage-match": [
    "cands",
    "shift"
  ],
  "hr-sec125-pretax-taxability-qa": [
    "codes"
  ],
  "hr-sep-401k-forceout-cashout-tier": [
    "participants"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-pwfa-predictable-accomm-qa": [
    "accommodation",
    "requires_medical_docs",
    "response_days"
  ],
  "hr-resume-blind-pii-redact": [
    "candidate_name",
    "resume_text"
  ],
  "hr-resume-cdl-dot-endorsements": [
    "cdl_class",
    "endorsements",
    "med_card_expiry",
    "safe_driving_years"
  ],
  "hr-resume-clinical-license-parse": [
    "acls_expiry",
    "bls_expiry",
    "compact",
    "license_number",
    "license_type",
    "pals_expiry",
    "resume_id",
    "state"
  ],
  "hr-resume-concurrent-roles-flag": [
    "positions"
  ],
  "hr-resume-finra-crd-extract": [
    "crd",
    "designations_csv",
    "registrations_csv",
    "series_csv",
    "text"
  ],
  "hr-resume-internship-vs-ft-split": [
    "roles_csv",
    "text"
  ],
  "hr-resume-language-cefr-map": [
    "languages_csv",
    "text"
  ],
  "hr-resume-legal-bar-admissions": [
    "admissions_csv",
    "clerkships_csv",
    "text"
  ],
  "hr-resume-linkedin-pdf-diff": [
    "linkedin_csv",
    "resume_csv",
    "text"
  ],
  "hr-resume-rehire-ledger-match": [
    "applicants",
    "applicants_csv",
    "separations_csv"
  ],
  "hr-resume-sales-quota-extract": [
    "text"
  ],
  "hr-resume-security-clearance-parse": [
    "text"
  ],
  "hr-resume-shift-pref-extract": [
    "text"
  ],
  "hr-resume-skill-recency-matrix": [
    "roles",
    "skills"
  ],
  "hr-screen-recruiter-req-load": [
    "caps",
    "reqs",
    "reqs_csv"
  ],
  "hr-screen-rehire-cooldown-check": [
    "applicant_id",
    "application_date",
    "separation_code",
    "separation_date"
  ],
  "hr-screen-shift-coverage-match": [
    "cands",
    "shift"
  ],
  "hr-sec125-pretax-taxability-qa": [
    "codes",
    "codes_csv"
  ],
  "hr-sep-401k-forceout-cashout-tier": [
    "participants",
    "participants_csv"
  ]
}.items()}
CSV_MODES = {
  "hr-resume-rehire-ledger-match": [
    "applicants",
    "applicants_csv"
  ],
  "hr-screen-recruiter-req-load": [
    "reqs",
    "reqs_csv"
  ],
  "hr-sec125-pretax-taxability-qa": [
    "codes",
    "codes_csv"
  ],
  "hr-sep-401k-forceout-cashout-tier": [
    "participants",
    "participants_csv"
  ]
}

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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_pwfa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("accommodation", "requires_medical_docs", "response_days")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        acc = d["accommodation"]
        if not isinstance(acc, str) or acc not in ("water", "restroom", "sitting_standing", "food_drink_breaks"):
            return u.inv(tid, "bad_value")
        rmd = d["requires_medical_docs"]
        if not isinstance(rmd, bool):
            return u.inv(tid, "bad_value")
        if rmd:
            return u.inv(tid, "doc_gate_forbidden")
        days = u.int_in(d["response_days"], 1, 30)
        if days is None:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "auto_grant": True, "documentation_required": False, "assessment": "predictable", "sla_days": days, "within_sla": days <= 5}

    def fn_render_blind(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("candidate_name", "resume_text")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        name = d["candidate_name"]
        if not isinstance(name, str) or not name or len(name) > 80:
            return u.inv(tid, "bad_value")
        text = d["resume_text"]
        if not isinstance(text, str) or not text or len(text) > 4000:
            return u.inv(tid, "bad_value")
        import re
        name_pats = [re.compile(r"\b" + re.escape(tok) + r"\b", re.IGNORECASE) for tok in sorted({name.strip(), *(t.strip(".,;:") for t in name.split() if len(t.strip(".,;:")) >= 2)}, key=len, reverse=True) if tok]
        pii_pats = [
            re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
            re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE),
            re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
            re.compile(r"(?:\+1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}"),
        ] + name_pats
        def _scrub(s: str) -> str:
            out = s
            for pat in pii_pats:
                out = pat.sub("[REDACTED]", out)
            return " ".join(out.split())
        skills = []
        roles = []
        for raw in text.splitlines():
            line = raw.strip()
            low = line.lower()
            if low.startswith("skills:"):
                for part in line.split(":", 1)[1].split(","):
                    item = _scrub(part.strip())
                    if item and item != "[REDACTED]" and item not in skills:
                        skills.append(item)
            elif line.startswith("- ") or line.startswith("• "):
                item = _scrub(line[2:].strip())
                if item:
                    roles.append(item)
        residue = sum(len(pat.findall(s)) for s in (skills + roles) for pat in pii_pats)
        return {"task_id": tid, "status": "valid", "skills": skills, "role_bullets": roles, "pii_redacted": residue == 0, "pii_residue": residue}

    def fn_render_cdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("cdl_class", "endorsements", "med_card_expiry", "safe_driving_years")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cls = d["cdl_class"]
        if not isinstance(cls, str) or cls not in ("A", "B", "C"):
            return u.inv(tid, "bad_value")
        ends = d["endorsements"]
        if not isinstance(ends, list):
            return u.inv(tid, "bad_value")
        allow = ("H", "N", "T", "P", "S", "X")
        for item in ends:
            if not isinstance(item, str) or item not in allow:
                return u.inv(tid, "bad_value")
        med_raw = d["med_card_expiry"]
        if not isinstance(med_raw, str):
            return u.inv(tid, "bad_value")
        med = u.parse_date(med_raw)
        if med is None:
            return u.inv(tid, "bad_value")
        years = d["safe_driving_years"]
        if not isinstance(years, str) or not years or len(years) > 40:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "cdl_class": cls, "endorsements": sorted(set(ends)), "med_card_expiry": med.isoformat(), "safe_driving_years": years, "dot_med_card_valid": True}

    def fn_render_clin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("license_type", "license_number", "state", "compact", "bls_expiry", "acls_expiry", "pals_expiry")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        lt = d["license_type"]
        if not isinstance(lt, str) or lt not in ("RN", "LPN", "NP", "PT"):
            return u.inv(tid, "bad_value")
        num = d["license_number"]
        if not isinstance(num, str) or not num or len(num) > 40:
            return u.inv(tid, "bad_value")
        state = d["state"]
        states = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"}
        if not isinstance(state, str) or state not in states:
            return u.inv(tid, "bad_value")
        compact = d["compact"]
        if not isinstance(compact, bool):
            return u.inv(tid, "bad_value")
        out_dates = []
        for key in ("bls_expiry", "acls_expiry", "pals_expiry"):
            raw = d[key]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            parsed = u.parse_date(raw)
            if parsed is None:
                return u.inv(tid, "bad_value")
            out_dates.append(parsed.isoformat())
        return {"task_id": tid, "status": "valid", "license_type": lt, "license_number": num, "state": state, "compact": compact, "expiries": {"BLS": out_dates[0], "ACLS": out_dates[1], "PALS": out_dates[2]}}

    def fn_render_overlap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("positions",)
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        positions = d["positions"]
        if not isinstance(positions, list) or not positions or len(positions) > 20:
            return u.inv(tid, "bad_value")
        spans = []
        for row in positions:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_value")
            title = row.get("title")
            start_raw = row.get("start")
            end_raw = row.get("end")
            if not isinstance(title, str) or not title or len(title) > 80:
                return u.inv(tid, "bad_value")
            if not isinstance(start_raw, str) or not isinstance(end_raw, str):
                return u.inv(tid, "bad_value")
            start = u.parse_date(start_raw)
            end = u.parse_date(end_raw)
            if start is None or end is None or end <= start:
                return u.inv(tid, "bad_value")
            low = title.lower()
            excluded = False
            for word in ("part-time", "part time", "parttime", "advisory", "advisor", "board"):
                if word in low:
                    excluded = True
            if not excluded:
                spans.append((start, end))
        count = 0
        total = len(spans)
        for i in range(total):
            for j in range(i + 1, total):
                if spans[i][0] < spans[j][1] and spans[j][0] < spans[i][1]:
                    count += 1
        return {"task_id": tid, "status": "valid", "full_time_roles": total, "overlap_count": count, "has_overlap": count > 0}

    RENDER_FNS = {
        "hr-pwfa-predictable-accomm-qa": fn_render_pwfa,
        "hr-resume-blind-pii-redact": fn_render_blind,
        "hr-resume-cdl-dot-endorsements": fn_render_cdl,
        "hr-resume-clinical-license-parse": fn_render_clin,
        "hr-resume-concurrent-roles-flag": fn_render_overlap,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_finra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "crd", "series_csv", "designations_csv", "registrations_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("text", "crd", "series_csv") if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        text, crd, sc = d["text"], d["crd"], d["series_csv"]
        if not isinstance(text, str) or not text:
            return u.inv(tid, "bad_input")
        if not isinstance(crd, str) or not (1 <= len(crd) <= 7) or any(c < "0" or c > "9" for c in crd) or crd not in text:
            return u.inv(tid, "bad_input")
        if not isinstance(sc, str) or not sc:
            return u.inv(tid, "bad_input")
        found = []
        for part in sc.split(","):
            p = part.strip()
            if p not in ("7", "24", "63", "66") or p in found or p not in text:
                return u.inv(tid, "bad_input")
            found.append(p)
        series = [x for x in ("7", "24", "63", "66") if x in found]
        desig = []
        dc = d.get("designations_csv")
        if dc is not None:
            if not isinstance(dc, str):
                return u.inv(tid, "bad_input")
            for part in dc.split(","):
                p = part.strip()
                if p == "":
                    continue
                if p not in ("CFA", "CFP", "FRM") or p not in text:
                    return u.inv(tid, "bad_input")
                if p not in desig:
                    desig.append(p)
        desig = [x for x in ("CFA", "CFP", "FRM") if x in desig]
        regs = []
        rc = d.get("registrations_csv")
        if rc is not None:
            if not isinstance(rc, str):
                return u.inv(tid, "bad_input")
            for part in rc.split(","):
                p = part.strip()
                if p == "":
                    continue
                bits = p.split(":")
                if len(bits) != 2:
                    return u.inv(tid, "bad_input")
                st, stt = bits[0].strip(), bits[1].strip()
                if len(st) != 2 or st != st.upper() or not st.isascii() or not st.isalpha() or stt not in ("active", "inactive"):
                    return u.inv(tid, "bad_input")
                import re
                if st not in text or re.search(r"\b" + re.escape(stt) + r"\b", text) is None or any(r["state"] == st for r in regs):
                    return u.inv(tid, "bad_input")
                regs.append({"state": st, "status": stt})
        regs.sort(key=lambda r: r["state"])
        return {"task_id": tid, "status": "valid", "crd": crd, "series": series,
                "designations": desig, "registrations": regs, "grounded": True}

    def fn_render_intern(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "roles_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("text", "roles_csv") if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        text, rc = d["text"], d["roles_csv"]
        if not isinstance(text, str) or not text or not isinstance(rc, str) or not rc:
            return u.inv(tid, "bad_input")
        def pm(s):
            if not isinstance(s, str) or len(s) != 7 or s[4] != "-":
                return None
            for c in s[:4] + s[5:]:
                if c < "0" or c > "9":
                    return None
            p = u.parse_date(s + "-01")
            return None if p is None else (p.year, p.month)
        im = 0
        fm = 0
        ic = 0
        fc = 0
        for entry in rc.split(";"):
            parts = entry.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            kind, st, en = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if kind not in ("internship", "coop", "fellowship", "fulltime"):
                return u.inv(tid, "bad_input")
            if kind not in text or st not in text or en not in text:
                return u.inv(tid, "bad_input")
            a = pm(st)
            b = pm(en)
            if a is None or b is None or b < a:
                return u.inv(tid, "bad_input")
            months = (b[0] - a[0]) * 12 + (b[1] - a[1]) + 1
            if kind == "fulltime":
                fm += months
                fc += 1
            else:
                im += months
                ic += 1
        return {"task_id": tid, "status": "valid",
                "buckets": [{"bucket": "internship", "months": im, "roles": ic},
                            {"bucket": "fulltime", "months": fm, "roles": fc}],
                "total_months": im + fm, "grounded": True}

    def fn_render_lang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "languages_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("text", "languages_csv") if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        text, lc = d["text"], d["languages_csv"]
        if not isinstance(text, str) or not text or not isinstance(lc, str) or not lc:
            return u.inv(tid, "bad_input")
        lmap = {"spanish": "es", "french": "fr", "german": "de", "mandarin": "zh",
                "english": "en", "portuguese": "pt", "arabic": "ar", "japanese": "ja",
                "hindi": "hi", "italian": "it", "korean": "ko", "russian": "ru"}
        cmap = {"native": "C2", "fluent": "C1", "conversational": "B1"}
        out = []
        seen = []
        for entry in lc.split(";"):
            parts = entry.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            lang = parts[0].strip()
            cue = parts[1].strip()
            quote = parts[2]
            if lang not in lmap or cue not in cmap or not quote or quote not in text:
                return u.inv(tid, "bad_input")
            code = lmap[lang]
            if code in seen:
                return u.inv(tid, "bad_input")
            seen.append(code)
            out.append({"iso639_1": code, "cefr": cmap[cue], "cue": cue, "quote": quote})
        out.sort(key=lambda x: x["iso639_1"])
        return {"task_id": tid, "status": "valid", "languages": out}

    def fn_render_bar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "admissions_csv", "clerkships_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("text", "admissions_csv") if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        text, ac = d["text"], d["admissions_csv"]
        if not isinstance(text, str) or not text or not isinstance(ac, str) or not ac:
            return u.inv(tid, "bad_input")
        states = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
        def pm(s):
            if not isinstance(s, str) or len(s) != 7 or s[4] != "-":
                return None
            for c in s[:4] + s[5:]:
                if c < "0" or c > "9":
                    return None
            p = u.parse_date(s + "-01")
            return None if p is None else (p.year, p.month)
        adm = []
        for entry in ac.split(";"):
            parts = entry.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            st, ys, label = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if st not in states or label not in ("active", "inactive"):
                return u.inv(tid, "bad_input")
            if len(ys) != 4 or any(c < "0" or c > "9" for c in ys):
                return u.inv(tid, "bad_input")
            yr = int(ys)
            import re
            if yr < 1900 or yr > 2100 or st not in text or ys not in text or re.search(r"\b" + re.escape(label) + r"\b", text) is None:
                return u.inv(tid, "bad_input")
            if any(a["state"] == st for a in adm):
                return u.inv(tid, "bad_input")
            adm.append({"state": st, "year": yr, "status": label})
        adm.sort(key=lambda x: x["state"])
        clk = []
        cc = d.get("clerkships_csv")
        if cc is not None:
            if not isinstance(cc, str):
                return u.inv(tid, "bad_input")
            if cc.strip():
                for entry in cc.split(";"):
                    parts = entry.split("|")
                    if len(parts) != 3:
                        return u.inv(tid, "bad_input")
                    court, st, en = parts[0].strip(), parts[1].strip(), parts[2].strip()
                    if len(court) < 2 or len(court) > 12 or any(not ("A" <= c <= "Z" or "0" <= c <= "9") for c in court):
                        return u.inv(tid, "bad_input")
                    if court not in text or st not in text or en not in text:
                        return u.inv(tid, "bad_input")
                    a, b = pm(st), pm(en)
                    if a is None or b is None or b < a:
                        return u.inv(tid, "bad_input")
                    clk.append({"court": court, "start": st, "end": en})
                clk.sort(key=lambda x: (x["court"], x["start"]))
        return {"task_id": tid, "status": "valid", "admissions": adm,
                "clerkships": clk, "grounded": True}

    def fn_render_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "resume_csv", "linkedin_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("text", "resume_csv", "linkedin_csv") if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        text, rcsv, lcsv = d["text"], d["resume_csv"], d["linkedin_csv"]
        if not isinstance(text, str) or not text:
            return u.inv(tid, "bad_input")
        def pm(s):
            if not isinstance(s, str) or len(s) != 7 or s[4] != "-":
                return None
            for c in s[:4] + s[5:]:
                if c < "0" or c > "9":
                    return None
            p = u.parse_date(s + "-01")
            return None if p is None else (p.year, p.month)
        def parse(s):
            if not isinstance(s, str) or not s.strip():
                return None
            out = []
            seen = []
            for entry in s.split(";"):
                parts = entry.split("|")
                if len(parts) != 4:
                    return None
                emp, title, st, en = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip()
                if not emp or not title or len(emp) > 60 or len(title) > 80 or emp in seen:
                    return None
                a, b = pm(st), pm(en)
                if a is None or b is None or b < a:
                    return None
                seen.append(emp)
                out.append({"employer": emp, "title": title, "start": st, "end": en})
            return out
        rlist, llist = parse(rcsv), parse(lcsv)
        if rlist is None or llist is None or len(rlist) != len(llist):
            return u.inv(tid, "bad_input")
        rm = {x["employer"]: x for x in rlist}
        lm = {x["employer"]: x for x in llist}
        if len(rm) != len(rlist) or len(lm) != len(llist):
            return u.inv(tid, "bad_input")
        for emp in rm:
            if emp not in lm:
                return u.inv(tid, "bad_input")
        diffs = []
        for emp in sorted(rm):
            for field in ("title", "start", "end"):
                if rm[emp][field] != lm[emp][field]:
                    diffs.append({"employer": emp, "field": field,
                                  "resume": rm[emp][field], "linkedin": lm[emp][field]})
        return {"task_id": tid, "status": "valid", "diff_count": len(diffs), "diffs": diffs}

    RENDER_FNS = {
        "hr-resume-finra-crd-extract": fn_render_finra,
        "hr-resume-internship-vs-ft-split": fn_render_intern,
        "hr-resume-language-cefr-map": fn_render_lang,
        "hr-resume-legal-bar-admissions": fn_render_bar,
        "hr-resume-linkedin-pdf-diff": fn_render_diff,
    }
    return RENDER_FNS


def _init_b2():
    T1 = "hr-resume-rehire-ledger-match"

    T2 = "hr-resume-sales-quota-extract"

    T3 = "hr-resume-security-clearance-parse"

    T4 = "hr-resume-shift-pref-extract"

    T5 = "hr-resume-skill-recency-matrix"

    def fn_render_rehire(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            raw = d.get("separations_csv")
            if not isinstance(raw, str) or not raw.strip():
                if raw is None or isinstance(raw, str):
                    return u.need(tid, ["separations_csv"])
                return u.inv(tid, "bad_type")
            if "applicants" in d and d.get("applicants") is not None and not (isinstance(d["applicants"], str) and not d["applicants"].strip()):
                source = d["applicants"]
                csv_mode = False
            elif "applicants_csv" in d and d.get("applicants_csv") is not None and not (isinstance(d["applicants_csv"], str) and not d["applicants_csv"].strip()):
                source = d["applicants_csv"]
                csv_mode = True
            else:
                return u.need(tid, ["applicants"])
            rows = u.parse_csv(raw, ("name", "email", "ssn_last4_hash", "rehire_eligible"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            sep = []
            for row in rows:
                if len(row) != 4:
                    return u.inv(tid, "bad_csv")
                n = " ".join(row[0].strip().lower().split())
                e = row[1].strip().lower()
                h = row[2].strip().lower()
                elig = u.csv_bool(row[3].strip())
                if not n or not e or not h or elig is None:
                    return u.inv(tid, "bad_csv")
                sep.append((n, e, h, elig))
            apps = []
            if not csv_mode:
                if not isinstance(source, list):
                    return u.inv(tid, "bad_type")
                for a in source:
                    if not isinstance(a, dict):
                        return u.inv(tid, "bad_applicant")
                    nm, em, hs = a.get("name"), a.get("email"), a.get("ssn_last4_hash")
                    if not (isinstance(nm, str) and isinstance(em, str) and isinstance(hs, str)):
                        return u.inv(tid, "bad_applicant")
                    if not nm.strip() or not em.strip() or not hs.strip():
                        return u.inv(tid, "bad_applicant")
                    apps.append((nm, em, hs))
            else:
                if not isinstance(source, str):
                    return u.inv(tid, "bad_type")
                rows = u.parse_csv(source, ("name", "email", "ssn_last4_hash"), max_rows=50)
                if rows is None:
                    return u.inv(tid, "bad_csv")
                for row in rows:
                    if len(row) != 3:
                        return u.inv(tid, "bad_csv")
                    if not row[0].strip() or not row[1].strip() or not row[2].strip():
                        return u.inv(tid, "bad_csv")
                    apps.append((row[0], row[1], row[2]))
            matches = []
            for nm, em, hs in apps:
                n = " ".join(nm.strip().lower().split())
                e = em.strip().lower()
                h = hs.strip().lower()
                found = None
                for sn, se, sh, sel in sep:
                    if e == se:
                        found = sel
                        break
                if found is None:
                    for sn, se, sh, sel in sep:
                        if n == sn and h == sh:
                            found = sel
                            break
                matched = found is not None
                inelig = bool(matched and found is False)
                matches.append({"email": e, "matched": matched, "rehire_eligible": found if matched else None, "ineligible": inelig})
            count = 0
            for m in matches:
                if m["ineligible"]:
                    count += 1
            return {"task_id": tid, "status": "valid", "matches": matches, "ineligible_count": count}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_sales(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            t = d.get("text")
            if t is None or (isinstance(t, str) and not t.strip()):
                if t is None or isinstance(t, str):
                    return u.need(tid, ["text"])
                return u.inv(tid, "bad_type")
            if not isinstance(t, str):
                return u.inv(tid, "bad_type")
            import re
            mq = re.search(r"(?i)\$([0-9][0-9,]*)\s+(?:annual\s+)?quota", t)
            if not mq:
                mq = re.search(r"(?i)quota[^0-9$]{0,15}\$([0-9][0-9,]*)", t)
            mp = re.search(r"(?i)(\d{1,3})\s*%\s*(?:of\s+)?quota", t)
            if not mp:
                mp = re.search(r"(?i)attainment[^0-9]{0,15}(\d{1,3})\s*%", t)
            ma = re.search(r"(?i)acv[^0-9$]{0,10}\$([0-9][0-9,]*)", t)
            mb = re.search(r"(?i)president(?:'s|s)?\s*club[^0-9]{0,20}((?:\d{4}[^a-z]{0,4})+)", t)
            if not (mq and mp and ma and mb):
                return u.inv(tid, "not_grounded")
            qs = mq.group(1).replace(",", "")
            as_ = ma.group(1).replace(",", "")
            if len(qs) > 12 or len(as_) > 12:
                return u.inv(tid, "bad_amount")
            years = []
            for y in re.findall(r"\d{4}", mb.group(1)):
                yi = u.int_in(int(y), 1900, 2100)
                if yi is None:
                    return u.inv(tid, "bad_year")
                if yi not in years:
                    years.append(yi)
            if not years:
                return u.inv(tid, "not_grounded")
            pct = u.int_in(int(mp.group(1)), 0, 1000)
            if pct is None:
                return u.inv(tid, "bad_pct")
            years.sort()
            return {"task_id": tid, "status": "valid", "quota_cents": int(qs) * 100, "attainment_pct": pct, "acv_cents": int(as_) * 100, "presidents_club_years": years}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_clearance(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            t = d.get("text")
            if t is None or (isinstance(t, str) and not t.strip()):
                if t is None or isinstance(t, str):
                    return u.need(tid, ["text"])
                return u.inv(tid, "bad_type")
            if not isinstance(t, str):
                return u.inv(tid, "bad_type")
            import re
            if re.search(r"(?i)ts\s*[/-]\s*sci|top\s+secret\s*[/-]\s*sci", t):
                clr = "TS_SCI"
            elif re.search(r"(?i)\btop\s+secret\b|\bts\b", t):
                clr = "TS"
            elif re.search(r"(?i)\bsecret\b", t):
                clr = "SECRET"
            elif re.search(r"(?i)\bconfidential\b", t):
                clr = "CONFIDENTIAL"
            else:
                return u.inv(tid, "not_grounded")
            if re.search(r"(?i)\bfs\b|full\s+scope", t):
                poly = "FS"
            elif re.search(r"(?i)\bci\b|counterintelligence", t):
                poly = "CI"
            else:
                return u.inv(tid, "not_grounded")
            md = re.search(r"(?i)(?:pr|reinvest\w*|investigation|last\s+pr)[^0-9]{0,25}(\d{4}-\d{2}-\d{2})", t)
            if not md:
                md = re.search(r"(\d{4}-\d{2}-\d{2})", t)
            if not md:
                return u.inv(tid, "not_grounded")
            dt = u.parse_date(md.group(1))
            if dt is None:
                return u.inv(tid, "bad_date")
            return {"task_id": tid, "status": "valid", "clearance": clr, "poly": poly, "reinvest_date": dt.isoformat()}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_shift(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            t = d.get("text")
            if t is None or (isinstance(t, str) and not t.strip()):
                if t is None or isinstance(t, str):
                    return u.need(tid, ["text"])
                return u.inv(tid, "bad_type")
            if not isinstance(t, str):
                return u.inv(tid, "bad_type")
            import re
            md = re.search(r"(?i)(?:start(?:\s+date)?|available(?:\s+date)?)\s*[:=]\s*(\d{4}-\d{2}-\d{2})", t)
            if not md:
                return u.inv(tid, "not_grounded")
            dt = u.parse_date(md.group(1))
            if dt is None:
                return u.inv(tid, "bad_date")
            wins = []
            for label in ("weekday", "weekend"):
                mw = re.search(r"(?i)" + label + r"s?\s*[:=]\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", t)
                if not mw:
                    return u.inv(tid, "not_grounded")
                a, b = mw.group(1), mw.group(2)
                if not re.fullmatch(r"\d{2}:\d{2}", a) or not re.fullmatch(r"\d{2}:\d{2}", b):
                    return u.inv(tid, "bad_time")
                ah, am = int(a[:2]), int(a[3:])
                bh, bm = int(b[:2]), int(b[3:])
                if not (0 <= ah <= 23 and 0 <= am <= 59 and 0 <= bh <= 23 and 0 <= bm <= 59):
                    return u.inv(tid, "bad_time")
                if ah * 60 + am >= bh * 60 + bm:
                    return u.inv(tid, "bad_time")
                wins.append(a + "-" + b)
            mh = re.search(r"(?i)(?:max(?:imum)?\s+)?hours(?:\s*/\s*week|\s+per\s+week)?\s*[:=]\s*(\d{1,3})", t)
            if not mh:
                return u.inv(tid, "not_grounded")
            hrs = u.int_in(int(mh.group(1)), 1, 80)
            if hrs is None:
                return u.inv(tid, "bad_hours")
            mt = re.search(r"(?i)transit\s*[:=]\s*([^\n.]+)", t)
            if not mt:
                return u.inv(tid, "not_grounded")
            att = mt.group(1).strip()
            if not att or att not in t:
                return u.inv(tid, "not_grounded")
            return {"task_id": tid, "status": "valid", "start_date": dt.isoformat(), "weekday_window": wins[0], "weekend_window": wins[1], "max_hours_per_week": hrs, "transit_attestation": att}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_skill(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = []
            if d.get("roles") is None:
                missing.append("roles")
            if d.get("skills") is None:
                missing.append("skills")
            if missing:
                return u.need(tid, missing)
            roles = d.get("roles")
            targets = d.get("skills")
            if not isinstance(roles, list) or not isinstance(targets, list):
                return u.inv(tid, "bad_type")
            import re
            parsed = []
            for r in roles:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_role")
                st, en, sk = r.get("start"), r.get("end"), r.get("skills")
                if not (isinstance(st, str) and isinstance(en, str) and isinstance(sk, list)):
                    return u.inv(tid, "bad_role")
                if not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", st) or not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", en):
                    return u.inv(tid, "bad_role")
                if en < st or not sk:
                    return u.inv(tid, "bad_role")
                for s in sk:
                    if not isinstance(s, str) or not s.strip():
                        return u.inv(tid, "bad_role")
                sy, sm, ey, em = int(st[:4]), int(st[5:7]), int(en[:4]), int(en[5:7])
                if not (1900 <= sy <= 2100 and 1900 <= ey <= 2100):
                    return u.inv(tid, "bad_role")
                nset = set()
                for s in sk:
                    nset.add(s.strip().lower())
                parsed.append((ey, (ey - sy) * 12 + (em - sm) + 1, nset))
            matrix = {}
            for target in targets:
                if not isinstance(target, str) or not target.strip():
                    return u.inv(tid, "bad_skill")
                key = target.strip()
                nk = key.lower()
                total = 0
                last = None
                for ey, months, nset in parsed:
                    if nk in nset:
                        total += months
                        if last is None or ey > last:
                            last = ey
                matrix[key] = {"last_year": last, "active_months": total}
            return {"task_id": tid, "status": "valid", "matrix": matrix}
        except Exception:
            return u.inv(tid, "bad_input")

    RENDER_FNS = {
        T1: fn_render_rehire,
        T2: fn_render_sales,
        T3: fn_render_clearance,
        T4: fn_render_shift,
        T5: fn_render_skill,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_req_load(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        hj = "reqs" in d and d.get("reqs") is not None
        hc = "reqs_csv" in d and d.get("reqs_csv") is not None
        miss = []
        if not hj and not hc:
            miss.append("reqs")
        if "caps" not in d or d.get("caps") is None:
            miss.append("caps")
        if miss:
            return u.need(tid, miss)
        rc = d.get("caps")
        if not isinstance(rc, dict) or not rc:
            return u.inv(tid, "bad_caps")
        caps = {}
        for k, v in rc.items():
            kk = u.str_id(k)
            vv = u.int_in(v, 1, 100000)
            if kk is None or vv is None or kk in caps:
                return u.inv(tid, "bad_caps")
            caps[kk] = vv
        rows = []
        if hc:
            if not isinstance(d.get("reqs_csv"), str):
                return u.inv(tid, "bad_req")
            p = u.parse_csv(d.get("reqs_csv"), ("req_id", "recruiter", "weight"), max_rows=50)
            if p is None or not p:
                return u.inv(tid, "bad_req")
            for row in p:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_req")
                rid, rec, w = u.str_id(row[0]), u.str_id(row[1]), u.csv_int(row[2], 1, 100)
                if rid is None or rec is None or w is None:
                    return u.inv(tid, "bad_req")
                rows.append((rid, rec, w))
        else:
            raw = d.get("reqs")
            if not isinstance(raw, (list, tuple)) or not raw:
                return u.inv(tid, "bad_req")
            for row in raw:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_req")
                rid, rec, wt = u.str_id(row[0]), u.str_id(row[1]), row[2]
                if isinstance(wt, bool):
                    w = None
                elif isinstance(wt, int):
                    w = u.int_in(wt, 1, 100)
                elif isinstance(wt, str):
                    w = u.csv_int(wt, 1, 100)
                else:
                    w = None
                if rid is None or rec is None or w is None:
                    return u.inv(tid, "bad_req")
                rows.append((rid, rec, w))
        seen = set()
        initial = {k: 0 for k in caps}
        for rid, rec, w in rows:
            if rid in seen or rec not in caps:
                return u.inv(tid, "bad_req")
            seen.add(rid)
            initial[rec] += w
        overloaded = any(initial[k] > caps[k] for k in caps)
        final = {k: 0 for k in caps}
        plan = {}
        for rid, _, w in sorted(rows, key=lambda x: (-x[2], x[0])):
            best, best_rem = None, -1
            for r in sorted(caps):
                if final[r] + w <= caps[r]:
                    rem = caps[r] - final[r]
                    if rem > best_rem:
                        best, best_rem = r, rem
            if best is None:
                return u.inv(tid, "unassignable")
            final[best] += w
            plan[rid] = best
        return {
            "task_id": tid, "status": "valid", "overloaded": overloaded,
            "loads": {k: final[k] for k in sorted(final)},
            "plan": {k: plan[k] for k in sorted(plan)},
            "total_weight": sum(w for _, _, w in rows),
        }

    def fn_render_rehire(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("applicant_id", "separation_date", "separation_code", "application_date")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("applicant_id")) is None:
            return u.inv(tid, "bad_id")
        sep = u.parse_date(d.get("separation_date"))
        app = u.parse_date(d.get("application_date"))
        if sep is None or app is None or app < sep:
            return u.inv(tid, "bad_date")
        code = d.get("separation_code")
        if not isinstance(code, str) or code not in ("FOR_CAUSE", "VOLUNTARY_90", "VOLUNTARY_180"):
            return u.inv(tid, "bad_code")
        elapsed = (app - sep).days
        if code == "FOR_CAUSE":
            verdict, wait, rem = "permanent_block", 0, 0
        else:
            wait = 90 if code == "VOLUNTARY_90" else 180
            rem = max(0, wait - elapsed)
            verdict = "eligible" if elapsed >= wait else "within_cooldown"
        return {
            "task_id": tid, "status": "valid", "verdict": verdict,
            "days_elapsed": elapsed, "wait_days": wait, "remaining_days": rem,
        }

    def fn_render_shift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("cands", "shift") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        days = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        def ptm(s):
            if not isinstance(s, str) or len(s) != 5 or s[2] != ":":
                return None
            for ch in s[:2] + s[3:]:
                if ch not in "0123456789":
                    return None
            h, m = int(s[:2]), int(s[3:])
            if h > 23 or m > 59:
                return None
            return h * 60 + m
        def merge(iv):
            out = []
            for s, e in sorted(iv):
                if out and s <= out[-1][1]:
                    if e > out[-1][1]:
                        out[-1] = (out[-1][0], e)
                else:
                    out.append((s, e))
            return out
        rc, rs = d.get("cands"), d.get("shift")
        if not isinstance(rc, (list, tuple)) or not rc or not isinstance(rs, (list, tuple)) or not rs:
            return u.inv(tid, "bad_shift")
        sh = {}
        for row in rs:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_shift")
            day, st, en = row[0], ptm(row[1]), ptm(row[2])
            if not isinstance(day, str) or day not in days or st is None or en is None or en <= st:
                return u.inv(tid, "bad_shift")
            sh.setdefault(day, []).append((st, en))
        cm = {}
        for row in rc:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_shift")
            cid, day, st, en = u.str_id(row[0]), row[1], ptm(row[2]), ptm(row[3])
            if cid is None or not isinstance(day, str) or day not in days or st is None or en is None or en <= st:
                return u.inv(tid, "bad_shift")
            cm.setdefault(cid, {}).setdefault(day, []).append((st, en))
        merged = {day: merge(iv) for day, iv in sh.items()}
        total = sum(e - s for iv in merged.values() for s, e in iv)
        fits = {}
        for cid in sorted(cm):
            cov = 0
            for day, reqs in merged.items():
                cints = merge(cm[cid].get(day, []))
                for a, b in reqs:
                    for c, e in cints:
                        lo, hi = max(a, c), min(b, e)
                        if hi > lo:
                            cov += hi - lo
            fits[cid] = u.div_he(cov * 100, total)
        return {"task_id": tid, "status": "valid", "fit_pct": fits, "required_minutes": total}

    def fn_render_sec125(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        hj = "codes" in d and d.get("codes") is not None
        hc = "codes_csv" in d and d.get("codes_csv") is not None
        if not hj and not hc:
            return u.need(tid, ["codes"])
        rows = []
        if hc:
            if not isinstance(d.get("codes_csv"), str):
                return u.inv(tid, "bad_codes")
            p = u.parse_csv(d.get("codes_csv"), ("pay_code", "plan_type", "state"), max_rows=50)
            if p is None or not p:
                return u.inv(tid, "bad_codes")
            rows = list(p)
        else:
            raw = d.get("codes")
            if not isinstance(raw, (list, tuple)) or not raw:
                return u.inv(tid, "bad_codes")
            rows = list(raw)
        out = {}
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_codes")
            pc = u.str_id(row[0])
            plan = row[1] if isinstance(row[1], str) else None
            state = row[2] if isinstance(row[2], str) else None
            if pc is None or plan not in ("MEDICAL", "HSA", "FSA", "OTHER") or state not in ("FED", "CA", "NJ") or pc in out:
                return u.inv(tid, "bad_codes")
            if plan == "MEDICAL":
                fit = fica = futa = stx = True
            elif plan == "HSA":
                fit = fica = futa = True
                stx = state != "CA"
            elif plan == "FSA":
                fit = fica = futa = True
                stx = state != "NJ"
            else:
                fit = fica = futa = stx = False
            out[pc] = {"fit": fit, "fica": fica, "futa": futa, "state": stx}
        return {"task_id": tid, "status": "valid", "results": {k: out[k] for k in sorted(out)}, "count": len(out)}

    def fn_render_forceout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        hj = "participants" in d and d.get("participants") is not None
        hc = "participants_csv" in d and d.get("participants_csv") is not None
        if not hj and not hc:
            return u.need(tid, ["participants"])
        rows = []
        if hc:
            if not isinstance(d.get("participants_csv"), str):
                return u.inv(tid, "bad_part")
            p = u.parse_csv(d.get("participants_csv"), ("participant_id", "vested_cents"), max_rows=50)
            if p is None or not p:
                return u.inv(tid, "bad_part")
            for row in p:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_part")
                rows.append((row[0], row[1], True))
        else:
            raw = d.get("participants")
            if not isinstance(raw, (list, tuple)) or not raw:
                return u.inv(tid, "bad_part")
            for row in raw:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_part")
                rows.append((row[0], row[1], False))
        tiers = {}
        counts = {"cashout": 0, "ira_rollover": 0, "consent_required": 0}
        for pid_raw, cents_raw, is_csv in rows:
            pid = u.str_id(pid_raw)
            if is_csv:
                cents = u.csv_int(cents_raw, 0, 999999999)
            elif isinstance(cents_raw, bool):
                cents = None
            elif isinstance(cents_raw, int):
                cents = u.int_in(cents_raw, 0, 999999999)
            elif isinstance(cents_raw, str):
                cents = u.csv_int(cents_raw, 0, 999999999)
            else:
                cents = None
            if pid is None or cents is None or pid in tiers:
                return u.inv(tid, "bad_part")
            if cents < 100000:
                tier = "cashout"
            elif cents <= 700000:
                tier = "ira_rollover"
            else:
                tier = "consent_required"
            tiers[pid] = tier
            counts[tier] += 1
        return {"task_id": tid, "status": "valid", "tiers": {k: tiers[k] for k in sorted(tiers)}, "counts": counts}

    RENDER_FNS = {
        "hr-screen-recruiter-req-load": fn_render_req_load,
        "hr-screen-rehire-cooldown-check": fn_render_rehire,
        "hr-screen-shift-coverage-match": fn_render_shift,
        "hr-sec125-pretax-taxability-qa": fn_render_sec125,
        "hr-sep-401k-forceout-cashout-tier": fn_render_forceout,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
