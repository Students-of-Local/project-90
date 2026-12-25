#!/usr/bin/env python3
"""Deterministic renderer for leg-small-claims-cap-venue."""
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
  "leg-small-claims-cap-venue": "leg-small-claims-cap-venue",
  "leg-sos-agent-resignation-sla": "leg-sos-agent-resignation-sla",
  "leg-ssa-appeals-60plus5-calc": "leg-ssa-appeals-60plus5-calc",
  "leg-stat-audit-size-threshold": "leg-stat-audit-size-threshold",
  "leg-state-benefit-report-audit": "leg-state-benefit-report-audit",
  "leg-state-charitable-reg-audit": "leg-state-charitable-reg-audit",
  "leg-state-charity-annual-audit": "leg-state-charity-annual-audit",
  "leg-state-efiling-ifp-triage": "leg-state-efiling-ifp-triage",
  "leg-state-franchise-reg-14d": "leg-state-franchise-reg-14d",
  "leg-state-grant-match-verify": "leg-state-grant-match-verify",
  "leg-state-seed-to-sale-audit": "leg-state-seed-to-sale-audit",
  "leg-stateramp-ato-clause-check": "leg-stateramp-ato-clause-check",
  "leg-subaward-ffata-reporting": "leg-subaward-ffata-reporting",
  "leg-sunshine-open-meetings-chk": "leg-sunshine-open-meetings-chk",
  "leg-tax-court-90day-petition": "leg-tax-court-90day-petition",
  "leg-uk-companies-house-cs01": "leg-uk-companies-house-cs01",
  "leg-uk-modern-slavery-stmt": "leg-uk-modern-slavery-stmt",
  "leg-unclaimed-escheat-dormancy": "leg-unclaimed-escheat-dormancy",
  "leg-usco-dmca-takedown-stat": "leg-usco-dmca-takedown-stat",
  "leg-usco-group-reg-eligibility": "leg-usco-group-reg-eligibility"
}
REQ_FIELDS = {
  "leg-small-claims-cap-venue": [
    "state",
    "claims_csv"
  ],
  "leg-sos-agent-resignation-sla": [
    "as_of",
    "notices_csv"
  ],
  "leg-ssa-appeals-60plus5-calc": [
    "denials_csv"
  ],
  "leg-stat-audit-size-threshold": [
    "subs_csv"
  ],
  "leg-state-benefit-report-audit": [
    "state",
    "contributions",
    "revenue",
    "prior_revenue"
  ],
  "leg-state-charitable-reg-audit": [
    "as_of",
    "filings"
  ],
  "leg-state-charity-annual-audit": [
    "items"
  ],
  "leg-state-efiling-ifp-triage": [
    "filing_date",
    "rejection_code"
  ],
  "leg-state-franchise-reg-14d": [
    "offers"
  ],
  "leg-state-grant-match-verify": [
    "grant_cents",
    "match_floor_pct",
    "ledger"
  ],
  "leg-state-seed-to-sale-audit": [
    "facility_id"
  ],
  "leg-stateramp-ato-clause-check": [
    "impact_level",
    "ato_date",
    "authorization_active",
    "boundary_systems",
    "poam_notice_days"
  ],
  "leg-subaward-ffata-reporting": [
    "agency_id"
  ],
  "leg-sunshine-open-meetings-chk": [
    "agenda_lead_hours",
    "min_notice_hours",
    "closed_session_citation",
    "roll_call_yes",
    "roll_call_no",
    "roll_call_absent",
    "board_size"
  ],
  "leg-tax-court-90day-petition": [
    "notice_mailed",
    "outside_us"
  ],
  "leg-uk-companies-house-cs01": [
    "review_date",
    "cs01_date",
    "sic_code",
    "registered_office"
  ],
  "leg-uk-modern-slavery-stmt": [
    "fy_end",
    "board_date",
    "published_date",
    "signed_director",
    "home_footer_link",
    "areas"
  ],
  "leg-unclaimed-escheat-dormancy": [
    "last_contact",
    "mail_date"
  ],
  "leg-usco-dmca-takedown-stat": [
    "log_date"
  ],
  "leg-usco-group-reg-eligibility": [
    "author",
    "claimant",
    "pub_year"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-small-claims-cap-venue": [
    "claims",
    "claims_csv",
    "state"
  ],
  "leg-sos-agent-resignation-sla": [
    "as_of",
    "notices",
    "notices_csv"
  ],
  "leg-ssa-appeals-60plus5-calc": [
    "denials",
    "denials_csv"
  ],
  "leg-stat-audit-size-threshold": [
    "subs",
    "subs_csv"
  ],
  "leg-state-benefit-report-audit": [
    "contributions",
    "prior_revenue",
    "revenue",
    "state"
  ],
  "leg-state-charitable-reg-audit": [
    "as_of",
    "filings",
    "filings_csv"
  ],
  "leg-state-charity-annual-audit": [
    "items",
    "items_csv"
  ],
  "leg-state-efiling-ifp-triage": [
    "filing_date",
    "ifp_granted",
    "rejection_code"
  ],
  "leg-state-franchise-reg-14d": [
    "offers",
    "offers_csv"
  ],
  "leg-state-grant-match-verify": [
    "grant_cents",
    "ledger",
    "ledger_csv",
    "match_floor_pct"
  ],
  "leg-state-seed-to-sale-audit": [
    "facility_id",
    "manifest_csv",
    "rows"
  ],
  "leg-stateramp-ato-clause-check": [
    "ato_date",
    "authorization_active",
    "boundary_systems",
    "impact_level",
    "poam_notice_days"
  ],
  "leg-subaward-ffata-reporting": [
    "agency_id",
    "ledger_csv",
    "rows"
  ],
  "leg-sunshine-open-meetings-chk": [
    "agenda_lead_hours",
    "board_size",
    "closed_session_citation",
    "min_notice_hours",
    "roll_call_absent",
    "roll_call_no",
    "roll_call_yes"
  ],
  "leg-tax-court-90day-petition": [
    "notice_mailed",
    "outside_us"
  ],
  "leg-uk-companies-house-cs01": [
    "cs01_date",
    "pscs",
    "pscs_csv",
    "registered_office",
    "review_date",
    "sic_code"
  ],
  "leg-uk-modern-slavery-stmt": [
    "areas",
    "board_date",
    "fy_end",
    "home_footer_link",
    "published_date",
    "signed_director"
  ],
  "leg-unclaimed-escheat-dormancy": [
    "items",
    "items_csv",
    "last_contact",
    "mail_date"
  ],
  "leg-usco-dmca-takedown-stat": [
    "log_date",
    "notices",
    "notices_csv"
  ],
  "leg-usco-group-reg-eligibility": [
    "author",
    "claimant",
    "pub_year",
    "works",
    "works_csv"
  ]
}.items()}
CSV_MODES = {
  "leg-small-claims-cap-venue": [
    "claims",
    "claims_csv"
  ],
  "leg-sos-agent-resignation-sla": [
    "notices",
    "notices_csv"
  ],
  "leg-ssa-appeals-60plus5-calc": [
    "denials",
    "denials_csv"
  ],
  "leg-stat-audit-size-threshold": [
    "subs",
    "subs_csv"
  ],
  "leg-state-charitable-reg-audit": [
    "filings",
    "filings_csv"
  ],
  "leg-state-charity-annual-audit": [
    "items",
    "items_csv"
  ],
  "leg-state-franchise-reg-14d": [
    "offers",
    "offers_csv"
  ],
  "leg-state-grant-match-verify": [
    "ledger",
    "ledger_csv"
  ],
  "leg-state-seed-to-sale-audit": [
    "rows",
    "manifest_csv"
  ],
  "leg-subaward-ffata-reporting": [
    "rows",
    "ledger_csv"
  ],
  "leg-uk-companies-house-cs01": [
    "pscs",
    "pscs_csv"
  ],
  "leg-unclaimed-escheat-dormancy": [
    "items",
    "items_csv"
  ],
  "leg-usco-dmca-takedown-stat": [
    "notices",
    "notices_csv"
  ],
  "leg-usco-group-reg-eligibility": [
    "works",
    "works_csv"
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
            miss.append(cf if tid in {"leg-small-claims-cap-venue", "leg-sos-agent-resignation-sla", "leg-ssa-appeals-60plus5-calc", "leg-stat-audit-size-threshold", "leg-state-seed-to-sale-audit", "leg-subaward-ffata-reporting"} else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def render_small_claims(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_BODY")
        if d.get("state") in (None, ""):
            return u.need(tid, ["state"])
        st = u.str_id(d.get("state"), cap=2)
        if st is None:
            return u.inv(tid, "BAD_BODY")
        state = st.upper()
        caps = {"TX": 20000, "CA": 12500, "NY": 10000, "FL": 8000, "OH": 6000, "PA": 12000, "IL": 10000, "GA": 15000}
        if state not in caps:
            return u.inv(tid, "BAD_STATE")
        cap = caps[state]
        rows = []
        if d.get("claims_csv") is not None:
            raw = d.get("claims_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_BODY")
            parsed = u.parse_csv(raw, ("claim_id", "principal", "defendant_state", "tx_state", "filed", "served"), max_rows=50)
            if not parsed:
                return u.inv(tid, "BAD_BODY")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "BAD_BODY")
                cid, pr = u.str_id(r[0]), u.csv_int(r[1], 0, 1000000000)
                ds, ts = u.str_id(r[2], cap=2), u.str_id(r[3], cap=2)
                fd, sv = u.parse_date(r[4]), u.parse_date(r[5])
                if None in (cid, pr, ds, ts, fd, sv):
                    return u.inv(tid, "BAD_BODY")
                rows.append((pr, ds.upper(), ts.upper(), fd, sv))
        elif d.get("claims") is not None:
            arr = d.get("claims")
            if not isinstance(arr, list):
                return u.inv(tid, "BAD_BODY")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_BODY")
                cid = u.str_id(it.get("claim_id"))
                pr = u.int_in(it.get("principal"), 0, 1000000000)
                ds, ts = u.str_id(it.get("defendant_state"), cap=2), u.str_id(it.get("tx_state"), cap=2)
                fd, sv = u.parse_date(it.get("filed")), u.parse_date(it.get("served"))
                if None in (cid, pr, ds, ts, fd, sv):
                    return u.inv(tid, "BAD_BODY")
                rows.append((pr, ds.upper(), ts.upper(), fd, sv))
        else:
            return u.need(tid, ["claims_csv"])
        if not rows:
            return u.inv(tid, "BAD_BODY")
        out, flagged = [], 0
        for pr, ds, ts, fd, sv in rows:
            c_ok = pr <= cap
            v_ok = ds == state or ts == state
            dl = (sv - fd).days
            s_ok = 0 <= dl <= 30
            ok = c_ok and v_ok and s_ok
            flagged += 0 if ok else 1
            out.append({"cap_ok": c_ok, "venue_ok": v_ok, "service_ok": s_ok, "ok": ok})
        return {"task_id": tid, "status": "valid", "cap": cap, "results": out, "total": len(out), "flagged": flagged}

    def render_sos_resignation(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_BODY")
        if d.get("as_of") in (None, ""):
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "BAD_DATE")
        rows = []
        if d.get("notices_csv") is not None:
            raw = d.get("notices_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_BODY")
            parsed = u.parse_csv(raw, ("entity_id", "state", "notice_date"), max_rows=50)
            if not parsed:
                return u.inv(tid, "BAD_BODY")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "BAD_BODY")
                eid, st, nd = u.str_id(r[0]), u.str_id(r[1], cap=2), u.parse_date(r[2])
                if None in (eid, st, nd):
                    return u.inv(tid, "BAD_BODY")
                rows.append((eid, nd))
        elif d.get("notices") is not None:
            arr = d.get("notices")
            if not isinstance(arr, list):
                return u.inv(tid, "BAD_BODY")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_BODY")
                eid, st = u.str_id(it.get("entity_id")), u.str_id(it.get("state"), cap=2)
                nd = u.parse_date(it.get("notice_date"))
                if None in (eid, st, nd):
                    return u.inv(tid, "BAD_BODY")
                rows.append((eid, nd))
        else:
            return u.need(tid, ["notices_csv"])
        if not rows:
            return u.inv(tid, "BAD_BODY")
        seen, out, risk = [], [], 0
        for eid, nd in rows:
            if eid in seen:
                return u.inv(tid, "DUP_ENTITY")
            seen.append(eid)
            eff = nd + timedelta(days=31)
            left = (eff - as_of).days
            ar = left <= 0
            risk += 1 if ar else 0
            out.append({"effective": eff.isoformat(), "days_left": left, "at_risk": ar})
        return {"task_id": tid, "status": "valid", "as_of": as_of.isoformat(), "results": out, "at_risk": risk}

    def render_ssa_appeal(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_BODY")
        hol = [(1, 1), (1, 20), (2, 17), (5, 26), (6, 19), (7, 4), (9, 1), (10, 13), (11, 11), (11, 27), (12, 25)]
        rows = []
        if d.get("denials_csv") is not None:
            raw = d.get("denials_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_BODY")
            parsed = u.parse_csv(raw, ("claimant_id", "denial_date"), max_rows=50)
            if not parsed:
                return u.inv(tid, "BAD_BODY")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "BAD_BODY")
                cid, dd = u.str_id(r[0]), u.parse_date(r[1])
                if cid is None or dd is None:
                    return u.inv(tid, "BAD_BODY")
                rows.append(dd)
        elif d.get("denials") is not None:
            arr = d.get("denials")
            if not isinstance(arr, list):
                return u.inv(tid, "BAD_BODY")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_BODY")
                cid, dd = u.str_id(it.get("claimant_id")), u.parse_date(it.get("denial_date"))
                if cid is None or dd is None:
                    return u.inv(tid, "BAD_BODY")
                rows.append(dd)
        else:
            return u.need(tid, ["denials_csv"])
        if not rows:
            return u.inv(tid, "BAD_BODY")
        out, events = [], []
        for dd in rows:
            base = dd + timedelta(days=65)
            cur = base
            while cur.weekday() >= 5 or (cur.month, cur.day) in hol:
                cur = cur + timedelta(days=1)
            out.append({"deadline": cur.isoformat(), "extended": cur != base})
            events.append("BEGIN:VEVENT\nDTSTART;VALUE=DATE:" + cur.strftime("%Y%m%d") + "\nSUMMARY:SSA Appeal Deadline\nEND:VEVENT\n")
        ics = "BEGIN:VCALENDAR\nVERSION:2.0\n" + "".join(events) + "END:VCALENDAR"
        return {"task_id": tid, "status": "valid", "results": out, "count": len(out), "ics": ics}

    def render_stat_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_BODY")
        th = {"UK": (10200000, 5100000, 50), "DE": (10000000, 5000000, 50), "FR": (10000000, 5000000, 50), "EU": (10000000, 5000000, 50), "NL": (12000000, 6000000, 50)}
        rows = []
        if d.get("subs_csv") is not None:
            raw = d.get("subs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_BODY")
            parsed = u.parse_csv(raw, ("sub_id", "country", "fy", "turnover", "balance", "employees"), max_rows=50)
            if not parsed:
                return u.inv(tid, "BAD_BODY")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "BAD_BODY")
                sid, cty = u.str_id(r[0]), u.str_id(r[1], cap=2)
                fy, to = u.csv_int(r[2], 1900, 2200), u.csv_int(r[3], 0, 1000000000000)
                bal, emp = u.csv_int(r[4], 0, 1000000000000), u.csv_int(r[5], 0, 10000000)
                if None in (sid, cty, fy, to, bal, emp):
                    return u.inv(tid, "BAD_BODY")
                rows.append((sid, cty.upper(), fy, to, bal, emp))
        elif d.get("subs") is not None:
            arr = d.get("subs")
            if not isinstance(arr, list):
                return u.inv(tid, "BAD_BODY")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_BODY")
                sid, cty = u.str_id(it.get("sub_id")), u.str_id(it.get("country"), cap=2)
                fy = u.int_in(it.get("fy"), 1900, 2200)
                to = u.int_in(it.get("turnover"), 0, 1000000000000)
                bal = u.int_in(it.get("balance"), 0, 1000000000000)
                emp = u.int_in(it.get("employees"), 0, 10000000)
                if None in (sid, cty, fy, to, bal, emp):
                    return u.inv(tid, "BAD_BODY")
                rows.append((sid, cty.upper(), fy, to, bal, emp))
        else:
            return u.need(tid, ["subs_csv"])
        if not rows:
            return u.inv(tid, "BAD_BODY")
        groups = {}
        for sid, cty, fy, to, bal, emp in rows:
            if cty not in th:
                return u.inv(tid, "BAD_COUNTRY")
            groups.setdefault((sid, cty), []).append((fy, to, bal, emp))
        out, audited = [], 0
        for key in groups:
            vals = sorted(groups[key], key=lambda x: x[0])
            if len(vals) < 2 or vals[-1][0] != vals[-2][0] + 1:
                return u.inv(tid, "NO_CONSECUTIVE")
            a, b = vals[-2], vals[-1]
            t1, t2, t3 = th[key[1]]
            ac = (1 if a[1] <= t1 else 0) + (1 if a[2] <= t2 else 0) + (1 if a[3] <= t3 else 0)
            bc = (1 if b[1] <= t1 else 0) + (1 if b[2] <= t2 else 0) + (1 if b[3] <= t3 else 0)
            need_audit = not (ac >= 2 and bc >= 2)
            audited += 1 if need_audit else 0
            out.append({"fy1": a[0], "fy2": b[0], "audited": need_audit})
        return {"task_id": tid, "status": "valid", "results": out, "total": len(out), "audited": audited}

    def render_benefit_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_BODY")
        req = ["state", "contributions", "revenue", "prior_revenue"]
        miss = [k for k in req if d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, sorted(miss))
        st = u.str_id(d.get("state"), cap=2)
        if st is None:
            return u.inv(tid, "BAD_BODY")
        state = st.upper()
        gates = {"CA": (2000000, 1000000), "NY": (1000000, 500000), "TX": (500000, 250000), "FL": (400000, 200000), "OH": (300000, 150000), "PA": (500000, 250000)}
        if state not in gates:
            return u.inv(tid, "BAD_STATE")
        contrib = u.int_in(d.get("contributions"), 0, 1000000000000)
        rev = u.int_in(d.get("revenue"), 0, 1000000000000)
        prior = u.int_in(d.get("prior_revenue"), 0, 1000000000000)
        if None in (contrib, rev, prior):
            return u.inv(tid, "BAD_BODY")
        audit_th, review_th = gates[state]
        total = contrib + rev
        if total >= audit_th:
            tier = "AUDIT"
        elif total >= review_th:
            tier = "REVIEW"
        else:
            tier = "NONE"
        crossed = tier == "AUDIT" and prior < audit_th
        return {"task_id": tid, "status": "valid", "tier": tier, "audit_threshold": audit_th, "review_threshold": review_th, "total": total, "crossed_audit": crossed}

    RENDER_FNS = {
        "leg-small-claims-cap-venue": render_small_claims,
        "leg-sos-agent-resignation-sla": render_sos_resignation,
        "leg-ssa-appeals-60plus5-calc": render_ssa_appeal,
        "leg-stat-audit-size-threshold": render_stat_audit,
        "leg-state-benefit-report-audit": render_benefit_report,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_charitable(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        a = d.get("as_of"); j = d.get("filings"); c = d.get("filings_csv")
        if j is not None and not isinstance(j, list): return u.inv(tid, "bad_input")
        if c is not None and not isinstance(c, str): return u.inv(tid, "bad_input")
        miss = []
        if a is None or a == "": miss.append("as_of")
        if not (isinstance(j, list) and len(j) > 0) and not (isinstance(c, str) and len(c.strip()) > 0):
            miss.append("filings")
        if miss: return u.need(tid, miss)
        asof = u.parse_date(a)
        if asof is None: return u.inv(tid, "bad_input")
        rows = []
        if isinstance(j, list) and len(j) > 0:
            for r in j:
                if not isinstance(r, dict): return u.inv(tid, "bad_input")
                rows.append([r.get("state"), r.get("status"), r.get("expires"), r.get("revenue")])
        else:
            pr = u.parse_csv(c, ("state", "status", "expires", "revenue"), max_rows=50)
            if not isinstance(pr, list) or len(pr) == 0: return u.inv(tid, "bad_input")
            for cells in pr:
                if not isinstance(cells, list) or len(cells) != 4: return u.inv(tid, "bad_input")
                rows.append(cells)
        act = 0; expc = 0; total = 0
        for r in rows:
            s = u.str_id(r[0], cap=2)
            if s is None or len(s) != 2 or not s.isalpha() or not s.isupper(): return u.inv(tid, "bad_input")
            if not isinstance(r[1], str): return u.inv(tid, "bad_input")
            st = r[1].strip().lower()
            if st not in ("active", "inactive"): return u.inv(tid, "bad_input")
            if not isinstance(r[2], str): return u.inv(tid, "bad_input")
            ed = u.parse_date(r[2])
            if ed is None: return u.inv(tid, "bad_input")
            if isinstance(r[3], str): rv = u.csv_int(r[3], 0, 10**12)
            else: rv = u.int_in(r[3], 0, 10**12)
            if rv is None: return u.inv(tid, "bad_input")
            total += rv
            if st == "active":
                act += 1
                if ed < asof: expc += 1
        if total >= 1000000: thr = "audit"
        elif total >= 500000: thr = "review_high"
        elif total >= 250000: thr = "review"
        else: thr = "none"
        return {"task_id": tid, "status": "valid", "active_count": act, "compliant_count": act - expc, "expired_count": expc, "total_revenue": total, "threshold": thr}

    def fn_render_annual(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        j = d.get("items"); c = d.get("items_csv")
        if j is not None and not isinstance(j, list): return u.inv(tid, "bad_input")
        if c is not None and not isinstance(c, str): return u.inv(tid, "bad_input")
        if not (isinstance(j, list) and len(j) > 0) and not (isinstance(c, str) and len(c.strip()) > 0):
            return u.need(tid, ["items"])
        rows = []
        if isinstance(j, list) and len(j) > 0:
            for r in j:
                if not isinstance(r, dict): return u.inv(tid, "bad_input")
                rows.append([r.get("state"), r.get("fee"), r.get("franchise"), r.get("penalty"), r.get("agent"), r.get("gl")])
        else:
            pr = u.parse_csv(c, ("state", "fee", "franchise", "penalty", "agent", "gl"), max_rows=50)
            if not isinstance(pr, list) or len(pr) == 0: return u.inv(tid, "bad_input")
            for cells in pr:
                if not isinstance(cells, list) or len(cells) != 6: return u.inv(tid, "bad_input")
                rows.append(cells)
        due_total = 0; gl_total = 0; n = 0
        for r in rows:
            s = u.str_id(r[0], cap=2)
            if s is None or len(s) != 2 or not s.isalpha() or not s.isupper(): return u.inv(tid, "bad_input")
            vals = []
            for cell in r[1:]:
                if isinstance(cell, str): v = u.csv_int(cell, 0, 10**12)
                else: v = u.int_in(cell, 0, 10**12)
                if v is None: return u.inv(tid, "bad_input")
                vals.append(v)
            due_total += vals[0] + vals[1] + vals[2] + vals[3]
            gl_total += vals[4]
            n += 1
        var = due_total - gl_total
        return {"task_id": tid, "status": "valid", "count": n, "total_due_cents": due_total, "gl_cents": gl_total, "variance_cents": var, "reconciled": var == 0}

    def fn_render_efiling(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        fd_raw = d.get("filing_date"); rc = d.get("rejection_code")
        miss = []
        if fd_raw is None or fd_raw == "": miss.append("filing_date")
        if rc is None or rc == "": miss.append("rejection_code")
        if miss: return u.need(tid, miss)
        if not isinstance(fd_raw, str): return u.inv(tid, "bad_input")
        fd = u.parse_date(fd_raw)
        if fd is None: return u.inv(tid, "bad_input")
        if not isinstance(rc, str): return u.inv(tid, "bad_input")
        code = u.str_id(rc, cap=80)
        if code is None: return u.inv(tid, "bad_input")
        if "ifp_granted" in d and not isinstance(d.get("ifp_granted"), bool): return u.inv(tid, "bad_input")
        ifp = d.get("ifp_granted", False)
        if code == "wrong_caption": action, days = "correct_caption", 7
        elif code == "missing_pdfa": action, days = "convert_pdfa", 7
        elif code == "unredacted_ssn": action, days = "redact_ssn", 5
        elif code == "unpaid_fee":
            if ifp: action, days = "submit_ifp_order", 10
            else: action, days = "pay_fee", 10
        else: return u.inv(tid, "bad_input")
        from datetime import timedelta
        cutoff = fd + timedelta(days=days)
        return {"task_id": tid, "status": "valid", "cure_action": action, "cutoff_date": cutoff.isoformat(), "cutoff_days": days, "fee_waived": bool(ifp and code == "unpaid_fee")}

    def fn_render_franchise(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        j = d.get("offers"); c = d.get("offers_csv")
        if j is not None and not isinstance(j, list): return u.inv(tid, "bad_input")
        if c is not None and not isinstance(c, str): return u.inv(tid, "bad_input")
        if not (isinstance(j, list) and len(j) > 0) and not (isinstance(c, str) and len(c.strip()) > 0):
            return u.need(tid, ["offers"])
        rows = []
        if isinstance(j, list) and len(j) > 0:
            for r in j:
                if not isinstance(r, dict): return u.inv(tid, "bad_input")
                rows.append([r.get("state"), r.get("status"), r.get("expires"), r.get("offer"), r.get("receipt"), r.get("exec")])
        else:
            pr = u.parse_csv(c, ("state", "status", "expires", "offer", "receipt", "exec"), max_rows=50)
            if not isinstance(pr, list) or len(pr) == 0: return u.inv(tid, "bad_input")
            for cells in pr:
                if not isinstance(cells, list) or len(cells) != 6: return u.inv(tid, "bad_input")
                rows.append(cells)
        reg_all = True; cool_all = True; violations = 0; n = 0
        for r in rows:
            s = u.str_id(r[0], cap=2)
            if s is None or len(s) != 2 or not s.isalpha() or not s.isupper(): return u.inv(tid, "bad_input")
            if not isinstance(r[1], str): return u.inv(tid, "bad_input")
            st = r[1].strip().lower()
            if st not in ("active", "inactive"): return u.inv(tid, "bad_input")
            ds = []
            for cell in r[2:]:
                if not isinstance(cell, str): return u.inv(tid, "bad_input")
                dv = u.parse_date(cell)
                if dv is None: return u.inv(tid, "bad_input")
                ds.append(dv)
            reg_ok = st == "active" and ds[0] >= ds[1]
            cool_ok = (ds[3] - ds[2]).days >= 14
            if not reg_ok: reg_all = False
            if not cool_ok: cool_all = False
            if not (reg_ok and cool_ok): violations += 1
            n += 1
        return {"task_id": tid, "status": "valid", "count": n, "violations": violations, "reg_ok": reg_all, "cooling_ok": cool_all, "compliant": violations == 0}

    def fn_render_grant(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        g = d.get("grant_cents"); f = d.get("match_floor_pct"); j = d.get("ledger"); c = d.get("ledger_csv")
        if j is not None and not isinstance(j, list): return u.inv(tid, "bad_input")
        if c is not None and not isinstance(c, str): return u.inv(tid, "bad_input")
        miss = []
        if g is None or g == "": miss.append("grant_cents")
        if f is None or f == "": miss.append("match_floor_pct")
        if not (isinstance(j, list) and len(j) > 0) and not (isinstance(c, str) and len(c.strip()) > 0): miss.append("ledger")
        if miss: return u.need(tid, miss)
        grant = u.csv_int(g, 1, 10**12) if isinstance(g, str) else u.int_in(g, 1, 10**12)
        floor = u.csv_int(f, 0, 100) if isinstance(f, str) else u.int_in(f, 0, 100)
        if grant is None or floor is None: return u.inv(tid, "bad_input")
        rows = []
        if isinstance(j, list) and len(j) > 0:
            for r in j:
                if not isinstance(r, dict): return u.inv(tid, "bad_input")
                rows.append([r.get("kind"), r.get("amount_cents"), r.get("rate_pct")])
        else:
            pr = u.parse_csv(c, ("kind", "amount_cents", "rate_pct"), max_rows=50)
            if not isinstance(pr, list) or len(pr) == 0: return u.inv(tid, "bad_input")
            for cells in pr:
                if not isinstance(cells, list) or len(cells) != 3: return u.inv(tid, "bad_input")
                rows.append(cells)
        total = 0; n = 0
        for r in rows:
            if not isinstance(r[0], str): return u.inv(tid, "bad_input")
            kind = r[0].strip().lower()
            if kind not in ("cash", "in-kind"): return u.inv(tid, "bad_input")
            amt_raw = r[1]; rate_raw = r[2]
            amt = u.csv_int(amt_raw, 0, 10**12) if isinstance(amt_raw, str) else u.int_in(amt_raw, 0, 10**12)
            rate = u.csv_int(rate_raw, 1, 100) if isinstance(rate_raw, str) else u.int_in(rate_raw, 1, 100)
            if amt is None or rate is None: return u.inv(tid, "bad_input")
            if kind == "cash" and rate != 100: return u.inv(tid, "bad_input")
            total += u.div_he(amt * rate, 100)
            n += 1
        pct = u.div_he(total * 100, grant)
        return {"task_id": tid, "status": "valid", "count": n, "total_match_cents": total, "match_pct": pct, "meets_floor": total * 100 >= floor * grant}

    RENDER_FNS = {
        "leg-state-charitable-reg-audit": fn_render_charitable,
        "leg-state-charity-annual-audit": fn_render_annual,
        "leg-state-efiling-ifp-triage": fn_render_efiling,
        "leg-state-franchise-reg-14d": fn_render_franchise,
        "leg-state-grant-match-verify": fn_render_grant,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_seed_sale(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = sorted(k for k in ("facility_id",) if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("facility_id")) is None:
            return u.inv(tid, "bad_facility")
        header = ("lot_id", "facility_grams", "state_grams", "facility_logged", "state_logged")
        rows = []
        raw = d.get("manifest_csv")
        if isinstance(raw, str):
            parsed = u.parse_csv(raw, header)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                lid = u.str_id(r[0])
                fg = u.csv_int(r[1], 0, 10**9)
                sg = u.csv_int(r[2], 0, 10**9)
                fl = u.csv_bool(r[3])
                sl = u.csv_bool(r[4])
                if lid is None or fg is None or sg is None or fl is None or sl is None:
                    return u.inv(tid, "bad_row")
                rows.append((lid, fg, sg, fl, sl))
        elif "rows" in d and d.get("rows") is not None:
            rws = d.get("rows")
            if not isinstance(rws, list) or len(rws) == 0 or len(rws) > 50:
                return u.inv(tid, "bad_rows")
            for item in rws:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                lid = u.str_id(item.get("lot_id"))
                fg = u.int_in(item.get("facility_grams"), 0, 10**9)
                sg = u.int_in(item.get("state_grams"), 0, 10**9)
                fl = item.get("facility_logged")
                sl = item.get("state_logged")
                if lid is None or fg is None or sg is None or not isinstance(fl, bool) or not isinstance(sl, bool):
                    return u.inv(tid, "bad_row")
                rows.append((lid, fg, sg, fl, sl))
        else:
            return u.need(tid, ["manifest_csv"])
        if not rows:
            return u.inv(tid, "no_rows")
        ids = set()
        fac = set()
        sta = set()
        total = 0
        for lid, fg, sg, fl, sl in rows:
            if lid in ids:
                return u.inv(tid, "dup_lot")
            ids.add(lid)
            if fg != sg:
                return u.inv(tid, "gram_mismatch")
            total += fg
            if fl:
                fac.add(lid)
            if sl:
                sta.add(lid)
        if fac != sta:
            return u.inv(tid, "lot_mismatch")
        if not fac:
            return u.inv(tid, "no_logged_lots")
        return {"task_id": tid, "status": "valid", "lot_count": len(rows), "logged_count": len(fac), "total_grams": total, "bijection_ok": True, "gram_parity": True}

    def fn_render_ato(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("impact_level", "ato_date", "authorization_active", "boundary_systems", "poam_notice_days")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        lvl = d.get("impact_level")
        if not isinstance(lvl, str) or lvl not in ("Low", "Moderate"):
            return u.inv(tid, "bad_impact")
        if u.parse_date(d.get("ato_date")) is None:
            return u.inv(tid, "bad_date")
        act = d.get("authorization_active")
        if not isinstance(act, bool):
            return u.inv(tid, "bad_bool")
        if not act:
            return u.inv(tid, "ato_inactive")
        bs = d.get("boundary_systems")
        if not isinstance(bs, list) or len(bs) < 1 or len(bs) > 100:
            return u.inv(tid, "bad_boundary")
        seen = set()
        for x in bs:
            sid = u.str_id(x)
            if sid is None:
                return u.inv(tid, "bad_boundary")
            if sid in seen:
                return u.inv(tid, "dup_boundary")
            seen.add(sid)
        poam = u.int_in(d.get("poam_notice_days"), 1, 365)
        if poam is None:
            return u.inv(tid, "bad_poam")
        if poam > 30:
            return u.inv(tid, "poam_notice_late")
        return {"task_id": tid, "status": "valid", "impact_level": lvl, "authorization_active": True, "boundary_count": len(seen), "poam_notice_days": poam}

    def fn_render_ffata(tid, d, u):
        import datetime, calendar
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = sorted(k for k in ("agency_id",) if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("agency_id")) is None:
            return u.inv(tid, "bad_agency")
        header = ("subaward_id", "amount", "obligation_date", "federal")
        rows = []
        raw = d.get("ledger_csv")
        if isinstance(raw, str):
            parsed = u.parse_csv(raw, header)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                sid = u.str_id(r[0])
                amt = u.csv_int(r[1], 0, 10**12)
                od = u.parse_date(r[2])
                fed = u.csv_bool(r[3])
                if sid is None or amt is None or od is None or fed is None:
                    return u.inv(tid, "bad_row")
                rows.append((sid, amt, od, fed))
        elif "rows" in d and d.get("rows") is not None:
            rws = d.get("rows")
            if not isinstance(rws, list) or len(rws) == 0 or len(rws) > 50:
                return u.inv(tid, "bad_rows")
            for item in rws:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                sid = u.str_id(item.get("subaward_id"))
                amt = u.int_in(item.get("amount"), 0, 10**12)
                od = u.parse_date(item.get("obligation_date"))
                fed = item.get("federal")
                if sid is None or amt is None or od is None or not isinstance(fed, bool):
                    return u.inv(tid, "bad_row")
                rows.append((sid, amt, od, fed))
        else:
            return u.need(tid, ["ledger_csv"])
        if not rows:
            return u.inv(tid, "no_rows")
        seen = set()
        for sid, amt, od, fed in rows:
            if sid in seen:
                return u.inv(tid, "dup_sub")
            seen.add(sid)
        q = [(sid, amt, od) for sid, amt, od, fed in rows if fed and amt >= 30000]
        if not q:
            return u.inv(tid, "no_reportable")
        dues = []
        total = 0
        for sid, amt, od in q:
            total += amt
            if od.month == 12:
                ny, nm = od.year + 1, 1
            else:
                ny, nm = od.year, od.month + 1
            last = calendar.monthrange(ny, nm)[1]
            dues.append(datetime.date(ny, nm, last))
        due = max(dues)
        ymd = "%04d%02d%02d" % (due.year, due.month, due.day)
        ics = "BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nDTSTART;VALUE=DATE:" + ymd + "\nSUMMARY:FFATA FSRS due\nEND:VEVENT\nEND:VCALENDAR"
        return {"task_id": tid, "status": "valid", "qualified_count": len(q), "total_amount": total, "due_date": due.isoformat(), "ics": ics}

    def fn_render_sunshine(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("agenda_lead_hours", "min_notice_hours", "closed_session_citation", "roll_call_yes", "roll_call_no", "roll_call_absent", "board_size")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        lead = u.int_in(d.get("agenda_lead_hours"), 0, 10000)
        if lead is None:
            return u.inv(tid, "bad_lead")
        mn = u.int_in(d.get("min_notice_hours"), 0, 10000)
        if mn is None:
            return u.inv(tid, "bad_min")
        cite = u.str_id(d.get("closed_session_citation"), 120)
        if cite is None or len(cite) < 3:
            return u.inv(tid, "bad_citation")
        yes = u.int_in(d.get("roll_call_yes"), 0, 1000)
        no = u.int_in(d.get("roll_call_no"), 0, 1000)
        absent = u.int_in(d.get("roll_call_absent"), 0, 1000)
        board = u.int_in(d.get("board_size"), 1, 100)
        if yes is None or no is None or absent is None or board is None:
            return u.inv(tid, "bad_votes")
        total = yes + no + absent
        if total != board:
            return u.inv(tid, "tally_mismatch")
        if lead < mn:
            return u.inv(tid, "short_notice")
        return {"task_id": tid, "status": "valid", "notice_ok": True, "tally_ok": True, "total_votes": total, "lead_hours": lead}

    def fn_render_tax(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = sorted(k for k in ("notice_mailed", "outside_us") if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        start = u.parse_date(d.get("notice_mailed"))
        if start is None:
            return u.inv(tid, "bad_date")
        outside = d.get("outside_us")
        if not isinstance(outside, bool):
            return u.inv(tid, "bad_flag")

        def obs(y, m, dd):
            h = datetime.date(y, m, dd)
            if h.weekday() == 5:
                return h - datetime.timedelta(days=1)
            if h.weekday() == 6:
                return h + datetime.timedelta(days=1)
            return h

        def nth(y, m, wd, k):
            f = datetime.date(y, m, 1)
            f = f + datetime.timedelta(days=(wd - f.weekday()) % 7)
            return f + datetime.timedelta(days=7 * (k - 1))

        def last(y, m, wd):
            nxt = datetime.date(y + 1, 1, 1) if m == 12 else datetime.date(y, m + 1, 1)
            e = nxt - datetime.timedelta(days=1)
            return e - datetime.timedelta(days=(e.weekday() - wd) % 7)

        hol = set()
        for yy in (start.year - 1, start.year, start.year + 1):
            hol.add(obs(yy, 1, 1))
            hol.add(nth(yy, 1, 0, 3))
            hol.add(nth(yy, 2, 0, 3))
            hol.add(last(yy, 5, 0))
            hol.add(obs(yy, 6, 19))
            hol.add(obs(yy, 7, 4))
            hol.add(nth(yy, 9, 0, 1))
            hol.add(nth(yy, 10, 0, 2))
            hol.add(obs(yy, 11, 11))
            hol.add(nth(yy, 11, 3, 4))
            hol.add(obs(yy, 12, 25))
            hol.add(obs(yy, 4, 16))
            if yy >= 1965 and yy % 4 == 1:
                hol.add(obs(yy, 1, 20))
        days = 150 if outside else 90
        raw = start + datetime.timedelta(days=days)
        cur = raw
        while cur.weekday() >= 5 or cur in hol:
            cur = cur + datetime.timedelta(days=1)
        return {"task_id": tid, "status": "valid", "deadline": cur.isoformat(), "statutory_days": days, "adjusted": cur != raw}

    RENDER_FNS = {
        "leg-state-seed-to-sale-audit": fn_render_seed_sale,
        "leg-stateramp-ato-clause-check": fn_render_ato,
        "leg-subaward-ffata-reporting": fn_render_ffata,
        "leg-sunshine-open-meetings-chk": fn_render_sunshine,
        "leg-tax-court-90day-petition": fn_render_tax,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_leg_uk_companies_house_cs01(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            d = {}
        req = ("review_date", "cs01_date", "sic_code", "registered_office")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        hj = "pscs" in d and d.get("pscs") not in (None, "")
        hc = "pscs_csv" in d and d.get("pscs_csv") not in (None, "")
        if not hj and not hc:
            miss.append("pscs")
        if miss:
            return u.need(tid, miss)
        rd = u.parse_date(d.get("review_date"))
        cd = u.parse_date(d.get("cs01_date"))
        if rd is None or cd is None:
            return u.inv(tid, "bad_date")
        rows = []
        if hc:
            raw = d.get("pscs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("name", "pct"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_csv")
                nm = u.str_id(r[0])
                pc = u.csv_int(r[1], 0, 100)
                if nm is None or pc is None:
                    return u.inv(tid, "bad_csv")
                rows.append((nm, pc))
        else:
            arr = d.get("pscs")
            if not isinstance(arr, list) or not arr or len(arr) > 50:
                return u.inv(tid, "bad_psc")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_psc")
                nm = u.str_id(it.get("name")) if isinstance(it.get("name"), str) else None
                pc = u.int_in(it.get("pct"), 0, 100)
                if nm is None or pc is None:
                    return u.inv(tid, "bad_psc")
                rows.append((nm, pc))
        if not rows:
            return u.inv(tid, "bad_psc")
        for nm, pc in rows:
            if pc <= 25:
                return u.inv(tid, "psc_not_25")
        sic = u.int_in(d.get("sic_code"), 0, 99999)
        if sic is None or sic <= 0:
            return u.inv(tid, "bad_sic")
        ro = d.get("registered_office")
        if not isinstance(ro, str) or u.str_id(ro) is None:
            return u.inv(tid, "bad_office")
        due = rd + datetime.timedelta(days=14)
        if cd > due:
            return u.inv(tid, "deadline_exceeded")
        total = sum(pc for nm, pc in rows)
        return {"task_id": tid, "status": "valid", "psc_count": len(rows), "total_pct": total, "days_left": (due - cd).days}

    def fn_render_leg_uk_modern_slavery_stmt(tid, d, u):
        import datetime
        import calendar
        if not isinstance(d, dict):
            d = {}
        req = ("fy_end", "board_date", "published_date", "signed_director", "home_footer_link", "areas")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)
        fy = u.parse_date(d.get("fy_end"))
        bd = u.parse_date(d.get("board_date"))
        pd = u.parse_date(d.get("published_date"))
        if fy is None or bd is None or pd is None:
            return u.inv(tid, "bad_date")
        sd = d.get("signed_director")
        if not isinstance(sd, str) or u.str_id(sd) is None:
            return u.inv(tid, "no_sig")
        hf = d.get("home_footer_link")
        if isinstance(hf, bool):
            foot = hf
        elif isinstance(hf, str):
            foot = u.csv_bool(hf)
        else:
            foot = None
        if foot is not True:
            return u.inv(tid, "no_footer_link")
        ar = u.int_in(d.get("areas"), 0, 6)
        if ar != 6:
            return u.inv(tid, "bad_areas")
        year = fy.year
        month = fy.month + 6
        if month > 12:
            month -= 12
            year += 1
        day = fy.day
        last = calendar.monthrange(year, month)[1]
        if day > last:
            day = last
        deadline = datetime.date(year, month, day)
        if bd > pd:
            return u.inv(tid, "bad_board")
        if pd < fy or pd > deadline:
            return u.inv(tid, "pub_window")
        return {"task_id": tid, "status": "valid", "days_left": (deadline - pd).days, "areas": 6}

    def fn_render_leg_unclaimed_escheat_dormancy(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            d = {}
        req = ("last_contact", "mail_date")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        hj = "items" in d and d.get("items") not in (None, "")
        hc = "items_csv" in d and d.get("items_csv") not in (None, "")
        if not hj and not hc:
            miss.append("items")
        if miss:
            return u.need(tid, miss)
        lc = u.parse_date(d.get("last_contact"))
        md = u.parse_date(d.get("mail_date"))
        if lc is None or md is None:
            return u.inv(tid, "bad_date")
        items = []
        if hc:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("type", "amount"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_csv")
                tp = r[0]
                amt = u.csv_int(r[1], 1, 1000000000)
                if tp not in ("check", "credit") or amt is None:
                    return u.inv(tid, "bad_item")
                items.append((tp, amt))
        else:
            arr = d.get("items")
            if not isinstance(arr, list) or not arr or len(arr) > 50:
                return u.inv(tid, "bad_item")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_item")
                tp = it.get("type")
                amt = u.int_in(it.get("amount"), 1, 1000000000)
                if tp not in ("check", "credit") or amt is None:
                    return u.inv(tid, "bad_item")
                items.append((tp, amt))
        if not items:
            return u.inv(tid, "bad_item")
        earliest = None
        total = 0
        for tp, amt in items:
            years = 3 if tp == "check" else 5
            try:
                due = lc.replace(year=lc.year + years)
            except ValueError:
                due = lc.replace(year=lc.year + years, day=28)
            if earliest is None or due < earliest:
                earliest = due
            total += amt
        delta = (earliest - md).days
        if md > earliest or delta < 0 or delta > 60:
            return u.inv(tid, "mail_window")
        return {"task_id": tid, "status": "valid", "sum_cents": total, "window_days": delta}

    def fn_render_leg_usco_dmca_takedown_stat(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("log_date",)
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        hj = "notices" in d and d.get("notices") not in (None, "")
        hc = "notices_csv" in d and d.get("notices_csv") not in (None, "")
        if not hj and not hc:
            miss.append("notices")
        if miss:
            return u.need(tid, miss)
        ld = u.parse_date(d.get("log_date"))
        if ld is None:
            return u.inv(tid, "bad_date")
        rows = []
        if hc:
            raw = d.get("notices_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("sig", "work_url", "inf_url", "contact", "good_faith", "perjury"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "bad_csv")
                rows.append((u.str_id(r[0]), r[1], r[2], u.str_id(r[3]), u.csv_bool(r[4]), u.csv_bool(r[5])))
        else:
            arr = d.get("notices")
            if not isinstance(arr, list) or not arr or len(arr) > 50:
                return u.inv(tid, "dmca_invalid")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "dmca_invalid")
                sig = u.str_id(it.get("sig")) if isinstance(it.get("sig"), str) else None
                ct = u.str_id(it.get("contact")) if isinstance(it.get("contact"), str) else None
                gf = it.get("good_faith")
                pj = it.get("perjury")
                if isinstance(gf, str):
                    gf = u.csv_bool(gf)
                if isinstance(pj, str):
                    pj = u.csv_bool(pj)
                rows.append((sig, it.get("work_url"), it.get("inf_url"), ct, gf, pj))
        if not rows:
            return u.inv(tid, "dmca_invalid")
        for sig, wu, iu, ct, gf, pj in rows:
            if sig is None or ct is None or gf is not True or pj is not True:
                return u.inv(tid, "dmca_invalid")
            if not isinstance(wu, str) or not isinstance(iu, str):
                return u.inv(tid, "dmca_invalid")
            if " " in wu or " " in iu or len(wu) < 10 or len(iu) < 10:
                return u.inv(tid, "dmca_invalid")
            if not (wu.startswith("http://") or wu.startswith("https://")):
                return u.inv(tid, "dmca_invalid")
            if not (iu.startswith("http://") or iu.startswith("https://")):
                return u.inv(tid, "dmca_invalid")
            if "." not in wu.split("://", 1)[1] or "." not in iu.split("://", 1)[1]:
                return u.inv(tid, "dmca_invalid")
        return {"task_id": tid, "status": "valid", "notice_count": len(rows), "elements": 6}

    def fn_render_leg_usco_group_reg_eligibility(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("author", "claimant", "pub_year")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        hj = "works" in d and d.get("works") not in (None, "")
        hc = "works_csv" in d and d.get("works_csv") not in (None, "")
        if not hj and not hc:
            miss.append("works")
        if miss:
            return u.need(tid, miss)
        au = d.get("author")
        cl = d.get("claimant")
        if not isinstance(au, str) or not isinstance(cl, str):
            return u.inv(tid, "bad_party")
        au2 = u.str_id(au)
        cl2 = u.str_id(cl)
        if au2 is None or cl2 is None:
            return u.inv(tid, "bad_party")
        py = u.int_in(d.get("pub_year"), 1000, 2100)
        if py is None:
            return u.inv(tid, "bad_year")
        works = []
        if hc:
            raw = d.get("works_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("title", "kind", "year", "author", "claimant"), max_rows=800)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_csv")
                works.append((u.str_id(r[0]), r[1], u.csv_int(r[2], 1000, 2100), u.str_id(r[3]), u.str_id(r[4])))
        else:
            arr = d.get("works")
            if not isinstance(arr, list) or not arr or len(arr) > 800:
                return u.inv(tid, "bad_work")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_work")
                t = u.str_id(it.get("title")) if isinstance(it.get("title"), str) else None
                a = u.str_id(it.get("author")) if isinstance(it.get("author"), str) else None
                c = u.str_id(it.get("claimant")) if isinstance(it.get("claimant"), str) else None
                works.append((t, it.get("kind"), u.int_in(it.get("year"), 1000, 2100), a, c))
        if not works:
            return u.inv(tid, "bad_work")
        photos = 0
        literary = 0
        for t, k, y, a, c in works:
            if t is None:
                return u.inv(tid, "bad_work")
            if k == "photo":
                photos += 1
            elif k == "literary":
                literary += 1
            else:
                return u.inv(tid, "bad_kind")
            if y != py:
                return u.inv(tid, "bad_year")
            if a != au2 or c != cl2:
                return u.inv(tid, "parity")
        if photos > 750 or literary > 50:
            return u.inv(tid, "cap_exceeded")
        return {"task_id": tid, "status": "valid", "photo_count": photos, "literary_count": literary}

    RENDER_FNS = {
        "leg-uk-companies-house-cs01": fn_render_leg_uk_companies_house_cs01,
        "leg-uk-modern-slavery-stmt": fn_render_leg_uk_modern_slavery_stmt,
        "leg-unclaimed-escheat-dormancy": fn_render_leg_unclaimed_escheat_dormancy,
        "leg-usco-dmca-takedown-stat": fn_render_leg_usco_dmca_takedown_stat,
        "leg-usco-group-reg-eligibility": fn_render_leg_usco_group_reg_eligibility,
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
