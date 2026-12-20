#!/usr/bin/env python3
"""Deterministic renderer for onet-16235-analyze-interpret-disseminate-performance-data."""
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

    def fn_render_pf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        p50 = u.int_in(d["p50_ms"], 1, 60000)
        p95 = u.int_in(d["p95_ms"], 1, 120000)
        sla = u.int_in(d["sla_ms"], 1, 120000)
        if None in (p50, p95, sla) or p95 < p50:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tail_ratio_x100": u.div_he(p95 * 100, p50),
            "headroom_ms": sla - p95,
            "meets_sla": p95 <= sla,
        }

    def fn_render_rg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["enrolled"], 1, 1000000)
        cp = u.int_in(d["completed"], 0, 1000000)
        ae = u.int_in(d["ae_count"], 0, 1000000)
        if None in (en, cp, ae) or cp > en or ae > en:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "completion_bps": u.div_he(cp * 10000, en),
            "ae_rate_bps": u.div_he(ae * 10000, en),
            "dropouts": en - cp,
        }

    def fn_render_bt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["arms"], 1, 20)
        pa = u.int_in(d["per_arm"], 5, 50000)
        wk = u.int_in(d["wks_per_arm"], 1, 260)
        if None in (ar, pa, wk):
            return u.inv(tid, "bad_input")
        tot = ar * pa
        return {
            "task_id": tid,
            "status": "valid",
            "total_subjects": tot,
            "study_weeks": wk + 4,
            "powered": tot >= 100,
        }

    def fn_render_sc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rows_n"], 1, 100000000)
        nr = u.int_in(d["null_rows"], 0, 100000000)
        ck = u.int_in(d["cols_k"], 1, 10000)
        if None in (rn, nr, ck) or nr > rn:
            return u.inv(tid, "bad_input")
        cl = rn - nr
        return {
            "task_id": tid,
            "status": "valid",
            "clean_rows": cl,
            "clean_bps": u.div_he(cl * 10000, rn),
            "cell_count": cl * ck,
        }

    def fn_render_ap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pe = u.int_in(d["primary_ep"], 1, 10)
        se = u.int_in(d["sec_ep"], 0, 50)
        al = u.int_in(d["alpha_bps"], 10, 1000)
        if None in (pe, se, al):
            return u.inv(tid, "bad_input")
        tot = pe + se
        return {
            "task_id": tid,
            "status": "valid",
            "total_endpoints": tot,
            "bonf_alpha_bps": u.div_he(al, pe),
            "multiplicity_adj": pe > 1,
        }

    RENDER_FNS = {
        "onet-16235-analyze-interpret-disseminate-performance-data": fn_render_pf,
        "onet-16244-prepare-statistical-data-inclusion-reports": fn_render_rg,
        "onet-16247-project-plans-timelines-technical-objectives": fn_render_bt,
        "onet-16249-write-program-code-analyze-data": fn_render_sc,
        "onet-16250-write-detailed-analysis-plans-descriptions": fn_render_ap,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_sop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sections"], 1, 500)
        rv = u.int_in(d["reviewed"], 0, 500)
        vr = u.int_in(d["rev_ver"], 1, 100)
        if None in (sc, rv, vr) or rv > sc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "review_bps": u.div_he(rv * 10000, sc),
            "pending_sections": sc - rv,
            "publish_ok": rv == sc,
        }

    def fn_render_frm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["received"], 1, 1000000)
        en = u.int_in(d["entered"], 0, 1000000)
        vf = u.int_in(d["verified"], 0, 1000000)
        if None in (rc, en, vf) or en > rc or vf > en:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "entry_backlog": rc - en,
            "verify_backlog": en - vf,
            "verified_bps": u.div_he(vf * 10000, rc),
        }

    def fn_render_act(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ls = u.int_in(d["listings"], 1, 10000)
        so = u.int_in(d["signed_off"], 0, 10000)
        fl = u.int_in(d["open_flags"], 0, 100000)
        if None in (ls, so, fl) or so > ls:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "signoff_bps": u.div_he(so * 10000, ls),
            "remaining_listings": ls - so,
            "lock_ready": so == ls and fl == 0,
        }

    def fn_render_qc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fields_chk"], 1, 10000000)
        ef = u.int_in(d["err_found"], 0, 10000000)
        mx = u.int_in(d["max_err_bps"], 0, 10000)
        if None in (fc, ef, mx) or ef > fc:
            return u.inv(tid, "bad_input")
        eb = u.div_he(ef * 10000, fc)
        return {
            "task_id": tid,
            "status": "valid",
            "err_rate_bps": eb,
            "accuracy_bps": 10000 - eb,
            "qc_pass": eb <= mx,
        }

    def fn_render_prd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fd = u.int_in(d["forms_done"], 0, 100000)
        tf = u.int_in(d["target_forms"], 1, 100000)
        se = u.int_in(d["sop_err"], 0, 100000)
        if None in (fd, tf, se):
            return u.inv(tid, "bad_input")
        pb = u.div_he(fd * 10000, tf)
        return {
            "task_id": tid,
            "status": "valid",
            "attainment_bps": pb,
            "on_target": fd >= tf and se == 0,
        }

    RENDER_FNS = {
        "onet-16273-write-instruction-manuals-data-capture": fn_render_sop,
        "onet-16274-track-flow-forms-house-data": fn_render_frm,
        "onet-16277-prepare-data-analysis-listings-activity": fn_render_act,
        "onet-16278-perform-quality-control-audits-accuracy": fn_render_qc,
        "onet-16279-monitor-productivity-quality-compliance-standard": fn_render_prd,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_dq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["open_q"], 0, 100000)
        an = u.int_in(d["answered_q"], 0, 100000)
        cl = u.int_in(d["closed_q"], 0, 100000)
        if None in (op, an, cl):
            return u.inv(tid, "bad_input")
        tot = op + an + cl
        cb = 10000 if tot == 0 else u.div_he(cl * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_queries": tot,
            "unresolved_q": op + an,
            "closed_bps": cb,
        }

    def fn_render_cv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        er = u.int_in(d["edit_rules"], 1, 10000)
        pr = u.int_in(d["passed_rules"], 0, 10000)
        uc = u.int_in(d["uat_cycles"], 1, 20)
        if None in (er, pr, uc) or pr > er:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "failed_rules": er - pr,
            "pass_bps": u.div_he(pr * 10000, er),
            "go_live_ok": er == pr,
        }

    def fn_render_cs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["ctrl_mean_x10"], -100000, 100000)
        tm = u.int_in(d["trt_mean_x10"], -100000, 100000)
        sd = u.int_in(d["sd_x10"], 1, 100000)
        if None in (cm, tm, sd):
            return u.inv(tid, "bad_input")
        diff = tm - cm
        sgn = -1 if diff < 0 else 1
        cohen_x100 = sgn * u.div_he(abs(diff) * 100, sd)
        return {
            "task_id": tid,
            "status": "valid",
            "mean_diff_x10": diff,
            "cohen_d_x100": cohen_x100,
            "large_effect": abs(cohen_x100) >= 80,
        }

    def fn_render_cr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cp = u.int_in(d["crf_pages"], 1, 1000000)
        de = u.int_in(d["double_entered"], 0, 1000000)
        ds = u.int_in(d["discrepancies"], 0, 1000000)
        if None in (cp, de, ds) or de > cp or ds > de:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "de_cov_bps": u.div_he(de * 10000, cp),
            "disc_bps": 0 if de == 0 else u.div_he(ds * 10000, de),
        }

    def fn_render_dm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 500)
        tb = u.int_in(d["tables_dmp"], 1, 500)
        td = u.int_in(d["transfer_days"], 1, 90)
        if None in (st, tb, td):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "site_table_pairs": st * tb,
            "transfers_per_yr": 365 // td,
            "weekly_or_faster": td <= 7,
        }

    RENDER_FNS = {
        "onet-16280-generate-data-queries-validation-checks": fn_render_dq,
        "onet-16281-design-validate-clinical-databases-designing": fn_render_cv,
        "onet-16283-analyze-clinical-data-statistical-tools": fn_render_cs,
        "onet-16284-process-clinical-data-receipt-entry": fn_render_cr,
        "onet-16285-develop-project-data-management-plans": fn_render_dm,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_dw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fact_tbl"], 1, 500)
        dt = u.int_in(d["dim_tbl"], 1, 2000)
        rg = u.int_in(d["raw_gb"], 1, 10000000)
        cp = u.int_in(d["comp_pct"], 0, 95)
        if None in (ft, dt, rg, cp):
            return u.inv(tid, "bad_input")
        stored = u.div_he(rg * (100 - cp), 100)
        return {
            "task_id": tid,
            "status": "valid",
            "total_tables": ft + dt,
            "stored_gb": stored,
            "saved_gb": rg - stored,
        }

    def fn_render_cg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ms = u.int_in(d["mig_steps"], 1, 500)
        rb = u.int_in(d["rollback_ok"], 0, 500)
        dt = u.int_in(d["downtime_s"], 0, 86400)
        if None in (ms, rb, dt) or rb > ms:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rollback_bps": u.div_he(rb * 10000, ms),
            "zero_downtime": dt == 0,
            "safe_deploy": rb == ms and dt <= 60,
        }

    def fn_render_el(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        el = u.int_in(d["elements"], 1, 100000)
        ty = u.int_in(d["typed_el"], 0, 100000)
        pi = u.int_in(d["pii_el"], 0, 100000)
        if None in (el, ty, pi) or ty > el or pi > el:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "typed_bps": u.div_he(ty * 10000, el),
            "pii_bps": u.div_he(pi * 10000, el),
            "needs_masking": pi > 0,
        }

    def fn_render_pi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sy = u.int_in(d["systems"], 2, 100)
        ad = u.int_in(d["adapters"], 1, 5000)
        sm = u.int_in(d["sync_min"], 1, 1440)
        if None in (sy, ad, sm):
            return u.inv(tid, "bad_input")
        mesh = (sy * (sy - 1)) // 2
        return {
            "task_id": tid,
            "status": "valid",
            "full_mesh_links": mesh,
            "syncs_per_day": 1440 // sm,
            "hub_efficient": ad < mesh,
        }

    def fn_render_op(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["ram_mb"], 1024, 4194304)
        cn = u.int_in(d["conns"], 10, 10000)
        wm = u.int_in(d["work_mem_mb"], 1, 4096)
        if None in (rm, cn, wm):
            return u.inv(tid, "bad_input")
        sb = rm // 4
        peak_wm = cn * wm
        return {
            "task_id": tid,
            "status": "valid",
            "shared_buf_mb": sb,
            "peak_work_mb": peak_wm,
            "mem_safe": (sb + peak_wm) <= (rm * 3 // 4),
        }

    RENDER_FNS = {
        "onet-21101-prepare-structure-data-warehouses-storing": fn_render_dw,
        "onet-21651-test-changes-database-applications": fn_render_cg,
        "onet-21652-develop-data-model-describing-data": fn_render_el,
        "onet-21653-develop-methods-integrating-different-products": fn_render_pi,
        "onet-21654-establish-calculate-optimum-values-database": fn_render_op,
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
