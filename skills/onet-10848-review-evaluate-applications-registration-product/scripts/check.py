#!/usr/bin/env python3
"""Clean-room independent verifier for onet-10848-review-evaluate-applications-registration-product."""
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
  "onet-10848-review-evaluate-applications-registration-product": "onet-10848-review-evaluate-applications-registration-product",
  "onet-1210-monitor-event-compliance-applicable-regulations": "onet-1210-monitor-event-compliance-applicable-regulations",
  "onet-1298-develop-standards-guidelines-use-acquisition": "onet-1298-develop-standards-guidelines-use-acquisition",
  "onet-15407-review-statistical-studies-technological-advances": "onet-15407-review-statistical-studies-technological-advances",
  "onet-15414-review-quality-documentation-regulatory-submissio": "onet-15414-review-quality-documentation-regulatory-submissio",
  "onet-15437-prepare-environmental-permit-applications-complia": "onet-15437-prepare-environmental-permit-applications-complia",
  "onet-15471-review-biomass-operations-performance-specificati": "onet-15471-review-biomass-operations-performance-specificati",
  "onet-15518-check-hydroelectric-operations-compliance-prescri": "onet-15518-check-hydroelectric-operations-compliance-prescri",
  "onet-18037-review-regulatory-agency-submission-timeliness": "onet-18037-review-regulatory-agency-submission-timeliness",
  "onet-18038-review-marketing-literature-user-manuals": "onet-18038-review-marketing-literature-user-manuals",
  "onet-18043-establish-publishing-document-submissions-hardcop": "onet-18043-establish-publishing-document-submissions-hardcop",
  "onet-18051-review-product-promotional-labeling-batch": "onet-18051-review-product-promotional-labeling-batch",
  "onet-18053-compile-maintain-regulatory-documentation-databas": "onet-18053-compile-maintain-regulatory-documentation-databas",
  "onet-18068-develop-track-quality-metrics": "onet-18068-develop-track-quality-metrics",
  "onet-18070-review-adverse-drug-reactions-file": "onet-18070-review-adverse-drug-reactions-file",
  "onet-18893-review-employer-practices-employee-data": "onet-18893-review-employer-practices-employee-data",
  "onet-18971-develop-recommend-network-security-measures": "onet-18971-develop-recommend-network-security-measures",
  "onet-19003-analyze-report-computer-network-security": "onet-19003-analyze-report-computer-network-security",
  "onet-21353-monitor-product-import-export-compliance": "onet-21353-monitor-product-import-export-compliance",
  "onet-21447-evaluate-applications-records-documents-gather": "onet-21447-evaluate-applications-records-documents-gather"
}
REQ_FIELDS = {
  "onet-10848-review-evaluate-applications-registration-product": [
    "apps_cnt",
    "sds_ok",
    "lab_ok",
    "ban_hits"
  ],
  "onet-1210-monitor-event-compliance-applicable-regulations": [
    "chk_tot",
    "chk_ok",
    "sat_bps",
    "viol_cnt"
  ],
  "onet-1298-develop-standards-guidelines-use-acquisition": [
    "reqs_tot",
    "reqs_cov",
    "rev_mo",
    "vuln_gap"
  ],
  "onet-15407-review-statistical-studies-technological-advances": [
    "stud_cnt",
    "peer_ok",
    "rep_ok",
    "min_n"
  ],
  "onet-15414-review-quality-documentation-regulatory-submissio": [
    "docs_req",
    "docs_ok",
    "sign_ok",
    "cap_open"
  ],
  "onet-15437-prepare-environmental-permit-applications-complia": [
    "em_ppm",
    "cap_ppm",
    "samp_cnt",
    "days_rem"
  ],
  "onet-15471-review-biomass-operations-performance-specificati": [
    "eff_bps",
    "min_bps",
    "nox_ppm",
    "nox_cap"
  ],
  "onet-15518-check-hydroelectric-operations-compliance-prescri": [
    "flow_cfs",
    "min_cfs",
    "max_cfs",
    "head_ft"
  ],
  "onet-18037-review-regulatory-agency-submission-timeliness": [
    "sub_cnt",
    "on_time",
    "acc_ok",
    "comp_ok"
  ],
  "onet-18038-review-marketing-literature-user-manuals": [
    "pcs_cnt",
    "clm_ok",
    "warn_ok",
    "err_cnt"
  ],
  "onet-18043-establish-publishing-document-submissions-hardcop": [
    "files_tot",
    "ectd_ok",
    "pdf_ok",
    "toc_err"
  ],
  "onet-18051-review-product-promotional-labeling-batch": [
    "lots_cnt",
    "lbl_ok",
    "spec_ok",
    "dev_cnt"
  ],
  "onet-18053-compile-maintain-regulatory-documentation-databas": [
    "rec_tot",
    "idx_ok",
    "exp_rec",
    "dup_rec"
  ],
  "onet-18068-develop-track-quality-metrics": [
    "lots_tot",
    "pass_lots",
    "def_cnt",
    "target_bps"
  ],
  "onet-18070-review-adverse-drug-reactions-file": [
    "ser_cnt",
    "filed_15d",
    "non_ser",
    "late_cnt"
  ],
  "onet-18893-review-employer-practices-employee-data": [
    "emp_cnt",
    "wage_ok",
    "ot_err",
    "miss_brk"
  ],
  "onet-18971-develop-recommend-network-security-measures": [
    "seg_cnt",
    "fw_ok",
    "ids_ok",
    "open_hi"
  ],
  "onet-19003-analyze-report-computer-network-security": [
    "alrt_cnt",
    "conf_brc",
    "cont_cnt",
    "rpt_hrs"
  ],
  "onet-21353-monitor-product-import-export-compliance": [
    "shp_cnt",
    "hts_ok",
    "lic_ok",
    "hold_cnt"
  ],
  "onet-21447-evaluate-applications-records-documents-gather": [
    "crit_req",
    "crit_met",
    "liab_flg",
    "doc_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-10848-review-evaluate-applications-registration-product": [
    "apps_cnt",
    "ban_hits",
    "lab_ok",
    "sds_ok"
  ],
  "onet-1210-monitor-event-compliance-applicable-regulations": [
    "chk_ok",
    "chk_tot",
    "sat_bps",
    "viol_cnt"
  ],
  "onet-1298-develop-standards-guidelines-use-acquisition": [
    "reqs_cov",
    "reqs_tot",
    "rev_mo",
    "vuln_gap"
  ],
  "onet-15407-review-statistical-studies-technological-advances": [
    "min_n",
    "peer_ok",
    "rep_ok",
    "stud_cnt"
  ],
  "onet-15414-review-quality-documentation-regulatory-submissio": [
    "cap_open",
    "docs_ok",
    "docs_req",
    "sign_ok"
  ],
  "onet-15437-prepare-environmental-permit-applications-complia": [
    "cap_ppm",
    "days_rem",
    "em_ppm",
    "samp_cnt"
  ],
  "onet-15471-review-biomass-operations-performance-specificati": [
    "eff_bps",
    "min_bps",
    "nox_cap",
    "nox_ppm"
  ],
  "onet-15518-check-hydroelectric-operations-compliance-prescri": [
    "flow_cfs",
    "head_ft",
    "max_cfs",
    "min_cfs"
  ],
  "onet-18037-review-regulatory-agency-submission-timeliness": [
    "acc_ok",
    "comp_ok",
    "on_time",
    "sub_cnt"
  ],
  "onet-18038-review-marketing-literature-user-manuals": [
    "clm_ok",
    "err_cnt",
    "pcs_cnt",
    "warn_ok"
  ],
  "onet-18043-establish-publishing-document-submissions-hardcop": [
    "ectd_ok",
    "files_tot",
    "pdf_ok",
    "toc_err"
  ],
  "onet-18051-review-product-promotional-labeling-batch": [
    "dev_cnt",
    "lbl_ok",
    "lots_cnt",
    "spec_ok"
  ],
  "onet-18053-compile-maintain-regulatory-documentation-databas": [
    "dup_rec",
    "exp_rec",
    "idx_ok",
    "rec_tot"
  ],
  "onet-18068-develop-track-quality-metrics": [
    "def_cnt",
    "lots_tot",
    "pass_lots",
    "target_bps"
  ],
  "onet-18070-review-adverse-drug-reactions-file": [
    "filed_15d",
    "late_cnt",
    "non_ser",
    "ser_cnt"
  ],
  "onet-18893-review-employer-practices-employee-data": [
    "emp_cnt",
    "miss_brk",
    "ot_err",
    "wage_ok"
  ],
  "onet-18971-develop-recommend-network-security-measures": [
    "fw_ok",
    "ids_ok",
    "open_hi",
    "seg_cnt"
  ],
  "onet-19003-analyze-report-computer-network-security": [
    "alrt_cnt",
    "conf_brc",
    "cont_cnt",
    "rpt_hrs"
  ],
  "onet-21353-monitor-product-import-export-compliance": [
    "hold_cnt",
    "hts_ok",
    "lic_ok",
    "shp_cnt"
  ],
  "onet-21447-evaluate-applications-records-documents-gather": [
    "crit_met",
    "crit_req",
    "doc_cnt",
    "liab_flg"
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

    def fn_check_haz_reg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["apps_cnt"], 1, 5000)
        s = u.int_in(d["sds_ok"], 0, 5000)
        l = u.int_in(d["lab_ok"], 0, 5000)
        b = u.int_in(d["ban_hits"], 0, 5000)
        if any(x is None for x in (a, s, l, b)) or s > a or l > a:
            return u.inv(tid, "bad_input")
        g1 = a - s
        g2 = a - l
        return {
            "task_id": tid,
            "status": "valid",
            "miss_sds": g1,
            "miss_lab": g2,
            "reg_pass": (g1 + g2 + b) == 0,
        }

    def fn_check_evt_cmp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["chk_tot"], 1, 500)
        o = u.int_in(d["chk_ok"], 0, 500)
        s = u.int_in(d["sat_bps"], 0, 10000)
        v = u.int_in(d["viol_cnt"], 0, 500)
        if any(x is None for x in (t, o, s, v)) or o > t:
            return u.inv(tid, "bad_input")
        gap = t - o
        rate = rhe(o * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_gap": gap,
            "chk_bps": rate,
            "evt_pass": (gap + v) == 0 and (s > 7999),
        }

    def fn_check_sw_std(tid, d, u):
        def rhe(n, q):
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
        t = u.int_in(d["reqs_tot"], 1, 500)
        c = u.int_in(d["reqs_cov"], 0, 500)
        m = u.int_in(d["rev_mo"], 1, 60)
        v = u.int_in(d["vuln_gap"], 0, 500)
        if any(x is None for x in (t, c, m, v)) or c > t:
            return u.inv(tid, "bad_input")
        rem = t - c
        pct = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_req": rem,
            "cov_bps": pct,
            "std_pass": (rem + v) == 0 and (m < 13),
        }

    def fn_check_stat_rev(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stud_cnt"], 1, 1000)
        p = u.int_in(d["peer_ok"], 0, 1000)
        r = u.int_in(d["rep_ok"], 0, 1000)
        n = u.int_in(d["min_n"], 1, 10**6)
        if any(x is None for x in (s, p, r, n)) or p > s or r > s:
            return u.inv(tid, "bad_input")
        gap = s - p
        rate = rhe(p * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "unpeer": gap,
            "peer_bps": rate,
            "rev_pass": (gap + (s - r)) == 0 and (n > 29),
        }

    def fn_check_qa_subm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["docs_req"], 1, 1000)
        o = u.int_in(d["docs_ok"], 0, 1000)
        s = u.int_in(d["sign_ok"], 0, 1000)
        c = u.int_in(d["cap_open"], 0, 500)
        if any(x is None for x in (r, o, s, c)) or o > r or s > o:
            return u.inv(tid, "bad_input")
        d1 = r - o
        d2 = o - s
        return {
            "task_id": tid,
            "status": "valid",
            "doc_gap": d1,
            "unsign": d2,
            "subm_ok": (d1 + d2 + c) == 0,
        }

    CHECK_FNS = {
        "onet-10848-review-evaluate-applications-registration-product": fn_check_haz_reg,
        "onet-1210-monitor-event-compliance-applicable-regulations": fn_check_evt_cmp,
        "onet-1298-develop-standards-guidelines-use-acquisition": fn_check_sw_std,
        "onet-15407-review-statistical-studies-technological-advances": fn_check_stat_rev,
        "onet-15414-review-quality-documentation-regulatory-submissio": fn_check_qa_subm,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_env_prm(tid, d, u):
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
        e = u.int_in(d["em_ppm"], 0, 100000)
        c = u.int_in(d["cap_ppm"], 1, 100000)
        s = u.int_in(d["samp_cnt"], 1, 5000)
        r = u.int_in(d["days_rem"], 0, 3650)
        if any(x is None for x in (e, c, s, r)):
            return u.inv(tid, "bad_input")
        ex = e - c if e > c else 0
        rt = rhe(e * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "over_ppm": ex,
            "ratio_bps": rt,
            "perm_ok": (ex == 0) and (r > 29),
        }

    def fn_check_bio_ops(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["eff_bps"], 0, 10000)
        b = u.int_in(d["min_bps"], 1000, 10000)
        x = u.int_in(d["nox_ppm"], 0, 10000)
        y = u.int_in(d["nox_cap"], 1, 10000)
        if any(v is None for v in (a, b, x, y)):
            return u.inv(tid, "bad_input")
        g1 = b - a if b > a else 0
        g2 = x - y if x > y else 0
        return {
            "task_id": tid,
            "status": "valid",
            "eff_gap": g1,
            "nox_over": g2,
            "bio_pass": (g1 + g2) == 0,
        }

    def fn_check_hyd_ops(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flow_cfs"], 0, 10**6)
        lo = u.int_in(d["min_cfs"], 1, 10**5)
        hi = u.int_in(d["max_cfs"], 10, 10**6)
        h = u.int_in(d["head_ft"], 1, 5000)
        if any(x is None for x in (f, lo, hi, h)) or lo > hi:
            return u.inv(tid, "bad_input")
        d1 = lo - f if lo > f else 0
        d2 = f - hi if f > hi else 0
        return {
            "task_id": tid,
            "status": "valid",
            "under_cfs": d1,
            "over_cfs": d2,
            "hydro_ok": (d1 + d2) == 0,
        }

    def fn_check_reg_tim(tid, d, u):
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
        s = u.int_in(d["sub_cnt"], 1, 2000)
        t = u.int_in(d["on_time"], 0, 2000)
        a = u.int_in(d["acc_ok"], 0, 2000)
        c = u.int_in(d["comp_ok"], 0, 2000)
        if any(x is None for x in (s, t, a, c)) or t > s or a > s or c > s:
            return u.inv(tid, "bad_input")
        late = s - t
        pct = rhe(t * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "late_cnt": late,
            "ot_bps": pct,
            "tim_pass": (late + (s - a) + (s - c)) == 0,
        }

    def fn_check_mkt_rev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pcs_cnt"], 1, 2000)
        c = u.int_in(d["clm_ok"], 0, 2000)
        w = u.int_in(d["warn_ok"], 0, 2000)
        e = u.int_in(d["err_cnt"], 0, 2000)
        if any(x is None for x in (p, c, w, e)) or c > p or w > p:
            return u.inv(tid, "bad_input")
        g1 = p - c
        g2 = p - w
        return {
            "task_id": tid,
            "status": "valid",
            "bad_clm": g1,
            "miss_warn": g2,
            "mkt_pass": (g1 + g2 + e) == 0,
        }

    CHECK_FNS = {
        "onet-15437-prepare-environmental-permit-applications-complia": fn_check_env_prm,
        "onet-15471-review-biomass-operations-performance-specificati": fn_check_bio_ops,
        "onet-15518-check-hydroelectric-operations-compliance-prescri": fn_check_hyd_ops,
        "onet-18037-review-regulatory-agency-submission-timeliness": fn_check_reg_tim,
        "onet-18038-review-marketing-literature-user-manuals": fn_check_mkt_rev,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_pub_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_tot"], 1, 5000)
        e = u.int_in(d["ectd_ok"], 0, 5000)
        p = u.int_in(d["pdf_ok"], 0, 5000)
        t = u.int_in(d["toc_err"], 0, 5000)
        if any(x is None for x in (f, e, p, t)) or e > f or p > f:
            return u.inv(tid, "bad_input")
        d1 = f - e
        d2 = f - p
        return {
            "task_id": tid,
            "status": "valid",
            "bad_ectd": d1,
            "bad_pdf": d2,
            "pub_pass": (d1 + d2 + t) == 0,
        }

    def fn_check_lbl_bat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["lots_cnt"], 1, 5000)
        l = u.int_in(d["lbl_ok"], 0, 5000)
        s = u.int_in(d["spec_ok"], 0, 5000)
        v = u.int_in(d["dev_cnt"], 0, 5000)
        if any(x is None for x in (n, l, s, v)) or l > n or s > n:
            return u.inv(tid, "bad_input")
        g1 = n - l
        g2 = n - s
        return {
            "task_id": tid,
            "status": "valid",
            "bad_lbl": g1,
            "bad_spec": g2,
            "lot_pass": (g1 + g2 + v) == 0,
        }

    def fn_check_reg_db(tid, d, u):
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
        t = u.int_in(d["rec_tot"], 1, 50000)
        i = u.int_in(d["idx_ok"], 0, 50000)
        e = u.int_in(d["exp_rec"], 0, 50000)
        p = u.int_in(d["dup_rec"], 0, 50000)
        if any(x is None for x in (t, i, e, p)) or i > t or e > t:
            return u.inv(tid, "bad_input")
        gap = t - i
        rate = rhe(i * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unidx": gap,
            "idx_bps": rate,
            "db_pass": (gap + e + p) == 0,
        }

    def fn_check_qa_met(tid, d, u):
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
        t = u.int_in(d["lots_tot"], 1, 50000)
        p = u.int_in(d["pass_lots"], 0, 50000)
        c = u.int_in(d["def_cnt"], 0, 50000)
        g = u.int_in(d["target_bps"], 5000, 10000)
        if any(x is None for x in (t, p, c, g)) or p > t:
            return u.inv(tid, "bad_input")
        bad = t - p
        yld = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_lots": bad,
            "yield_bps": yld,
            "met_pass": (not (yld < g)) and (c == 0),
        }

    def fn_check_adr_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["ser_cnt"], 0, 5000)
        f = u.int_in(d["filed_15d"], 0, 5000)
        n = u.int_in(d["non_ser"], 0, 10000)
        l = u.int_in(d["late_cnt"], 0, 5000)
        if any(x is None for x in (s, f, n, l)) or f > s:
            return u.inv(tid, "bad_input")
        gap = s - f
        all_c = s + n
        return {
            "task_id": tid,
            "status": "valid",
            "miss_15d": gap,
            "tot_adr": all_c,
            "adr_pass": (gap + l) == 0,
        }

    CHECK_FNS = {
        "onet-18043-establish-publishing-document-submissions-hardcop": fn_check_pub_sub,
        "onet-18051-review-product-promotional-labeling-batch": fn_check_lbl_bat,
        "onet-18053-compile-maintain-regulatory-documentation-databas": fn_check_reg_db,
        "onet-18068-develop-track-quality-metrics": fn_check_qa_met,
        "onet-18070-review-adverse-drug-reactions-file": fn_check_adr_rpt,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_emp_cmp(tid, d, u):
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
        e = u.int_in(d["emp_cnt"], 1, 50000)
        w = u.int_in(d["wage_ok"], 0, 50000)
        o = u.int_in(d["ot_err"], 0, 50000)
        b = u.int_in(d["miss_brk"], 0, 50000)
        if any(x is None for x in (e, w, o, b)) or w > e:
            return u.inv(tid, "bad_input")
        gap = e - w
        rate = rhe(w * 10000, e)
        return {
            "task_id": tid,
            "status": "valid",
            "under_paid": gap,
            "wage_bps": rate,
            "emp_pass": (gap + o + b) == 0,
        }

    def fn_check_net_sec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["seg_cnt"], 1, 2000)
        f = u.int_in(d["fw_ok"], 0, 2000)
        i = u.int_in(d["ids_ok"], 0, 2000)
        h = u.int_in(d["open_hi"], 0, 2000)
        if any(x is None for x in (s, f, i, h)) or f > s or i > s:
            return u.inv(tid, "bad_input")
        g1 = s - f
        g2 = s - i
        return {
            "task_id": tid,
            "status": "valid",
            "no_fw": g1,
            "no_ids": g2,
            "net_pass": (g1 + g2 + h) == 0,
        }

    def fn_check_net_brc(tid, d, u):
        def rhe(n, q):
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
        a = u.int_in(d["alrt_cnt"], 1, 100000)
        b = u.int_in(d["conf_brc"], 0, 10000)
        c = u.int_in(d["cont_cnt"], 0, 10000)
        h = u.int_in(d["rpt_hrs"], 1, 720)
        if any(x is None for x in (a, b, c, h)) or b > a or c > b:
            return u.inv(tid, "bad_input")
        rem = b - c
        pct = rhe(b * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "uncont": rem,
            "brc_bps": pct,
            "resp_ok": (rem == 0) and (h < 25),
        }

    def fn_check_imp_exp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["shp_cnt"], 1, 20000)
        h = u.int_in(d["hts_ok"], 0, 20000)
        l = u.int_in(d["lic_ok"], 0, 20000)
        k = u.int_in(d["hold_cnt"], 0, 20000)
        if any(x is None for x in (s, h, l, k)) or h > s or l > s or k > s:
            return u.inv(tid, "bad_input")
        d1 = s - h
        d2 = s - l
        return {
            "task_id": tid,
            "status": "valid",
            "bad_hts": d1,
            "bad_lic": d2,
            "trade_ok": (d1 + d2 + k) == 0,
        }

    def fn_check_elig_ev(tid, d, u):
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
        r = u.int_in(d["crit_req"], 1, 200)
        m = u.int_in(d["crit_met"], 0, 200)
        f = u.int_in(d["liab_flg"], 0, 100)
        c = u.int_in(d["doc_cnt"], 1, 500)
        if any(x is None for x in (r, m, f, c)) or m > r:
            return u.inv(tid, "bad_input")
        gap = r - m
        rate = rhe(m * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "crit_gap": gap,
            "met_bps": rate,
            "elig_ok": (gap + f) == 0,
        }

    CHECK_FNS = {
        "onet-18893-review-employer-practices-employee-data": fn_check_emp_cmp,
        "onet-18971-develop-recommend-network-security-measures": fn_check_net_sec,
        "onet-19003-analyze-report-computer-network-security": fn_check_net_brc,
        "onet-21353-monitor-product-import-export-compliance": fn_check_imp_exp,
        "onet-21447-evaluate-applications-records-documents-gather": fn_check_elig_ev,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Review and evaluate applications for registration of products containing dangerous materials": "onet-10848-review-evaluate-applications-registration-product",
  "Monitor event activities to ensure compliance with applicable regulations and laws, satisfaction of participants": "onet-1210-monitor-event-compliance-applicable-regulations",
  "Develop standards and guidelines for the use and acquisition of software and to protect vulnerable information": "onet-1298-develop-standards-guidelines-use-acquisition",
  "Review statistical studies, technological advances": "onet-15407-review-statistical-studies-technological-advances",
  "Review quality documentation necessary for regulatory submissions and inspections": "onet-15414-review-quality-documentation-regulatory-submissio",
  "Prepare environmental permit applications or compliance reports": "onet-15437-prepare-environmental-permit-applications-complia",
  "Review biomass operations performance specifications to ensure compliance with regulatory requirements": "onet-15471-review-biomass-operations-performance-specificati",
  "Check hydroelectric operations for compliance with prescribed operating limits": "onet-15518-check-hydroelectric-operations-compliance-prescri",
  "Review all regulatory agency submission materials to ensure timeliness, accuracy, comprehensiveness": "onet-18037-review-regulatory-agency-submission-timeliness",
  "Review materials such as marketing literature or user manuals to ensure that regulatory agency requirements are met": "onet-18038-review-marketing-literature-user-manuals",
  "Establish procedures or systems for publishing document submissions in hardcopy or electronic formats": "onet-18043-establish-publishing-document-submissions-hardcop",
  "Review product promotional materials, labeling, batch records, specification sheets": "onet-18051-review-product-promotional-labeling-batch",
  "Compile and maintain regulatory documentation databases or systems": "onet-18053-compile-maintain-regulatory-documentation-databas",
  "Develop or track quality metrics": "onet-18068-develop-track-quality-metrics",
  "Review adverse drug reactions and file all related reports in accordance with regulatory agency guidelines": "onet-18070-review-adverse-drug-reactions-file",
  "Review employer practices or employee data to ensure compliance with contracts on matters such as wages, hours": "onet-18893-review-employer-practices-employee-data",
  "Develop or recommend network security measures": "onet-18971-develop-recommend-network-security-measures",
  "Analyze and report computer network security breaches or attempted breaches": "onet-19003-analyze-report-computer-network-security",
  "Monitor product import or export processes to ensure compliance with regulatory or legal requirements": "onet-21353-monitor-product-import-export-compliance",
  "Evaluate applications, records, or documents to gather information about eligibility or liability issues": "onet-21447-evaluate-applications-records-documents-gather"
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
