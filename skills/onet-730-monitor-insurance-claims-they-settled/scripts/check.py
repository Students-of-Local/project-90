#!/usr/bin/env python3
"""Clean-room independent verifier for onet-730-monitor-insurance-claims-they-settled."""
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

    def fn_check_cq(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["claimed_usd"], 1, 10000000)
        s = u.int_in(d["settled_usd"], 0, 10000000)
        x = u.int_in(d["deduct_usd"], 0, 500000)
        if any(v is None for v in (c, s, x)) or s > c:
            return u.inv(tid, "bad_input")
        net = max(0, s - x)
        ratio = rhe(s * 10000, c)
        ok = not (ratio < 7500)
        return {
            "task_id": tid,
            "status": "valid",
            "payout_usd": net,
            "settle_bps": ratio,
            "equitable": ok,
        }

    def fn_check_qr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_cents"], 1, 5000000)
        n = u.int_in(d["units"], 1, 10000)
        m = u.int_in(d["markup_bps"], 0, 10000)
        if any(v is None for v in (b, n, m)):
            return u.inv(tid, "bad_input")
        gross = b * n
        tot = gross + rhe(gross * m, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_cents": gross,
            "quote_cents": tot,
            "high_margin": not (m < 1500),
        }

    def fn_check_cf(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["fields_tot"], 1, 500)
        f = u.int_in(d["filled_cnt"], 0, 500)
        a = u.int_in(d["docs_att"], 0, 100)
        if any(v is None for v in (t, f, a)) or f > t:
            return u.inv(tid, "bad_input")
        gap = t - f
        pct = rhe(f * 10000, t)
        rdy = False
        if gap == 0 and a > 0:
            rdy = True
        return {
            "task_id": tid,
            "status": "valid",
            "open_fields": gap,
            "fill_bps": pct,
            "form_ready": rdy,
        }

    def fn_check_aj(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["claimants"], 1, 50000)
        s = u.int_in(d["slots_day"], 1, 500)
        w = u.int_in(d["days_avail"], 1, 365)
        if any(v is None for v in (c, s, w)):
            return u.inv(tid, "bad_input")
        tot = s * w
        excess = max(0, c - tot)
        fits = not (c > tot)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_slots": tot,
            "backlog": excess,
            "fits_window": fits,
        }

    def fn_check_bp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["award_usd"], 1, 10000000)
        p = u.int_in(d["paid_usd"], 0, 10000000)
        w = u.int_in(d["weeks_left"], 1, 520)
        if any(v is None for v in (a, p, w)) or p > a:
            return u.inv(tid, "bad_input")
        bal = a - p
        wk = rhe(bal, w)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_usd": bal,
            "weekly_usd": wk,
            "fully_paid": not (bal > 0),
        }

    CHECK_FNS = {
        "onet-730-monitor-insurance-claims-they-settled": fn_check_cq,
        "onet-756-calculate-quote-rates-tours-stocks": fn_check_qr,
        "onet-788-complete-insurance-claim-forms": fn_check_cf,
        "onet-9740-schedule-benefits-claimants-adjudication-interview": fn_check_aj,
        "onet-9745-monitor-payments-benefits-throughout-duration": fn_check_bp,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_tk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["travelers"], 1, 1000)
        t = u.int_in(d["tickets_ok"], 0, 1000)
        p = u.int_in(d["policies_ok"], 0, 1000)
        if any(v is None for v in (n, t, p)) or t > n or p > n:
            return u.inv(tid, "bad_input")
        rem = 2 * n - t - p
        ready = (t == n) and (p == n)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_shortfall": rem,
            "pack_ready": ready,
        }

    def fn_check_rf(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["findings"], 1, 5000)
        c = u.int_in(d["cited_cnt"], 0, 5000)
        p = u.int_in(d["pages_n"], 1, 2000)
        if any(v is None for v in (f, c, p)) or c > f:
            return u.inv(tid, "bad_input")
        left = f - c
        rate = rhe(c * 10000, f)
        ok = False
        if left == 0 and p > 1:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "uncited_cnt": left,
            "cite_bps": rate,
            "report_ok": ok,
        }

    def fn_check_po(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["procs_n"], 1, 20000)
        l = u.int_in(d["logged_n"], 0, 20000)
        f = u.int_in(d["flagged_n"], 0, 20000)
        if any(v is None for v in (n, l, f)) or l > n or f > n:
            return u.inv(tid, "bad_input")
        rem = n - l
        clean = n - f
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_n": rem,
            "pass_bps": rhe(clean * 10000, n),
            "audit_ok": not (rem > 0 or f > 0),
        }

    def fn_check_sl(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["specimens"], 1, 50000)
        e = u.int_in(d["entered_n"], 0, 50000)
        x = u.int_in(d["dup_ids"], 0, 50000)
        if any(v is None for v in (s, e, x)) or e > s or x > e:
            return u.inv(tid, "bad_input")
        wait = s - e
        pct = rhe(e * 10000, s)
        ok = (wait == 0) and not (x > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": wait,
            "entry_bps": pct,
            "log_clean": ok,
        }

    def fn_check_pv(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["samples"], 1, 50000)
        m = u.int_in(d["matched_n"], 0, 50000)
        g = u.int_in(d["label_gaps"], 0, 50000)
        if any(v is None for v in (s, m, g)) or m > s or g > s:
            return u.inv(tid, "bad_input")
        diff = s - m
        bps = rhe(m * 10000, s)
        ok = False
        if diff == 0 and g == 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "mismatch_n": diff,
            "match_bps": bps,
            "verified": ok,
        }

    CHECK_FNS = {
        "onet-9753-assemble-issue-required-documentation-tickets": fn_check_tk,
        "onet-17242-prepare-comprehensive-interpretive-reports-findin": fn_check_rf,
        "onet-17248-document-performance-interpretation-outcomes-perf": fn_check_po,
        "onet-17392-input-details-specimens-logs-computer": fn_check_sl,
        "onet-17401-document-specimens-verifying-patients-specimens": fn_check_pv,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_cd(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clients_n"], 1, 10000)
        m = u.int_in(d["metrics_n"], 1, 200)
        s = u.int_in(d["score_sum"], 0, 1000000)
        if any(v is None for v in (c, m, s)) or s > c * 100:
            return u.inv(tid, "bad_input")
        mean = rhe(s, c)
        return {
            "task_id": tid,
            "status": "valid",
            "total_pts": c * m,
            "avg_score": mean,
            "above_target": not (mean < 80),
        }

    def fn_check_pg(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["goals_set"], 1, 500)
        m = u.int_in(d["goals_met"], 0, 500)
        k = u.int_in(d["sessions"], 1, 1000)
        if any(v is None for v in (s, m, k)) or m > s:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "goals_left": s - m,
            "met_bps": rate,
            "on_track": not (rate < 7000),
        }

    def fn_check_vc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["series_n"], 1, 50)
        p = u.int_in(d["points_n"], 1, 10000)
        a = u.int_in(d["axes_lbl"], 0, 20)
        if any(v is None for v in (s, p, a)):
            return u.inv(tid, "bad_input")
        marks = s * p
        dense = False
        if marks >= 501:
            dense = True
        return {
            "task_id": tid,
            "status": "valid",
            "total_marks": marks,
            "dense_plot": dense,
            "labels_ok": not (a < 2),
        }

    def fn_check_me(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tests_n"], 1, 50000)
        s = u.int_in(d["stored_n"], 0, 50000)
        a = u.int_in(d["abnorm_n"], 0, 50000)
        if any(v is None for v in (t, s, a)) or s > t or a > t:
            return u.inv(tid, "bad_input")
        rem = t - s
        rate = rhe(a * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "queue_left": rem,
            "abnorm_bps": rate,
            "entry_done": not (rem > 0),
        }

    def fn_check_ec(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["trials_n"], 1, 100000)
        i = u.int_in(d["in_spec"], 0, 100000)
        p = u.int_in(d["tol_ppm"], 0, 50000)
        if any(v is None for v in (t, i, p)) or i > t:
            return u.inv(tid, "bad_input")
        bad = t - i
        yld = rhe(i * 10000, t)
        good = False
        if bad == 0 and p <= 500:
            good = True
        return {
            "task_id": tid,
            "status": "valid",
            "out_spec": bad,
            "yield_bps": yld,
            "conforms": good,
        }

    CHECK_FNS = {
        "onet-17534-collect-compile-data-document-clients": fn_check_cd,
        "onet-17535-document-clients-progress-toward-meeting": fn_check_pg,
        "onet-17540-prepare-charts-graphs-visual-displays": fn_check_vc,
        "onet-1889-enter-data-analysis-medical-tests": fn_check_me,
        "onet-1904-analyze-results-tests-experiments-conformity": fn_check_ec,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_tr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["runs_n"], 1, 50000)
        p = u.int_in(d["pass_n"], 0, 50000)
        c = u.int_in(d["charts_n"], 0, 500)
        if any(v is None for v in (r, p, c)) or p > r:
            return u.inv(tid, "bad_input")
        bad = r - p
        bps = rhe(p * 10000, r)
        ok = False
        if bad == 0 and c > 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "fail_n": bad,
            "pass_rate_bps": bps,
            "issue_ready": ok,
        }

    def fn_check_ls(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["checks_n"], 1, 1000)
        p = u.int_in(d["passed_n"], 0, 1000)
        h = u.int_in(d["hazards_n"], 0, 500)
        if any(v is None for v in (c, p, h)) or p > c:
            return u.inv(tid, "bad_input")
        gap = c - p
        sc = rhe(p * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "gaps_n": gap,
            "score_bps": sc,
            "lab_compliant": not (gap > 0 or h > 0),
        }

    def fn_check_ps(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["batches"], 1, 500)
        a = u.int_in(d["aliquots"], 1, 50000)
        j = u.int_in(d["rejects"], 0, 50000)
        if any(v is None for v in (b, a, j)) or j > a:
            return u.inv(tid, "bad_input")
        keep = a - j
        bps = rhe(keep * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_cnt": keep,
            "yield_bps": bps,
            "batch_clean": not (j > 0),
        }

    def fn_check_dm(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ref_usv"], 1, 100000)
        m = u.int_in(d["meas_usv"], 0, 200000)
        t = u.int_in(d["tol_bps"], 10, 5000)
        if any(v is None for v in (r, m, t)):
            return u.inv(tid, "bad_input")
        gap = abs(m - r)
        bps = rhe(gap * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "drift_usv": gap,
            "drift_bps": bps,
            "in_cal": not (bps > t),
        }

    def fn_check_es(tid, d, u):
        def rhe(a, b):
            if a < 0:
                return -rhe(-a, b)
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["obs_cnt"], 1, 100000)
        s = u.int_in(d["sum_val"], -100000000, 100000000)
        b = u.int_in(d["base_val"], -1000000, 1000000)
        if any(v is None for v in (n, s, b)):
            return u.inv(tid, "bad_input")
        avg = rhe(s, n)
        dif = avg - b
        return {
            "task_id": tid,
            "status": "valid",
            "mean_val": avg,
            "delta_val": dif,
            "grew": avg > b,
        }

    CHECK_FNS = {
        "onet-1905-analyze-record-test-data-issue": fn_check_tr,
        "onet-20388-evaluate-laboratory-safety-compliance-standards": fn_check_ls,
        "onet-20568-input-details-specimen-processing-analysis": fn_check_ps,
        "onet-22744-test-dosage-evaluation-instruments-survey": fn_check_dm,
        "onet-7536-study-economic-statistical-data-area": fn_check_es,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare comprehensive interpretive reports of findings": "onet-17242-prepare-comprehensive-interpretive-reports-findin",
  "Document the performance, interpretation, or outcomes of all procedures performed": "onet-17248-document-performance-interpretation-outcomes-perf",
  "Input details of specimens into logs or computer systems": "onet-17392-input-details-specimens-logs-computer",
  "Document specimens by verifying patients' and specimens' information": "onet-17401-document-specimens-verifying-patients-specimens",
  "Collect and compile data to document clients' performance or assess program quality": "onet-17534-collect-compile-data-document-clients",
  "Document clients' progress toward meeting established treatment objectives": "onet-17535-document-clients-progress-toward-meeting",
  "Prepare charts, graphs, or other visual displays to communicate clients' performance information": "onet-17540-prepare-charts-graphs-visual-displays",
  "Enter data from analysis of medical tests or clinical results into computer for storage": "onet-1889-enter-data-analysis-medical-tests",
  "Analyze the results of tests or experiments to ensure conformity to specifications": "onet-1904-analyze-results-tests-experiments-conformity",
  "Analyze and record test data to issue reports that use charts, graphs, or narratives": "onet-1905-analyze-record-test-data-issue",
  "Evaluate laboratory safety procedures to ensure compliance with standards or to make improvements as needed": "onet-20388-evaluate-laboratory-safety-compliance-standards",
  "Input details of specimen processing, analysis": "onet-20568-input-details-specimen-processing-analysis",
  "Test dosage evaluation instruments and survey meters to ensure they are operating properly": "onet-22744-test-dosage-evaluation-instruments-survey",
  "Monitor insurance claims to ensure they are settled equitably for both the client and the insurer": "onet-730-monitor-insurance-claims-they-settled",
  "Study economic and statistical data in area of specialization, such as finance, labor, or agriculture": "onet-7536-study-economic-statistical-data-area",
  "Calculate and quote rates for tours, stocks, insurance policies, or other products or services": "onet-756-calculate-quote-rates-tours-stocks",
  "Complete insurance or other claim forms": "onet-788-complete-insurance-claim-forms",
  "Schedule benefits claimants for adjudication interviews to address questions of eligibility": "onet-9740-schedule-benefits-claimants-adjudication-interview",
  "Monitor the payments of benefits throughout the duration of a claim": "onet-9745-monitor-payments-benefits-throughout-duration",
  "Assemble and issue required documentation, such as tickets, travel insurance policies, or itineraries": "onet-9753-assemble-issue-required-documentation-tickets"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
