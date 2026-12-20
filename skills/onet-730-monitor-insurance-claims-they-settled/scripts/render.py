#!/usr/bin/env python3
"""Deterministic renderer for onet-730-monitor-insurance-claims-they-settled."""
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
  "onet-17242-prepare-comprehensive-interpretive-reports-findin": "onet-17242-prepare-comprehensive-interpretive-reports-findin",
  "onet-17248-document-performance-interpretation-outcomes-perf": "onet-17248-document-performance-interpretation-outcomes-perf",
  "onet-17392-input-details-specimens-logs-computer": "onet-17392-input-details-specimens-logs-computer",
  "onet-17401-document-specimens-verifying-patients-specimens": "onet-17401-document-specimens-verifying-patients-specimens",
  "onet-17534-collect-compile-data-document-clients": "onet-17534-collect-compile-data-document-clients",
  "onet-17535-document-clients-progress-toward-meeting": "onet-17535-document-clients-progress-toward-meeting",
  "onet-17540-prepare-charts-graphs-visual-displays": "onet-17540-prepare-charts-graphs-visual-displays",
  "onet-1889-enter-data-analysis-medical-tests": "onet-1889-enter-data-analysis-medical-tests",
  "onet-1904-analyze-results-tests-experiments-conformity": "onet-1904-analyze-results-tests-experiments-conformity",
  "onet-1905-analyze-record-test-data-issue": "onet-1905-analyze-record-test-data-issue",
  "onet-20388-evaluate-laboratory-safety-compliance-standards": "onet-20388-evaluate-laboratory-safety-compliance-standards",
  "onet-20568-input-details-specimen-processing-analysis": "onet-20568-input-details-specimen-processing-analysis",
  "onet-22744-test-dosage-evaluation-instruments-survey": "onet-22744-test-dosage-evaluation-instruments-survey",
  "onet-730-monitor-insurance-claims-they-settled": "onet-730-monitor-insurance-claims-they-settled",
  "onet-7536-study-economic-statistical-data-area": "onet-7536-study-economic-statistical-data-area",
  "onet-756-calculate-quote-rates-tours-stocks": "onet-756-calculate-quote-rates-tours-stocks",
  "onet-788-complete-insurance-claim-forms": "onet-788-complete-insurance-claim-forms",
  "onet-9740-schedule-benefits-claimants-adjudication-interview": "onet-9740-schedule-benefits-claimants-adjudication-interview",
  "onet-9745-monitor-payments-benefits-throughout-duration": "onet-9745-monitor-payments-benefits-throughout-duration",
  "onet-9753-assemble-issue-required-documentation-tickets": "onet-9753-assemble-issue-required-documentation-tickets"
}
REQ_FIELDS = {
  "onet-17242-prepare-comprehensive-interpretive-reports-findin": [
    "findings",
    "cited_cnt",
    "pages_n"
  ],
  "onet-17248-document-performance-interpretation-outcomes-perf": [
    "procs_n",
    "logged_n",
    "flagged_n"
  ],
  "onet-17392-input-details-specimens-logs-computer": [
    "specimens",
    "entered_n",
    "dup_ids"
  ],
  "onet-17401-document-specimens-verifying-patients-specimens": [
    "samples",
    "matched_n",
    "label_gaps"
  ],
  "onet-17534-collect-compile-data-document-clients": [
    "clients_n",
    "metrics_n",
    "score_sum"
  ],
  "onet-17535-document-clients-progress-toward-meeting": [
    "goals_set",
    "goals_met",
    "sessions"
  ],
  "onet-17540-prepare-charts-graphs-visual-displays": [
    "series_n",
    "points_n",
    "axes_lbl"
  ],
  "onet-1889-enter-data-analysis-medical-tests": [
    "tests_n",
    "stored_n",
    "abnorm_n"
  ],
  "onet-1904-analyze-results-tests-experiments-conformity": [
    "trials_n",
    "in_spec",
    "tol_ppm"
  ],
  "onet-1905-analyze-record-test-data-issue": [
    "runs_n",
    "pass_n",
    "charts_n"
  ],
  "onet-20388-evaluate-laboratory-safety-compliance-standards": [
    "checks_n",
    "passed_n",
    "hazards_n"
  ],
  "onet-20568-input-details-specimen-processing-analysis": [
    "batches",
    "aliquots",
    "rejects"
  ],
  "onet-22744-test-dosage-evaluation-instruments-survey": [
    "ref_usv",
    "meas_usv",
    "tol_bps"
  ],
  "onet-730-monitor-insurance-claims-they-settled": [
    "claimed_usd",
    "settled_usd",
    "deduct_usd"
  ],
  "onet-7536-study-economic-statistical-data-area": [
    "obs_cnt",
    "sum_val",
    "base_val"
  ],
  "onet-756-calculate-quote-rates-tours-stocks": [
    "base_cents",
    "units",
    "markup_bps"
  ],
  "onet-788-complete-insurance-claim-forms": [
    "fields_tot",
    "filled_cnt",
    "docs_att"
  ],
  "onet-9740-schedule-benefits-claimants-adjudication-interview": [
    "claimants",
    "slots_day",
    "days_avail"
  ],
  "onet-9745-monitor-payments-benefits-throughout-duration": [
    "award_usd",
    "paid_usd",
    "weeks_left"
  ],
  "onet-9753-assemble-issue-required-documentation-tickets": [
    "travelers",
    "tickets_ok",
    "policies_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-17242-prepare-comprehensive-interpretive-reports-findin": [
    "cited_cnt",
    "findings",
    "pages_n"
  ],
  "onet-17248-document-performance-interpretation-outcomes-perf": [
    "flagged_n",
    "logged_n",
    "procs_n"
  ],
  "onet-17392-input-details-specimens-logs-computer": [
    "dup_ids",
    "entered_n",
    "specimens"
  ],
  "onet-17401-document-specimens-verifying-patients-specimens": [
    "label_gaps",
    "matched_n",
    "samples"
  ],
  "onet-17534-collect-compile-data-document-clients": [
    "clients_n",
    "metrics_n",
    "score_sum"
  ],
  "onet-17535-document-clients-progress-toward-meeting": [
    "goals_met",
    "goals_set",
    "sessions"
  ],
  "onet-17540-prepare-charts-graphs-visual-displays": [
    "axes_lbl",
    "points_n",
    "series_n"
  ],
  "onet-1889-enter-data-analysis-medical-tests": [
    "abnorm_n",
    "stored_n",
    "tests_n"
  ],
  "onet-1904-analyze-results-tests-experiments-conformity": [
    "in_spec",
    "tol_ppm",
    "trials_n"
  ],
  "onet-1905-analyze-record-test-data-issue": [
    "charts_n",
    "pass_n",
    "runs_n"
  ],
  "onet-20388-evaluate-laboratory-safety-compliance-standards": [
    "checks_n",
    "hazards_n",
    "passed_n"
  ],
  "onet-20568-input-details-specimen-processing-analysis": [
    "aliquots",
    "batches",
    "rejects"
  ],
  "onet-22744-test-dosage-evaluation-instruments-survey": [
    "meas_usv",
    "ref_usv",
    "tol_bps"
  ],
  "onet-730-monitor-insurance-claims-they-settled": [
    "claimed_usd",
    "deduct_usd",
    "settled_usd"
  ],
  "onet-7536-study-economic-statistical-data-area": [
    "base_val",
    "obs_cnt",
    "sum_val"
  ],
  "onet-756-calculate-quote-rates-tours-stocks": [
    "base_cents",
    "markup_bps",
    "units"
  ],
  "onet-788-complete-insurance-claim-forms": [
    "docs_att",
    "fields_tot",
    "filled_cnt"
  ],
  "onet-9740-schedule-benefits-claimants-adjudication-interview": [
    "claimants",
    "days_avail",
    "slots_day"
  ],
  "onet-9745-monitor-payments-benefits-throughout-duration": [
    "award_usd",
    "paid_usd",
    "weeks_left"
  ],
  "onet-9753-assemble-issue-required-documentation-tickets": [
    "policies_ok",
    "tickets_ok",
    "travelers"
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

    def fn_render_cq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claimed_usd"], 1, 10000000)
        st = u.int_in(d["settled_usd"], 0, 10000000)
        dd = u.int_in(d["deduct_usd"], 0, 500000)
        if None in (cl, st, dd) or st > cl:
            return u.inv(tid, "bad_input")
        pay = st - dd if st > dd else 0
        bps = u.div_he(st * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "payout_usd": pay,
            "settle_bps": bps,
            "equitable": bps >= 7500,
        }

    def fn_render_qr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["base_cents"], 1, 5000000)
        un = u.int_in(d["units"], 1, 10000)
        mb = u.int_in(d["markup_bps"], 0, 10000)
        if None in (bc, un, mb):
            return u.inv(tid, "bad_input")
        sub = bc * un
        fee = u.div_he(sub * mb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_cents": sub,
            "quote_cents": sub + fee,
            "high_margin": mb >= 1500,
        }

    def fn_render_cf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fields_tot"], 1, 500)
        fc = u.int_in(d["filled_cnt"], 0, 500)
        da = u.int_in(d["docs_att"], 0, 100)
        if None in (ft, fc, da) or fc > ft:
            return u.inv(tid, "bad_input")
        rem = ft - fc
        return {
            "task_id": tid,
            "status": "valid",
            "open_fields": rem,
            "fill_bps": u.div_he(fc * 10000, ft),
            "form_ready": rem == 0 and da >= 1,
        }

    def fn_render_aj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claimants"], 1, 50000)
        sd = u.int_in(d["slots_day"], 1, 500)
        da = u.int_in(d["days_avail"], 1, 365)
        if None in (cl, sd, da):
            return u.inv(tid, "bad_input")
        cap = sd * da
        ov = cl - cap if cl > cap else 0
        return {
            "task_id": tid,
            "status": "valid",
            "cap_slots": cap,
            "backlog": ov,
            "fits_window": cl <= cap,
        }

    def fn_render_bp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        aw = u.int_in(d["award_usd"], 1, 10000000)
        pd = u.int_in(d["paid_usd"], 0, 10000000)
        wl = u.int_in(d["weeks_left"], 1, 520)
        if None in (aw, pd, wl) or pd > aw:
            return u.inv(tid, "bad_input")
        rem = aw - pd
        return {
            "task_id": tid,
            "status": "valid",
            "rem_usd": rem,
            "weekly_usd": u.div_he(rem, wl),
            "fully_paid": rem == 0,
        }

    RENDER_FNS = {
        "onet-730-monitor-insurance-claims-they-settled": fn_render_cq,
        "onet-756-calculate-quote-rates-tours-stocks": fn_render_qr,
        "onet-788-complete-insurance-claim-forms": fn_render_cf,
        "onet-9740-schedule-benefits-claimants-adjudication-interview": fn_render_aj,
        "onet-9745-monitor-payments-benefits-throughout-duration": fn_render_bp,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_tk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["travelers"], 1, 1000)
        tk = u.int_in(d["tickets_ok"], 0, 1000)
        pl = u.int_in(d["policies_ok"], 0, 1000)
        if None in (tr, tk, pl) or tk > tr or pl > tr:
            return u.inv(tid, "bad_input")
        gap = (tr - tk) + (tr - pl)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_shortfall": gap,
            "pack_ready": gap == 0,
        }

    def fn_render_rf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["findings"], 1, 5000)
        ct = u.int_in(d["cited_cnt"], 0, 5000)
        pg = u.int_in(d["pages_n"], 1, 2000)
        if None in (fn, ct, pg) or ct > fn:
            return u.inv(tid, "bad_input")
        unc = fn - ct
        return {
            "task_id": tid,
            "status": "valid",
            "uncited_cnt": unc,
            "cite_bps": u.div_he(ct * 10000, fn),
            "report_ok": unc == 0 and pg >= 2,
        }

    def fn_render_po(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["procs_n"], 1, 20000)
        lg = u.int_in(d["logged_n"], 0, 20000)
        fl = u.int_in(d["flagged_n"], 0, 20000)
        if None in (pr, lg, fl) or lg > pr or fl > pr:
            return u.inv(tid, "bad_input")
        un = pr - lg
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_n": un,
            "pass_bps": u.div_he((pr - fl) * 10000, pr),
            "audit_ok": un == 0 and fl == 0,
        }

    def fn_render_sl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specimens"], 1, 50000)
        en = u.int_in(d["entered_n"], 0, 50000)
        dp = u.int_in(d["dup_ids"], 0, 50000)
        if None in (sp, en, dp) or en > sp or dp > en:
            return u.inv(tid, "bad_input")
        pn = sp - en
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": pn,
            "entry_bps": u.div_he(en * 10000, sp),
            "log_clean": pn == 0 and dp == 0,
        }

    def fn_render_pv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 50000)
        mt = u.int_in(d["matched_n"], 0, 50000)
        lg = u.int_in(d["label_gaps"], 0, 50000)
        if None in (sm, mt, lg) or mt > sm or lg > sm:
            return u.inv(tid, "bad_input")
        mm = sm - mt
        return {
            "task_id": tid,
            "status": "valid",
            "mismatch_n": mm,
            "match_bps": u.div_he(mt * 10000, sm),
            "verified": mm == 0 and lg == 0,
        }

    RENDER_FNS = {
        "onet-9753-assemble-issue-required-documentation-tickets": fn_render_tk,
        "onet-17242-prepare-comprehensive-interpretive-reports-findin": fn_render_rf,
        "onet-17248-document-performance-interpretation-outcomes-perf": fn_render_po,
        "onet-17392-input-details-specimens-logs-computer": fn_render_sl,
        "onet-17401-document-specimens-verifying-patients-specimens": fn_render_pv,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_cd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["clients_n"], 1, 10000)
        mn = u.int_in(d["metrics_n"], 1, 200)
        ss = u.int_in(d["score_sum"], 0, 1000000)
        if None in (cn, mn, ss) or ss > cn * 100:
            return u.inv(tid, "bad_input")
        avg = u.div_he(ss, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "total_pts": cn * mn,
            "avg_score": avg,
            "above_target": avg >= 80,
        }

    def fn_render_pg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gs = u.int_in(d["goals_set"], 1, 500)
        gm = u.int_in(d["goals_met"], 0, 500)
        sn = u.int_in(d["sessions"], 1, 1000)
        if None in (gs, gm, sn) or gm > gs:
            return u.inv(tid, "bad_input")
        bps = u.div_he(gm * 10000, gs)
        return {
            "task_id": tid,
            "status": "valid",
            "goals_left": gs - gm,
            "met_bps": bps,
            "on_track": bps >= 7000,
        }

    def fn_render_vc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sr = u.int_in(d["series_n"], 1, 50)
        pt = u.int_in(d["points_n"], 1, 10000)
        ax = u.int_in(d["axes_lbl"], 0, 20)
        if None in (sr, pt, ax):
            return u.inv(tid, "bad_input")
        tot = sr * pt
        return {
            "task_id": tid,
            "status": "valid",
            "total_marks": tot,
            "dense_plot": tot > 500,
            "labels_ok": ax >= 2,
        }

    def fn_render_me(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tests_n"], 1, 50000)
        st = u.int_in(d["stored_n"], 0, 50000)
        ab = u.int_in(d["abnorm_n"], 0, 50000)
        if None in (ts, st, ab) or st > ts or ab > ts:
            return u.inv(tid, "bad_input")
        ql = ts - st
        return {
            "task_id": tid,
            "status": "valid",
            "queue_left": ql,
            "abnorm_bps": u.div_he(ab * 10000, ts),
            "entry_done": ql == 0,
        }

    def fn_render_ec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trials_n"], 1, 100000)
        ok = u.int_in(d["in_spec"], 0, 100000)
        tp = u.int_in(d["tol_ppm"], 0, 50000)
        if None in (tr, ok, tp) or ok > tr:
            return u.inv(tid, "bad_input")
        os_n = tr - ok
        return {
            "task_id": tid,
            "status": "valid",
            "out_spec": os_n,
            "yield_bps": u.div_he(ok * 10000, tr),
            "conforms": os_n == 0 and tp <= 500,
        }

    RENDER_FNS = {
        "onet-17534-collect-compile-data-document-clients": fn_render_cd,
        "onet-17535-document-clients-progress-toward-meeting": fn_render_pg,
        "onet-17540-prepare-charts-graphs-visual-displays": fn_render_vc,
        "onet-1889-enter-data-analysis-medical-tests": fn_render_me,
        "onet-1904-analyze-results-tests-experiments-conformity": fn_render_ec,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs_n"], 1, 50000)
        pn = u.int_in(d["pass_n"], 0, 50000)
        cn = u.int_in(d["charts_n"], 0, 500)
        if None in (rn, pn, cn) or pn > rn:
            return u.inv(tid, "bad_input")
        fn = rn - pn
        return {
            "task_id": tid,
            "status": "valid",
            "fail_n": fn,
            "pass_rate_bps": u.div_he(pn * 10000, rn),
            "issue_ready": fn == 0 and cn >= 1,
        }

    def fn_render_ls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["checks_n"], 1, 1000)
        pn = u.int_in(d["passed_n"], 0, 1000)
        hz = u.int_in(d["hazards_n"], 0, 500)
        if None in (cn, pn, hz) or pn > cn:
            return u.inv(tid, "bad_input")
        gp = cn - pn
        return {
            "task_id": tid,
            "status": "valid",
            "gaps_n": gp,
            "score_bps": u.div_he(pn * 10000, cn),
            "lab_compliant": gp == 0 and hz == 0,
        }

    def fn_render_ps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["batches"], 1, 500)
        al = u.int_in(d["aliquots"], 1, 50000)
        rj = u.int_in(d["rejects"], 0, 50000)
        if None in (bt, al, rj) or rj > al:
            return u.inv(tid, "bad_input")
        us = al - rj
        return {
            "task_id": tid,
            "status": "valid",
            "usable_cnt": us,
            "yield_bps": u.div_he(us * 10000, al),
            "batch_clean": rj == 0,
        }

    def fn_render_dm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rf = u.int_in(d["ref_usv"], 1, 100000)
        ms = u.int_in(d["meas_usv"], 0, 200000)
        tb = u.int_in(d["tol_bps"], 10, 5000)
        if None in (rf, ms, tb):
            return u.inv(tid, "bad_input")
        df = ms - rf if ms >= rf else rf - ms
        db = u.div_he(df * 10000, rf)
        return {
            "task_id": tid,
            "status": "valid",
            "drift_usv": df,
            "drift_bps": db,
            "in_cal": db <= tb,
        }

    def fn_render_es(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["obs_cnt"], 1, 100000)
        sv = u.int_in(d["sum_val"], -100000000, 100000000)
        bv = u.int_in(d["base_val"], -1000000, 1000000)
        if None in (oc, sv, bv):
            return u.inv(tid, "bad_input")
        mv = u.div_he(sv, oc)
        dl = mv - bv
        return {
            "task_id": tid,
            "status": "valid",
            "mean_val": mv,
            "delta_val": dl,
            "grew": dl > 0,
        }

    RENDER_FNS = {
        "onet-1905-analyze-record-test-data-issue": fn_render_tr,
        "onet-20388-evaluate-laboratory-safety-compliance-standards": fn_render_ls,
        "onet-20568-input-details-specimen-processing-analysis": fn_render_ps,
        "onet-22744-test-dosage-evaluation-instruments-survey": fn_render_dm,
        "onet-7536-study-economic-statistical-data-area": fn_render_es,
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
