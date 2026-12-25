#!/usr/bin/env python3
"""Clean-room independent verifier for leg-ufcmjra-apostille-checklist."""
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
  "leg-ufcmjra-apostille-checklist": "leg-ufcmjra-apostille-checklist",
  "leg-uspto-sou-extension-cap": "leg-uspto-sou-extension-cap",
  "leg-uspto-st26-xml-header-qa": "leg-uspto-st26-xml-header-qa",
  "leg-uspto-tm-letter-protest": "leg-uspto-tm-letter-protest",
  "leg-uspto-tmep904-specimen-qa": "leg-uspto-tmep904-specimen-qa",
  "leg-uspto-ttab-trial-schedule": "leg-uspto-ttab-trial-schedule",
  "leg-va-ama-appeal-rating-calc": "leg-va-ama-appeal-rating-calc",
  "leg-xbrl-calc-linkbase-verify": "leg-xbrl-calc-linkbase-verify",
  "onet-13095-write-reports-case-summaries-document": "onet-13095-write-reports-case-summaries-document",
  "onet-15255-record-prisoner-identification-charges-incidents": "onet-15255-record-prisoner-identification-charges-incidents",
  "onet-17544-design-use-maintain-databases-software": "onet-17544-design-use-maintain-databases-software",
  "onet-17546-evaluate-records-communications-telephone-calls": "onet-17546-evaluate-records-communications-telephone-calls",
  "onet-17555-validate-known-intelligence-data-sources": "onet-17555-validate-known-intelligence-data-sources",
  "onet-17559-study-communication-code-languages-foreign": "onet-17559-study-communication-code-languages-foreign",
  "onet-17560-implement-monitor-reduce-property-financial": "onet-17560-implement-monitor-reduce-property-financial",
  "onet-17563-conduct-store-audits-identify-problem": "onet-17563-conduct-store-audits-identify-problem",
  "onet-17567-maintain-documentation-reports-security-incidents": "onet-17567-maintain-documentation-reports-security-incidents",
  "onet-17568-monitor-compliance-standard-operating-loss": "onet-17568-monitor-compliance-standard-operating-loss",
  "onet-17570-prepare-written-reports-investigations": "onet-17570-prepare-written-reports-investigations",
  "onet-17576-conduct-employee-background-investigations-review": "onet-17576-conduct-employee-background-investigations-review"
}
REQ_FIELDS = {
  "leg-ufcmjra-apostille-checklist": [
    "docs_req",
    "docs_ok",
    "seal_cnt",
    "age_days"
  ],
  "leg-uspto-sou-extension-cap": [
    "serial_no",
    "noa_date",
    "ext_dates",
    "classes",
    "fee_cls"
  ],
  "leg-uspto-st26-xml-header-qa": [
    "st26_xml",
    "spec_seqs",
    "spec_ref"
  ],
  "leg-uspto-tm-letter-protest": [
    "post_days",
    "evid_cnt",
    "prior_yr",
    "app_yr"
  ],
  "leg-uspto-tmep904-specimen-qa": [
    "url_len",
    "cap_days",
    "cart_ok",
    "marks_ok"
  ],
  "leg-uspto-ttab-trial-schedule": [
    "proceeding_no",
    "inst_date",
    "ext_days"
  ],
  "leg-va-ama-appeal-rating-calc": [
    "r1_pct",
    "r2_pct",
    "elap_d",
    "depend_n"
  ],
  "leg-xbrl-calc-linkbase-verify": [
    "facts_xml",
    "cal_arcs",
    "tol"
  ],
  "onet-13095-write-reports-case-summaries-document": [
    "cases_n",
    "done_n",
    "pages_n",
    "rev_err"
  ],
  "onet-15255-record-prisoner-identification-charges-incidents": [
    "inmates",
    "id_ok",
    "charges",
    "inc_cnt"
  ],
  "onet-17544-design-use-maintain-databases-software": [
    "tables_n",
    "idx_ok",
    "q_ms",
    "sla_ms"
  ],
  "onet-17546-evaluate-records-communications-telephone-calls": [
    "calls_n",
    "flagged",
    "dur_min",
    "rev_n"
  ],
  "onet-17555-validate-known-intelligence-data-sources": [
    "claims_n",
    "corrob",
    "src_cnt",
    "conf_cnt"
  ],
  "onet-17559-study-communication-code-languages-foreign": [
    "segs_n",
    "trans_n",
    "uncert",
    "langs_n"
  ],
  "onet-17560-implement-monitor-reduce-property-financial": [
    "base_k",
    "curr_k",
    "tgt_bps",
    "ctrl_n"
  ],
  "onet-17563-conduct-store-audits-identify-problem": [
    "checks",
    "passed",
    "crit_n",
    "stores"
  ],
  "onet-17567-maintain-documentation-reports-security-incidents": [
    "inc_n",
    "closed",
    "hrs_sum",
    "sla_hr"
  ],
  "onet-17568-monitor-compliance-standard-operating-loss": [
    "rules_n",
    "met_n",
    "waiv_n",
    "sites_n"
  ],
  "onet-17570-prepare-written-reports-investigations": [
    "files_n",
    "signed",
    "days_el",
    "lim_d"
  ],
  "onet-17576-conduct-employee-background-investigations-review": [
    "cands_n",
    "cleared",
    "adverse",
    "tat_d"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-ufcmjra-apostille-checklist": [
    "age_days",
    "docs_ok",
    "docs_req",
    "seal_cnt"
  ],
  "leg-uspto-sou-extension-cap": [
    "classes",
    "ext_dates",
    "fee_cls",
    "noa_date",
    "serial_no"
  ],
  "leg-uspto-st26-xml-header-qa": [
    "spec_ref",
    "spec_seqs",
    "st26_xml"
  ],
  "leg-uspto-tm-letter-protest": [
    "app_yr",
    "evid_cnt",
    "post_days",
    "prior_yr"
  ],
  "leg-uspto-tmep904-specimen-qa": [
    "cap_days",
    "cart_ok",
    "marks_ok",
    "url_len"
  ],
  "leg-uspto-ttab-trial-schedule": [
    "ext_days",
    "inst_date",
    "proceeding_no"
  ],
  "leg-va-ama-appeal-rating-calc": [
    "depend_n",
    "elap_d",
    "r1_pct",
    "r2_pct"
  ],
  "leg-xbrl-calc-linkbase-verify": [
    "cal_arcs",
    "facts_xml",
    "tol"
  ],
  "onet-13095-write-reports-case-summaries-document": [
    "cases_n",
    "done_n",
    "pages_n",
    "rev_err"
  ],
  "onet-15255-record-prisoner-identification-charges-incidents": [
    "charges",
    "id_ok",
    "inc_cnt",
    "inmates"
  ],
  "onet-17544-design-use-maintain-databases-software": [
    "idx_ok",
    "q_ms",
    "sla_ms",
    "tables_n"
  ],
  "onet-17546-evaluate-records-communications-telephone-calls": [
    "calls_n",
    "dur_min",
    "flagged",
    "rev_n"
  ],
  "onet-17555-validate-known-intelligence-data-sources": [
    "claims_n",
    "conf_cnt",
    "corrob",
    "src_cnt"
  ],
  "onet-17559-study-communication-code-languages-foreign": [
    "langs_n",
    "segs_n",
    "trans_n",
    "uncert"
  ],
  "onet-17560-implement-monitor-reduce-property-financial": [
    "base_k",
    "ctrl_n",
    "curr_k",
    "tgt_bps"
  ],
  "onet-17563-conduct-store-audits-identify-problem": [
    "checks",
    "crit_n",
    "passed",
    "stores"
  ],
  "onet-17567-maintain-documentation-reports-security-incidents": [
    "closed",
    "hrs_sum",
    "inc_n",
    "sla_hr"
  ],
  "onet-17568-monitor-compliance-standard-operating-loss": [
    "met_n",
    "rules_n",
    "sites_n",
    "waiv_n"
  ],
  "onet-17570-prepare-written-reports-investigations": [
    "days_el",
    "files_n",
    "lim_d",
    "signed"
  ],
  "onet-17576-conduct-employee-background-investigations-review": [
    "adverse",
    "cands_n",
    "cleared",
    "tat_d"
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
    import calendar

    from datetime import date

    ROUTES = {
        "ufc_apo": "leg-ufcmjra-apostille-checklist",
        "sou_ext": "leg-uspto-sou-extension-cap",
        "st26_qa": "leg-uspto-st26-xml-header-qa",
        "tm_lpr": "leg-uspto-tm-letter-protest",
        "tm_904": "leg-uspto-tmep904-specimen-qa",
    }

    def fn_check_ufc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["docs_req"], 1, 100)
        o = u.int_in(d["docs_ok"], 0, 100)
        s = u.int_in(d["seal_cnt"], 0, 100)
        a = u.int_in(d["age_days"], 0, 3650)
        if any(v is None for v in (r, o, s, a)) or o > r:
            return u.inv(tid, "bad_input")
        gap = r - o
        rate = rhe(10000 * o, r)
        res = {"task_id": tid, "status": "valid"}
        res["miss_docs"] = gap
        res["comp_bps"] = rate
        res["packet_ok"] = (o == r) and (s > 0) and (a <= 180)
        return res

    def fn_check_sou(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sn = u.str_id(d["serial_no"], 16)
        noa = u.parse_date(d["noa_date"])
        er = d["ext_dates"]
        cl = u.int_in(d["classes"], 1, 45)
        fc = u.int_in(d["fee_cls"], 50, 2000)
        if sn is None or len(sn) != 8 or not u.digits(sn) or noa is None or type(er) is not str or any(v is None for v in (cl, fc)):
            return u.inv(tid, "bad_input")
        for ch in er:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        def shift_months(dt, m):
            y = dt.year + (dt.month - 1 + m) // 12
            mo = (dt.month - 1 + m) % 12 + 1
            md = calendar.monthrange(y, mo)[1]
            return date(y, mo, dt.day if dt.day <= md else md)
        toks = [t.strip() for t in er.strip().split(";") if t.strip()]
        if len(toks) > 5:
            return u.inv(tid, "bad_input")
        last = noa
        for idx, tok in enumerate(toks):
            dt = u.parse_date(tok)
            cap = shift_months(noa, (idx + 1) * 6)
            if dt is None or dt < last or dt > cap:
                return u.inv(tid, "bad_input")
            last = dt
        used = len(toks)
        left = 5 - used
        cap36 = shift_months(noa, 36)
        nxt = shift_months(noa, (used + 1) * 6) if used < 5 else cap36
        ics_lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//P90//USPTO-SOU//EN",
            "BEGIN:VEVENT",
            "UID:sou-" + sn,
            "DTSTART;VALUE=DATE:" + nxt.isoformat().replace("-", ""),
            "SUMMARY:USPTO SOU Due " + sn,
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        out = {
            "task_id": tid,
            "status": "valid",
            "ext_used": used,
            "ext_left": left,
            "next_due": nxt.isoformat(),
            "max_36m_date": cap36.isoformat(),
            "fee_usd": cl * fc,
            "can_ext": left > 0,
            "ics_text": "\n".join(ics_lines),
        }
        return out

    def fn_check_s26(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = d["st26_xml"]
        sp_n = u.int_in(d["spec_seqs"], 1, 10000)
        sp_r = u.str_id(d["spec_ref"], 40)
        if sp_n is None or sp_r is None or type(xml) is not str:
            return u.inv(tid, "bad_input")
        for ch in xml:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        w = xml.strip()
        if not w.startswith("<ST26SequenceListing") or not w.endswith("</ST26SequenceListing>"):
            return u.inv(tid, "bad_xml")
        end_root = w.find(">")
        if end_root == -1:
            return u.inv(tid, "bad_xml")
        root_tag = w[:end_root + 1]
        dtd_v = ""
        for pat, q in (("dtdVersion='", "'"), ('dtdVersion="', '"')):
            p = root_tag.find(pat)
            if p != -1:
                e = root_tag.find(q, p + len(pat))
                if e != -1:
                    dtd_v = root_tag[p + len(pat):e]
        r1 = w.find("<ApplicantFileReference>")
        r2 = w.find("</ApplicantFileReference>")
        q1 = w.find("<SequenceTotalQuantity>")
        q2 = w.find("</SequenceTotalQuantity>")
        if min(r1, r2, q1, q2) == -1 or r2 < r1 or q2 < q1:
            return u.inv(tid, "bad_xml")
        app_ref = w[r1 + 24:r2].strip()
        tot_txt = w[q1 + 23:q2].strip()
        if not u.digits(tot_txt):
            return u.inv(tid, "bad_xml")
        dtot = int(tot_txt)
        ids = []
        cur = 0
        while True:
            st = w.find("<SequenceData", cur)
            if st == -1:
                break
            en = w.find(">", st)
            if en == -1:
                return u.inv(tid, "bad_xml")
            frag = w[st:en]
            sid_v = ""
            for pat, q in (("sequenceIDNumber='", "'"), ('sequenceIDNumber="', '"')):
                p = frag.find(pat)
                if p != -1:
                    e = frag.find(q, p + len(pat))
                    if e != -1:
                        sid_v = frag[p + len(pat):e]
            if not u.digits(sid_v):
                return u.inv(tid, "bad_xml")
            ids.append(int(sid_v))
            cur = en + 1
        d_ok = dtd_v in ("V1_3", "V1_4")
        r_ok = app_ref == sp_r
        c_ok = (len(ids) == dtot) and all(ids[i] == i + 1 for i in range(len(ids)))
        diff = abs(len(ids) - sp_n)
        out = {
            "task_id": tid,
            "status": "valid",
            "xml_seqs": len(ids),
            "declared_total": dtot,
            "seq_diff": diff,
            "dtd_ok": d_ok,
            "ref_match": r_ok,
            "ids_contiguous": c_ok,
            "parity_ok": d_ok and r_ok and c_ok and (diff == 0),
        }
        return out

    def fn_check_lpr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["post_days"], 0, 365)
        e = u.int_in(d["evid_cnt"], 0, 500)
        y = u.int_in(d["prior_yr"], 1950, 2026)
        a = u.int_in(d["app_yr"], 1950, 2026)
        if any(v is None for v in (p, e, y, a)):
            return u.inv(tid, "bad_input")
        rem = 30 - p if p < 30 else 0
        yrs = a - y
        out = {"task_id": tid, "status": "valid"}
        out["days_left"] = rem
        out["prior_lead"] = yrs
        out["protest_ok"] = (p <= 30) and (a > y) and (e >= 3)
        return out

    def fn_check_t94(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        u0 = u.int_in(d["url_len"], 5, 500)
        d0 = u.int_in(d["cap_days"], 0, 1000)
        c = u.int_in(d["cart_ok"], 0, 100)
        m = u.int_in(d["marks_ok"], 0, 100)
        if any(v is None for v in (u0, d0, c, m)):
            return u.inv(tid, "bad_input")
        pts = m + c
        res = {"task_id": tid, "status": "valid"}
        res["proof_pts"] = pts
        res["fresh_cap"] = not (d0 > 90)
        res["spec_ok"] = (d0 <= 90) and (c > 0) and (m > 0)
        return res

    CHECK_FNS = {
        "leg-ufcmjra-apostille-checklist": fn_check_ufc,
        "leg-uspto-sou-extension-cap": fn_check_sou,
        "leg-uspto-st26-xml-header-qa": fn_check_s26,
        "leg-uspto-tm-letter-protest": fn_check_lpr,
        "leg-uspto-tmep904-specimen-qa": fn_check_t94,
    }
    return CHECK_FNS


def _init_b1():
    from datetime import timedelta

    ROUTES = {
        "ttb_sch": "leg-uspto-ttab-trial-schedule",
        "va_ama": "leg-va-ama-appeal-rating-calc",
        "xbr_cal": "leg-xbrl-calc-linkbase-verify",
        "cas_rpt": "onet-13095-write-reports-case-summaries-document",
        "inm_log": "onet-15255-record-prisoner-identification-charges-incidents",
    }

    def fn_check_ttb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        pn = u.str_id(d["proceeding_no"], 16)
        dt = u.parse_date(d["inst_date"])
        ex = u.int_in(d["ext_days"], 0, 365)
        if pn is None or len(pn) != 8 or not u.digits(pn) or dt is None or ex is None:
            return u.inv(tid, "bad_input")
        d_ans = dt + timedelta(days=40)
        d_opn = dt + timedelta(days=70)
        d_cls = dt + timedelta(days=250 + ex)
        d_ptr = dt + timedelta(days=340 + ex)
        d_dtr = dt + timedelta(days=400 + ex)
        def ymd(x):
            return x.isoformat().replace("-", "")
        ics_s = "\n".join([
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//P90//TTAB//EN",
            "BEGIN:VEVENT",
            "UID:ttab-" + pn + "-ans",
            "DTSTART;VALUE=DATE:" + ymd(d_ans),
            "SUMMARY:Answer Due " + pn,
            "END:VEVENT",
            "BEGIN:VEVENT",
            "UID:ttab-" + pn + "-disc",
            "DTSTART;VALUE=DATE:" + ymd(d_cls),
            "SUMMARY:Discovery Closes " + pn,
            "END:VEVENT",
            "BEGIN:VEVENT",
            "UID:ttab-" + pn + "-ptrial",
            "DTSTART;VALUE=DATE:" + ymd(d_ptr),
            "SUMMARY:Plaintiff Trial Ends " + pn,
            "END:VEVENT",
            "END:VCALENDAR",
        ])
        out = {
            "task_id": tid,
            "status": "valid",
            "answer_due": d_ans.isoformat(),
            "discovery_opens": d_opn.isoformat(),
            "discovery_closes": d_cls.isoformat(),
            "plaintiff_trial_ends": d_ptr.isoformat(),
            "defendant_trial_ends": d_dtr.isoformat(),
            "ics_text": ics_s,
        }
        return out

    def fn_check_vaa(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["r1_pct"], 10, 90)
        b = u.int_in(d["r2_pct"], 10, 90)
        e = u.int_in(d["elap_d"], 0, 1000)
        d0 = u.int_in(d["depend_n"], 0, 20)
        if any(v is None for v in (a, b, e, d0)):
            return u.inv(tid, "bad_input")
        hi, lo = (a, b) if a >= b else (b, a)
        eff = hi + ((100 - hi) * lo + 50) // 100
        step = ((eff + 5) // 10) * 10
        out = {"task_id": tid, "status": "valid"}
        out["raw_pct"] = eff
        out["comb_pct"] = step
        out["ama_ok"] = not (e > 365)
        return out

    def fn_check_xbr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        fx = d["facts_xml"]
        ca = d["cal_arcs"]
        tl = u.int_in(d["tol"], 0, 1000)
        if tl is None or type(fx) is not str or type(ca) is not str:
            return u.inv(tid, "bad_input")
        for s in (fx, ca):
            for ch in s:
                if ord(ch) < 32 or ord(ch) >= 127:
                    return u.inv(tid, "bad_input")
        fmap = {}
        pos = 0
        ln = len(fx)
        while pos < ln:
            while pos < ln and fx[pos] == " ":
                pos += 1
            if pos >= ln:
                break
            if fx[pos] != "<":
                return u.inv(tid, "bad_xml")
            e = fx.find(">", pos)
            if e == -1:
                return u.inv(tid, "bad_xml")
            nm = fx[pos + 1:e].strip()
            if not nm or "/" in nm or " " in nm:
                return u.inv(tid, "bad_xml")
            end_tag = "</" + nm + ">"
            cpos = fx.find(end_tag, e + 1)
            if cpos == -1:
                return u.inv(tid, "bad_xml")
            raw_v = fx[e + 1:cpos].strip()
            sgn = -1 if raw_v.startswith("-") else 1
            digs = raw_v[1:] if sgn == -1 else raw_v
            if not u.digits(digs):
                return u.inv(tid, "bad_xml")
            fmap[nm] = sgn * int(digs)
            pos = cpos + len(end_tag)
        if not fmap:
            return u.inv(tid, "bad_xml")
        rows = [r.strip() for r in ca.strip().split(";") if r.strip()]
        if len(rows) < 1 or len(rows) > 30:
            return u.inv(tid, "bad_input")
        groups = {}
        for r in rows:
            cols = [c.strip() for c in r.split("|")]
            if len(cols) != 3 or cols[2] not in ("1", "-1"):
                return u.inv(tid, "bad_input")
            p, c, w = cols[0], cols[1], int(cols[2])
            if p not in fmap or c not in fmap:
                return u.inv(tid, "bad_input")
            groups[p] = groups.get(p, 0) + fmap[c] * w
        bad_n = 0
        md = 0
        for p, tot in groups.items():
            g = abs(fmap[p] - tot)
            if g > md:
                md = g
            if g > tl:
                bad_n += 1
        out = {
            "task_id": tid,
            "status": "valid",
            "facts_n": len(fmap),
            "parents_n": len(groups),
            "mismatch_n": bad_n,
            "max_diff": md,
            "calc_ok": bad_n == 0,
        }
        return out

    def fn_check_crp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cases_n"], 1, 5000)
        d0 = u.int_in(d["done_n"], 0, 5000)
        p = u.int_in(d["pages_n"], 1, 50000)
        r = u.int_in(d["rev_err"], 0, 1000)
        if any(v is None for v in (c, d0, p, r)) or d0 > c:
            return u.inv(tid, "bad_input")
        rem = c - d0
        rate = rhe(10000 * d0, c)
        out = {"task_id": tid, "status": "valid"}
        out["open_cases"] = rem
        out["done_bps"] = rate
        out["doc_ok"] = (d0 == c) and (r == 0)
        return out

    def fn_check_inm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inmates"], 1, 10000)
        k = u.int_in(d["id_ok"], 0, 10000)
        c = u.int_in(d["charges"], 0, 50000)
        n = u.int_in(d["inc_cnt"], 0, 5000)
        if any(v is None for v in (i, k, c, n)) or k > i:
            return u.inv(tid, "bad_input")
        gap = i - k
        rate = rhe(10000 * k, i)
        res = {"task_id": tid, "status": "valid"}
        res["miss_id"] = gap
        res["id_bps"] = rate
        res["log_clean"] = (k == i) and (n == 0)
        return res

    CHECK_FNS = {
        "leg-uspto-ttab-trial-schedule": fn_check_ttb,
        "leg-va-ama-appeal-rating-calc": fn_check_vaa,
        "leg-xbrl-calc-linkbase-verify": fn_check_xbr,
        "onet-13095-write-reports-case-summaries-document": fn_check_crp,
        "onet-15255-record-prisoner-identification-charges-incidents": fn_check_inm,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "db_mnt": "onet-17544-design-use-maintain-databases-software",
        "tel_evl": "onet-17546-evaluate-records-communications-telephone-calls",
        "int_val": "onet-17555-validate-known-intelligence-data-sources",
        "lng_trn": "onet-17559-study-communication-code-languages-foreign",
        "los_red": "onet-17560-implement-monitor-reduce-property-financial",
    }

    def fn_check_dbm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tables_n"], 1, 5000)
        i = u.int_in(d["idx_ok"], 0, 5000)
        q = u.int_in(d["q_ms"], 1, 60000)
        s = u.int_in(d["sla_ms"], 10, 60000)
        if any(v is None for v in (t, i, q, s)) or i > t:
            return u.inv(tid, "bad_input")
        gap = t - i
        rate = rhe(10000 * i, t)
        res = {"task_id": tid, "status": "valid"}
        res["miss_idx"] = gap
        res["idx_bps"] = rate
        res["db_ok"] = (i == t) and (q <= s)
        return res

    def fn_check_tel(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["calls_n"], 1, 100000)
        f = u.int_in(d["flagged"], 0, 100000)
        d0 = u.int_in(d["dur_min"], 1, 500000)
        r = u.int_in(d["rev_n"], 0, 100000)
        if any(v is None for v in (c, f, d0, r)) or f > c or r > c:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * f, c)
        per = rhe(d0, c)
        out = {"task_id": tid, "status": "valid"}
        out["flag_bps"] = rate
        out["avg_min"] = per
        out["all_rev"] = c == r
        return out

    def fn_check_ivl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["claims_n"], 1, 5000)
        k = u.int_in(d["corrob"], 0, 5000)
        s = u.int_in(d["src_cnt"], 1, 200)
        f = u.int_in(d["conf_cnt"], 0, 5000)
        if any(v is None for v in (c, k, s, f)) or k > c:
            return u.inv(tid, "bad_input")
        gap = c - k
        rate = rhe(10000 * k, c)
        res = {"task_id": tid, "status": "valid"}
        res["uncorrob"] = gap
        res["corrob_bps"] = rate
        res["intel_ok"] = (k == c) and (f == 0) and (s >= 2)
        return res

    def fn_check_lng(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["segs_n"], 1, 50000)
        t = u.int_in(d["trans_n"], 0, 50000)
        u0 = u.int_in(d["uncert"], 0, 50000)
        l = u.int_in(d["langs_n"], 1, 50)
        if any(v is None for v in (s, t, u0, l)) or t > s or u0 > t:
            return u.inv(tid, "bad_input")
        left = s - t
        rate = rhe(10000 * t, s)
        out = {"task_id": tid, "status": "valid"}
        out["rem_segs"] = left
        out["trans_bps"] = rate
        out["clear_ok"] = (t == s) and (u0 == 0)
        return out

    def fn_check_lsr(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            if 2 * b > q or (2 * b == q and (a & 1)):
                a += 1
            return sg * a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_k"], 1, 10000000)
        c = u.int_in(d["curr_k"], 0, 10000000)
        t = u.int_in(d["tgt_bps"], 100, 9000)
        n = u.int_in(d["ctrl_n"], 1, 500)
        if any(v is None for v in (b, c, t, n)):
            return u.inv(tid, "bad_input")
        diff = b - c
        bps = rhe(10000 * diff, b)
        res = {"task_id": tid, "status": "valid"}
        res["saved_k"] = diff
        res["red_bps"] = bps
        res["goal_met"] = not (bps < t)
        return res

    CHECK_FNS = {
        "onet-17544-design-use-maintain-databases-software": fn_check_dbm,
        "onet-17546-evaluate-records-communications-telephone-calls": fn_check_tel,
        "onet-17555-validate-known-intelligence-data-sources": fn_check_ivl,
        "onet-17559-study-communication-code-languages-foreign": fn_check_lng,
        "onet-17560-implement-monitor-reduce-property-financial": fn_check_lsr,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "str_aud": "onet-17563-conduct-store-audits-identify-problem",
        "sec_doc": "onet-17567-maintain-documentation-reports-security-incidents",
        "sop_cmp": "onet-17568-monitor-compliance-standard-operating-loss",
        "inv_rpt": "onet-17570-prepare-written-reports-investigations",
        "emp_bgk": "onet-17576-conduct-employee-background-investigations-review",
    }

    def fn_check_sta(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["checks"], 1, 5000)
        p = u.int_in(d["passed"], 0, 5000)
        k = u.int_in(d["crit_n"], 0, 500)
        s = u.int_in(d["stores"], 1, 2000)
        if any(v is None for v in (c, p, k, s)) or p > c:
            return u.inv(tid, "bad_input")
        bad = c - p
        rate = rhe(10000 * p, c)
        res = {"task_id": tid, "status": "valid"}
        res["failed_n"] = bad
        res["pass_bps"] = rate
        res["audit_ok"] = (rate >= 9000) and (k == 0)
        return res

    def fn_check_sdc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inc_n"], 1, 10000)
        c = u.int_in(d["closed"], 0, 10000)
        h = u.int_in(d["hrs_sum"], 1, 500000)
        s = u.int_in(d["sla_hr"], 1, 720)
        if any(v is None for v in (i, c, h, s)) or c > i:
            return u.inv(tid, "bad_input")
        rem = i - c
        mean = rhe(h, i)
        out = {"task_id": tid, "status": "valid"}
        out["open_inc"] = rem
        out["avg_hr"] = mean
        out["sla_ok"] = (mean <= s) and (c == i)
        return out

    def fn_check_sop(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rules_n"], 1, 5000)
        m = u.int_in(d["met_n"], 0, 5000)
        w = u.int_in(d["waiv_n"], 0, 500)
        s = u.int_in(d["sites_n"], 1, 1000)
        if any(v is None for v in (r, m, w, s)) or m > r:
            return u.inv(tid, "bad_input")
        miss_r = r - m
        rate = rhe(10000 * m, r)
        res = {"task_id": tid, "status": "valid"}
        res["gap_cnt"] = miss_r
        res["comp_bps"] = rate
        res["sop_ok"] = (rate >= 9500) and (w <= 2)
        return res

    def fn_check_ivr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_n"], 1, 5000)
        s = u.int_in(d["signed"], 0, 5000)
        d0 = u.int_in(d["days_el"], 0, 365)
        l = u.int_in(d["lim_d"], 1, 365)
        if any(v is None for v in (f, s, d0, l)) or s > f:
            return u.inv(tid, "bad_input")
        rem = f - s
        rate = rhe(10000 * s, f)
        out = {"task_id": tid, "status": "valid"}
        out["unsigned"] = rem
        out["sign_bps"] = rate
        out["on_sched"] = (s == f) and (d0 <= l)
        return out

    def fn_check_ebg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cands_n"], 1, 10000)
        k = u.int_in(d["cleared"], 0, 10000)
        a = u.int_in(d["adverse"], 0, 10000)
        t = u.int_in(d["tat_d"], 1, 180)
        if any(v is None for v in (c, k, a, t)) or k + a > c:
            return u.inv(tid, "bad_input")
        rem = c - (k + a)
        rate = rhe(10000 * k, c)
        res = {"task_id": tid, "status": "valid"}
        res["pend_cnt"] = rem
        res["clear_bps"] = rate
        res["tat_ok"] = (t <= 10) and (rem == 0)
        return res

    CHECK_FNS = {
        "onet-17563-conduct-store-audits-identify-problem": fn_check_sta,
        "onet-17567-maintain-documentation-reports-security-incidents": fn_check_sdc,
        "onet-17568-monitor-compliance-standard-operating-loss": fn_check_sop,
        "onet-17570-prepare-written-reports-investigations": fn_check_ivr,
        "onet-17576-conduct-employee-background-investigations-review": fn_check_ebg,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Foreign court judgment enforcement packet to Hague Apostille & UFCMJRA": "leg-ufcmjra-apostille-checklist",
  "Intent-to-Use 1(b) trademark NOA dates + extension log to 36m max .ics": "leg-uspto-sou-extension-cap",
  "WIPO ST.26 biosequence listing XML header vs patent spec to parity lint": "leg-uspto-st26-xml-header-qa",
  "Third-party TM application watch + prior-use dossier to 30d post-pub": "leg-uspto-tm-letter-protest",
  "Webpage trademark specimen metadata JSON to TMEP 904.03(i) validity QA": "leg-uspto-tmep904-specimen-qa",
  "TTAB Opposition/Cancellation institution date to Rule 2.120 trial .ics": "leg-uspto-ttab-trial-schedule",
  "VA rating decision percentages + decision dates to combined math & 1yr": "leg-va-ama-appeal-rating-calc",
  "SEC XBRL instance + _cal.xml linkbase to parent-child arithmetic check": "leg-xbrl-calc-linkbase-verify",
  "Write reports or case summaries to document investigations": "onet-13095-write-reports-case-summaries-document",
  "Record information, such as prisoner identification, charges, and incidents of inmate disturbance": "onet-15255-record-prisoner-identification-charges-incidents",
  "Design, use, or maintain databases and software applications": "onet-17544-design-use-maintain-databases-software",
  "Evaluate records of communications": "onet-17546-evaluate-records-communications-telephone-calls",
  "Validate known intelligence with data from other sources": "onet-17555-validate-known-intelligence-data-sources",
  "Study communication code languages or foreign languages to translate intelligence": "onet-17559-study-communication-code-languages-foreign",
  "Implement or monitor processes to reduce property or financial losses": "onet-17560-implement-monitor-reduce-property-financial",
  "Conduct store audits to identify problem areas or procedural deficiencies": "onet-17563-conduct-store-audits-identify-problem",
  "Maintain documentation or reports on security-related incidents or investigations": "onet-17567-maintain-documentation-reports-security-incidents",
  "Monitor compliance with standard operating procedures for loss prevention, physical security, or risk management": "onet-17568-monitor-compliance-standard-operating-loss",
  "Prepare written reports on investigations": "onet-17570-prepare-written-reports-investigations",
  "Conduct employee background investigations and review reports with operational or human resources managers": "onet-17576-conduct-employee-background-investigations-review"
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
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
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
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
