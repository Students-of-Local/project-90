#!/usr/bin/env python3
"""Clean-room independent verifier for leg-fema-pa-project-worksheet."""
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
  "leg-fema-pa-project-worksheet": "leg-fema-pa-project-worksheet",
  "leg-ferc-tariff-intervention": "leg-ferc-tariff-intervention",
  "leg-ferpa-directory-optout-chk": "leg-ferpa-directory-optout-chk",
  "leg-fincen-boi-control-audit": "leg-fincen-boi-control-audit",
  "leg-fips-140-cmvp-cert-audit": "leg-fips-140-cmvp-cert-audit",
  "leg-foia-exemption6-pii-redact": "leg-foia-exemption6-pii-redact",
  "leg-foia-fee-waiver-cost-calc": "leg-foia-fee-waiver-cost-calc",
  "leg-foia-multiagency-referral": "leg-foia-multiagency-referral",
  "leg-foia-vaughn-index-audit": "leg-foia-vaughn-index-audit",
  "leg-foreign-qual-nexus-audit": "leg-foreign-qual-nexus-audit",
  "leg-fsma-204-kde-tlc-audit": "leg-fsma-204-kde-tlc-audit",
  "leg-fta-paratransit-otp-audit": "leg-fta-paratransit-otp-audit",
  "leg-ftc-endorsement-disclosure": "leg-ftc-endorsement-disclosure",
  "leg-gaming-self-exclude-audit": "leg-gaming-self-exclude-audit",
  "leg-good-standing-cert-fresh": "leg-good-standing-cert-fresh",
  "leg-gov-closeout-release-audit": "leg-gov-closeout-release-audit",
  "leg-gov-foia-carveout-clause": "leg-gov-foia-carveout-clause",
  "leg-gov-ip-data-rights-legend": "leg-gov-ip-data-rights-legend",
  "leg-gov-lease-gsa-escalation": "leg-gov-lease-gsa-escalation",
  "leg-gov-option-year-exercise": "leg-gov-option-year-exercise"
}
REQ_FIELDS = {
  "leg-fema-pa-project-worksheet": [
    "project_date"
  ],
  "leg-ferc-tariff-intervention": [
    "filing_date"
  ],
  "leg-ferpa-directory-optout-chk": [
    "audit_date"
  ],
  "leg-fincen-boi-control-audit": [
    "as_of"
  ],
  "leg-fips-140-cmvp-cert-audit": [
    "audit_date"
  ],
  "leg-foia-exemption6-pii-redact": [
    "packet_id",
    "release_text"
  ],
  "leg-foia-fee-waiver-cost-calc": [
    "requester_tier",
    "search_minutes",
    "review_minutes",
    "pages"
  ],
  "leg-foia-multiagency-referral": [
    "referrals"
  ],
  "leg-foia-vaughn-index-audit": [
    "withheld_docs"
  ],
  "leg-foreign-qual-nexus-audit": [
    "audit_id",
    "states"
  ],
  "leg-fsma-204-kde-tlc-audit": [
    "shipments_csv"
  ],
  "leg-fta-paratransit-otp-audit": [
    "trips_csv"
  ],
  "leg-ftc-endorsement-disclosure": [
    "posts"
  ],
  "leg-gaming-self-exclude-audit": [
    "patrons_csv",
    "exclusions"
  ],
  "leg-good-standing-cert-fresh": [
    "entity_name",
    "closing_date",
    "certs_csv"
  ],
  "leg-gov-closeout-release-audit": [
    "contract",
    "rates_ok",
    "patent_ok",
    "prop_ok",
    "voucher",
    "release_ok"
  ],
  "leg-gov-foia-carveout-clause": [
    "contract",
    "state",
    "clause",
    "marked"
  ],
  "leg-gov-ip-data-rights-legend": [
    "packet",
    "contract",
    "contractor",
    "rights",
    "legend"
  ],
  "leg-gov-lease-gsa-escalation": [
    "lease",
    "base",
    "cpi0",
    "cpi1",
    "tax0",
    "tax1",
    "share"
  ],
  "leg-gov-option-year-exercise": [
    "contract",
    "expires",
    "base",
    "uplift"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-fema-pa-project-worksheet": [
    "lines",
    "lines_csv",
    "project_date"
  ],
  "leg-ferc-tariff-intervention": [
    "filing_date",
    "holidays"
  ],
  "leg-ferpa-directory-optout-chk": [
    "audit_date",
    "students",
    "students_csv"
  ],
  "leg-fincen-boi-control-audit": [
    "as_of",
    "people"
  ],
  "leg-fips-140-cmvp-cert-audit": [
    "audit_date",
    "certs",
    "certs_csv",
    "modules"
  ],
  "leg-foia-exemption6-pii-redact": [
    "official_titles",
    "packet_id",
    "release_text"
  ],
  "leg-foia-fee-waiver-cost-calc": [
    "pages",
    "requester_tier",
    "review_minutes",
    "search_minutes"
  ],
  "leg-foia-multiagency-referral": [
    "referrals",
    "referrals_csv"
  ],
  "leg-foia-vaughn-index-audit": [
    "withheld_docs",
    "withheld_docs_csv"
  ],
  "leg-foreign-qual-nexus-audit": [
    "audit_id",
    "states",
    "states_csv"
  ],
  "leg-fsma-204-kde-tlc-audit": [
    "shipments",
    "shipments_csv"
  ],
  "leg-fta-paratransit-otp-audit": [
    "trips",
    "trips_csv"
  ],
  "leg-ftc-endorsement-disclosure": [
    "posts"
  ],
  "leg-gaming-self-exclude-audit": [
    "exclusions",
    "patrons",
    "patrons_csv"
  ],
  "leg-good-standing-cert-fresh": [
    "certs",
    "certs_csv",
    "closing_date",
    "entity_name"
  ],
  "leg-gov-closeout-release-audit": [
    "contract",
    "patent_ok",
    "prop_ok",
    "rates_ok",
    "release_ok",
    "voucher"
  ],
  "leg-gov-foia-carveout-clause": [
    "clause",
    "contract",
    "marked",
    "state"
  ],
  "leg-gov-ip-data-rights-legend": [
    "contract",
    "contractor",
    "legend",
    "packet",
    "rights"
  ],
  "leg-gov-lease-gsa-escalation": [
    "base",
    "cpi0",
    "cpi1",
    "lease",
    "share",
    "tax0",
    "tax1"
  ],
  "leg-gov-option-year-exercise": [
    "base",
    "contract",
    "expires",
    "uplift"
  ]
}.items()}
CSV_MODES = {
  "leg-fema-pa-project-worksheet": [
    "lines",
    "lines_csv"
  ],
  "leg-ferpa-directory-optout-chk": [
    "students",
    "students_csv"
  ],
  "leg-fips-140-cmvp-cert-audit": [
    "certs",
    "certs_csv"
  ],
  "leg-foia-multiagency-referral": [
    "referrals",
    "referrals_csv"
  ],
  "leg-foia-vaughn-index-audit": [
    "withheld_docs",
    "withheld_docs_csv"
  ],
  "leg-foreign-qual-nexus-audit": [
    "states",
    "states_csv"
  ],
  "leg-fsma-204-kde-tlc-audit": [
    "shipments",
    "shipments_csv"
  ],
  "leg-fta-paratransit-otp-audit": [
    "trips",
    "trips_csv"
  ],
  "leg-gaming-self-exclude-audit": [
    "patrons",
    "patrons_csv"
  ],
  "leg-good-standing-cert-fresh": [
    "certs",
    "certs_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
    def fn_check_fema(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        raw_date = d.get("project_date")
        if raw_date is None or raw_date == "":
            return u.need(tid, ["project_date"])
        if not isinstance(raw_date, str):
            return u.inv(tid, "bad_date")
        if u.parse_date(raw_date) is None:
            return u.inv(tid, "bad_date")
        j = d.get("lines") if "lines" in d else None
        c = d.get("lines_csv") if "lines_csv" in d else None
        if j is None and c is None:
            return u.need(tid, ["lines"])
        if j is not None and c is not None:
            return u.inv(tid, "both_sources")
        rows_out = []
        if c is not None:
            if not isinstance(c, str):
                return u.inv(tid, "bad_csv")
            hdr = ("kind", "hours", "rate_cents", "approved")
            parsed = u.parse_csv(c, hdr, max_rows=50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_csv")
            if parsed and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == hdr:
                parsed = parsed[1:]
            if len(parsed) == 0:
                return u.inv(tid, "empty_rows")
            for row in parsed:
                if (not isinstance(row, (list, tuple)) or len(row) != 4
                        or not all(isinstance(x, str) for x in row)):
                    return u.inv(tid, "bad_row")
                if row[0] not in ("regular", "overtime", "equipment"):
                    return u.inv(tid, "bad_kind")
                hours = u.csv_int(row[1], 0, 10000)
                rate = u.csv_int(row[2], 0, 100000000)
                ok = u.csv_bool(row[3])
                if hours is None or rate is None or ok is None:
                    return u.inv(tid, "bad_row")
                rows_out.append((row[0], hours, rate, ok))
        else:
            if not isinstance(j, list) or len(j) == 0 or len(j) > 50:
                return u.inv(tid, "bad_lines")
            for item in j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_line")
                kind = item.get("kind")
                if not isinstance(kind, str) or kind not in ("regular", "overtime", "equipment"):
                    return u.inv(tid, "bad_kind")
                hours = u.int_in(item.get("hours"), 0, 10000)
                rate = u.int_in(item.get("rate_cents"), 0, 100000000)
                appr = item.get("approved")
                if hours is None or rate is None or not isinstance(appr, bool):
                    return u.inv(tid, "bad_line")
                rows_out.append((kind, hours, rate, appr))
        eligible = 0
        skipped = 0
        for kind, hours, rate, appr in rows_out:
            if kind == "overtime" and appr is False:
                skipped += 1
            else:
                eligible += hours * rate
        federal = u.div_he(eligible * 75, 100)
        return {"task_id": tid, "status": "valid", "eligible_cents": eligible,
                "federal_cents": federal, "nonfederal_cents": eligible - federal,
                "ineligible_count": skipped, "line_count": len(rows_out)}

    def fn_check_ferc(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        raw = d.get("filing_date")
        if raw is None or raw == "":
            return u.need(tid, ["filing_date"])
        if not isinstance(raw, str):
            return u.inv(tid, "bad_date")
        start = u.parse_date(raw)
        if start is None:
            return u.inv(tid, "bad_date")
        hlist = d.get("holidays")
        hset = set()
        if hlist is not None:
            if not isinstance(hlist, list) or len(hlist) > 50:
                return u.inv(tid, "bad_holidays")
            for val in hlist:
                if not isinstance(val, str):
                    return u.inv(tid, "bad_holiday")
                day = u.parse_date(val)
                if day is None:
                    return u.inv(tid, "bad_holiday")
                hset.add(day)
        cday = start + timedelta(days=21)
        cshift = 0
        while cday.weekday() >= 5 or cday in hset:
            cday = cday + timedelta(days=1)
            cshift += 1
        eday = start + timedelta(days=60)
        eshift = 0
        while eday.weekday() >= 5 or eday in hset:
            eday = eday + timedelta(days=1)
            eshift += 1
        return {"task_id": tid, "status": "valid", "comment_ordinal": cday.toordinal(),
                "effective_ordinal": eday.toordinal(), "comment_shift": cshift,
                "effective_shift": eshift, "comment_days": 21 + cshift,
                "effective_days": 60 + eshift}

    def fn_check_ferpa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ad = d.get("audit_date")
        if ad is None or ad == "":
            return u.need(tid, ["audit_date"])
        if not isinstance(ad, str) or u.parse_date(ad) is None:
            return u.inv(tid, "bad_date")
        j = d.get("students") if "students" in d else None
        c = d.get("students_csv") if "students_csv" in d else None
        if j is None and c is None:
            return u.need(tid, ["students"])
        if j is not None and c is not None:
            return u.inv(tid, "both_sources")
        parsed_recs = []
        if c is not None:
            if not isinstance(c, str):
                return u.inv(tid, "bad_csv")
            hdr = ("id", "optout", "export", "consent", "basis", "logs")
            table = u.parse_csv(c, hdr, max_rows=50)
            if not isinstance(table, list):
                return u.inv(tid, "bad_csv")
            if table and isinstance(table[0], (list, tuple)) and tuple(table[0]) == hdr:
                table = table[1:]
            if len(table) == 0:
                return u.inv(tid, "empty_rows")
            for row in table:
                if (not isinstance(row, (list, tuple)) or len(row) != 6
                        or not all(isinstance(x, str) for x in row)):
                    return u.inv(tid, "bad_row")
                sid = u.str_id(row[0], cap=40)
                opt = u.csv_bool(row[1])
                con = u.csv_bool(row[3])
                lg = u.csv_int(row[5], 0, 1000)
                if sid is None or opt is None or con is None or lg is None:
                    return u.inv(tid, "bad_row")
                if row[2] not in ("public", "alumni", "internal"):
                    return u.inv(tid, "bad_export")
                if len(row[4]) > 40:
                    return u.inv(tid, "bad_basis")
                parsed_recs.append((sid, opt, row[2], con, row[4], lg))
        else:
            if not isinstance(j, list) or len(j) == 0 or len(j) > 50:
                return u.inv(tid, "bad_students")
            for item in j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_student")
                sid = u.str_id(item.get("id"), cap=40)
                opt = item.get("optout")
                exp = item.get("export")
                con = item.get("consent")
                basis = item.get("basis")
                lg = u.int_in(item.get("logs"), 0, 1000)
                if sid is None or not isinstance(opt, bool) or not isinstance(con, bool) or lg is None:
                    return u.inv(tid, "bad_student")
                if not isinstance(exp, str) or exp not in ("public", "alumni", "internal"):
                    return u.inv(tid, "bad_export")
                if not isinstance(basis, str) or len(basis) > 40:
                    return u.inv(tid, "bad_basis")
                parsed_recs.append((sid, opt, exp, con, basis, lg))
        leak_count = 0
        missing_basis = 0
        log_total = 0
        for sid, opt, exp, con, basis, lg in parsed_recs:
            if opt is True and exp in ("public", "alumni"):
                leak_count += 1
            if lg > 0 and con is False and basis != "34 CFR 99.31":
                missing_basis += 1
            log_total += lg
        return {"task_id": tid, "status": "valid", "leak_count": leak_count,
                "missing_basis_count": missing_basis,
                "compliant": leak_count == 0 and missing_basis == 0,
                "record_count": len(parsed_recs), "log_total": log_total}

    def fn_check_fincen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        raw = d.get("as_of")
        if raw is None or raw == "":
            return u.need(tid, ["as_of"])
        if not isinstance(raw, str):
            return u.inv(tid, "bad_date")
        as_of = u.parse_date(raw)
        if as_of is None:
            return u.inv(tid, "bad_date")
        people = d.get("people")
        if people is None:
            return u.need(tid, ["people"])
        if not isinstance(people, list) or len(people) == 0 or len(people) > 50:
            return u.inv(tid, "bad_people")
        recs = []
        for p in people:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_person")
            pct = u.int_in(p.get("pct"), 0, 100)
            off = p.get("officer")
            exp_s = p.get("id_exp")
            if pct is None or not isinstance(off, bool) or not isinstance(exp_s, str):
                return u.inv(tid, "bad_person")
            exp = u.parse_date(exp_s)
            if exp is None:
                return u.inv(tid, "bad_expiry")
            recs.append((pct, off, exp))
        reportable = 0
        expired = 0
        for pct, off, exp in recs:
            if pct >= 25 or off is True:
                reportable += 1
                if exp < as_of:
                    expired += 1
        return {"task_id": tid, "status": "valid", "reportable_count": reportable,
                "expired_count": expired, "compliant": expired == 0,
                "person_count": len(recs)}

    def fn_check_fips(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ad = d.get("audit_date")
        if ad is None or ad == "":
            return u.need(tid, ["audit_date"])
        if not isinstance(ad, str) or u.parse_date(ad) is None:
            return u.inv(tid, "bad_date")
        ml = d.get("modules")
        if ml is None:
            return u.need(tid, ["modules"])
        if not isinstance(ml, list) or len(ml) == 0 or len(ml) > 50:
            return u.inv(tid, "bad_modules")
        mods = []
        for m in ml:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_module")
            cert = u.int_in(m.get("cert"), 1, 999999)
            osv = m.get("os")
            civ = m.get("cipher")
            if cert is None:
                return u.inv(tid, "bad_cert")
            if not isinstance(osv, str) or osv not in ("linux", "windows", "hardware"):
                return u.inv(tid, "bad_os")
            if not isinstance(civ, str) or civ not in ("aes_gcm", "cbc", "sha256"):
                return u.inv(tid, "bad_cipher")
            mods.append((cert, osv, civ))
        j = d.get("certs") if "certs" in d else None
        c = d.get("certs_csv") if "certs_csv" in d else None
        if j is None and c is None:
            return u.need(tid, ["certs"])
        if j is not None and c is not None:
            return u.inv(tid, "both_sources")
        certs = {}
        if c is not None:
            if not isinstance(c, str):
                return u.inv(tid, "bad_csv")
            hdr = ("cert", "historical", "os", "cipher")
            table = u.parse_csv(c, hdr, max_rows=50)
            if not isinstance(table, list):
                return u.inv(tid, "bad_csv")
            if table and isinstance(table[0], (list, tuple)) and tuple(table[0]) == hdr:
                table = table[1:]
            if len(table) == 0:
                return u.inv(tid, "empty_certs")
            for row in table:
                if (not isinstance(row, (list, tuple)) or len(row) != 4
                        or not all(isinstance(x, str) for x in row)):
                    return u.inv(tid, "bad_row")
                cert = u.csv_int(row[0], 1, 999999)
                hist = u.csv_bool(row[1])
                if cert is None or hist is None:
                    return u.inv(tid, "bad_row")
                if row[2] not in ("linux", "windows", "hardware"):
                    return u.inv(tid, "bad_os")
                if row[3] not in ("aes_gcm", "cbc", "sha256"):
                    return u.inv(tid, "bad_cipher")
                if cert in certs:
                    return u.inv(tid, "dup_cert")
                certs[cert] = (hist, row[2], row[3])
        else:
            if not isinstance(j, list) or len(j) == 0 or len(j) > 50:
                return u.inv(tid, "bad_certs")
            for item in j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_cert_row")
                cert = u.int_in(item.get("cert"), 1, 999999)
                hist = item.get("historical")
                osv = item.get("os")
                civ = item.get("cipher")
                if cert is None:
                    return u.inv(tid, "bad_cert")
                if not isinstance(hist, bool):
                    return u.inv(tid, "bad_hist")
                if not isinstance(osv, str) or osv not in ("linux", "windows", "hardware"):
                    return u.inv(tid, "bad_os")
                if not isinstance(civ, str) or civ not in ("aes_gcm", "cbc", "sha256"):
                    return u.inv(tid, "bad_cipher")
                if cert in certs:
                    return u.inv(tid, "dup_cert")
                certs[cert] = (hist, osv, civ)
        missing = 0
        historical = 0
        mismatch = 0
        failed = 0
        for cert, osv, civ in mods:
            rec = certs.get(cert)
            failed_here = False
            if rec is None:
                missing += 1
                failed_here = True
            else:
                if rec[0] is True:
                    historical += 1
                    failed_here = True
                if rec[1] != osv or rec[2] != civ:
                    mismatch += 1
                    failed_here = True
            if failed_here:
                failed += 1
        return {"task_id": tid, "status": "valid", "module_count": len(mods),
                "failed_count": failed, "missing_count": missing,
                "historical_count": historical, "mismatch_count": mismatch,
                "compliant": failed == 0}

    CHECK_FNS = {
        "leg-fema-pa-project-worksheet": fn_check_fema,
        "leg-ferc-tariff-intervention": fn_check_ferc,
        "leg-ferpa-directory-optout-chk": fn_check_ferpa,
        "leg-fincen-boi-control-audit": fn_check_fincen,
        "leg-fips-140-cmvp-cert-audit": fn_check_fips,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_pii(tid, d, u):
        import re
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = [k for k in ("packet_id", "release_text") if k not in d or d[k] is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d["packet_id"]) is None: return u.inv(tid, "invalid_input")
        txt = d["release_text"]
        if not isinstance(txt, str) or len(txt) > 50000: return u.inv(tid, "invalid_input")
        titles = d.get("official_titles", [])
        if titles is None: titles = []
        if not isinstance(titles, list): return u.inv(tid, "invalid_input")
        for t in titles:
            if not isinstance(t, str) or u.str_id(t, cap=120) is None: return u.inv(tid, "invalid_input")
        a = re.findall(r"\b\d{3}-\d{2}-\d{4}\b", txt)
        b = re.findall(r"(?<!\d)(?:\(\d{3}\)\s*|\d{3}-)\d{3}-\d{4}(?!\d)", txt)
        c = re.findall(r"\b\d+\s+[A-Z][A-Za-z]*\s+(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Boulevard|Blvd)\b", txt)
        e = re.findall(r"\bMED-\d{5,8}\b", txt)
        kept = sum(1 for t in titles if txt.find(t) >= 0)
        return {"task_id": tid, "status": "valid", "ssn": len(a), "phone": len(b), "address": len(c), "medical_id": len(e), "official_titles_preserved": kept}

    def fn_check_fee(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        req = ("requester_tier", "search_minutes", "review_minutes", "pages")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None: miss.append(k)
        if miss: return u.need(tid, miss)
        tier = d.get("requester_tier")
        if not isinstance(tier, str) or tier not in ("commercial", "news_edu", "other"): return u.inv(tid, "invalid_input")
        sm, rm, pg = u.int_in(d.get("search_minutes"), 0, 1000000), u.int_in(d.get("review_minutes"), 0, 1000000), u.int_in(d.get("pages"), 0, 1000000)
        if sm is None or rm is None or pg is None: return u.inv(tid, "invalid_input")
        if tier == "commercial": bs, br, bp = sm, rm, pg
        else: bs, br, bp = max(0, sm - 120), 0, max(0, pg - 100)
        sc, rc, dc = u.div_he(1000 * bs, 60), u.div_he(1000 * br, 60), 25 * bp
        return {"task_id": tid, "status": "valid", "search_cents": sc, "review_cents": rc, "duplication_cents": dc, "total_cents": sc + rc + dc}

    def fn_check_referral(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        hj = "referrals" in d and d["referrals"] is not None
        hc = "referrals_csv" in d and d["referrals_csv"] is not None
        if not hj and not hc: return u.need(tid, ["referrals"])
        header, ags, records = ("doc_id", "referral_date", "agency_code", "docket", "returned"), ("DOD", "STATE", "FBI"), []
        if hj:
            arr = d["referrals"]
            if not isinstance(arr, list) or len(arr) > 50: return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict): return u.inv(tid, "invalid_input")
                v = (u.str_id(it.get("doc_id")), u.parse_date(it.get("referral_date")), it.get("agency_code"), u.str_id(it.get("docket")), it.get("returned"))
                if v[0] is None or v[1] is None or not isinstance(v[2], str) or v[2] not in ags or v[3] is None or type(v[4]) is not bool: return u.inv(tid, "invalid_input")
                records.append(v)
        else:
            raw = d["referrals_csv"]
            if not isinstance(raw, str): return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(parsed, list): return u.inv(tid, "invalid_input")
            if parsed and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == header: parsed = parsed[1:]
            if len(parsed) > 50: return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5: return u.inv(tid, "invalid_input")
                v = (u.str_id(row[0]), u.parse_date(row[1]), row[2], u.str_id(row[3]), u.csv_bool(row[4]) if isinstance(row[4], str) else None)
                if v[0] is None or v[1] is None or not isinstance(v[2], str) or v[2] not in ags or v[3] is None or v[4] is None: return u.inv(tid, "invalid_input")
                records.append(v)
        ids = set()
        for r in records:
            if r[0] in ids: return u.inv(tid, "invalid_input")
            ids.add(r[0])
        ret = sum(1 for r in records if r[4])
        return {"task_id": tid, "status": "valid", "count": len(records), "returned": ret, "pending": len(records) - ret}

    def fn_check_vaughn(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        hj = "withheld_docs" in d and d["withheld_docs"] is not None
        hc = "withheld_docs_csv" in d and d["withheld_docs_csv"] is not None
        if not hj and not hc: return u.need(tid, ["withheld_docs"])
        header = ("doc_id", "doc_date", "author", "recipient", "pages", "exemption", "segregability")
        ex, segs, rows = tuple("(b)(%d)" % i for i in range(1, 10)), ("segregable", "non_segregable", "partial"), []
        if hj:
            arr = d["withheld_docs"]
            if not isinstance(arr, list) or len(arr) > 50: return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict): return u.inv(tid, "invalid_input")
                did, dt, au, rc = u.str_id(it.get("doc_id")), u.parse_date(it.get("doc_date")), u.str_id(it.get("author")), u.str_id(it.get("recipient"))
                pg, exv, sg = u.int_in(it.get("pages"), 1, 1000000), it.get("exemption"), it.get("segregability")
                if did is None or dt is None or au is None or rc is None or pg is None or not isinstance(exv, str) or exv not in ex or not isinstance(sg, str) or sg not in segs: return u.inv(tid, "invalid_input")
                rows.append((did, pg, sg))
        else:
            raw = d["withheld_docs_csv"]
            if not isinstance(raw, str): return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(parsed, list): return u.inv(tid, "invalid_input")
            if parsed and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == header: parsed = parsed[1:]
            if len(parsed) > 50: return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 7: return u.inv(tid, "invalid_input")
                did, dt, au, rc = u.str_id(row[0]), u.parse_date(row[1]), u.str_id(row[2]), u.str_id(row[3])
                pg, exv, sg = u.csv_int(row[4], 1, 1000000), row[5], row[6]
                if did is None or dt is None or au is None or rc is None or pg is None or not isinstance(exv, str) or exv not in ex or not isinstance(sg, str) or sg not in segs: return u.inv(tid, "invalid_input")
                rows.append((did, pg, sg))
        seen, total, partial = set(), 0, 0
        for r in rows:
            if r[0] in seen: return u.inv(tid, "invalid_input")
            seen.add(r[0]); total += r[1]
            if r[2] == "partial": partial += 1
        return {"task_id": tid, "status": "valid", "count": len(rows), "pages_total": total, "partial": partial}

    def fn_check_nexus(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = []
        if "audit_id" not in d or d["audit_id"] is None: miss.append("audit_id")
        hj, hc = "states" in d and d["states"] is not None, "states_csv" in d and d["states_csv"] is not None
        if not hj and not hc: miss.append("states")
        if miss: return u.need(tid, miss)
        if u.str_id(d["audit_id"]) is None: return u.inv(tid, "invalid_input")
        header, vals = ("state", "w2_employees", "physical_office", "qualification_status"), ("active", "pending", "lapsed", "none")
        states = ("AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC")
        rows = []
        if hj:
            arr = d["states"]
            if not isinstance(arr, list) or len(arr) > 50: return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict): return u.inv(tid, "invalid_input")
                st, w2, of, qs = it.get("state"), u.int_in(it.get("w2_employees"), 0, 10000000), it.get("physical_office"), it.get("qualification_status")
                if not isinstance(st, str) or st not in states or w2 is None or type(of) is not bool or not isinstance(qs, str) or qs not in vals: return u.inv(tid, "invalid_input")
                rows.append((st, w2, of, qs))
        else:
            raw = d["states_csv"]
            if not isinstance(raw, str): return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(parsed, list): return u.inv(tid, "invalid_input")
            if parsed and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == header: parsed = parsed[1:]
            if len(parsed) > 50: return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 4: return u.inv(tid, "invalid_input")
                st, w2, qs = row[0], u.csv_int(row[1], 0, 10000000), row[3]
                of = u.csv_bool(row[2]) if isinstance(row[2], str) else None
                if not isinstance(st, str) or st not in states or w2 is None or of is None or not isinstance(qs, str) or qs not in vals: return u.inv(tid, "invalid_input")
                rows.append((st, w2, of, qs))
        seen = set()
        for r in rows:
            if r[0] in seen: return u.inv(tid, "invalid_input")
            seen.add(r[0])
        nexus = [r for r in rows if r[1] > 0 or r[2]]
        active = sum(1 for r in nexus if r[3] == "active")
        return {"task_id": tid, "status": "valid", "nexus_count": len(nexus), "active_count": active, "unregistered_count": len(nexus) - active}

    CHECK_FNS = {
        "leg-foia-exemption6-pii-redact": fn_check_pii,
        "leg-foia-fee-waiver-cost-calc": fn_check_fee,
        "leg-foia-multiagency-referral": fn_check_referral,
        "leg-foia-vaughn-index-audit": fn_check_vaughn,
        "leg-foreign-qual-nexus-audit": fn_check_nexus,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_fsma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("tlc", "quantity", "unit", "location", "prior_ref")
        recs = []
        if "shipments_csv" in d:
            text = d["shipments_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(text, hdr, max_rows=50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_input")
            for r in table:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_input")
                recs.append((u.str_id(r[0], cap=80), u.csv_int(r[1], 1, 1000000),
                             u.str_id(r[2], cap=20), u.str_id(r[3], cap=40),
                             u.str_id(r[4], cap=80)))
        elif "shipments" in d:
            arr = d["shipments"]
            if not isinstance(arr, list) or len(arr) == 0:
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                recs.append((u.str_id(item.get("tlc"), cap=80),
                             u.int_in(item.get("quantity"), 1, 1000000),
                             u.str_id(item.get("unit"), cap=20),
                             u.str_id(item.get("location"), cap=40),
                             u.str_id(item.get("prior_ref"), cap=80)))
        else:
            return u.need(tid, ["shipments_csv"])
        bad = 0
        breaks = 0
        prior_tlcs = []
        for a, b, c, e, f in recs:
            if None in (a, b, c, e, f):
                bad += 1
            if a is not None and f is not None and f != "ROOT" and f not in prior_tlcs:
                breaks += 1
            if a is not None:
                prior_tlcs.append(a)
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(recs),
            "missing_fields": bad,
            "chain_breaks": breaks,
            "compliant": bad == 0 and breaks == 0,
        }

    def fn_check_fta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("trip_id", "scheduled_min", "actual_min", "status")
        recs = []
        if "trips_csv" in d:
            raw = d["trips_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, hdr, max_rows=50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_input")
            for r in table:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                a = u.str_id(r[0], cap=60)
                b = u.csv_int(r[1], 0, 2000)
                c = u.csv_int(r[2], 0, 2000)
                e = u.str_id(r[3], cap=20)
                if a is None or b is None or c is None or e not in ("completed", "missed", "denied"):
                    return u.inv(tid, "bad_input")
                recs.append((b, c, e))
        elif "trips" in d:
            arr = d["trips"]
            if not isinstance(arr, list) or len(arr) == 0:
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                a = u.str_id(item.get("trip_id"), cap=60)
                b = u.int_in(item.get("scheduled_min"), 0, 2000)
                c = u.int_in(item.get("actual_min"), 0, 2000)
                e = u.str_id(item.get("status"), cap=20)
                if a is None or b is None or c is None or e not in ("completed", "missed", "denied"):
                    return u.inv(tid, "bad_input")
                recs.append((b, c, e))
        else:
            return u.need(tid, ["trips_csv"])
        n = len(recs)
        ot = 0
        ms = 0
        dn = 0
        for b, c, e in recs:
            if e == "completed" and abs(c - b) <= 30:
                ot += 1
            elif e == "missed":
                ms += 1
            elif e == "denied":
                dn += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": n,
            "on_time": ot,
            "on_time_pct": u.div_he(ot * 100, n),
            "missed": ms,
            "missed_pct": u.div_he(ms * 100, n),
            "denied": dn,
            "denial_violation": dn > 0,
            "compliant": dn == 0,
        }

    def fn_check_ftc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "posts" not in d:
            return u.need(tid, ["posts"])
        arr = d["posts"]
        if not isinstance(arr, list) or len(arr) == 0:
            return u.inv(tid, "bad_input")
        ok_plats = ("instagram", "tiktok", "youtube", "x", "facebook")
        n = 0
        npaid = 0
        nviol = 0
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            plat = u.str_id(item.get("platform"), cap=40)
            body = u.str_id(item.get("text"), cap=500)
            mat = item.get("material")
            if plat not in ok_plats or body is None or type(mat) is not bool:
                return u.inv(tid, "bad_input")
            n += 1
            if mat:
                npaid += 1
                low = body.lower()
                pos = -1
                for tok in ("#ad", "#sponsored", "paid partnership", "sponsored", "ad:"):
                    q = low.find(tok)
                    if q != -1 and (pos == -1 or q < pos):
                        pos = q
                q2 = (" " + low + " ").find(" ad ")
                if q2 != -1 and (pos == -1 or q2 < pos):
                    pos = q2
                if pos < 0 or pos >= 100:
                    nviol += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": n,
            "paid": npaid,
            "violations": nviol,
            "compliant": nviol == 0,
        }

    def fn_check_gaming(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        if "patrons_csv" not in d and "patrons" not in d:
            absent.append("patrons_csv")
        if "exclusions" not in d:
            absent.append("exclusions")
        if absent:
            return u.need(tid, sorted(absent))
        exclusions = d["exclusions"]
        if not isinstance(exclusions, list):
            return u.inv(tid, "bad_input")
        keys = set()
        for item in exclusions:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            nm = u.str_id(item.get("name"), cap=80)
            dob = u.parse_date(item.get("dob"))
            ssn = item.get("ssn4")
            if nm is None or dob is None:
                return u.inv(tid, "bad_input")
            if not isinstance(ssn, str) or len(ssn) != 4 or not all("0" <= ch <= "9" for ch in ssn):
                return u.inv(tid, "bad_input")
            keys.add((nm.strip().lower(), dob.isoformat(), ssn))
        hdr = ("pid", "name", "dob", "ssn4", "active", "payout", "promo")
        data = []
        if "patrons_csv" in d:
            text = d["patrons_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(text, hdr, max_rows=50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_input")
            for r in table:
                if not isinstance(r, list) or len(r) != 7:
                    return u.inv(tid, "bad_input")
                pid = u.str_id(r[0], cap=40)
                nm = u.str_id(r[1], cap=80)
                dob = u.parse_date(r[2])
                ssn = r[3]
                act = u.csv_bool(r[4])
                pay = u.csv_bool(r[5])
                pro = u.csv_bool(r[6])
                if pid is None or nm is None or dob is None or act is None or pay is None or pro is None:
                    return u.inv(tid, "bad_input")
                if not isinstance(ssn, str) or len(ssn) != 4 or not all("0" <= ch <= "9" for ch in ssn):
                    return u.inv(tid, "bad_input")
                data.append((nm.strip().lower(), dob.isoformat(), ssn, act, pay, pro))
        elif "patrons" in d:
            arr = d["patrons"]
            if not isinstance(arr, list) or len(arr) == 0:
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                pid = u.str_id(item.get("pid"), cap=40)
                nm = u.str_id(item.get("name"), cap=80)
                dob = u.parse_date(item.get("dob"))
                ssn = item.get("ssn4")
                act = item.get("active")
                pay = item.get("payout")
                pro = item.get("promo")
                if pid is None or nm is None or dob is None:
                    return u.inv(tid, "bad_input")
                if type(act) is not bool or type(pay) is not bool or type(pro) is not bool:
                    return u.inv(tid, "bad_input")
                if not isinstance(ssn, str) or len(ssn) != 4 or not all("0" <= ch <= "9" for ch in ssn):
                    return u.inv(tid, "bad_input")
                data.append((nm.strip().lower(), dob.isoformat(), ssn, act, pay, pro))
        hits = 0
        bad = 0
        for nm, dob, ssn, act, pay, pro in data:
            if (nm, dob, ssn) in keys:
                hits += 1
                if act or pay or pro:
                    bad += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(data),
            "excluded_matches": hits,
            "violations": bad,
            "compliant": bad == 0,
        }

    def fn_check_cert(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for key in ("entity_name", "closing_date"):
            if key not in d:
                absent.append(key)
        if "certs_csv" not in d and "certs" not in d:
            absent.append("certs_csv")
        if absent:
            return u.need(tid, sorted(absent))
        entity = u.str_id(d.get("entity_name"), cap=120)
        closing = u.parse_date(d.get("closing_date"))
        if entity is None or closing is None:
            return u.inv(tid, "bad_input")
        hdr = ("state", "entity_name", "issued_date", "required")
        rows_out = []
        if "certs_csv" in d:
            text = d["certs_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(text, hdr, max_rows=50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_input")
            for r in table:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                a = u.str_id(r[0], cap=20)
                b = u.str_id(r[1], cap=120)
                c = u.parse_date(r[2])
                e = u.csv_bool(r[3])
                if a is None or b is None or c is None or e is None:
                    return u.inv(tid, "bad_input")
                rows_out.append((a, b, c, e))
        elif "certs" in d:
            arr = d["certs"]
            if not isinstance(arr, list) or len(arr) == 0:
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                a = u.str_id(item.get("state"), cap=20)
                b = u.str_id(item.get("entity_name"), cap=120)
                c = u.parse_date(item.get("issued_date"))
                e = item.get("required")
                if a is None or b is None or c is None or type(e) is not bool:
                    return u.inv(tid, "bad_input")
                rows_out.append((a, b, c, e))
        req_n = 0
        bad_n = 0
        states = []
        for a, b, c, e in rows_out:
            if not e:
                continue
            req_n += 1
            fail = b != entity
            delta = (closing - c).days
            if delta < 0 or delta > 30:
                fail = True
            if a in states:
                fail = True
            else:
                states.append(a)
            if fail:
                bad_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(rows_out),
            "required": req_n,
            "violations": bad_n,
            "compliant": bad_n == 0,
        }

    CHECK_FNS = {
        "leg-fsma-204-kde-tlc-audit": fn_check_fsma,
        "leg-fta-paratransit-otp-audit": fn_check_fta,
        "leg-ftc-endorsement-disclosure": fn_check_ftc,
        "leg-gaming-self-exclude-audit": fn_check_gaming,
        "leg-good-standing-cert-fresh": fn_check_cert,
    }
    return CHECK_FNS


def _init_b3():
    def c_closeout(tid, d, u):
        fields = ("contract", "rates_ok", "patent_ok", "prop_ok", "voucher", "release_ok")
        if not isinstance(d, dict) or type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in fields for k in d.keys()):
            return u.inv(tid, "bad_shape")
        missing = [k for k in fields if (k not in d) or (d[k] is None)]
        if missing:
            return u.need(tid, missing)
        cid = u.str_id(d["contract"], 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        if not all(type(d[k]) is bool for k in ("rates_ok", "patent_ok", "prop_ok", "release_ok")):
            return u.inv(tid, "bad_bool")
        bal = u.int_in(d["voucher"], -10**12, 10**12)
        if bal is None:
            return u.inv(tid, "bad_int")
        bad = sum(1 for k in ("rates_ok", "patent_ok", "prop_ok", "release_ok") if not d[k])
        bad += 0 if bal == 0 else 1
        return {
            "task_id": tid, "status": "valid", "contract": cid,
            "ready": bad == 0, "blockers": bad, "voucher_ok": bal == 0,
            "rates_ok": d["rates_ok"], "patent_ok": d["patent_ok"],
            "prop_ok": d["prop_ok"], "release_ok": d["release_ok"], "far": "4.804",
        }

    def c_foia(tid, d, u):
        refs = {"CA": "CA Gov 6254(k)", "TX": "TX Gov 552.110", "NY": "NY Pub Off 87(2)(d)", "FL": "FL Stat 119.07(1)(c)", "WA": "WA RCW 42.56.210"}
        keys = ("contract", "state", "clause", "marked")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not all(k in keys for k in d.keys()):
            return u.inv(tid, "bad_shape")
        need = [k for k in keys if d.get(k) is None]
        if need:
            return u.need(tid, need)
        cid = u.str_id(d["contract"], 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        st = u.str_id(d["state"], 8)
        if st is None or st not in refs:
            return u.inv(tid, "bad_state")
        cl = u.str_id(d["clause"], 20)
        if cl is None or cl not in ("blanket", "marked", "none"):
            return u.inv(tid, "bad_enum")
        mk = d["marked"]
        if type(mk) is not bool:
            return u.inv(tid, "bad_bool")
        if cl == "blanket":
            fl, cf = "conflict", True
        elif cl == "none":
            fl, cf = "no_claim", False
        elif mk is True:
            fl, cf = "marked_ok", False
        else:
            fl, cf = "conflict", True
        return {
            "task_id": tid, "status": "valid", "contract": cid,
            "state": st, "statute": refs[st], "flag": fl,
            "conflict": cf, "marked": mk,
        }

    def c_legend(tid, d, u):
        names = ("packet", "contract", "contractor", "rights", "legend")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in names for k in d.keys()):
            return u.inv(tid, "bad_shape")
        lack = [k for k in names if k not in d or d[k] is None]
        if lack:
            return u.need(tid, lack)
        pk = u.str_id(d["packet"], 40)
        if pk is None:
            return u.inv(tid, "bad_id")
        con = u.str_id(d["contract"], 40)
        if con is None:
            return u.inv(tid, "bad_id")
        vendor = u.str_id(d["contractor"], 60)
        if vendor is None:
            return u.inv(tid, "bad_id")
        rt = u.str_id(d["rights"], 20)
        if rt is None or rt not in ("limited", "restricted", "gpr"):
            return u.inv(tid, "bad_enum")
        if rt == "limited":
            label = "LIMITED RIGHTS"
        elif rt == "restricted":
            label = "RESTRICTED RIGHTS"
        else:
            label = "GOVERNMENT PURPOSE RIGHTS"
        lg = u.str_id(d["legend"], 240)
        if lg is None:
            return u.inv(tid, "bad_legend")
        want = label + ": " + con + " / " + vendor
        leg_ok = lg == want
        c_ok = con in lg
        n_ok = vendor in lg
        return {
            "task_id": tid, "status": "valid", "packet": pk, "rights": rt,
            "legend_ok": leg_ok, "contract_ok": c_ok, "name_ok": n_ok,
            "pass": leg_ok and c_ok and n_ok, "expected_len": len(want),
        }

    def c_lease(tid, d, u):
        keys = ("lease", "base", "cpi0", "cpi1", "tax0", "tax1", "share")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not all(k in keys for k in d.keys()):
            return u.inv(tid, "bad_shape")
        gaps = [k for k in keys if d.get(k) is None]
        if gaps:
            return u.need(tid, gaps)
        lid = u.str_id(d["lease"], 40)
        if lid is None:
            return u.inv(tid, "bad_id")
        vals = []
        bounds = (("base", 0, 10**12), ("cpi0", 1, 10**6), ("cpi1", 1, 10**6),
                  ("tax0", 0, 10**12), ("tax1", 0, 10**12), ("share", 0, 10000))
        for name, lo, hi in bounds:
            v = u.int_in(d[name], lo, hi)
            if v is None:
                return u.inv(tid, "bad_int")
            vals.append(v)
        b, c0, c1, t0, t1, sh = vals
        ops2 = u.div_he(b * c1, c0)
        adj = u.div_he((t1 - t0) * sh, 10000)
        tot = ops2 + adj
        return {
            "task_id": tid, "status": "valid", "lease": lid, "ops": ops2,
            "tax_adj": adj, "total": tot, "esc": tot - b,
        }

    def c_option(tid, d, u):
        from datetime import timedelta
        fields = ("contract", "expires", "base", "uplift")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in fields for k in d.keys()):
            return u.inv(tid, "bad_shape")
        absent = [k for k in fields if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cid = u.str_id(d["contract"], 40)
        if cid is None:
            return u.inv(tid, "bad_id")
        dt = u.parse_date(d["expires"])
        if dt is None:
            return u.inv(tid, "bad_date")
        b = u.int_in(d["base"], 0, 10**12)
        if b is None:
            return u.inv(tid, "bad_int")
        up = u.int_in(d["uplift"], 0, 5000)
        if up is None:
            return u.inv(tid, "bad_int")
        factor = 10000 + up
        vals = [b]
        cur = b
        for _ in range(4):
            cur = u.div_he(cur * factor, 10000)
            vals.append(cur)
        return {
            "task_id": tid, "status": "valid", "contract": cid, "expires": dt.isoformat(),
            "notice30": (dt - timedelta(days=30)).isoformat(),
            "notice60": (dt - timedelta(days=60)).isoformat(),
            "p0": vals[0], "p1": vals[1], "p2": vals[2], "p3": vals[3], "p4": vals[4],
        }

    CHECK_FNS = {
        "leg-gov-closeout-release-audit": c_closeout,
        "leg-gov-foia-carveout-clause": c_foia,
        "leg-gov-ip-data-rights-legend": c_legend,
        "leg-gov-lease-gsa-escalation": c_lease,
        "leg-gov-option-year-exercise": c_option,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Disaster recovery force-account labor & equipment CSV to FEMA PA 75/25": "leg-fema-pa-project-worksheet",
  "FERC electric/gas tariff filing notice log to 21d intervention & 60d .ics": "leg-ferc-tariff-intervention",
  "University student export CSV + FERPA opt-out flags to disclosure audit": "leg-ferpa-directory-optout-chk",
  "Entity cap table + officer roster JSON to FinCEN BOI >=25% & control": "leg-fincen-boi-control-audit",
  "Crypto module config JSON + CMVP cert CSV to active FIPS 140-2/3 audit": "leg-fips-140-cmvp-cert-audit",
  "FOIA release packet text + Exemption 6/7(C) rules to residual PII scan": "leg-foia-exemption6-pii-redact",
  "FOIA search/review/duplication hours + requester tier to fee-estimate": "leg-foia-fee-waiver-cost-calc",
  "FOIA inter-agency consultation & referral log CSV to SLA tracking JSON": "leg-foia-multiagency-referral",
  "FOIA withheld-document metadata CSV to Vaughn Index & Exemption audit": "leg-foia-vaughn-index-audit",
  "Payroll/sales state nexus CSV vs Secretary of State registrations audit": "leg-foreign-qual-nexus-audit",
  "Food supply-chain lot shipments CSV to FDA FSMA 204 KDE & TLC parity": "leg-fsma-204-kde-tlc-audit",
  "ADA paratransit trip pickup/dropoff CSV to FTA on-time & zero-denial JSON": "leg-fta-paratransit-otp-audit",
  "Influencer/affiliate post copy & metadata JSON to FTC #ad clarity audit": "leg-ftc-endorsement-disclosure",
  "Gaming patron sign-up/promo CSV vs state Self-Exclusion list to block JSON": "leg-gaming-self-exclude-audit",
  "Entity closing checklist + Certificates of Good Standing CSV to 30d age": "leg-good-standing-cert-fresh",
  "Completed federal contract packet to FAR 4.804 closeout readiness JSON": "leg-gov-closeout-release-audit",
  "Public agency vendor contract to state open-records & confidentiality check": "leg-gov-foia-carveout-clause",
  "Technical data deliverable packet to DFARS 252.227-7013 legend audit JSON": "leg-gov-ip-data-rights-legend",
  "Federal GSA building lease text + CPI tax bill to operating-cost escalation": "leg-gov-lease-gsa-escalation",
  "Multi-year government contract option schedule to FAR 17.207 notice .ics": "leg-gov-option-year-exercise"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
