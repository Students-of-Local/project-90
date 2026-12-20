#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16782-prepare-summary-statistics-regarding-human."""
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
  "onet-16782-prepare-summary-statistics-regarding-human": "onet-16782-prepare-summary-statistics-regarding-human",
  "onet-16786-develop-new-software-applications-customize": "onet-16786-develop-new-software-applications-customize",
  "onet-16787-develop-data-models-databases": "onet-16787-develop-data-models-databases",
  "onet-16791-compile-data-use-gene-expression": "onet-16791-compile-data-use-gene-expression",
  "onet-16807-maintain-accurate-laboratory-records-data": "onet-16807-maintain-accurate-laboratory-records-data",
  "onet-16812-design-databases-mutagenesis-libraries": "onet-16812-design-databases-mutagenesis-libraries",
  "onet-16814-compile-analyze-molecular-cellular-experimental": "onet-16814-compile-analyze-molecular-cellular-experimental",
  "onet-16824-design-maintain-genetics-computer-databases": "onet-16824-design-maintain-genetics-computer-databases",
  "onet-16943-prepare-reports-recommendations-transportation-pl": "onet-16943-prepare-reports-recommendations-transportation-pl",
  "onet-16944-produce-environmental-documents-environmental-ass": "onet-16944-produce-environmental-documents-environmental-ass",
  "onet-16964-write-technical-reports-documentation-deviation": "onet-16964-write-technical-reports-documentation-deviation",
  "onet-16969-prepare-review-required-method-transfer": "onet-16969-prepare-review-required-method-transfer",
  "onet-16972-monitor-testing-tests-performed-according": "onet-16972-monitor-testing-tests-performed-according",
  "onet-16974-interpret-test-results-compare-them": "onet-16974-interpret-test-results-compare-them",
  "onet-16977-complete-documentation-support-testing-data": "onet-16977-complete-documentation-support-testing-data",
  "onet-16982-maintain-records-survey-data": "onet-16982-maintain-records-survey-data",
  "onet-16983-document-methods-used-write-technical": "onet-16983-document-methods-used-write-technical",
  "onet-16992-evaluate-remote-sensing-project-requirements": "onet-16992-evaluate-remote-sensing-project-requirements",
  "onet-22115-calculate-latitudes-longitudes-angles-areas": "onet-22115-calculate-latitudes-longitudes-angles-areas",
  "onet-22127-prepare-cost-estimates-mapping-projects": "onet-22127-prepare-cost-estimates-mapping-projects"
}
REQ_FIELDS = {
  "onet-16782-prepare-summary-statistics-regarding-human": [
    "reads_k",
    "mapped_k",
    "min_bps"
  ],
  "onet-16786-develop-new-software-applications-customize": [
    "reqs",
    "done_reqs",
    "bugs_open"
  ],
  "onet-16787-develop-data-models-databases": [
    "tables",
    "indexed",
    "orphan_fk"
  ],
  "onet-16791-compile-data-use-gene-expression": [
    "counts",
    "min_expr"
  ],
  "onet-16807-maintain-accurate-laboratory-records-data": [
    "samples",
    "signed",
    "temp_ok"
  ],
  "onet-16812-design-databases-mutagenesis-libraries": [
    "sites",
    "aa_opts",
    "screen_cov"
  ],
  "onet-16814-compile-analyze-molecular-cellular-experimental": [
    "ctrl_val",
    "treat_val",
    "min_fold_x10"
  ],
  "onet-16824-design-maintain-genetics-computer-databases": [
    "variants",
    "annotated",
    "dup_vars"
  ],
  "onet-16943-prepare-reports-recommendations-transportation-pl": [
    "vol_vph",
    "cap_vph"
  ],
  "onet-16944-produce-environmental-documents-environmental-ass": [
    "sections",
    "complete",
    "pub_comments"
  ],
  "onet-16964-write-technical-reports-documentation-deviation": [
    "batches",
    "deviations",
    "crit_dev"
  ],
  "onet-16969-prepare-review-required-method-transfer": [
    "send_val",
    "recv_val",
    "max_diff"
  ],
  "onet-16972-monitor-testing-tests-performed-according": [
    "tests",
    "on_spec",
    "min_bps"
  ],
  "onet-16974-interpret-test-results-compare-them": [
    "reading",
    "lcl",
    "ucl"
  ],
  "onet-16977-complete-documentation-support-testing-data": [
    "packets",
    "signed",
    "qc_ok"
  ],
  "onet-16982-maintain-records-survey-data": [
    "points",
    "verified",
    "err_pts"
  ],
  "onet-16983-document-methods-used-write-technical": [
    "methods",
    "peer_rev",
    "citations"
  ],
  "onet-16992-evaluate-remote-sensing-project-requirements": [
    "area_km2",
    "swath_km",
    "pass_km",
    "days_cap"
  ],
  "onet-22115-calculate-latitudes-longitudes-angles-areas": [
    "width_m",
    "height_m",
    "scale_den"
  ],
  "onet-22127-prepare-cost-estimates-mapping-projects": [
    "km2",
    "cents_km2",
    "mob_cents",
    "bud_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16782-prepare-summary-statistics-regarding-human": [
    "mapped_k",
    "min_bps",
    "reads_k"
  ],
  "onet-16786-develop-new-software-applications-customize": [
    "bugs_open",
    "done_reqs",
    "reqs"
  ],
  "onet-16787-develop-data-models-databases": [
    "indexed",
    "orphan_fk",
    "tables"
  ],
  "onet-16791-compile-data-use-gene-expression": [
    "counts",
    "min_expr"
  ],
  "onet-16807-maintain-accurate-laboratory-records-data": [
    "samples",
    "signed",
    "temp_ok"
  ],
  "onet-16812-design-databases-mutagenesis-libraries": [
    "aa_opts",
    "screen_cov",
    "sites"
  ],
  "onet-16814-compile-analyze-molecular-cellular-experimental": [
    "ctrl_val",
    "min_fold_x10",
    "treat_val"
  ],
  "onet-16824-design-maintain-genetics-computer-databases": [
    "annotated",
    "dup_vars",
    "variants"
  ],
  "onet-16943-prepare-reports-recommendations-transportation-pl": [
    "cap_vph",
    "vol_vph"
  ],
  "onet-16944-produce-environmental-documents-environmental-ass": [
    "complete",
    "pub_comments",
    "sections"
  ],
  "onet-16964-write-technical-reports-documentation-deviation": [
    "batches",
    "crit_dev",
    "deviations"
  ],
  "onet-16969-prepare-review-required-method-transfer": [
    "max_diff",
    "recv_val",
    "send_val"
  ],
  "onet-16972-monitor-testing-tests-performed-according": [
    "min_bps",
    "on_spec",
    "tests"
  ],
  "onet-16974-interpret-test-results-compare-them": [
    "lcl",
    "reading",
    "ucl"
  ],
  "onet-16977-complete-documentation-support-testing-data": [
    "packets",
    "qc_ok",
    "signed"
  ],
  "onet-16982-maintain-records-survey-data": [
    "err_pts",
    "points",
    "verified"
  ],
  "onet-16983-document-methods-used-write-technical": [
    "citations",
    "methods",
    "peer_rev"
  ],
  "onet-16992-evaluate-remote-sensing-project-requirements": [
    "area_km2",
    "days_cap",
    "pass_km",
    "swath_km"
  ],
  "onet-22115-calculate-latitudes-longitudes-angles-areas": [
    "height_m",
    "scale_den",
    "width_m"
  ],
  "onet-22127-prepare-cost-estimates-mapping-projects": [
    "bud_cents",
    "cents_km2",
    "km2",
    "mob_cents"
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

    def fn_check_gsta(tid, d, u):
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
        r = u.int_in(d["reads_k"], 1, 10**8)
        m = u.int_in(d["mapped_k"], 0, 10**8)
        f = u.int_in(d["min_bps"], 0, 10000)
        if any(x is None for x in (r, m, f)) or m > r:
            return u.inv(tid, "bad_input")
        bps = rhe(m * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped_k": r - m,
            "map_bps": bps,
            "qc_pass": bps >= f,
        }

    def fn_check_sapp(tid, d, u):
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
        n = u.int_in(d["reqs"], 1, 10000)
        k = u.int_in(d["done_reqs"], 0, 10000)
        b = u.int_in(d["bugs_open"], 0, 10000)
        if any(v is None for v in (n, k, b)) or k > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rem_reqs": n - k,
            "done_bps": he(k * 10000, n),
            "ship_ready": (k == n) and (b == 0),
        }

    def fn_check_dmod(tid, d, u):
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
        t = u.int_in(d["tables"], 1, 10000)
        i = u.int_in(d["indexed"], 0, 10000)
        o = u.int_in(d["orphan_fk"], 0, 10000)
        if any(x is None for x in (t, i, o)) or i > t:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed": t - i,
            "idx_bps": rhe(i * 10000, t),
            "schema_ok": (t == i) and (o == 0),
        }

    def fn_check_gex(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["counts"]
        thr = u.int_in(d["min_expr"], 1, 10**6)
        if thr is None or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        tot = 0
        hits = 0
        for item in seq:
            v = u.int_in(item, 0, 10**7)
            if v is None:
                return u.inv(tid, "bad_input")
            tot += v
            if v >= thr:
                hits += 1
        return {
            "task_id": tid,
            "status": "valid",
            "gene_cnt": len(seq),
            "expressed_cnt": hits,
            "total_reads": tot,
        }

    def fn_check_lrec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["samples"], 1, 10000)
        s = u.int_in(d["signed"], 0, 10000)
        t = d["temp_ok"]
        if n is None or s is None or s > n or type(t) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": n - s,
            "glp_valid": (n == s) and t,
        }

    CHECK_FNS = {
        "onet-16782-prepare-summary-statistics-regarding-human": fn_check_gsta,
        "onet-16786-develop-new-software-applications-customize": fn_check_sapp,
        "onet-16787-develop-data-models-databases": fn_check_dmod,
        "onet-16791-compile-data-use-gene-expression": fn_check_gex,
        "onet-16807-maintain-accurate-laboratory-records-data": fn_check_lrec,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_mdb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sites"], 1, 6)
        a = u.int_in(d["aa_opts"], 2, 20)
        c = u.int_in(d["screen_cov"], 1, 10)
        if any(v is None for v in (s, a, c)):
            return u.inv(tid, "bad_input")
        sz = 1
        for _ in range(s):
            sz *= a
        return {
            "task_id": tid,
            "status": "valid",
            "lib_size": sz,
            "colonies_req": sz * c,
        }

    def fn_check_mexp(tid, d, u):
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
        c = u.int_in(d["ctrl_val"], 1, 10**7)
        t = u.int_in(d["treat_val"], 0, 10**7)
        m = u.int_in(d["min_fold_x10"], 10, 1000)
        if any(x is None for x in (c, t, m)):
            return u.inv(tid, "bad_input")
        fx = rhe(t * 10, c)
        return {
            "task_id": tid,
            "status": "valid",
            "delta": t - c,
            "fold_x10": fx,
            "hit": fx >= m,
        }

    def fn_check_gdb(tid, d, u):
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
        n = u.int_in(d["variants"], 1, 10**7)
        a = u.int_in(d["annotated"], 0, 10**7)
        du = u.int_in(d["dup_vars"], 0, 10**7)
        if any(v is None for v in (n, a, du)) or a > n or du > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unique_vars": n - du,
            "ann_bps": he(a * 10000, n),
            "clean_db": (a == n) and (du == 0),
        }

    def fn_check_tpln(tid, d, u):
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
        v = u.int_in(d["vol_vph"], 0, 100000)
        c = u.int_in(d["cap_vph"], 1, 100000)
        if v is None or c is None:
            return u.inv(tid, "bad_input")
        r = rhe(v * 100, c)
        if r < 60:
            g = "A"
        elif r < 80:
            g = "C"
        elif r < 100:
            g = "D"
        else:
            g = "F"
        return {
            "task_id": tid,
            "status": "valid",
            "vc_pct": r,
            "los": g,
            "congested": r >= 85,
        }

    def fn_check_edoc2(tid, d, u):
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
        s = u.int_in(d["sections"], 1, 1000)
        c = u.int_in(d["complete"], 0, 1000)
        p = u.int_in(d["pub_comments"], 0, 100000)
        if any(v is None for v in (s, c, p)) or c > s:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "remaining": s - c,
            "pct_done": he(c * 100, s),
            "ready_publish": (s == c) and (p == 0),
        }

    CHECK_FNS = {
        "onet-16812-design-databases-mutagenesis-libraries": fn_check_mdb,
        "onet-16814-compile-analyze-molecular-cellular-experimental": fn_check_mexp,
        "onet-16824-design-maintain-genetics-computer-databases": fn_check_gdb,
        "onet-16943-prepare-reports-recommendations-transportation-pl": fn_check_tpln,
        "onet-16944-produce-environmental-documents-environmental-ass": fn_check_edoc2,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_drpt(tid, d, u):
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
        b = u.int_in(d["batches"], 1, 10000)
        dv = u.int_in(d["deviations"], 0, 10000)
        c = u.int_in(d["crit_dev"], 0, 10000)
        if any(x is None for x in (b, dv, c)) or dv > b or c > dv:
            return u.inv(tid, "bad_input")
        r = rhe(dv * 10000, b)
        return {
            "task_id": tid,
            "status": "valid",
            "dev_bps": r,
            "capa_req": (c >= 1) or (r > 500),
        }

    def fn_check_mtrn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["send_val"], 0, 10**8)
        b = u.int_in(d["recv_val"], 0, 10**8)
        lim = u.int_in(d["max_diff"], 0, 10**7)
        if any(v is None for v in (a, b, lim)):
            return u.inv(tid, "bad_input")
        diff = a - b if a >= b else b - a
        return {
            "task_id": tid,
            "status": "valid",
            "abs_diff": diff,
            "transfer_pass": diff <= lim,
        }

    def fn_check_tmon(tid, d, u):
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
        n = u.int_in(d["tests"], 1, 100000)
        ok = u.int_in(d["on_spec"], 0, 100000)
        fl = u.int_in(d["min_bps"], 0, 10000)
        if any(x is None for x in (n, ok, fl)) or ok > n:
            return u.inv(tid, "bad_input")
        bps = he(ok * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "off_spec": n - ok,
            "spec_bps": bps,
            "compliant": bps >= fl,
        }

    def fn_check_clim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["reading"], -10**6, 10**6)
        lo = u.int_in(d["lcl"], -10**6, 10**6)
        hi = u.int_in(d["ucl"], -10**6, 10**6)
        if any(x is None for x in (v, lo, hi)) or lo > hi:
            return u.inv(tid, "bad_input")
        if v < lo:
            z, ok = "low", False
        elif v > hi:
            z, ok = "high", False
        else:
            z, ok = "in", True
        return {
            "task_id": tid,
            "status": "valid",
            "zone": z,
            "in_control": ok,
        }

    def fn_check_tdoc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["packets"], 1, 10000)
        s = u.int_in(d["signed"], 0, 10000)
        q = u.int_in(d["qc_ok"], 0, 10000)
        if any(v is None for v in (n, s, q)) or s > n or q > s:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_sign": n - s,
            "pending_qc": s - q,
            "closed": n == q,
        }

    CHECK_FNS = {
        "onet-16964-write-technical-reports-documentation-deviation": fn_check_drpt,
        "onet-16969-prepare-review-required-method-transfer": fn_check_mtrn,
        "onet-16972-monitor-testing-tests-performed-according": fn_check_tmon,
        "onet-16974-interpret-test-results-compare-them": fn_check_clim,
        "onet-16977-complete-documentation-support-testing-data": fn_check_tdoc,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_srec(tid, d, u):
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
        n = u.int_in(d["points"], 1, 10**6)
        v = u.int_in(d["verified"], 0, 10**6)
        e = u.int_in(d["err_pts"], 0, 10**6)
        if any(x is None for x in (n, v, e)) or v > n or e > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": n - v,
            "ver_bps": rhe(v * 10000, n),
            "clean_survey": (n == v) and (e == 0),
        }

    def fn_check_mdoc2(tid, d, u):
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
        m = u.int_in(d["methods"], 1, 1000)
        p = u.int_in(d["peer_rev"], 0, 1000)
        c = u.int_in(d["citations"], 0, 10000)
        if any(v is None for v in (m, p, c)) or p > m:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed": m - p,
            "cites_per_m": he(c, m),
            "pub_ready": (p == m) and (c >= m),
        }

    def fn_check_rsev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["area_km2"], 1, 10**7)
        w = u.int_in(d["swath_km"], 1, 500)
        p = u.int_in(d["pass_km"], 1, 5000)
        cap = u.int_in(d["days_cap"], 1, 365)
        if any(x is None for x in (a, w, p, cap)):
            return u.inv(tid, "bad_input")
        daily = w * p
        q, rem = divmod(a, daily)
        nd = q + (1 if rem else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "km2_per_day": daily,
            "days_req": nd,
            "feasible": nd <= cap,
        }

    def fn_check_mcal(tid, d, u):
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
        w = u.int_in(d["width_m"], 1, 10**6)
        h = u.int_in(d["height_m"], 1, 10**6)
        sc = u.int_in(d["scale_den"], 100, 10**7)
        if any(v is None for v in (w, h, sc)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "area_ha": rhe(w * h, 10000),
            "map_w_mm": rhe(w * 1000, sc),
            "map_h_mm": rhe(h * 1000, sc),
        }

    def fn_check_mest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["km2"], 1, 10**6)
        r = u.int_in(d["cents_km2"], 1, 10**8)
        m = u.int_in(d["mob_cents"], 0, 10**10)
        b = u.int_in(d["bud_cents"], 1, 10**12)
        if any(x is None for x in (k, r, m, b)):
            return u.inv(tid, "bad_input")
        est = k * r + m
        return {
            "task_id": tid,
            "status": "valid",
            "total_cents": est,
            "slack_cents": b - est,
            "in_budget": est <= b,
        }

    CHECK_FNS = {
        "onet-16982-maintain-records-survey-data": fn_check_srec,
        "onet-16983-document-methods-used-write-technical": fn_check_mdoc2,
        "onet-16992-evaluate-remote-sensing-project-requirements": fn_check_rsev,
        "onet-22115-calculate-latitudes-longitudes-angles-areas": fn_check_mcal,
        "onet-22127-prepare-cost-estimates-mapping-projects": fn_check_mest,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare summary statistics of information regarding human genomes": "onet-16782-prepare-summary-statistics-regarding-human",
  "Develop new software applications or customize existing applications to meet specific scientific project needs": "onet-16786-develop-new-software-applications-customize",
  "Develop data models and databases": "onet-16787-develop-data-models-databases",
  "Compile data for use in activities": "onet-16791-compile-data-use-gene-expression",
  "Maintain accurate laboratory records and data": "onet-16807-maintain-accurate-laboratory-records-data",
  "Design databases, such as mutagenesis libraries": "onet-16812-design-databases-mutagenesis-libraries",
  "Compile and analyze molecular or cellular experimental data and adjust experimental designs as necessary": "onet-16814-compile-analyze-molecular-cellular-experimental",
  "Design and maintain genetics computer databases": "onet-16824-design-maintain-genetics-computer-databases",
  "Prepare reports or recommendations on transportation planning": "onet-16943-prepare-reports-recommendations-transportation-pl",
  "Produce environmental documents, such as environmental assessments or environmental impact statements": "onet-16944-produce-environmental-documents-environmental-ass",
  "Write technical reports or documentation, such as deviation reports, testing protocols, and trend analyses": "onet-16964-write-technical-reports-documentation-deviation",
  "Prepare or review required method transfer documentation including technical transfer protocols or reports": "onet-16969-prepare-review-required-method-transfer",
  "Monitor testing procedures to ensure that all tests are performed according to established item specifications": "onet-16972-monitor-testing-tests-performed-according",
  "Interpret test results, compare them to established specifications and control limits": "onet-16974-interpret-test-results-compare-them",
  "Complete documentation needed to support testing procedures": "onet-16977-complete-documentation-support-testing-data",
  "Maintain records of survey data": "onet-16982-maintain-records-survey-data",
  "Document methods used and write technical reports containing information collected": "onet-16983-document-methods-used-write-technical",
  "Evaluate remote sensing project requirements to determine the types of equipment or computer software necessary": "onet-16992-evaluate-remote-sensing-project-requirements",
  "Calculate latitudes, longitudes, angles, areas, or other information for mapmaking": "onet-22115-calculate-latitudes-longitudes-angles-areas",
  "Prepare cost estimates for mapping projects": "onet-22127-prepare-cost-estimates-mapping-projects"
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
