#!/usr/bin/env python3
"""Deterministic renderer for onet-11271-compile-data-records-prepare-periodic."""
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

    def fn_render_per_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["records"], 1, 100000)
        cp = u.int_in(d["compiled"], 0, 100000)
        er = u.int_in(d["errors_n"], 0, 100000)
        if None in (rc, cp, er) or cp > rc or er > rc:
            return u.inv(tid, "bad_input")
        rem = rc - cp
        comp_bps = u.div_he(cp * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_records": rem,
            "compiled_bps": comp_bps,
            "report_ready": rem == 0 and er == 0,
        }

    def fn_render_in_corr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lt = u.int_in(d["letters"], 1, 50000)
        tr = u.int_in(d["triaged"], 0, 50000)
        ur = u.int_in(d["urgent_n"], 0, 50000)
        if None in (lt, tr, ur) or tr > lt or ur > lt:
            return u.inv(tid, "bad_input")
        untriaged = lt - tr
        triage_bps = u.div_he(tr * 10000, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "untriaged_letters": untriaged,
            "triaged_bps": triage_bps,
            "inbox_triaged": untriaged == 0,
        }

    def fn_render_typo_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dr = u.int_in(d["drafts"], 1, 50000)
        cl = u.int_in(d["clean_d"], 0, 50000)
        tp = u.int_in(d["typo_hits"], 0, 100000)
        if None in (dr, cl, tp) or cl > dr:
            return u.inv(tid, "bad_input")
        rework = dr - cl
        clean_bps = u.div_he(cl * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "rework_drafts": rework,
            "clean_bps": clean_bps,
            "proof_pass": rework == 0 and tp == 0,
        }

    def fn_render_ctrl_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        en = u.int_in(d["entries"], 1, 100000)
        lg = u.int_in(d["logged"], 0, 100000)
        uc = u.int_in(d["unclosed"], 0, 100000)
        if None in (en, lg, uc) or lg > en or uc > lg:
            return u.inv(tid, "bad_input")
        unlogged = en - lg
        closed = lg - uc
        log_bps = u.div_he(lg * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_entries": unlogged,
            "closed_entries": closed,
            "logged_bps": log_bps,
            "control_clean": unlogged == 0 and uc == 0,
        }

    def fn_render_form_ltr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rq = u.int_in(d["requests"], 1, 50000)
        sn = u.int_in(d["sent_ltr"], 0, 50000)
        sm = u.int_in(d["sla_miss"], 0, 50000)
        if None in (rq, sn, sm) or sn > rq or sm > rq:
            return u.inv(tid, "bad_input")
        unsent = rq - sn
        sent_bps = u.div_he(sn * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "unsent_letters": unsent,
            "sent_bps": sent_bps,
            "queue_clear": unsent == 0 and sm == 0,
        }

    RENDER_FNS = {
        "onet-11271-compile-data-records-prepare-periodic": fn_render_per_rpt,
        "onet-11273-read-incoming-correspondence-ascertain-nature": fn_render_in_corr,
        "onet-11275-review-correspondence-format-typographical-accura": fn_render_typo_rev,
        "onet-11276-maintain-files-control-records-show": fn_render_ctrl_fil,
        "onet-11278-complete-form-letters-response-requests": fn_render_form_ltr,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dept_rte": "onet-11279-route-correspondence-departments-reply",
        "rec_fee": "onet-11283-compute-costs-records-furnished-requesters",
        "spec_mfg": "onet-11290-compile-data-pertinent-manufacture-special",
        "sort_cor": "onet-2479-sort-file-correspondence-perform-miscellaneous",
        "bid_inv": "onet-2548-prepare-invitation-bid-forms-mail",
    }

    def fn_render_dept_rte(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        it = u.int_in(d["items"], 1, 50000)
        rt = u.int_in(d["routed"], 0, 50000)
        mr = u.int_in(d["misrouted"], 0, 50000)
        if None in (it, rt, mr) or rt > it or mr > rt:
            return u.inv(tid, "bad_input")
        unrouted = it - rt
        acc_bps = u.div_he((rt - mr) * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "unrouted_items": unrouted,
            "accuracy_bps": acc_bps,
            "routing_clean": unrouted == 0 and mr == 0,
        }

    def fn_render_rec_fee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pg = u.int_in(d["pages"], 1, 100000)
        cp = u.int_in(d["cts_page"], 1, 500)
        ps = u.int_in(d["post_cts"], 0, 50000)
        if None in (pg, cp, ps):
            return u.inv(tid, "bad_input")
        copy_cts = pg * cp
        tot_cts = copy_cts + ps
        return {
            "task_id": tid,
            "status": "valid",
            "copy_cents": copy_cts,
            "total_due_cents": tot_cts,
            "waive_eligible": tot_cts < 500,
        }

    def fn_render_spec_mfg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sp = u.int_in(d["specs"], 1, 10000)
        vr = u.int_in(d["verified"], 0, 10000)
        mt = u.int_in(d["tol_gaps"], 0, 10000)
        if None in (sp, vr, mt) or vr > sp or mt > sp:
            return u.inv(tid, "bad_input")
        unver = sp - vr
        ver_bps = u.div_he(vr * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_specs": unver,
            "verified_bps": ver_bps,
            "shop_ready": unver == 0 and mt == 0,
        }

    def fn_render_sort_cor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dc = u.int_in(d["docs"], 1, 100000)
        fl = u.int_in(d["filed_ok"], 0, 100000)
        mf = u.int_in(d["misfiled"], 0, 100000)
        if None in (dc, fl, mf) or fl + mf > dc:
            return u.inv(tid, "bad_input")
        unfiled = dc - fl - mf
        filed_bps = u.div_he(fl * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled_docs": unfiled,
            "filed_bps": filed_bps,
            "filing_clean": unfiled == 0 and mf == 0,
        }

    def fn_render_bid_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vn = u.int_in(d["vendors"], 1, 10000)
        ml = u.int_in(d["mailed"], 0, 10000)
        bn = u.int_in(d["bounced"], 0, 10000)
        if None in (vn, ml, bn) or ml > vn or bn > ml:
            return u.inv(tid, "bad_input")
        delivered = ml - bn
        deliv_bps = u.div_he(delivered * 10000, vn)
        return {
            "task_id": tid,
            "status": "valid",
            "delivered_bids": delivered,
            "delivered_bps": deliv_bps,
            "quorum_met": delivered >= 3 and bn == 0,
        }

    RENDER_FNS = {
        "onet-11279-route-correspondence-departments-reply": fn_render_dept_rte,
        "onet-11283-compute-costs-records-furnished-requesters": fn_render_rec_fee,
        "onet-11290-compile-data-pertinent-manufacture-special": fn_render_spec_mfg,
        "onet-2479-sort-file-correspondence-perform-miscellaneous": fn_render_sort_cor,
        "onet-2548-prepare-invitation-bid-forms-mail": fn_render_bid_inv,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "term_dep": "onet-2558-process-transactions-term-deposits-retirement",
        "rout_inq": "onet-2776-prepare-responses-correspondence-containing-routin",
        "doc_tx": "onet-750-transmit-documents-customers-computer-mail",
        "trv_vch": "onet-758-process-prepare-memos-correspondence-travel",
        "med_chrt": "onet-776-compile-record-medical-charts-reports",
    }

    def fn_render_term_dep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tx = u.int_in(d["tx_cnt"], 1, 100000)
        st = u.int_in(d["settled"], 0, 100000)
        hl = u.int_in(d["held_aml"], 0, 100000)
        if None in (tx, st, hl) or st + hl > tx:
            return u.inv(tid, "bad_input")
        pending = tx - st - hl
        settle_bps = u.div_he(st * 10000, tx)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_tx": pending,
            "settled_bps": settle_bps,
            "batch_clear": pending == 0 and hl == 0,
        }

    def fn_render_rout_inq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        iq = u.int_in(d["inquiries"], 1, 50000)
        rp = u.int_in(d["replied"], 0, 50000)
        es = u.int_in(d["escalated"], 0, 50000)
        if None in (iq, rp, es) or rp + es > iq:
            return u.inv(tid, "bad_input")
        open_q = iq - rp - es
        reply_bps = u.div_he(rp * 10000, iq)
        return {
            "task_id": tid,
            "status": "valid",
            "open_inquiries": open_q,
            "replied_bps": reply_bps,
            "desk_clear": open_q == 0,
        }

    def fn_render_doc_tx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dc = u.int_in(d["docs"], 1, 50000)
        ak = u.int_in(d["acked_ok"], 0, 50000)
        fl = u.int_in(d["failed_tx"], 0, 50000)
        if None in (dc, ak, fl) or ak + fl > dc:
            return u.inv(tid, "bad_input")
        in_flight = dc - ak - fl
        ack_bps = u.div_he(ak * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "in_flight_docs": in_flight,
            "acked_bps": ack_bps,
            "dispatch_ok": in_flight == 0 and fl == 0,
        }

    def fn_render_trv_vch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vc = u.int_in(d["vouchers"], 1, 10000)
        ap = u.int_in(d["approved"], 0, 10000)
        rm = u.int_in(d["rec_miss"], 0, 10000)
        if None in (vc, ap, rm) or ap + rm > vc:
            return u.inv(tid, "bad_input")
        pending = vc - ap - rm
        appr_bps = u.div_he(ap * 10000, vc)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_vouchers": pending,
            "approved_bps": appr_bps,
            "reimb_ready": pending == 0 and rm == 0,
        }

    def fn_render_med_chrt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ch = u.int_in(d["charts"], 1, 50000)
        sg = u.int_in(d["signed_ok"], 0, 50000)
        df = u.int_in(d["defic_cnt"], 0, 50000)
        if None in (ch, sg, df) or sg > ch:
            return u.inv(tid, "bad_input")
        unsigned = ch - sg
        sign_bps = u.div_he(sg * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned_charts": unsigned,
            "signed_bps": sign_bps,
            "charts_complete": unsigned == 0 and df == 0,
        }

    RENDER_FNS = {
        "onet-2558-process-transactions-term-deposits-retirement": fn_render_term_dep,
        "onet-2776-prepare-responses-correspondence-containing-routin": fn_render_rout_inq,
        "onet-750-transmit-documents-customers-computer-mail": fn_render_doc_tx,
        "onet-758-process-prepare-memos-correspondence-travel": fn_render_trv_vch,
        "onet-776-compile-record-medical-charts-reports": fn_render_med_chrt,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "med_lib": "onet-781-maintain-medical-records-technical-library",
        "med_tx": "onet-783-transmit-correspondence-medical-records-mail",
        "phys_ast": "onet-789-prepare-correspondence-assist-physicians-medical",
        "man_prep": "onet-9716-research-compile-prepare-reports-manuals",
        "mime_rsk": "ops-email-attachment-type-risk",
    }

    def fn_render_med_lib(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fl = u.int_in(d["files"], 1, 100000)
        ix = u.int_in(d["indexed"], 0, 100000)
        ex = u.int_in(d["expired"], 0, 100000)
        if None in (fl, ix, ex) or ix > fl or ex > fl:
            return u.inv(tid, "bad_input")
        unidx = fl - ix
        idx_bps = u.div_he(ix * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed_files": unidx,
            "indexed_bps": idx_bps,
            "library_current": unidx == 0 and ex == 0,
        }

    def fn_render_med_tx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pk = u.int_in(d["packets"], 1, 50000)
        en = u.int_in(d["encrypted"], 0, 50000)
        cn = u.int_in(d["consented"], 0, 50000)
        if None in (pk, en, cn) or en > pk or cn > pk:
            return u.inv(tid, "bad_input")
        unenc = pk - en
        uncon = pk - cn
        safe_bps = u.div_he(min(en, cn) * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "unencrypted_pkts": unenc,
            "unconsented_pkts": uncon,
            "hipaa_safe_bps": safe_bps,
            "release_compliant": unenc == 0 and uncon == 0,
        }

    def fn_render_phys_ast(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dr = u.int_in(d["drafts"], 1, 10000)
        rv = u.int_in(d["reviewed"], 0, 10000)
        ct = u.int_in(d["cite_ok"], 0, 10000)
        if None in (dr, rv, ct) or rv > dr or ct > dr:
            return u.inv(tid, "bad_input")
        unrev = dr - rv
        bad_c = dr - ct
        ready_bps = u.div_he(min(rv, ct) * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed_drafts": unrev,
            "citation_gaps": bad_c,
            "ready_bps": ready_bps,
            "manuscript_ready": unrev == 0 and bad_c == 0,
        }

    def fn_render_man_prep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sc = u.int_in(d["sections"], 1, 5000)
        cp = u.int_in(d["complete"], 0, 5000)
        qi = u.int_in(d["qa_issues"], 0, 50000)
        if None in (sc, cp, qi) or cp > sc:
            return u.inv(tid, "bad_input")
        rem = sc - cp
        comp_bps = u.div_he(cp * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_sections": rem,
            "complete_bps": comp_bps,
            "manual_ready": rem == 0 and qi == 0,
        }

    def fn_render_mime_rsk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["mime_manifest"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        entries = [e.strip() for e in s.split("|")]
        if not (1 <= len(entries) <= 50):
            return u.inv(tid, "bad_input")
        exec_exts = {"exe", "scr", "bat", "cmd", "js", "vbs", "ps1", "hta", "com", "msi", "lnk"}
        doc_exts = {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "jpg", "png"}
        macro_exts = {"docm", "xlsm", "pptm", "dotm", "xltm"}
        arch_exts = {"zip", "rar", "7z", "tar", "gz", "iso", "img", "cab"}
        arch_mimes = {"application/zip", "application/x-7z-compressed", "application/x-rar-compressed", "application/gzip"}
        dbl_files = []
        mac_files = []
        arc_files = []
        for ent in entries:
            if ent.count("@") != 1 or " " in ent:
                return u.inv(tid, "bad_input")
            fn, mt = ent.split("@", 1)
            if not fn or not mt or "/" in fn or "\\" in fn or mt.count("/") != 1:
                return u.inv(tid, "bad_input")
            m_a, m_b = mt.split("/", 1)
            if not m_a or not m_b:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "-.+") for c in m_a + m_b):
                return u.inv(tid, "bad_input")
            parts = fn.lower().split(".")
            if len(parts) < 2 or any(not p for p in parts):
                return u.inv(tid, "bad_input")
            ext = parts[-1]
            mtl = mt.lower()
            if len(parts) >= 3 and ext in exec_exts and parts[-2] in doc_exts:
                dbl_files.append(fn)
            if ext in macro_exts or "macroenabled" in mtl:
                mac_files.append(fn)
            if ext in arch_exts or mtl in arch_mimes:
                arc_files.append(fn)
        dbl_files.sort()
        mac_files.sort()
        arc_files.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(entries),
            "double_ext_files": dbl_files,
            "macro_files": mac_files,
            "archive_files": arc_files,
            "quarantine_needed": bool(dbl_files or mac_files or arc_files),
        }

    RENDER_FNS = {
        "onet-781-maintain-medical-records-technical-library": fn_render_med_lib,
        "onet-783-transmit-correspondence-medical-records-mail": fn_render_med_tx,
        "onet-789-prepare-correspondence-assist-physicians-medical": fn_render_phys_ast,
        "onet-9716-research-compile-prepare-reports-manuals": fn_render_man_prep,
        "ops-email-attachment-type-risk": fn_render_mime_rsk,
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
