#!/usr/bin/env python3
"""Clean-room independent verifier for onet-7533-develop-modify-astronomy-programs-public."""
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
    def fn_check_astro(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = []
        for k in REQ_FIELDS[tid]:
            if k not in d or d[k] is None: need.append(k)
        if need: return u.need(tid, need)
        code = u.str_id(d["program_id"]); minutes = u.int_in(d["duration_min"], 10, 600); seq = d["modules"]
        if code is None or minutes is None or not isinstance(seq, list) or len(seq) == 0: return u.inv(tid, "bad_input")
        acc = 0; i = 0
        while i < len(seq):
            v = u.int_in(seq[i], 1, 120)
            if v is None: return u.inv(tid, "bad_input")
            acc += v; i += 1
        excess = acc - minutes
        if excess < 0: excess = 0
        return {"task_id": tid, "status": "valid", "program_id": code, "duration_min": minutes, "modules": len(seq), "total_min": acc, "over_min": excess, "utilization_bps": u.div_he(acc * 10000, minutes)}

    def fn_check_econ(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        horizon = u.int_in(d["horizon"], 1, 12); series = d["values"]
        if horizon is None or not isinstance(series, list) or len(series) < 2: return u.inv(tid, "bad_input")
        clean = []; idx = 0
        while idx < len(series):
            item = u.int_in(series[idx], 1, 1000000)
            if item is None: return u.inv(tid, "bad_input")
            clean.append(item); idx += 1
        n = len(clean); s = 0
        for item in clean: s += item
        delta = clean[n - 1] - clean[0]
        return {"task_id": tid, "status": "valid", "values": n, "horizon": horizon, "mean": u.div_he(s, n), "growth_bps": u.div_he(delta * 10000, clean[0]), "forecast": clean[n - 1] + u.div_he(delta * horizon, n - 1)}

    def fn_check_renew(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for name in REQ_FIELDS[tid]:
            if name not in d or d[name] is None: absent.append(name)
        if absent: return u.need(tid, absent)
        p = u.int_in(d["production"], 0, 1000000000); c = u.int_in(d["consumption"], 0, 1000000000)
        rate = u.int_in(d["growth_bps"], -5000, 5000); span = u.int_in(d["years"], 1, 50)
        if p is None or c is None or rate is None or span is None: return u.inv(tid, "bad_input")
        p2 = p + u.div_he(p * rate * span, 10000); c2 = c + u.div_he(c * rate * span, 10000)
        return {"task_id": tid, "status": "valid", "production": p, "consumption": c, "growth_bps": rate, "years": span, "net_now": p - c, "forecast_prod": p2, "forecast_cons": c2, "forecast_net": p2 - c2}

    def fn_check_survey(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        missing = []
        for f in REQ_FIELDS[tid]:
            if f not in d or d[f] is None: missing.append(f)
        if missing: return u.need(tid, missing)
        raw = d["responses"]
        if not isinstance(raw, list) or not raw: return u.inv(tid, "bad_input")
        clean = []; i = 0
        while i < len(raw):
            v = u.int_in(raw[i], 1, 5)
            if v is None: return u.inv(tid, "bad_input")
            clean.append(v); i += 1
        count = len(clean); s = 0; high = 0
        for v in clean:
            s += v
            if v > 3: high += 1
        return {"task_id": tid, "status": "valid", "responses": count, "n": count, "mean_bps": u.div_he(s * 10000, count), "positive_bps": u.div_he(high * 10000, count)}

    def fn_check_records(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = []
        for name in REQ_FIELDS[tid]:
            if name not in d or d[name] is None: absent.append(name)
        if absent: return u.need(tid, absent)
        threshold = u.int_in(d["threshold"], 0, 100000); rows = d["records"]
        if threshold is None or not isinstance(rows, list) or len(rows) == 0: return u.inv(tid, "bad_input")
        clean = []; idx = 0
        while idx < len(rows):
            v = u.int_in(rows[idx], 0, 100000)
            if v is None: return u.inv(tid, "bad_input")
            clean.append(v); idx += 1
        count = len(clean); s = 0; over = 0
        for v in clean:
            s += v
            if v > threshold: over += 1
        return {"task_id": tid, "status": "valid", "records": count, "threshold": threshold, "n": count, "mean": u.div_he(s, count), "above": over, "above_bps": u.div_he(over * 10000, count)}

    CHECK_FNS = {
        "onet-7533-develop-modify-astronomy-programs-public": fn_check_astro,
        "onet-7538-compile-analyze-report-data-explain": fn_check_econ,
        "onet-7543-forecast-production-consumption-renewable-resource": fn_check_renew,
        "onet-7545-prepare-present-summaries-analyses-survey": fn_check_survey,
        "onet-7547-analyze-data-surveys-old-records": fn_check_records,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_analyze(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("product_id", "test_value", "lower_limit", "upper_limit")
        absent = []
        for k in keys:
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        vals = {}
        vals["product_id"] = u.str_id(d["product_id"])
        vals["test_value"] = u.int_in(d["test_value"], -1000000, 1000000)
        vals["lower_limit"] = u.int_in(d["lower_limit"], -1000000, 1000000)
        vals["upper_limit"] = u.int_in(d["upper_limit"], -1000000, 1000000)
        if any(v is None for v in vals.values()):
            return u.inv(tid, "bad_input")
        if vals["lower_limit"] > vals["upper_limit"]:
            return u.inv(tid, "bad_input")
        tv = vals["test_value"]
        label = "accept" if (tv >= vals["lower_limit"] and tv <= vals["upper_limit"]) else "reject"
        return {"task_id": tid, "status": "valid", "product_id": vals["product_id"], "classification": label, "test_value": tv, "lower_limit": vals["lower_limit"], "upper_limit": vals["upper_limit"]}

    def fn_check_measure(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("container_id", "gross_weight_mg", "tare_weight_mg", "min_net_mg", "max_net_mg")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        vals = [u.str_id(d["container_id"]), u.int_in(d["gross_weight_mg"], 0, 100000000), u.int_in(d["tare_weight_mg"], 0, 100000000), u.int_in(d["min_net_mg"], 0, 100000000), u.int_in(d["max_net_mg"], 0, 100000000)]
        if None in vals:
            return u.inv(tid, "bad_input")
        cid, gross, tare, mn, mx = vals
        if gross < tare or mn > mx:
            return u.inv(tid, "bad_input")
        net = gross - tare
        label = "within_spec" if (net >= mn and net <= mx) else "out_of_spec"
        return {"task_id": tid, "status": "valid", "container_id": cid, "net_mg": net, "classification": label, "gross_weight_mg": gross, "tare_weight_mg": tare, "min_net_mg": mn, "max_net_mg": mx}

    def fn_check_event(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ("event_id", "x_coord", "y_coord", "z_coord", "energy_kev")
        absent = []
        for n in names:
            if n not in d or d[n] is None:
                absent.append(n)
        if absent:
            return u.need(tid, absent)
        eid = u.str_id(d["event_id"])
        coords = [u.int_in(d["x_coord"], -100000, 100000), u.int_in(d["y_coord"], -100000, 100000), u.int_in(d["z_coord"], -100000, 100000)]
        en = u.int_in(d["energy_kev"], 0, 1000000)
        if eid is None or en is None or any(c is None for c in coords):
            return u.inv(tid, "bad_input")
        rsq = 0
        for c in coords:
            rsq += c * c
        label = "low" if en < 500 else "high"
        return {"task_id": tid, "status": "valid", "event_id": eid, "radius_sq": rsq, "energy_class": label, "x_coord": coords[0], "y_coord": coords[1], "z_coord": coords[2], "energy_kev": en}

    def fn_check_report(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("report_id", "sample_count", "contaminated_count", "decontaminated_count", "threshold_bps")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        rid = u.str_id(d["report_id"])
        sc = u.int_in(d["sample_count"], 1, 1000000)
        cc = u.int_in(d["contaminated_count"], 0, 1000000)
        dc = u.int_in(d["decontaminated_count"], 0, 1000000)
        th = u.int_in(d["threshold_bps"], 0, 10000)
        if rid is None or sc is None or cc is None or dc is None or th is None:
            return u.inv(tid, "bad_input")
        if cc > sc or dc > cc:
            return u.inv(tid, "bad_input")
        rate = u.div_he(cc * 10000, sc)
        decon = 0 if cc == 0 else u.div_he(dc * 10000, cc)
        label = "pass" if rate <= th else "fail"
        return {"task_id": tid, "status": "valid", "report_id": rid, "contamination_rate_bps": rate, "decon_rate_bps": decon, "result": label, "sample_count": sc, "contaminated_count": cc, "decontaminated_count": dc, "threshold_bps": th}

    def fn_check_human(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("model_id", "trials", "successes", "baseline_bps", "improvement_bps")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        mid = u.str_id(d["model_id"])
        tr = u.int_in(d["trials"], 1, 1000000)
        su = u.int_in(d["successes"], 0, 1000000)
        bb = u.int_in(d["baseline_bps"], 0, 10000)
        ib = u.int_in(d["improvement_bps"], 0, 10000)
        if mid is None or tr is None or su is None or bb is None or ib is None:
            return u.inv(tid, "bad_input")
        if su > tr:
            return u.inv(tid, "bad_input")
        obs = u.div_he(su * 10000, tr)
        target = bb + ib
        label = "improved" if obs >= target else "not_improved"
        return {"task_id": tid, "status": "valid", "model_id": mid, "observed_bps": obs, "target_bps": target, "result": label, "trials": tr, "successes": su, "baseline_bps": bb, "improvement_bps": ib}

    CHECK_FNS = {
        "onet-7581-analyze-test-results-classify-products": fn_check_analyze,
        "onet-7585-measure-test-weigh-bottles-cans": fn_check_measure,
        "onet-7610-enter-data-computers-record-characteristics": fn_check_event,
        "onet-7612-prepare-reports-describing-contamination-tests": fn_check_report,
        "onet-8973-develop-models-computer-simulations-human": fn_check_human,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_9040(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ["sample_id", "order", "specimen_count", "leg_count", "body_mm_tenths"]
        miss = []
        for k in keys:
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["sample_id"]) is None or u.str_id(d["order"]) is None:
            return u.inv(tid, "bad_input")
        n = u.int_in(d["specimen_count"], 1, 100000)
        lg = u.int_in(d["leg_count"], 0, 20)
        bd = u.int_in(d["body_mm_tenths"], 1, 10000)
        if n is None or lg is None or bd is None:
            return u.inv(tid, "bad_input")
        if lg not in (6, 8):
            return u.inv(tid, "bad_input")
        tl = n * lg
        if tl > 2000000:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "total_legs": tl,
                "mean_body_mm_tenths": bd, "class_code": lg}

    def fn_check_9083(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("design_id", "sensor_type", "range_km_tenths", "sample_rate_hz", "power_mw", "calibration_ok")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["design_id"]) is None:
            return u.inv(tid, "bad_input")
        if d["sensor_type"] not in ("radar", "lidar", "radiometer"):
            return u.inv(tid, "bad_input")
        if d["calibration_ok"] is not True and d["calibration_ok"] is not False:
            return u.inv(tid, "bad_input")
        r = u.int_in(d["range_km_tenths"], 1, 100000)
        s = u.int_in(d["sample_rate_hz"], 1, 100000)
        p = u.int_in(d["power_mw"], 1, 1000000)
        if r is None or s is None or p is None:
            return u.inv(tid, "bad_input")
        cov = min(10000, u.div_he(r * 10000, 50000))
        ppu = u.div_he(p * 1000, s)
        ok = (d["calibration_ok"] is True) and (cov >= 5000) and (ppu <= 5000)
        return {"task_id": tid, "status": "valid", "coverage_bps": cov,
                "power_per_sample_uw": ppu, "approved": ok}

    def fn_check_9098(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("lot_id", "tensile_mpa", "yield_mpa", "elongation_bps", "spec_min_tensile_mpa", "spec_min_elongation_bps")
        miss = []
        for k in keys:
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["lot_id"]) is None:
            return u.inv(tid, "bad_input")
        ten = u.int_in(d["tensile_mpa"], 1, 5000)
        yld = u.int_in(d["yield_mpa"], 1, 5000)
        elo = u.int_in(d["elongation_bps"], 0, 10000)
        smt = u.int_in(d["spec_min_tensile_mpa"], 1, 5000)
        sme = u.int_in(d["spec_min_elongation_bps"], 0, 10000)
        if ten is None or yld is None or elo is None or smt is None or sme is None:
            return u.inv(tid, "bad_input")
        if yld > ten:
            return u.inv(tid, "bad_input")
        ratio = u.div_he(yld * 10000, ten)
        good = True
        if ten < smt:
            good = False
        if elo < sme:
            good = False
        if ratio < 6000:
            good = False
        return {"task_id": tid, "status": "valid", "yield_ratio_bps": ratio, "conforms": good}

    def fn_check_9100(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("site_id", "aquifer_depth_cm", "water_level_cm", "recharge_mm", "discharge_mm")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["site_id"]) is None:
            return u.inv(tid, "bad_input")
        a = u.int_in(d["aquifer_depth_cm"], 1, 100000)
        w = u.int_in(d["water_level_cm"], 0, 100000)
        r = u.int_in(d["recharge_mm"], 0, 100000)
        q = u.int_in(d["discharge_mm"], 0, 100000)
        if a is None or w is None or r is None or q is None:
            return u.inv(tid, "bad_input")
        if w > a:
            return u.inv(tid, "bad_input")
        net = r - q
        return {"task_id": tid, "status": "valid", "saturated_thickness_cm": a - w,
                "net_flux_mm": net, "surplus": net > 0}

    def fn_check_9108(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("gauge_id", "obs_date", "level_cm", "inflow_cms_hundredths", "outflow_cms_hundredths")
        miss = []
        for k in keys:
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["gauge_id"]) is None:
            return u.inv(tid, "bad_input")
        if u.parse_date(d["obs_date"]) is None:
            return u.inv(tid, "bad_input")
        lvl = u.int_in(d["level_cm"], -100000, 100000)
        inf = u.int_in(d["inflow_cms_hundredths"], 0, 10000000)
        outf = u.int_in(d["outflow_cms_hundredths"], 0, 10000000)
        if lvl is None or inf is None or outf is None:
            return u.inv(tid, "bad_input")
        net = inf - outf
        return {"task_id": tid, "status": "valid", "net_flow_cms_hundredths": net,
                "daily_volume_m3": u.div_he(net * 86400, 100), "rising": net > 0}

    CHECK_FNS = {
        "onet-9040-identify-classify-species-insects-allied": fn_check_9040,
        "onet-9083-design-develop-new-equipment-methods": fn_check_9083,
        "onet-9098-test-metals-conformance-specifications-mechanical": fn_check_9098,
        "onet-9100-study-document-quantities-distribution-disposition": fn_check_9100,
        "onet-9108-measure-graph-phenomena-lake-levels": fn_check_9108,
    }
    return CHECK_FNS


def _init_b3():
    import math

    def _bb_check(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        temp = u.int_in(d.get("temp_k"), 1, 100000)
        emis = u.int_in(d.get("emissivity"), 1, 1000)
        if temp is None or emis is None: return u.inv(tid, "bad_input")
        t2 = temp * temp
        t4 = t2 * t2
        flux = u.div_he(emis * 5670374419 * t4, 10**17)
        wien = u.div_he(2897771955, temp)
        return {"task_id": tid, "status": "valid", "flux_mw_m2": flux, "wien_nm_x1000": wien}

    def _bolt_check(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        grade = u.str_id(d.get("grade"), 20)
        dia = u.int_in(d.get("diameter_mm"), 1, 1000)
        kf = u.int_in(d.get("k_factor"), 1, 1000)
        if grade is None or dia is None or kf is None: return u.inv(tid, "bad_input")
        strengths = {"4.6": 225, "5.8": 380, "8.8": 580, "10.9": 830, "12.9": 970}
        if grade not in strengths: return u.inv(tid, "bad_input")
        sp = strengths[grade]
        area_x100 = u.div_he(314159265 * dia * dia, 4 * 10**6)
        clamp = u.div_he(sp * area_x100, 100)
        torque_x100 = u.div_he(kf * dia * clamp, 1000)
        return {"task_id": tid, "status": "valid", "clamp_n": clamp, "torque_nm_x100": torque_x100}

    def _chem_check(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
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

    def _cie_check(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
        r = u.int_in(d.get("r"), 0, 255)
        g = u.int_in(d.get("g"), 0, 255)
        b = u.int_in(d.get("b"), 0, 255)
        if None in (r, g, b): return u.inv(tid, "bad_input")
        L, a, bb = _srgb_to_lab(r, g, b)
        L2, a2, b2 = _srgb_to_lab(255, 255, 255)
        de = _de2000(L, a, bb, L2, a2, b2)
        return {"task_id": tid, "status": "valid", "L_x100": int(round(L*100)), "a_x100": int(round(a*100)), "b_x100": int(round(bb*100)), "de2000_x100": int(round(de*100))}

    def _col_check(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        missing = []
        for f in req:
            if f not in d: missing.append(f)
        if missing: return u.need(tid, missing)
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

    CHECK_FNS = {"std-blackbody-planck-wien-calc": _bb_check, "std-bolt-torque-preload-iso898": _bolt_check, "std-chemical-molarity-dilution": _chem_check, "std-cie-xyz-lab-deltae2000": _cie_check, "std-column-euler-johnson-buckle": _col_check}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Develop and modify astronomy-related programs for public presentation": "onet-7533-develop-modify-astronomy-programs-public",
  "Compile, analyze, and report data to explain economic phenomena and forecast market trends": "onet-7538-compile-analyze-report-data-explain",
  "Forecast production and consumption of renewable resources and supply, consumption": "onet-7543-forecast-production-consumption-renewable-resource",
  "Prepare and present summaries and analyses of survey data": "onet-7545-prepare-present-summaries-analyses-survey",
  "Analyze data from surveys, old records, or case studies, using statistical software": "onet-7547-analyze-data-surveys-old-records",
  "Analyze test results to classify products or compare results with standard tables": "onet-7581-analyze-test-results-classify-products",
  "Measure, test, or weigh bottles, cans, or other containers to ensure that hardness, strength": "onet-7585-measure-test-weigh-bottles-cans",
  "Enter data into computers to record characteristics of nuclear events or to locate coordinates of particles": "onet-7610-enter-data-computers-record-characteristics",
  "Prepare reports describing contamination tests, material or equipment decontaminated": "onet-7612-prepare-reports-describing-contamination-tests",
  "Develop models or computer simulations of human biobehavioral systems to obtain data": "onet-8973-develop-models-computer-simulations-human",
  "Identify or classify species of insects or allied forms, such as mites or spiders": "onet-9040-identify-classify-species-insects-allied",
  "Design or develop new equipment or methods for meteorological data collection, remote sensing": "onet-9083-design-develop-new-equipment-methods",
  "Test metals to determine conformance to specifications of mechanical strength, strength-weight ratio, ductility": "onet-9098-test-metals-conformance-specifications-mechanical",
  "Study and document quantities, distribution, disposition, and development of underground and surface waters": "onet-9100-study-document-quantities-distribution-disposition",
  "Measure and graph phenomena such as lake levels, stream flows, and changes in water volumes": "onet-9108-measure-graph-phenomena-lake-levels",
  "Surface temperature K & emissivity to Stefan-Boltzmann & Wien peak": "std-blackbody-planck-wien-calc",
  "Metric/SAE bolt grade, diameter & K-factor to clamp load & torque": "std-bolt-torque-preload-iso898",
  "Reagent % w/w, density & MW to exact stock mL dilution & osmolarity": "std-chemical-molarity-dilution",
  "sRGB / CIE XYZ / CIELAB L*a*b* converter & exact CIEDE2000 Delta-E": "std-cie-xyz-lab-deltae2000",
  "Column length, K-factor, I, A & Sy to slenderness KL/r & buckle load": "std-column-euler-johnson-buckle"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
