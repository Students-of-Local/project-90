#!/usr/bin/env python3
"""Deterministic renderer for leg-cbp-180day-protest-clock."""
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
  "leg-cbp-180day-protest-clock": "leg-cbp-180day-protest-clock",
  "leg-cbp-ip-recordation-audit": "leg-cbp-ip-recordation-audit",
  "leg-cbp-isf-10plus2-timeliness": "leg-cbp-isf-10plus2-timeliness",
  "leg-cfius-mandatory-screener": "leg-cfius-mandatory-screener",
  "leg-cost-plus-fee-reconcile": "leg-cost-plus-fee-reconcile",
  "leg-delaware-228-prompt-notice": "leg-delaware-228-prompt-notice",
  "leg-delaware-franchise-tax-min": "leg-delaware-franchise-tax-min",
  "leg-ecoa-adverse-action-sla": "leg-ecoa-adverse-action-sla",
  "leg-edgar-10k-item1a-risk-diff": "leg-edgar-10k-item1a-risk-diff",
  "leg-edgar-13d-13g-clock-calc": "leg-edgar-13d-13g-clock-calc",
  "leg-edgar-form4-insider-xml": "leg-edgar-form4-insider-xml",
  "leg-edgar-s1-exhibit-sig-audit": "leg-edgar-s1-exhibit-sig-audit",
  "leg-eeoc-180-300-charge-clock": "leg-eeoc-180-300-charge-clock",
  "leg-emma-15c212-bond-clock": "leg-emma-15c212-bond-clock",
  "leg-epa-cercla-prp-alloc-sum": "leg-epa-cercla-prp-alloc-sum",
  "leg-epa-tri-dmr-exceedance": "leg-epa-tri-dmr-exceedance",
  "leg-epo-annuity-rule51-calc": "leg-epo-annuity-rule51-calc",
  "leg-epo-divisional-co-pendency": "leg-epo-divisional-co-pendency",
  "leg-erisa-5500-100-audit-gate": "leg-erisa-5500-100-audit-gate",
  "leg-fda-21cfr11-audit-trail": "leg-fda-21cfr11-audit-trail"
}
REQ_FIELDS = {
  "leg-cbp-180day-protest-clock": [
    "entries"
  ],
  "leg-cbp-ip-recordation-audit": [
    "as_of",
    "records"
  ],
  "leg-cbp-isf-10plus2-timeliness": [
    "filings"
  ],
  "leg-cfius-mandatory-screener": [
    "tid_us",
    "critical_tech",
    "foreign_gov_pct",
    "excepted_state"
  ],
  "leg-cost-plus-fee-reconcile": [
    "funded_ceiling_cents",
    "fee_ceiling_bp",
    "vouchers"
  ],
  "leg-delaware-228-prompt-notice": [
    "for_shares",
    "total_shares",
    "threshold_pct",
    "nonconsenting"
  ],
  "leg-delaware-franchise-tax-min": [
    "authorized_shares",
    "issued_shares",
    "gross_assets_cents",
    "months"
  ],
  "leg-ecoa-adverse-action-sla": [
    "applications"
  ],
  "leg-edgar-10k-item1a-risk-diff": [
    "prior_factors",
    "current_factors"
  ],
  "leg-edgar-13d-13g-clock-calc": [
    "events"
  ],
  "leg-edgar-form4-insider-xml": [
    "issuer_cik",
    "tx_type",
    "tx_date",
    "filing_date",
    "prior_shares",
    "acquired",
    "disposed",
    "post_shares"
  ],
  "leg-edgar-s1-exhibit-sig-audit": [
    "exhibits",
    "officer_sigs",
    "board_sigs",
    "board_total"
  ],
  "leg-eeoc-180-300-charge-clock": [
    "act_date",
    "charge_date",
    "fepa_deferred",
    "rts_date",
    "complaint_date"
  ],
  "leg-emma-15c212-bond-clock": [
    "issuer",
    "cusip",
    "event_type",
    "event_date",
    "filing_date"
  ],
  "leg-epa-cercla-prp-alloc-sum": [
    "site_id",
    "net_cost_cents"
  ],
  "leg-epa-tri-dmr-exceedance": [
    "permit_max",
    "permit_avg",
    "tri_threshold"
  ],
  "leg-epo-annuity-rule51-calc": [
    "filings_csv"
  ],
  "leg-epo-divisional-co-pendency": [
    "parent_filing_date",
    "divisional_date"
  ],
  "leg-erisa-5500-100-audit-gate": [
    "plan_year_end"
  ],
  "leg-fda-21cfr11-audit-trail": [
    "records"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-cbp-180day-protest-clock": [
    "entries",
    "entries_csv"
  ],
  "leg-cbp-ip-recordation-audit": [
    "as_of",
    "records",
    "records_csv"
  ],
  "leg-cbp-isf-10plus2-timeliness": [
    "filings",
    "filings_csv"
  ],
  "leg-cfius-mandatory-screener": [
    "critical_tech",
    "excepted_state",
    "foreign_gov_pct",
    "tid_us"
  ],
  "leg-cost-plus-fee-reconcile": [
    "fee_ceiling_bp",
    "funded_ceiling_cents",
    "vouchers",
    "vouchers_csv"
  ],
  "leg-delaware-228-prompt-notice": [
    "for_shares",
    "nonconsenting",
    "threshold_pct",
    "total_shares"
  ],
  "leg-delaware-franchise-tax-min": [
    "authorized_shares",
    "gross_assets_cents",
    "issued_shares",
    "months"
  ],
  "leg-ecoa-adverse-action-sla": [
    "applications",
    "applications_csv"
  ],
  "leg-edgar-10k-item1a-risk-diff": [
    "current_factors",
    "prior_factors"
  ],
  "leg-edgar-13d-13g-clock-calc": [
    "events",
    "events_csv"
  ],
  "leg-edgar-form4-insider-xml": [
    "acquired",
    "disposed",
    "filing_date",
    "issuer_cik",
    "post_shares",
    "prior_shares",
    "tx_date",
    "tx_type"
  ],
  "leg-edgar-s1-exhibit-sig-audit": [
    "board_sigs",
    "board_total",
    "exhibits",
    "officer_sigs"
  ],
  "leg-eeoc-180-300-charge-clock": [
    "act_date",
    "charge_date",
    "complaint_date",
    "fepa_deferred",
    "rts_date"
  ],
  "leg-emma-15c212-bond-clock": [
    "cusip",
    "event_date",
    "event_type",
    "filing_date",
    "issuer"
  ],
  "leg-epa-cercla-prp-alloc-sum": [
    "net_cost_cents",
    "shipments",
    "shipments_csv",
    "site_id"
  ],
  "leg-epa-tri-dmr-exceedance": [
    "measurements",
    "measurements_csv",
    "permit_avg",
    "permit_max",
    "tri_threshold"
  ],
  "leg-epo-annuity-rule51-calc": [
    "filings",
    "filings_csv"
  ],
  "leg-epo-divisional-co-pendency": [
    "divisional_date",
    "grant_mention_date",
    "parent_filing_date",
    "refusal_deadline"
  ],
  "leg-erisa-5500-100-audit-gate": [
    "counts",
    "counts_csv",
    "plan_year_end"
  ],
  "leg-fda-21cfr11-audit-trail": [
    "records",
    "trail_id"
  ]
}.items()}
CSV_MODES = {
  "leg-cbp-180day-protest-clock": [
    "entries",
    "entries_csv"
  ],
  "leg-cbp-ip-recordation-audit": [
    "records",
    "records_csv"
  ],
  "leg-cbp-isf-10plus2-timeliness": [
    "filings",
    "filings_csv"
  ],
  "leg-cost-plus-fee-reconcile": [
    "vouchers",
    "vouchers_csv"
  ],
  "leg-ecoa-adverse-action-sla": [
    "applications",
    "applications_csv"
  ],
  "leg-edgar-13d-13g-clock-calc": [
    "events",
    "events_csv"
  ],
  "leg-epa-cercla-prp-alloc-sum": [
    "shipments",
    "shipments_csv"
  ],
  "leg-epa-tri-dmr-exceedance": [
    "measurements",
    "measurements_csv"
  ],
  "leg-epo-annuity-rule51-calc": [
    "filings",
    "filings_csv"
  ],
  "leg-erisa-5500-100-audit-gate": [
    "counts",
    "counts_csv"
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
    def fn_render_protest(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        c = d.get("entries_csv")
        if c not in (None, ""):
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("htsus", "liquidation_date"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 2 for r in p):
                return u.inv(tid, "E_CSV")
            rows = [(r[0], r[1]) for r in p]
        else:
            e = d.get("entries")
            if e in (None, ""):
                return u.need(tid, ["entries"])
            if not isinstance(e, list) or not e or len(e) > 50:
                return u.inv(tid, "E_ENTRIES")
            if any(not isinstance(r, dict) for r in e):
                return u.inv(tid, "E_ROW")
            rows = [(r.get("htsus"), r.get("liquidation_date")) for r in e]
        if not rows or len(rows) > 50:
            return u.inv(tid, "E_ENTRIES")
        out = []
        for h, ld in rows:
            if not isinstance(h, str) or len(h) != 10 or not h.isascii() or not all("0" <= x <= "9" for x in h):
                return u.inv(tid, "E_HTSUS")
            if not isinstance(ld, str):
                return u.inv(tid, "E_DATE")
            dt = u.parse_date(ld)
            if dt is None:
                return u.inv(tid, "E_DATE")
            out.append({"htsus": h, "protest_deadline": (dt + datetime.timedelta(days=180)).isoformat()})
        return {"task_id": tid, "status": "valid", "count": len(out), "deadlines": out,
                "earliest_deadline": min(x["protest_deadline"] for x in out)}

    def fn_render_ip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        miss = []
        if d.get("as_of") in (None, ""):
            miss.append("as_of")
        c = d.get("records_csv")
        if c in (None, "") and d.get("records") in (None, ""):
            miss.append("records")
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "E_DATE")
        if c not in (None, ""):
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("kind", "reg_no", "recordation_no", "registered_date", "active"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 5 for r in p):
                return u.inv(tid, "E_CSV")
            items = []
            for r in p:
                b = u.csv_bool(r[4])
                if b is None:
                    return u.inv(tid, "E_BOOL")
                items.append((r[0], r[1], r[2], r[3], b))
        else:
            recs = d.get("records")
            if not isinstance(recs, list) or not recs or len(recs) > 50:
                return u.inv(tid, "E_RECORDS")
            if any(not isinstance(r, dict) for r in recs):
                return u.inv(tid, "E_ROW")
            items = []
            for r in recs:
                b = r.get("active")
                if not isinstance(b, bool):
                    return u.inv(tid, "E_BOOL")
                items.append((r.get("kind"), r.get("reg_no"), r.get("recordation_no"), r.get("registered_date"), b))
        if not items or len(items) > 50:
            return u.inv(tid, "E_RECORDS")
        matched = []
        expiring = []
        expired = []
        for kind, reg, recno, rd, act in items:
            if kind not in ("tm", "copyright"):
                return u.inv(tid, "E_KIND")
            if u.str_id(reg, 80) is None or u.str_id(recno, 80) is None:
                return u.inv(tid, "E_STR")
            if not isinstance(rd, str):
                return u.inv(tid, "E_DATE")
            dt = u.parse_date(rd)
            if dt is None:
                return u.inv(tid, "E_DATE")
            yrs = 10 if kind == "tm" else 20
            try:
                exp = dt.replace(year=dt.year + yrs)
            except ValueError:
                exp = dt.replace(year=dt.year + yrs, day=28)
            if act:
                matched.append(recno)
                days = (exp - as_of).days
                if days < 0:
                    expired.append(recno)
                elif days <= 180:
                    expiring.append(recno)
        matched.sort()
        expiring.sort()
        expired.sort()
        return {"task_id": tid, "status": "valid", "active_matched": len(matched), "matched": matched,
                "expiring": expiring, "expired": expired, "expiring_count": len(expiring)}

    def fn_render_isf(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        c = d.get("filings_csv")
        if c not in (None, ""):
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("isf_ts", "lading_ts", "elements"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 3 for r in p):
                return u.inv(tid, "E_CSV")
            rows = [(r[0], r[1], r[2]) for r in p]
        else:
            f = d.get("filings")
            if f in (None, ""):
                return u.need(tid, ["filings"])
            if not isinstance(f, list) or not f or len(f) > 50:
                return u.inv(tid, "E_FILINGS")
            if any(not isinstance(r, dict) for r in f):
                return u.inv(tid, "E_ROW")
            rows = [(r.get("isf_ts"), r.get("lading_ts"), r.get("elements")) for r in f]
        if not rows or len(rows) > 50:
            return u.inv(tid, "E_FILINGS")
        min_sec = None
        for a, b, el in rows:
            if isinstance(el, str):
                parts = el.split("|")
                if len(parts) != 12 or any(x == "" for x in parts):
                    return u.inv(tid, "E_ELEMENTS")
            elif isinstance(el, list):
                if len(el) != 12 or any(not isinstance(x, str) or x == "" for x in el):
                    return u.inv(tid, "E_ELEMENTS")
            else:
                return u.inv(tid, "E_ELEMENTS")
            for s in (a, b):
                if not isinstance(s, str) or len(s) != 20 or not s.isascii():
                    return u.inv(tid, "E_TS")
                if s[4] != "-" or s[7] != "-" or s[10] != "T" or s[13] != ":" or s[16] != ":" or s[19] != "Z":
                    return u.inv(tid, "E_TS")
            try:
                isf = datetime.datetime.strptime(a, "%Y-%m-%dT%H:%M:%SZ")
                lad = datetime.datetime.strptime(b, "%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                return u.inv(tid, "E_TS")
            delta = lad - isf
            sec = delta.days * 86400 + delta.seconds
            if sec < 86400:
                return u.inv(tid, "E_ISF_LATE")
            if min_sec is None or sec < min_sec:
                min_sec = sec
        return {"task_id": tid, "status": "valid", "filings": len(rows),
                "min_lead_seconds": min_sec, "min_lead_hours": min_sec // 3600}

    def fn_render_cfius(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        req = ("tid_us", "critical_tech", "foreign_gov_pct", "excepted_state")
        miss = [k for k in req if k not in d or d.get(k) in (None, "")]
        if miss:
            return u.need(tid, miss)
        t = d.get("tid_us")
        c = d.get("critical_tech")
        e = d.get("excepted_state")
        if not isinstance(t, bool) or not isinstance(c, bool) or not isinstance(e, bool):
            return u.inv(tid, "E_BOOL")
        pct = u.int_in(d.get("foreign_gov_pct"), 0, 100)
        if pct is None:
            return u.inv(tid, "E_PCT")
        thr = 49 if e else 25
        sub = pct > thr
        return {"task_id": tid, "status": "valid", "threshold_pct": thr,
                "foreign_gov_substantial": sub, "mandatory_filing": t and c and sub, "deadline_days": 30}

    def fn_render_cpff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        miss = []
        for k in ("funded_ceiling_cents", "fee_ceiling_bp"):
            if k not in d or d.get(k) in (None, ""):
                miss.append(k)
        c = d.get("vouchers_csv")
        if c in (None, "") and d.get("vouchers") in (None, ""):
            miss.append("vouchers")
        if miss:
            return u.need(tid, miss)
        cap = 10 ** 15
        ceil = u.int_in(d.get("funded_ceiling_cents"), 0, cap)
        if ceil is None:
            return u.inv(tid, "E_INT")
        bp = u.int_in(d.get("fee_ceiling_bp"), 0, 10000)
        if bp is None:
            return u.inv(tid, "E_INT")
        if c not in (None, ""):
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("voucher_id", "direct_cents", "indirect_cents", "billed_cents"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 4 for r in p):
                return u.inv(tid, "E_CSV")
            items = []
            for r in p:
                vid = u.str_id(r[0], 80)
                dc = u.csv_int(r[1], 0, cap)
                ic = u.csv_int(r[2], 0, cap)
                bc = u.csv_int(r[3], 0, cap)
                if vid is None:
                    return u.inv(tid, "E_ID")
                if dc is None or ic is None or bc is None:
                    return u.inv(tid, "E_INT")
                items.append((vid, dc, ic, bc))
        else:
            v = d.get("vouchers")
            if not isinstance(v, list) or not v or len(v) > 50:
                return u.inv(tid, "E_VOUCHERS")
            if any(not isinstance(r, dict) for r in v):
                return u.inv(tid, "E_ROW")
            items = []
            for r in v:
                vid = u.str_id(r.get("voucher_id"), 80)
                dc = u.int_in(r.get("direct_cents"), 0, cap)
                ic = u.int_in(r.get("indirect_cents"), 0, cap)
                bc = u.int_in(r.get("billed_cents"), 0, cap)
                if vid is None:
                    return u.inv(tid, "E_ID")
                if dc is None or ic is None or bc is None:
                    return u.inv(tid, "E_INT")
                items.append((vid, dc, ic, bc))
        if not items or len(items) > 50:
            return u.inv(tid, "E_VOUCHERS")
        ta = tb = tf = 0
        for vid, dc, ic, bc in items:
            base = dc + ic
            fee = u.div_he(base * bp, 10000)
            allowed = base + fee
            tb += bc
            if bc != allowed or tb > ceil:
                return u.inv(tid, "E_RECONCILE")
            ta += allowed
            tf += fee
        return {"task_id": tid, "status": "valid", "voucher_count": len(items),
                "total_allowed_cents": ta, "total_billed_cents": tb,
                "total_fee_cents": tf, "remaining_ceiling_cents": ceil - tb}

    RENDER_FNS = {
        "leg-cbp-180day-protest-clock": fn_render_protest,
        "leg-cbp-ip-recordation-audit": fn_render_ip,
        "leg-cbp-isf-10plus2-timeliness": fn_render_isf,
        "leg-cfius-mandatory-screener": fn_render_cfius,
        "leg-cost-plus-fee-reconcile": fn_render_cpff,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_dgcl228(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("for_shares", "total_shares", "threshold_pct", "nonconsenting")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        f = u.int_in(d.get("for_shares"), 0, 10**12)
        t = u.int_in(d.get("total_shares"), 1, 10**12)
        th = u.int_in(d.get("threshold_pct"), 1, 100)
        nc = d.get("nonconsenting")
        if f is None or t is None or th is None or not isinstance(nc, list):
            return u.inv(tid, "bad_field")
        names = []
        for x in nc:
            s = u.str_id(x, 80)
            if s is None:
                return u.inv(tid, "bad_nonconsenting")
            names.append(s)
        if f > t:
            return u.inv(tid, "for_gt_total")
        if f * 100 <= t * th:
            return u.inv(tid, "threshold_not_met")
        roster = sorted(set(names))
        return {"task_id": tid, "status": "valid", "threshold_met": True,
                "for_pct_he": u.div_he(f * 100, t), "notice_count": len(roster), "roster": roster}

    def fn_render_de_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("authorized_shares", "issued_shares", "gross_assets_cents", "months")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        a = u.int_in(d.get("authorized_shares"), 1, 10**12)
        i = u.int_in(d.get("issued_shares"), 1, 10**12)
        g = u.int_in(d.get("gross_assets_cents"), 0, 10**15)
        m = u.int_in(d.get("months"), 1, 12)
        if a is None or i is None or g is None or m is None:
            return u.inv(tid, "bad_field")
        if i > a:
            return u.inv(tid, "issued_gt_authorized")
        if a <= 5000:
            at = 17500
        elif a <= 10000:
            at = 25000
        else:
            at = 25000 + ((a - 10000 + 9999) // 10000) * 8500
        if at > 20000000:
            at = 20000000
        par = u.div_he(g, i)
        cap = par * a
        units = (cap + 99999999) // 100000000
        pt = units * 40000
        if pt < 40000:
            pt = 40000
        if pt > 20000000:
            pt = 20000000
        at1 = u.div_he(at * m, 12)
        pt1 = u.div_he(pt * m, 12)
        return {"task_id": tid, "status": "valid", "authorized_method_cents": at1,
                "assumed_par_method_cents": pt1, "tax_cents": min(at1, pt1)}

    def fn_render_ecoa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("applications") is None and d.get("applications_csv") is None:
            return u.need(tid, ["applications"])
        hdr = ("app_id", "completed", "noticed", "reason_count", "ecoa_legend")
        recs = []
        if d.get("applications_csv") is not None:
            raw = d.get("applications_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_row")
                aid = u.str_id(row[0], 80)
                comp = u.parse_date(row[1])
                notd = u.parse_date(row[2])
                rc = u.csv_int(row[3], 1, 4)
                leg = u.csv_bool(row[4])
                if aid is None or comp is None or notd is None or rc is None or leg is None:
                    return u.inv(tid, "bad_field")
                recs.append((aid, comp, notd, rc, leg))
        else:
            arr = d.get("applications")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_field")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                aid = u.str_id(it.get("app_id"), 80)
                comp = u.parse_date(it.get("completed"))
                notd = u.parse_date(it.get("noticed"))
                rc = u.int_in(it.get("reason_count"), 1, 4)
                leg = it.get("ecoa_legend")
                if not isinstance(leg, bool):
                    return u.inv(tid, "bad_field")
                if aid is None or comp is None or notd is None or rc is None:
                    return u.inv(tid, "bad_field")
                recs.append((aid, comp, notd, rc, leg))
        ids = [r[0] for r in recs]
        if len(set(ids)) != len(ids):
            return u.inv(tid, "duplicate_id")
        maxd = 0
        aids = []
        drafts = []
        for aid, comp, notd, rc, leg in recs:
            dd = (notd - comp).days
            if dd < 0 or dd > 30:
                return u.inv(tid, "sla_violation")
            if not leg:
                return u.inv(tid, "missing_ecoa")
            maxd = max(maxd, dd)
            aids.append(aid)
            drafts.append(f"{aid}: {dd}d, {rc} reasons, ECOA ok")
        aids.sort()
        return {"task_id": tid, "status": "valid", "count": len(recs), "max_days": maxd,
                "app_ids": aids, "drafts": drafts}

    def fn_render_risk_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("prior_factors", "current_factors") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        def clean(v):
            if not isinstance(v, dict):
                return None
            out = {}
            for k, val in v.items():
                ks = u.str_id(k, 80)
                vs = u.str_id(val, 300)
                if ks is None or vs is None or not ks.strip() or not vs.strip():
                    return None
                out[ks] = " ".join(vs.split())
            return out
        p = clean(d.get("prior_factors"))
        c = clean(d.get("current_factors"))
        if p is None or c is None:
            return u.inv(tid, "bad_factors")
        added = sorted(set(c) - set(p))
        removed = sorted(set(p) - set(c))
        edited = sorted(h for h in (set(p) & set(c)) if p[h] != c[h])
        return {"task_id": tid, "status": "valid", "added": added, "removed": removed, "edited": edited}

    def fn_render_13d(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("events") is None and d.get("events_csv") is None:
            return u.need(tid, ["events"])
        hdr = ("event_id", "event_date", "prev_bp", "new_bp")
        recs = []
        if d.get("events_csv") is not None:
            raw = d.get("events_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                eid = u.str_id(row[0], 80)
                ed = u.parse_date(row[1])
                pb = u.csv_int(row[2], 0, 10000)
                nb = u.csv_int(row[3], 0, 10000)
                if eid is None or ed is None or pb is None or nb is None:
                    return u.inv(tid, "bad_field")
                recs.append((eid, ed, pb, nb))
        else:
            arr = d.get("events")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_field")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                eid = u.str_id(it.get("event_id"), 80)
                ed = u.parse_date(it.get("event_date"))
                pb = u.int_in(it.get("prev_bp"), 0, 10000)
                nb = u.int_in(it.get("new_bp"), 0, 10000)
                if eid is None or ed is None or pb is None or nb is None:
                    return u.inv(tid, "bad_field")
                recs.append((eid, ed, pb, nb))
        ids = [r[0] for r in recs]
        if len(set(ids)) != len(ids):
            return u.inv(tid, "duplicate_id")
        def biz_after(start, n):
            import datetime as dt
            hol = set()
            for y in (start.year - 1, start.year, start.year + 1, start.year + 2):
                def obs(mo, dy):
                    x = dt.date(y, mo, dy)
                    if x.weekday() == 5:
                        return x - dt.timedelta(days=1)
                    if x.weekday() == 6:
                        return x + dt.timedelta(days=1)
                    return x
                hol.add(obs(1, 1)); hol.add(obs(6, 19)); hol.add(obs(7, 4))
                hol.add(obs(11, 11)); hol.add(obs(12, 25))
                j = dt.date(y, 1, 1); hol.add(j + dt.timedelta(days=(7 - j.weekday()) % 7 + 14))
                f = dt.date(y, 2, 1); hol.add(f + dt.timedelta(days=(7 - f.weekday()) % 7 + 14))
                m = dt.date(y, 5, 31); hol.add(m - dt.timedelta(days=m.weekday() % 7))
                s = dt.date(y, 9, 1); hol.add(s + dt.timedelta(days=(7 - s.weekday()) % 7))
                o = dt.date(y, 10, 1); hol.add(o + dt.timedelta(days=(7 - o.weekday()) % 7 + 7))
                nv = dt.date(y, 11, 1); hol.add(nv + dt.timedelta(days=(3 - nv.weekday()) % 7 + 21))
            cur = start
            k = 0
            while k < n:
                cur += dt.timedelta(days=1)
                if cur.weekday() < 5 and cur not in hol:
                    k += 1
            return cur
        cross = 0
        amend = 0
        deadlines = []
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//block//EN"]
        for eid, ed, pb, nb in recs:
            if pb <= 500 and nb > 500:
                cross += 1
            if nb - pb >= 200:
                amend += 1
            dl = biz_after(ed, 5)
            deadlines.append(dl.isoformat())
            lines.append("BEGIN:VEVENT")
            lines.append("UID:" + eid + "@sec.example")
            lines.append("DTSTART;VALUE=DATE:" + dl.strftime("%Y%m%d"))
            lines.append("SUMMARY:Schedule 13D/13G due")
            lines.append("END:VEVENT")
        lines.append("END:VCALENDAR")
        return {"task_id": tid, "status": "valid", "count": len(recs), "crossing_count": cross,
                "amendment_count": amend, "deadlines": sorted(deadlines), "ics": "\n".join(lines)}

    RENDER_FNS = {
        "leg-delaware-228-prompt-notice": fn_render_dgcl228,
        "leg-delaware-franchise-tax-min": fn_render_de_tax,
        "leg-ecoa-adverse-action-sla": fn_render_ecoa,
        "leg-edgar-10k-item1a-risk-diff": fn_render_risk_diff,
        "leg-edgar-13d-13g-clock-calc": fn_render_13d,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_form4(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("issuer_cik", "tx_type", "tx_date", "filing_date", "prior_shares", "acquired", "disposed", "post_shares")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        raw = d.get("issuer_cik")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_issuer_cik")
        cik = u.str_id(raw)
        if cik is None or cik == "":
            return u.inv(tid, "bad_issuer_cik")
        tx = d.get("tx_type")
        if not isinstance(tx, str) or tx not in ("nonDerivative", "derivative"):
            return u.inv(tid, "bad_tx_type")
        td = u.parse_date(d.get("tx_date"))
        fd = u.parse_date(d.get("filing_date"))
        if td is None or fd is None:
            return u.inv(tid, "bad_date")
        if fd < td:
            return u.inv(tid, "filing_before_tx")
        prior = u.int_in(d.get("prior_shares"), 0, 10 ** 12)
        acq = u.int_in(d.get("acquired"), 0, 10 ** 12)
        disp = u.int_in(d.get("disposed"), 0, 10 ** 12)
        post = u.int_in(d.get("post_shares"), 0, 10 ** 12)
        if prior is None or acq is None or disp is None or post is None:
            return u.inv(tid, "bad_share_int")
        if prior + acq - disp != post:
            return u.inv(tid, "share_math_mismatch")
        dl = td
        n = 0
        while n < 2:
            dl = dl + datetime.timedelta(days=1)
            if dl.weekday() < 5:
                n += 1
        return {"task_id": tid, "status": "valid", "issuer_cik": cik, "tx_type": tx, "post_shares": post, "deadline": dl.isoformat(), "sla_met": fd <= dl}

    def fn_render_s1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("exhibits", "officer_sigs", "board_sigs", "board_total")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ex = d.get("exhibits")
        if not isinstance(ex, list):
            return u.inv(tid, "bad_exhibits")
        clean = []
        for it in ex:
            if not isinstance(it, str):
                return u.inv(tid, "bad_exhibit_id")
            s = u.str_id(it)
            if s is None or s == "":
                return u.inv(tid, "bad_exhibit_id")
            clean.append(s)
        if len(set(clean)) != len(clean):
            return u.inv(tid, "exhibit_duplicate")
        for r in ("3.1", "5.1", "23.1"):
            if r not in clean:
                return u.inv(tid, "exhibit_missing")
        o = u.int_in(d.get("officer_sigs"), 0, 1000)
        b = u.int_in(d.get("board_sigs"), 0, 1000)
        t = u.int_in(d.get("board_total"), 1, 1000)
        if o is None or b is None or t is None:
            return u.inv(tid, "bad_signature_int")
        if b > t:
            return u.inv(tid, "board_sigs_exceed_total")
        if o < 1:
            return u.inv(tid, "officer_sig_missing")
        if b * 2 <= t:
            return u.inv(tid, "board_not_majority")
        return {"task_id": tid, "status": "valid", "exhibits": sorted(clean), "required_ok": True, "officers_ok": True, "board_majority": True}

    def fn_render_eeoc(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("act_date", "charge_date", "fepa_deferred", "rts_date", "complaint_date")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        a = u.parse_date(d.get("act_date"))
        c = u.parse_date(d.get("charge_date"))
        r = u.parse_date(d.get("rts_date"))
        p = u.parse_date(d.get("complaint_date"))
        if a is None or c is None or r is None or p is None:
            return u.inv(tid, "bad_date")
        flag = d.get("fepa_deferred")
        if not isinstance(flag, bool):
            return u.inv(tid, "bad_fepa_flag")
        if c < a:
            return u.inv(tid, "charge_before_act")
        if r < c:
            return u.inv(tid, "rts_before_charge")
        if p < r:
            return u.inv(tid, "complaint_before_rts")
        win = 300 if flag else 180
        days = (c - a).days
        rdl = r + datetime.timedelta(days=90)
        return {"task_id": tid, "status": "valid", "window_days": win, "charge_days": days, "charge_timely": days <= win, "rts_deadline": rdl.isoformat(), "complaint_timely": p <= rdl}

    def fn_render_emma(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("issuer", "cusip", "event_type", "event_date", "filing_date")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ir = d.get("issuer")
        cr = d.get("cusip")
        if not isinstance(ir, str) or not isinstance(cr, str):
            return u.inv(tid, "bad_id")
        issuer = u.str_id(ir)
        cusip = u.str_id(cr)
        if issuer is None or issuer == "" or cusip is None or cusip == "":
            return u.inv(tid, "bad_id")
        et = d.get("event_type")
        if not isinstance(et, str) or et not in ("rating_change", "default", "defeasance"):
            return u.inv(tid, "unlisted_event")
        ed = u.parse_date(d.get("event_date"))
        fd = u.parse_date(d.get("filing_date"))
        if ed is None or fd is None:
            return u.inv(tid, "bad_date")
        if fd < ed:
            return u.inv(tid, "filing_before_event")
        dl = ed
        n = 0
        while n < 10:
            dl = dl + datetime.timedelta(days=1)
            if dl.weekday() < 5:
                n += 1
        ics = "BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nSUMMARY:EMMA 15c2-12 " + et + " " + cusip + "\nDTSTART;VALUE=DATE:" + dl.strftime("%Y%m%d") + "\nEND:VEVENT\nEND:VCALENDAR"
        return {"task_id": tid, "status": "valid", "issuer": issuer, "cusip": cusip, "event_type": et, "deadline": dl.isoformat(), "timely": fd <= dl, "ics": ics}

    def fn_render_cercla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site_id", "net_cost_cents")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sr = d.get("site_id")
        if not isinstance(sr, str):
            return u.inv(tid, "bad_site_id")
        site = u.str_id(sr)
        if site is None or site == "":
            return u.inv(tid, "bad_site_id")
        cost = u.int_in(d.get("net_cost_cents"), 0, 10 ** 15)
        if cost is None:
            return u.inv(tid, "bad_cost")
        hj = "shipments" in d and d.get("shipments") is not None
        hc = "shipments_csv" in d and d.get("shipments_csv") is not None
        if not hj and not hc:
            return u.need(tid, ["shipments"])
        if hj and hc:
            return u.inv(tid, "ambiguous_shipments")
        vols = {}
        if hc:
            raw = d.get("shipments_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("prp", "volume_units"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_row")
                pr = row[0]
                if not isinstance(pr, str):
                    return u.inv(tid, "bad_prp")
                prp = u.str_id(pr)
                if prp is None or prp == "":
                    return u.inv(tid, "bad_prp")
                vol = u.csv_int(row[1], 1, 10 ** 12)
                if vol is None:
                    return u.inv(tid, "bad_volume")
                vols[prp] = vols.get(prp, 0) + vol
        else:
            arr = d.get("shipments")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_shipments")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                pr = it.get("prp")
                if not isinstance(pr, str):
                    return u.inv(tid, "bad_prp")
                prp = u.str_id(pr)
                if prp is None or prp == "":
                    return u.inv(tid, "bad_prp")
                vol = u.int_in(it.get("volume_units"), 1, 10 ** 12)
                if vol is None:
                    return u.inv(tid, "bad_volume")
                vols[prp] = vols.get(prp, 0) + vol
        if len(vols) == 0:
            return u.inv(tid, "no_shipments")
        tv = sum(vols.values())
        if tv <= 0:
            return u.inv(tid, "zero_volume")
        keys = sorted(vols.keys())
        bq = {}
        brm = {}
        bsum = 0
        for k in keys:
            num = vols[k] * 10000
            bq[k] = num // tv
            brm[k] = num % tv
            bsum += bq[k]
        left = 10000 - bsum
        order = sorted(keys, key=lambda k: (-brm[k], k))
        for i in range(left):
            k = order[i % len(order)]
            bq[k] += 1
        cq = {}
        crm = {}
        csum = 0
        for k in keys:
            num = cost * vols[k]
            cq[k] = num // tv
            crm[k] = num % tv
            csum += cq[k]
        cleft = cost - csum
        corder = sorted(keys, key=lambda k: (-crm[k], k))
        for i in range(cleft):
            k = corder[i % len(corder)]
            cq[k] += 1
        alloc = []
        btot = 0
        ctot = 0
        for k in keys:
            alloc.append({"prp": k, "volume_units": vols[k], "pct_bp": bq[k], "allocated_cents": cq[k]})
            btot += bq[k]
            ctot += cq[k]
        return {"task_id": tid, "status": "valid", "site_id": site, "total_volume": tv, "net_cost_cents": cost, "pct_sum_bp": btot, "alloc_sum_cents": ctot, "allocations": alloc}

    RENDER_FNS = {
        "leg-edgar-form4-insider-xml": fn_render_form4,
        "leg-edgar-s1-exhibit-sig-audit": fn_render_s1,
        "leg-eeoc-180-300-charge-clock": fn_render_eeoc,
        "leg-emma-15c212-bond-clock": fn_render_emma,
        "leg-epa-cercla-prp-alloc-sum": fn_render_cercla,
    }
    return RENDER_FNS


def _init_b3():
    def render_epa(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            miss = []
            for k in ("permit_max", "permit_avg", "tri_threshold"):
                if k not in d or d.get(k) is None:
                    miss.append(k)
            has_csv = "measurements_csv" in d and d.get("measurements_csv") is not None
            has_json = "measurements" in d and d.get("measurements") is not None
            if not has_csv and not has_json:
                miss.append("measurements_csv")
            if miss:
                return u.need(tid, sorted(miss))
            pmax = u.int_in(d.get("permit_max"), 1, 1000000000)
            pavg = u.int_in(d.get("permit_avg"), 0, 1000000000)
            tri = u.int_in(d.get("tri_threshold"), 0, 1000000000)
            if pmax is None or pavg is None or tri is None:
                return u.inv(tid, "bad_request")
            vals = []
            if has_csv:
                raw = d.get("measurements_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_request")
                rows = u.parse_csv(raw, ("value",), max_rows=50)
                if rows is None or len(rows) < 1:
                    return u.inv(tid, "bad_request")
                for row in rows:
                    if not isinstance(row, (list, tuple)) or len(row) != 1:
                        return u.inv(tid, "bad_request")
                    v = u.csv_int(row[0], 0, 1000000000)
                    if v is None:
                        return u.inv(tid, "bad_request")
                    vals.append(v)
            else:
                arr = d.get("measurements")
                if not isinstance(arr, (list, tuple)) or len(arr) < 1 or len(arr) > 50:
                    return u.inv(tid, "bad_request")
                for x in arr:
                    v = u.int_in(x, 0, 1000000000)
                    if v is None:
                        return u.inv(tid, "bad_request")
                    vals.append(v)
            ex = sum(1 for v in vals if v > pmax)
            avg = u.div_he(sum(vals), len(vals))
            return {"task_id": tid, "status": "valid", "exceed_count": ex, "avg": avg, "avg_exceed": avg > pavg, "tri_trigger": any(v > tri for v in vals)}
        except Exception:
            return u.inv(tid, "bad_request")

    def render_epo_annuity(tid, d, u):
        try:
            import calendar
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            has_csv = "filings_csv" in d and d.get("filings_csv") is not None
            has_json = "filings" in d and d.get("filings") is not None
            if not has_csv and not has_json:
                return u.need(tid, ["filings_csv"])
            dates = []
            if has_csv:
                raw = d.get("filings_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_request")
                rows = u.parse_csv(raw, ("filing_date",), max_rows=50)
                if rows is None or len(rows) < 1:
                    return u.inv(tid, "bad_request")
                for row in rows:
                    if not isinstance(row, (list, tuple)) or len(row) != 1:
                        return u.inv(tid, "bad_request")
                    dt = u.parse_date(row[0])
                    if dt is None:
                        return u.inv(tid, "bad_request")
                    dates.append(dt)
            else:
                arr = d.get("filings")
                if not isinstance(arr, (list, tuple)) or len(arr) < 1 or len(arr) > 50:
                    return u.inv(tid, "bad_request")
                for x in arr:
                    dt = u.parse_date(x)
                    if dt is None:
                        return u.inv(tid, "bad_request")
                    dates.append(dt)
            due = []
            grace = []
            for dt in dates:
                for n in range(3, 21):
                    y = dt.year + n - 1
                    m = dt.month
                    due.append(y * 10000 + m * 100 + calendar.monthrange(y, m)[1])
                    t = m + 6
                    gy = y + (t - 1) // 12
                    gm = (t - 1) % 12 + 1
                    grace.append(gy * 10000 + gm * 100 + calendar.monthrange(gy, gm)[1])
            return {"task_id": tid, "status": "valid", "due_dates": due, "grace_dates": grace}
        except Exception:
            return u.inv(tid, "bad_request")

    def render_epo_divisional(tid, d, u):
        try:
            import datetime
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            miss = []
            for k in ("parent_filing_date", "divisional_date"):
                if k not in d or d.get(k) is None:
                    miss.append(k)
            if miss:
                return u.need(tid, sorted(miss))
            p = u.parse_date(d.get("parent_filing_date"))
            div = u.parse_date(d.get("divisional_date"))
            if p is None or div is None:
                return u.inv(tid, "bad_request")
            grant = None
            if "grant_mention_date" in d and d.get("grant_mention_date") is not None:
                grant = u.parse_date(d.get("grant_mention_date"))
                if grant is None:
                    return u.inv(tid, "bad_request")
            ref = None
            if "refusal_deadline" in d and d.get("refusal_deadline") is not None:
                ref = u.parse_date(d.get("refusal_deadline"))
                if ref is None:
                    return u.inv(tid, "bad_request")
            pending = div >= p
            if grant is not None and div >= grant:
                pending = False
            if ref is not None and div > ref:
                pending = False
            try:
                two = datetime.date(p.year + 2, p.month, p.day)
            except ValueError:
                two = datetime.date(p.year + 2, p.month, 28)
            surcharge = div > two
            return {"task_id": tid, "status": "valid", "pending": pending, "surcharge": surcharge}
        except Exception:
            return u.inv(tid, "bad_request")

    def render_erisa(tid, d, u):
        try:
            import calendar
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            miss = []
            if "plan_year_end" not in d or d.get("plan_year_end") is None:
                miss.append("plan_year_end")
            has_csv = "counts_csv" in d and d.get("counts_csv") is not None
            has_json = "counts" in d and d.get("counts") is not None
            if not has_csv and not has_json:
                miss.append("counts_csv")
            if miss:
                return u.need(tid, sorted(miss))
            pye = u.parse_date(d.get("plan_year_end"))
            if pye is None:
                return u.inv(tid, "bad_request")
            cur = prior = None
            if has_csv:
                raw = d.get("counts_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_request")
                rows = u.parse_csv(raw, ("current_count", "prior_count"), max_rows=50)
                if rows is None or len(rows) != 1:
                    return u.inv(tid, "bad_request")
                row = rows[0]
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_request")
                cur = u.csv_int(row[0], 0, 1000000)
                prior = u.csv_int(row[1], 0, 1000000)
            else:
                arr = d.get("counts")
                if not isinstance(arr, (list, tuple)) or len(arr) != 2:
                    return u.inv(tid, "bad_request")
                cur = u.int_in(arr[0], 0, 1000000)
                prior = u.int_in(arr[1], 0, 1000000)
            if cur is None or prior is None:
                return u.inv(tid, "bad_request")
            transition = cur >= 80 and cur <= 120 and prior < 100
            audit = cur >= 100 and not transition
            total = pye.year * 12 + (pye.month - 1)
            dy = (total + 7) // 12
            dm = (total + 7) % 12 + 1
            due = dy * 10000 + dm * 100 + calendar.monthrange(dy, dm)[1]
            edy = (total + 10) // 12
            edm = (total + 10) % 12 + 1
            ext = edy * 10000 + edm * 100 + 15
            return {"task_id": tid, "status": "valid", "audit_required": audit, "transition": transition, "due": due, "extended_due": ext}
        except Exception:
            return u.inv(tid, "bad_request")

    def render_fda(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            if "records" not in d or d.get("records") is None:
                return u.need(tid, ["records"])
            recs = d.get("records")
            if not isinstance(recs, (list, tuple)):
                return u.inv(tid, "bad_request")
            utc_ok = True
            monotonic = True
            unique = True
            sig_ok = True
            reauth_ok = True
            unlogged = 0
            seen = set()
            prev_ts = None
            for rec in recs:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_request")
                for k in ("ts", "user", "signer", "meaning", "reauth", "logged"):
                    if k not in rec:
                        return u.inv(tid, "bad_request")
                ts = rec.get("ts")
                if not isinstance(ts, str) or len(ts) != 20:
                    return u.inv(tid, "bad_request")
                if ts[4] != "-" or ts[7] != "-" or ts[10] != "T" or ts[13] != ":" or ts[16] != ":" or ts[19] != "Z":
                    return u.inv(tid, "bad_request")
                if u.parse_date(ts[:10]) is None:
                    return u.inv(tid, "bad_request")
                hh = ts[11:13]
                mm = ts[14:16]
                ss = ts[17:19]
                if not (hh.isdigit() and mm.isdigit() and ss.isdigit()):
                    return u.inv(tid, "bad_request")
                if int(hh) > 23 or int(mm) > 59 or int(ss) > 59:
                    return u.inv(tid, "bad_request")
                if prev_ts is not None and ts < prev_ts:
                    monotonic = False
                prev_ts = ts
                user = u.str_id(rec.get("user"), cap=80)
                if user is None:
                    return u.inv(tid, "bad_request")
                if user in seen:
                    unique = False
                seen.add(user)
                signer = u.str_id(rec.get("signer"), cap=80)
                meaning = u.str_id(rec.get("meaning"), cap=80)
                reauth = u.str_id(rec.get("reauth"), cap=80)
                if signer is None or meaning is None:
                    sig_ok = False
                if reauth is None:
                    reauth_ok = False
                logged = rec.get("logged")
                if not isinstance(logged, bool):
                    return u.inv(tid, "bad_request")
                if not logged:
                    unlogged += 1
            part11 = utc_ok and monotonic and unique and sig_ok and reauth_ok and unlogged == 0
            return {"task_id": tid, "status": "valid", "records": len(recs), "utc_ok": utc_ok, "monotonic": monotonic, "unique_users": unique, "sig_ok": sig_ok, "reauth_ok": reauth_ok, "unlogged": unlogged, "part11_ok": part11}
        except Exception:
            return u.inv(tid, "bad_request")

    RENDER_FNS = {
        "leg-epa-tri-dmr-exceedance": render_epa,
        "leg-epo-annuity-rule51-calc": render_epo_annuity,
        "leg-epo-divisional-co-pendency": render_epo_divisional,
        "leg-erisa-5500-100-audit-gate": render_erisa,
        "leg-fda-21cfr11-audit-trail": render_fda,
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
