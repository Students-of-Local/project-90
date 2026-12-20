#!/usr/bin/env python3
"""Clean-room independent verifier for onet-10907-design-computer-simulations-model-physical."""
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


    def fn_check_sim(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        keys=list(d)
        if any(not isinstance(k,str) for k in keys): return u.inv(tid,"bad_input")
        fields=("span_s","rate_hz","samples")
        absent=[f for f in fields if f not in d]
        if absent: return u.need(tid,absent)
        for k in keys:
            if k not in fields: return u.inv(tid,"bad_input")
        span=u.int_in(d["span_s"],1,86400)
        rate=u.int_in(d["rate_hz"],1,1000000)
        smp=u.int_in(d["samples"],1,1000000000)
        if span is None or rate is None or smp is None: return u.inv(tid,"bad_input")
        total=rate*span
        if smp>total: return u.inv(tid,"bad_input")
        return {"task_id":tid,"status":"valid","capacity":total,"fill_bps":u.div_he(smp*10000,total)}

    def fn_check_hyg(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        keys=list(d)
        if any(not isinstance(k,str) for k in keys): return u.inv(tid,"bad_input")
        fields=("supply_cents","workers","stations")
        absent=[f for f in fields if f not in d]
        if absent: return u.need(tid,absent)
        for k in keys:
            if k not in fields: return u.inv(tid,"bad_input")
        sc=u.int_in(d["supply_cents"],0,1000000000000)
        w=u.int_in(d["workers"],1,1000000)
        st=u.int_in(d["stations"],1,1000000)
        if sc is None or w is None or st is None: return u.inv(tid,"bad_input")
        req_st=(w+49)//50
        short=0
        if req_st>st: short=req_st-st
        return {"task_id":tid,"status":"valid","stations_required":req_st,"deficit":short,"cost_per_worker_cents":u.div_he(sc,w)}

    def fn_check_med(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        keys=list(d)
        if any(not isinstance(k,str) for k in keys): return u.inv(tid,"bad_input")
        fields=("interval_days","tests","workers")
        absent=[f for f in fields if f not in d]
        if absent: return u.need(tid,absent)
        for k in keys:
            if k not in fields: return u.inv(tid,"bad_input")
        iv=u.int_in(d["interval_days"],1,3650)
        t=u.int_in(d["tests"],0,1000000000)
        w=u.int_in(d["workers"],1,1000000)
        if iv is None or t is None or w is None: return u.inv(tid,"bad_input")
        req_t=(w*365+iv-1)//iv
        cov=min(u.div_he(t*10000,req_t),10000)
        return {"task_id":tid,"status":"valid","required_tests":req_t,"coverage_bps":cov}

    def fn_check_env(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        keys=list(d)
        if any(not isinstance(k,str) for k in keys): return u.inv(tid,"bad_input")
        fields=("required_days","retention_days","records")
        absent=[f for f in fields if f not in d]
        if absent: return u.need(tid,absent)
        for k in keys:
            if k not in fields: return u.inv(tid,"bad_input")
        need=u.int_in(d["required_days"],0,36500)
        have=u.int_in(d["retention_days"],0,36500)
        r=u.int_in(d["records"],0,1000000000)
        if need is None or have is None or r is None: return u.inv(tid,"bad_input")
        gap=max(0,need-have)
        comp=0
        if gap==0: comp=1
        bps=10000
        if need>0:
            bps=u.div_he(have*10000,need)
            if bps>10000: bps=10000
        return {"task_id":tid,"status":"valid","records":r,"gap_days":gap,"compliant":comp,"retention_bps":bps}

    def fn_check_spec(tid,d,u):
        if not isinstance(d,dict): return u.inv(tid,"bad_input")
        keys=list(d)
        if any(not isinstance(k,str) for k in keys): return u.inv(tid,"bad_input")
        fields=("budget_cents","quantity","unit_cents")
        absent=[f for f in fields if f not in d]
        if absent: return u.need(tid,absent)
        for k in keys:
            if k not in fields: return u.inv(tid,"bad_input")
        bud=u.int_in(d["budget_cents"],1,1000000000000)
        qty=u.int_in(d["quantity"],1,1000000)
        unit=u.int_in(d["unit_cents"],1,100000000)
        if bud is None or qty is None or unit is None: return u.inv(tid,"bad_input")
        total=unit*qty
        left=bud-total
        return {"task_id":tid,"status":"valid","total_cents":total,"remaining_cents":left,"used_bps":u.div_he(total*10000,bud)}

    CHECK_FNS={T1:fn_check_sim,T2:fn_check_hyg,T3:fn_check_med,T4:fn_check_env,T5:fn_check_spec}
    return CHECK_FNS


def _init_b1():
    T1 = "onet-11091-examine-credentials-licenses-permits-compliance"

    T2 = "onet-11097-prepare-documents-used-legal-proceedings"

    T3 = "onet-12952-prepare-manipulate-manage-extensive-databases"

    T4 = "onet-12955-perform-descriptive-multivariate-statistical-anal"

    T5 = "onet-12956-verify-accuracy-validity-data-entered"


    def fn_check_license(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        for f in d:
            if f not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        first = u.parse_date(d["issued_on"]); last = u.parse_date(d["expires_on"])
        need = u.int_in(d["hours_required"], 1, 100000); got = u.int_in(d["hours_completed"], 0, 200000)
        if u.str_id(d["license_id"]) is None or first is None or last is None or need is None or got is None:
            return u.inv(tid, "bad_input")
        if not (first <= last): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": u.div_he(10000 * got, need)}

    def fn_check_legal(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = tuple(f for f in REQ_FIELDS[tid] if f not in d or d[f] is None)
        if absent: return u.need(tid, list(absent))
        if any(f not in ALLOWED_FIELDS[tid] for f in d): return u.inv(tid, "bad_input")
        start = u.parse_date(d["filed_on"]); stop = u.parse_date(d["due_on"])
        p = u.int_in(d["page_count"], 1, 5000)
        c = u.int_in(d["copy_count"], 1, 100)
        x = u.int_in(d["exhibit_count"], 0, 500)
        if p is None or c is None or x is None or start is None or stop is None:
            return u.inv(tid, "bad_input")
        if stop < start: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": x + x + p * c}

    def fn_check_db(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        if len([f for f in d if f not in ALLOWED_FIELDS[tid]]): return u.inv(tid, "bad_input")
        vals = (u.int_in(d["row_count"], 0, 10**9), u.int_in(d["column_count"], 1, 10000),
                u.int_in(d["index_count"], 0, 1000), u.int_in(d["bytes_per_cell"], 1, 64))
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        r, c, i, b = vals
        return {"task_id": tid, "status": "valid", "value": b * r * c + 8 * i * r}

    def fn_check_stats(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if absent: return u.need(tid, absent)
        if set(d).difference(ALLOWED_FIELDS[tid]): return u.inv(tid, "bad_input")
        raw = (u.int_in(d["count"], 1, 100000), u.int_in(d["sum_x"], -10**12, 10**12),
               u.int_in(d["sum_x2"], 0, 10**15), u.int_in(d["sum_y"], -10**12, 10**12),
               u.int_in(d["sum_y2"], 0, 10**15), u.int_in(d["sum_xy"], -10**15, 10**15))
        if any(x is None for x in raw): return u.inv(tid, "bad_input")
        cnt, ax, axx, ay, ayy, axy = raw
        return {"task_id": tid, "status": "valid", "value": u.div_he(axy * cnt - ay * ax, cnt)}

    def fn_check_verify(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        if [f for f in d if f not in ALLOWED_FIELDS[tid]]: return u.inv(tid, "bad_input")
        tr = u.int_in(d["total_rows"], 1, 10**9)
        er = u.int_in(d["error_rows"], 0, 10**9)
        cr = u.int_in(d["corrected_rows"], 0, 10**9)
        if tr is None or er is None or cr is None or er > tr or cr > er:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": u.div_he((tr - er + cr) * 10000, tr)}

    CHECK_FNS = {T1: fn_check_license, T2: fn_check_legal, T3: fn_check_db, T4: fn_check_stats, T5: fn_check_verify}
    return CHECK_FNS


def _init_b2():

    def _c_tables(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        bad_key = False
        for k in d.keys():
            if not isinstance(k, str):
                bad_key = True
                break
        if bad_key or set(d.keys()).difference(ALLOWED_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [f for f in req if f not in d]
        if absent:
            return u.need(tid, absent)
        chart_v = d["chart"]
        rid_v = u.str_id(d["rid"])
        n_v = u.int_in(d["n"], 1, 100000)
        tot_v = u.int_in(d["total"], 0, 1000000000)
        lo_v = u.int_in(d["lo"], 0, 1000000000)
        hi_v = u.int_in(d["hi"], 0, 1000000000)
        sc_v = u.int_in(d["scale"], 1, 1000)
        ok_chart = isinstance(chart_v, str) and chart_v in ("table", "bar", "line")
        if None in (rid_v, n_v, tot_v, lo_v, hi_v, sc_v) or not ok_chart:
            return u.inv(tid, "bad_input")
        if hi_v < lo_v:
            return u.inv(tid, "bad_input")
        if tot_v < lo_v * n_v or tot_v > hi_v * n_v:
            return u.inv(tid, "bad_input")
        rng_v = hi_v - lo_v
        mean_v = u.div_he(tot_v, n_v)
        sm_v = u.div_he(tot_v * sc_v, n_v)
        return {"task_id": tid, "status": "valid", "rid": rid_v, "chart": chart_v, "n": n_v, "total": tot_v, "lo": lo_v, "hi": hi_v, "range": rng_v, "mean": mean_v, "scaled_mean": sm_v, "scale": sc_v}

    def _c_protocols(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        bad = 0
        for key in d:
            if not isinstance(key, str):
                bad = 1
        if bad or len(set(d).difference(ALLOWED_FIELDS[tid])) > 0:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = sorted([x for x in req if x not in d])
        if missing:
            return u.need(tid, missing)
        p = u.str_id(d["pid"])
        v = u.int_in(d["ver"], 1, 999)
        total_s = u.int_in(d["sec_total"], 1, 10000)
        done_s = u.int_in(d["sec_done"], 0, 10000)
        a = u.int_in(d["appr"], 0, 1000)
        a_need = u.int_in(d["appr_need"], 0, 1000)
        sg = d["stage"]
        due_dt = u.parse_date(d["due"])
        sg_ok = isinstance(sg, str) and sg in ("draft", "review", "ready")
        if p is None or v is None or total_s is None or done_s is None or a is None or a_need is None or due_dt is None or not sg_ok:
            return u.inv(tid, "bad_input")
        if done_s > total_s:
            return u.inv(tid, "bad_input")
        bps = u.div_he(done_s * 10000, total_s)
        submit_ok = (done_s == total_s) and (a >= a_need) and (sg == "ready")
        return {"task_id": tid, "status": "valid", "pid": p, "ver": v, "sec_total": total_s, "sec_done": done_s, "appr": a, "appr_need": a_need, "stage": sg, "due": due_dt.isoformat(), "completion_bps": bps, "can_submit": submit_ok}

    def _c_entry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys_ok = True
        for kk in d.keys():
            if not isinstance(kk, str):
                keys_ok = False
        if not keys_ok or set(d.keys()) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        needed = [f for f in REQ_FIELDS[tid] if f not in d]
        if needed:
            return u.need(tid, needed)
        b = u.str_id(d["bid"])
        rec = u.int_in(d["records"], 1, 1000000)
        ent = u.int_in(d["entered"], 0, 1000000)
        err = u.int_in(d["errors"], 0, 1000000)
        mins = u.int_in(d["minutes"], 1, 100000)
        md = d["mode"]
        if b is None or rec is None or ent is None or err is None or mins is None:
            return u.inv(tid, "bad_input")
        if not isinstance(md, str) or md not in ("single", "double"):
            return u.inv(tid, "bad_input")
        if ent > rec or err > ent:
            return u.inv(tid, "bad_input")
        rem = rec - ent
        if ent == 0:
            e_bps = 0
            a_bps = 10000
        else:
            e_bps = u.div_he(err * 10000, ent)
            a_bps = u.div_he((ent - err) * 10000, ent)
        r_cph = u.div_he(ent * 60, mins)
        return {"task_id": tid, "status": "valid", "bid": b, "records": rec, "entered": ent, "errors": err, "minutes": mins, "mode": md, "remaining": rem, "error_bps": e_bps, "accuracy_bps": a_bps, "rate_cph": r_cph}

    def _c_programs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        badk = False
        for k in d:
            if not isinstance(k, str):
                badk = True
        if badk or set(d).difference(ALLOWED_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        miss = [name for name in REQ_FIELDS[tid] if name not in d]
        if miss:
            return u.need(tid, miss)
        p = u.str_id(d["prog"])
        ri = u.int_in(d["rows_in"], 0, 1000000)
        rc = u.int_in(d["rows_clean"], 0, 1000000)
        rd = u.int_in(d["rows_drop"], 0, 1000000)
        f = u.int_in(d["fields"], 1, 10000)
        ch = u.int_in(d["checks"], 0, 1000000)
        kd = d["kind"]
        vals_ok = not (p is None or ri is None or rc is None or rd is None or f is None or ch is None)
        kd_ok = isinstance(kd, str) and kd in ("stats", "entry", "cleaning")
        if not vals_ok or not kd_ok:
            return u.inv(tid, "bad_input")
        if rc + rd != ri:
            return u.inv(tid, "bad_input")
        if ri == 0:
            d_bps = 0
            p_bps = 10000
        else:
            d_bps = u.div_he(rd * 10000, ri)
            p_bps = u.div_he(rc * 10000, ri)
        c_pf = u.div_he(ch, f)
        return {"task_id": tid, "status": "valid", "prog": p, "rows_in": ri, "rows_clean": rc, "rows_drop": rd, "fields": f, "checks": ch, "kind": kd, "drop_bps": d_bps, "pass_bps": p_bps, "checks_per_field": c_pf}

    def _c_coding(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        key_bad = any(not isinstance(k, str) for k in d.keys())
        if key_bad or set(d.keys()) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
        c = u.str_id(d["cid"])
        it = u.int_in(d["items"], 1, 1000000)
        cd = u.int_in(d["coded"], 0, 1000000)
        am = u.int_in(d["ambiguous"], 0, 1000000)
        rv = u.int_in(d["reviewers"], 1, 100)
        sc = d["scheme"]
        if c is None or it is None or cd is None or am is None or rv is None:
            return u.inv(tid, "bad_input")
        if not isinstance(sc, str) or sc not in ("numeric", "alpha", "mixed"):
            return u.inv(tid, "bad_input")
        if cd > it or am > cd:
            return u.inv(tid, "bad_input")
        pend = it - cd
        c_bps = u.div_he(cd * 10000, it)
        a_bps = 0 if cd == 0 else u.div_he(am * 10000, cd)
        per_rev = u.div_he(it, rv)
        return {"task_id": tid, "status": "valid", "cid": c, "items": it, "coded": cd, "ambiguous": am, "reviewers": rv, "scheme": sc, "pending": pend, "coded_bps": c_bps, "ambiguous_bps": a_bps, "items_per_reviewer": per_rev}

    CHECK_FNS = {
        "onet-12957-prepare-tables-graphs-fact-sheets": _c_tables,
        "onet-12958-edit-submit-protocols-required-research": _c_protocols,
        "onet-12962-perform-data-entry-clerical-required": _c_entry,
        "onet-12963-design-create-special-programs-tasks": _c_programs,
        "onet-12964-code-data-preparation-computer-entry": _c_coding,
    }
    return CHECK_FNS


def _init_b3():

    def _c1340(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allow = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allow: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing: return u.need(tid, missing)
        a = u.str_id(d["rid"]); b = u.int_in(d["planned"], 1, 10000); c = u.int_in(d["done"], 0, 10000)
        e = u.int_in(d["wps"], 1, 100000); f = u.int_in(d["review_ch"], 0, 1000000); g = u.int_in(d["rate_c"], 0, 100000000)
        vals = [a, b, c, e, f, g]
        if any(v is None for v in vals): return u.inv(tid, "bad_input")
        if c > b: return u.inv(tid, "bad_input")
        pct = u.div_he(c * 10000, b)
        words = c * e
        cost = u.div_he(f * g, 100)
        return {"task_id": tid, "status": "valid", "completion_bps": pct, "total_words": words, "labor_cost_cents": cost}

    def _c1341(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allow = ALLOWED_FIELDS[tid]
        extra = False
        for key in d:
            if key not in allow: extra = True
        if extra: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [x for x in req if x not in d]
        if miss: return u.need(tid, miss)
        p = u.str_id(d["pid"]); ec = u.int_in(d["est_c"], 0, 10**12); bc = u.int_in(d["bud_c"], 1, 10**12)
        ed = u.int_in(d["est_d"], 0, 100000); dd = u.int_in(d["due_d"], 1, 100000); rb = u.int_in(d["risk_bp"], 0, 10000)
        if any(v is None for v in (p, ec, bc, ed, dd, rb)): return u.inv(tid, "bad_input")
        cost_delta = ec - bc
        sched_delta = ed - dd
        cost_bps = u.div_he(cost_delta * 10000, bc)
        sched_bps = u.div_he(sched_delta * 10000, dd)
        ok = 1 if (ec <= bc and ed <= dd and rb <= 5000) else 0
        return {"task_id": tid, "status": "valid", "cost_var_bps": cost_bps, "sched_var_bps": sched_bps, "feasible": ok}

    def _c1346(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allow = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allow: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing: return u.need(tid, missing)
        rec = u.str_id(d["rid"]); n = u.int_in(d["periods"], 1, 10000); ot = u.int_in(d["on_time"], 0, 10000)
        sc = u.int_in(d["score"], 0, 10**9); mx = u.int_in(d["max_sp"], 1, 10**9)
        if any(v is None for v in (rec, n, ot, sc, mx)): return u.inv(tid, "bad_input")
        total_possible = n * mx
        if ot > n or sc > total_possible: return u.inv(tid, "bad_input")
        timely = u.div_he(ot * 10000, n)
        avg = u.div_he(sc * 10000, total_possible)
        gap = total_possible - sc
        return {"task_id": tid, "status": "valid", "on_time_bps": timely, "avg_score_bps": avg, "score_gap": gap}

    def _c1354(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allow = ALLOWED_FIELDS[tid]
        bad = [k for k in d if k not in allow]
        if bad: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [name for name in req if name not in d]
        if missing: return u.need(tid, missing)
        s = u.str_id(d["sid"]); uc = u.int_in(d["unit_c"], 0, 10**12); q = u.int_in(d["qty"], 1, 10**9)
        tb = u.int_in(d["tax_bp"], 0, 10000); sh = u.int_in(d["ship_c"], 0, 10**12); bd = u.int_in(d["bud_c"], 0, 10**15)
        vals = [s, uc, q, tb, sh, bd]
        if any(x is None for x in vals): return u.inv(tid, "bad_input")
        subtotal = uc * q
        tax_amt = u.div_he(subtotal * tb, 10000)
        grand = subtotal + tax_amt + sh
        room = bd - grand
        return {"task_id": tid, "status": "valid", "subtotal_cents": subtotal, "tax_cents": tax_amt, "total_cents": grand, "headroom_cents": room}

    def _c1363(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        allow = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allow: return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = [f for f in req if f not in d]
        if missing: return u.need(tid, missing)
        ident = u.str_id(d["sid"]); sv = u.int_in(d["surveyed"], 0, 100000); tt = u.int_in(d["total"], 1, 100000)
        ld = u.int_in(d["load_kw"], 0, 10**9); cp = u.int_in(d["cap_kw"], 1, 10**9); inc = u.int_in(d["incidents"], 0, 100000)
        if any(v is None for v in (ident, sv, tt, ld, cp, inc)): return u.inv(tid, "bad_input")
        if sv > tt: return u.inv(tid, "bad_input")
        cov = u.div_he(sv * 10000, tt)
        util = u.div_he(ld * 10000, cp)
        margin = cp - ld
        return {"task_id": tid, "status": "valid", "coverage_bps": cov, "util_bps": util, "margin_kw": margin, "incidents": inc}

    CHECK_FNS = {
        "onet-1340-write-technical-reports-documentation-handbooks": _c1340,
        "onet-1341-analyze-project-requests-proposals-engineering": _c1341,
        "onet-1346-maintain-records-performance-reports-future": _c1346,
        "onet-1354-prepare-specifications-purchases-equipment": _c1354,
        "onet-1363-compile-data-write-reports-regarding": _c1363,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Design computer simulations to model physical data so that it can be better understood": "onet-10907-design-computer-simulations-model-physical",
  "Develop or maintain hygiene programs": "onet-11066-develop-maintain-hygiene-programs-noise",
  "Develop or maintain medical monitoring programs for employees": "onet-11075-develop-maintain-medical-monitoring-programs",
  "Maintain all required environmental records and documentation": "onet-11082-maintain-required-environmental-records-documenta",
  "Prepare or review specifications or orders for the purchase of safety equipment": "onet-11088-prepare-review-specifications-orders-purchase",
  "Examine credentials, licenses, or permits to ensure compliance with licensing requirements": "onet-11091-examine-credentials-licenses-permits-compliance",
  "Prepare documents to be used in legal proceedings, testifying in such proceedings when necessary": "onet-11097-prepare-documents-used-legal-proceedings",
  "Prepare, manipulate, and manage extensive databases": "onet-12952-prepare-manipulate-manage-extensive-databases",
  "Perform descriptive and multivariate statistical analyses of data, using computer software": "onet-12955-perform-descriptive-multivariate-statistical-anal",
  "Verify the accuracy and validity of data entered in databases, correcting any errors": "onet-12956-verify-accuracy-validity-data-entered",
  "Prepare tables, graphs, fact sheets, and written reports summarizing research results": "onet-12957-prepare-tables-graphs-fact-sheets",
  "Edit and submit protocols and other required research documentation": "onet-12958-edit-submit-protocols-required-research",
  "Perform data entry and other clerical work as required for project completion": "onet-12962-perform-data-entry-clerical-required",
  "Design and create special programs for tasks such as statistical analysis and data entry and cleaning": "onet-12963-design-create-special-programs-tasks",
  "Code data in preparation for computer entry": "onet-12964-code-data-preparation-computer-entry",
  "Write technical reports or other documentation": "onet-1340-write-technical-reports-documentation-handbooks",
  "Analyze project requests, proposals, or engineering data to determine feasibility, productibility, cost": "onet-1341-analyze-project-requests-proposals-engineering",
  "Maintain records of performance reports for future reference": "onet-1346-maintain-records-performance-reports-future",
  "Prepare specifications for purchases of materials or equipment": "onet-1354-prepare-specifications-purchases-equipment",
  "Compile data and write reports regarding existing or potential electrical engineering studies or projects": "onet-1363-compile-data-write-reports-regarding"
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
