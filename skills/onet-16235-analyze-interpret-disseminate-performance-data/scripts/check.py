#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16235-analyze-interpret-disseminate-performance-data."""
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
  "onet-16235-analyze-interpret-disseminate-performance-data": "onet-16235-analyze-interpret-disseminate-performance-data",
  "onet-16244-prepare-statistical-data-inclusion-reports": "onet-16244-prepare-statistical-data-inclusion-reports",
  "onet-16247-project-plans-timelines-technical-objectives": "onet-16247-project-plans-timelines-technical-objectives",
  "onet-16249-write-program-code-analyze-data": "onet-16249-write-program-code-analyze-data",
  "onet-16250-write-detailed-analysis-plans-descriptions": "onet-16250-write-detailed-analysis-plans-descriptions",
  "onet-16273-write-instruction-manuals-data-capture": "onet-16273-write-instruction-manuals-data-capture",
  "onet-16274-track-flow-forms-house-data": "onet-16274-track-flow-forms-house-data",
  "onet-16277-prepare-data-analysis-listings-activity": "onet-16277-prepare-data-analysis-listings-activity",
  "onet-16278-perform-quality-control-audits-accuracy": "onet-16278-perform-quality-control-audits-accuracy",
  "onet-16279-monitor-productivity-quality-compliance-standard": "onet-16279-monitor-productivity-quality-compliance-standard",
  "onet-16280-generate-data-queries-validation-checks": "onet-16280-generate-data-queries-validation-checks",
  "onet-16281-design-validate-clinical-databases-designing": "onet-16281-design-validate-clinical-databases-designing",
  "onet-16283-analyze-clinical-data-statistical-tools": "onet-16283-analyze-clinical-data-statistical-tools",
  "onet-16284-process-clinical-data-receipt-entry": "onet-16284-process-clinical-data-receipt-entry",
  "onet-16285-develop-project-data-management-plans": "onet-16285-develop-project-data-management-plans",
  "onet-21101-prepare-structure-data-warehouses-storing": "onet-21101-prepare-structure-data-warehouses-storing",
  "onet-21651-test-changes-database-applications": "onet-21651-test-changes-database-applications",
  "onet-21652-develop-data-model-describing-data": "onet-21652-develop-data-model-describing-data",
  "onet-21653-develop-methods-integrating-different-products": "onet-21653-develop-methods-integrating-different-products",
  "onet-21654-establish-calculate-optimum-values-database": "onet-21654-establish-calculate-optimum-values-database"
}
REQ_FIELDS = {
  "onet-16235-analyze-interpret-disseminate-performance-data": [
    "p50_ms",
    "p95_ms",
    "sla_ms"
  ],
  "onet-16244-prepare-statistical-data-inclusion-reports": [
    "enrolled",
    "completed",
    "ae_count"
  ],
  "onet-16247-project-plans-timelines-technical-objectives": [
    "arms",
    "per_arm",
    "wks_per_arm"
  ],
  "onet-16249-write-program-code-analyze-data": [
    "rows_n",
    "null_rows",
    "cols_k"
  ],
  "onet-16250-write-detailed-analysis-plans-descriptions": [
    "primary_ep",
    "sec_ep",
    "alpha_bps"
  ],
  "onet-16273-write-instruction-manuals-data-capture": [
    "sections",
    "reviewed",
    "rev_ver"
  ],
  "onet-16274-track-flow-forms-house-data": [
    "received",
    "entered",
    "verified"
  ],
  "onet-16277-prepare-data-analysis-listings-activity": [
    "listings",
    "signed_off",
    "open_flags"
  ],
  "onet-16278-perform-quality-control-audits-accuracy": [
    "fields_chk",
    "err_found",
    "max_err_bps"
  ],
  "onet-16279-monitor-productivity-quality-compliance-standard": [
    "forms_done",
    "target_forms",
    "sop_err"
  ],
  "onet-16280-generate-data-queries-validation-checks": [
    "open_q",
    "answered_q",
    "closed_q"
  ],
  "onet-16281-design-validate-clinical-databases-designing": [
    "edit_rules",
    "passed_rules",
    "uat_cycles"
  ],
  "onet-16283-analyze-clinical-data-statistical-tools": [
    "ctrl_mean_x10",
    "trt_mean_x10",
    "sd_x10"
  ],
  "onet-16284-process-clinical-data-receipt-entry": [
    "crf_pages",
    "double_entered",
    "discrepancies"
  ],
  "onet-16285-develop-project-data-management-plans": [
    "sites",
    "tables_dmp",
    "transfer_days"
  ],
  "onet-21101-prepare-structure-data-warehouses-storing": [
    "fact_tbl",
    "dim_tbl",
    "raw_gb",
    "comp_pct"
  ],
  "onet-21651-test-changes-database-applications": [
    "mig_steps",
    "rollback_ok",
    "downtime_s"
  ],
  "onet-21652-develop-data-model-describing-data": [
    "elements",
    "typed_el",
    "pii_el"
  ],
  "onet-21653-develop-methods-integrating-different-products": [
    "systems",
    "adapters",
    "sync_min"
  ],
  "onet-21654-establish-calculate-optimum-values-database": [
    "ram_mb",
    "conns",
    "work_mem_mb"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16235-analyze-interpret-disseminate-performance-data": [
    "p50_ms",
    "p95_ms",
    "sla_ms"
  ],
  "onet-16244-prepare-statistical-data-inclusion-reports": [
    "ae_count",
    "completed",
    "enrolled"
  ],
  "onet-16247-project-plans-timelines-technical-objectives": [
    "arms",
    "per_arm",
    "wks_per_arm"
  ],
  "onet-16249-write-program-code-analyze-data": [
    "cols_k",
    "null_rows",
    "rows_n"
  ],
  "onet-16250-write-detailed-analysis-plans-descriptions": [
    "alpha_bps",
    "primary_ep",
    "sec_ep"
  ],
  "onet-16273-write-instruction-manuals-data-capture": [
    "rev_ver",
    "reviewed",
    "sections"
  ],
  "onet-16274-track-flow-forms-house-data": [
    "entered",
    "received",
    "verified"
  ],
  "onet-16277-prepare-data-analysis-listings-activity": [
    "listings",
    "open_flags",
    "signed_off"
  ],
  "onet-16278-perform-quality-control-audits-accuracy": [
    "err_found",
    "fields_chk",
    "max_err_bps"
  ],
  "onet-16279-monitor-productivity-quality-compliance-standard": [
    "forms_done",
    "sop_err",
    "target_forms"
  ],
  "onet-16280-generate-data-queries-validation-checks": [
    "answered_q",
    "closed_q",
    "open_q"
  ],
  "onet-16281-design-validate-clinical-databases-designing": [
    "edit_rules",
    "passed_rules",
    "uat_cycles"
  ],
  "onet-16283-analyze-clinical-data-statistical-tools": [
    "ctrl_mean_x10",
    "sd_x10",
    "trt_mean_x10"
  ],
  "onet-16284-process-clinical-data-receipt-entry": [
    "crf_pages",
    "discrepancies",
    "double_entered"
  ],
  "onet-16285-develop-project-data-management-plans": [
    "sites",
    "tables_dmp",
    "transfer_days"
  ],
  "onet-21101-prepare-structure-data-warehouses-storing": [
    "comp_pct",
    "dim_tbl",
    "fact_tbl",
    "raw_gb"
  ],
  "onet-21651-test-changes-database-applications": [
    "downtime_s",
    "mig_steps",
    "rollback_ok"
  ],
  "onet-21652-develop-data-model-describing-data": [
    "elements",
    "pii_el",
    "typed_el"
  ],
  "onet-21653-develop-methods-integrating-different-products": [
    "adapters",
    "sync_min",
    "systems"
  ],
  "onet-21654-establish-calculate-optimum-values-database": [
    "conns",
    "ram_mb",
    "work_mem_mb"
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

    def fn_check_pf(tid, d, u):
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
        a = u.int_in(d["p50_ms"], 1, 60000)
        b = u.int_in(d["p95_ms"], 1, 120000)
        s = u.int_in(d["sla_ms"], 1, 120000)
        if any(x is None for x in (a, b, s)) or b < a:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tail_ratio_x100": rhe(b * 100, a),
            "headroom_ms": s - b,
            "meets_sla": b <= s,
        }

    def fn_check_rg(tid, d, u):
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
        e = u.int_in(d["enrolled"], 1, 1000000)
        c = u.int_in(d["completed"], 0, 1000000)
        a = u.int_in(d["ae_count"], 0, 1000000)
        if any(x is None for x in (e, c, a)) or c > e or a > e:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "completion_bps": rhe(c * 10000, e),
            "ae_rate_bps": rhe(a * 10000, e),
            "dropouts": e - c,
        }

    def fn_check_bt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["arms"], 1, 20)
        p = u.int_in(d["per_arm"], 5, 50000)
        w = u.int_in(d["wks_per_arm"], 1, 260)
        if any(x is None for x in (a, p, w)):
            return u.inv(tid, "bad_input")
        n = a * p
        return {
            "task_id": tid,
            "status": "valid",
            "total_subjects": n,
            "study_weeks": w + 4,
            "powered": n >= 100,
        }

    def fn_check_sc(tid, d, u):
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
        r = u.int_in(d["rows_n"], 1, 100000000)
        nu = u.int_in(d["null_rows"], 0, 100000000)
        k = u.int_in(d["cols_k"], 1, 10000)
        if any(x is None for x in (r, nu, k)) or nu > r:
            return u.inv(tid, "bad_input")
        ok = r - nu
        return {
            "task_id": tid,
            "status": "valid",
            "clean_rows": ok,
            "clean_bps": rhe(ok * 10000, r),
            "cell_count": ok * k,
        }

    def fn_check_ap(tid, d, u):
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
        p = u.int_in(d["primary_ep"], 1, 10)
        s = u.int_in(d["sec_ep"], 0, 50)
        a = u.int_in(d["alpha_bps"], 10, 1000)
        if any(x is None for x in (p, s, a)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_endpoints": p + s,
            "bonf_alpha_bps": rhe(a, p),
            "multiplicity_adj": p != 1,
        }

    CHECK_FNS = {
        "onet-16235-analyze-interpret-disseminate-performance-data": fn_check_pf,
        "onet-16244-prepare-statistical-data-inclusion-reports": fn_check_rg,
        "onet-16247-project-plans-timelines-technical-objectives": fn_check_bt,
        "onet-16249-write-program-code-analyze-data": fn_check_sc,
        "onet-16250-write-detailed-analysis-plans-descriptions": fn_check_ap,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_sop(tid, d, u):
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
        s = u.int_in(d["sections"], 1, 500)
        r = u.int_in(d["reviewed"], 0, 500)
        v = u.int_in(d["rev_ver"], 1, 100)
        if any(x is None for x in (s, r, v)) or r > s:
            return u.inv(tid, "bad_input")
        rem = s - r
        return {
            "task_id": tid,
            "status": "valid",
            "review_bps": rhe(r * 10000, s),
            "pending_sections": rem,
            "publish_ok": rem == 0,
        }

    def fn_check_frm(tid, d, u):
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
        r = u.int_in(d["received"], 1, 1000000)
        e = u.int_in(d["entered"], 0, 1000000)
        v = u.int_in(d["verified"], 0, 1000000)
        if any(x is None for x in (r, e, v)) or e > r or v > e:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "entry_backlog": r - e,
            "verify_backlog": e - v,
            "verified_bps": rhe(v * 10000, r),
        }

    def fn_check_act(tid, d, u):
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
        l = u.int_in(d["listings"], 1, 10000)
        s = u.int_in(d["signed_off"], 0, 10000)
        f = u.int_in(d["open_flags"], 0, 100000)
        if any(x is None for x in (l, s, f)) or s > l:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "signoff_bps": rhe(s * 10000, l),
            "remaining_listings": l - s,
            "lock_ready": (l - s == 0) and (f == 0),
        }

    def fn_check_qc(tid, d, u):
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
        f = u.int_in(d["fields_chk"], 1, 10000000)
        e = u.int_in(d["err_found"], 0, 10000000)
        m = u.int_in(d["max_err_bps"], 0, 10000)
        if any(x is None for x in (f, e, m)) or e > f:
            return u.inv(tid, "bad_input")
        rate = rhe(e * 10000, f)
        return {
            "task_id": tid,
            "status": "valid",
            "err_rate_bps": rate,
            "accuracy_bps": 10000 - rate,
            "qc_pass": rate <= m,
        }

    def fn_check_prd(tid, d, u):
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
        a = u.int_in(d["forms_done"], 0, 100000)
        t = u.int_in(d["target_forms"], 1, 100000)
        e = u.int_in(d["sop_err"], 0, 100000)
        if any(x is None for x in (a, t, e)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "attainment_bps": rhe(a * 10000, t),
            "on_target": (a >= t) and (e == 0),
        }

    CHECK_FNS = {
        "onet-16273-write-instruction-manuals-data-capture": fn_check_sop,
        "onet-16274-track-flow-forms-house-data": fn_check_frm,
        "onet-16277-prepare-data-analysis-listings-activity": fn_check_act,
        "onet-16278-perform-quality-control-audits-accuracy": fn_check_qc,
        "onet-16279-monitor-productivity-quality-compliance-standard": fn_check_prd,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_dq(tid, d, u):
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
        o = u.int_in(d["open_q"], 0, 100000)
        a = u.int_in(d["answered_q"], 0, 100000)
        c = u.int_in(d["closed_q"], 0, 100000)
        if any(x is None for x in (o, a, c)):
            return u.inv(tid, "bad_input")
        sm = o + a + c
        return {
            "task_id": tid,
            "status": "valid",
            "total_queries": sm,
            "unresolved_q": o + a,
            "closed_bps": 10000 if sm == 0 else rhe(c * 10000, sm),
        }

    def fn_check_cv(tid, d, u):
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
        r = u.int_in(d["edit_rules"], 1, 10000)
        p = u.int_in(d["passed_rules"], 0, 10000)
        c = u.int_in(d["uat_cycles"], 1, 20)
        if any(x is None for x in (r, p, c)) or p > r:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "failed_rules": r - p,
            "pass_bps": rhe(p * 10000, r),
            "go_live_ok": r - p == 0,
        }

    def fn_check_cs(tid, d, u):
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
        c = u.int_in(d["ctrl_mean_x10"], -100000, 100000)
        t = u.int_in(d["trt_mean_x10"], -100000, 100000)
        s = u.int_in(d["sd_x10"], 1, 100000)
        if any(x is None for x in (c, t, s)):
            return u.inv(tid, "bad_input")
        df = t - c
        mag = rhe(abs(df) * 100, s)
        cd = -mag if df < 0 else mag
        return {
            "task_id": tid,
            "status": "valid",
            "mean_diff_x10": df,
            "cohen_d_x100": cd,
            "large_effect": mag >= 80,
        }

    def fn_check_cr(tid, d, u):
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
        p = u.int_in(d["crf_pages"], 1, 1000000)
        e = u.int_in(d["double_entered"], 0, 1000000)
        s = u.int_in(d["discrepancies"], 0, 1000000)
        if any(x is None for x in (p, e, s)) or e > p or s > e:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "de_cov_bps": rhe(e * 10000, p),
            "disc_bps": 0 if e == 0 else rhe(s * 10000, e),
        }

    def fn_check_dm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sites"], 1, 500)
        t = u.int_in(d["tables_dmp"], 1, 500)
        dy = u.int_in(d["transfer_days"], 1, 90)
        if any(x is None for x in (s, t, dy)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "site_table_pairs": s * t,
            "transfers_per_yr": 365 // dy,
            "weekly_or_faster": dy <= 7,
        }

    CHECK_FNS = {
        "onet-16280-generate-data-queries-validation-checks": fn_check_dq,
        "onet-16281-design-validate-clinical-databases-designing": fn_check_cv,
        "onet-16283-analyze-clinical-data-statistical-tools": fn_check_cs,
        "onet-16284-process-clinical-data-receipt-entry": fn_check_cr,
        "onet-16285-develop-project-data-management-plans": fn_check_dm,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_dw(tid, d, u):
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
        f = u.int_in(d["fact_tbl"], 1, 500)
        dm = u.int_in(d["dim_tbl"], 1, 2000)
        r = u.int_in(d["raw_gb"], 1, 10000000)
        c = u.int_in(d["comp_pct"], 0, 95)
        if any(x is None for x in (f, dm, r, c)):
            return u.inv(tid, "bad_input")
        st = rhe(r * (100 - c), 100)
        return {
            "task_id": tid,
            "status": "valid",
            "total_tables": f + dm,
            "stored_gb": st,
            "saved_gb": r - st,
        }

    def fn_check_cg(tid, d, u):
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
        m = u.int_in(d["mig_steps"], 1, 500)
        r = u.int_in(d["rollback_ok"], 0, 500)
        s = u.int_in(d["downtime_s"], 0, 86400)
        if any(x is None for x in (m, r, s)) or r > m:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rollback_bps": rhe(r * 10000, m),
            "zero_downtime": s == 0,
            "safe_deploy": (m - r == 0) and (s <= 60),
        }

    def fn_check_el(tid, d, u):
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
        e = u.int_in(d["elements"], 1, 100000)
        t = u.int_in(d["typed_el"], 0, 100000)
        p = u.int_in(d["pii_el"], 0, 100000)
        if any(x is None for x in (e, t, p)) or t > e or p > e:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "typed_bps": rhe(t * 10000, e),
            "pii_bps": rhe(p * 10000, e),
            "needs_masking": p != 0,
        }

    def fn_check_pi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["systems"], 2, 100)
        a = u.int_in(d["adapters"], 1, 5000)
        m = u.int_in(d["sync_min"], 1, 1440)
        if any(x is None for x in (s, a, m)):
            return u.inv(tid, "bad_input")
        pairs = s * (s - 1) // 2
        return {
            "task_id": tid,
            "status": "valid",
            "full_mesh_links": pairs,
            "syncs_per_day": 1440 // m,
            "hub_efficient": a < pairs,
        }

    def fn_check_op(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ram_mb"], 1024, 4194304)
        c = u.int_in(d["conns"], 10, 10000)
        w = u.int_in(d["work_mem_mb"], 1, 4096)
        if any(x is None for x in (r, c, w)):
            return u.inv(tid, "bad_input")
        buf = r // 4
        wrk = c * w
        lim = (r * 3) // 4
        return {
            "task_id": tid,
            "status": "valid",
            "shared_buf_mb": buf,
            "peak_work_mb": wrk,
            "mem_safe": buf + wrk <= lim,
        }

    CHECK_FNS = {
        "onet-21101-prepare-structure-data-warehouses-storing": fn_check_dw,
        "onet-21651-test-changes-database-applications": fn_check_cg,
        "onet-21652-develop-data-model-describing-data": fn_check_el,
        "onet-21653-develop-methods-integrating-different-products": fn_check_pi,
        "onet-21654-establish-calculate-optimum-values-database": fn_check_op,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Analyze, interpret, or disseminate system performance data": "onet-16235-analyze-interpret-disseminate-performance-data",
  "Prepare statistical data for inclusion in reports to data monitoring committees, federal regulatory agencies": "onet-16244-prepare-statistical-data-inclusion-reports",
  "Determine project plans, timelines, or technical objectives for statistical aspects of biological research studies": "onet-16247-project-plans-timelines-technical-objectives",
  "Write program code to analyze data with statistical analysis software": "onet-16249-write-program-code-analyze-data",
  "Write detailed analysis plans and descriptions of analyses and findings for research protocols or reports": "onet-16250-write-detailed-analysis-plans-descriptions",
  "Write work instruction manuals, data capture guidelines, or standard operating procedures": "onet-16273-write-instruction-manuals-data-capture",
  "Track the flow of work forms, including in-house data flow or electronic forms transfer": "onet-16274-track-flow-forms-house-data",
  "Prepare data analysis listings and activity, performance, or progress reports": "onet-16277-prepare-data-analysis-listings-activity",
  "Perform quality control audits to ensure accuracy, completeness, or proper usage of clinical systems and data": "onet-16278-perform-quality-control-audits-accuracy",
  "Monitor work productivity or quality to ensure compliance with standard operating procedures": "onet-16279-monitor-productivity-quality-compliance-standard",
  "Generate data queries, based on validation checks or errors and omissions identified during data entry": "onet-16280-generate-data-queries-validation-checks",
  "Design and validate clinical databases, including designing or testing logic checks": "onet-16281-design-validate-clinical-databases-designing",
  "Analyze clinical data using appropriate statistical tools": "onet-16283-analyze-clinical-data-statistical-tools",
  "Process clinical data, including receipt, entry, verification, or filing of information": "onet-16284-process-clinical-data-receipt-entry",
  "Develop project-specific data management plans that address areas such as coding, reporting, or transfer of data": "onet-16285-develop-project-data-management-plans",
  "Prepare and structure data warehouses for storing data": "onet-21101-prepare-structure-data-warehouses-storing",
  "Test changes to database applications or systems": "onet-21651-test-changes-database-applications",
  "Develop data model describing data elements and their use, following procedures and using pen": "onet-21652-develop-data-model-describing-data",
  "Develop methods for integrating different products so they work properly together": "onet-21653-develop-methods-integrating-different-products",
  "Establish and calculate optimum values for database parameters, using manuals and calculators": "onet-21654-establish-calculate-optimum-values-database"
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
