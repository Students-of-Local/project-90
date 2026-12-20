#!/usr/bin/env python3
"""Deterministic renderer for onet-10907-design-computer-simulations-model-physical."""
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
import sys

KEY_TO_TASK = {
  "onet-10907-design-computer-simulations-model-physical": "onet-10907-design-computer-simulations-model-physical",
  "onet-11066-develop-maintain-hygiene-programs-noise": "onet-11066-develop-maintain-hygiene-programs-noise",
  "onet-11075-develop-maintain-medical-monitoring-programs": "onet-11075-develop-maintain-medical-monitoring-programs",
  "onet-11082-maintain-required-environmental-records-documenta": "onet-11082-maintain-required-environmental-records-documenta",
  "onet-11088-prepare-review-specifications-orders-purchase": "onet-11088-prepare-review-specifications-orders-purchase",
  "onet-11091-examine-credentials-licenses-permits-compliance": "onet-11091-examine-credentials-licenses-permits-compliance",
  "onet-11097-prepare-documents-used-legal-proceedings": "onet-11097-prepare-documents-used-legal-proceedings",
  "onet-12952-prepare-manipulate-manage-extensive-databases": "onet-12952-prepare-manipulate-manage-extensive-databases",
  "onet-12955-perform-descriptive-multivariate-statistical-anal": "onet-12955-perform-descriptive-multivariate-statistical-anal",
  "onet-12956-verify-accuracy-validity-data-entered": "onet-12956-verify-accuracy-validity-data-entered",
  "onet-12957-prepare-tables-graphs-fact-sheets": "onet-12957-prepare-tables-graphs-fact-sheets",
  "onet-12958-edit-submit-protocols-required-research": "onet-12958-edit-submit-protocols-required-research",
  "onet-12962-perform-data-entry-clerical-required": "onet-12962-perform-data-entry-clerical-required",
  "onet-12963-design-create-special-programs-tasks": "onet-12963-design-create-special-programs-tasks",
  "onet-12964-code-data-preparation-computer-entry": "onet-12964-code-data-preparation-computer-entry",
  "onet-1340-write-technical-reports-documentation-handbooks": "onet-1340-write-technical-reports-documentation-handbooks",
  "onet-1341-analyze-project-requests-proposals-engineering": "onet-1341-analyze-project-requests-proposals-engineering",
  "onet-1346-maintain-records-performance-reports-future": "onet-1346-maintain-records-performance-reports-future",
  "onet-1354-prepare-specifications-purchases-equipment": "onet-1354-prepare-specifications-purchases-equipment",
  "onet-1363-compile-data-write-reports-regarding": "onet-1363-compile-data-write-reports-regarding"
}
REQ_FIELDS = {
  "onet-10907-design-computer-simulations-model-physical": [
    "rate_hz",
    "samples",
    "span_s"
  ],
  "onet-11066-develop-maintain-hygiene-programs-noise": [
    "workers",
    "stations",
    "supply_cents"
  ],
  "onet-11075-develop-maintain-medical-monitoring-programs": [
    "workers",
    "tests",
    "interval_days"
  ],
  "onet-11082-maintain-required-environmental-records-documenta": [
    "records",
    "retention_days",
    "required_days"
  ],
  "onet-11088-prepare-review-specifications-orders-purchase": [
    "unit_cents",
    "quantity",
    "budget_cents"
  ],
  "onet-11091-examine-credentials-licenses-permits-compliance": [
    "license_id",
    "issued_on",
    "expires_on",
    "hours_required",
    "hours_completed"
  ],
  "onet-11097-prepare-documents-used-legal-proceedings": [
    "page_count",
    "copy_count",
    "exhibit_count",
    "filed_on",
    "due_on"
  ],
  "onet-12952-prepare-manipulate-manage-extensive-databases": [
    "row_count",
    "column_count",
    "index_count",
    "bytes_per_cell"
  ],
  "onet-12955-perform-descriptive-multivariate-statistical-anal": [
    "count",
    "sum_x",
    "sum_x2",
    "sum_y",
    "sum_y2",
    "sum_xy"
  ],
  "onet-12956-verify-accuracy-validity-data-entered": [
    "total_rows",
    "error_rows",
    "corrected_rows"
  ],
  "onet-12957-prepare-tables-graphs-fact-sheets": [
    "chart",
    "hi",
    "lo",
    "n",
    "rid",
    "scale",
    "total"
  ],
  "onet-12958-edit-submit-protocols-required-research": [
    "appr",
    "appr_need",
    "due",
    "pid",
    "sec_done",
    "sec_total",
    "stage",
    "ver"
  ],
  "onet-12962-perform-data-entry-clerical-required": [
    "bid",
    "entered",
    "errors",
    "minutes",
    "mode",
    "records"
  ],
  "onet-12963-design-create-special-programs-tasks": [
    "checks",
    "fields",
    "kind",
    "prog",
    "rows_clean",
    "rows_drop",
    "rows_in"
  ],
  "onet-12964-code-data-preparation-computer-entry": [
    "ambiguous",
    "cid",
    "coded",
    "items",
    "reviewers",
    "scheme"
  ],
  "onet-1340-write-technical-reports-documentation-handbooks": [
    "rid",
    "planned",
    "done",
    "wps",
    "review_ch",
    "rate_c"
  ],
  "onet-1341-analyze-project-requests-proposals-engineering": [
    "pid",
    "est_c",
    "bud_c",
    "est_d",
    "due_d",
    "risk_bp"
  ],
  "onet-1346-maintain-records-performance-reports-future": [
    "rid",
    "periods",
    "on_time",
    "score",
    "max_sp"
  ],
  "onet-1354-prepare-specifications-purchases-equipment": [
    "sid",
    "unit_c",
    "qty",
    "tax_bp",
    "ship_c",
    "bud_c"
  ],
  "onet-1363-compile-data-write-reports-regarding": [
    "sid",
    "surveyed",
    "total",
    "load_kw",
    "cap_kw",
    "incidents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-10907-design-computer-simulations-model-physical": [
    "rate_hz",
    "samples",
    "span_s"
  ],
  "onet-11066-develop-maintain-hygiene-programs-noise": [
    "stations",
    "supply_cents",
    "workers"
  ],
  "onet-11075-develop-maintain-medical-monitoring-programs": [
    "interval_days",
    "tests",
    "workers"
  ],
  "onet-11082-maintain-required-environmental-records-documenta": [
    "records",
    "required_days",
    "retention_days"
  ],
  "onet-11088-prepare-review-specifications-orders-purchase": [
    "budget_cents",
    "quantity",
    "unit_cents"
  ],
  "onet-11091-examine-credentials-licenses-permits-compliance": [
    "expires_on",
    "hours_completed",
    "hours_required",
    "issued_on",
    "license_id"
  ],
  "onet-11097-prepare-documents-used-legal-proceedings": [
    "copy_count",
    "due_on",
    "exhibit_count",
    "filed_on",
    "page_count"
  ],
  "onet-12952-prepare-manipulate-manage-extensive-databases": [
    "bytes_per_cell",
    "column_count",
    "index_count",
    "row_count"
  ],
  "onet-12955-perform-descriptive-multivariate-statistical-anal": [
    "count",
    "sum_x",
    "sum_x2",
    "sum_xy",
    "sum_y",
    "sum_y2"
  ],
  "onet-12956-verify-accuracy-validity-data-entered": [
    "corrected_rows",
    "error_rows",
    "total_rows"
  ],
  "onet-12957-prepare-tables-graphs-fact-sheets": [
    "chart",
    "hi",
    "lo",
    "n",
    "rid",
    "scale",
    "total"
  ],
  "onet-12958-edit-submit-protocols-required-research": [
    "appr",
    "appr_need",
    "due",
    "pid",
    "sec_done",
    "sec_total",
    "stage",
    "ver"
  ],
  "onet-12962-perform-data-entry-clerical-required": [
    "bid",
    "entered",
    "errors",
    "minutes",
    "mode",
    "records"
  ],
  "onet-12963-design-create-special-programs-tasks": [
    "checks",
    "fields",
    "kind",
    "prog",
    "rows_clean",
    "rows_drop",
    "rows_in"
  ],
  "onet-12964-code-data-preparation-computer-entry": [
    "ambiguous",
    "cid",
    "coded",
    "items",
    "reviewers",
    "scheme"
  ],
  "onet-1340-write-technical-reports-documentation-handbooks": [
    "done",
    "planned",
    "rate_c",
    "review_ch",
    "rid",
    "wps"
  ],
  "onet-1341-analyze-project-requests-proposals-engineering": [
    "bud_c",
    "due_d",
    "est_c",
    "est_d",
    "pid",
    "risk_bp"
  ],
  "onet-1346-maintain-records-performance-reports-future": [
    "max_sp",
    "on_time",
    "periods",
    "rid",
    "score"
  ],
  "onet-1354-prepare-specifications-purchases-equipment": [
    "bud_c",
    "qty",
    "ship_c",
    "sid",
    "tax_bp",
    "unit_c"
  ],
  "onet-1363-compile-data-write-reports-regarding": [
    "cap_kw",
    "incidents",
    "load_kw",
    "sid",
    "surveyed",
    "total"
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
    T1="onet-10907-design-computer-simulations-model-physical"

    T2="onet-11066-develop-maintain-hygiene-programs-noise"

    T3="onet-11075-develop-maintain-medical-monitoring-programs"

    T4="onet-11082-maintain-required-environmental-records-documenta"

    T5="onet-11088-prepare-review-specifications-orders-purchase"


    def fn_render_sim(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        if any(not isinstance(k,str) for k in d): return u.inv(tid,"bad_input")
        req=("rate_hz","samples","span_s")
        miss=[f for f in req if f not in d]
        if miss: return u.need(tid,miss)
        if any(k not in req for k in d): return u.inv(tid,"bad_input")
        r=u.int_in(d["rate_hz"],1,1000000)
        s=u.int_in(d["samples"],1,1000000000)
        t=u.int_in(d["span_s"],1,86400)
        if r is None or s is None or t is None: return u.inv(tid,"bad_input")
        cap=r*t
        if s>cap: return u.inv(tid,"bad_input")
        return {"task_id":tid,"status":"valid","capacity":cap,"fill_bps":u.div_he(s*10000,cap)}

    def fn_render_hyg(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        if any(not isinstance(k,str) for k in d): return u.inv(tid,"bad_input")
        req=("workers","stations","supply_cents")
        miss=[f for f in req if f not in d]
        if miss: return u.need(tid,miss)
        if any(k not in req for k in d): return u.inv(tid,"bad_input")
        w=u.int_in(d["workers"],1,1000000)
        st=u.int_in(d["stations"],1,1000000)
        sc=u.int_in(d["supply_cents"],0,1000000000000)
        if w is None or st is None or sc is None: return u.inv(tid,"bad_input")
        need_st=(w+49)//50
        gap=need_st-st if need_st>st else 0
        return {"task_id":tid,"status":"valid","stations_required":need_st,"deficit":gap,"cost_per_worker_cents":u.div_he(sc,w)}

    def fn_render_med(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        if any(not isinstance(k,str) for k in d): return u.inv(tid,"bad_input")
        req=("workers","tests","interval_days")
        miss=[f for f in req if f not in d]
        if miss: return u.need(tid,miss)
        if any(k not in req for k in d): return u.inv(tid,"bad_input")
        w=u.int_in(d["workers"],1,1000000)
        t=u.int_in(d["tests"],0,1000000000)
        iv=u.int_in(d["interval_days"],1,3650)
        if w is None or t is None or iv is None: return u.inv(tid,"bad_input")
        need_t=(w*365+iv-1)//iv
        cov=u.div_he(t*10000,need_t)
        if cov>10000: cov=10000
        return {"task_id":tid,"status":"valid","required_tests":need_t,"coverage_bps":cov}

    def fn_render_env(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        if any(not isinstance(k,str) for k in d): return u.inv(tid,"bad_input")
        req=("records","retention_days","required_days")
        miss=[f for f in req if f not in d]
        if miss: return u.need(tid,miss)
        if any(k not in req for k in d): return u.inv(tid,"bad_input")
        r=u.int_in(d["records"],0,1000000000)
        have=u.int_in(d["retention_days"],0,36500)
        need=u.int_in(d["required_days"],0,36500)
        if r is None or have is None or need is None: return u.inv(tid,"bad_input")
        gap=need-have if need>have else 0
        comp=1 if gap==0 else 0
        bps=10000 if need==0 else u.div_he(have*10000,need)
        if bps>10000: bps=10000
        return {"task_id":tid,"status":"valid","records":r,"gap_days":gap,"compliant":comp,"retention_bps":bps}

    def fn_render_spec(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        if any(not isinstance(k,str) for k in d): return u.inv(tid,"bad_input")
        req=("unit_cents","quantity","budget_cents")
        miss=[f for f in req if f not in d]
        if miss: return u.need(tid,miss)
        if any(k not in req for k in d): return u.inv(tid,"bad_input")
        unit=u.int_in(d["unit_cents"],1,100000000)
        qty=u.int_in(d["quantity"],1,1000000)
        bud=u.int_in(d["budget_cents"],1,1000000000000)
        if unit is None or qty is None or bud is None: return u.inv(tid,"bad_input")
        total=unit*qty
        return {"task_id":tid,"status":"valid","total_cents":total,"remaining_cents":bud-total,"used_bps":u.div_he(total*10000,bud)}

    RENDER_FNS={T1:fn_render_sim,T2:fn_render_hyg,T3:fn_render_med,T4:fn_render_env,T5:fn_render_spec}
    return RENDER_FNS


def _init_b1():
    T1 = "onet-11091-examine-credentials-licenses-permits-compliance"

    T2 = "onet-11097-prepare-documents-used-legal-proceedings"

    T3 = "onet-12952-prepare-manipulate-manage-extensive-databases"

    T4 = "onet-12955-perform-descriptive-multivariate-statistical-anal"

    T5 = "onet-12956-verify-accuracy-validity-data-entered"


    def fn_render_license(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        lid = u.str_id(d["license_id"])
        issued = u.parse_date(d["issued_on"])
        expires = u.parse_date(d["expires_on"])
        req = u.int_in(d["hours_required"], 1, 100000)
        done = u.int_in(d["hours_completed"], 0, 200000)
        if None in (lid, issued, expires, req, done): return u.inv(tid, "bad_input")
        if issued > expires: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": u.div_he(done * 10000, req)}

    def fn_render_legal(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        pages = u.int_in(d["page_count"], 1, 5000)
        copies = u.int_in(d["copy_count"], 1, 100)
        exhibits = u.int_in(d["exhibit_count"], 0, 500)
        filed = u.parse_date(d["filed_on"])
        due = u.parse_date(d["due_on"])
        if None in (pages, copies, exhibits, filed, due): return u.inv(tid, "bad_input")
        if filed > due: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": pages * copies + exhibits * 2}

    def fn_render_db(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        rows = u.int_in(d["row_count"], 0, 10**9)
        cols = u.int_in(d["column_count"], 1, 10000)
        idx = u.int_in(d["index_count"], 0, 1000)
        width = u.int_in(d["bytes_per_cell"], 1, 64)
        if None in (rows, cols, idx, width): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": rows * cols * width + idx * rows * 8}

    def fn_render_stats(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        n = u.int_in(d["count"], 1, 100000)
        sx = u.int_in(d["sum_x"], -10**12, 10**12)
        sx2 = u.int_in(d["sum_x2"], 0, 10**15)
        sy = u.int_in(d["sum_y"], -10**12, 10**12)
        sy2 = u.int_in(d["sum_y2"], 0, 10**15)
        sxy = u.int_in(d["sum_xy"], -10**15, 10**15)
        if None in (n, sx, sx2, sy, sy2, sxy): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": u.div_he(n * sxy - sx * sy, n)}

    def fn_render_verify(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if miss: return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        total = u.int_in(d["total_rows"], 1, 10**9)
        if total is None: return u.inv(tid, "bad_input")
        bad = u.int_in(d["error_rows"], 0, total)
        if bad is None: return u.inv(tid, "bad_input")
        fixed = u.int_in(d["corrected_rows"], 0, bad)
        if fixed is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": u.div_he((total - bad + fixed) * 10000, total)}

    RENDER_FNS = {T1: fn_render_license, T2: fn_render_legal, T3: fn_render_db, T4: fn_render_stats, T5: fn_render_verify}
    return RENDER_FNS


def _init_b2():

    def _r_tables(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["rid"])
        n = u.int_in(d["n"], 1, 100000)
        total = u.int_in(d["total"], 0, 1000000000)
        lo = u.int_in(d["lo"], 0, 1000000000)
        hi = u.int_in(d["hi"], 0, 1000000000)
        scale = u.int_in(d["scale"], 1, 1000)
        chart = d["chart"]
        if rid is None or n is None or total is None or lo is None or hi is None or scale is None:
            return u.inv(tid, "bad_input")
        if not isinstance(chart, str) or chart not in ("table", "bar", "line"):
            return u.inv(tid, "bad_input")
        if lo > hi or total < lo * n or total > hi * n:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "rid": rid, "chart": chart, "n": n, "total": total, "lo": lo, "hi": hi, "range": hi - lo, "mean": u.div_he(total, n), "scaled_mean": u.div_he(total * scale, n), "scale": scale}

    def _r_protocols(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["pid"])
        ver = u.int_in(d["ver"], 1, 999)
        st = u.int_in(d["sec_total"], 1, 10000)
        sd = u.int_in(d["sec_done"], 0, 10000)
        ap = u.int_in(d["appr"], 0, 1000)
        an = u.int_in(d["appr_need"], 0, 1000)
        stage = d["stage"]
        due = u.parse_date(d["due"])
        if pid is None or ver is None or st is None or sd is None or ap is None or an is None or due is None:
            return u.inv(tid, "bad_input")
        if not isinstance(stage, str) or stage not in ("draft", "review", "ready"):
            return u.inv(tid, "bad_input")
        if sd > st:
            return u.inv(tid, "bad_input")
        comp = u.div_he(sd * 10000, st)
        can = sd == st and ap >= an and stage == "ready"
        return {"task_id": tid, "status": "valid", "pid": pid, "ver": ver, "sec_total": st, "sec_done": sd, "appr": ap, "appr_need": an, "stage": stage, "due": due.isoformat(), "completion_bps": comp, "can_submit": can}

    def _r_entry(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        bid = u.str_id(d["bid"])
        records = u.int_in(d["records"], 1, 1000000)
        entered = u.int_in(d["entered"], 0, 1000000)
        errors = u.int_in(d["errors"], 0, 1000000)
        minutes = u.int_in(d["minutes"], 1, 100000)
        mode = d["mode"]
        if bid is None or records is None or entered is None or errors is None or minutes is None:
            return u.inv(tid, "bad_input")
        if not isinstance(mode, str) or mode not in ("single", "double"):
            return u.inv(tid, "bad_input")
        if errors > entered or entered > records:
            return u.inv(tid, "bad_input")
        err_bps = u.div_he(errors * 10000, entered) if entered > 0 else 0
        acc_bps = u.div_he((entered - errors) * 10000, entered) if entered > 0 else 10000
        rate = u.div_he(entered * 60, minutes)
        return {"task_id": tid, "status": "valid", "bid": bid, "records": records, "entered": entered, "errors": errors, "minutes": minutes, "mode": mode, "remaining": records - entered, "error_bps": err_bps, "accuracy_bps": acc_bps, "rate_cph": rate}

    def _r_programs(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        prog = u.str_id(d["prog"])
        rows_in = u.int_in(d["rows_in"], 0, 1000000)
        rows_clean = u.int_in(d["rows_clean"], 0, 1000000)
        rows_drop = u.int_in(d["rows_drop"], 0, 1000000)
        fields = u.int_in(d["fields"], 1, 10000)
        checks = u.int_in(d["checks"], 0, 1000000)
        kind = d["kind"]
        if prog is None or rows_in is None or rows_clean is None or rows_drop is None or fields is None or checks is None:
            return u.inv(tid, "bad_input")
        if not isinstance(kind, str) or kind not in ("stats", "entry", "cleaning"):
            return u.inv(tid, "bad_input")
        if rows_clean + rows_drop != rows_in:
            return u.inv(tid, "bad_input")
        drop_bps = u.div_he(rows_drop * 10000, rows_in) if rows_in > 0 else 0
        pass_bps = u.div_he(rows_clean * 10000, rows_in) if rows_in > 0 else 10000
        cpf = u.div_he(checks, fields)
        return {"task_id": tid, "status": "valid", "prog": prog, "rows_in": rows_in, "rows_clean": rows_clean, "rows_drop": rows_drop, "fields": fields, "checks": checks, "kind": kind, "drop_bps": drop_bps, "pass_bps": pass_bps, "checks_per_field": cpf}

    def _r_coding(tid, d, u):
        if not isinstance(d, dict) or any(not isinstance(k, str) for k in d):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d]
        if miss:
            return u.need(tid, miss)
        cid = u.str_id(d["cid"])
        items = u.int_in(d["items"], 1, 1000000)
        coded = u.int_in(d["coded"], 0, 1000000)
        ambiguous = u.int_in(d["ambiguous"], 0, 1000000)
        reviewers = u.int_in(d["reviewers"], 1, 100)
        scheme = d["scheme"]
        if cid is None or items is None or coded is None or ambiguous is None or reviewers is None:
            return u.inv(tid, "bad_input")
        if not isinstance(scheme, str) or scheme not in ("numeric", "alpha", "mixed"):
            return u.inv(tid, "bad_input")
        if ambiguous > coded or coded > items:
            return u.inv(tid, "bad_input")
        coded_bps = u.div_he(coded * 10000, items)
        amb_bps = u.div_he(ambiguous * 10000, coded) if coded > 0 else 0
        ipr = u.div_he(items, reviewers)
        return {"task_id": tid, "status": "valid", "cid": cid, "items": items, "coded": coded, "ambiguous": ambiguous, "reviewers": reviewers, "scheme": scheme, "pending": items - coded, "coded_bps": coded_bps, "ambiguous_bps": amb_bps, "items_per_reviewer": ipr}

    RENDER_FNS = {
        "onet-12957-prepare-tables-graphs-fact-sheets": _r_tables,
        "onet-12958-edit-submit-protocols-required-research": _r_protocols,
        "onet-12962-perform-data-entry-clerical-required": _r_entry,
        "onet-12963-design-create-special-programs-tasks": _r_programs,
        "onet-12964-code-data-preparation-computer-entry": _r_coding,
    }
    return RENDER_FNS


def _init_b3():

    def _r1340(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        ms = [k for k in REQ_FIELDS[tid] if k not in d]
        if ms: return u.need(tid, ms)
        rid = u.str_id(d["rid"]); planned = u.int_in(d["planned"], 1, 10000); done = u.int_in(d["done"], 0, 10000)
        wps = u.int_in(d["wps"], 1, 100000); rch = u.int_in(d["review_ch"], 0, 1000000); rate = u.int_in(d["rate_c"], 0, 100000000)
        if None in (rid, planned, done, wps, rch, rate) or done > planned: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "completion_bps": u.div_he(done * 10000, planned), "total_words": done * wps, "labor_cost_cents": u.div_he(rch * rate, 100)}

    def _r1341(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        ms = [k for k in REQ_FIELDS[tid] if k not in d]
        if ms: return u.need(tid, ms)
        pid = u.str_id(d["pid"]); est_c = u.int_in(d["est_c"], 0, 10**12); bud_c = u.int_in(d["bud_c"], 1, 10**12)
        est_d = u.int_in(d["est_d"], 0, 100000); due_d = u.int_in(d["due_d"], 1, 100000); risk_bp = u.int_in(d["risk_bp"], 0, 10000)
        if None in (pid, est_c, bud_c, est_d, due_d, risk_bp): return u.inv(tid, "bad_input")
        cv = u.div_he((est_c - bud_c) * 10000, bud_c)
        sv = u.div_he((est_d - due_d) * 10000, due_d)
        feasible = 1 if (est_c <= bud_c and est_d <= due_d and risk_bp <= 5000) else 0
        return {"task_id": tid, "status": "valid", "cost_var_bps": cv, "sched_var_bps": sv, "feasible": feasible}

    def _r1346(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        ms = [k for k in REQ_FIELDS[tid] if k not in d]
        if ms: return u.need(tid, ms)
        rid = u.str_id(d["rid"]); periods = u.int_in(d["periods"], 1, 10000); on_time = u.int_in(d["on_time"], 0, 10000)
        score = u.int_in(d["score"], 0, 10**9); max_sp = u.int_in(d["max_sp"], 1, 10**9)
        if None in (rid, periods, on_time, score, max_sp) or on_time > periods or score > periods * max_sp: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "on_time_bps": u.div_he(on_time * 10000, periods), "avg_score_bps": u.div_he(score * 10000, periods * max_sp), "score_gap": periods * max_sp - score}

    def _r1354(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        ms = [k for k in REQ_FIELDS[tid] if k not in d]
        if ms: return u.need(tid, ms)
        sid = u.str_id(d["sid"]); unit_c = u.int_in(d["unit_c"], 0, 10**12); qty = u.int_in(d["qty"], 1, 10**9)
        tax_bp = u.int_in(d["tax_bp"], 0, 10000); ship_c = u.int_in(d["ship_c"], 0, 10**12); bud_c = u.int_in(d["bud_c"], 0, 10**15)
        if None in (sid, unit_c, qty, tax_bp, ship_c, bud_c): return u.inv(tid, "bad_input")
        sub = unit_c * qty
        tax = u.div_he(sub * tax_bp, 10000)
        total = sub + tax + ship_c
        return {"task_id": tid, "status": "valid", "subtotal_cents": sub, "tax_cents": tax, "total_cents": total, "headroom_cents": bud_c - total}

    def _r1363(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not set(d).issubset(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        ms = [k for k in REQ_FIELDS[tid] if k not in d]
        if ms: return u.need(tid, ms)
        sid = u.str_id(d["sid"]); surveyed = u.int_in(d["surveyed"], 0, 100000); total = u.int_in(d["total"], 1, 100000)
        load_kw = u.int_in(d["load_kw"], 0, 10**9); cap_kw = u.int_in(d["cap_kw"], 1, 10**9); incidents = u.int_in(d["incidents"], 0, 100000)
        if None in (sid, surveyed, total, load_kw, cap_kw, incidents) or surveyed > total: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "coverage_bps": u.div_he(surveyed * 10000, total), "util_bps": u.div_he(load_kw * 10000, cap_kw), "margin_kw": cap_kw - load_kw, "incidents": incidents}

    RENDER_FNS = {
        "onet-1340-write-technical-reports-documentation-handbooks": _r1340,
        "onet-1341-analyze-project-requests-proposals-engineering": _r1341,
        "onet-1346-maintain-records-performance-reports-future": _r1346,
        "onet-1354-prepare-specifications-purchases-equipment": _r1354,
        "onet-1363-compile-data-write-reports-regarding": _r1363,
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
