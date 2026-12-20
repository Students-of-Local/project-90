#!/usr/bin/env python3
"""Clean-room independent verifier for med-uscdi-v4-data-class-compliance."""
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
  "med-uscdi-v4-data-class-compliance": "med-uscdi-v4-data-class-compliance",
  "med-vcf-multiallelic-left-norm": "med-vcf-multiallelic-left-norm",
  "med-vcf-trio-mendelian-violation": "med-vcf-trio-mendelian-violation",
  "med-vcf-v43-header-column-lint": "med-vcf-v43-header-column-lint",
  "med-vitals-flowsheet-unit-scrubber": "med-vitals-flowsheet-unit-scrubber",
  "med-who-atc-7char-hierarchy-ddd": "med-who-atc-7char-hierarchy-ddd",
  "med-whodrug-c3-b3-medication-join": "med-whodrug-c3-b3-medication-join",
  "med-x12-276-277-claim-status-pair": "med-x12-276-277-claim-status-pair",
  "med-x12-820-premium-remit-tieout": "med-x12-820-premium-remit-tieout",
  "onet-12929-prepare-reports-recommendations-upon-research": "onet-12929-prepare-reports-recommendations-upon-research",
  "onet-1511-write-technical-papers-reports-prepare": "onet-1511-write-technical-papers-reports-prepare",
  "onet-15232-establish-monitor-quality-assurance-programs": "onet-15232-establish-monitor-quality-assurance-programs",
  "onet-1561-maintain-files-hazardous-waste-databases": "onet-1561-maintain-files-hazardous-waste-databases",
  "onet-16795-analyze-large-molecular-datasets-raw": "onet-16795-analyze-large-molecular-datasets-raw",
  "onet-16832-maintain-laboratory-notebooks-record-research": "onet-16832-maintain-laboratory-notebooks-record-research",
  "onet-16968-review-data-contract-laboratories-accuracy": "onet-16968-review-data-contract-laboratories-accuracy",
  "onet-16979-compile-laboratory-test-data-perform": "onet-16979-compile-laboratory-test-data-perform",
  "onet-17178-review-cases-analyzing-autopsies-laboratory": "onet-17178-review-cases-analyzing-autopsies-laboratory",
  "onet-17190-write-pathology-reports-summarizing-analyses": "onet-17190-write-pathology-reports-summarizing-analyses",
  "onet-17218-design-use-surveillance-tools-screening": "onet-17218-design-use-surveillance-tools-screening"
}
REQ_FIELDS = {
  "med-uscdi-v4-data-class-compliance": [
    "classes",
    "present_c",
    "bad_vocab"
  ],
  "med-vcf-multiallelic-left-norm": [
    "sites",
    "multi_cnt",
    "split_rec"
  ],
  "med-vcf-trio-mendelian-violation": [
    "variants",
    "mend_err",
    "max_bps"
  ],
  "med-vcf-v43-header-column-lint": [
    "sites",
    "called_gt",
    "bad_ref"
  ],
  "med-vitals-flowsheet-unit-scrubber": [
    "temp_f_x10",
    "wt_lb_x10",
    "ht_in_x10"
  ],
  "med-who-atc-7char-hierarchy-ddd": [
    "qty_mg",
    "ddd_mg",
    "pat_days"
  ],
  "med-whodrug-c3-b3-medication-join": [
    "cm_rows",
    "coded_c3",
    "unmapped"
  ],
  "med-x12-276-277-claim-status-pair": [
    "x12_pair"
  ],
  "med-x12-820-premium-remit-tieout": [
    "x12_820"
  ],
  "onet-12929-prepare-reports-recommendations-upon-research": [
    "studies",
    "sig_cnt",
    "rec_cnt"
  ],
  "onet-1511-write-technical-papers-reports-prepare": [
    "specs",
    "approved",
    "rev_cnt"
  ],
  "onet-15232-establish-monitor-quality-assurance-programs": [
    "runs",
    "pass_runs",
    "drift_cnt"
  ],
  "onet-1561-maintain-files-hazardous-waste-databases": [
    "drums",
    "manifested",
    "exp_limit",
    "max_exp"
  ],
  "onet-16795-analyze-large-molecular-datasets-raw": [
    "samples",
    "qc_pass",
    "feat_k"
  ],
  "onet-16832-maintain-laboratory-notebooks-record-research": [
    "entries",
    "witnessed",
    "dated"
  ],
  "onet-16968-review-data-contract-laboratories-accuracy": [
    "batches",
    "acc_ok",
    "reg_ok"
  ],
  "onet-16979-compile-laboratory-test-data-perform": [
    "samples",
    "low_cnt",
    "high_cnt"
  ],
  "onet-17178-review-cases-analyzing-autopsies-laboratory": [
    "cases",
    "closed",
    "tox_pend"
  ],
  "onet-17190-write-pathology-reports-summarizing-analyses": [
    "specs",
    "signed",
    "turn_days",
    "max_days"
  ],
  "onet-17218-design-use-surveillance-tools-screening": [
    "screened",
    "pos_cnt",
    "alert_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-uscdi-v4-data-class-compliance": [
    "bad_vocab",
    "classes",
    "present_c"
  ],
  "med-vcf-multiallelic-left-norm": [
    "multi_cnt",
    "sites",
    "split_rec"
  ],
  "med-vcf-trio-mendelian-violation": [
    "max_bps",
    "mend_err",
    "variants"
  ],
  "med-vcf-v43-header-column-lint": [
    "bad_ref",
    "called_gt",
    "sites"
  ],
  "med-vitals-flowsheet-unit-scrubber": [
    "ht_in_x10",
    "temp_f_x10",
    "wt_lb_x10"
  ],
  "med-who-atc-7char-hierarchy-ddd": [
    "ddd_mg",
    "pat_days",
    "qty_mg"
  ],
  "med-whodrug-c3-b3-medication-join": [
    "cm_rows",
    "coded_c3",
    "unmapped"
  ],
  "med-x12-276-277-claim-status-pair": [
    "x12_pair"
  ],
  "med-x12-820-premium-remit-tieout": [
    "x12_820"
  ],
  "onet-12929-prepare-reports-recommendations-upon-research": [
    "rec_cnt",
    "sig_cnt",
    "studies"
  ],
  "onet-1511-write-technical-papers-reports-prepare": [
    "approved",
    "rev_cnt",
    "specs"
  ],
  "onet-15232-establish-monitor-quality-assurance-programs": [
    "drift_cnt",
    "pass_runs",
    "runs"
  ],
  "onet-1561-maintain-files-hazardous-waste-databases": [
    "drums",
    "exp_limit",
    "manifested",
    "max_exp"
  ],
  "onet-16795-analyze-large-molecular-datasets-raw": [
    "feat_k",
    "qc_pass",
    "samples"
  ],
  "onet-16832-maintain-laboratory-notebooks-record-research": [
    "dated",
    "entries",
    "witnessed"
  ],
  "onet-16968-review-data-contract-laboratories-accuracy": [
    "acc_ok",
    "batches",
    "reg_ok"
  ],
  "onet-16979-compile-laboratory-test-data-perform": [
    "high_cnt",
    "low_cnt",
    "samples"
  ],
  "onet-17178-review-cases-analyzing-autopsies-laboratory": [
    "cases",
    "closed",
    "tox_pend"
  ],
  "onet-17190-write-pathology-reports-summarizing-analyses": [
    "max_days",
    "signed",
    "specs",
    "turn_days"
  ],
  "onet-17218-design-use-surveillance-tools-screening": [
    "alert_bps",
    "pos_cnt",
    "screened"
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
        "usc_v4": "med-uscdi-v4-data-class-compliance",
        "vcf_nrm": "med-vcf-multiallelic-left-norm",
        "vcf_tri": "med-vcf-trio-mendelian-violation",
        "vcf_hdr": "med-vcf-v43-header-column-lint",
        "vit_scb": "med-vitals-flowsheet-unit-scrubber",
    }

    def fn_check_usc_v4(tid, d, u):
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
        n = u.int_in(d["classes"], 1, 100)
        p = u.int_in(d["present_c"], 0, 100)
        b = u.int_in(d["bad_vocab"], 0, 100)
        if any(x is None for x in (n, p, b)) or p > n or b > p:
            return u.inv(tid, "bad_input")
        gap = n - p
        good = p - b
        rate = rhe(10000 * good, n)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_cls": gap,
            "ok_bps": rate,
            "uscdi_ok": n - good == 0,
        }

    def fn_check_vcf_nrm(tid, d, u):
        def he(n, q):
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
        s = u.int_in(d["sites"], 1, 10**7)
        m = u.int_in(d["multi_cnt"], 0, 10**7)
        r = u.int_in(d["split_rec"], 0, 10**8)
        if any(v is None for v in (s, m, r)) or m > s or r < m:
            return u.inv(tid, "bad_input")
        inc = r - m
        tot = s + inc
        rate = he(10000 * m, s)
        return {
            "task_id": tid,
            "status": "valid",
            "out_records": tot,
            "added_rec": inc,
            "multi_bps": rate,
        }

    def fn_check_vcf_tri(tid, d, u):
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
        v = u.int_in(d["variants"], 1, 10**8)
        e = u.int_in(d["mend_err"], 0, 10**8)
        m = u.int_in(d["max_bps"], 1, 2000)
        if any(x is None for x in (v, e, m)) or e > v:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * e, v)
        good = v - e
        return {
            "task_id": tid,
            "status": "valid",
            "err_bps": rate,
            "clean_var": good,
            "trio_pass": not (rate > m),
        }

    def fn_check_vcf_hdr(tid, d, u):
        def he(n, q):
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
        s = u.int_in(d["sites"], 1, 10**8)
        c = u.int_in(d["called_gt"], 0, 10**8)
        b = u.int_in(d["bad_ref"], 0, 10**8)
        if any(v is None for v in (s, c, b)) or c > s or b > s:
            return u.inv(tid, "bad_input")
        rate = he(10000 * c, s)
        ok = (b == 0) and (not (rate < 9500))
        return {
            "task_id": tid,
            "status": "valid",
            "call_bps": rate,
            "bad_ref": b,
            "vcf_pass": ok,
        }

    def fn_check_vit_scb(tid, d, u):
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
        f = u.int_in(d["temp_f_x10"], 850, 1150)
        w = u.int_in(d["wt_lb_x10"], 10, 10000)
        h = u.int_in(d["ht_in_x10"], 100, 1000)
        if any(x is None for x in (f, w, h)):
            return u.inv(tid, "bad_input")
        c = rhe(5 * (f - 320), 9)
        kg = rhe(4536 * w, 10000)
        cm = rhe(254 * h, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "temp_c_x10": c,
            "wt_kg_x10": kg,
            "ht_cm_x10": cm,
            "fever": not (c < 380),
        }

    CHECK_FNS = {
        "med-uscdi-v4-data-class-compliance": fn_check_usc_v4,
        "med-vcf-multiallelic-left-norm": fn_check_vcf_nrm,
        "med-vcf-trio-mendelian-violation": fn_check_vcf_tri,
        "med-vcf-v43-header-column-lint": fn_check_vcf_hdr,
        "med-vitals-flowsheet-unit-scrubber": fn_check_vit_scb,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "who_ddd": "med-who-atc-7char-hierarchy-ddd",
        "who_drg": "med-whodrug-c3-b3-medication-join",
        "x12_276": "med-x12-276-277-claim-status-pair",
        "x12_820": "med-x12-820-premium-remit-tieout",
        "res_rec": "onet-12929-prepare-reports-recommendations-upon-research",
    }

    def fn_check_who_ddd(tid, d, u):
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
        q = u.int_in(d["qty_mg"], 1, 10**9)
        m = u.int_in(d["ddd_mg"], 1, 10**6)
        p = u.int_in(d["pat_days"], 1, 10**6)
        if any(x is None for x in (q, m, p)):
            return u.inv(tid, "bad_input")
        tot = rhe(10 * q, m)
        rate = rhe(1000 * q, p * m)
        return {
            "task_id": tid,
            "status": "valid",
            "ddd_x10": tot,
            "ddd_100bd_x10": rate,
        }

    def fn_check_who_drg(tid, d, u):
        def he(n, q):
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
        r = u.int_in(d["cm_rows"], 1, 10**6)
        c = u.int_in(d["coded_c3"], 0, 10**6)
        k = u.int_in(d["unmapped"], 0, 10**6)
        if any(v is None for v in (r, c, k)) or r - c != k:
            return u.inv(tid, "bad_input")
        rate = he(10000 * c, r)
        return {
            "task_id": tid,
            "status": "valid",
            "coded_bps": rate,
            "unmapped": k,
            "tied": k <= 0,
        }

    def fn_check_x12_276(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["x12_pair"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in body.split(";"):
            it = seg.strip()
            ep = it.find("=")
            if ep <= 0:
                return u.inv(tid, "bad_input")
            k = it[:ep].strip()
            v = it[ep + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if len(mp) != 2 or "inq" not in mp or "rsp" not in mp:
            return u.inv(tid, "bad_input")
        in_s = mp["inq"]
        while in_s.endswith("~"):
            in_s = in_s[:-1]
        in_rows = in_s.split("~")
        if len(in_rows) < 1 or len(in_rows) > 30:
            return u.inv(tid, "bad_input")
        in_set = set()
        for r in in_rows:
            ps = r.strip().split("*")
            if len(ps) != 3 or ps[0] != "TRN" or ps[1] != "1":
                return u.inv(tid, "bad_input")
            cid = ps[2]
            if len(cid) < 1 or len(cid) > 24 or cid in in_set:
                return u.inv(tid, "bad_input")
            for c in cid:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
            in_set.add(cid)
        rp_map = {}
        if mp["rsp"] != "none":
            rs = mp["rsp"]
            while rs.endswith("~"):
                rs = rs[:-1]
            rrows = rs.split("~")
            if len(rrows) < 2 or (len(rrows) & 1) == 1 or len(rrows) > 60:
                return u.inv(tid, "bad_input")
            idx = 0
            while idx < len(rrows):
                a = rrows[idx].strip().split("*")
                b = rrows[idx + 1].strip().split("*")
                if len(a) != 3 or a[0] != "TRN" or a[1] != "2":
                    return u.inv(tid, "bad_input")
                cid = a[2]
                if len(cid) < 1 or len(cid) > 24 or cid in rp_map:
                    return u.inv(tid, "bad_input")
                for c in cid:
                    if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                        return u.inv(tid, "bad_input")
                if len(b) != 2 or b[0] != "STC":
                    return u.inv(tid, "bad_input")
                col = b[1].find(":")
                if col != 2 or b[1].find(":", col + 1) != -1:
                    return u.inv(tid, "bad_input")
                cat = b[1][:2]
                num = b[1][3:]
                if not cat.isalnum() or len(num) < 1 or len(num) > 4 or not u.digits(num):
                    return u.inv(tid, "bad_input")
                rp_map[cid] = b[1]
                idx += 2
        rows_out = []
        miss_out = []
        for cid in sorted(in_set):
            if cid in rp_map:
                rows_out.append(cid + "=" + rp_map[cid])
            else:
                miss_out.append(cid)
        extra = 0
        for cid in rp_map:
            if cid not in in_set:
                extra += 1
        return {
            "task_id": tid,
            "status": "valid",
            "matched_count": len(rows_out),
            "orphan_rsp_count": extra,
            "missing_ids": miss_out,
            "corr_rows": rows_out,
            "all_paired": (len(miss_out) == 0) and (extra == 0),
        }

    def fn_check_x12_820(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["x12_820"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        while body.endswith("~"):
            body = body[:-1]
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in body.split("~")]
        if len(parts) < 3:
            return u.inv(tid, "bad_input")
        hdr = parts[0].split("*")
        if len(hdr) != 2 or hdr[0] != "BPR":
            return u.inv(tid, "bad_input")
        hdr_amt = u.csv_int(hdr[1], 0, 10**11)
        if hdr_amt is None:
            return u.inv(tid, "bad_input")
        pos = 1
        mems = set()
        paid_tot = 0
        bad_m = []
        n = len(parts)
        while pos < n:
            p1 = parts[pos].split("*")
            if len(p1) != 2 or p1[0] != "ENT":
                return u.inv(tid, "bad_input")
            m_id = p1[1]
            if len(m_id) < 1 or len(m_id) > 20 or m_id in mems:
                return u.inv(tid, "bad_input")
            for c in m_id:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
            if pos + 1 >= n:
                return u.inv(tid, "bad_input")
            p2 = parts[pos + 1].split("*")
            if len(p2) != 3 or p2[0] != "RMR":
                return u.inv(tid, "bad_input")
            b_amt = u.csv_int(p2[1], 1, 10**10)
            p_amt = u.csv_int(p2[2], 0, 10**10)
            if b_amt is None or p_amt is None:
                return u.inv(tid, "bad_input")
            a_amt = 0
            pos += 2
            if pos < n and parts[pos][:4] == "ADX*":
                p3 = parts[pos].split("*")
                if len(p3) != 2 or p3[0] != "ADX":
                    return u.inv(tid, "bad_input")
                a_amt = u.csv_int(p3[1], -10**9, 10**9)
                if a_amt is None:
                    return u.inv(tid, "bad_input")
                pos += 1
            mems.add(m_id)
            if len(mems) > 20:
                return u.inv(tid, "bad_input")
            paid_tot += p_amt
            if b_amt + a_amt != p_amt:
                bad_m.append(m_id)
        if len(mems) == 0:
            return u.inv(tid, "bad_input")
        diff = hdr_amt - paid_tot
        return {
            "task_id": tid,
            "status": "valid",
            "member_count": len(mems),
            "sum_paid_cents": paid_tot,
            "bpr_var_cents": diff,
            "out_of_balance": sorted(bad_m),
            "tied": (diff == 0) and (len(bad_m) == 0),
        }

    def fn_check_res_rec(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["studies"], 1, 10000)
        s = u.int_in(d["sig_cnt"], 0, 10000)
        r = u.int_in(d["rec_cnt"], 0, 10000)
        if any(x is None for x in (n, s, r)) or s > n:
            return u.inv(tid, "bad_input")
        rate = he(10000 * s, n)
        ok = (not (rate < 5000)) and (r > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "sig_bps": rate,
            "rec_cnt": r,
            "strong_ev": ok,
        }

    CHECK_FNS = {
        "med-who-atc-7char-hierarchy-ddd": fn_check_who_ddd,
        "med-whodrug-c3-b3-medication-join": fn_check_who_drg,
        "med-x12-276-277-claim-status-pair": fn_check_x12_276,
        "med-x12-820-premium-remit-tieout": fn_check_x12_820,
        "onet-12929-prepare-reports-recommendations-upon-research": fn_check_res_rec,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "tec_pap": "onet-1511-write-technical-papers-reports-prepare",
        "lab_qa": "onet-15232-establish-monitor-quality-assurance-programs",
        "haz_db": "onet-1561-maintain-files-hazardous-waste-databases",
        "mol_dat": "onet-16795-analyze-large-molecular-datasets-raw",
        "eln_nb": "onet-16832-maintain-laboratory-notebooks-record-research",
    }

    def fn_check_tec_pap(tid, d, u):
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
        s = u.int_in(d["specs"], 1, 10000)
        a = u.int_in(d["approved"], 0, 10000)
        r = u.int_in(d["rev_cnt"], 0, 10**5)
        if any(x is None for x in (s, a, r)) or a > s:
            return u.inv(tid, "bad_input")
        pend = s - a
        rate = rhe(10000 * a, s)
        per = rhe(10 * r, s)
        return {
            "task_id": tid,
            "status": "valid",
            "draft_cnt": pend,
            "app_bps": rate,
            "avg_rev_x10": per,
        }

    def fn_check_lab_qa(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["runs"], 1, 10**6)
        p = u.int_in(d["pass_runs"], 0, 10**6)
        k = u.int_in(d["drift_cnt"], 0, 10**6)
        if any(v is None for v in (n, p, k)) or p > n or k > n:
            return u.inv(tid, "bad_input")
        bad = n - p
        rate = he(10000 * p, n)
        ok = (k == 0) and (not (rate < 9500))
        return {
            "task_id": tid,
            "status": "valid",
            "fail_runs": bad,
            "pass_bps": rate,
            "qa_green": ok,
        }

    def fn_check_haz_db(tid, d, u):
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
        n = u.int_in(d["drums"], 1, 10**5)
        m = u.int_in(d["manifested"], 0, 10**5)
        l = u.int_in(d["exp_limit"], 1, 10**5)
        e = u.int_in(d["max_exp"], 0, 10**5)
        if any(x is None for x in (n, m, l, e)) or m > n:
            return u.inv(tid, "bad_input")
        gap = n - m
        rate = rhe(10000 * e, l)
        ok = (gap == 0) and (not (e > l))
        return {
            "task_id": tid,
            "status": "valid",
            "unmanifest": gap,
            "exp_bps": rate,
            "safe_ehs": ok,
        }

    def fn_check_mol_dat(tid, d, u):
        def he(n, q):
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
        s = u.int_in(d["samples"], 1, 10**6)
        q = u.int_in(d["qc_pass"], 0, 10**6)
        f = u.int_in(d["feat_k"], 1, 10**5)
        if any(v is None for v in (s, q, f)) or q > s:
            return u.inv(tid, "bad_input")
        rate = he(10000 * q, s)
        tot = f * q
        return {
            "task_id": tid,
            "status": "valid",
            "qc_bps": rate,
            "cells_k": tot,
            "cohort_ok": not (rate < 8500),
        }

    def fn_check_eln_nb(tid, d, u):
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
        n = u.int_in(d["entries"], 1, 10**5)
        w = u.int_in(d["witnessed"], 0, 10**5)
        t = u.int_in(d["dated"], 0, 10**5)
        if any(x is None for x in (n, w, t)) or w > n or t > n:
            return u.inv(tid, "bad_input")
        gap = n - w
        rate = rhe(10000 * w, n)
        return {
            "task_id": tid,
            "status": "valid",
            "unwitnessed": gap,
            "wit_bps": rate,
            "glp_ready": (gap + (n - t)) == 0,
        }

    CHECK_FNS = {
        "onet-1511-write-technical-papers-reports-prepare": fn_check_tec_pap,
        "onet-15232-establish-monitor-quality-assurance-programs": fn_check_lab_qa,
        "onet-1561-maintain-files-hazardous-waste-databases": fn_check_haz_db,
        "onet-16795-analyze-large-molecular-datasets-raw": fn_check_mol_dat,
        "onet-16832-maintain-laboratory-notebooks-record-research": fn_check_eln_nb,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "cro_rev": "onet-16968-review-data-contract-laboratories-accuracy",
        "lab_cmp": "onet-16979-compile-laboratory-test-data-perform",
        "aut_rev": "onet-17178-review-cases-analyzing-autopsies-laboratory",
        "pth_rpt": "onet-17190-write-pathology-reports-summarizing-analyses",
        "sur_tol": "onet-17218-design-use-surveillance-tools-screening",
    }

    def fn_check_cro_rev(tid, d, u):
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
        n = u.int_in(d["batches"], 1, 10**5)
        a = u.int_in(d["acc_ok"], 0, 10**5)
        r = u.int_in(d["reg_ok"], 0, 10**5)
        if any(x is None for x in (n, a, r)) or a > n or r > n:
            return u.inv(tid, "bad_input")
        ok_b = a if a < r else r
        rate = rhe(10000 * ok_b, n)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_batches": ok_b,
            "pass_bps": rate,
            "cro_clear": n - ok_b == 0,
        }

    def fn_check_lab_cmp(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["samples"], 1, 10**6)
        l = u.int_in(d["low_cnt"], 0, 10**6)
        h = u.int_in(d["high_cnt"], 0, 10**6)
        if any(v is None for v in (n, l, h)) or h + l > n:
            return u.inv(tid, "bad_input")
        abn = h + l
        ok_n = n - abn
        rate = he(10000 * abn, n)
        return {
            "task_id": tid,
            "status": "valid",
            "normal_cnt": ok_n,
            "abn_bps": rate,
            "all_normal": abn <= 0,
        }

    def fn_check_aut_rev(tid, d, u):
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
        n = u.int_in(d["cases"], 1, 10**5)
        c = u.int_in(d["closed"], 0, 10**5)
        t = u.int_in(d["tox_pend"], 0, 10**5)
        if any(x is None for x in (n, c, t)) or c + t > n:
            return u.inv(tid, "bad_input")
        rem = n - c
        rate = rhe(10000 * c, n)
        return {
            "task_id": tid,
            "status": "valid",
            "open_cases": rem,
            "close_bps": rate,
            "tox_blocked": t != 0,
        }

    def fn_check_pth_rpt(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["specs"], 1, 10**5)
        s = u.int_in(d["signed"], 0, 10**5)
        t = u.int_in(d["turn_days"], 1, 100)
        m = u.int_in(d["max_days"], 1, 100)
        if any(v is None for v in (n, s, t, m)) or s > n:
            return u.inv(tid, "bad_input")
        rem = n - s
        rate = he(10000 * s, n)
        ok = (rem == 0) and (not (t > m))
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": rem,
            "sign_bps": rate,
            "sla_met": ok,
        }

    def fn_check_sur_tol(tid, d, u):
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
        n = u.int_in(d["screened"], 1, 10**7)
        p = u.int_in(d["pos_cnt"], 0, 10**7)
        a = u.int_in(d["alert_bps"], 1, 5000)
        if any(x is None for x in (n, p, a)) or p > n:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * p, n)
        neg = n - p
        return {
            "task_id": tid,
            "status": "valid",
            "pos_bps": rate,
            "neg_cnt": neg,
            "outbreak_alert": not (rate < a),
        }

    CHECK_FNS = {
        "onet-16968-review-data-contract-laboratories-accuracy": fn_check_cro_rev,
        "onet-16979-compile-laboratory-test-data-perform": fn_check_lab_cmp,
        "onet-17178-review-cases-analyzing-autopsies-laboratory": fn_check_aut_rev,
        "onet-17190-write-pathology-reports-summarizing-analyses": fn_check_pth_rpt,
        "onet-17218-design-use-surveillance-tools-screening": fn_check_sur_tol,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "EHR clinical export dataset vs USCDI v4 required vocabularies & classes": "med-uscdi-v4-data-class-compliance",
  "Multiallelic & un-normalized VCF records + FASTA ref to canonical split": "med-vcf-multiallelic-left-norm",
  "Family trio VCF (Proband/Mother/Father) + PED file to Mendelian error %": "med-vcf-trio-mendelian-violation",
  "VCF v4.2/v4.3 variant file metadata headers, REF/ALT & GT call-rate lint": "med-vcf-v43-header-column-lint",
  "EHR vital-signs flowsheet export to F/C, lb/kg, in/cm & timestamp lint": "med-vitals-flowsheet-unit-scrubber",
  "WHO ATC 7-char classification parser & Defined Daily Dose (DDD) unit calc": "med-who-atc-7char-hierarchy-ddd",
  "Clinical trial CM medication log to WHODrug C3/B3 ATC & drug-code tieout": "med-whodrug-c3-b3-medication-join",
  "X12 276 Claim Status Inquiry & 277 Response TRN/STC correlation table": "med-x12-276-277-claim-status-pair",
  "X12 820 Payroll/Group Premium Remittance RMR/ENT/ADX member tieout": "med-x12-820-premium-remit-tieout",
  "Prepare reports or recommendations, based upon research outcomes": "onet-12929-prepare-reports-recommendations-upon-research",
  "Write technical papers or reports or prepare standards and specifications for processes, facilities, products": "onet-1511-write-technical-papers-reports-prepare",
  "Establish or monitor quality assurance programs or activities to ensure the accuracy of laboratory results": "onet-15232-establish-monitor-quality-assurance-programs",
  "Maintain files, such as hazardous waste databases, chemical usage data, personnel exposure information": "onet-1561-maintain-files-hazardous-waste-databases",
  "Analyze large molecular datasets": "onet-16795-analyze-large-molecular-datasets-raw",
  "Maintain laboratory notebooks that record research methods, procedures, and results": "onet-16832-maintain-laboratory-notebooks-record-research",
  "Review data from contract laboratories to ensure accuracy and regulatory compliance": "onet-16968-review-data-contract-laboratories-accuracy",
  "Compile laboratory test data and perform appropriate analyses": "onet-16979-compile-laboratory-test-data-perform",
  "Review cases by analyzing autopsies, laboratory findings, or case investigation reports": "onet-17178-review-cases-analyzing-autopsies-laboratory",
  "Write pathology reports summarizing analyses, results, and conclusions": "onet-17190-write-pathology-reports-summarizing-analyses",
  "Design or use surveillance tools, such as screening, lab reports, and vital records, to identify health risks": "onet-17218-design-use-surveillance-tools-screening"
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
