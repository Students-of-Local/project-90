#!/usr/bin/env python3
"""Clean-room independent verifier for hr-pwfa-predictable-accomm-qa."""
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
    def fn_check_pwfa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        required = ("accommodation", "requires_medical_docs", "response_days")
        absent = [key for key in required if key not in d or d[key] is None]
        if absent:
            return u.need(tid, absent)
        kind = d["accommodation"]
        allowed = ("water", "restroom", "sitting_standing", "food_drink_breaks")
        if not isinstance(kind, str) or kind not in allowed:
            return u.inv(tid, "bad_value")
        gate = d["requires_medical_docs"]
        if not isinstance(gate, bool):
            return u.inv(tid, "bad_value")
        if gate:
            return u.inv(tid, "doc_gate_forbidden")
        sla = u.int_in(d["response_days"], 1, 30)
        if sla is None:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "auto_grant": True, "documentation_required": False, "assessment": "predictable", "sla_days": sla, "within_sla": sla <= 5}

    def fn_check_blind(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        required = ("candidate_name", "resume_text")
        absent = [key for key in required if key not in d or d[key] is None]
        if absent:
            return u.need(tid, absent)
        who = d["candidate_name"]
        if not isinstance(who, str) or len(who) == 0 or len(who) > 80:
            return u.inv(tid, "bad_value")
        body = d["resume_text"]
        if not isinstance(body, str) or len(body) == 0 or len(body) > 4000:
            return u.inv(tid, "bad_value")
        import re
        toks = {who.strip()}
        for piece in who.split():
            cleaned = piece.strip(".,;:")
            if len(cleaned) >= 2:
                toks.add(cleaned)
        detectors = [
            re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
            re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE),
            re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
            re.compile(r"(?:\+1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}"),
        ] + [re.compile(r"\b" + re.escape(t) + r"\b", re.IGNORECASE) for t in sorted(toks, key=len, reverse=True) if t]
        def _redact(val: str) -> str:
            cur = val
            for rx in detectors:
                cur = rx.sub("[REDACTED]", cur)
            return " ".join(cur.split())
        found_skills = []
        found_roles = []
        for raw in body.splitlines():
            stripped = raw.strip()
            lower = stripped.lower()
            if lower.startswith("skills:"):
                tail = stripped.split(":", 1)[1]
                for chunk in tail.split(","):
                    token = _redact(chunk.strip())
                    if token and token != "[REDACTED]" and token not in found_skills:
                        found_skills.append(token)
            elif stripped.startswith("- ") or stripped.startswith("• "):
                token = _redact(stripped[2:].strip())
                if token:
                    found_roles.append(token)
        leftover = 0
        for entry in found_skills + found_roles:
            for rx in detectors:
                leftover += len(rx.findall(entry))
        return {"task_id": tid, "status": "valid", "skills": found_skills, "role_bullets": found_roles, "pii_redacted": leftover == 0, "pii_residue": leftover}

    def fn_check_cdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        required = ("cdl_class", "endorsements", "med_card_expiry", "safe_driving_years")
        absent = [key for key in required if key not in d or d[key] is None]
        if absent:
            return u.need(tid, absent)
        klass = d["cdl_class"]
        if not isinstance(klass, str) or klass not in ("A", "B", "C"):
            return u.inv(tid, "bad_value")
        items = d["endorsements"]
        if not isinstance(items, list):
            return u.inv(tid, "bad_value")
        allow = ("H", "N", "T", "P", "S", "X")
        for value in items:
            if not isinstance(value, str) or value not in allow:
                return u.inv(tid, "bad_value")
        date_text = d["med_card_expiry"]
        if not isinstance(date_text, str):
            return u.inv(tid, "bad_value")
        parsed = u.parse_date(date_text)
        if parsed is None:
            return u.inv(tid, "bad_value")
        verbatim = d["safe_driving_years"]
        if not isinstance(verbatim, str) or len(verbatim) == 0 or len(verbatim) > 40:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "cdl_class": klass, "endorsements": sorted(set(items)), "med_card_expiry": parsed.isoformat(), "safe_driving_years": verbatim, "dot_med_card_valid": True}

    def fn_check_clin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        required = ("license_type", "license_number", "state", "compact", "bls_expiry", "acls_expiry", "pals_expiry")
        absent = [key for key in required if key not in d or d[key] is None]
        if absent:
            return u.need(tid, absent)
        kind = d["license_type"]
        if not isinstance(kind, str) or kind not in ("RN", "LPN", "NP", "PT"):
            return u.inv(tid, "bad_value")
        ident = d["license_number"]
        if not isinstance(ident, str) or len(ident) == 0 or len(ident) > 40:
            return u.inv(tid, "bad_value")
        st = d["state"]
        states = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"}
        if not isinstance(st, str) or st not in states:
            return u.inv(tid, "bad_value")
        nlc = d["compact"]
        if not isinstance(nlc, bool):
            return u.inv(tid, "bad_value")
        parsed_dates = []
        for name in ("bls_expiry", "acls_expiry", "pals_expiry"):
            raw = d[name]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            val = u.parse_date(raw)
            if val is None:
                return u.inv(tid, "bad_value")
            parsed_dates.append(val.isoformat())
        return {"task_id": tid, "status": "valid", "license_type": kind, "license_number": ident, "state": st, "compact": nlc, "expiries": {"BLS": parsed_dates[0], "ACLS": parsed_dates[1], "PALS": parsed_dates[2]}}

    def fn_check_overlap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        required = ("positions",)
        absent = [key for key in required if key not in d or d[key] is None]
        if absent:
            return u.need(tid, absent)
        rows = d["positions"]
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 20:
            return u.inv(tid, "bad_value")
        kept = []
        for entry in rows:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_value")
            label = entry.get("title")
            start_text = entry.get("start")
            end_text = entry.get("end")
            if not isinstance(label, str) or len(label) == 0 or len(label) > 80:
                return u.inv(tid, "bad_value")
            if not isinstance(start_text, str) or not isinstance(end_text, str):
                return u.inv(tid, "bad_value")
            first = u.parse_date(start_text)
            last = u.parse_date(end_text)
            if first is None or last is None or last <= first:
                return u.inv(tid, "bad_value")
            lower = label.lower()
            skip = False
            for marker in ("part-time", "part time", "parttime", "advisory", "advisor", "board"):
                if marker in lower:
                    skip = True
            if not skip:
                kept.append((first, last))
        overlaps = 0
        size = len(kept)
        for a in range(size):
            for b in range(a + 1, size):
                if kept[a][0] < kept[b][1] and kept[b][0] < kept[a][1]:
                    overlaps += 1
        return {"task_id": tid, "status": "valid", "full_time_roles": size, "overlap_count": overlaps, "has_overlap": overlaps > 0}

    CHECK_FNS = {
        "hr-pwfa-predictable-accomm-qa": fn_check_pwfa,
        "hr-resume-blind-pii-redact": fn_check_blind,
        "hr-resume-cdl-dot-endorsements": fn_check_cdl,
        "hr-resume-clinical-license-parse": fn_check_clin,
        "hr-resume-concurrent-roles-flag": fn_check_overlap,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_finra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "crd", "series_csv", "designations_csv", "registrations_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted([k for k in ("text", "crd", "series_csv") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        text, crd, sc = d["text"], d["crd"], d["series_csv"]
        if not isinstance(text, str) or len(text) == 0:
            return u.inv(tid, "bad_input")
        if not isinstance(crd, str) or len(crd) < 1 or len(crd) > 7:
            return u.inv(tid, "bad_input")
        for c in crd:
            if not ("0" <= c <= "9"):
                return u.inv(tid, "bad_input")
        if crd not in text:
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
                if p not in ("CFA", "CFP", "FRM") or p not in text or p in desig:
                    if p not in ("CFA", "CFP", "FRM") or p not in text:
                        return u.inv(tid, "bad_input")
                else:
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
                if len(st) != 2 or st != st.upper() or not st.isascii() or not st.isalpha():
                    return u.inv(tid, "bad_input")
                import re
                if stt not in ("active", "inactive") or st not in text or re.search(r"\b" + re.escape(stt) + r"\b", text) is None:
                    return u.inv(tid, "bad_input")
                seen = False
                for r in regs:
                    if r["state"] == st:
                        seen = True
                if seen:
                    return u.inv(tid, "bad_input")
                regs.append({"state": st, "status": stt})
        regs.sort(key=lambda r: r["state"])
        return {"task_id": tid, "status": "valid", "crd": crd, "series": series,
                "designations": desig, "registrations": regs, "grounded": True}

    def fn_check_intern(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "roles_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted([k for k in ("text", "roles_csv") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        text, rc = d["text"], d["roles_csv"]
        if not isinstance(text, str) or not text:
            return u.inv(tid, "bad_input")
        if not isinstance(rc, str) or not rc:
            return u.inv(tid, "bad_input")
        def to_month(s):
            if not isinstance(s, str) or len(s) != 7 or s[4] != "-":
                return None
            if any(c < "0" or c > "9" for c in s[:4] + s[5:]):
                return None
            dt = u.parse_date(s + "-01")
            if dt is None:
                return None
            return dt.year * 12 + dt.month
        im = fm = ic = fc = 0
        for entry in rc.split(";"):
            parts = entry.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            kind, st, en = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if kind not in ("internship", "coop", "fellowship", "fulltime"):
                return u.inv(tid, "bad_input")
            if kind not in text or st not in text or en not in text:
                return u.inv(tid, "bad_input")
            a = to_month(st)
            b = to_month(en)
            if a is None or b is None or b < a:
                return u.inv(tid, "bad_input")
            months = b - a + 1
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

    def fn_check_lang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "languages_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted([k for k in ("text", "languages_csv") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        text, lc = d["text"], d["languages_csv"]
        if not isinstance(text, str) or not text:
            return u.inv(tid, "bad_input")
        if not isinstance(lc, str) or not lc:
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
            lang, cue, quote = parts[0].strip(), parts[1].strip(), parts[2]
            if lang not in lmap or cue not in cmap or not quote:
                return u.inv(tid, "bad_input")
            if quote not in text:
                return u.inv(tid, "bad_input")
            code = lmap[lang]
            if code in seen:
                return u.inv(tid, "bad_input")
            seen.append(code)
            out.append({"iso639_1": code, "cefr": cmap[cue], "cue": cue, "quote": quote})
        out.sort(key=lambda x: x["iso639_1"])
        return {"task_id": tid, "status": "valid", "languages": out}

    def fn_check_bar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "admissions_csv", "clerkships_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted([k for k in ("text", "admissions_csv") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        text, ac = d["text"], d["admissions_csv"]
        if not isinstance(text, str) or not text:
            return u.inv(tid, "bad_input")
        if not isinstance(ac, str) or not ac:
            return u.inv(tid, "bad_input")
        states = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
        def to_month(s):
            if not isinstance(s, str) or len(s) != 7 or s[4] != "-":
                return None
            if any(c < "0" or c > "9" for c in s[:4] + s[5:]):
                return None
            dt = u.parse_date(s + "-01")
            return None if dt is None else dt.year * 12 + dt.month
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
            if yr < 1900 or yr > 2100:
                return u.inv(tid, "bad_input")
            import re
            if st not in text or ys not in text or re.search(r"\b" + re.escape(label) + r"\b", text) is None:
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
                    if len(court) < 2 or len(court) > 12:
                        return u.inv(tid, "bad_input")
                    for c in court:
                        if not ("A" <= c <= "Z" or "0" <= c <= "9"):
                            return u.inv(tid, "bad_input")
                    if court not in text or st not in text or en not in text:
                        return u.inv(tid, "bad_input")
                    a, b = to_month(st), to_month(en)
                    if a is None or b is None or b < a:
                        return u.inv(tid, "bad_input")
                    clk.append({"court": court, "start": st, "end": en})
                clk.sort(key=lambda x: (x["court"], x["start"]))
        return {"task_id": tid, "status": "valid", "admissions": adm,
                "clerkships": clk, "grounded": True}

    def fn_check_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"text", "resume_csv", "linkedin_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_payload")
        miss = sorted([k for k in ("text", "resume_csv", "linkedin_csv") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        text, rcsv, lcsv = d["text"], d["resume_csv"], d["linkedin_csv"]
        if not isinstance(text, str) or not text:
            return u.inv(tid, "bad_input")
        def to_month(s):
            if not isinstance(s, str) or len(s) != 7 or s[4] != "-":
                return None
            if any(c < "0" or c > "9" for c in s[:4] + s[5:]):
                return None
            dt = u.parse_date(s + "-01")
            return None if dt is None else dt.year * 12 + dt.month
        def parse(s):
            if not isinstance(s, str) or not s.strip():
                return None
            out = []
            seen = []
            for entry in s.split(";"):
                parts = entry.split("|")
                if len(parts) != 4:
                    return None
                emp = parts[0].strip()
                title = parts[1].strip()
                st = parts[2].strip()
                en = parts[3].strip()
                if not emp or not title or len(emp) > 60 or len(title) > 80:
                    return None
                if emp in seen:
                    return None
                a = to_month(st)
                b = to_month(en)
                if a is None or b is None or b < a:
                    return None
                seen.append(emp)
                out.append({"employer": emp, "title": title, "start": st, "end": en})
            return out
        rlist, llist = parse(rcsv), parse(lcsv)
        if rlist is None or llist is None:
            return u.inv(tid, "bad_input")
        if len(rlist) != len(llist):
            return u.inv(tid, "bad_input")
        rm = {}
        lm = {}
        for x in rlist:
            if x["employer"] in rm:
                return u.inv(tid, "bad_input")
            rm[x["employer"]] = x
        for x in llist:
            if x["employer"] in lm:
                return u.inv(tid, "bad_input")
            lm[x["employer"]] = x
        if len(rm) != len(lm):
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

    CHECK_FNS = {
        "hr-resume-finra-crd-extract": fn_check_finra,
        "hr-resume-internship-vs-ft-split": fn_check_intern,
        "hr-resume-language-cefr-map": fn_check_lang,
        "hr-resume-legal-bar-admissions": fn_check_bar,
        "hr-resume-linkedin-pdf-diff": fn_check_diff,
    }
    return CHECK_FNS


def _init_b2():
    T1 = "hr-resume-rehire-ledger-match"

    T2 = "hr-resume-sales-quota-extract"

    T3 = "hr-resume-security-clearance-parse"

    T4 = "hr-resume-shift-pref-extract"

    T5 = "hr-resume-skill-recency-matrix"

    def fn_check_rehire(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            sep_raw = d.get("separations_csv")
            if not isinstance(sep_raw, str) or not sep_raw.strip():
                if sep_raw is None or isinstance(sep_raw, str):
                    return u.need(tid, ["separations_csv"])
                return u.inv(tid, "bad_type")
            if "applicants" in d and d.get("applicants") is not None and not (isinstance(d["applicants"], str) and not d["applicants"].strip()):
                app_src = d["applicants"]
                is_csv = False
            elif "applicants_csv" in d and d.get("applicants_csv") is not None and not (isinstance(d["applicants_csv"], str) and not d["applicants_csv"].strip()):
                app_src = d["applicants_csv"]
                is_csv = True
            else:
                return u.need(tid, ["applicants"])
            sep_rows = u.parse_csv(sep_raw, ("name", "email", "ssn_last4_hash", "rehire_eligible"), max_rows=50)
            if sep_rows is None:
                return u.inv(tid, "bad_csv")
            sep = []
            for r in sep_rows:
                if len(r) != 4:
                    return u.inv(tid, "bad_csv")
                nm = " ".join(r[0].strip().lower().split())
                em = r[1].strip().lower()
                hs = r[2].strip().lower()
                ok = u.csv_bool(r[3].strip())
                if not nm or not em or not hs or ok is None:
                    return u.inv(tid, "bad_csv")
                sep.append((nm, em, hs, ok))
            apps = []
            if not is_csv:
                if not isinstance(app_src, list):
                    return u.inv(tid, "bad_type")
                for item in app_src:
                    if not isinstance(item, dict):
                        return u.inv(tid, "bad_applicant")
                    a = item.get("name")
                    b = item.get("email")
                    c = item.get("ssn_last4_hash")
                    if not (isinstance(a, str) and isinstance(b, str) and isinstance(c, str)):
                        return u.inv(tid, "bad_applicant")
                    if not a.strip() or not b.strip() or not c.strip():
                        return u.inv(tid, "bad_applicant")
                    apps.append((a, b, c))
            else:
                if not isinstance(app_src, str):
                    return u.inv(tid, "bad_type")
                app_rows = u.parse_csv(app_src, ("name", "email", "ssn_last4_hash"), max_rows=50)
                if app_rows is None:
                    return u.inv(tid, "bad_csv")
                for r in app_rows:
                    if len(r) != 3:
                        return u.inv(tid, "bad_csv")
                    if not r[0].strip() or not r[1].strip() or not r[2].strip():
                        return u.inv(tid, "bad_csv")
                    apps.append((r[0], r[1], r[2]))
            out = []
            for a, b, c in apps:
                nn = " ".join(a.strip().lower().split())
                ee = b.strip().lower()
                hh = c.strip().lower()
                flag = None
                for sn, se, sh, se_ok in sep:
                    if ee == se:
                        flag = se_ok
                        break
                if flag is None:
                    for sn, se, sh, se_ok in sep:
                        if nn == sn and hh == sh:
                            flag = se_ok
                            break
                hit = flag is not None
                bad = bool(hit and flag is False)
                out.append({"email": ee, "matched": hit, "rehire_eligible": flag if hit else None, "ineligible": bad})
            total = 0
            for x in out:
                if x["ineligible"]:
                    total += 1
            return {"task_id": tid, "status": "valid", "matches": out, "ineligible_count": total}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_sales(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            txt = d.get("text")
            if txt is None or (isinstance(txt, str) and not txt.strip()):
                if txt is None or isinstance(txt, str):
                    return u.need(tid, ["text"])
                return u.inv(tid, "bad_type")
            if not isinstance(txt, str):
                return u.inv(tid, "bad_type")
            import re
            quota_m = re.search(r"(?i)\$([0-9][0-9,]*)\s+(?:annual\s+)?quota", txt) or re.search(r"(?i)quota[^0-9$]{0,15}\$([0-9][0-9,]*)", txt)
            pct_m = re.search(r"(?i)(\d{1,3})\s*%\s*(?:of\s+)?quota", txt) or re.search(r"(?i)attainment[^0-9]{0,15}(\d{1,3})\s*%", txt)
            acv_m = re.search(r"(?i)acv[^0-9$]{0,10}\$([0-9][0-9,]*)", txt)
            club_m = re.search(r"(?i)president(?:'s|s)?\s*club[^0-9]{0,20}((?:\d{4}[^a-z]{0,4})+)", txt)
            if not (quota_m and pct_m and acv_m and club_m):
                return u.inv(tid, "not_grounded")
            q_digits = quota_m.group(1).replace(",", "")
            a_digits = acv_m.group(1).replace(",", "")
            if len(q_digits) > 12 or len(a_digits) > 12:
                return u.inv(tid, "bad_amount")
            ys = []
            for y in re.findall(r"\d{4}", club_m.group(1)):
                year = u.int_in(int(y), 1900, 2100)
                if year is None:
                    return u.inv(tid, "bad_year")
                if year not in ys:
                    ys.append(year)
            if not ys:
                return u.inv(tid, "not_grounded")
            p = u.int_in(int(pct_m.group(1)), 0, 1000)
            if p is None:
                return u.inv(tid, "bad_pct")
            ys.sort()
            return {"task_id": tid, "status": "valid", "quota_cents": int(q_digits) * 100, "attainment_pct": p, "acv_cents": int(a_digits) * 100, "presidents_club_years": ys}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_clearance(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            txt = d.get("text")
            if txt is None or (isinstance(txt, str) and not txt.strip()):
                if txt is None or isinstance(txt, str):
                    return u.need(tid, ["text"])
                return u.inv(tid, "bad_type")
            if not isinstance(txt, str):
                return u.inv(tid, "bad_type")
            import re
            if re.search(r"(?i)ts\s*[/-]\s*sci|top\s+secret\s*[/-]\s*sci", txt):
                level = "TS_SCI"
            elif re.search(r"(?i)\btop\s+secret\b|\bts\b", txt):
                level = "TS"
            elif re.search(r"(?i)\bsecret\b", txt):
                level = "SECRET"
            elif re.search(r"(?i)\bconfidential\b", txt):
                level = "CONFIDENTIAL"
            else:
                return u.inv(tid, "not_grounded")
            if re.search(r"(?i)\bfs\b|full\s+scope", txt):
                poly = "FS"
            elif re.search(r"(?i)\bci\b|counterintelligence", txt):
                poly = "CI"
            else:
                return u.inv(tid, "not_grounded")
            dm = re.search(r"(?i)(?:pr|reinvest\w*|investigation|last\s+pr)[^0-9]{0,25}(\d{4}-\d{2}-\d{2})", txt)
            if not dm:
                dm = re.search(r"(\d{4}-\d{2}-\d{2})", txt)
            if not dm:
                return u.inv(tid, "not_grounded")
            date = u.parse_date(dm.group(1))
            if date is None:
                return u.inv(tid, "bad_date")
            return {"task_id": tid, "status": "valid", "clearance": level, "poly": poly, "reinvest_date": date.isoformat()}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_shift(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            txt = d.get("text")
            if txt is None or (isinstance(txt, str) and not txt.strip()):
                if txt is None or isinstance(txt, str):
                    return u.need(tid, ["text"])
                return u.inv(tid, "bad_type")
            if not isinstance(txt, str):
                return u.inv(tid, "bad_type")
            import re
            start_m = re.search(r"(?i)(?:start(?:\s+date)?|available(?:\s+date)?)\s*[:=]\s*(\d{4}-\d{2}-\d{2})", txt)
            if not start_m:
                return u.inv(tid, "not_grounded")
            start_dt = u.parse_date(start_m.group(1))
            if start_dt is None:
                return u.inv(tid, "bad_date")
            windows = []
            for label in ("weekday", "weekend"):
                wm = re.search(r"(?i)" + label + r"s?\s*[:=]\s*(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", txt)
                if not wm:
                    return u.inv(tid, "not_grounded")
                s1, s2 = wm.group(1), wm.group(2)
                if not re.fullmatch(r"\d{2}:\d{2}", s1) or not re.fullmatch(r"\d{2}:\d{2}", s2):
                    return u.inv(tid, "bad_time")
                h1, m1 = int(s1[:2]), int(s1[3:])
                h2, m2 = int(s2[:2]), int(s2[3:])
                if not (0 <= h1 <= 23 and 0 <= m1 <= 59 and 0 <= h2 <= 23 and 0 <= m2 <= 59):
                    return u.inv(tid, "bad_time")
                if h1 * 60 + m1 >= h2 * 60 + m2:
                    return u.inv(tid, "bad_time")
                windows.append(s1 + "-" + s2)
            hours_m = re.search(r"(?i)(?:max(?:imum)?\s+)?hours(?:\s*/\s*week|\s+per\s+week)?\s*[:=]\s*(\d{1,3})", txt)
            if not hours_m:
                return u.inv(tid, "not_grounded")
            hours = u.int_in(int(hours_m.group(1)), 1, 80)
            if hours is None:
                return u.inv(tid, "bad_hours")
            transit_m = re.search(r"(?i)transit\s*[:=]\s*([^\n.]+)", txt)
            if not transit_m:
                return u.inv(tid, "not_grounded")
            attestation = transit_m.group(1).strip()
            if not attestation or attestation not in txt:
                return u.inv(tid, "not_grounded")
            return {"task_id": tid, "status": "valid", "start_date": start_dt.isoformat(), "weekday_window": windows[0], "weekend_window": windows[1], "max_hours_per_week": hours, "transit_attestation": attestation}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_skill(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            need_keys = []
            if d.get("roles") is None:
                need_keys.append("roles")
            if d.get("skills") is None:
                need_keys.append("skills")
            if need_keys:
                return u.need(tid, need_keys)
            roles = d.get("roles")
            targets = d.get("skills")
            if not isinstance(roles, list) or not isinstance(targets, list):
                return u.inv(tid, "bad_type")
            import re
            spans = []
            for role in roles:
                if not isinstance(role, dict):
                    return u.inv(tid, "bad_role")
                a, b, c = role.get("start"), role.get("end"), role.get("skills")
                if not (isinstance(a, str) and isinstance(b, str) and isinstance(c, list)):
                    return u.inv(tid, "bad_role")
                if not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", a) or not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", b):
                    return u.inv(tid, "bad_role")
                if b < a or not c:
                    return u.inv(tid, "bad_role")
                for x in c:
                    if not isinstance(x, str) or not x.strip():
                        return u.inv(tid, "bad_role")
                y1, m1, y2, m2 = int(a[:4]), int(a[5:7]), int(b[:4]), int(b[5:7])
                if not (1900 <= y1 <= 2100 and 1900 <= y2 <= 2100):
                    return u.inv(tid, "bad_role")
                names = set()
                for x in c:
                    names.add(x.strip().lower())
                spans.append((y2, (y2 - y1) * 12 + (m2 - m1) + 1, names))
            result = {}
            for target in targets:
                if not isinstance(target, str) or not target.strip():
                    return u.inv(tid, "bad_skill")
                label = target.strip()
                low = label.lower()
                months_total = 0
                latest = None
                for y2, length, names in spans:
                    if low in names:
                        months_total += length
                        if latest is None or y2 > latest:
                            latest = y2
                result[label] = {"last_year": latest, "active_months": months_total}
            return {"task_id": tid, "status": "valid", "matrix": result}
        except Exception:
            return u.inv(tid, "bad_input")

    CHECK_FNS = {
        T1: fn_check_rehire,
        T2: fn_check_sales,
        T3: fn_check_clearance,
        T4: fn_check_shift,
        T5: fn_check_skill,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_req_load(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        has_reqs = d.get("reqs") is not None
        has_csv = d.get("reqs_csv") is not None
        need_keys = [k for k, ok in (("reqs", has_reqs or has_csv), ("caps", d.get("caps") is not None)) if not ok]
        if need_keys:
            return u.need(tid, need_keys)
        caps_raw = d["caps"]
        if not isinstance(caps_raw, dict) or len(caps_raw) == 0:
            return u.inv(tid, "bad_caps")
        caps = {}
        for key in sorted(caps_raw.keys(), key=lambda x: str(x)):
            kk = u.str_id(key)
            vv = u.int_in(caps_raw[key], 1, 100000)
            if kk is None or vv is None or kk in caps:
                return u.inv(tid, "bad_caps")
            caps[kk] = vv
        items = []
        if has_csv:
            csv_text = d["reqs_csv"]
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_req")
            grid = u.parse_csv(csv_text, ("req_id", "recruiter", "weight"), max_rows=50)
            if grid is None or len(grid) < 1:
                return u.inv(tid, "bad_req")
            for line in grid:
                if not isinstance(line, (list, tuple)) or len(line) != 3:
                    return u.inv(tid, "bad_req")
                a = u.str_id(line[0])
                b = u.str_id(line[1])
                c = u.csv_int(line[2], 1, 100)
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_req")
                items.append((a, b, c))
        else:
            src = d["reqs"]
            if not isinstance(src, (list, tuple)) or len(src) < 1:
                return u.inv(tid, "bad_req")
            for line in src:
                if not isinstance(line, (list, tuple)) or len(line) != 3:
                    return u.inv(tid, "bad_req")
                a, b, raw_w = u.str_id(line[0]), u.str_id(line[1]), line[2]
                c = None
                if not isinstance(raw_w, bool):
                    if isinstance(raw_w, int):
                        c = u.int_in(raw_w, 1, 100)
                    elif isinstance(raw_w, str):
                        c = u.csv_int(raw_w, 1, 100)
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_req")
                items.append((a, b, c))
        if len({it[0] for it in items}) != len(items):
            return u.inv(tid, "bad_req")
        init = {r: 0 for r in caps}
        for a, b, c in items:
            if b not in caps:
                return u.inv(tid, "bad_req")
            init[b] += c
        overloaded = False
        for r in caps:
            if init[r] > caps[r]:
                overloaded = True
        cur = {r: 0 for r in caps}
        assignment = {}
        order = sorted(items, key=lambda z: (-z[2], z[0]))
        for a, _, c in order:
            chosen = None
            chosen_left = -1
            for r in sorted(caps):
                left = caps[r] - cur[r]
                if c <= left and left > chosen_left:
                    chosen = r
                    chosen_left = left
            if chosen is None:
                return u.inv(tid, "unassignable")
            cur[chosen] += c
            assignment[a] = chosen
        loads = {}
        for r in sorted(cur):
            loads[r] = cur[r]
        plan = {}
        for a in sorted(assignment):
            plan[a] = assignment[a]
        total = 0
        for _, _, c in items:
            total += c
        return {"task_id": tid, "status": "valid", "overloaded": overloaded, "loads": loads, "plan": plan, "total_weight": total}

    def fn_check_rehire(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ["applicant_id", "separation_date", "separation_code", "application_date"]
        miss = []
        for f in fields:
            if d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d["applicant_id"])
        if aid is None:
            return u.inv(tid, "bad_id")
        sdate = u.parse_date(d["separation_date"])
        adate = u.parse_date(d["application_date"])
        if sdate is None or adate is None:
            return u.inv(tid, "bad_date")
        if adate < sdate:
            return u.inv(tid, "bad_date")
        scode = d["separation_code"]
        allowed = {"FOR_CAUSE": None, "VOLUNTARY_90": 90, "VOLUNTARY_180": 180}
        if not isinstance(scode, str) or scode not in allowed:
            return u.inv(tid, "bad_code")
        days = (adate - sdate).days
        if scode == "FOR_CAUSE":
            return {"task_id": tid, "status": "valid", "verdict": "permanent_block", "days_elapsed": days, "wait_days": 0, "remaining_days": 0}
        wait = allowed[scode]
        left = wait - days
        if left < 0:
            left = 0
        verdict = "eligible" if days >= wait else "within_cooldown"
        return {"task_id": tid, "status": "valid", "verdict": verdict, "days_elapsed": days, "wait_days": wait, "remaining_days": left}

    def fn_check_shift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("cands", "shift") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        day_names = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
        def to_min(v):
            if not isinstance(v, str) or len(v) != 5 or v[2] != ":":
                return None
            digits = v[0] + v[1] + v[3] + v[4]
            for ch in digits:
                if ch < "0" or ch > "9":
                    return None
            hh = int(v[0:2])
            mm = int(v[3:5])
            if hh >= 24 or mm >= 60:
                return None
            return hh * 60 + mm
        def union(ivs):
            arr = sorted(ivs)
            res = []
            for a, b in arr:
                if not res or a > res[-1][1]:
                    res.append((a, b))
                elif b > res[-1][1]:
                    res[-1] = (res[-1][0], b)
            return res
        cands_raw, shift_raw = d.get("cands"), d.get("shift")
        if not isinstance(cands_raw, (list, tuple)) or not cands_raw:
            return u.inv(tid, "bad_shift")
        if not isinstance(shift_raw, (list, tuple)) or not shift_raw:
            return u.inv(tid, "bad_shift")
        need_by_day = {}
        for row in shift_raw:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_shift")
            dn, s, e = row[0], to_min(row[1]), to_min(row[2])
            if not isinstance(dn, str) or dn not in day_names or s is None or e is None or e <= s:
                return u.inv(tid, "bad_shift")
            need_by_day.setdefault(dn, []).append((s, e))
        avail = {}
        for row in cands_raw:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_shift")
            cid, dn, s, e = u.str_id(row[0]), row[1], to_min(row[2]), to_min(row[3])
            if cid is None or not isinstance(dn, str) or dn not in day_names or s is None or e is None or e <= s:
                return u.inv(tid, "bad_shift")
            if cid not in avail:
                avail[cid] = {}
            avail[cid].setdefault(dn, []).append((s, e))
        req_union = {}
        for dn in need_by_day:
            req_union[dn] = union(need_by_day[dn])
        total = 0
        for dn in req_union:
            for s, e in req_union[dn]:
                total += e - s
        result = {}
        for cid in sorted(avail):
            covered = 0
            for dn in req_union:
                cmerged = union(avail[cid].get(dn, []))
                for rs, re in req_union[dn]:
                    for cs, ce in cmerged:
                        lo = rs if rs > cs else cs
                        hi = re if re < ce else ce
                        if hi > lo:
                            covered += hi - lo
            result[cid] = u.div_he(covered * 100, total)
        return {"task_id": tid, "status": "valid", "fit_pct": result, "required_minutes": total}

    def fn_check_sec125(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        src_j = d.get("codes")
        src_c = d.get("codes_csv")
        if src_j is None and src_c is None:
            return u.need(tid, ["codes"])
        rows = []
        if src_c is not None:
            if not isinstance(src_c, str):
                return u.inv(tid, "bad_codes")
            grid = u.parse_csv(src_c, ("pay_code", "plan_type", "state"), max_rows=50)
            if grid is None or len(grid) == 0:
                return u.inv(tid, "bad_codes")
            for row in grid:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_codes")
                rows.append(row)
        else:
            if not isinstance(src_j, (list, tuple)) or len(src_j) == 0:
                return u.inv(tid, "bad_codes")
            for row in src_j:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_codes")
                rows.append(row)
        res = {}
        for row in rows:
            pc = u.str_id(row[0])
            if not isinstance(row[1], str) or not isinstance(row[2], str):
                return u.inv(tid, "bad_codes")
            plan, st = row[1], row[2]
            if pc is None or pc in res:
                return u.inv(tid, "bad_codes")
            if plan not in ("MEDICAL", "HSA", "FSA", "OTHER") or st not in ("FED", "CA", "NJ"):
                return u.inv(tid, "bad_codes")
            all_ex = plan in ("MEDICAL", "HSA", "FSA")
            state_ex = all_ex
            if plan == "HSA" and st == "CA":
                state_ex = False
            if plan == "FSA" and st == "NJ":
                state_ex = False
            res[pc] = {"fit": all_ex, "fica": all_ex, "futa": all_ex, "state": state_ex}
        final = {}
        for k in sorted(res):
            final[k] = res[k]
        return {"task_id": tid, "status": "valid", "results": final, "count": len(final)}

    def fn_check_forceout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        src_j, src_c = d.get("participants"), d.get("participants_csv")
        if src_j is None and src_c is None:
            return u.need(tid, ["participants"])
        rows = []
        if src_c is not None:
            if not isinstance(src_c, str):
                return u.inv(tid, "bad_part")
            grid = u.parse_csv(src_c, ("participant_id", "vested_cents"), max_rows=50)
            if grid is None or len(grid) == 0:
                return u.inv(tid, "bad_part")
            for row in grid:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_part")
                rows.append((row[0], row[1], True))
        else:
            if not isinstance(src_j, (list, tuple)) or len(src_j) == 0:
                return u.inv(tid, "bad_part")
            for row in src_j:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_part")
                rows.append((row[0], row[1], False))
        tiers = {}
        counts = {"cashout": 0, "ira_rollover": 0, "consent_required": 0}
        for pid_raw, val, is_csv in rows:
            pid = u.str_id(pid_raw)
            cents = None
            if is_csv:
                cents = u.csv_int(val, 0, 999999999)
            elif not isinstance(val, bool):
                if isinstance(val, int):
                    cents = u.int_in(val, 0, 999999999)
                elif isinstance(val, str):
                    cents = u.csv_int(val, 0, 999999999)
            if pid is None or cents is None or pid in tiers:
                return u.inv(tid, "bad_part")
            if cents < 100000:
                bucket = "cashout"
            elif cents <= 700000:
                bucket = "ira_rollover"
            else:
                bucket = "consent_required"
            tiers[pid] = bucket
            counts[bucket] += 1
        ordered = {k: tiers[k] for k in sorted(tiers)}
        return {"task_id": tid, "status": "valid", "tiers": ordered, "counts": counts}

    CHECK_FNS = {
        "hr-screen-recruiter-req-load": fn_check_req_load,
        "hr-screen-rehire-cooldown-check": fn_check_rehire,
        "hr-screen-shift-coverage-match": fn_check_shift,
        "hr-sec125-pretax-taxability-qa": fn_check_sec125,
        "hr-sep-401k-forceout-cashout-tier": fn_check_forceout,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
