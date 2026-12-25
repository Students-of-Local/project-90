#!/usr/bin/env python3
"""Deterministic renderer for leg-fema-pa-project-worksheet."""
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
    def fn_render_fema(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        pd_raw = d.get("project_date")
        if pd_raw is None or pd_raw == "":
            return u.need(tid, ["project_date"])
        if not isinstance(pd_raw, str) or u.parse_date(pd_raw) is None:
            return u.inv(tid, "bad_date")
        has_j = "lines" in d and d.get("lines") is not None
        has_c = "lines_csv" in d and d.get("lines_csv") is not None
        if not has_j and not has_c:
            return u.need(tid, ["lines"])
        if has_j and has_c:
            return u.inv(tid, "both_sources")
        recs = []
        if has_c:
            raw = d.get("lines_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = ("kind", "hours", "rate_cents", "approved")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_csv")
            if not rows:
                return u.inv(tid, "empty_rows")
            for row in rows:
                if (not isinstance(row, (list, tuple)) or len(row) != 4
                        or not all(isinstance(x, str) for x in row)):
                    return u.inv(tid, "bad_row")
                kind = row[0]
                if kind not in ("regular", "overtime", "equipment"):
                    return u.inv(tid, "bad_kind")
                h = u.csv_int(row[1], 0, 10000)
                r = u.csv_int(row[2], 0, 100000000)
                a = u.csv_bool(row[3])
                if h is None or r is None or a is None:
                    return u.inv(tid, "bad_row")
                recs.append((kind, h, r, a))
        else:
            lst = d.get("lines")
            if not isinstance(lst, list) or not lst or len(lst) > 50:
                return u.inv(tid, "bad_lines")
            for it in lst:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_line")
                kind = it.get("kind")
                if not isinstance(kind, str) or kind not in ("regular", "overtime", "equipment"):
                    return u.inv(tid, "bad_kind")
                h = u.int_in(it.get("hours"), 0, 10000)
                r = u.int_in(it.get("rate_cents"), 0, 100000000)
                a = it.get("approved")
                if h is None or r is None or not isinstance(a, bool):
                    return u.inv(tid, "bad_line")
                recs.append((kind, h, r, a))
        total = 0
        inelig = 0
        for kind, h, r, a in recs:
            if kind == "overtime" and not a:
                inelig += 1
            else:
                total += h * r
        fed = u.div_he(total * 75, 100)
        return {"task_id": tid, "status": "valid", "eligible_cents": total,
                "federal_cents": fed, "nonfederal_cents": total - fed,
                "ineligible_count": inelig, "line_count": len(recs)}

    def fn_render_ferc(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fd_raw = d.get("filing_date")
        if fd_raw is None or fd_raw == "":
            return u.need(tid, ["filing_date"])
        if not isinstance(fd_raw, str):
            return u.inv(tid, "bad_date")
        fd = u.parse_date(fd_raw)
        if fd is None:
            return u.inv(tid, "bad_date")
        h_raw = d.get("holidays")
        hols = set()
        if h_raw is not None:
            if not isinstance(h_raw, list) or len(h_raw) > 50:
                return u.inv(tid, "bad_holidays")
            for x in h_raw:
                if not isinstance(x, str):
                    return u.inv(tid, "bad_holiday")
                hd = u.parse_date(x)
                if hd is None:
                    return u.inv(tid, "bad_holiday")
                hols.add(hd)
        c = fd + timedelta(days=21)
        cs = 0
        while c.weekday() >= 5 or c in hols:
            c += timedelta(days=1)
            cs += 1
        e = fd + timedelta(days=60)
        es = 0
        while e.weekday() >= 5 or e in hols:
            e += timedelta(days=1)
            es += 1
        return {"task_id": tid, "status": "valid", "comment_ordinal": c.toordinal(),
                "effective_ordinal": e.toordinal(), "comment_shift": cs,
                "effective_shift": es, "comment_days": 21 + cs,
                "effective_days": 60 + es}

    def fn_render_ferpa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ad_raw = d.get("audit_date")
        if ad_raw is None or ad_raw == "":
            return u.need(tid, ["audit_date"])
        if not isinstance(ad_raw, str) or u.parse_date(ad_raw) is None:
            return u.inv(tid, "bad_date")
        has_j = "students" in d and d.get("students") is not None
        has_c = "students_csv" in d and d.get("students_csv") is not None
        if not has_j and not has_c:
            return u.need(tid, ["students"])
        if has_j and has_c:
            return u.inv(tid, "both_sources")
        recs = []
        if has_c:
            raw = d.get("students_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = ("id", "optout", "export", "consent", "basis", "logs")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_csv")
            if not rows:
                return u.inv(tid, "empty_rows")
            for row in rows:
                if (not isinstance(row, (list, tuple)) or len(row) != 6
                        or not all(isinstance(x, str) for x in row)):
                    return u.inv(tid, "bad_row")
                sid = u.str_id(row[0], cap=40)
                opt = u.csv_bool(row[1])
                exp = row[2]
                con = u.csv_bool(row[3])
                basis = row[4]
                lg = u.csv_int(row[5], 0, 1000)
                if sid is None or opt is None or con is None or lg is None:
                    return u.inv(tid, "bad_row")
                if exp not in ("public", "alumni", "internal"):
                    return u.inv(tid, "bad_export")
                if len(basis) > 40:
                    return u.inv(tid, "bad_basis")
                recs.append((sid, opt, exp, con, basis, lg))
        else:
            lst = d.get("students")
            if not isinstance(lst, list) or not lst or len(lst) > 50:
                return u.inv(tid, "bad_students")
            for it in lst:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_student")
                sid = u.str_id(it.get("id"), cap=40)
                opt = it.get("optout")
                exp = it.get("export")
                con = it.get("consent")
                basis = it.get("basis")
                lg = u.int_in(it.get("logs"), 0, 1000)
                if sid is None or not isinstance(opt, bool) or not isinstance(con, bool) or lg is None:
                    return u.inv(tid, "bad_student")
                if not isinstance(exp, str) or exp not in ("public", "alumni", "internal"):
                    return u.inv(tid, "bad_export")
                if not isinstance(basis, str) or len(basis) > 40:
                    return u.inv(tid, "bad_basis")
                recs.append((sid, opt, exp, con, basis, lg))
        leaks = 0
        bad_basis = 0
        logs_total = 0
        for sid, opt, exp, con, basis, lg in recs:
            if opt and exp in ("public", "alumni"):
                leaks += 1
            if lg > 0 and not con and basis != "34 CFR 99.31":
                bad_basis += 1
            logs_total += lg
        return {"task_id": tid, "status": "valid", "leak_count": leaks,
                "missing_basis_count": bad_basis,
                "compliant": leaks == 0 and bad_basis == 0,
                "record_count": len(recs), "log_total": logs_total}

    def fn_render_fincen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        as_raw = d.get("as_of")
        if as_raw is None or as_raw == "":
            return u.need(tid, ["as_of"])
        if not isinstance(as_raw, str):
            return u.inv(tid, "bad_date")
        as_of = u.parse_date(as_raw)
        if as_of is None:
            return u.inv(tid, "bad_date")
        lst = d.get("people")
        if lst is None:
            return u.need(tid, ["people"])
        if not isinstance(lst, list) or not lst or len(lst) > 50:
            return u.inv(tid, "bad_people")
        recs = []
        for it in lst:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_person")
            pct = u.int_in(it.get("pct"), 0, 100)
            off = it.get("officer")
            exp_raw = it.get("id_exp")
            if pct is None or not isinstance(off, bool) or not isinstance(exp_raw, str):
                return u.inv(tid, "bad_person")
            exp = u.parse_date(exp_raw)
            if exp is None:
                return u.inv(tid, "bad_expiry")
            recs.append((pct, off, exp))
        rep = 0
        expired = 0
        for pct, off, exp in recs:
            if pct >= 25 or off:
                rep += 1
                if exp < as_of:
                    expired += 1
        return {"task_id": tid, "status": "valid", "reportable_count": rep,
                "expired_count": expired, "compliant": expired == 0,
                "person_count": len(recs)}

    def fn_render_fips(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ad_raw = d.get("audit_date")
        if ad_raw is None or ad_raw == "":
            return u.need(tid, ["audit_date"])
        if not isinstance(ad_raw, str) or u.parse_date(ad_raw) is None:
            return u.inv(tid, "bad_date")
        mods_raw = d.get("modules")
        if mods_raw is None:
            return u.need(tid, ["modules"])
        if not isinstance(mods_raw, list) or not mods_raw or len(mods_raw) > 50:
            return u.inv(tid, "bad_modules")
        mods = []
        for it in mods_raw:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_module")
            cert = u.int_in(it.get("cert"), 1, 999999)
            osv = it.get("os")
            civ = it.get("cipher")
            if cert is None:
                return u.inv(tid, "bad_cert")
            if not isinstance(osv, str) or osv not in ("linux", "windows", "hardware"):
                return u.inv(tid, "bad_os")
            if not isinstance(civ, str) or civ not in ("aes_gcm", "cbc", "sha256"):
                return u.inv(tid, "bad_cipher")
            mods.append((cert, osv, civ))
        has_j = "certs" in d and d.get("certs") is not None
        has_c = "certs_csv" in d and d.get("certs_csv") is not None
        if not has_j and not has_c:
            return u.need(tid, ["certs"])
        if has_j and has_c:
            return u.inv(tid, "both_sources")
        certs = {}
        if has_c:
            raw = d.get("certs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = ("cert", "historical", "os", "cipher")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_csv")
            if not rows:
                return u.inv(tid, "empty_certs")
            for row in rows:
                if (not isinstance(row, (list, tuple)) or len(row) != 4
                        or not all(isinstance(x, str) for x in row)):
                    return u.inv(tid, "bad_row")
                cert = u.csv_int(row[0], 1, 999999)
                hist = u.csv_bool(row[1])
                osv = row[2]
                civ = row[3]
                if cert is None or hist is None:
                    return u.inv(tid, "bad_row")
                if osv not in ("linux", "windows", "hardware"):
                    return u.inv(tid, "bad_os")
                if civ not in ("aes_gcm", "cbc", "sha256"):
                    return u.inv(tid, "bad_cipher")
                if cert in certs:
                    return u.inv(tid, "dup_cert")
                certs[cert] = (hist, osv, civ)
        else:
            lst = d.get("certs")
            if not isinstance(lst, list) or not lst or len(lst) > 50:
                return u.inv(tid, "bad_certs")
            for it in lst:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_cert_row")
                cert = u.int_in(it.get("cert"), 1, 999999)
                hist = it.get("historical")
                osv = it.get("os")
                civ = it.get("cipher")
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
            ok = True
            rec = certs.get(cert)
            if rec is None:
                missing += 1
                ok = False
            else:
                if rec[0]:
                    historical += 1
                    ok = False
                if rec[1] != osv or rec[2] != civ:
                    mismatch += 1
                    ok = False
            if not ok:
                failed += 1
        return {"task_id": tid, "status": "valid", "module_count": len(mods),
                "failed_count": failed, "missing_count": missing,
                "historical_count": historical, "mismatch_count": mismatch,
                "compliant": failed == 0}

    RENDER_FNS = {
        "leg-fema-pa-project-worksheet": fn_render_fema,
        "leg-ferc-tariff-intervention": fn_render_ferc,
        "leg-ferpa-directory-optout-chk": fn_render_ferpa,
        "leg-fincen-boi-control-audit": fn_render_fincen,
        "leg-fips-140-cmvp-cert-audit": fn_render_fips,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_pii(tid, d, u):
        import re
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = [k for k in ("packet_id", "release_text") if k not in d or d.get(k) is None]
        if miss: return u.need(tid, miss)
        if u.str_id(d.get("packet_id")) is None or not isinstance(d.get("release_text"), str): return u.inv(tid, "invalid_input")
        txt = d.get("release_text")
        if len(txt) > 50000: return u.inv(tid, "invalid_input")
        titles = d.get("official_titles", [])
        if titles is None: titles = []
        if not isinstance(titles, list): return u.inv(tid, "invalid_input")
        for t in titles:
            if not isinstance(t, str) or u.str_id(t, cap=120) is None: return u.inv(tid, "invalid_input")
        ssn = len(re.findall(r"\b\d{3}-\d{2}-\d{4}\b", txt))
        phone = len(re.findall(r"(?<!\d)(?:\(\d{3}\)\s*|\d{3}-)\d{3}-\d{4}(?!\d)", txt))
        addr = len(re.findall(r"\b\d+\s+[A-Z][A-Za-z]*\s+(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Boulevard|Blvd)\b", txt))
        med = len(re.findall(r"\bMED-\d{5,8}\b", txt))
        kept = sum(1 for t in titles if t in txt)
        return {"task_id": tid, "status": "valid", "ssn": ssn, "phone": phone, "address": addr, "medical_id": med, "official_titles_preserved": kept}

    def fn_render_fee(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        req = ("requester_tier", "search_minutes", "review_minutes", "pages")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss: return u.need(tid, miss)
        tier = d.get("requester_tier")
        if not isinstance(tier, str) or tier not in ("commercial", "news_edu", "other"): return u.inv(tid, "invalid_input")
        sm, rm, pg = u.int_in(d.get("search_minutes"), 0, 1000000), u.int_in(d.get("review_minutes"), 0, 1000000), u.int_in(d.get("pages"), 0, 1000000)
        if sm is None or rm is None or pg is None: return u.inv(tid, "invalid_input")
        if tier == "commercial": bs, br, bp = sm, rm, pg
        else: bs, br, bp = max(0, sm - 120), 0, max(0, pg - 100)
        sc, rc, dc = u.div_he(1000 * bs, 60), u.div_he(1000 * br, 60), 25 * bp
        return {"task_id": tid, "status": "valid", "search_cents": sc, "review_cents": rc, "duplication_cents": dc, "total_cents": sc + rc + dc}

    def fn_render_referral(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        hj = "referrals" in d and d.get("referrals") is not None
        hc = "referrals_csv" in d and d.get("referrals_csv") is not None
        if not hj and not hc: return u.need(tid, ["referrals"])
        header, ags, rows = ("doc_id", "referral_date", "agency_code", "docket", "returned"), ("DOD", "STATE", "FBI"), []
        if hj:
            arr = d.get("referrals")
            if not isinstance(arr, list) or len(arr) > 50: return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict): return u.inv(tid, "invalid_input")
                did, dt, ag, dk, rt = u.str_id(it.get("doc_id")), u.parse_date(it.get("referral_date")), it.get("agency_code"), u.str_id(it.get("docket")), it.get("returned")
                if did is None or dt is None or not isinstance(ag, str) or ag not in ags or dk is None or type(rt) is not bool: return u.inv(tid, "invalid_input")
                rows.append((did, dt, ag, dk, rt))
        else:
            raw = d.get("referrals_csv")
            if not isinstance(raw, str): return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(parsed, list): return u.inv(tid, "invalid_input")
            if parsed and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == header: parsed = parsed[1:]
            if len(parsed) > 50: return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5: return u.inv(tid, "invalid_input")
                did, dt, ag, dk = u.str_id(row[0]), u.parse_date(row[1]), row[2], u.str_id(row[3])
                rt = u.csv_bool(row[4]) if isinstance(row[4], str) else None
                if did is None or dt is None or not isinstance(ag, str) or ag not in ags or dk is None or rt is None: return u.inv(tid, "invalid_input")
                rows.append((did, dt, ag, dk, rt))
        seen = set()
        for r in rows:
            if r[0] in seen: return u.inv(tid, "invalid_input")
            seen.add(r[0])
        ret = sum(1 for r in rows if r[4])
        return {"task_id": tid, "status": "valid", "count": len(rows), "returned": ret, "pending": len(rows) - ret}

    def fn_render_vaughn(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        hj = "withheld_docs" in d and d.get("withheld_docs") is not None
        hc = "withheld_docs_csv" in d and d.get("withheld_docs_csv") is not None
        if not hj and not hc: return u.need(tid, ["withheld_docs"])
        header = ("doc_id", "doc_date", "author", "recipient", "pages", "exemption", "segregability")
        ex, segs, rows = tuple("(b)(%d)" % i for i in range(1, 10)), ("segregable", "non_segregable", "partial"), []
        if hj:
            arr = d.get("withheld_docs")
            if not isinstance(arr, list) or len(arr) > 50: return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict): return u.inv(tid, "invalid_input")
                did, dt, au, rc = u.str_id(it.get("doc_id")), u.parse_date(it.get("doc_date")), u.str_id(it.get("author")), u.str_id(it.get("recipient"))
                pg, exv, sg = u.int_in(it.get("pages"), 1, 1000000), it.get("exemption"), it.get("segregability")
                if did is None or dt is None or au is None or rc is None or pg is None or not isinstance(exv, str) or exv not in ex or not isinstance(sg, str) or sg not in segs: return u.inv(tid, "invalid_input")
                rows.append((did, pg, sg))
        else:
            raw = d.get("withheld_docs_csv")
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

    def fn_render_nexus(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "invalid_input")
        miss = []
        if "audit_id" not in d or d.get("audit_id") is None: miss.append("audit_id")
        hj, hc = "states" in d and d.get("states") is not None, "states_csv" in d and d.get("states_csv") is not None
        if not hj and not hc: miss.append("states")
        if miss: return u.need(tid, miss)
        if u.str_id(d.get("audit_id")) is None: return u.inv(tid, "invalid_input")
        header, vals = ("state", "w2_employees", "physical_office", "qualification_status"), ("active", "pending", "lapsed", "none")
        states = ("AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC")
        rows = []
        if hj:
            arr = d.get("states")
            if not isinstance(arr, list) or len(arr) > 50: return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict): return u.inv(tid, "invalid_input")
                st, w2, of, qs = it.get("state"), u.int_in(it.get("w2_employees"), 0, 10000000), it.get("physical_office"), it.get("qualification_status")
                if not isinstance(st, str) or st not in states or w2 is None or type(of) is not bool or not isinstance(qs, str) or qs not in vals: return u.inv(tid, "invalid_input")
                rows.append((st, w2, of, qs))
        else:
            raw = d.get("states_csv")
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

    RENDER_FNS = {
        "leg-foia-exemption6-pii-redact": fn_render_pii,
        "leg-foia-fee-waiver-cost-calc": fn_render_fee,
        "leg-foia-multiagency-referral": fn_render_referral,
        "leg-foia-vaughn-index-audit": fn_render_vaughn,
        "leg-foreign-qual-nexus-audit": fn_render_nexus,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_fsma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        H = ("tlc", "quantity", "unit", "location", "prior_ref")
        items = []
        if "shipments_csv" in d:
            raw = d["shipments_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, H, max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                tlc = u.str_id(row[0], cap=80)
                qty = u.csv_int(row[1], 1, 1000000)
                unit = u.str_id(row[2], cap=20)
                loc = u.str_id(row[3], cap=40)
                ref = u.str_id(row[4], cap=80)
                items.append((tlc, qty, unit, loc, ref))
        elif "shipments" in d:
            val = d["shipments"]
            if not isinstance(val, list) or len(val) == 0:
                return u.inv(tid, "bad_input")
            for rec in val:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                tlc = u.str_id(rec.get("tlc"), cap=80)
                qty = u.int_in(rec.get("quantity"), 1, 1000000)
                unit = u.str_id(rec.get("unit"), cap=20)
                loc = u.str_id(rec.get("location"), cap=40)
                ref = u.str_id(rec.get("prior_ref"), cap=80)
                items.append((tlc, qty, unit, loc, ref))
        else:
            return u.need(tid, ["shipments_csv"])
        missing = 0
        chain_breaks = 0
        seen = []
        for tlc, qty, unit, loc, ref in items:
            if tlc is None or qty is None or unit is None or loc is None or ref is None:
                missing += 1
            if tlc is not None and ref is not None:
                if ref != "ROOT" and ref not in seen:
                    chain_breaks += 1
            if tlc is not None:
                seen.append(tlc)
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(items),
            "missing_fields": missing,
            "chain_breaks": chain_breaks,
            "compliant": missing == 0 and chain_breaks == 0,
        }

    def fn_render_fta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        H = ("trip_id", "scheduled_min", "actual_min", "status")
        rows_out = []
        if "trips_csv" in d:
            raw = d["trips_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, H, max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                tidv = u.str_id(row[0], cap=60)
                sm = u.csv_int(row[1], 0, 2000)
                am = u.csv_int(row[2], 0, 2000)
                st = u.str_id(row[3], cap=20)
                if tidv is None or sm is None or am is None or st not in ("completed", "missed", "denied"):
                    return u.inv(tid, "bad_input")
                rows_out.append((sm, am, st))
        elif "trips" in d:
            val = d["trips"]
            if not isinstance(val, list) or len(val) == 0:
                return u.inv(tid, "bad_input")
            for rec in val:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                tidv = u.str_id(rec.get("trip_id"), cap=60)
                sm = u.int_in(rec.get("scheduled_min"), 0, 2000)
                am = u.int_in(rec.get("actual_min"), 0, 2000)
                st = u.str_id(rec.get("status"), cap=20)
                if tidv is None or sm is None or am is None or st not in ("completed", "missed", "denied"):
                    return u.inv(tid, "bad_input")
                rows_out.append((sm, am, st))
        else:
            return u.need(tid, ["trips_csv"])
        total = len(rows_out)
        on_time = 0
        missed = 0
        denied = 0
        for sm, am, st in rows_out:
            if st == "completed" and abs(am - sm) <= 30:
                on_time += 1
            if st == "missed":
                missed += 1
            if st == "denied":
                denied += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": total,
            "on_time": on_time,
            "on_time_pct": u.div_he(on_time * 100, total),
            "missed": missed,
            "missed_pct": u.div_he(missed * 100, total),
            "denied": denied,
            "denial_violation": denied > 0,
            "compliant": denied == 0,
        }

    def fn_render_ftc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "posts" not in d:
            return u.need(tid, ["posts"])
        posts = d["posts"]
        if not isinstance(posts, list) or len(posts) == 0:
            return u.inv(tid, "bad_input")
        allowed = ("instagram", "tiktok", "youtube", "x", "facebook")
        total = 0
        paid = 0
        violations = 0
        for rec in posts:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_input")
            plat = u.str_id(rec.get("platform"), cap=40)
            text = u.str_id(rec.get("text"), cap=500)
            material = rec.get("material")
            if plat not in allowed or text is None or type(material) is not bool:
                return u.inv(tid, "bad_input")
            total += 1
            if material:
                paid += 1
                low = text.lower()
                found = -1
                for tok in ("#ad", "#sponsored", "paid partnership", "sponsored", "ad:"):
                    p = low.find(tok)
                    if p != -1 and (found == -1 or p < found):
                        found = p
                p2 = (" " + low + " ").find(" ad ")
                if p2 != -1 and (found == -1 or p2 < found):
                    found = p2
                if found == -1 or found >= 100:
                    violations += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": total,
            "paid": paid,
            "violations": violations,
            "compliant": violations == 0,
        }

    def fn_render_gaming(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "patrons_csv" not in d and "patrons" not in d:
            missing.append("patrons_csv")
        if "exclusions" not in d:
            missing.append("exclusions")
        if missing:
            return u.need(tid, sorted(missing))
        ex = d["exclusions"]
        if not isinstance(ex, list):
            return u.inv(tid, "bad_input")
        blocked = set()
        for rec in ex:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_input")
            nm = u.str_id(rec.get("name"), cap=80)
            dob = u.parse_date(rec.get("dob"))
            ssn = rec.get("ssn4")
            if nm is None or dob is None or not isinstance(ssn, str) or len(ssn) != 4:
                return u.inv(tid, "bad_input")
            if not all("0" <= ch <= "9" for ch in ssn):
                return u.inv(tid, "bad_input")
            blocked.add((nm.strip().lower(), dob.isoformat(), ssn))
        H = ("pid", "name", "dob", "ssn4", "active", "payout", "promo")
        people = []
        if "patrons_csv" in d:
            raw = d["patrons_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, H, max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 7:
                    return u.inv(tid, "bad_input")
                pid = u.str_id(row[0], cap=40)
                nm = u.str_id(row[1], cap=80)
                dob = u.parse_date(row[2])
                ssn = row[3]
                act = u.csv_bool(row[4])
                pay = u.csv_bool(row[5])
                pro = u.csv_bool(row[6])
                if pid is None or nm is None or dob is None or act is None or pay is None or pro is None:
                    return u.inv(tid, "bad_input")
                if not isinstance(ssn, str) or len(ssn) != 4 or not all("0" <= ch <= "9" for ch in ssn):
                    return u.inv(tid, "bad_input")
                people.append((nm.strip().lower(), dob.isoformat(), ssn, act, pay, pro))
        elif "patrons" in d:
            arr = d["patrons"]
            if not isinstance(arr, list) or len(arr) == 0:
                return u.inv(tid, "bad_input")
            for rec in arr:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                pid = u.str_id(rec.get("pid"), cap=40)
                nm = u.str_id(rec.get("name"), cap=80)
                dob = u.parse_date(rec.get("dob"))
                ssn = rec.get("ssn4")
                act = rec.get("active")
                pay = rec.get("payout")
                pro = rec.get("promo")
                if pid is None or nm is None or dob is None:
                    return u.inv(tid, "bad_input")
                if type(act) is not bool or type(pay) is not bool or type(pro) is not bool:
                    return u.inv(tid, "bad_input")
                if not isinstance(ssn, str) or len(ssn) != 4 or not all("0" <= ch <= "9" for ch in ssn):
                    return u.inv(tid, "bad_input")
                people.append((nm.strip().lower(), dob.isoformat(), ssn, act, pay, pro))
        matched = 0
        violations = 0
        for nm, dob, ssn, act, pay, pro in people:
            if (nm, dob, ssn) in blocked:
                matched += 1
                if act or pay or pro:
                    violations += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(people),
            "excluded_matches": matched,
            "violations": violations,
            "compliant": violations == 0,
        }

    def fn_render_cert(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("entity_name", "closing_date"):
            if key not in d:
                missing.append(key)
        if "certs_csv" not in d and "certs" not in d:
            missing.append("certs_csv")
        if missing:
            return u.need(tid, sorted(missing))
        entity = u.str_id(d.get("entity_name"), cap=120)
        closing = u.parse_date(d.get("closing_date"))
        if entity is None or closing is None:
            return u.inv(tid, "bad_input")
        H = ("state", "entity_name", "issued_date", "required")
        certs = []
        if "certs_csv" in d:
            raw = d["certs_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, H, max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                st = u.str_id(row[0], cap=20)
                en = u.str_id(row[1], cap=120)
                iss = u.parse_date(row[2])
                req = u.csv_bool(row[3])
                if st is None or en is None or iss is None or req is None:
                    return u.inv(tid, "bad_input")
                certs.append((st, en, iss, req))
        elif "certs" in d:
            arr = d["certs"]
            if not isinstance(arr, list) or len(arr) == 0:
                return u.inv(tid, "bad_input")
            for rec in arr:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                st = u.str_id(rec.get("state"), cap=20)
                en = u.str_id(rec.get("entity_name"), cap=120)
                iss = u.parse_date(rec.get("issued_date"))
                req = rec.get("required")
                if st is None or en is None or iss is None or type(req) is not bool:
                    return u.inv(tid, "bad_input")
                certs.append((st, en, iss, req))
        required = 0
        violations = 0
        seen_states = []
        for st, en, iss, req in certs:
            if not req:
                continue
            required += 1
            bad = False
            if en != entity:
                bad = True
            age = (closing - iss).days
            if age < 0 or age > 30:
                bad = True
            if st in seen_states:
                bad = True
            else:
                seen_states.append(st)
            if bad:
                violations += 1
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(certs),
            "required": required,
            "violations": violations,
            "compliant": violations == 0,
        }

    RENDER_FNS = {
        "leg-fsma-204-kde-tlc-audit": fn_render_fsma,
        "leg-fta-paratransit-otp-audit": fn_render_fta,
        "leg-ftc-endorsement-disclosure": fn_render_ftc,
        "leg-gaming-self-exclude-audit": fn_render_gaming,
        "leg-good-standing-cert-fresh": fn_render_cert,
    }
    return RENDER_FNS


def _init_b3():
    def r_closeout(tid, d, u):
        req = ("contract", "rates_ok", "patent_ok", "prop_ok", "voucher", "release_ok")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        contract = u.str_id(d["contract"], 40)
        if contract is None:
            return u.inv(tid, "bad_id")
        for k in ("rates_ok", "patent_ok", "prop_ok", "release_ok"):
            if type(d[k]) is not bool:
                return u.inv(tid, "bad_bool")
        voucher = u.int_in(d["voucher"], -10**12, 10**12)
        if voucher is None:
            return u.inv(tid, "bad_int")
        blockers = 0
        for k in ("rates_ok", "patent_ok", "prop_ok", "release_ok"):
            if not d[k]:
                blockers += 1
        if voucher != 0:
            blockers += 1
        ready = blockers == 0
        return {
            "task_id": tid, "status": "valid", "contract": contract,
            "ready": ready, "blockers": blockers, "voucher_ok": voucher == 0,
            "rates_ok": d["rates_ok"], "patent_ok": d["patent_ok"],
            "prop_ok": d["prop_ok"], "release_ok": d["release_ok"], "far": "4.804",
        }

    def r_foia(tid, d, u):
        cites = {"CA": "CA Gov 6254(k)", "TX": "TX Gov 552.110", "NY": "NY Pub Off 87(2)(d)", "FL": "FL Stat 119.07(1)(c)", "WA": "WA RCW 42.56.210"}
        req = ("contract", "state", "clause", "marked")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        contract = u.str_id(d["contract"], 40)
        if contract is None:
            return u.inv(tid, "bad_id")
        state = u.str_id(d["state"], 8)
        if state is None or state not in cites:
            return u.inv(tid, "bad_state")
        clause = u.str_id(d["clause"], 20)
        if clause is None or clause not in ("blanket", "marked", "none"):
            return u.inv(tid, "bad_enum")
        if type(d["marked"]) is not bool:
            return u.inv(tid, "bad_bool")
        if clause == "none":
            flag, conflict = "no_claim", False
        elif clause == "blanket":
            flag, conflict = "conflict", True
        elif d["marked"]:
            flag, conflict = "marked_ok", False
        else:
            flag, conflict = "conflict", True
        return {
            "task_id": tid, "status": "valid", "contract": contract,
            "state": state, "statute": cites[state], "flag": flag,
            "conflict": conflict, "marked": d["marked"],
        }

    def r_legend(tid, d, u):
        req = ("packet", "contract", "contractor", "rights", "legend")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        packet = u.str_id(d["packet"], 40)
        if packet is None:
            return u.inv(tid, "bad_id")
        contract = u.str_id(d["contract"], 40)
        if contract is None:
            return u.inv(tid, "bad_id")
        contractor = u.str_id(d["contractor"], 60)
        if contractor is None:
            return u.inv(tid, "bad_id")
        labels = {"limited": "LIMITED RIGHTS", "restricted": "RESTRICTED RIGHTS", "gpr": "GOVERNMENT PURPOSE RIGHTS"}
        rights = u.str_id(d["rights"], 20)
        if rights is None or rights not in labels:
            return u.inv(tid, "bad_enum")
        legend = u.str_id(d["legend"], 240)
        if legend is None:
            return u.inv(tid, "bad_legend")
        expected = labels[rights] + ": " + contract + " / " + contractor
        ok_legend = legend == expected
        ok_contract = contract in legend
        ok_name = contractor in legend
        return {
            "task_id": tid, "status": "valid", "packet": packet, "rights": rights,
            "legend_ok": ok_legend, "contract_ok": ok_contract, "name_ok": ok_name,
            "pass": ok_legend and ok_contract and ok_name, "expected_len": len(expected),
        }

    def r_lease(tid, d, u):
        req = ("lease", "base", "cpi0", "cpi1", "tax0", "tax1", "share")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lease = u.str_id(d["lease"], 40)
        if lease is None:
            return u.inv(tid, "bad_id")
        base = u.int_in(d["base"], 0, 10**12)
        if base is None:
            return u.inv(tid, "bad_int")
        cpi0 = u.int_in(d["cpi0"], 1, 10**6)
        if cpi0 is None:
            return u.inv(tid, "bad_int")
        cpi1 = u.int_in(d["cpi1"], 1, 10**6)
        if cpi1 is None:
            return u.inv(tid, "bad_int")
        tax0 = u.int_in(d["tax0"], 0, 10**12)
        if tax0 is None:
            return u.inv(tid, "bad_int")
        tax1 = u.int_in(d["tax1"], 0, 10**12)
        if tax1 is None:
            return u.inv(tid, "bad_int")
        share = u.int_in(d["share"], 0, 10000)
        if share is None:
            return u.inv(tid, "bad_int")
        ops = u.div_he(base * cpi1, cpi0)
        tax_adj = u.div_he((tax1 - tax0) * share, 10000)
        total = ops + tax_adj
        return {
            "task_id": tid, "status": "valid", "lease": lease, "ops": ops,
            "tax_adj": tax_adj, "total": total, "esc": total - base,
        }

    def r_option(tid, d, u):
        from datetime import timedelta
        req = ("contract", "expires", "base", "uplift")
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        contract = u.str_id(d["contract"], 40)
        if contract is None:
            return u.inv(tid, "bad_id")
        exp = u.parse_date(d["expires"])
        if exp is None:
            return u.inv(tid, "bad_date")
        base = u.int_in(d["base"], 0, 10**12)
        if base is None:
            return u.inv(tid, "bad_int")
        uplift = u.int_in(d["uplift"], 0, 5000)
        if uplift is None:
            return u.inv(tid, "bad_int")
        p0 = base
        p1 = u.div_he(p0 * (10000 + uplift), 10000)
        p2 = u.div_he(p1 * (10000 + uplift), 10000)
        p3 = u.div_he(p2 * (10000 + uplift), 10000)
        p4 = u.div_he(p3 * (10000 + uplift), 10000)
        return {
            "task_id": tid, "status": "valid", "contract": contract,
            "expires": exp.isoformat(),
            "notice30": (exp - timedelta(days=30)).isoformat(),
            "notice60": (exp - timedelta(days=60)).isoformat(),
            "p0": p0, "p1": p1, "p2": p2, "p3": p3, "p4": p4,
        }

    RENDER_FNS = {
        "leg-gov-closeout-release-audit": r_closeout,
        "leg-gov-foia-carveout-clause": r_foia,
        "leg-gov-ip-data-rights-legend": r_legend,
        "leg-gov-lease-gsa-escalation": r_lease,
        "leg-gov-option-year-exercise": r_option,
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
