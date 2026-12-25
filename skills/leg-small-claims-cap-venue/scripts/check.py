#!/usr/bin/env python3
"""Clean-room independent verifier for leg-small-claims-cap-venue."""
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
    def check_small_claims(tid, d, u):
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
        if len(rows) == 0:
            return u.inv(tid, "BAD_BODY")
        out, flagged = [], 0
        for pr, ds, ts, fd, sv in rows:
            c_ok = cap >= pr
            v_ok = state == ds or state == ts
            dl = (sv - fd).days
            s_ok = dl >= 0 and dl <= 30
            ok = c_ok and v_ok and s_ok
            if not ok:
                flagged = flagged + 1
            out.append({"cap_ok": c_ok, "venue_ok": v_ok, "service_ok": s_ok, "ok": ok})
        return {"task_id": tid, "status": "valid", "cap": cap, "results": out, "total": len(out), "flagged": flagged}

    def check_sos_resignation(tid, d, u):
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
                if eid is None or st is None or nd is None:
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
                if eid is None or st is None or nd is None:
                    return u.inv(tid, "BAD_BODY")
                rows.append((eid, nd))
        else:
            return u.need(tid, ["notices_csv"])
        if len(rows) == 0:
            return u.inv(tid, "BAD_BODY")
        seen, out, risk = [], [], 0
        for eid, nd in rows:
            if eid in seen:
                return u.inv(tid, "DUP_ENTITY")
            seen.append(eid)
            eff = nd + timedelta(days=31)
            left = (eff - as_of).days
            ar = left <= 0
            risk = risk + (1 if ar else 0)
            out.append({"effective": eff.isoformat(), "days_left": left, "at_risk": ar})
        return {"task_id": tid, "status": "valid", "as_of": as_of.isoformat(), "results": out, "at_risk": risk}

    def check_ssa_appeal(tid, d, u):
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
        if len(rows) == 0:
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

    def check_stat_audit(tid, d, u):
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
        if len(rows) == 0:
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
            ac = 0
            bc = 0
            if a[1] <= t1:
                ac += 1
            if a[2] <= t2:
                ac += 1
            if a[3] <= t3:
                ac += 1
            if b[1] <= t1:
                bc += 1
            if b[2] <= t2:
                bc += 1
            if b[3] <= t3:
                bc += 1
            need_audit = not (ac >= 2 and bc >= 2)
            if need_audit:
                audited += 1
            out.append({"fy1": a[0], "fy2": b[0], "audited": need_audit})
        return {"task_id": tid, "status": "valid", "results": out, "total": len(out), "audited": audited}

    def check_benefit_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_BODY")
        req = ["state", "contributions", "revenue", "prior_revenue"]
        miss = []
        for k in req:
            if d.get(k) is None or d.get(k) == "":
                miss.append(k)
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
        if contrib is None or rev is None or prior is None:
            return u.inv(tid, "BAD_BODY")
        audit_th, review_th = gates[state]
        total = contrib + rev
        if total < review_th:
            tier = "NONE"
        elif total < audit_th:
            tier = "REVIEW"
        else:
            tier = "AUDIT"
        crossed = (tier == "AUDIT") and (prior < audit_th)
        return {"task_id": tid, "status": "valid", "tier": tier, "audit_threshold": audit_th, "review_threshold": review_th, "total": total, "crossed_audit": crossed}

    CHECK_FNS = {
        "leg-small-claims-cap-venue": check_small_claims,
        "leg-sos-agent-resignation-sla": check_sos_resignation,
        "leg-ssa-appeals-60plus5-calc": check_ssa_appeal,
        "leg-stat-audit-size-threshold": check_stat_audit,
        "leg-state-benefit-report-audit": check_benefit_report,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_charitable(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        av = d.get("as_of"); jv = d.get("filings"); cv = d.get("filings_csv")
        if jv is not None and not isinstance(jv, list): return u.inv(tid, "bad_input")
        if cv is not None and not isinstance(cv, str): return u.inv(tid, "bad_input")
        missing = []
        if av is None or av == "": missing.append("as_of")
        if not (isinstance(jv, list) and jv) and not (isinstance(cv, str) and cv.strip()):
            missing.append("filings")
        if missing: return u.need(tid, missing)
        ad = u.parse_date(av)
        if ad is None: return u.inv(tid, "bad_input")
        data = []
        if isinstance(jv, list) and len(jv) > 0:
            for item in jv:
                if not isinstance(item, dict): return u.inv(tid, "bad_input")
                data.append([item.get("state"), item.get("status"), item.get("expires"), item.get("revenue")])
        else:
            got = u.parse_csv(cv, ("state", "status", "expires", "revenue"), max_rows=50)
            if not isinstance(got, list) or len(got) == 0: return u.inv(tid, "bad_input")
            for row in got:
                if not isinstance(row, list) or len(row) != 4: return u.inv(tid, "bad_input")
                data.append(row)
        active = 0; expired = 0; gross = 0
        for row in data:
            code = u.str_id(row[0], cap=2)
            if code is None or len(code) != 2 or not code.isalpha() or not code.isupper(): return u.inv(tid, "bad_input")
            stat_raw = row[1]
            if not isinstance(stat_raw, str): return u.inv(tid, "bad_input")
            status = stat_raw.strip().lower()
            if status != "active" and status != "inactive": return u.inv(tid, "bad_input")
            exp_raw = row[2]
            if not isinstance(exp_raw, str): return u.inv(tid, "bad_input")
            expiry = u.parse_date(exp_raw)
            if expiry is None: return u.inv(tid, "bad_input")
            rev_raw = row[3]
            rev = u.csv_int(rev_raw, 0, 10**12) if isinstance(rev_raw, str) else u.int_in(rev_raw, 0, 10**12)
            if rev is None: return u.inv(tid, "bad_input")
            gross += rev
            if status == "active":
                active += 1
                if expiry.toordinal() < ad.toordinal(): expired += 1
        threshold = "none"
        if gross >= 1000000: threshold = "audit"
        elif gross >= 500000: threshold = "review_high"
        elif gross >= 250000: threshold = "review"
        return {"task_id": tid, "status": "valid", "active_count": active, "compliant_count": active - expired, "expired_count": expired, "total_revenue": gross, "threshold": threshold}

    def fn_check_annual(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        jv = d.get("items"); cv = d.get("items_csv")
        if jv is not None and not isinstance(jv, list): return u.inv(tid, "bad_input")
        if cv is not None and not isinstance(cv, str): return u.inv(tid, "bad_input")
        if not (isinstance(jv, list) and jv) and not (isinstance(cv, str) and cv.strip()):
            return u.need(tid, ["items"])
        data = []
        if isinstance(jv, list) and len(jv) > 0:
            for row in jv:
                if not isinstance(row, dict): return u.inv(tid, "bad_input")
                data.append([row.get("state"), row.get("fee"), row.get("franchise"), row.get("penalty"), row.get("agent"), row.get("gl")])
        else:
            got = u.parse_csv(cv, ("state", "fee", "franchise", "penalty", "agent", "gl"), max_rows=50)
            if not isinstance(got, list) or len(got) == 0: return u.inv(tid, "bad_input")
            for row in got:
                if not isinstance(row, list) or len(row) != 6: return u.inv(tid, "bad_input")
                data.append(row)
        due = 0; gl = 0; count = 0
        for row in data:
            code = u.str_id(row[0], cap=2)
            if code is None or len(code) != 2 or not code.isalpha() or not code.isupper(): return u.inv(tid, "bad_input")
            nums = []
            for cell in row[1:]:
                val = u.csv_int(cell, 0, 10**12) if isinstance(cell, str) else u.int_in(cell, 0, 10**12)
                if val is None: return u.inv(tid, "bad_input")
                nums.append(val)
            due += nums[0] + nums[1] + nums[2] + nums[3]
            gl += nums[4]
            count += 1
        variance = due - gl
        return {"task_id": tid, "status": "valid", "count": count, "total_due_cents": due, "gl_cents": gl, "variance_cents": variance, "reconciled": variance == 0}

    def fn_check_efiling(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        raw_date = d.get("filing_date"); raw_code = d.get("rejection_code")
        missing = []
        if raw_date is None or raw_date == "": missing.append("filing_date")
        if raw_code is None or raw_code == "": missing.append("rejection_code")
        if missing: return u.need(tid, missing)
        if not isinstance(raw_date, str) or not isinstance(raw_code, str): return u.inv(tid, "bad_input")
        fdate = u.parse_date(raw_date)
        if fdate is None: return u.inv(tid, "bad_input")
        code = u.str_id(raw_code, cap=80)
        if code is None: return u.inv(tid, "bad_input")
        if "ifp_granted" in d and type(d.get("ifp_granted")) is not bool: return u.inv(tid, "bad_input")
        ifp = d.get("ifp_granted", False)
        table = {"wrong_caption": ("correct_caption", 7), "missing_pdfa": ("convert_pdfa", 7), "unredacted_ssn": ("redact_ssn", 5)}
        if code in table:
            action, days = table[code]
        elif code == "unpaid_fee":
            action, days = ("submit_ifp_order" if ifp else "pay_fee"), 10
        else:
            return u.inv(tid, "bad_input")
        from datetime import timedelta
        cutoff = fdate + timedelta(days=days)
        return {"task_id": tid, "status": "valid", "cure_action": action, "cutoff_date": cutoff.isoformat(), "cutoff_days": days, "fee_waived": bool(ifp and code == "unpaid_fee")}

    def fn_check_franchise(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        jv = d.get("offers"); cv = d.get("offers_csv")
        if jv is not None and not isinstance(jv, list): return u.inv(tid, "bad_input")
        if cv is not None and not isinstance(cv, str): return u.inv(tid, "bad_input")
        if not (isinstance(jv, list) and jv) and not (isinstance(cv, str) and cv.strip()):
            return u.need(tid, ["offers"])
        data = []
        if isinstance(jv, list) and len(jv) > 0:
            for row in jv:
                if not isinstance(row, dict): return u.inv(tid, "bad_input")
                data.append([row.get("state"), row.get("status"), row.get("expires"), row.get("offer"), row.get("receipt"), row.get("exec")])
        else:
            got = u.parse_csv(cv, ("state", "status", "expires", "offer", "receipt", "exec"), max_rows=50)
            if not isinstance(got, list) or len(got) == 0: return u.inv(tid, "bad_input")
            for row in got:
                if not isinstance(row, list) or len(row) != 6: return u.inv(tid, "bad_input")
                data.append(row)
        reg_all = True; cool_all = True; bad = 0; count = 0
        for row in data:
            code = u.str_id(row[0], cap=2)
            if code is None or len(code) != 2 or not code.isalpha() or not code.isupper(): return u.inv(tid, "bad_input")
            stat_raw = row[1]
            if not isinstance(stat_raw, str): return u.inv(tid, "bad_input")
            status = stat_raw.strip().lower()
            if status != "active" and status != "inactive": return u.inv(tid, "bad_input")
            dates = []
            for cell in row[2:]:
                if not isinstance(cell, str): return u.inv(tid, "bad_input")
                dv = u.parse_date(cell)
                if dv is None: return u.inv(tid, "bad_input")
                dates.append(dv)
            reg_ok = status == "active" and dates[0].toordinal() >= dates[1].toordinal()
            cool_ok = dates[3].toordinal() - dates[2].toordinal() >= 14
            if not reg_ok: reg_all = False
            if not cool_ok: cool_all = False
            if not (reg_ok and cool_ok): bad += 1
            count += 1
        return {"task_id": tid, "status": "valid", "count": count, "violations": bad, "reg_ok": reg_all, "cooling_ok": cool_all, "compliant": bad == 0}

    def fn_check_grant(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        gv = d.get("grant_cents"); fv = d.get("match_floor_pct"); lj = d.get("ledger"); lc = d.get("ledger_csv")
        if lj is not None and not isinstance(lj, list): return u.inv(tid, "bad_input")
        if lc is not None and not isinstance(lc, str): return u.inv(tid, "bad_input")
        missing = []
        if gv is None or gv == "": missing.append("grant_cents")
        if fv is None or fv == "": missing.append("match_floor_pct")
        if not (isinstance(lj, list) and lj) and not (isinstance(lc, str) and lc.strip()): missing.append("ledger")
        if missing: return u.need(tid, missing)
        grant = u.csv_int(gv, 1, 10**12) if isinstance(gv, str) else u.int_in(gv, 1, 10**12)
        floor = u.csv_int(fv, 0, 100) if isinstance(fv, str) else u.int_in(fv, 0, 100)
        if grant is None or floor is None: return u.inv(tid, "bad_input")
        data = []
        if isinstance(lj, list) and len(lj) > 0:
            for row in lj:
                if not isinstance(row, dict): return u.inv(tid, "bad_input")
                data.append([row.get("kind"), row.get("amount_cents"), row.get("rate_pct")])
        else:
            got = u.parse_csv(lc, ("kind", "amount_cents", "rate_pct"), max_rows=50)
            if not isinstance(got, list) or len(got) == 0: return u.inv(tid, "bad_input")
            for row in got:
                if not isinstance(row, list) or len(row) != 3: return u.inv(tid, "bad_input")
                data.append(row)
        match = 0; count = 0
        for row in data:
            kraw = row[0]
            if not isinstance(kraw, str): return u.inv(tid, "bad_input")
            kind = kraw.strip().lower()
            if kind != "cash" and kind != "in-kind": return u.inv(tid, "bad_input")
            araw = row[1]; rraw = row[2]
            amt = u.csv_int(araw, 0, 10**12) if isinstance(araw, str) else u.int_in(araw, 0, 10**12)
            rate = u.csv_int(rraw, 1, 100) if isinstance(rraw, str) else u.int_in(rraw, 1, 100)
            if amt is None or rate is None: return u.inv(tid, "bad_input")
            if kind == "cash" and rate != 100: return u.inv(tid, "bad_input")
            match += u.div_he(amt * rate, 100)
            count += 1
        pct = u.div_he(match * 100, grant)
        return {"task_id": tid, "status": "valid", "count": count, "total_match_cents": match, "match_pct": pct, "meets_floor": match * 100 >= floor * grant}

    CHECK_FNS = {
        "leg-state-charitable-reg-audit": fn_check_charitable,
        "leg-state-charity-annual-audit": fn_check_annual,
        "leg-state-efiling-ifp-triage": fn_check_efiling,
        "leg-state-franchise-reg-14d": fn_check_franchise,
        "leg-state-grant-match-verify": fn_check_grant,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_seed_sale(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in ("facility_id",) if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("facility_id")) is None:
            return u.inv(tid, "bad_facility")
        hdr = ("lot_id", "facility_grams", "state_grams", "facility_logged", "state_logged")
        data = []
        mr = d.get("manifest_csv")
        if isinstance(mr, str):
            p = u.parse_csv(mr, hdr)
            if p is None:
                return u.inv(tid, "bad_csv")
            for row in p:
                lid = u.str_id(row[0])
                fg = u.csv_int(row[1], 0, 10**9)
                sg = u.csv_int(row[2], 0, 10**9)
                fl = u.csv_bool(row[3])
                sl = u.csv_bool(row[4])
                if lid is None or fg is None or sg is None or fl is None or sl is None:
                    return u.inv(tid, "bad_row")
                data.append((lid, fg, sg, fl, sl))
        elif "rows" in d and d.get("rows") is not None:
            jr = d.get("rows")
            if not isinstance(jr, list) or len(jr) < 1 or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for it in jr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                lid = u.str_id(it.get("lot_id"))
                fg = u.int_in(it.get("facility_grams"), 0, 10**9)
                sg = u.int_in(it.get("state_grams"), 0, 10**9)
                fl = it.get("facility_logged")
                sl = it.get("state_logged")
                if lid is None or fg is None or sg is None or not isinstance(fl, bool) or not isinstance(sl, bool):
                    return u.inv(tid, "bad_row")
                data.append((lid, fg, sg, fl, sl))
        else:
            return u.need(tid, ["manifest_csv"])
        if len(data) == 0:
            return u.inv(tid, "no_rows")
        seen = set()
        fset = set()
        sset = set()
        grams = 0
        for lid, fg, sg, fl, sl in data:
            if lid in seen:
                return u.inv(tid, "dup_lot")
            seen.add(lid)
            if fg != sg:
                return u.inv(tid, "gram_mismatch")
            grams += fg
            if fl:
                fset.add(lid)
            if sl:
                sset.add(lid)
        if fset != sset:
            return u.inv(tid, "lot_mismatch")
        if len(fset) == 0:
            return u.inv(tid, "no_logged_lots")
        return {"task_id": tid, "status": "valid", "lot_count": len(data), "logged_count": len(fset), "total_grams": grams, "bijection_ok": True, "gram_parity": True}

    def fn_check_ato(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("impact_level", "ato_date", "authorization_active", "boundary_systems", "poam_notice_days")
        miss = sorted([k for k in req if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        lvl = d.get("impact_level")
        if not isinstance(lvl, str) or lvl not in ("Low", "Moderate"):
            return u.inv(tid, "bad_impact")
        if u.parse_date(d.get("ato_date")) is None:
            return u.inv(tid, "bad_date")
        act = d.get("authorization_active")
        if not isinstance(act, bool):
            return u.inv(tid, "bad_bool")
        if act is False:
            return u.inv(tid, "ato_inactive")
        bs = d.get("boundary_systems")
        if not isinstance(bs, list) or len(bs) < 1 or len(bs) > 100:
            return u.inv(tid, "bad_boundary")
        s = set()
        for item in bs:
            sid = u.str_id(item)
            if sid is None:
                return u.inv(tid, "bad_boundary")
            if sid in s:
                return u.inv(tid, "dup_boundary")
            s.add(sid)
        poam = u.int_in(d.get("poam_notice_days"), 1, 365)
        if poam is None:
            return u.inv(tid, "bad_poam")
        if poam > 30:
            return u.inv(tid, "poam_notice_late")
        return {"task_id": tid, "status": "valid", "impact_level": lvl, "authorization_active": True, "boundary_count": len(s), "poam_notice_days": poam}

    def fn_check_ffata(tid, d, u):
        import datetime, calendar
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in ("agency_id",) if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("agency_id")) is None:
            return u.inv(tid, "bad_agency")
        hdr = ("subaward_id", "amount", "obligation_date", "federal")
        data = []
        lr = d.get("ledger_csv")
        if isinstance(lr, str):
            p = u.parse_csv(lr, hdr)
            if p is None:
                return u.inv(tid, "bad_csv")
            for row in p:
                sid = u.str_id(row[0])
                amt = u.csv_int(row[1], 0, 10**12)
                od = u.parse_date(row[2])
                fed = u.csv_bool(row[3])
                if sid is None or amt is None or od is None or fed is None:
                    return u.inv(tid, "bad_row")
                data.append((sid, amt, od, fed))
        elif "rows" in d and d.get("rows") is not None:
            jr = d.get("rows")
            if not isinstance(jr, list) or len(jr) < 1 or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            for it in jr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                sid = u.str_id(it.get("subaward_id"))
                amt = u.int_in(it.get("amount"), 0, 10**12)
                od = u.parse_date(it.get("obligation_date"))
                fed = it.get("federal")
                if sid is None or amt is None or od is None or not isinstance(fed, bool):
                    return u.inv(tid, "bad_row")
                data.append((sid, amt, od, fed))
        else:
            return u.need(tid, ["ledger_csv"])
        if len(data) == 0:
            return u.inv(tid, "no_rows")
        seen = set()
        for sid, amt, od, fed in data:
            if sid in seen:
                return u.inv(tid, "dup_sub")
            seen.add(sid)
        q = []
        for sid, amt, od, fed in data:
            if fed and amt >= 30000:
                q.append((sid, amt, od))
        if len(q) == 0:
            return u.inv(tid, "no_reportable")
        total = 0
        dues = []
        for sid, amt, od in q:
            total += amt
            y = od.year + 1 if od.month == 12 else od.year
            m = 1 if od.month == 12 else od.month + 1
            dues.append(datetime.date(y, m, calendar.monthrange(y, m)[1]))
        due = max(dues)
        ymd = "%04d%02d%02d" % (due.year, due.month, due.day)
        ics = "BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nDTSTART;VALUE=DATE:" + ymd + "\nSUMMARY:FFATA FSRS due\nEND:VEVENT\nEND:VCALENDAR"
        return {"task_id": tid, "status": "valid", "qualified_count": len(q), "total_amount": total, "due_date": due.isoformat(), "ics": ics}

    def fn_check_sunshine(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("agenda_lead_hours", "min_notice_hours", "closed_session_citation", "roll_call_yes", "roll_call_no", "roll_call_absent", "board_size")
        miss = sorted([k for k in req if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        lead = u.int_in(d.get("agenda_lead_hours"), 0, 10000)
        if lead is None:
            return u.inv(tid, "bad_lead")
        mn = u.int_in(d.get("min_notice_hours"), 0, 10000)
        if mn is None:
            return u.inv(tid, "bad_min")
        cite = u.str_id(d.get("closed_session_citation"), 120)
        if cite is None or len(cite) < 3:
            return u.inv(tid, "bad_citation")
        y = u.int_in(d.get("roll_call_yes"), 0, 1000)
        n = u.int_in(d.get("roll_call_no"), 0, 1000)
        a = u.int_in(d.get("roll_call_absent"), 0, 1000)
        b = u.int_in(d.get("board_size"), 1, 100)
        if y is None or n is None or a is None or b is None:
            return u.inv(tid, "bad_votes")
        tot = y + n + a
        if tot != b:
            return u.inv(tid, "tally_mismatch")
        if lead < mn:
            return u.inv(tid, "short_notice")
        return {"task_id": tid, "status": "valid", "notice_ok": True, "tally_ok": True, "total_votes": tot, "lead_hours": lead}

    def fn_check_tax(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in ("notice_mailed", "outside_us") if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        start = u.parse_date(d.get("notice_mailed"))
        if start is None:
            return u.inv(tid, "bad_date")
        outside = d.get("outside_us")
        if not isinstance(outside, bool):
            return u.inv(tid, "bad_flag")

        def shift(y, m, dd):
            x = datetime.date(y, m, dd)
            if x.weekday() == 5:
                return x - datetime.timedelta(days=1)
            if x.weekday() == 6:
                return x + datetime.timedelta(days=1)
            return x

        def weekday_n(y, m, wd, k):
            x = datetime.date(y, m, 1)
            x = x + datetime.timedelta(days=(wd - x.weekday()) % 7)
            return x + datetime.timedelta(days=7 * (k - 1))

        def weekday_last(y, m, wd):
            nm = datetime.date(y + 1, 1, 1) if m == 12 else datetime.date(y, m + 1, 1)
            x = nm - datetime.timedelta(days=1)
            return x - datetime.timedelta(days=(x.weekday() - wd) % 7)

        holidays = set()
        for yr in (start.year - 1, start.year, start.year + 1):
            holidays.add(shift(yr, 1, 1))
            holidays.add(weekday_n(yr, 1, 0, 3))
            holidays.add(weekday_n(yr, 2, 0, 3))
            holidays.add(weekday_last(yr, 5, 0))
            holidays.add(shift(yr, 6, 19))
            holidays.add(shift(yr, 7, 4))
            holidays.add(weekday_n(yr, 9, 0, 1))
            holidays.add(weekday_n(yr, 10, 0, 2))
            holidays.add(shift(yr, 11, 11))
            holidays.add(weekday_n(yr, 11, 3, 4))
            holidays.add(shift(yr, 12, 25))
            holidays.add(shift(yr, 4, 16))
            if yr >= 1965 and yr % 4 == 1:
                holidays.add(shift(yr, 1, 20))
        days = 150 if outside else 90
        raw = start + datetime.timedelta(days=days)
        cur = raw
        while cur.weekday() > 4 or cur in holidays:
            cur = cur + datetime.timedelta(days=1)
        return {"task_id": tid, "status": "valid", "deadline": cur.isoformat(), "statutory_days": days, "adjusted": cur != raw}

    CHECK_FNS = {
        "leg-state-seed-to-sale-audit": fn_check_seed_sale,
        "leg-stateramp-ato-clause-check": fn_check_ato,
        "leg-subaward-ffata-reporting": fn_check_ffata,
        "leg-sunshine-open-meetings-chk": fn_check_sunshine,
        "leg-tax-court-90day-petition": fn_check_tax,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_leg_uk_companies_house_cs01(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            d = {}
        req = ("review_date", "cs01_date", "sic_code", "registered_office")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        has_json = "pscs" in d and d.get("pscs") not in (None, "")
        has_csv = "pscs_csv" in d and d.get("pscs_csv") not in (None, "")
        if not has_json and not has_csv:
            miss.append("pscs")
        if miss:
            return u.need(tid, miss)
        review = u.parse_date(d.get("review_date"))
        filed = u.parse_date(d.get("cs01_date"))
        if review is None or filed is None:
            return u.inv(tid, "bad_date")
        pscs = []
        if has_csv:
            raw = d.get("pscs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("name", "pct"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_csv")
                nm = u.str_id(row[0])
                pc = u.csv_int(row[1], 0, 100)
                if nm is None or pc is None:
                    return u.inv(tid, "bad_csv")
                pscs.append((nm, pc))
        else:
            arr = d.get("pscs")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_psc")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_psc")
                nm = u.str_id(item.get("name")) if isinstance(item.get("name"), str) else None
                pc = u.int_in(item.get("pct"), 0, 100)
                if nm is None or pc is None:
                    return u.inv(tid, "bad_psc")
                pscs.append((nm, pc))
        if len(pscs) == 0:
            return u.inv(tid, "bad_psc")
        for nm, pc in pscs:
            if pc <= 25:
                return u.inv(tid, "psc_not_25")
        sic = u.int_in(d.get("sic_code"), 0, 99999)
        if sic is None or sic <= 0:
            return u.inv(tid, "bad_sic")
        office = d.get("registered_office")
        if not isinstance(office, str) or u.str_id(office) is None:
            return u.inv(tid, "bad_office")
        deadline = review + datetime.timedelta(days=14)
        if filed > deadline:
            return u.inv(tid, "deadline_exceeded")
        total = 0
        for nm, pc in pscs:
            total += pc
        return {"task_id": tid, "status": "valid", "psc_count": len(pscs), "total_pct": total, "days_left": (deadline - filed).days}

    def fn_check_leg_uk_modern_slavery_stmt(tid, d, u):
        import datetime
        import calendar
        if not isinstance(d, dict):
            d = {}
        req = ("fy_end", "board_date", "published_date", "signed_director", "home_footer_link", "areas")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        if miss:
            return u.need(tid, miss)
        fy_end = u.parse_date(d.get("fy_end"))
        board = u.parse_date(d.get("board_date"))
        published = u.parse_date(d.get("published_date"))
        if fy_end is None or board is None or published is None:
            return u.inv(tid, "bad_date")
        signer = d.get("signed_director")
        if not isinstance(signer, str) or u.str_id(signer) is None:
            return u.inv(tid, "no_sig")
        link = d.get("home_footer_link")
        if isinstance(link, bool):
            ok_link = link
        elif isinstance(link, str):
            ok_link = u.csv_bool(link)
        else:
            ok_link = None
        if ok_link is not True:
            return u.inv(tid, "no_footer_link")
        areas = u.int_in(d.get("areas"), 0, 6)
        if areas != 6:
            return u.inv(tid, "bad_areas")
        y = fy_end.year
        m = fy_end.month + 6
        if m > 12:
            m -= 12
            y += 1
        day = min(fy_end.day, calendar.monthrange(y, m)[1])
        deadline = datetime.date(y, m, day)
        if board > published:
            return u.inv(tid, "bad_board")
        if published < fy_end or published > deadline:
            return u.inv(tid, "pub_window")
        return {"task_id": tid, "status": "valid", "days_left": (deadline - published).days, "areas": 6}

    def fn_check_leg_unclaimed_escheat_dormancy(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            d = {}
        req = ("last_contact", "mail_date")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        has_json = "items" in d and d.get("items") not in (None, "")
        has_csv = "items_csv" in d and d.get("items_csv") not in (None, "")
        if not has_json and not has_csv:
            miss.append("items")
        if miss:
            return u.need(tid, miss)
        last = u.parse_date(d.get("last_contact"))
        mail = u.parse_date(d.get("mail_date"))
        if last is None or mail is None:
            return u.inv(tid, "bad_date")
        ledger = []
        if has_csv:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("type", "amount"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_csv")
                tp = row[0]
                amt = u.csv_int(row[1], 1, 1000000000)
                if tp not in ("check", "credit") or amt is None:
                    return u.inv(tid, "bad_item")
                ledger.append((tp, amt))
        else:
            arr = d.get("items")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_item")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_item")
                tp = item.get("type")
                amt = u.int_in(item.get("amount"), 1, 1000000000)
                if tp not in ("check", "credit") or amt is None:
                    return u.inv(tid, "bad_item")
                ledger.append((tp, amt))
        if len(ledger) == 0:
            return u.inv(tid, "bad_item")
        earliest = None
        total = 0
        for tp, amt in ledger:
            years = 3 if tp == "check" else 5
            try:
                due = last.replace(year=last.year + years)
            except ValueError:
                due = last.replace(year=last.year + years, day=28)
            if earliest is None or due < earliest:
                earliest = due
            total += amt
        delta = (earliest - mail).days
        if mail > earliest or delta < 0 or delta > 60:
            return u.inv(tid, "mail_window")
        return {"task_id": tid, "status": "valid", "sum_cents": total, "window_days": delta}

    def fn_check_leg_usco_dmca_takedown_stat(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("log_date",)
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        has_json = "notices" in d and d.get("notices") not in (None, "")
        has_csv = "notices_csv" in d and d.get("notices_csv") not in (None, "")
        if not has_json and not has_csv:
            miss.append("notices")
        if miss:
            return u.need(tid, miss)
        log = u.parse_date(d.get("log_date"))
        if log is None:
            return u.inv(tid, "bad_date")
        notices = []
        if has_csv:
            raw = d.get("notices_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("sig", "work_url", "inf_url", "contact", "good_faith", "perjury"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad_csv")
                notices.append((u.str_id(row[0]), row[1], row[2], u.str_id(row[3]), u.csv_bool(row[4]), u.csv_bool(row[5])))
        else:
            arr = d.get("notices")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "dmca_invalid")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "dmca_invalid")
                sig = u.str_id(item.get("sig")) if isinstance(item.get("sig"), str) else None
                ct = u.str_id(item.get("contact")) if isinstance(item.get("contact"), str) else None
                gf = item.get("good_faith")
                pj = item.get("perjury")
                if isinstance(gf, str):
                    gf = u.csv_bool(gf)
                if isinstance(pj, str):
                    pj = u.csv_bool(pj)
                notices.append((sig, item.get("work_url"), item.get("inf_url"), ct, gf, pj))
        if len(notices) == 0:
            return u.inv(tid, "dmca_invalid")
        for sig, wu, iu, ct, gf, pj in notices:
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
        return {"task_id": tid, "status": "valid", "notice_count": len(notices), "elements": 6}

    def fn_check_leg_usco_group_reg_eligibility(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("author", "claimant", "pub_year")
        miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
        has_json = "works" in d and d.get("works") not in (None, "")
        has_csv = "works_csv" in d and d.get("works_csv") not in (None, "")
        if not has_json and not has_csv:
            miss.append("works")
        if miss:
            return u.need(tid, miss)
        author = d.get("author")
        claimant = d.get("claimant")
        if not isinstance(author, str) or not isinstance(claimant, str):
            return u.inv(tid, "bad_party")
        author2 = u.str_id(author)
        claimant2 = u.str_id(claimant)
        if author2 is None or claimant2 is None:
            return u.inv(tid, "bad_party")
        year = u.int_in(d.get("pub_year"), 1000, 2100)
        if year is None:
            return u.inv(tid, "bad_year")
        works = []
        if has_csv:
            raw = d.get("works_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("title", "kind", "year", "author", "claimant"), max_rows=800)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                works.append((u.str_id(row[0]), row[1], u.csv_int(row[2], 1000, 2100), u.str_id(row[3]), u.str_id(row[4])))
        else:
            arr = d.get("works")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 800:
                return u.inv(tid, "bad_work")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_work")
                t = u.str_id(item.get("title")) if isinstance(item.get("title"), str) else None
                a = u.str_id(item.get("author")) if isinstance(item.get("author"), str) else None
                c = u.str_id(item.get("claimant")) if isinstance(item.get("claimant"), str) else None
                works.append((t, item.get("kind"), u.int_in(item.get("year"), 1000, 2100), a, c))
        if len(works) == 0:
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
            if y != year:
                return u.inv(tid, "bad_year")
            if a != author2 or c != claimant2:
                return u.inv(tid, "parity")
        if photos > 750 or literary > 50:
            return u.inv(tid, "cap_exceeded")
        return {"task_id": tid, "status": "valid", "photo_count": photos, "literary_count": literary}

    CHECK_FNS = {
        "leg-uk-companies-house-cs01": fn_check_leg_uk_companies_house_cs01,
        "leg-uk-modern-slavery-stmt": fn_check_leg_uk_modern_slavery_stmt,
        "leg-unclaimed-escheat-dormancy": fn_check_leg_unclaimed_escheat_dormancy,
        "leg-usco-dmca-takedown-stat": fn_check_leg_usco_dmca_takedown_stat,
        "leg-usco-group-reg-eligibility": fn_check_leg_usco_group_reg_eligibility,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Small-claims intake batch CSV + state limit table to cap & venue audit": "leg-small-claims-cap-venue",
  "Registered agent resignation notices CSV to 31-day state lapse alert": "leg-sos-agent-resignation-sla",
  "SSA disability denial dates CSV to 60-day + 5-day mail presumption .ics": "leg-ssa-appeals-60plus5-calc",
  "Subsidiary balance sheet, revenue & FTE CSV to EU/UK statutory audit gate": "leg-stat-audit-size-threshold",
  "Nonprofit/charity state financial threshold matrix to audited-FS trigger": "leg-state-benefit-report-audit",
  "Nonprofit fundraising states CSV + gross revenue to URS & audit gate": "leg-state-charitable-reg-audit",
  "Entity corporate annual report fees & late-penalty CSV to 50-state tie": "leg-state-charity-annual-audit",
  "State court e-filing rejection logs & IFP fee waivers to cure checklist": "leg-state-efiling-ifp-triage",
  "Franchise registration states + FDD delivery log CSV to 14-day rule QA": "leg-state-franchise-reg-14d",
  "Grant expenditure + in-kind match ledger CSV to 25% match-ratio tie-out": "leg-state-grant-match-verify",
  "Regulated batch transfer manifests CSV vs state track-trace export diff": "leg-state-seed-to-sale-audit",
  "State/local cloud RFP contract to FedRAMP/StateRAMP ATO & continuous audit": "leg-stateramp-ato-clause-check",
  "Subaward execution ledger CSV to FFATA >=$30k next-month-end filing .ics": "leg-subaward-ffata-reporting",
  "Municipal board meeting packet & timestamp log to Sunshine Act 72h audit": "leg-sunshine-open-meetings-chk",
  "IRS Notice of Deficiency mailing dates to 90d/150d Tax Court petition": "leg-tax-court-90day-petition",
  "UK subsidiary PSC register & shareholdings CSV to CS01 Confirmation audit": "leg-uk-companies-house-cs01",
  "UK Modern Slavery / CA Transparency Act PDF metadata to board & link QA": "leg-uk-modern-slavery-stmt",
  "Stale check & credit-balance ledger CSV to state escheat dormancy & due": "leg-unclaimed-escheat-dormancy",
  "Copyright infringement takedown log CSV to 512(c)(3) 6-element valid QA": "leg-usco-dmca-takedown-stat",
  "Photo/short-online-literary batch manifest CSV to USCO Group Reg limits": "leg-usco-group-reg-eligibility"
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
