#!/usr/bin/env python3
"""Deterministic renderer for leg-ufcmjra-apostille-checklist."""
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
import sys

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

    def fn_render_ufc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["docs_req"], 1, 100)
        do = u.int_in(d["docs_ok"], 0, 100)
        sc = u.int_in(d["seal_cnt"], 0, 100)
        ad = u.int_in(d["age_days"], 0, 3650)
        if None in (dr, do, sc, ad) or do > dr:
            return u.inv(tid, "bad_input")
        ms = dr - do
        cb = u.div_he(do * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_docs": ms,
            "comp_bps": cb,
            "packet_ok": ms == 0 and sc >= 1 and ad <= 180,
        }

    def fn_render_sou(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sn = u.str_id(d["serial_no"], 16)
        noa = u.parse_date(d["noa_date"])
        ext_raw = d["ext_dates"]
        cl = u.int_in(d["classes"], 1, 45)
        fc = u.int_in(d["fee_cls"], 50, 2000)
        if sn is None or not u.digits(sn) or len(sn) != 8 or noa is None or type(ext_raw) is not str or None in (cl, fc):
            return u.inv(tid, "bad_input")
        if not ext_raw.isascii() or "\n" in ext_raw or "\r" in ext_raw:
            return u.inv(tid, "bad_input")
        def add_m(dt, mos):
            tot = (dt.year * 12 + (dt.month - 1)) + mos
            ny, nm = tot // 12, (tot % 12) + 1
            nd = min(dt.day, calendar.monthrange(ny, nm)[1])
            return date(ny, nm, nd)
        ext_list = [x.strip() for x in ext_raw.strip().split(";") if x.strip()]
        if len(ext_list) > 5:
            return u.inv(tid, "bad_input")
        prev = noa
        for i, ds in enumerate(ext_list):
            ed = u.parse_date(ds)
            due = add_m(noa, 6 * (i + 1))
            if ed is None or ed < prev or ed > due:
                return u.inv(tid, "bad_input")
            prev = ed
        ext_used = len(ext_list)
        ext_left = 5 - ext_used
        max_date = add_m(noa, 36)
        next_due = add_m(noa, 6 * (ext_used + 1)) if ext_used < 5 else max_date
        ics = (
            "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//P90//USPTO-SOU//EN\n"
            f"BEGIN:VEVENT\nUID:sou-{sn}\nDTSTART;VALUE=DATE:{next_due.strftime('%Y%m%d')}\n"
            f"SUMMARY:USPTO SOU Due {sn}\nEND:VEVENT\nEND:VCALENDAR"
        )
        res = {
            "task_id": tid,
            "status": "valid",
            "ext_used": ext_used,
            "ext_left": ext_left,
            "next_due": next_due.isoformat(),
            "max_36m_date": max_date.isoformat(),
            "fee_usd": cl * fc,
            "can_ext": ext_left > 0,
            "ics_text": ics,
        }
        return res

    def fn_render_s26(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["st26_xml"]
        s_seqs = u.int_in(d["spec_seqs"], 1, 10000)
        s_ref = u.str_id(d["spec_ref"], 40)
        if s_seqs is None or s_ref is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (s.startswith("<ST26SequenceListing") and s.endswith("</ST26SequenceListing>")):
            return u.inv(tid, "bad_xml")
        gt = s.find(">")
        if gt == -1:
            return u.inv(tid, "bad_xml")
        hdr = s[1:gt]
        dtd = ""
        if "dtdVersion='" in hdr:
            a = hdr.find("dtdVersion='") + 12
            b = hdr.find("'", a)
            if b != -1:
                dtd = hdr[a:b]
        elif 'dtdVersion="' in hdr:
            a = hdr.find('dtdVersion="') + 12
            b = hdr.find('"', a)
            if b != -1:
                dtd = hdr[a:b]
        def extract_tag(tag):
            op, cl = f"<{tag}>", f"</{tag}>"
            p1 = s.find(op)
            if p1 == -1:
                return None
            p2 = s.find(cl, p1 + len(op))
            if p2 == -1:
                return None
            return s[p1 + len(op):p2].strip()
        ref_v = extract_tag("ApplicantFileReference")
        tot_s = extract_tag("SequenceTotalQuantity")
        if ref_v is None or tot_s is None or not u.digits(tot_s):
            return u.inv(tid, "bad_xml")
        decl_tot = int(tot_s)
        seq_ids = []
        pos = 0
        while True:
            idx = s.find("<SequenceData", pos)
            if idx == -1:
                break
            end = s.find(">", idx)
            if end == -1:
                return u.inv(tid, "bad_xml")
            seg = s[idx:end]
            val = ""
            for q in ("'", '"'):
                key = f"sequenceIDNumber={q}"
                ki = seg.find(key)
                if ki != -1:
                    kj = seg.find(q, ki + len(key))
                    if kj != -1:
                        val = seg[ki + len(key):kj]
            if not u.digits(val):
                return u.inv(tid, "bad_xml")
            seq_ids.append(int(val))
            pos = end + 1
        dtd_ok = dtd in ("V1_3", "V1_4")
        ref_ok = ref_v == s_ref
        ids_ok = seq_ids == list(range(1, len(seq_ids) + 1)) and len(seq_ids) == decl_tot
        seq_diff = abs(len(seq_ids) - s_seqs)
        res = {
            "task_id": tid,
            "status": "valid",
            "xml_seqs": len(seq_ids),
            "declared_total": decl_tot,
            "seq_diff": seq_diff,
            "dtd_ok": dtd_ok,
            "ref_match": ref_ok,
            "ids_contiguous": ids_ok,
            "parity_ok": dtd_ok and ref_ok and ids_ok and seq_diff == 0,
        }
        return res

    def fn_render_lpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pd = u.int_in(d["post_days"], 0, 365)
        ec = u.int_in(d["evid_cnt"], 0, 500)
        py = u.int_in(d["prior_yr"], 1950, 2026)
        ay = u.int_in(d["app_yr"], 1950, 2026)
        if None in (pd, ec, py, ay):
            return u.inv(tid, "bad_input")
        dl = max(0, 30 - pd)
        lead = ay - py
        return {
            "task_id": tid,
            "status": "valid",
            "days_left": dl,
            "prior_lead": lead,
            "protest_ok": pd <= 30 and lead > 0 and ec >= 3,
        }

    def fn_render_t94(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ul = u.int_in(d["url_len"], 5, 500)
        cd = u.int_in(d["cap_days"], 0, 1000)
        co = u.int_in(d["cart_ok"], 0, 100)
        mo = u.int_in(d["marks_ok"], 0, 100)
        if None in (ul, cd, co, mo):
            return u.inv(tid, "bad_input")
        sc = co + mo
        return {
            "task_id": tid,
            "status": "valid",
            "proof_pts": sc,
            "fresh_cap": cd <= 90,
            "spec_ok": cd <= 90 and co >= 1 and mo >= 1,
        }

    RENDER_FNS = {
        "leg-ufcmjra-apostille-checklist": fn_render_ufc,
        "leg-uspto-sou-extension-cap": fn_render_sou,
        "leg-uspto-st26-xml-header-qa": fn_render_s26,
        "leg-uspto-tm-letter-protest": fn_render_lpr,
        "leg-uspto-tmep904-specimen-qa": fn_render_t94,
    }
    return RENDER_FNS


def _init_b1():
    from datetime import timedelta

    ROUTES = {
        "ttb_sch": "leg-uspto-ttab-trial-schedule",
        "va_ama": "leg-va-ama-appeal-rating-calc",
        "xbr_cal": "leg-xbrl-calc-linkbase-verify",
        "cas_rpt": "onet-13095-write-reports-case-summaries-document",
        "inm_log": "onet-15255-record-prisoner-identification-charges-incidents",
    }

    def fn_render_ttb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pno = u.str_id(d["proceeding_no"], 16)
        inst = u.parse_date(d["inst_date"])
        ext = u.int_in(d["ext_days"], 0, 365)
        if pno is None or not u.digits(pno) or len(pno) != 8 or inst is None or ext is None:
            return u.inv(tid, "bad_input")
        ans = inst + timedelta(days=40)
        dopen = inst + timedelta(days=70)
        dclose = inst + timedelta(days=250 + ext)
        ptrial = inst + timedelta(days=340 + ext)
        dtrial = inst + timedelta(days=400 + ext)
        ics = (
            "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//P90//TTAB//EN\n"
            f"BEGIN:VEVENT\nUID:ttab-{pno}-ans\nDTSTART;VALUE=DATE:{ans.strftime('%Y%m%d')}\nSUMMARY:Answer Due {pno}\nEND:VEVENT\n"
            f"BEGIN:VEVENT\nUID:ttab-{pno}-disc\nDTSTART;VALUE=DATE:{dclose.strftime('%Y%m%d')}\nSUMMARY:Discovery Closes {pno}\nEND:VEVENT\n"
            f"BEGIN:VEVENT\nUID:ttab-{pno}-ptrial\nDTSTART;VALUE=DATE:{ptrial.strftime('%Y%m%d')}\nSUMMARY:Plaintiff Trial Ends {pno}\nEND:VEVENT\n"
            "END:VCALENDAR"
        )
        res = {
            "task_id": tid,
            "status": "valid",
            "answer_due": ans.isoformat(),
            "discovery_opens": dopen.isoformat(),
            "discovery_closes": dclose.isoformat(),
            "plaintiff_trial_ends": ptrial.isoformat(),
            "defendant_trial_ends": dtrial.isoformat(),
            "ics_text": ics,
        }
        return res

    def fn_render_vaa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        p1 = u.int_in(d["r1_pct"], 10, 90)
        p2 = u.int_in(d["r2_pct"], 10, 90)
        ed = u.int_in(d["elap_d"], 0, 1000)
        dn = u.int_in(d["depend_n"], 0, 20)
        if None in (p1, p2, ed, dn):
            return u.inv(tid, "bad_input")
        hi, lo = (p1, p2) if p1 >= p2 else (p2, p1)
        raw = hi + ((100 - hi) * lo + 50) // 100
        rnd = ((raw + 5) // 10) * 10
        return {
            "task_id": tid,
            "status": "valid",
            "raw_pct": raw,
            "comb_pct": rnd,
            "ama_ok": ed <= 365,
        }

    def fn_render_xbr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        fxml = d["facts_xml"]
        carcs = d["cal_arcs"]
        tol = u.int_in(d["tol"], 0, 1000)
        if tol is None or type(fxml) is not str or type(carcs) is not str:
            return u.inv(tid, "bad_input")
        for s in (fxml, carcs):
            if not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        facts = {}
        i, n = 0, len(fxml)
        while i < n:
            while i < n and fxml[i] == " ":
                i += 1
            if i >= n:
                break
            if fxml[i] != "<":
                return u.inv(tid, "bad_xml")
            gt = fxml.find(">", i)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            tag = fxml[i + 1:gt].strip()
            if not tag or "/" in tag or " " in tag:
                return u.inv(tid, "bad_xml")
            close = f"</{tag}>"
            ci = fxml.find(close, gt + 1)
            if ci == -1:
                return u.inv(tid, "bad_xml")
            vtxt = fxml[gt + 1:ci].strip()
            neg = vtxt.startswith("-")
            body = vtxt[1:] if neg else vtxt
            if not u.digits(body):
                return u.inv(tid, "bad_xml")
            facts[tag] = -int(body) if neg else int(body)
            i = ci + len(close)
        if not facts:
            return u.inv(tid, "bad_xml")
        arcs = [x.strip() for x in carcs.strip().split(";") if x.strip()]
        if not (1 <= len(arcs) <= 30):
            return u.inv(tid, "bad_input")
        by_parent = {}
        for a in arcs:
            ps = [x.strip() for x in a.split("|")]
            if len(ps) != 3 or ps[2] not in ("1", "-1"):
                return u.inv(tid, "bad_input")
            par, ch, wt = ps[0], ps[1], int(ps[2])
            if par not in facts or ch not in facts:
                return u.inv(tid, "bad_input")
            by_parent.setdefault(par, []).append((ch, wt))
        mismatches = 0
        max_diff = 0
        for par, items in by_parent.items():
            csum = sum(facts[ch] * wt for ch, wt in items)
            diff = abs(facts[par] - csum)
            if diff > max_diff:
                max_diff = diff
            if diff > tol:
                mismatches += 1
        res = {
            "task_id": tid,
            "status": "valid",
            "facts_n": len(facts),
            "parents_n": len(by_parent),
            "mismatch_n": mismatches,
            "max_diff": max_diff,
            "calc_ok": mismatches == 0,
        }
        return res

    def fn_render_crp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases_n"], 1, 5000)
        dn = u.int_in(d["done_n"], 0, 5000)
        pg = u.int_in(d["pages_n"], 1, 50000)
        re = u.int_in(d["rev_err"], 0, 1000)
        if None in (cs, dn, pg, re) or dn > cs:
            return u.inv(tid, "bad_input")
        op = cs - dn
        cb = u.div_he(dn * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cases": op,
            "done_bps": cb,
            "doc_ok": op == 0 and re == 0,
        }

    def fn_render_inm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        im = u.int_in(d["inmates"], 1, 10000)
        io = u.int_in(d["id_ok"], 0, 10000)
        ch = u.int_in(d["charges"], 0, 50000)
        ic = u.int_in(d["inc_cnt"], 0, 5000)
        if None in (im, io, ch, ic) or io > im:
            return u.inv(tid, "bad_input")
        ms = im - io
        ib = u.div_he(io * 10000, im)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_id": ms,
            "id_bps": ib,
            "log_clean": ms == 0 and ic == 0,
        }

    RENDER_FNS = {
        "leg-uspto-ttab-trial-schedule": fn_render_ttb,
        "leg-va-ama-appeal-rating-calc": fn_render_vaa,
        "leg-xbrl-calc-linkbase-verify": fn_render_xbr,
        "onet-13095-write-reports-case-summaries-document": fn_render_crp,
        "onet-15255-record-prisoner-identification-charges-incidents": fn_render_inm,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "db_mnt": "onet-17544-design-use-maintain-databases-software",
        "tel_evl": "onet-17546-evaluate-records-communications-telephone-calls",
        "int_val": "onet-17555-validate-known-intelligence-data-sources",
        "lng_trn": "onet-17559-study-communication-code-languages-foreign",
        "los_red": "onet-17560-implement-monitor-reduce-property-financial",
    }

    def fn_render_dbm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tables_n"], 1, 5000)
        ix = u.int_in(d["idx_ok"], 0, 5000)
        qm = u.int_in(d["q_ms"], 1, 60000)
        sm = u.int_in(d["sla_ms"], 10, 60000)
        if None in (tb, ix, qm, sm) or ix > tb:
            return u.inv(tid, "bad_input")
        mi = tb - ix
        ib = u.div_he(ix * 10000, tb)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_idx": mi,
            "idx_bps": ib,
            "db_ok": mi == 0 and qm <= sm,
        }

    def fn_render_tel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["calls_n"], 1, 100000)
        fl = u.int_in(d["flagged"], 0, 100000)
        dm = u.int_in(d["dur_min"], 1, 500000)
        rv = u.int_in(d["rev_n"], 0, 100000)
        if None in (cn, fl, dm, rv) or fl > cn or rv > cn:
            return u.inv(tid, "bad_input")
        fb = u.div_he(fl * 10000, cn)
        avg = u.div_he(dm, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "flag_bps": fb,
            "avg_min": avg,
            "all_rev": rv == cn,
        }

    def fn_render_ivl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["claims_n"], 1, 5000)
        cr = u.int_in(d["corrob"], 0, 5000)
        sc = u.int_in(d["src_cnt"], 1, 200)
        cf = u.int_in(d["conf_cnt"], 0, 5000)
        if None in (cn, cr, sc, cf) or cr > cn:
            return u.inv(tid, "bad_input")
        unv = cn - cr
        cb = u.div_he(cr * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "uncorrob": unv,
            "corrob_bps": cb,
            "intel_ok": unv == 0 and cf == 0 and sc >= 2,
        }

    def fn_render_lng(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["segs_n"], 1, 50000)
        tn = u.int_in(d["trans_n"], 0, 50000)
        un = u.int_in(d["uncert"], 0, 50000)
        ln = u.int_in(d["langs_n"], 1, 50)
        if None in (sn, tn, un, ln) or tn > sn or un > tn:
            return u.inv(tid, "bad_input")
        rem = sn - tn
        tb = u.div_he(tn * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_segs": rem,
            "trans_bps": tb,
            "clear_ok": rem == 0 and un == 0,
        }

    def fn_render_lsr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["base_k"], 1, 10000000)
        ck = u.int_in(d["curr_k"], 0, 10000000)
        tb = u.int_in(d["tgt_bps"], 100, 9000)
        cn = u.int_in(d["ctrl_n"], 1, 500)
        if None in (bk, ck, tb, cn):
            return u.inv(tid, "bad_input")
        sav = bk - ck
        rb = u.div_he(sav * 10000, bk)
        return {
            "task_id": tid,
            "status": "valid",
            "saved_k": sav,
            "red_bps": rb,
            "goal_met": rb >= tb,
        }

    RENDER_FNS = {
        "onet-17544-design-use-maintain-databases-software": fn_render_dbm,
        "onet-17546-evaluate-records-communications-telephone-calls": fn_render_tel,
        "onet-17555-validate-known-intelligence-data-sources": fn_render_ivl,
        "onet-17559-study-communication-code-languages-foreign": fn_render_lng,
        "onet-17560-implement-monitor-reduce-property-financial": fn_render_lsr,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "str_aud": "onet-17563-conduct-store-audits-identify-problem",
        "sec_doc": "onet-17567-maintain-documentation-reports-security-incidents",
        "sop_cmp": "onet-17568-monitor-compliance-standard-operating-loss",
        "inv_rpt": "onet-17570-prepare-written-reports-investigations",
        "emp_bgk": "onet-17576-conduct-employee-background-investigations-review",
    }

    def fn_render_sta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["checks"], 1, 5000)
        ps = u.int_in(d["passed"], 0, 5000)
        cr = u.int_in(d["crit_n"], 0, 500)
        st = u.int_in(d["stores"], 1, 2000)
        if None in (ch, ps, cr, st) or ps > ch:
            return u.inv(tid, "bad_input")
        fl = ch - ps
        pb = u.div_he(ps * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_n": fl,
            "pass_bps": pb,
            "audit_ok": pb >= 9000 and cr == 0,
        }

    def fn_render_sdc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        in0 = u.int_in(d["inc_n"], 1, 10000)
        cl = u.int_in(d["closed"], 0, 10000)
        hs = u.int_in(d["hrs_sum"], 1, 500000)
        sh = u.int_in(d["sla_hr"], 1, 720)
        if None in (in0, cl, hs, sh) or cl > in0:
            return u.inv(tid, "bad_input")
        op = in0 - cl
        avg = u.div_he(hs, in0)
        return {
            "task_id": tid,
            "status": "valid",
            "open_inc": op,
            "avg_hr": avg,
            "sla_ok": avg <= sh and op == 0,
        }

    def fn_render_sop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rules_n"], 1, 5000)
        mn = u.int_in(d["met_n"], 0, 5000)
        wn = u.int_in(d["waiv_n"], 0, 500)
        sn = u.int_in(d["sites_n"], 1, 1000)
        if None in (rn, mn, wn, sn) or mn > rn:
            return u.inv(tid, "bad_input")
        gap = rn - mn
        cb = u.div_he(mn * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_cnt": gap,
            "comp_bps": cb,
            "sop_ok": cb >= 9500 and wn <= 2,
        }

    def fn_render_ivr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["files_n"], 1, 5000)
        sg = u.int_in(d["signed"], 0, 5000)
        de = u.int_in(d["days_el"], 0, 365)
        ld = u.int_in(d["lim_d"], 1, 365)
        if None in (fn, sg, de, ld) or sg > fn:
            return u.inv(tid, "bad_input")
        pd = fn - sg
        sb = u.div_he(sg * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": pd,
            "sign_bps": sb,
            "on_sched": pd == 0 and de <= ld,
        }

    def fn_render_ebg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cands_n"], 1, 10000)
        cl = u.int_in(d["cleared"], 0, 10000)
        av = u.int_in(d["adverse"], 0, 10000)
        td = u.int_in(d["tat_d"], 1, 180)
        if None in (cn, cl, av, td) or cl + av > cn:
            return u.inv(tid, "bad_input")
        pd = cn - cl - av
        cb = u.div_he(cl * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_cnt": pd,
            "clear_bps": cb,
            "tat_ok": td <= 10 and pd == 0,
        }

    RENDER_FNS = {
        "onet-17563-conduct-store-audits-identify-problem": fn_render_sta,
        "onet-17567-maintain-documentation-reports-security-incidents": fn_render_sdc,
        "onet-17568-monitor-compliance-standard-operating-loss": fn_render_sop,
        "onet-17570-prepare-written-reports-investigations": fn_render_ivr,
        "onet-17576-conduct-employee-background-investigations-review": fn_render_ebg,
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
