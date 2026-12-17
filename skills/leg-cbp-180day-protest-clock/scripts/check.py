#!/usr/bin/env python3
"""Clean-room independent verifier for leg-cbp-180day-protest-clock."""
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
    def fn_check_protest(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        c = d.get("entries_csv")
        if c is not None and c != "":
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("htsus", "liquidation_date"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 2 for r in p):
                return u.inv(tid, "E_CSV")
            data = [[r[0], r[1]] for r in p]
        else:
            e = d.get("entries")
            if e is None or e == "":
                return u.need(tid, ["entries"])
            if not isinstance(e, list) or len(e) == 0 or len(e) > 50:
                return u.inv(tid, "E_ENTRIES")
            if any(not isinstance(r, dict) for r in e):
                return u.inv(tid, "E_ROW")
            data = [[r.get("htsus"), r.get("liquidation_date")] for r in e]
        if len(data) == 0 or len(data) > 50:
            return u.inv(tid, "E_ENTRIES")
        res = []
        for hh, dd in data:
            if not isinstance(hh, str) or len(hh) != 10 or not hh.isascii() or any(x < "0" or x > "9" for x in hh):
                return u.inv(tid, "E_HTSUS")
            if not isinstance(dd, str):
                return u.inv(tid, "E_DATE")
            dt = u.parse_date(dd)
            if dt is None:
                return u.inv(tid, "E_DATE")
            res.append({"htsus": hh, "protest_deadline": (dt + datetime.timedelta(days=180)).isoformat()})
        return {"task_id": tid, "status": "valid", "count": len(res), "deadlines": res,
                "earliest_deadline": min(x["protest_deadline"] for x in res)}

    def fn_check_ip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        miss = []
        if d.get("as_of") is None or d.get("as_of") == "":
            miss.append("as_of")
        c = d.get("records_csv")
        if (c is None or c == "") and (d.get("records") is None or d.get("records") == ""):
            miss.append("records")
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "E_DATE")
        if c is not None and c != "":
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("kind", "reg_no", "recordation_no", "registered_date", "active"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 5 for r in p):
                return u.inv(tid, "E_CSV")
            rows = []
            for r in p:
                b = u.csv_bool(r[4])
                if b is None:
                    return u.inv(tid, "E_BOOL")
                rows.append([r[0], r[1], r[2], r[3], b])
        else:
            recs = d.get("records")
            if not isinstance(recs, list) or len(recs) == 0 or len(recs) > 50:
                return u.inv(tid, "E_RECORDS")
            if any(not isinstance(r, dict) for r in recs):
                return u.inv(tid, "E_ROW")
            rows = []
            for r in recs:
                b = r.get("active")
                if not isinstance(b, bool):
                    return u.inv(tid, "E_BOOL")
                rows.append([r.get("kind"), r.get("reg_no"), r.get("recordation_no"), r.get("registered_date"), b])
        if len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "E_RECORDS")
        matched = []
        expiring = []
        expired = []
        for k, rg, rn, rd, b in rows:
            if k not in ("tm", "copyright"):
                return u.inv(tid, "E_KIND")
            if u.str_id(rg, 80) is None or u.str_id(rn, 80) is None:
                return u.inv(tid, "E_STR")
            if not isinstance(rd, str):
                return u.inv(tid, "E_DATE")
            dt = u.parse_date(rd)
            if dt is None:
                return u.inv(tid, "E_DATE")
            yrs = 10 if k == "tm" else 20
            try:
                exp = dt.replace(year=dt.year + yrs)
            except ValueError:
                exp = dt.replace(year=dt.year + yrs, day=28)
            if b:
                matched.append(rn)
                ds = (exp - as_of).days
                if ds < 0:
                    expired.append(rn)
                elif ds <= 180:
                    expiring.append(rn)
        matched.sort()
        expiring.sort()
        expired.sort()
        return {"task_id": tid, "status": "valid", "active_matched": len(matched), "matched": matched,
                "expiring": expiring, "expired": expired, "expiring_count": len(expiring)}

    def fn_check_isf(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        c = d.get("filings_csv")
        if c is not None and c != "":
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("isf_ts", "lading_ts", "elements"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 3 for r in p):
                return u.inv(tid, "E_CSV")
            data = [[r[0], r[1], r[2]] for r in p]
        else:
            f = d.get("filings")
            if f is None or f == "":
                return u.need(tid, ["filings"])
            if not isinstance(f, list) or len(f) == 0 or len(f) > 50:
                return u.inv(tid, "E_FILINGS")
            if any(not isinstance(r, dict) for r in f):
                return u.inv(tid, "E_ROW")
            data = [[r.get("isf_ts"), r.get("lading_ts"), r.get("elements")] for r in f]
        if len(data) == 0 or len(data) > 50:
            return u.inv(tid, "E_FILINGS")
        min_sec = None
        for a, b, el in data:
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
        return {"task_id": tid, "status": "valid", "filings": len(data),
                "min_lead_seconds": min_sec, "min_lead_hours": min_sec // 3600}

    def fn_check_cfius(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        req = ("tid_us", "critical_tech", "foreign_gov_pct", "excepted_state")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None or d.get(k) == "":
                miss.append(k)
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

    def fn_check_cpff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_PAYLOAD")
        miss = []
        for k in ("funded_ceiling_cents", "fee_ceiling_bp"):
            if d.get(k) is None or d.get(k) == "":
                miss.append(k)
        c = d.get("vouchers_csv")
        if (c is None or c == "") and (d.get("vouchers") is None or d.get("vouchers") == ""):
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
        if c is not None and c != "":
            if not isinstance(c, str):
                return u.inv(tid, "E_CSV")
            p = u.parse_csv(c, ("voucher_id", "direct_cents", "indirect_cents", "billed_cents"), 50)
            if p is None:
                return u.inv(tid, "E_CSV")
            if not isinstance(p, list) or any(not isinstance(r, (list, tuple)) or len(r) != 4 for r in p):
                return u.inv(tid, "E_CSV")
            rows = []
            for r in p:
                vid = u.str_id(r[0], 80)
                dc = u.csv_int(r[1], 0, cap)
                ic = u.csv_int(r[2], 0, cap)
                bc = u.csv_int(r[3], 0, cap)
                if vid is None:
                    return u.inv(tid, "E_ID")
                if dc is None or ic is None or bc is None:
                    return u.inv(tid, "E_INT")
                rows.append([vid, dc, ic, bc])
        else:
            v = d.get("vouchers")
            if not isinstance(v, list) or len(v) == 0 or len(v) > 50:
                return u.inv(tid, "E_VOUCHERS")
            if any(not isinstance(r, dict) for r in v):
                return u.inv(tid, "E_ROW")
            rows = []
            for r in v:
                vid = u.str_id(r.get("voucher_id"), 80)
                dc = u.int_in(r.get("direct_cents"), 0, cap)
                ic = u.int_in(r.get("indirect_cents"), 0, cap)
                bc = u.int_in(r.get("billed_cents"), 0, cap)
                if vid is None:
                    return u.inv(tid, "E_ID")
                if dc is None or ic is None or bc is None:
                    return u.inv(tid, "E_INT")
                rows.append([vid, dc, ic, bc])
        if len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "E_VOUCHERS")
        ta = tb = tf = 0
        for vid, dc, ic, bc in rows:
            base = dc + ic
            fee = u.div_he(base * bp, 10000)
            allowed = base + fee
            tb += bc
            if bc != allowed or tb > ceil:
                return u.inv(tid, "E_RECONCILE")
            ta += allowed
            tf += fee
        return {"task_id": tid, "status": "valid", "voucher_count": len(rows),
                "total_allowed_cents": ta, "total_billed_cents": tb,
                "total_fee_cents": tf, "remaining_ceiling_cents": ceil - tb}

    CHECK_FNS = {
        "leg-cbp-180day-protest-clock": fn_check_protest,
        "leg-cbp-ip-recordation-audit": fn_check_ip,
        "leg-cbp-isf-10plus2-timeliness": fn_check_isf,
        "leg-cfius-mandatory-screener": fn_check_cfius,
        "leg-cost-plus-fee-reconcile": fn_check_cpff,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_dgcl228(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("for_shares", "total_shares", "threshold_pct", "nonconsenting"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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

    def fn_check_de_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("authorized_shares", "issued_shares", "gross_assets_cents", "months"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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

    def fn_check_ecoa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        csv_blob = d.get("applications_csv")
        json_list = d.get("applications")
        if json_list is None and csv_blob is None:
            return u.need(tid, ["applications"])
        columns = ("app_id", "completed", "noticed", "reason_count", "ecoa_legend")
        parsed_apps = []
        if csv_blob is not None:
            if not isinstance(csv_blob, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(csv_blob, columns, max_rows=50)
            if not isinstance(table, list):
                return u.inv(tid, "bad_csv")
            for cells in table:
                if not isinstance(cells, (list, tuple)) or len(cells) != 5:
                    return u.inv(tid, "bad_row")
                app_id = u.str_id(cells[0], 80)
                dt_comp = u.parse_date(cells[1])
                dt_not = u.parse_date(cells[2])
                reasons = u.csv_int(cells[3], 1, 4)
                has_legend = u.csv_bool(cells[4])
                if None in (app_id, dt_comp, dt_not, reasons, has_legend):
                    return u.inv(tid, "bad_field")
                parsed_apps.append((app_id, dt_comp, dt_not, reasons, has_legend))
        else:
            if not isinstance(json_list, list):
                return u.inv(tid, "bad_field")
            for item in json_list:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                app_id = u.str_id(item.get("app_id"), 80)
                dt_comp = u.parse_date(item.get("completed"))
                dt_not = u.parse_date(item.get("noticed"))
                reasons = u.int_in(item.get("reason_count"), 1, 4)
                has_legend = item.get("ecoa_legend")
                if type(has_legend) is not bool or None in (app_id, dt_comp, dt_not, reasons):
                    return u.inv(tid, "bad_field")
                parsed_apps.append((app_id, dt_comp, dt_not, reasons, has_legend))
        seen_ids = set()
        for entry in parsed_apps:
            if entry[0] in seen_ids:
                return u.inv(tid, "duplicate_id")
            seen_ids.add(entry[0])
        peak_days = 0
        summaries = []
        for app_id, dt_comp, dt_not, reasons, has_legend in parsed_apps:
            elapsed = dt_not.toordinal() - dt_comp.toordinal()
            if not (0 <= elapsed <= 30):
                return u.inv(tid, "sla_violation")
            if not has_legend:
                return u.inv(tid, "missing_ecoa")
            if elapsed > peak_days:
                peak_days = elapsed
            summaries.append(f"{app_id}: {elapsed}d, {reasons} reasons, ECOA ok")
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(parsed_apps),
            "max_days": peak_days,
            "app_ids": sorted(seen_ids),
            "drafts": summaries,
        }

    def fn_check_risk_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("prior_factors", "current_factors"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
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

    def fn_check_13d(tid, d, u):
        import calendar
        import datetime as dt_mod
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        csv_blob = d.get("events_csv")
        json_list = d.get("events")
        if json_list is None and csv_blob is None:
            return u.need(tid, ["events"])
        columns = ("event_id", "event_date", "prev_bp", "new_bp")
        parsed_ev = []
        if csv_blob is not None:
            if not isinstance(csv_blob, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(csv_blob, columns, max_rows=50)
            if not isinstance(table, list):
                return u.inv(tid, "bad_csv")
            for cells in table:
                if not isinstance(cells, (list, tuple)) or len(cells) != 4:
                    return u.inv(tid, "bad_row")
                ev_id = u.str_id(cells[0], 80)
                ev_dt = u.parse_date(cells[1])
                old_bp = u.csv_int(cells[2], 0, 10000)
                cur_bp = u.csv_int(cells[3], 0, 10000)
                if None in (ev_id, ev_dt, old_bp, cur_bp):
                    return u.inv(tid, "bad_field")
                parsed_ev.append((ev_id, ev_dt, old_bp, cur_bp))
        else:
            if not isinstance(json_list, list):
                return u.inv(tid, "bad_field")
            for item in json_list:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                ev_id = u.str_id(item.get("event_id"), 80)
                ev_dt = u.parse_date(item.get("event_date"))
                old_bp = u.int_in(item.get("prev_bp"), 0, 10000)
                cur_bp = u.int_in(item.get("new_bp"), 0, 10000)
                if None in (ev_id, ev_dt, old_bp, cur_bp):
                    return u.inv(tid, "bad_field")
                parsed_ev.append((ev_id, ev_dt, old_bp, cur_bp))
        seen_ids = set()
        for entry in parsed_ev:
            if entry[0] in seen_ids:
                return u.inv(tid, "duplicate_id")
            seen_ids.add(entry[0])

        def _us_fed_holidays(yr):
            hols = set()
            for mo, dy in ((1, 1), (6, 19), (7, 4), (11, 11), (12, 25)):
                base = dt_mod.date(yr, mo, dy)
                wd = base.weekday()
                if wd == 5:
                    hols.add(dt_mod.date.fromordinal(base.toordinal() - 1))
                elif wd == 6:
                    hols.add(dt_mod.date.fromordinal(base.toordinal() + 1))
                else:
                    hols.add(base)
            def _nth_wd(mo, target_wd, nth):
                days = [wk[target_wd] for wk in calendar.monthcalendar(yr, mo) if wk[target_wd] != 0]
                return dt_mod.date(yr, mo, days[nth])
            hols.add(_nth_wd(1, 0, 2))    # MLK Day (3rd Mon Jan)
            hols.add(_nth_wd(2, 0, 2))    # Presidents Day (3rd Mon Feb)
            hols.add(_nth_wd(5, 0, -1))   # Memorial Day (last Mon May)
            hols.add(_nth_wd(9, 0, 0))    # Labor Day (1st Mon Sep)
            hols.add(_nth_wd(10, 0, 1))   # Columbus Day (2nd Mon Oct)
            hols.add(_nth_wd(11, 3, 3))   # Thanksgiving (4th Thu Nov)
            return hols

        def _add_biz_days(origin, count):
            hols = set()
            for yr in range(origin.year - 1, origin.year + 3):
                hols |= _us_fed_holidays(yr)
            ord_day = origin.toordinal()
            stepped = 0
            while stepped < count:
                ord_day += 1
                cand = dt_mod.date.fromordinal(ord_day)
                if cand.weekday() < 5 and cand not in hols:
                    stepped += 1
            return dt_mod.date.fromordinal(ord_day)

        crossings = 0
        amendments = 0
        due_dates = []
        vcal = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//block//EN"]
        for ev_id, ev_dt, old_bp, cur_bp in parsed_ev:
            if old_bp <= 500 < cur_bp:
                crossings += 1
            if cur_bp - old_bp >= 200:
                amendments += 1
            due = _add_biz_days(ev_dt, 5)
            due_dates.append(due.isoformat())
            vcal.extend([
                "BEGIN:VEVENT",
                f"UID:{ev_id}@sec.example",
                f"DTSTART;VALUE=DATE:{due.strftime('%Y%m%d')}",
                "SUMMARY:Schedule 13D/13G due",
                "END:VEVENT",
            ])
        vcal.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(parsed_ev),
            "crossing_count": crossings,
            "amendment_count": amendments,
            "deadlines": sorted(due_dates),
            "ics": "\n".join(vcal),
        }

    CHECK_FNS = {
        "leg-delaware-228-prompt-notice": fn_check_dgcl228,
        "leg-delaware-franchise-tax-min": fn_check_de_tax,
        "leg-ecoa-adverse-action-sla": fn_check_ecoa,
        "leg-edgar-10k-item1a-risk-diff": fn_check_risk_diff,
        "leg-edgar-13d-13g-clock-calc": fn_check_13d,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_form4(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("issuer_cik", "tx_type", "tx_date", "filing_date", "prior_shares", "acquired", "disposed", "post_shares")
        lack = []
        for k in keys:
            if k not in d or d.get(k) is None:
                lack.append(k)
        if lack:
            return u.need(tid, lack)
        c = d.get("issuer_cik")
        if not isinstance(c, str):
            return u.inv(tid, "bad_issuer_cik")
        cid = u.str_id(c)
        if cid is None or cid == "":
            return u.inv(tid, "bad_issuer_cik")
        kind = d.get("tx_type")
        if not isinstance(kind, str) or kind not in ("nonDerivative", "derivative"):
            return u.inv(tid, "bad_tx_type")
        d1 = u.parse_date(d.get("tx_date"))
        d2 = u.parse_date(d.get("filing_date"))
        if d1 is None or d2 is None:
            return u.inv(tid, "bad_date")
        if d2 < d1:
            return u.inv(tid, "filing_before_tx")
        p0 = u.int_in(d.get("prior_shares"), 0, 10 ** 12)
        p1 = u.int_in(d.get("acquired"), 0, 10 ** 12)
        p2 = u.int_in(d.get("disposed"), 0, 10 ** 12)
        p3 = u.int_in(d.get("post_shares"), 0, 10 ** 12)
        if p0 is None or p1 is None or p2 is None or p3 is None:
            return u.inv(tid, "bad_share_int")
        if p0 + p1 - p2 != p3:
            return u.inv(tid, "share_math_mismatch")
        end = d1
        cnt = 0
        while cnt < 2:
            end = end + datetime.timedelta(days=1)
            if end.weekday() < 5:
                cnt = cnt + 1
        return {"task_id": tid, "status": "valid", "issuer_cik": cid, "tx_type": kind, "post_shares": p3, "deadline": end.isoformat(), "sla_met": d2 <= end}

    def fn_check_s1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fs = ("exhibits", "officer_sigs", "board_sigs", "board_total")
        gone = []
        for k in fs:
            if k not in d or d.get(k) is None:
                gone.append(k)
        if gone:
            return u.need(tid, gone)
        arr = d.get("exhibits")
        if not isinstance(arr, list):
            return u.inv(tid, "bad_exhibits")
        vals = []
        for x in arr:
            if not isinstance(x, str):
                return u.inv(tid, "bad_exhibit_id")
            y = u.str_id(x)
            if y is None or y == "":
                return u.inv(tid, "bad_exhibit_id")
            vals.append(y)
        seen = set()
        for y in vals:
            if y in seen:
                return u.inv(tid, "exhibit_duplicate")
            seen.add(y)
        for need in ("3.1", "5.1", "23.1"):
            if need not in seen:
                return u.inv(tid, "exhibit_missing")
        off = u.int_in(d.get("officer_sigs"), 0, 1000)
        bs = u.int_in(d.get("board_sigs"), 0, 1000)
        bt = u.int_in(d.get("board_total"), 1, 1000)
        if off is None or bs is None or bt is None:
            return u.inv(tid, "bad_signature_int")
        if bs > bt:
            return u.inv(tid, "board_sigs_exceed_total")
        if off < 1:
            return u.inv(tid, "officer_sig_missing")
        if bs * 2 <= bt:
            return u.inv(tid, "board_not_majority")
        return {"task_id": tid, "status": "valid", "exhibits": sorted(vals), "required_ok": True, "officers_ok": True, "board_majority": True}

    def fn_check_eeoc(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("act_date", "charge_date", "fepa_deferred", "rts_date", "complaint_date")
        lack = []
        for k in keys:
            if k not in d or d.get(k) is None:
                lack.append(k)
        if lack:
            return u.need(tid, lack)
        da = u.parse_date(d.get("act_date"))
        dc = u.parse_date(d.get("charge_date"))
        dr = u.parse_date(d.get("rts_date"))
        dp = u.parse_date(d.get("complaint_date"))
        if da is None or dc is None or dr is None or dp is None:
            return u.inv(tid, "bad_date")
        f = d.get("fepa_deferred")
        if not isinstance(f, bool):
            return u.inv(tid, "bad_fepa_flag")
        if dc < da:
            return u.inv(tid, "charge_before_act")
        if dr < dc:
            return u.inv(tid, "rts_before_charge")
        if dp < dr:
            return u.inv(tid, "complaint_before_rts")
        w = 300 if f else 180
        cd = (dc - da).days
        rd = dr + datetime.timedelta(days=90)
        return {"task_id": tid, "status": "valid", "window_days": w, "charge_days": cd, "charge_timely": cd <= w, "rts_deadline": rd.isoformat(), "complaint_timely": dp <= rd}

    def fn_check_emma(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("issuer", "cusip", "event_type", "event_date", "filing_date")
        gone = []
        for k in keys:
            if k not in d or d.get(k) is None:
                gone.append(k)
        if gone:
            return u.need(tid, gone)
        a = d.get("issuer")
        b = d.get("cusip")
        if not isinstance(a, str) or not isinstance(b, str):
            return u.inv(tid, "bad_id")
        issuer = u.str_id(a)
        cusip = u.str_id(b)
        if issuer is None or issuer == "" or cusip is None or cusip == "":
            return u.inv(tid, "bad_id")
        ev = d.get("event_type")
        if not isinstance(ev, str) or ev not in ("rating_change", "default", "defeasance"):
            return u.inv(tid, "unlisted_event")
        de = u.parse_date(d.get("event_date"))
        df = u.parse_date(d.get("filing_date"))
        if de is None or df is None:
            return u.inv(tid, "bad_date")
        if df < de:
            return u.inv(tid, "filing_before_event")
        end = de
        cnt = 0
        while cnt < 10:
            end = end + datetime.timedelta(days=1)
            if end.weekday() < 5:
                cnt = cnt + 1
        body = "BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nSUMMARY:EMMA 15c2-12 " + ev + " " + cusip + "\nDTSTART;VALUE=DATE:" + end.strftime("%Y%m%d") + "\nEND:VEVENT\nEND:VCALENDAR"
        return {"task_id": tid, "status": "valid", "issuer": issuer, "cusip": cusip, "event_type": ev, "deadline": end.isoformat(), "timely": df <= end, "ics": body}

    def fn_check_cercla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("site_id", "net_cost_cents")
        gone = []
        for k in keys:
            if k not in d or d.get(k) is None:
                gone.append(k)
        if gone:
            return u.need(tid, gone)
        sraw = d.get("site_id")
        if not isinstance(sraw, str):
            return u.inv(tid, "bad_site_id")
        site = u.str_id(sraw)
        if site is None or site == "":
            return u.inv(tid, "bad_site_id")
        cost = u.int_in(d.get("net_cost_cents"), 0, 10 ** 15)
        if cost is None:
            return u.inv(tid, "bad_cost")
        jok = "shipments" in d and d.get("shipments") is not None
        cok = "shipments_csv" in d and d.get("shipments_csv") is not None
        if not jok and not cok:
            return u.need(tid, ["shipments"])
        if jok and cok:
            return u.inv(tid, "ambiguous_shipments")
        volumes = {}
        if cok:
            txt = d.get("shipments_csv")
            if not isinstance(txt, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(txt, ("prp", "volume_units"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_row")
                if not isinstance(row[0], str):
                    return u.inv(tid, "bad_prp")
                p = u.str_id(row[0])
                if p is None or p == "":
                    return u.inv(tid, "bad_prp")
                v = u.csv_int(row[1], 1, 10 ** 12)
                if v is None:
                    return u.inv(tid, "bad_volume")
                volumes[p] = volumes.get(p, 0) + v
        else:
            arr = d.get("shipments")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_shipments")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                if not isinstance(it.get("prp"), str):
                    return u.inv(tid, "bad_prp")
                p = u.str_id(it.get("prp"))
                if p is None or p == "":
                    return u.inv(tid, "bad_prp")
                v = u.int_in(it.get("volume_units"), 1, 10 ** 12)
                if v is None:
                    return u.inv(tid, "bad_volume")
                volumes[p] = volumes.get(p, 0) + v
        if len(volumes) == 0:
            return u.inv(tid, "no_shipments")
        total = sum(volumes.values())
        if total <= 0:
            return u.inv(tid, "zero_volume")
        names = sorted(volumes.keys())
        pct = {}
        prem = {}
        s = 0
        for nm in names:
            n = volumes[nm] * 10000
            pct[nm] = n // total
            prem[nm] = n % total
            s += pct[nm]
        rem = 10000 - s
        ordr = sorted(names, key=lambda nm: (-prem[nm], nm))
        for i in range(rem):
            nm = ordr[i % len(ordr)]
            pct[nm] += 1
        cents = {}
        crem = {}
        cs = 0
        for nm in names:
            n = cost * volumes[nm]
            cents[nm] = n // total
            crem[nm] = n % total
            cs += cents[nm]
        crem_left = cost - cs
        cord = sorted(names, key=lambda nm: (-crem[nm], nm))
        for i in range(crem_left):
            nm = cord[i % len(cord)]
            cents[nm] += 1
        rows = []
        ps = 0
        ac = 0
        for nm in names:
            rows.append({"prp": nm, "volume_units": volumes[nm], "pct_bp": pct[nm], "allocated_cents": cents[nm]})
            ps += pct[nm]
            ac += cents[nm]
        return {"task_id": tid, "status": "valid", "site_id": site, "total_volume": total, "net_cost_cents": cost, "pct_sum_bp": ps, "alloc_sum_cents": ac, "allocations": rows}

    CHECK_FNS = {
        "leg-edgar-form4-insider-xml": fn_check_form4,
        "leg-edgar-s1-exhibit-sig-audit": fn_check_s1,
        "leg-eeoc-180-300-charge-clock": fn_check_eeoc,
        "leg-emma-15c212-bond-clock": fn_check_emma,
        "leg-epa-cercla-prp-alloc-sum": fn_check_cercla,
    }
    return CHECK_FNS


def _init_b3():
    def check_epa(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            missing = []
            for name in ("permit_max", "permit_avg", "tri_threshold"):
                if name not in d or d.get(name) is None:
                    missing.append(name)
            csv_present = "measurements_csv" in d and d.get("measurements_csv") is not None
            json_present = "measurements" in d and d.get("measurements") is not None
            if not csv_present and not json_present:
                missing.append("measurements_csv")
            if missing:
                return u.need(tid, sorted(missing))
            pmax = u.int_in(d.get("permit_max"), 1, 1000000000)
            pavg = u.int_in(d.get("permit_avg"), 0, 1000000000)
            tri = u.int_in(d.get("tri_threshold"), 0, 1000000000)
            if pmax is None or pavg is None or tri is None:
                return u.inv(tid, "bad_request")
            values = []
            if csv_present:
                raw = d.get("measurements_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_request")
                rows = u.parse_csv(raw, ("value",), max_rows=50)
                if rows is None or len(rows) == 0:
                    return u.inv(tid, "bad_request")
                for row in rows:
                    if not isinstance(row, (list, tuple)) or len(row) != 1:
                        return u.inv(tid, "bad_request")
                    v = u.csv_int(row[0], 0, 1000000000)
                    if v is None:
                        return u.inv(tid, "bad_request")
                    values.append(v)
            else:
                arr = d.get("measurements")
                if not isinstance(arr, (list, tuple)) or len(arr) == 0 or len(arr) > 50:
                    return u.inv(tid, "bad_request")
                for item in arr:
                    v = u.int_in(item, 0, 1000000000)
                    if v is None:
                        return u.inv(tid, "bad_request")
                    values.append(v)
            exceed = 0
            tri_hit = False
            total = 0
            for v in values:
                total += v
                if v > pmax:
                    exceed += 1
                if v > tri:
                    tri_hit = True
            avg = u.div_he(total, len(values))
            return {"task_id": tid, "status": "valid", "exceed_count": exceed, "avg": avg, "avg_exceed": avg > pavg, "tri_trigger": tri_hit}
        except Exception:
            return u.inv(tid, "bad_request")

    def check_epo_annuity(tid, d, u):
        try:
            import calendar
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            csv_present = "filings_csv" in d and d.get("filings_csv") is not None
            json_present = "filings" in d and d.get("filings") is not None
            if not csv_present and not json_present:
                return u.need(tid, ["filings_csv"])
            dates = []
            if csv_present:
                raw = d.get("filings_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_request")
                rows = u.parse_csv(raw, ("filing_date",), max_rows=50)
                if rows is None or len(rows) == 0:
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
                if not isinstance(arr, (list, tuple)) or len(arr) == 0 or len(arr) > 50:
                    return u.inv(tid, "bad_request")
                for item in arr:
                    dt = u.parse_date(item)
                    if dt is None:
                        return u.inv(tid, "bad_request")
                    dates.append(dt)
            due = []
            grace = []
            for dt in dates:
                for year_no in range(3, 21):
                    ry = dt.year + year_no - 1
                    rm = dt.month
                    due.append(ry * 10000 + rm * 100 + calendar.monthrange(ry, rm)[1])
                    total_month = rm + 6
                    gy = ry + (total_month - 1) // 12
                    gm = (total_month - 1) % 12 + 1
                    grace.append(gy * 10000 + gm * 100 + calendar.monthrange(gy, gm)[1])
            return {"task_id": tid, "status": "valid", "due_dates": due, "grace_dates": grace}
        except Exception:
            return u.inv(tid, "bad_request")

    def check_epo_divisional(tid, d, u):
        try:
            import datetime
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            missing = []
            for name in ("parent_filing_date", "divisional_date"):
                if name not in d or d.get(name) is None:
                    missing.append(name)
            if missing:
                return u.need(tid, sorted(missing))
            parent = u.parse_date(d.get("parent_filing_date"))
            div = u.parse_date(d.get("divisional_date"))
            if parent is None or div is None:
                return u.inv(tid, "bad_request")
            grant = None
            if "grant_mention_date" in d and d.get("grant_mention_date") is not None:
                grant = u.parse_date(d.get("grant_mention_date"))
                if grant is None:
                    return u.inv(tid, "bad_request")
            refusal = None
            if "refusal_deadline" in d and d.get("refusal_deadline") is not None:
                refusal = u.parse_date(d.get("refusal_deadline"))
                if refusal is None:
                    return u.inv(tid, "bad_request")
            pending = div >= parent
            if grant is not None and div >= grant:
                pending = False
            if refusal is not None and div > refusal:
                pending = False
            try:
                limit = datetime.date(parent.year + 2, parent.month, parent.day)
            except ValueError:
                limit = datetime.date(parent.year + 2, parent.month, 28)
            surcharge = div > limit
            return {"task_id": tid, "status": "valid", "pending": pending, "surcharge": surcharge}
        except Exception:
            return u.inv(tid, "bad_request")

    def check_erisa(tid, d, u):
        try:
            import calendar
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            missing = []
            if "plan_year_end" not in d or d.get("plan_year_end") is None:
                missing.append("plan_year_end")
            csv_present = "counts_csv" in d and d.get("counts_csv") is not None
            json_present = "counts" in d and d.get("counts") is not None
            if not csv_present and not json_present:
                missing.append("counts_csv")
            if missing:
                return u.need(tid, sorted(missing))
            pye = u.parse_date(d.get("plan_year_end"))
            if pye is None:
                return u.inv(tid, "bad_request")
            current = previous = None
            if csv_present:
                raw = d.get("counts_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_request")
                rows = u.parse_csv(raw, ("current_count", "prior_count"), max_rows=50)
                if rows is None or len(rows) != 1:
                    return u.inv(tid, "bad_request")
                row = rows[0]
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_request")
                current = u.csv_int(row[0], 0, 1000000)
                previous = u.csv_int(row[1], 0, 1000000)
            else:
                arr = d.get("counts")
                if not isinstance(arr, (list, tuple)) or len(arr) != 2:
                    return u.inv(tid, "bad_request")
                current = u.int_in(arr[0], 0, 1000000)
                previous = u.int_in(arr[1], 0, 1000000)
            if current is None or previous is None:
                return u.inv(tid, "bad_request")
            transition = current >= 80 and current <= 120 and previous < 100
            audit = current >= 100 and not transition
            month_index = pye.year * 12 + (pye.month - 1)
            dy = (month_index + 7) // 12
            dm = (month_index + 7) % 12 + 1
            due = dy * 10000 + dm * 100 + calendar.monthrange(dy, dm)[1]
            edy = (month_index + 10) // 12
            edm = (month_index + 10) % 12 + 1
            ext = edy * 10000 + edm * 100 + 15
            return {"task_id": tid, "status": "valid", "audit_required": audit, "transition": transition, "due": due, "extended_due": ext}
        except Exception:
            return u.inv(tid, "bad_request")

    def check_fda(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_request")
            if "records" not in d or d.get("records") is None:
                return u.need(tid, ["records"])
            records = d.get("records")
            if not isinstance(records, (list, tuple)):
                return u.inv(tid, "bad_request")
            utc_ok = True
            monotonic = True
            unique_users = True
            sig_ok = True
            reauth_ok = True
            unlogged = 0
            seen = set()
            last_ts = None
            for rec in records:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_request")
                for key in ("ts", "user", "signer", "meaning", "reauth", "logged"):
                    if key not in rec:
                        return u.inv(tid, "bad_request")
                ts = rec.get("ts")
                if not isinstance(ts, str) or len(ts) != 20:
                    return u.inv(tid, "bad_request")
                if ts[4] != "-" or ts[7] != "-" or ts[10] != "T" or ts[13] != ":" or ts[16] != ":" or ts[19] != "Z":
                    return u.inv(tid, "bad_request")
                if u.parse_date(ts[:10]) is None:
                    return u.inv(tid, "bad_request")
                digits_h = ts[11:13]
                digits_m = ts[14:16]
                digits_s = ts[17:19]
                if not (digits_h.isdigit() and digits_m.isdigit() and digits_s.isdigit()):
                    return u.inv(tid, "bad_request")
                if int(digits_h) > 23 or int(digits_m) > 59 or int(digits_s) > 59:
                    return u.inv(tid, "bad_request")
                if last_ts is not None and ts < last_ts:
                    monotonic = False
                last_ts = ts
                user = u.str_id(rec.get("user"), cap=80)
                if user is None:
                    return u.inv(tid, "bad_request")
                if user in seen:
                    unique_users = False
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
            part11 = utc_ok and monotonic and unique_users and sig_ok and reauth_ok and unlogged == 0
            return {"task_id": tid, "status": "valid", "records": len(records), "utc_ok": utc_ok, "monotonic": monotonic, "unique_users": unique_users, "sig_ok": sig_ok, "reauth_ok": reauth_ok, "unlogged": unlogged, "part11_ok": part11}
        except Exception:
            return u.inv(tid, "bad_request")

    CHECK_FNS = {
        "leg-epa-tri-dmr-exceedance": check_epa,
        "leg-epo-annuity-rule51-calc": check_epo_annuity,
        "leg-epo-divisional-co-pendency": check_epo_divisional,
        "leg-erisa-5500-100-audit-gate": check_erisa,
        "leg-fda-21cfr11-audit-trail": check_fda,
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
