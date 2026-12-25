#!/usr/bin/env python3
"""Deterministic renderer for onet-7533-develop-modify-astronomy-programs-public."""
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
  "onet-7533-develop-modify-astronomy-programs-public": "onet-7533-develop-modify-astronomy-programs-public",
  "onet-7538-compile-analyze-report-data-explain": "onet-7538-compile-analyze-report-data-explain",
  "onet-7543-forecast-production-consumption-renewable-resource": "onet-7543-forecast-production-consumption-renewable-resource",
  "onet-7545-prepare-present-summaries-analyses-survey": "onet-7545-prepare-present-summaries-analyses-survey",
  "onet-7547-analyze-data-surveys-old-records": "onet-7547-analyze-data-surveys-old-records",
  "onet-7581-analyze-test-results-classify-products": "onet-7581-analyze-test-results-classify-products",
  "onet-7585-measure-test-weigh-bottles-cans": "onet-7585-measure-test-weigh-bottles-cans",
  "onet-7610-enter-data-computers-record-characteristics": "onet-7610-enter-data-computers-record-characteristics",
  "onet-7612-prepare-reports-describing-contamination-tests": "onet-7612-prepare-reports-describing-contamination-tests",
  "onet-8973-develop-models-computer-simulations-human": "onet-8973-develop-models-computer-simulations-human",
  "onet-9040-identify-classify-species-insects-allied": "onet-9040-identify-classify-species-insects-allied",
  "onet-9083-design-develop-new-equipment-methods": "onet-9083-design-develop-new-equipment-methods",
  "onet-9098-test-metals-conformance-specifications-mechanical": "onet-9098-test-metals-conformance-specifications-mechanical",
  "onet-9100-study-document-quantities-distribution-disposition": "onet-9100-study-document-quantities-distribution-disposition",
  "onet-9108-measure-graph-phenomena-lake-levels": "onet-9108-measure-graph-phenomena-lake-levels",
  "std-blackbody-planck-wien-calc": "std-blackbody-planck-wien-calc",
  "std-bolt-torque-preload-iso898": "std-bolt-torque-preload-iso898",
  "std-chemical-molarity-dilution": "std-chemical-molarity-dilution",
  "std-cie-xyz-lab-deltae2000": "std-cie-xyz-lab-deltae2000",
  "std-column-euler-johnson-buckle": "std-column-euler-johnson-buckle"
}
REQ_FIELDS = {
  "onet-7533-develop-modify-astronomy-programs-public": [
    "program_id",
    "duration_min",
    "modules"
  ],
  "onet-7538-compile-analyze-report-data-explain": [
    "values",
    "horizon"
  ],
  "onet-7543-forecast-production-consumption-renewable-resource": [
    "production",
    "consumption",
    "growth_bps",
    "years"
  ],
  "onet-7545-prepare-present-summaries-analyses-survey": [
    "responses"
  ],
  "onet-7547-analyze-data-surveys-old-records": [
    "records",
    "threshold"
  ],
  "onet-7581-analyze-test-results-classify-products": [
    "product_id",
    "test_value",
    "lower_limit",
    "upper_limit"
  ],
  "onet-7585-measure-test-weigh-bottles-cans": [
    "container_id",
    "gross_weight_mg",
    "tare_weight_mg",
    "min_net_mg",
    "max_net_mg"
  ],
  "onet-7610-enter-data-computers-record-characteristics": [
    "event_id",
    "x_coord",
    "y_coord",
    "z_coord",
    "energy_kev"
  ],
  "onet-7612-prepare-reports-describing-contamination-tests": [
    "report_id",
    "sample_count",
    "contaminated_count",
    "decontaminated_count",
    "threshold_bps"
  ],
  "onet-8973-develop-models-computer-simulations-human": [
    "model_id",
    "trials",
    "successes",
    "baseline_bps",
    "improvement_bps"
  ],
  "onet-9040-identify-classify-species-insects-allied": [
    "sample_id",
    "order",
    "specimen_count",
    "leg_count",
    "body_mm_tenths"
  ],
  "onet-9083-design-develop-new-equipment-methods": [
    "design_id",
    "sensor_type",
    "range_km_tenths",
    "sample_rate_hz",
    "power_mw",
    "calibration_ok"
  ],
  "onet-9098-test-metals-conformance-specifications-mechanical": [
    "lot_id",
    "tensile_mpa",
    "yield_mpa",
    "elongation_bps",
    "spec_min_tensile_mpa",
    "spec_min_elongation_bps"
  ],
  "onet-9100-study-document-quantities-distribution-disposition": [
    "site_id",
    "aquifer_depth_cm",
    "water_level_cm",
    "recharge_mm",
    "discharge_mm"
  ],
  "onet-9108-measure-graph-phenomena-lake-levels": [
    "gauge_id",
    "obs_date",
    "level_cm",
    "inflow_cms_hundredths",
    "outflow_cms_hundredths"
  ],
  "std-blackbody-planck-wien-calc": [
    "temp_k",
    "emissivity"
  ],
  "std-bolt-torque-preload-iso898": [
    "grade",
    "diameter_mm",
    "k_factor"
  ],
  "std-chemical-molarity-dilution": [
    "pct_w_w",
    "density_g_ml",
    "mw",
    "target_m",
    "stock_ml"
  ],
  "std-cie-xyz-lab-deltae2000": [
    "r",
    "g",
    "b"
  ],
  "std-column-euler-johnson-buckle": [
    "length_mm",
    "k_factor",
    "inertia_mm4",
    "area_mm2",
    "sy_mpa"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-7533-develop-modify-astronomy-programs-public": [
    "duration_min",
    "modules",
    "program_id"
  ],
  "onet-7538-compile-analyze-report-data-explain": [
    "horizon",
    "values"
  ],
  "onet-7543-forecast-production-consumption-renewable-resource": [
    "consumption",
    "growth_bps",
    "production",
    "years"
  ],
  "onet-7545-prepare-present-summaries-analyses-survey": [
    "responses"
  ],
  "onet-7547-analyze-data-surveys-old-records": [
    "records",
    "threshold"
  ],
  "onet-7581-analyze-test-results-classify-products": [
    "lower_limit",
    "product_id",
    "test_value",
    "upper_limit"
  ],
  "onet-7585-measure-test-weigh-bottles-cans": [
    "container_id",
    "gross_weight_mg",
    "max_net_mg",
    "min_net_mg",
    "tare_weight_mg"
  ],
  "onet-7610-enter-data-computers-record-characteristics": [
    "energy_kev",
    "event_id",
    "x_coord",
    "y_coord",
    "z_coord"
  ],
  "onet-7612-prepare-reports-describing-contamination-tests": [
    "contaminated_count",
    "decontaminated_count",
    "report_id",
    "sample_count",
    "threshold_bps"
  ],
  "onet-8973-develop-models-computer-simulations-human": [
    "baseline_bps",
    "improvement_bps",
    "model_id",
    "successes",
    "trials"
  ],
  "onet-9040-identify-classify-species-insects-allied": [
    "body_mm_tenths",
    "leg_count",
    "order",
    "sample_id",
    "specimen_count"
  ],
  "onet-9083-design-develop-new-equipment-methods": [
    "calibration_ok",
    "design_id",
    "power_mw",
    "range_km_tenths",
    "sample_rate_hz",
    "sensor_type"
  ],
  "onet-9098-test-metals-conformance-specifications-mechanical": [
    "elongation_bps",
    "lot_id",
    "spec_min_elongation_bps",
    "spec_min_tensile_mpa",
    "tensile_mpa",
    "yield_mpa"
  ],
  "onet-9100-study-document-quantities-distribution-disposition": [
    "aquifer_depth_cm",
    "discharge_mm",
    "recharge_mm",
    "site_id",
    "water_level_cm"
  ],
  "onet-9108-measure-graph-phenomena-lake-levels": [
    "gauge_id",
    "inflow_cms_hundredths",
    "level_cm",
    "obs_date",
    "outflow_cms_hundredths"
  ],
  "std-blackbody-planck-wien-calc": [
    "emissivity",
    "temp_k"
  ],
  "std-bolt-torque-preload-iso898": [
    "diameter_mm",
    "grade",
    "k_factor"
  ],
  "std-chemical-molarity-dilution": [
    "density_g_ml",
    "mw",
    "pct_w_w",
    "stock_ml",
    "target_m"
  ],
  "std-cie-xyz-lab-deltae2000": [
    "b",
    "g",
    "r"
  ],
  "std-column-euler-johnson-buckle": [
    "area_mm2",
    "inertia_mm4",
    "k_factor",
    "length_mm",
    "sy_mpa"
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
    def fn_render_astro(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["program_id"]); dur = u.int_in(d["duration_min"], 10, 600); mods = d["modules"]
        if pid is None or dur is None or not isinstance(mods, list) or not mods: return u.inv(tid, "bad_input")
        vals = []
        for x in mods:
            y = u.int_in(x, 1, 120)
            if y is None: return u.inv(tid, "bad_input")
            vals.append(y)
        total = sum(vals); over = total - dur if total > dur else 0
        return {"task_id": tid, "status": "valid", "program_id": pid, "duration_min": dur, "modules": len(vals), "total_min": total, "over_min": over, "utilization_bps": u.div_he(total * 10000, dur)}

    def fn_render_econ(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        vals = d["values"]; hor = u.int_in(d["horizon"], 1, 12)
        if hor is None or not isinstance(vals, list) or len(vals) < 2: return u.inv(tid, "bad_input")
        arr = []
        for x in vals:
            y = u.int_in(x, 1, 1000000)
            if y is None: return u.inv(tid, "bad_input")
            arr.append(y)
        total = sum(arr); mean = u.div_he(total, len(arr))
        growth = u.div_he((arr[-1] - arr[0]) * 10000, arr[0])
        forecast = arr[-1] + u.div_he((arr[-1] - arr[0]) * hor, len(arr) - 1)
        return {"task_id": tid, "status": "valid", "values": len(arr), "horizon": hor, "mean": mean, "growth_bps": growth, "forecast": forecast}

    def fn_render_renew(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        prod = u.int_in(d["production"], 0, 1000000000); cons = u.int_in(d["consumption"], 0, 1000000000)
        g = u.int_in(d["growth_bps"], -5000, 5000); yrs = u.int_in(d["years"], 1, 50)
        if prod is None or cons is None or g is None or yrs is None: return u.inv(tid, "bad_input")
        fp = prod + u.div_he(prod * g * yrs, 10000); fc = cons + u.div_he(cons * g * yrs, 10000)
        return {"task_id": tid, "status": "valid", "production": prod, "consumption": cons, "growth_bps": g, "years": yrs, "net_now": prod - cons, "forecast_prod": fp, "forecast_cons": fc, "forecast_net": fp - fc}

    def fn_render_survey(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        resp = d["responses"]
        if not isinstance(resp, list) or len(resp) == 0: return u.inv(tid, "bad_input")
        arr = []
        for x in resp:
            y = u.int_in(x, 1, 5)
            if y is None: return u.inv(tid, "bad_input")
            arr.append(y)
        n = len(arr); total = sum(arr); pos = 0
        for y in arr:
            if y >= 4: pos += 1
        return {"task_id": tid, "status": "valid", "responses": n, "n": n, "mean_bps": u.div_he(total * 10000, n), "positive_bps": u.div_he(pos * 10000, n)}

    def fn_render_records(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        recs = d["records"]; thr = u.int_in(d["threshold"], 0, 100000)
        if thr is None or not isinstance(recs, list) or len(recs) == 0: return u.inv(tid, "bad_input")
        arr = []
        for x in recs:
            y = u.int_in(x, 0, 100000)
            if y is None: return u.inv(tid, "bad_input")
            arr.append(y)
        n = len(arr); total = sum(arr); above = 0
        for y in arr:
            if y > thr: above += 1
        return {"task_id": tid, "status": "valid", "records": n, "threshold": thr, "n": n, "mean": u.div_he(total, n), "above": above, "above_bps": u.div_he(above * 10000, n)}

    RENDER_FNS = {
        "onet-7533-develop-modify-astronomy-programs-public": fn_render_astro,
        "onet-7538-compile-analyze-report-data-explain": fn_render_econ,
        "onet-7543-forecast-production-consumption-renewable-resource": fn_render_renew,
        "onet-7545-prepare-present-summaries-analyses-survey": fn_render_survey,
        "onet-7547-analyze-data-surveys-old-records": fn_render_records,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_analyze(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("product_id", "test_value", "lower_limit", "upper_limit")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d["product_id"])
        tv = u.int_in(d["test_value"], -1000000, 1000000)
        lo = u.int_in(d["lower_limit"], -1000000, 1000000)
        hi = u.int_in(d["upper_limit"], -1000000, 1000000)
        if pid is None or tv is None or lo is None or hi is None or lo > hi:
            return u.inv(tid, "bad_input")
        cls = "accept" if lo <= tv <= hi else "reject"
        return {"task_id": tid, "status": "valid", "product_id": pid, "classification": cls, "test_value": tv, "lower_limit": lo, "upper_limit": hi}

    def fn_render_measure(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("container_id", "gross_weight_mg", "tare_weight_mg", "min_net_mg", "max_net_mg")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cid = u.str_id(d["container_id"])
        gross = u.int_in(d["gross_weight_mg"], 0, 100000000)
        tare = u.int_in(d["tare_weight_mg"], 0, 100000000)
        mn = u.int_in(d["min_net_mg"], 0, 100000000)
        mx = u.int_in(d["max_net_mg"], 0, 100000000)
        if cid is None or gross is None or tare is None or mn is None or mx is None or gross < tare or mn > mx:
            return u.inv(tid, "bad_input")
        net = gross - tare
        cls = "within_spec" if mn <= net <= mx else "out_of_spec"
        return {"task_id": tid, "status": "valid", "container_id": cid, "net_mg": net, "classification": cls, "gross_weight_mg": gross, "tare_weight_mg": tare, "min_net_mg": mn, "max_net_mg": mx}

    def fn_render_event(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("event_id", "x_coord", "y_coord", "z_coord", "energy_kev")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        eid = u.str_id(d["event_id"])
        x = u.int_in(d["x_coord"], -100000, 100000)
        y = u.int_in(d["y_coord"], -100000, 100000)
        z = u.int_in(d["z_coord"], -100000, 100000)
        en = u.int_in(d["energy_kev"], 0, 1000000)
        if eid is None or x is None or y is None or z is None or en is None:
            return u.inv(tid, "bad_input")
        rsq = x * x + y * y + z * z
        ec = "low" if en < 500 else "high"
        return {"task_id": tid, "status": "valid", "event_id": eid, "radius_sq": rsq, "energy_class": ec, "x_coord": x, "y_coord": y, "z_coord": z, "energy_kev": en}

    def fn_render_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("report_id", "sample_count", "contaminated_count", "decontaminated_count", "threshold_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["report_id"])
        sc = u.int_in(d["sample_count"], 1, 1000000)
        cc = u.int_in(d["contaminated_count"], 0, 1000000)
        dc = u.int_in(d["decontaminated_count"], 0, 1000000)
        th = u.int_in(d["threshold_bps"], 0, 10000)
        if rid is None or sc is None or cc is None or dc is None or th is None or cc > sc or dc > cc:
            return u.inv(tid, "bad_input")
        rate = u.div_he(cc * 10000, sc)
        decon = u.div_he(dc * 10000, cc) if cc > 0 else 0
        res = "pass" if rate <= th else "fail"
        return {"task_id": tid, "status": "valid", "report_id": rid, "contamination_rate_bps": rate, "decon_rate_bps": decon, "result": res, "sample_count": sc, "contaminated_count": cc, "decontaminated_count": dc, "threshold_bps": th}

    def fn_render_human(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("model_id", "trials", "successes", "baseline_bps", "improvement_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        mid = u.str_id(d["model_id"])
        tr = u.int_in(d["trials"], 1, 1000000)
        su = u.int_in(d["successes"], 0, 1000000)
        bb = u.int_in(d["baseline_bps"], 0, 10000)
        ib = u.int_in(d["improvement_bps"], 0, 10000)
        if mid is None or tr is None or su is None or bb is None or ib is None or su > tr:
            return u.inv(tid, "bad_input")
        obs = u.div_he(su * 10000, tr)
        target = bb + ib
        res = "improved" if obs >= target else "not_improved"
        return {"task_id": tid, "status": "valid", "model_id": mid, "observed_bps": obs, "target_bps": target, "result": res, "trials": tr, "successes": su, "baseline_bps": bb, "improvement_bps": ib}

    RENDER_FNS = {
        "onet-7581-analyze-test-results-classify-products": fn_render_analyze,
        "onet-7585-measure-test-weigh-bottles-cans": fn_render_measure,
        "onet-7610-enter-data-computers-record-characteristics": fn_render_event,
        "onet-7612-prepare-reports-describing-contamination-tests": fn_render_report,
        "onet-8973-develop-models-computer-simulations-human": fn_render_human,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_9040(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sample_id", "order", "specimen_count", "leg_count", "body_mm_tenths")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        sid = u.str_id(d.get("sample_id"))
        order = u.str_id(d.get("order"))
        cnt = u.int_in(d.get("specimen_count"), 1, 100000)
        legs = u.int_in(d.get("leg_count"), 0, 20)
        body = u.int_in(d.get("body_mm_tenths"), 1, 10000)
        if None in (sid, order, cnt, legs, body):
            return u.inv(tid, "bad_input")
        if legs != 6 and legs != 8:
            return u.inv(tid, "bad_input")
        total_legs = cnt * legs
        if total_legs > 2000000:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_legs": total_legs,
                "mean_body_mm_tenths": u.div_he(cnt * body, cnt), "class_code": legs}

    def fn_render_9083(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("design_id", "sensor_type", "range_km_tenths", "sample_rate_hz", "power_mw", "calibration_ok")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        did = u.str_id(d.get("design_id"))
        st = d.get("sensor_type")
        if not isinstance(st, str) or st not in ("radar", "lidar", "radiometer"):
            return u.inv(tid, "bad_input")
        rng = u.int_in(d.get("range_km_tenths"), 1, 100000)
        rate = u.int_in(d.get("sample_rate_hz"), 1, 100000)
        pwr = u.int_in(d.get("power_mw"), 1, 1000000)
        cal = d.get("calibration_ok")
        if not isinstance(cal, bool):
            return u.inv(tid, "bad_input")
        if did is None or rng is None or rate is None or pwr is None:
            return u.inv(tid, "bad_input")
        cov = u.div_he(rng * 10000, 50000)
        if cov > 10000:
            cov = 10000
        ppu = u.div_he(pwr * 1000, rate)
        return {"task_id": tid, "status": "valid", "coverage_bps": cov,
                "power_per_sample_uw": ppu, "approved": bool(cal) and cov >= 5000 and ppu <= 5000}

    def fn_render_9098(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("lot_id", "tensile_mpa", "yield_mpa", "elongation_bps", "spec_min_tensile_mpa", "spec_min_elongation_bps")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        lid = u.str_id(d.get("lot_id"))
        t = u.int_in(d.get("tensile_mpa"), 1, 5000)
        y = u.int_in(d.get("yield_mpa"), 1, 5000)
        el = u.int_in(d.get("elongation_bps"), 0, 10000)
        st = u.int_in(d.get("spec_min_tensile_mpa"), 1, 5000)
        se = u.int_in(d.get("spec_min_elongation_bps"), 0, 10000)
        if None in (lid, t, y, el, st, se):
            return u.inv(tid, "bad_input")
        if y > t:
            return u.inv(tid, "bad_input")
        ratio = u.div_he(y * 10000, t)
        return {"task_id": tid, "status": "valid", "yield_ratio_bps": ratio,
                "conforms": (t >= st) and (el >= se) and (ratio >= 6000)}

    def fn_render_9100(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site_id", "aquifer_depth_cm", "water_level_cm", "recharge_mm", "discharge_mm")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        sid = u.str_id(d.get("site_id"))
        aq = u.int_in(d.get("aquifer_depth_cm"), 1, 100000)
        wl = u.int_in(d.get("water_level_cm"), 0, 100000)
        rc = u.int_in(d.get("recharge_mm"), 0, 100000)
        dc = u.int_in(d.get("discharge_mm"), 0, 100000)
        if None in (sid, aq, wl, rc, dc):
            return u.inv(tid, "bad_input")
        if wl > aq:
            return u.inv(tid, "bad_input")
        net = rc - dc
        return {"task_id": tid, "status": "valid", "saturated_thickness_cm": aq - wl,
                "net_flux_mm": net, "surplus": net > 0}

    def fn_render_9108(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("gauge_id", "obs_date", "level_cm", "inflow_cms_hundredths", "outflow_cms_hundredths")
        if any(k not in d for k in req):
            return u.need(tid, [k for k in req if k not in d])
        gid = u.str_id(d.get("gauge_id"))
        dt = u.parse_date(d.get("obs_date"))
        lvl = u.int_in(d.get("level_cm"), -100000, 100000)
        inf = u.int_in(d.get("inflow_cms_hundredths"), 0, 10000000)
        outf = u.int_in(d.get("outflow_cms_hundredths"), 0, 10000000)
        if None in (gid, dt, lvl, inf, outf):
            return u.inv(tid, "bad_input")
        net = inf - outf
        return {"task_id": tid, "status": "valid", "net_flow_cms_hundredths": net,
                "daily_volume_m3": u.div_he(net * 86400, 100), "rising": net > 0}

    RENDER_FNS = {
        "onet-9040-identify-classify-species-insects-allied": fn_render_9040,
        "onet-9083-design-develop-new-equipment-methods": fn_render_9083,
        "onet-9098-test-metals-conformance-specifications-mechanical": fn_render_9098,
        "onet-9100-study-document-quantities-distribution-disposition": fn_render_9100,
        "onet-9108-measure-graph-phenomena-lake-levels": fn_render_9108,
    }
    return RENDER_FNS


def _init_b3():
    import math

    def _bb_render(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        t = u.int_in(d.get("temp_k"), 1, 100000)
        e = u.int_in(d.get("emissivity"), 1, 1000)
        if t is None or e is None: return u.inv(tid, "bad_input")
        t4 = t * t * t * t
        flux = u.div_he(e * 5670374419 * t4, 10**17)
        wien = u.div_he(2897771955, t)
        return {"task_id": tid, "status": "valid", "flux_mw_m2": flux, "wien_nm_x1000": wien}

    def _bolt_render(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        grade = u.str_id(d.get("grade"), 20)
        dia = u.int_in(d.get("diameter_mm"), 1, 1000)
        kf = u.int_in(d.get("k_factor"), 1, 1000)
        if grade is None or dia is None or kf is None: return u.inv(tid, "bad_input")
        table = {"4.6": 225, "5.8": 380, "8.8": 580, "10.9": 830, "12.9": 970}
        if grade not in table: return u.inv(tid, "bad_input")
        sp = table[grade]
        area_x100 = u.div_he(314159265 * dia * dia, 4 * 10**6)
        clamp = u.div_he(sp * area_x100, 100)
        torque_x100 = u.div_he(kf * dia * clamp, 1000)
        return {"task_id": tid, "status": "valid", "clamp_n": clamp, "torque_nm_x100": torque_x100}

    def _chem_render(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        pct = u.int_in(d.get("pct_w_w"), 1, 100000)
        dens = u.int_in(d.get("density_g_ml"), 1, 100000)
        mw = u.int_in(d.get("mw"), 1, 1000000)
        tgt = u.int_in(d.get("target_m"), 1, 1000000)
        stock = u.int_in(d.get("stock_ml"), 1, 1000000)
        if None in (pct, dens, mw, tgt, stock): return u.inv(tid, "bad_input")
        m_x1000 = u.div_he(pct * dens * 10000, mw)
        v1_x100 = u.div_he(tgt * stock * 100, m_x1000) if m_x1000 else 0
        return {"task_id": tid, "status": "valid", "stock_m_x1000": m_x1000, "dilute_ml_x100": v1_x100, "osm_mosm_l": m_x1000}

    def _de2000(L1, a1, b1, L2, a2, b2):
        C1 = math.hypot(a1, b1); C2 = math.hypot(a2, b2)
        Cb = (C1 + C2) / 2
        G = 0.5 * (1 - math.sqrt(Cb**7 / (Cb**7 + 25**7)))
        a1p = (1 + G) * a1; a2p = (1 + G) * a2
        C1p = math.hypot(a1p, b1); C2p = math.hypot(a2p, b2)
        h1p = math.degrees(math.atan2(b1, a1p)) % 360
        h2p = math.degrees(math.atan2(b2, a2p)) % 360
        dLp = L2 - L1; dCp = C2p - C1p
        if C1p * C2p == 0: dhp = 0
        elif abs(h2p - h1p) <= 180: dhp = h2p - h1p
        elif h2p - h1p > 180: dhp = h2p - h1p - 360
        else: dhp = h2p - h1p + 360
        dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))
        Lbp = (L1 + L2) / 2; Cbp = (C1p + C2p) / 2
        if C1p * C2p == 0: hbp = h1p + h2p
        elif abs(h1p - h2p) <= 180: hbp = (h1p + h2p) / 2
        elif h1p + h2p < 360: hbp = (h1p + h2p + 360) / 2
        else: hbp = (h1p + h2p - 360) / 2
        T = 1 - 0.17*math.cos(math.radians(hbp - 30)) + 0.24*math.cos(math.radians(2*hbp)) + 0.32*math.cos(math.radians(3*hbp + 6)) - 0.20*math.cos(math.radians(4*hbp - 63))
        dth = 30 * math.exp(-((hbp - 275) / 25) ** 2)
        Rc = 2 * math.sqrt(Cbp**7 / (Cbp**7 + 25**7))
        Sl = 1 + (0.015 * (Lbp - 50)**2) / math.sqrt(20 + (Lbp - 50)**2)
        Sc = 1 + 0.045 * Cbp
        Sh = 1 + 0.015 * Cbp * T
        Rt = -math.sin(math.radians(2 * dth)) * Rc
        return math.sqrt((dLp/Sl)**2 + (dCp/Sc)**2 + (dHp/Sh)**2 + Rt * (dCp/Sc) * (dHp/Sh))

    def _srgb_to_lab(r, g, b):
        def lin(v):
            c = v / 255.0
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        rl, gl, bl = lin(r), lin(g), lin(b)
        X = 0.4124564*rl + 0.3575761*gl + 0.1804375*bl
        Y = 0.2126729*rl + 0.7151522*gl + 0.0721750*bl
        Z = 0.0193339*rl + 0.1191920*gl + 0.9503041*bl
        Xn, Yn, Zn = 0.95047, 1.0, 1.08883
        def f(t):
            return t ** (1/3) if t > 0.008856 else 7.787 * t + 16/116
        fx, fy, fz = f(X/Xn), f(Y/Yn), f(Z/Zn)
        return (116*fy - 16, 500*(fx - fy), 200*(fy - fz))

    def _cie_render(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        r = u.int_in(d.get("r"), 0, 255)
        g = u.int_in(d.get("g"), 0, 255)
        b = u.int_in(d.get("b"), 0, 255)
        if None in (r, g, b): return u.inv(tid, "bad_input")
        L, a, bb = _srgb_to_lab(r, g, b)
        L2, a2, b2 = _srgb_to_lab(255, 255, 255)
        de = _de2000(L, a, bb, L2, a2, b2)
        return {"task_id": tid, "status": "valid", "L_x100": int(round(L*100)), "a_x100": int(round(a*100)), "b_x100": int(round(bb*100)), "de2000_x100": int(round(de*100))}

    def _col_render(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss: return u.need(tid, miss)
        L = u.int_in(d.get("length_mm"), 1, 1000000)
        K = u.int_in(d.get("k_factor"), 1, 1000)
        I = u.int_in(d.get("inertia_mm4"), 1, 10**12)
        A = u.int_in(d.get("area_mm2"), 1, 10**9)
        Sy = u.int_in(d.get("sy_mpa"), 1, 100000)
        if None in (L, K, I, A, Sy): return u.inv(tid, "bad_input")
        E = 200000
        r = math.sqrt(I / A)
        KLr = (K / 100.0) * L / r
        Fe = math.pi**2 * E / (KLr**2)
        Fy = Sy
        if Fe >= 0.44 * Fy:
            Fcr = (0.658 ** (Fy / Fe)) * Fy
        else:
            Fcr = 0.877 * Fe
        P = Fcr * A
        return {"task_id": tid, "status": "valid", "slender_x100": int(round(KLr*100)), "fcr_x100": int(round(Fcr*100)), "buckle_n": int(round(P))}

    RENDER_FNS = {"std-blackbody-planck-wien-calc": _bb_render, "std-bolt-torque-preload-iso898": _bolt_render, "std-chemical-molarity-dilution": _chem_render, "std-cie-xyz-lab-deltae2000": _cie_render, "std-column-euler-johnson-buckle": _col_render}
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
