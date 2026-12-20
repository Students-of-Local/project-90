#!/usr/bin/env python3
"""Deterministic renderer for onet-22170-write-reports-clients-maintain-required."""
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
  "onet-22170-write-reports-clients-maintain-required": "onet-22170-write-reports-clients-maintain-required",
  "onet-22224-write-prepare-detailed-clinical-neuropsychologica": "onet-22224-write-prepare-detailed-clinical-neuropsychologica",
  "onet-22226-prepare-reports-statistics-charts-graphs": "onet-22226-prepare-reports-statistics-charts-graphs",
  "onet-22238-record-exact-locations-conditions-artifacts": "onet-22238-record-exact-locations-conditions-artifacts",
  "onet-22246-create-data-records-use-describing": "onet-22246-create-data-records-use-describing",
  "onet-22264-compile-log-record-testing-operational": "onet-22264-compile-log-record-testing-operational",
  "onet-22267-prepare-review-professional-technical-reports": "onet-22267-prepare-review-professional-technical-reports",
  "onet-22269-read-study-reports-order-compile": "onet-22269-read-study-reports-order-compile",
  "onet-22272-assemble-maintain-distribute-library-record": "onet-22272-assemble-maintain-distribute-library-record",
  "onet-22289-compile-data-used-address-environmental": "onet-22289-compile-data-used-address-environmental",
  "onet-22291-evaluate-interpret-seismic-data-aid": "onet-22291-evaluate-interpret-seismic-data-aid",
  "onet-22319-calculate-equipment-operating-factors-radiation": "onet-22319-calculate-equipment-operating-factors-radiation",
  "onet-225-create-prepare-requisition-graphic-narrative": "onet-225-create-prepare-requisition-graphic-narrative",
  "onet-3641-maintain-project-logbook-records-computer": "onet-3641-maintain-project-logbook-records-computer",
  "onet-3644-review-technical-documents-completeness-conformanc": "onet-3644-review-technical-documents-completeness-conformanc",
  "onet-3646-review-plans-schedule": "onet-3646-review-plans-schedule",
  "onet-3654-produce-environmental-assessment-reports-tabulatin": "onet-3654-produce-environmental-assessment-reports-tabulatin",
  "onet-3658-develop-plans-writing-specifications-establishing": "onet-3658-develop-plans-writing-specifications-establishing",
  "onet-5523-write-drafts-legislative-proposals-prepare": "onet-5523-write-drafts-legislative-proposals-prepare",
  "onet-5524-forecast-political-economic-social-trends": "onet-5524-forecast-political-economic-social-trends"
}
REQ_FIELDS = {
  "onet-22170-write-reports-clients-maintain-required": [
    "clients",
    "reports_sent",
    "forms_ok"
  ],
  "onet-22224-write-prepare-detailed-clinical-neuropsychologica": [
    "raw_score",
    "mean_val",
    "sd_val"
  ],
  "onet-22226-prepare-reports-statistics-charts-graphs": [
    "pop_base",
    "pop_now",
    "years"
  ],
  "onet-22238-record-exact-locations-conditions-artifacts": [
    "artifacts",
    "geotagged",
    "intact_cnt"
  ],
  "onet-22246-create-data-records-use-describing": [
    "records",
    "coded",
    "missing_key"
  ],
  "onet-22264-compile-log-record-testing-operational": [
    "runs",
    "valid_runs",
    "uptime_min",
    "sched_min"
  ],
  "onet-22267-prepare-review-professional-technical-reports": [
    "samples",
    "retested",
    "pass_cnt"
  ],
  "onet-22269-read-study-reports-order-compile": [
    "cores",
    "assay_ppm",
    "cutoff_ppm"
  ],
  "onet-22272-assemble-maintain-distribute-library-record": [
    "items",
    "cataloged",
    "checked_out"
  ],
  "onet-22289-compile-data-used-address-environmental": [
    "water_m",
    "min_water",
    "clay_cm",
    "min_clay"
  ],
  "onet-22291-evaluate-interpret-seismic-data-aid": [
    "p_ms",
    "s_ms",
    "vel_ms"
  ],
  "onet-22319-calculate-equipment-operating-factors-radiation": [
    "kv",
    "ma",
    "ms_exp",
    "max_mas_x10"
  ],
  "onet-225-create-prepare-requisition-graphic-narrative": [
    "res_ha",
    "com_ha",
    "ind_ha",
    "green_ha"
  ],
  "onet-3641-maintain-project-logbook-records-computer": [
    "entries",
    "dated",
    "backed_up"
  ],
  "onet-3644-review-technical-documents-completeness-conformanc": [
    "checks",
    "passed",
    "majors"
  ],
  "onet-3646-review-plans-schedule": [
    "task_hrs",
    "crew_hrs_day",
    "cap_days"
  ],
  "onet-3654-produce-environmental-assessment-reports-tabulatin": [
    "sites",
    "exceed_cnt",
    "tables_cnt"
  ],
  "onet-3658-develop-plans-writing-specifications-establishing": [
    "mat_cents",
    "staff_hrs",
    "rate_cents",
    "fac_cents"
  ],
  "onet-5523-write-drafts-legislative-proposals-prepare": [
    "clauses",
    "reviewed",
    "fiscal_ok"
  ],
  "onet-5524-forecast-political-economic-social-trends": [
    "base_idx",
    "delta_bps",
    "periods"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-22170-write-reports-clients-maintain-required": [
    "clients",
    "forms_ok",
    "reports_sent"
  ],
  "onet-22224-write-prepare-detailed-clinical-neuropsychologica": [
    "mean_val",
    "raw_score",
    "sd_val"
  ],
  "onet-22226-prepare-reports-statistics-charts-graphs": [
    "pop_base",
    "pop_now",
    "years"
  ],
  "onet-22238-record-exact-locations-conditions-artifacts": [
    "artifacts",
    "geotagged",
    "intact_cnt"
  ],
  "onet-22246-create-data-records-use-describing": [
    "coded",
    "missing_key",
    "records"
  ],
  "onet-22264-compile-log-record-testing-operational": [
    "runs",
    "sched_min",
    "uptime_min",
    "valid_runs"
  ],
  "onet-22267-prepare-review-professional-technical-reports": [
    "pass_cnt",
    "retested",
    "samples"
  ],
  "onet-22269-read-study-reports-order-compile": [
    "assay_ppm",
    "cores",
    "cutoff_ppm"
  ],
  "onet-22272-assemble-maintain-distribute-library-record": [
    "cataloged",
    "checked_out",
    "items"
  ],
  "onet-22289-compile-data-used-address-environmental": [
    "clay_cm",
    "min_clay",
    "min_water",
    "water_m"
  ],
  "onet-22291-evaluate-interpret-seismic-data-aid": [
    "p_ms",
    "s_ms",
    "vel_ms"
  ],
  "onet-22319-calculate-equipment-operating-factors-radiation": [
    "kv",
    "ma",
    "max_mas_x10",
    "ms_exp"
  ],
  "onet-225-create-prepare-requisition-graphic-narrative": [
    "com_ha",
    "green_ha",
    "ind_ha",
    "res_ha"
  ],
  "onet-3641-maintain-project-logbook-records-computer": [
    "backed_up",
    "dated",
    "entries"
  ],
  "onet-3644-review-technical-documents-completeness-conformanc": [
    "checks",
    "majors",
    "passed"
  ],
  "onet-3646-review-plans-schedule": [
    "cap_days",
    "crew_hrs_day",
    "task_hrs"
  ],
  "onet-3654-produce-environmental-assessment-reports-tabulatin": [
    "exceed_cnt",
    "sites",
    "tables_cnt"
  ],
  "onet-3658-develop-plans-writing-specifications-establishing": [
    "fac_cents",
    "mat_cents",
    "rate_cents",
    "staff_hrs"
  ],
  "onet-5523-write-drafts-legislative-proposals-prepare": [
    "clauses",
    "fiscal_ok",
    "reviewed"
  ],
  "onet-5524-forecast-political-economic-social-trends": [
    "base_idx",
    "delta_bps",
    "periods"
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

    def fn_render_crpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clients"], 1, 10000)
        rs = u.int_in(d["reports_sent"], 0, 10000)
        fo = u.int_in(d["forms_ok"], 0, 10000)
        if None in (cl, rs, fo) or rs > cl or fo > cl:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_rpts": cl - rs,
            "pending_forms": cl - fo,
            "compliant": rs == cl and fo == cl,
        }

    def fn_render_nrpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["raw_score"], 0, 500)
        mv = u.int_in(d["mean_val"], 1, 500)
        sd = u.int_in(d["sd_val"], 1, 100)
        if None in (rs, mv, sd):
            return u.inv(tid, "bad_input")
        z_x100 = u.div_he((rs - mv) * 100, sd)
        band = "impaired" if z_x100 <= -150 else ("low_avg" if z_x100 < -50 else "average")
        return {
            "task_id": tid,
            "status": "valid",
            "z_x100": z_x100,
            "band": band,
        }

    def fn_render_pstd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pb = u.int_in(d["pop_base"], 1, 10**9)
        pn = u.int_in(d["pop_now"], 0, 10**9)
        yr = u.int_in(d["years"], 1, 100)
        if None in (pb, pn, yr):
            return u.inv(tid, "bad_input")
        chg = pn - pb
        return {
            "task_id": tid,
            "status": "valid",
            "net_change": chg,
            "pct_bps": u.div_he(chg * 10000, pb),
            "avg_per_yr": u.div_he(chg, yr),
        }

    def fn_render_alog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["artifacts"], 1, 100000)
        gt = u.int_in(d["geotagged"], 0, 100000)
        ic = u.int_in(d["intact_cnt"], 0, 100000)
        if None in (ar, gt, ic) or gt > ar or ic > ar:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untagged": ar - gt,
            "intact_bps": u.div_he(ic * 10000, ar),
            "fully_logged": gt == ar,
        }

    def fn_render_sdat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["records"], 1, 10**6)
        cd = u.int_in(d["coded"], 0, 10**6)
        mk = u.int_in(d["missing_key"], 0, 10**6)
        if None in (rc, cd, mk) or cd > rc or mk > rc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded": rc - cd,
            "coded_bps": u.div_he(cd * 10000, rc),
            "ready": cd == rc and mk == 0,
        }

    RENDER_FNS = {
        "onet-22170-write-reports-clients-maintain-required": fn_render_crpt,
        "onet-22224-write-prepare-detailed-clinical-neuropsychologica": fn_render_nrpt,
        "onet-22226-prepare-reports-statistics-charts-graphs": fn_render_pstd,
        "onet-22238-record-exact-locations-conditions-artifacts": fn_render_alog,
        "onet-22246-create-data-records-use-describing": fn_render_sdat,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_olog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs"], 1, 100000)
        vr = u.int_in(d["valid_runs"], 0, 100000)
        um = u.int_in(d["uptime_min"], 0, 10**6)
        sm = u.int_in(d["sched_min"], 1, 10**6)
        if None in (rn, vr, um, sm) or vr > rn or um > sm:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": u.div_he(vr * 10000, rn),
            "uptime_bps": u.div_he(um * 10000, sm),
            "downtime_min": sm - um,
        }

    def fn_render_srpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["samples"], 1, 100000)
        rt = u.int_in(d["retested"], 0, 100000)
        pc = u.int_in(d["pass_cnt"], 0, 100000)
        if None in (sm, rt, pc) or rt > sm or pc > sm:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": sm - pc,
            "retest_bps": u.div_he(rt * 10000, sm),
            "pass_bps": u.div_he(pc * 10000, sm),
        }

    def fn_render_gprp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["cores"], 1, 10000)
        ap = d["assay_ppm"]
        cp = u.int_in(d["cutoff_ppm"], 1, 10**6)
        if cr is None or cp is None or not isinstance(ap, list) or len(ap) != cr or cr > 200:
            return u.inv(tid, "bad_input")
        vals = []
        for x in ap:
            xi = u.int_in(x, 0, 10**6)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
        ore = sum(1 for v in vals if v >= cp)
        return {
            "task_id": tid,
            "status": "valid",
            "ore_cores": ore,
            "avg_ppm": u.div_he(sum(vals), len(vals)),
            "viable": ore * 2 >= cr,
        }

    def fn_render_lsys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 10**7)
        ct = u.int_in(d["cataloged"], 0, 10**7)
        co = u.int_in(d["checked_out"], 0, 10**7)
        if None in (it, ct, co) or ct > it or co > ct:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uncataloged": it - ct,
            "on_shelf": ct - co,
            "circ_bps": u.div_he(co * 10000, ct) if ct > 0 else 0,
        }

    def fn_render_lfil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wm = u.int_in(d["water_m"], 0, 500)
        mw = u.int_in(d["min_water"], 1, 500)
        cc = u.int_in(d["clay_cm"], 0, 2000)
        mc = u.int_in(d["min_clay"], 1, 2000)
        if None in (wm, mw, cc, mc):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "water_margin": wm - mw,
            "clay_margin": cc - mc,
            "suitable": wm >= mw and cc >= mc,
        }

    RENDER_FNS = {
        "onet-22264-compile-log-record-testing-operational": fn_render_olog,
        "onet-22267-prepare-review-professional-technical-reports": fn_render_srpt,
        "onet-22269-read-study-reports-order-compile": fn_render_gprp,
        "onet-22272-assemble-maintain-distribute-library-record": fn_render_lsys,
        "onet-22289-compile-data-used-address-environmental": fn_render_lfil,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_sei(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pm = u.int_in(d["p_ms"], 0, 10**6)
        sm = u.int_in(d["s_ms"], 1, 10**6)
        vl = u.int_in(d["vel_ms"], 1000, 15000)
        if None in (pm, sm, vl) or sm <= pm:
            return u.inv(tid, "bad_input")
        lag = sm - pm
        dist_m = u.div_he(lag * vl, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "lag_ms": lag,
            "est_dist_m": dist_m,
        }

    def fn_render_rad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kv = u.int_in(d["kv"], 20, 300)
        ma = u.int_in(d["ma"], 1, 1000)
        ms = u.int_in(d["ms_exp"], 1, 10000)
        mx = u.int_in(d["max_mas_x10"], 1, 100000)
        if None in (kv, ma, ms, mx):
            return u.inv(tid, "bad_input")
        mas_x10 = u.div_he(ma * ms, 100)
        kw = u.div_he(kv * ma, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "mas_x10": mas_x10,
            "power_kw": kw,
            "within_cap": mas_x10 <= mx,
        }

    def fn_render_luse(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["res_ha"], 0, 10**6)
        cm = u.int_in(d["com_ha"], 0, 10**6)
        id_h = u.int_in(d["ind_ha"], 0, 10**6)
        gr = u.int_in(d["green_ha"], 0, 10**6)
        if None in (rs, cm, id_h, gr) or (rs + cm + id_h + gr) == 0:
            return u.inv(tid, "bad_input")
        tot = rs + cm + id_h + gr
        gbps = u.div_he(gr * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_ha": tot,
            "green_bps": gbps,
            "meets_green": gbps >= 2000,
        }

    def fn_render_plog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 100000)
        dt = u.int_in(d["dated"], 0, 100000)
        bk = d["backed_up"]
        if en is None or dt is None or dt > en or not isinstance(bk, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "undated": en - dt,
            "audit_ok": dt == en and bk,
        }

    def fn_render_dcnf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["checks"], 1, 10000)
        ps = u.int_in(d["passed"], 0, 10000)
        mj = u.int_in(d["majors"], 0, 10000)
        if None in (ch, ps, mj) or ps > ch or mj > ch - ps:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": ch - ps,
            "pass_bps": pbps,
            "conforms": mj == 0 and pbps >= 9500,
        }

    RENDER_FNS = {
        "onet-22291-evaluate-interpret-seismic-data-aid": fn_render_sei,
        "onet-22319-calculate-equipment-operating-factors-radiation": fn_render_rad,
        "onet-225-create-prepare-requisition-graphic-narrative": fn_render_luse,
        "onet-3641-maintain-project-logbook-records-computer": fn_render_plog,
        "onet-3644-review-technical-documents-completeness-conformanc": fn_render_dcnf,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_wsch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        th = d["task_hrs"]
        ch = u.int_in(d["crew_hrs_day"], 1, 2000)
        cd = u.int_in(d["cap_days"], 1, 3650)
        if ch is None or cd is None or not isinstance(th, list) or not (1 <= len(th) <= 200):
            return u.inv(tid, "bad_input")
        tot_h = 0
        for x in th:
            xi = u.int_in(x, 1, 10000)
            if xi is None:
                return u.inv(tid, "bad_input")
            tot_h += xi
        days = (tot_h + ch - 1) // ch
        return {
            "task_id": tid,
            "status": "valid",
            "total_hrs": tot_h,
            "days_needed": days,
            "fits_sched": days <= cd,
        }

    def fn_render_easm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 10000)
        ex = u.int_in(d["exceed_cnt"], 0, 10000)
        tb = u.int_in(d["tables_cnt"], 0, 1000)
        if None in (st, ex, tb) or ex > st:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_sites": st - ex,
            "exceed_bps": u.div_he(ex * 10000, st),
            "no_impact": ex == 0 and tb >= 1,
        }

    def fn_render_wpln2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["mat_cents"], 0, 10**11)
        sh = u.int_in(d["staff_hrs"], 1, 100000)
        rc = u.int_in(d["rate_cents"], 1, 10**7)
        fc = u.int_in(d["fac_cents"], 0, 10**11)
        if None in (mc, sh, rc, fc):
            return u.inv(tid, "bad_input")
        lab = sh * rc
        return {
            "task_id": tid,
            "status": "valid",
            "labor_cents": lab,
            "plan_total": mc + lab + fc,
        }

    def fn_render_ldrf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clauses"], 1, 5000)
        rv = u.int_in(d["reviewed"], 0, 5000)
        fo = d["fiscal_ok"]
        if cl is None or rv is None or rv > cl or not isinstance(fo, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pending_clauses": cl - rv,
            "ready_introduce": rv == cl and fo,
        }

    def fn_render_tfrc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bi = u.int_in(d["base_idx"], 100, 10**6)
        db = u.int_in(d["delta_bps"], -3000, 3000)
        pr = u.int_in(d["periods"], 1, 20)
        if None in (bi, db, pr):
            return u.inv(tid, "bad_input")
        cur = bi
        for _ in range(pr):
            cur = u.div_he(cur * (10000 + db), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "proj_idx": cur,
            "net_delta": cur - bi,
            "rising": cur > bi,
        }

    RENDER_FNS = {
        "onet-3646-review-plans-schedule": fn_render_wsch,
        "onet-3654-produce-environmental-assessment-reports-tabulatin": fn_render_easm,
        "onet-3658-develop-plans-writing-specifications-establishing": fn_render_wpln2,
        "onet-5523-write-drafts-legislative-proposals-prepare": fn_render_ldrf,
        "onet-5524-forecast-political-economic-social-trends": fn_render_tfrc,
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
