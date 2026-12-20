#!/usr/bin/env python3
"""Clean-room independent verifier for onet-11271-compile-data-records-prepare-periodic."""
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
  "onet-11271-compile-data-records-prepare-periodic": "onet-11271-compile-data-records-prepare-periodic",
  "onet-11273-read-incoming-correspondence-ascertain-nature": "onet-11273-read-incoming-correspondence-ascertain-nature",
  "onet-11275-review-correspondence-format-typographical-accura": "onet-11275-review-correspondence-format-typographical-accura",
  "onet-11276-maintain-files-control-records-show": "onet-11276-maintain-files-control-records-show",
  "onet-11278-complete-form-letters-response-requests": "onet-11278-complete-form-letters-response-requests",
  "onet-11279-route-correspondence-departments-reply": "onet-11279-route-correspondence-departments-reply",
  "onet-11283-compute-costs-records-furnished-requesters": "onet-11283-compute-costs-records-furnished-requesters",
  "onet-11290-compile-data-pertinent-manufacture-special": "onet-11290-compile-data-pertinent-manufacture-special",
  "onet-2479-sort-file-correspondence-perform-miscellaneous": "onet-2479-sort-file-correspondence-perform-miscellaneous",
  "onet-2548-prepare-invitation-bid-forms-mail": "onet-2548-prepare-invitation-bid-forms-mail",
  "onet-2558-process-transactions-term-deposits-retirement": "onet-2558-process-transactions-term-deposits-retirement",
  "onet-2776-prepare-responses-correspondence-containing-routin": "onet-2776-prepare-responses-correspondence-containing-routin",
  "onet-750-transmit-documents-customers-computer-mail": "onet-750-transmit-documents-customers-computer-mail",
  "onet-758-process-prepare-memos-correspondence-travel": "onet-758-process-prepare-memos-correspondence-travel",
  "onet-776-compile-record-medical-charts-reports": "onet-776-compile-record-medical-charts-reports",
  "onet-781-maintain-medical-records-technical-library": "onet-781-maintain-medical-records-technical-library",
  "onet-783-transmit-correspondence-medical-records-mail": "onet-783-transmit-correspondence-medical-records-mail",
  "onet-789-prepare-correspondence-assist-physicians-medical": "onet-789-prepare-correspondence-assist-physicians-medical",
  "onet-9716-research-compile-prepare-reports-manuals": "onet-9716-research-compile-prepare-reports-manuals",
  "ops-email-attachment-type-risk": "ops-email-attachment-type-risk"
}
REQ_FIELDS = {
  "onet-11271-compile-data-records-prepare-periodic": [
    "records",
    "compiled",
    "errors_n"
  ],
  "onet-11273-read-incoming-correspondence-ascertain-nature": [
    "letters",
    "triaged",
    "urgent_n"
  ],
  "onet-11275-review-correspondence-format-typographical-accura": [
    "drafts",
    "clean_d",
    "typo_hits"
  ],
  "onet-11276-maintain-files-control-records-show": [
    "entries",
    "logged",
    "unclosed"
  ],
  "onet-11278-complete-form-letters-response-requests": [
    "requests",
    "sent_ltr",
    "sla_miss"
  ],
  "onet-11279-route-correspondence-departments-reply": [
    "items",
    "routed",
    "misrouted"
  ],
  "onet-11283-compute-costs-records-furnished-requesters": [
    "pages",
    "cts_page",
    "post_cts"
  ],
  "onet-11290-compile-data-pertinent-manufacture-special": [
    "specs",
    "verified",
    "tol_gaps"
  ],
  "onet-2479-sort-file-correspondence-perform-miscellaneous": [
    "docs",
    "filed_ok",
    "misfiled"
  ],
  "onet-2548-prepare-invitation-bid-forms-mail": [
    "vendors",
    "mailed",
    "bounced"
  ],
  "onet-2558-process-transactions-term-deposits-retirement": [
    "tx_cnt",
    "settled",
    "held_aml"
  ],
  "onet-2776-prepare-responses-correspondence-containing-routin": [
    "inquiries",
    "replied",
    "escalated"
  ],
  "onet-750-transmit-documents-customers-computer-mail": [
    "docs",
    "acked_ok",
    "failed_tx"
  ],
  "onet-758-process-prepare-memos-correspondence-travel": [
    "vouchers",
    "approved",
    "rec_miss"
  ],
  "onet-776-compile-record-medical-charts-reports": [
    "charts",
    "signed_ok",
    "defic_cnt"
  ],
  "onet-781-maintain-medical-records-technical-library": [
    "files",
    "indexed",
    "expired"
  ],
  "onet-783-transmit-correspondence-medical-records-mail": [
    "packets",
    "encrypted",
    "consented"
  ],
  "onet-789-prepare-correspondence-assist-physicians-medical": [
    "drafts",
    "reviewed",
    "cite_ok"
  ],
  "onet-9716-research-compile-prepare-reports-manuals": [
    "sections",
    "complete",
    "qa_issues"
  ],
  "ops-email-attachment-type-risk": [
    "mime_manifest"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-11271-compile-data-records-prepare-periodic": [
    "compiled",
    "errors_n",
    "records"
  ],
  "onet-11273-read-incoming-correspondence-ascertain-nature": [
    "letters",
    "triaged",
    "urgent_n"
  ],
  "onet-11275-review-correspondence-format-typographical-accura": [
    "clean_d",
    "drafts",
    "typo_hits"
  ],
  "onet-11276-maintain-files-control-records-show": [
    "entries",
    "logged",
    "unclosed"
  ],
  "onet-11278-complete-form-letters-response-requests": [
    "requests",
    "sent_ltr",
    "sla_miss"
  ],
  "onet-11279-route-correspondence-departments-reply": [
    "items",
    "misrouted",
    "routed"
  ],
  "onet-11283-compute-costs-records-furnished-requesters": [
    "cts_page",
    "pages",
    "post_cts"
  ],
  "onet-11290-compile-data-pertinent-manufacture-special": [
    "specs",
    "tol_gaps",
    "verified"
  ],
  "onet-2479-sort-file-correspondence-perform-miscellaneous": [
    "docs",
    "filed_ok",
    "misfiled"
  ],
  "onet-2548-prepare-invitation-bid-forms-mail": [
    "bounced",
    "mailed",
    "vendors"
  ],
  "onet-2558-process-transactions-term-deposits-retirement": [
    "held_aml",
    "settled",
    "tx_cnt"
  ],
  "onet-2776-prepare-responses-correspondence-containing-routin": [
    "escalated",
    "inquiries",
    "replied"
  ],
  "onet-750-transmit-documents-customers-computer-mail": [
    "acked_ok",
    "docs",
    "failed_tx"
  ],
  "onet-758-process-prepare-memos-correspondence-travel": [
    "approved",
    "rec_miss",
    "vouchers"
  ],
  "onet-776-compile-record-medical-charts-reports": [
    "charts",
    "defic_cnt",
    "signed_ok"
  ],
  "onet-781-maintain-medical-records-technical-library": [
    "expired",
    "files",
    "indexed"
  ],
  "onet-783-transmit-correspondence-medical-records-mail": [
    "consented",
    "encrypted",
    "packets"
  ],
  "onet-789-prepare-correspondence-assist-physicians-medical": [
    "cite_ok",
    "drafts",
    "reviewed"
  ],
  "onet-9716-research-compile-prepare-reports-manuals": [
    "complete",
    "qa_issues",
    "sections"
  ],
  "ops-email-attachment-type-risk": [
    "mime_manifest"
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
    ROUTES = {
        "per_rpt": "onet-11271-compile-data-records-prepare-periodic",
        "in_corr": "onet-11273-read-incoming-correspondence-ascertain-nature",
        "typo_rev": "onet-11275-review-correspondence-format-typographical-accura",
        "ctrl_fil": "onet-11276-maintain-files-control-records-show",
        "form_ltr": "onet-11278-complete-form-letters-response-requests",
    }

    def fn_check_per_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["records"], 1, 100000)
        don = u.int_in(d["compiled"], 0, 100000)
        err = u.int_in(d["errors_n"], 0, 100000)
        if any(v is None for v in (tot, don, err)) or don > tot or err > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - don
        bps = rhe(don * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_records": gap,
            "compiled_bps": bps,
            "report_ready": (gap == 0) and (err == 0),
        }

    def fn_check_in_corr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["letters"], 1, 50000)
        tri = u.int_in(d["triaged"], 0, 50000)
        urg = u.int_in(d["urgent_n"], 0, 50000)
        if any(v is None for v in (tot, tri, urg)) or tri > tot or urg > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - tri
        bps = rhe(tri * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "untriaged_letters": rem,
            "triaged_bps": bps,
            "inbox_triaged": rem == 0,
        }

    def fn_check_typo_rev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["drafts"], 1, 50000)
        ok_d = u.int_in(d["clean_d"], 0, 50000)
        err = u.int_in(d["typo_hits"], 0, 100000)
        if any(v is None for v in (tot, ok_d, err)) or ok_d > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rew = tot - ok_d
        bps = rhe(ok_d * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "rework_drafts": rew,
            "clean_bps": bps,
            "proof_pass": (rew == 0) and (err == 0),
        }

    def fn_check_ctrl_fil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["entries"], 1, 100000)
        log = u.int_in(d["logged"], 0, 100000)
        opn = u.int_in(d["unclosed"], 0, 100000)
        if any(v is None for v in (tot, log, opn)) or log > tot or opn > log:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - log
        cls = log - opn
        bps = rhe(log * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_entries": gap,
            "closed_entries": cls,
            "logged_bps": bps,
            "control_clean": (gap == 0) and (opn == 0),
        }

    def fn_check_form_ltr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["requests"], 1, 50000)
        snt = u.int_in(d["sent_ltr"], 0, 50000)
        lat = u.int_in(d["sla_miss"], 0, 50000)
        if any(v is None for v in (tot, snt, lat)) or snt > tot or lat > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - snt
        bps = rhe(snt * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unsent_letters": rem,
            "sent_bps": bps,
            "queue_clear": (rem == 0) and (lat == 0),
        }

    CHECK_FNS = {
        "onet-11271-compile-data-records-prepare-periodic": fn_check_per_rpt,
        "onet-11273-read-incoming-correspondence-ascertain-nature": fn_check_in_corr,
        "onet-11275-review-correspondence-format-typographical-accura": fn_check_typo_rev,
        "onet-11276-maintain-files-control-records-show": fn_check_ctrl_fil,
        "onet-11278-complete-form-letters-response-requests": fn_check_form_ltr,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dept_rte": "onet-11279-route-correspondence-departments-reply",
        "rec_fee": "onet-11283-compute-costs-records-furnished-requesters",
        "spec_mfg": "onet-11290-compile-data-pertinent-manufacture-special",
        "sort_cor": "onet-2479-sort-file-correspondence-perform-miscellaneous",
        "bid_inv": "onet-2548-prepare-invitation-bid-forms-mail",
    }

    def fn_check_dept_rte(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["items"], 1, 50000)
        rtd = u.int_in(d["routed"], 0, 50000)
        mis = u.int_in(d["misrouted"], 0, 50000)
        if any(v is None for v in (tot, rtd, mis)) or rtd > tot or mis > rtd:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - rtd
        bps = rhe((rtd - mis) * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unrouted_items": rem,
            "accuracy_bps": bps,
            "routing_clean": (rem == 0) and (mis == 0),
        }

    def fn_check_rec_fee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["pages"], 1, 100000)
        rat = u.int_in(d["cts_page"], 1, 500)
        pst = u.int_in(d["post_cts"], 0, 50000)
        if any(v is None for v in (cnt, rat, pst)):
            return u.inv(tid, "bad_input")
        sub = cnt * rat
        due = sub + pst
        return {
            "task_id": tid,
            "status": "valid",
            "copy_cents": sub,
            "total_due_cents": due,
            "waive_eligible": due < 500,
        }

    def fn_check_spec_mfg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["specs"], 1, 10000)
        ok_s = u.int_in(d["verified"], 0, 10000)
        tol = u.int_in(d["tol_gaps"], 0, 10000)
        if any(v is None for v in (tot, ok_s, tol)) or ok_s > tot or tol > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - ok_s
        bps = rhe(ok_s * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_specs": rem,
            "verified_bps": bps,
            "shop_ready": (rem == 0) and (tol == 0),
        }

    def fn_check_sort_cor(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["docs"], 1, 100000)
        ok_f = u.int_in(d["filed_ok"], 0, 100000)
        mis = u.int_in(d["misfiled"], 0, 100000)
        if any(v is None for v in (tot, ok_f, mis)) or ok_f + mis > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (ok_f + mis)
        bps = rhe(ok_f * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled_docs": rem,
            "filed_bps": bps,
            "filing_clean": (rem == 0) and (mis == 0),
        }

    def fn_check_bid_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["vendors"], 1, 10000)
        snt = u.int_in(d["mailed"], 0, 10000)
        bnc = u.int_in(d["bounced"], 0, 10000)
        if any(v is None for v in (tot, snt, bnc)) or snt > tot or bnc > snt:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        dlv = snt - bnc
        bps = rhe(dlv * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "delivered_bids": dlv,
            "delivered_bps": bps,
            "quorum_met": (dlv >= 3) and (bnc == 0),
        }

    CHECK_FNS = {
        "onet-11279-route-correspondence-departments-reply": fn_check_dept_rte,
        "onet-11283-compute-costs-records-furnished-requesters": fn_check_rec_fee,
        "onet-11290-compile-data-pertinent-manufacture-special": fn_check_spec_mfg,
        "onet-2479-sort-file-correspondence-perform-miscellaneous": fn_check_sort_cor,
        "onet-2548-prepare-invitation-bid-forms-mail": fn_check_bid_inv,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "term_dep": "onet-2558-process-transactions-term-deposits-retirement",
        "rout_inq": "onet-2776-prepare-responses-correspondence-containing-routin",
        "doc_tx": "onet-750-transmit-documents-customers-computer-mail",
        "trv_vch": "onet-758-process-prepare-memos-correspondence-travel",
        "med_chrt": "onet-776-compile-record-medical-charts-reports",
    }

    def fn_check_term_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["tx_cnt"], 1, 100000)
        don = u.int_in(d["settled"], 0, 100000)
        hld = u.int_in(d["held_aml"], 0, 100000)
        if any(v is None for v in (tot, don, hld)) or don + hld > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (don + hld)
        bps = rhe(don * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_tx": rem,
            "settled_bps": bps,
            "batch_clear": (rem == 0) and (hld == 0),
        }

    def fn_check_rout_inq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["inquiries"], 1, 50000)
        ans = u.int_in(d["replied"], 0, 50000)
        esc = u.int_in(d["escalated"], 0, 50000)
        if any(v is None for v in (tot, ans, esc)) or ans + esc > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (ans + esc)
        bps = rhe(ans * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "open_inquiries": rem,
            "replied_bps": bps,
            "desk_clear": rem == 0,
        }

    def fn_check_doc_tx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["docs"], 1, 50000)
        ack = u.int_in(d["acked_ok"], 0, 50000)
        err = u.int_in(d["failed_tx"], 0, 50000)
        if any(v is None for v in (tot, ack, err)) or ack + err > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (ack + err)
        bps = rhe(ack * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "in_flight_docs": rem,
            "acked_bps": bps,
            "dispatch_ok": (rem == 0) and (err == 0),
        }

    def fn_check_trv_vch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["vouchers"], 1, 10000)
        ok_v = u.int_in(d["approved"], 0, 10000)
        mis = u.int_in(d["rec_miss"], 0, 10000)
        if any(v is None for v in (tot, ok_v, mis)) or ok_v + mis > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (ok_v + mis)
        bps = rhe(ok_v * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_vouchers": rem,
            "approved_bps": bps,
            "reimb_ready": (rem == 0) and (mis == 0),
        }

    def fn_check_med_chrt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["charts"], 1, 50000)
        sig = u.int_in(d["signed_ok"], 0, 50000)
        def_n = u.int_in(d["defic_cnt"], 0, 50000)
        if any(v is None for v in (tot, sig, def_n)) or sig > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - sig
        bps = rhe(sig * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_charts": rem,
            "signed_bps": bps,
            "charts_complete": (rem == 0) and (def_n == 0),
        }

    CHECK_FNS = {
        "onet-2558-process-transactions-term-deposits-retirement": fn_check_term_dep,
        "onet-2776-prepare-responses-correspondence-containing-routin": fn_check_rout_inq,
        "onet-750-transmit-documents-customers-computer-mail": fn_check_doc_tx,
        "onet-758-process-prepare-memos-correspondence-travel": fn_check_trv_vch,
        "onet-776-compile-record-medical-charts-reports": fn_check_med_chrt,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "med_lib": "onet-781-maintain-medical-records-technical-library",
        "med_tx": "onet-783-transmit-correspondence-medical-records-mail",
        "phys_ast": "onet-789-prepare-correspondence-assist-physicians-medical",
        "man_prep": "onet-9716-research-compile-prepare-reports-manuals",
        "mime_rsk": "ops-email-attachment-type-risk",
    }

    def fn_check_med_lib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["files"], 1, 100000)
        idx = u.int_in(d["indexed"], 0, 100000)
        exp = u.int_in(d["expired"], 0, 100000)
        if any(v is None for v in (tot, idx, exp)) or idx > tot or exp > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - idx
        bps = rhe(idx * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed_files": rem,
            "indexed_bps": bps,
            "library_current": (rem == 0) and (exp == 0),
        }

    def fn_check_med_tx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["packets"], 1, 50000)
        enc = u.int_in(d["encrypted"], 0, 50000)
        con = u.int_in(d["consented"], 0, 50000)
        if any(v is None for v in (tot, enc, con)) or enc > tot or con > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ue = tot - enc
        uc = tot - con
        lo = enc if enc < con else con
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unencrypted_pkts": ue,
            "unconsented_pkts": uc,
            "hipaa_safe_bps": bps,
            "release_compliant": (ue == 0) and (uc == 0),
        }

    def fn_check_phys_ast(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["drafts"], 1, 10000)
        rev = u.int_in(d["reviewed"], 0, 10000)
        cit = u.int_in(d["cite_ok"], 0, 10000)
        if any(v is None for v in (tot, rev, cit)) or rev > tot or cit > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ur = tot - rev
        bc = tot - cit
        lo = rev if rev < cit else cit
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed_drafts": ur,
            "citation_gaps": bc,
            "ready_bps": bps,
            "manuscript_ready": (ur == 0) and (bc == 0),
        }

    def fn_check_man_prep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sections"], 1, 5000)
        don = u.int_in(d["complete"], 0, 5000)
        err = u.int_in(d["qa_issues"], 0, 50000)
        if any(v is None for v in (tot, don, err)) or don > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - don
        bps = rhe(don * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_sections": gap,
            "complete_bps": bps,
            "manual_ready": (gap == 0) and (err == 0),
        }

    def fn_check_mime_rsk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["mime_manifest"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        rows = body.split("|")
        if len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        ex_set = ("exe", "scr", "bat", "cmd", "js", "vbs", "ps1", "hta", "com", "msi", "lnk")
        dc_set = ("pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "jpg", "png")
        mc_set = ("docm", "xlsm", "pptm", "dotm", "xltm")
        ar_set = ("zip", "rar", "7z", "tar", "gz", "iso", "img", "cab")
        ar_mt = ("application/zip", "application/x-7z-compressed", "application/x-rar-compressed", "application/gzip")
        out_d, out_m, out_a = [], [], []
        for raw_r in rows:
            r = raw_r.strip()
            at = r.find("@")
            if at <= 0 or r.find("@", at + 1) != -1 or " " in r:
                return u.inv(tid, "bad_input")
            fname = r[:at]
            mtype = r[at + 1:]
            sl = mtype.find("/")
            if "/" in fname or "\\" in fname or sl <= 0 or mtype.find("/", sl + 1) != -1 or sl == len(mtype) - 1:
                return u.inv(tid, "bad_input")
            for c in mtype[:sl] + mtype[sl + 1:]:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "-.+"):
                    return u.inv(tid, "bad_input")
            segs = fname.lower().split(".")
            if len(segs) < 2 or "" in segs:
                return u.inv(tid, "bad_input")
            last = segs[-1]
            ml = mtype.lower()
            if len(segs) >= 3 and last in ex_set and segs[-2] in dc_set:
                out_d.append(fname)
            if last in mc_set or ml.find("macroenabled") != -1:
                out_m.append(fname)
            if last in ar_set or ml in ar_mt:
                out_a.append(fname)
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(rows),
            "double_ext_files": sorted(out_d),
            "macro_files": sorted(out_m),
            "archive_files": sorted(out_a),
            "quarantine_needed": (len(out_d) + len(out_m) + len(out_a)) > 0,
        }

    CHECK_FNS = {
        "onet-781-maintain-medical-records-technical-library": fn_check_med_lib,
        "onet-783-transmit-correspondence-medical-records-mail": fn_check_med_tx,
        "onet-789-prepare-correspondence-assist-physicians-medical": fn_check_phys_ast,
        "onet-9716-research-compile-prepare-reports-manuals": fn_check_man_prep,
        "ops-email-attachment-type-risk": fn_check_mime_rsk,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Compile data from records to prepare periodic reports": "onet-11271-compile-data-records-prepare-periodic",
  "Read incoming correspondence to ascertain nature of writers' concerns and": "onet-11273-read-incoming-correspondence-ascertain-nature",
  "Review correspondence for format and typographical accuracy": "onet-11275-review-correspondence-format-typographical-accura",
  "Maintain files and control records to show correspondence activities": "onet-11276-maintain-files-control-records-show",
  "Complete form letters in response to requests or problems identified by correspondence": "onet-11278-complete-form-letters-response-requests",
  "Route correspondence to other departments for reply": "onet-11279-route-correspondence-departments-reply",
  "Compute costs of records furnished to requesters, and write letters to obtain payment": "onet-11283-compute-costs-records-furnished-requesters",
  "Compile data pertinent to manufacture of special products for customers": "onet-11290-compile-data-pertinent-manufacture-special",
  "Sort and file correspondence and perform miscellaneous clerical duties": "onet-2479-sort-file-correspondence-perform-miscellaneous",
  "Prepare invitation-of-bid forms, and mail forms to supplier firms or distribute forms for public posting": "onet-2548-prepare-invitation-bid-forms-mail",
  "Process transactions, such as term deposits, retirement savings plan contributions, automated teller transactions": "onet-2558-process-transactions-term-deposits-retirement",
  "Prepare responses to correspondence containing routine inquiries": "onet-2776-prepare-responses-correspondence-containing-routin",
  "Transmit information or documents to customers, using computer, mail, or facsimile machine": "onet-750-transmit-documents-customers-computer-mail",
  "Process and prepare memos, correspondence, travel vouchers, or other documents": "onet-758-process-prepare-memos-correspondence-travel",
  "Compile and record medical charts, reports, or correspondence, using typewriter or personal computer": "onet-776-compile-record-medical-charts-reports",
  "Maintain medical records, technical library, or correspondence files": "onet-781-maintain-medical-records-technical-library",
  "Transmit correspondence or medical records by mail, e-mail, or fax": "onet-783-transmit-correspondence-medical-records-mail",
  "Prepare correspondence or assist physicians or medical scientists with preparation of reports, speeches, articles": "onet-789-prepare-correspondence-assist-physicians-medical",
  "Research, compile, and prepare reports, manuals, correspondence": "onet-9716-research-compile-prepare-reports-manuals",
  "Inbound MIME attachment manifest to double-ext, macro & archive flags": "ops-email-attachment-type-risk"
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
