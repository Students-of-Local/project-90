#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-niosh-lifting-rwl-li-calc."""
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
  "mfg-niosh-lifting-rwl-li-calc": "mfg-niosh-lifting-rwl-li-calc",
  "mfg-nonnormal-weibull-ppk-calc": "mfg-nonnormal-weibull-ppk-calc",
  "mfg-oil-analysis-wear-alarm": "mfg-oil-analysis-wear-alarm",
  "mfg-optical-flatness-fringe-qa": "mfg-optical-flatness-fringe-qa",
  "mfg-osha-300a-trir-dart-calc": "mfg-osha-300a-trir-dart-calc",
  "mfg-pm-compliance-wrench-kpi": "mfg-pm-compliance-wrench-kpi",
  "mfg-pneumatic-cylinder-scfm-calc": "mfg-pneumatic-cylinder-scfm-calc",
  "mfg-powdercoat-surface-film-calc": "mfg-powdercoat-surface-film-calc",
  "mfg-ppap-18element-level-audit": "mfg-ppap-18element-level-audit",
  "mfg-press-shrink-fit-stress": "mfg-press-shrink-fit-stress",
  "mfg-pump-affinity-npsh-margin": "mfg-pump-affinity-npsh-margin",
  "mfg-rbd-series-parallel-avail": "mfg-rbd-series-parallel-avail",
  "mfg-rcra-hazwaste-90day-clock": "mfg-rcra-hazwaste-90day-clock",
  "mfg-reflow-jstd020-profile-qa": "mfg-reflow-jstd020-profile-qa",
  "mfg-robot-cell-payload-inertia": "mfg-robot-cell-payload-inertia",
  "mfg-sls-dmls-build-tray-pack": "mfg-sls-dmls-build-tray-pack",
  "mfg-smed-changeover-split-calc": "mfg-smed-changeover-split-calc",
  "mfg-smt-cpl-centroid-alignment": "mfg-smt-cpl-centroid-alignment",
  "mfg-spc-ewma-cusum-drift-qa": "mfg-spc-ewma-cusum-drift-qa",
  "mfg-spc-imr-individual-chart": "mfg-spc-imr-individual-chart"
}
REQ_FIELDS = {
  "mfg-niosh-lifting-rwl-li-calc": [
    "load_lb",
    "hm_micro",
    "vm_micro",
    "dm_micro",
    "am_micro",
    "fm_micro",
    "cm_micro"
  ],
  "mfg-nonnormal-weibull-ppk-calc": [
    "lower_limit",
    "upper_limit"
  ],
  "mfg-oil-analysis-wear-alarm": [
    "baseline_visc_cst",
    "baseline_tan_centi"
  ],
  "mfg-optical-flatness-fringe-qa": [
    "wavelength_nm",
    "tolerance_nm"
  ],
  "mfg-osha-300a-trir-dart-calc": [
    "hours_worked"
  ],
  "mfg-pm-compliance-wrench-kpi": [
    "work_orders"
  ],
  "mfg-pneumatic-cylinder-scfm-calc": [
    "bore",
    "rod",
    "stroke",
    "psi",
    "cpm"
  ],
  "mfg-powdercoat-surface-film-calc": [
    "area",
    "mils",
    "sg100",
    "eff",
    "rack_density",
    "cost_cents"
  ],
  "mfg-ppap-18element-level-audit": [
    "level",
    "flags"
  ],
  "mfg-press-shrink-fit-stress": [
    "ds",
    "dh",
    "interf",
    "e_mpsi",
    "nu100",
    "sy_ksi",
    "sf",
    "mu100",
    "len_in"
  ],
  "mfg-pump-affinity-npsh-margin": [
    "q_rated_gpm",
    "h_rated_ft",
    "bhp_rated",
    "rpm_rated",
    "rpm_new",
    "npsha_ft",
    "npshr_ft"
  ],
  "mfg-rbd-series-parallel-avail": [
    "rbd",
    "blocks",
    "target_ppm"
  ],
  "mfg-rcra-hazwaste-90day-clock": [
    "month_kg",
    "generated_on",
    "as_of",
    "waste_code"
  ],
  "mfg-reflow-jstd020-profile-qa": [
    "samples"
  ],
  "mfg-robot-cell-payload-inertia": [
    "eoat_mass_g",
    "eoat_c_mm",
    "part_mass_g",
    "part_c_mm",
    "rated_mass_g",
    "rated_j_g_mm2"
  ],
  "mfg-sls-dmls-build-tray-pack": [
    "bx",
    "by",
    "bz",
    "clr",
    "layer_um",
    "refresh_pct",
    "parts"
  ],
  "mfg-smed-changeover-split-calc": [
    "shift_min",
    "tasks"
  ],
  "mfg-smt-cpl-centroid-alignment": [
    "board_w",
    "board_h",
    "min_sep",
    "parts"
  ],
  "mfg-spc-ewma-cusum-drift-qa": [
    "target",
    "sigma",
    "k_milli",
    "h_milli",
    "lam_milli",
    "l_milli",
    "readings"
  ],
  "mfg-spc-imr-individual-chart": [
    "readings"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-niosh-lifting-rwl-li-calc": [
    "am_micro",
    "cm_micro",
    "dm_micro",
    "fm_micro",
    "hm_micro",
    "load_lb",
    "vm_micro"
  ],
  "mfg-nonnormal-weibull-ppk-calc": [
    "lower_limit",
    "measurements_csv",
    "upper_limit",
    "values"
  ],
  "mfg-oil-analysis-wear-alarm": [
    "baseline_tan_centi",
    "baseline_visc_cst",
    "lab_csv",
    "readings"
  ],
  "mfg-optical-flatness-fringe-qa": [
    "curvature_counts",
    "fringes_csv",
    "tolerance_nm",
    "wavelength_nm"
  ],
  "mfg-osha-300a-trir-dart-calc": [
    "hours_worked",
    "incidents",
    "log_csv"
  ],
  "mfg-pm-compliance-wrench-kpi": [
    "work_orders",
    "work_orders_csv"
  ],
  "mfg-pneumatic-cylinder-scfm-calc": [
    "bore",
    "cpm",
    "psi",
    "rod",
    "stroke"
  ],
  "mfg-powdercoat-surface-film-calc": [
    "area",
    "cost_cents",
    "eff",
    "mils",
    "rack_density",
    "sg100"
  ],
  "mfg-ppap-18element-level-audit": [
    "flags",
    "level"
  ],
  "mfg-press-shrink-fit-stress": [
    "dh",
    "ds",
    "e_mpsi",
    "interf",
    "len_in",
    "mu100",
    "nu100",
    "sf",
    "sy_ksi"
  ],
  "mfg-pump-affinity-npsh-margin": [
    "bhp_rated",
    "h_rated_ft",
    "npsha_ft",
    "npshr_ft",
    "q_rated_gpm",
    "rpm_new",
    "rpm_rated"
  ],
  "mfg-rbd-series-parallel-avail": [
    "blocks",
    "rbd",
    "target_ppm"
  ],
  "mfg-rcra-hazwaste-90day-clock": [
    "as_of",
    "generated_on",
    "month_kg",
    "waste_code"
  ],
  "mfg-reflow-jstd020-profile-qa": [
    "samples",
    "samples_csv"
  ],
  "mfg-robot-cell-payload-inertia": [
    "eoat_c_mm",
    "eoat_mass_g",
    "part_c_mm",
    "part_mass_g",
    "rated_j_g_mm2",
    "rated_mass_g"
  ],
  "mfg-sls-dmls-build-tray-pack": [
    "bx",
    "by",
    "bz",
    "clr",
    "layer_um",
    "parts",
    "refresh_pct"
  ],
  "mfg-smed-changeover-split-calc": [
    "shift_min",
    "tasks",
    "tasks_csv"
  ],
  "mfg-smt-cpl-centroid-alignment": [
    "board_h",
    "board_w",
    "min_sep",
    "parts",
    "parts_csv"
  ],
  "mfg-spc-ewma-cusum-drift-qa": [
    "h_milli",
    "k_milli",
    "l_milli",
    "lam_milli",
    "readings",
    "readings_csv",
    "sigma",
    "target"
  ],
  "mfg-spc-imr-individual-chart": [
    "readings",
    "readings_csv"
  ]
}.items()}
CSV_MODES = {
  "mfg-nonnormal-weibull-ppk-calc": [
    "values",
    "measurements_csv"
  ],
  "mfg-oil-analysis-wear-alarm": [
    "readings",
    "lab_csv"
  ],
  "mfg-optical-flatness-fringe-qa": [
    "curvature_counts",
    "fringes_csv"
  ],
  "mfg-osha-300a-trir-dart-calc": [
    "incidents",
    "log_csv"
  ],
  "mfg-pm-compliance-wrench-kpi": [
    "work_orders",
    "work_orders_csv"
  ],
  "mfg-reflow-jstd020-profile-qa": [
    "samples",
    "samples_csv"
  ],
  "mfg-smed-changeover-split-calc": [
    "tasks",
    "tasks_csv"
  ],
  "mfg-smt-cpl-centroid-alignment": [
    "parts",
    "parts_csv"
  ],
  "mfg-spc-ewma-cusum-drift-qa": [
    "readings",
    "readings_csv"
  ],
  "mfg-spc-imr-individual-chart": [
    "readings",
    "readings_csv"
  ]
}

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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_niosh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        keys = ("load_lb", "hm_micro", "vm_micro", "dm_micro", "am_micro", "fm_micro", "cm_micro")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        out = []
        for k in keys:
            v = d.get(k)
            if k == "load_lb":
                x = u.int_in(v, 1, 1000)
            else:
                x = u.int_in(v, 0, 1000000)
            if x is None:
                return u.inv(tid, "bad")
            out.append(x)
        load = out[0]
        prod = 1
        for m in out[1:]:
            prod = prod * m
        return {"task_id": tid, "status": "valid", "rwl_micro_lb": u.div_he(51 * prod, 10 ** 30), "li_exceeds_one": 1 if load * (10 ** 36) > 51 * prod else 0}

    def fn_check_weibull(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        missing = []
        if "lower_limit" not in d:
            missing.append("lower_limit")
        if "upper_limit" not in d:
            missing.append("upper_limit")
        if missing:
            return u.need(tid, sorted(missing))
        lo = u.int_in(d.get("lower_limit"), -10 ** 9, 10 ** 9)
        hi = u.int_in(d.get("upper_limit"), -10 ** 9, 10 ** 9)
        if lo is None or hi is None or lo >= hi:
            return u.inv(tid, "bad")
        vals = []
        if "measurements_csv" in d:
            raw = d.get("measurements_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad")
            rr = u.parse_csv(raw, ("value",), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad")
            for r in rr:
                if not isinstance(r, list) or len(r) != 1:
                    return u.inv(tid, "bad")
                x = u.csv_int(r[0], -10 ** 9, 10 ** 9)
                if x is None:
                    return u.inv(tid, "bad")
                vals.append(x)
        else:
            if "values" not in d:
                return u.need(tid, ["values"])
            raws = d.get("values")
            if not isinstance(raws, list):
                return u.inv(tid, "bad")
            for item in raws:
                x = u.int_in(item, -10 ** 9, 10 ** 9)
                if x is None:
                    return u.inv(tid, "bad")
                vals.append(x)
        if len(vals) < 2 or len(vals) > 50:
            return u.inv(tid, "bad")
        vals.sort()
        nn = len(vals)
        qs = []
        for num, den in ((135, 100000), (1, 2), (99865, 100000)):
            p = num * (nn - 1)
            idx = p // den
            rem = p % den
            if idx >= nn - 1:
                q = vals[nn - 1]
            else:
                q = vals[idx] + u.div_he((vals[idx + 1] - vals[idx]) * rem, den)
            qs.append(q)
        spread = qs[2] - qs[0]
        if spread <= 0:
            return u.inv(tid, "bad")
        side = hi - qs[1]
        if qs[1] - lo < side:
            side = qs[1] - lo
        defect = 0
        for x in vals:
            if x < lo or x > hi:
                defect += 1
        return {"task_id": tid, "status": "valid", "pp_micro": u.div_he((hi - lo) * 1000000, spread), "ppk_micro": u.div_he(2 * side * 1000000, spread), "ppm_defect": u.div_he(defect * 1000000, nn), "capable": 1 if 3 * side >= 2 * spread else 0}

    def fn_check_oil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        missing = []
        if "baseline_visc_cst" not in d:
            missing.append("baseline_visc_cst")
        if "baseline_tan_centi" not in d:
            missing.append("baseline_tan_centi")
        if missing:
            return u.need(tid, sorted(missing))
        bv = u.int_in(d.get("baseline_visc_cst"), 1, 100000)
        bt = u.int_in(d.get("baseline_tan_centi"), 0, 100000)
        if bv is None or bt is None:
            return u.inv(tid, "bad")
        rows = []
        if "lab_csv" in d:
            raw = d.get("lab_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad")
            rr = u.parse_csv(raw, ("fe_ppm", "cu_ppm", "cr_ppm", "visc_cst", "water_ppm", "tan_centi"), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad")
            for row in rr:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad")
                vals = []
                for i in range(6):
                    lo = 1 if i == 3 else 0
                    x = u.csv_int(row[i], lo, 100000)
                    if x is None:
                        return u.inv(tid, "bad")
                    vals.append(x)
                rows.append(vals)
        else:
            if "readings" not in d:
                return u.need(tid, ["readings"])
            rv = d.get("readings")
            if not isinstance(rv, list):
                return u.inv(tid, "bad")
            for row in rv:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad")
                vals = []
                for i in range(6):
                    lo = 1 if i == 3 else 0
                    x = u.int_in(row[i], lo, 100000)
                    if x is None:
                        return u.inv(tid, "bad")
                    vals.append(x)
                rows.append(vals)
        if len(rows) > 50:
            return u.inv(tid, "bad")
        bits = 0
        for r in rows:
            if abs(r[3] - bv) * 100 >= 15 * bv:
                bits |= 1
            if r[4] > 500:
                bits |= 2
            if r[5] > 2 * bt:
                bits |= 4
            if r[0] > 150:
                bits |= 8
            if r[1] > 25:
                bits |= 16
            if r[2] > 15:
                bits |= 32
        return {"task_id": tid, "status": "valid", "sample_count": len(rows), "alert_mask": bits}

    def fn_check_fringe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        missing = []
        if "wavelength_nm" not in d:
            missing.append("wavelength_nm")
        if "tolerance_nm" not in d:
            missing.append("tolerance_nm")
        if missing:
            return u.need(tid, sorted(missing))
        wn = u.int_in(d.get("wavelength_nm"), 100, 2000)
        tn = u.int_in(d.get("tolerance_nm"), 0, 1000000)
        if wn is None or tn is None:
            return u.inv(tid, "bad")
        cs = []
        if "fringes_csv" in d:
            raw = d.get("fringes_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad")
            rr = u.parse_csv(raw, ("curvature_count",), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad")
            for row in rr:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "bad")
                x = u.csv_int(row[0], -100000, 100000)
                if x is None:
                    return u.inv(tid, "bad")
                cs.append(x)
        else:
            if "curvature_counts" not in d:
                return u.need(tid, ["curvature_counts"])
            cv = d.get("curvature_counts")
            if not isinstance(cv, list):
                return u.inv(tid, "bad")
            for item in cv:
                x = u.int_in(item, -100000, 100000)
                if x is None:
                    return u.inv(tid, "bad")
                cs.append(x)
        if len(cs) < 1 or len(cs) > 50:
            return u.inv(tid, "bad")
        pv2 = (max(cs) - min(cs)) * wn
        return {"task_id": tid, "status": "valid", "flatness_nm_x2": pv2, "flatness_um_micro": u.div_he(pv2 * 1000000, 2000), "within_tolerance": 1 if pv2 <= 2 * tn else 0}

    def fn_check_osha(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        if "hours_worked" not in d:
            return u.need(tid, ["hours_worked"])
        hw = u.int_in(d.get("hours_worked"), 1, 10000000)
        if hw is None:
            return u.inv(tid, "bad")
        rows = []
        if "log_csv" in d:
            raw = d.get("log_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad")
            rr = u.parse_csv(raw, ("recordable", "dart", "lost_time", "severity_days"), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad")
            for row in rr:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad")
                a = u.csv_bool(row[0])
                b = u.csv_bool(row[1])
                c = u.csv_bool(row[2])
                s = u.csv_int(row[3], 0, 10000)
                if a is None or b is None or c is None or s is None:
                    return u.inv(tid, "bad")
                rows.append([1 if a else 0, 1 if b else 0, 1 if c else 0, s])
        else:
            if "incidents" not in d:
                return u.need(tid, ["incidents"])
            iv = d.get("incidents")
            if not isinstance(iv, list):
                return u.inv(tid, "bad")
            for row in iv:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad")
                a = u.int_in(row[0], 0, 1)
                b = u.int_in(row[1], 0, 1)
                c = u.int_in(row[2], 0, 1)
                s = u.int_in(row[3], 0, 10000)
                if a is None or b is None or c is None or s is None:
                    return u.inv(tid, "bad")
                rows.append([a, b, c, s])
        if len(rows) > 50:
            return u.inv(tid, "bad")
        rec = 0
        dart = 0
        lost = 0
        sev = 0
        for r in rows:
            a, b, c, s = r
            if b == 1 and a == 0:
                return u.inv(tid, "bad")
            if c == 1 and b == 0:
                return u.inv(tid, "bad")
            if c == 1 and s < 1:
                return u.inv(tid, "bad")
            if c == 0 and s != 0:
                return u.inv(tid, "bad")
            rec += a
            dart += b
            lost += c
            sev += s
        mult = 200000 * 1000000
        return {"task_id": tid, "status": "valid", "recordable_cases": rec, "dart_cases": dart, "lost_time_cases": lost, "severity_days_total": sev, "trir_micro": u.div_he(rec * mult, hw), "dart_micro": u.div_he(dart * mult, hw), "ltir_micro": u.div_he(lost * mult, hw)}

    CHECK_FNS = {
        "mfg-niosh-lifting-rwl-li-calc": fn_check_niosh,
        "mfg-nonnormal-weibull-ppk-calc": fn_check_weibull,
        "mfg-oil-analysis-wear-alarm": fn_check_oil,
        "mfg-optical-flatness-fringe-qa": fn_check_fringe,
        "mfg-osha-300a-trir-dart-calc": fn_check_osha,
    }
    return CHECK_FNS


def _init_b1():
    def check_pm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        jf, cf = "work_orders", "work_orders_csv"
        if jf in d and cf in d:
            return u.inv(tid, "bad_shape")
        records = []
        if cf in d:
            rows = u.parse_csv(d.get(cf), ("id", "t", "due", "done", "f", "h", "v"))
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                if type(r) is not list or len(r) != 7:
                    return u.inv(tid, "bad_row")
                wid = u.str_id(r[0], 40)
                typ = r[1]
                due = u.parse_date(r[2])
                done = u.parse_date(r[3])
                f = u.csv_int(r[4], 0, 3650)
                h = u.csv_int(r[5], 0, 100000)
                v = u.csv_bool(r[6])
                if wid is None or typ not in ("pm", "rx") or due is None or done is None or f is None or h is None or v is not True:
                    return u.inv(tid, "bad_row")
                if typ == "pm" and f < 1:
                    return u.inv(tid, "bad_row")
                records.append((typ, due, done, f, h))
        elif jf in d:
            lst = d.get(jf)
            if type(lst) is not list or not lst or len(lst) > 50:
                return u.inv(tid, "bad_row")
            for row in lst:
                if type(row) is not dict:
                    return u.inv(tid, "bad_row")
                for k in row.keys():
                    if type(k) is not str:
                        return u.inv(tid, "bad_row")
                if set(row.keys()) != {"id", "t", "due", "done", "f", "h", "v"}:
                    return u.inv(tid, "bad_row")
                wid = u.str_id(row.get("id"), 40)
                typ = row.get("t")
                due = u.parse_date(row.get("due"))
                done = u.parse_date(row.get("done"))
                f = u.int_in(row.get("f"), 0, 3650)
                h = u.int_in(row.get("h"), 0, 100000)
                v = row.get("v")
                if wid is None or type(typ) is not str or typ not in ("pm", "rx") or due is None or done is None or f is None or h is None or v is not True:
                    return u.inv(tid, "bad_row")
                if typ == "pm" and f < 1:
                    return u.inv(tid, "bad_row")
                records.append((typ, due, done, f, h))
        else:
            return u.inv(tid, "bad_shape")
        if not records:
            return u.inv(tid, "bad_row")
        pm_total = pm_ok = planned_h = emerg_h = 0
        for typ, due, done, f, h in records:
            if typ == "pm":
                pm_total += 1
                planned_h += h
                diff = (done - due).days
                diff = -diff if diff < 0 else diff
                if diff * 10 <= f:
                    pm_ok += 1
            else:
                emerg_h += h
        total_h = planned_h + emerg_h
        out = {
            "task_id": tid, "status": "valid", "pm_total": pm_total, "pm_ok": pm_ok,
            "pm_pct": u.div_he(pm_ok * 100, pm_total) if pm_total else 0,
            "planned_h": planned_h, "emerg_h": emerg_h, "total_h": total_h,
            "wrench_pct": u.div_he(planned_h * 100, total_h) if total_h else 0,
        }
        return out

    def check_cyl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        b = u.int_in(d.get("bore"), 1, 12)
        r = u.int_in(d.get("rod"), 1, 11)
        s = u.int_in(d.get("stroke"), 1, 120)
        p = u.int_in(d.get("psi"), 10, 300)
        c = u.int_in(d.get("cpm"), 1, 600)
        if b is None or r is None or s is None or p is None or c is None or r >= b:
            return u.inv(tid, "bad_val")
        a_ext = u.div_he(p * b * b * 355, 452)
        a_ret = u.div_he(p * (b * b - r * r) * 355, 452)
        euler = u.div_he(355 * 355 * 355 * 30000000 * (r ** 4), 113 * 113 * 113 * 64 * (s ** 2))
        sf = u.div_he(euler * 100, a_ext)
        scfm = u.div_he(s * (2 * b * b - r * r) * 355 * c * (10 * p + 147) * 100, 4 * 113 * 1728 * 147)
        return {
            "task_id": tid, "status": "valid", "extend_lbf": a_ext, "retract_lbf": a_ret,
            "buckling_sf_x100": sf, "buckling_ok": bool(euler >= 3 * a_ext), "scfm_x100": scfm,
        }

    def check_coat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        a = u.int_in(d.get("area"), 1, 1000000)
        m = u.int_in(d.get("mils"), 1, 100)
        g = u.int_in(d.get("sg100"), 50, 300)
        e = u.int_in(d.get("eff"), 1, 100)
        r = u.int_in(d.get("rack_density"), 1, 200)
        c = u.int_in(d.get("cost_cents"), 1, 100000)
        if a is None or m is None or g is None or e is None or r is None or c is None:
            return u.inv(tid, "bad_val")
        ta = a * r
        return {
            "task_id": tid, "status": "valid", "total_area_ft2": ta,
            "coverage_x100": u.div_he(1604 * 100 * e, g * m),
            "lbs_x100": u.div_he(ta * g * m * 100, 1604 * e),
            "total_cost_cents": u.div_he(ta * g * m * c, 1604 * e),
        }

    def check_ppap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        lv = u.int_in(d.get("level"), 1, 5)
        fl = d.get("flags")
        if lv is None:
            return u.inv(tid, "bad_val")
        if type(fl) is not list or len(fl) != 18:
            return u.inv(tid, "bad_flag")
        for x in fl:
            if type(x) is not str:
                return u.inv(tid, "bad_flag")
        allowed = {"S", "R", "W", "N"}
        if not set(fl).issubset(allowed):
            return u.inv(tid, "bad_flag")
        if lv == 1 or lv == 4:
            need = {17}
        elif lv == 2:
            need = {8, 9, 12, 13, 17}
        else:
            need = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17}
        counts = {"S": 0, "R": 0, "W": 0, "N": 0}
        bad = 0
        for idx, val in enumerate(fl):
            counts[val] += 1
            if idx in need:
                if val != "S":
                    bad += 1
            elif val == "N":
                bad += 1
        return {
            "task_id": tid, "status": "valid", "level": lv, "complete": bad == 0,
            "submitted": counts["S"], "retained": counts["R"], "waived": counts["W"],
            "missing": counts["N"], "noncompliant": bad,
        }

    def check_press(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        ds = u.int_in(d.get("ds"), 100, 20000)
        dh = u.int_in(d.get("dh"), 101, 50000)
        inter = u.int_in(d.get("interf"), 1, 500)
        e = u.int_in(d.get("e_mpsi"), 1, 100)
        nu = u.int_in(d.get("nu100"), 10, 49)
        sy = u.int_in(d.get("sy_ksi"), 10, 300)
        sf = u.int_in(d.get("sf"), 1, 10)
        mu = u.int_in(d.get("mu100"), 5, 80)
        ln = u.int_in(d.get("len_in"), 1, 100)
        if ds is None or dh is None or inter is None or e is None or nu is None or sy is None or sf is None or mu is None or ln is None:
            return u.inv(tid, "bad_val")
        if dh <= ds:
            return u.inv(tid, "bad_val")
        pressure = u.div_he(inter * (e * 1000000) * (dh * dh - ds * ds), 2 * ds * dh * dh)
        hoop = u.div_he(pressure * (dh * dh + ds * ds), dh * dh - ds * ds)
        slip = u.div_he(pressure * 355 * ds * ln * mu, 113 * 1000 * 100)
        dt = u.div_he(inter * 10000000, 65 * ds)
        return {
            "task_id": tid, "status": "valid", "pressure_psi": pressure, "hoop_psi": hoop,
            "hoop_ok": bool(hoop * sf <= sy * 1000), "slip_force_lbf": slip, "delta_t_f": dt,
        }

    CHECK_FNS = {
        "mfg-pm-compliance-wrench-kpi": check_pm,
        "mfg-pneumatic-cylinder-scfm-calc": check_cyl,
        "mfg-powdercoat-surface-film-calc": check_coat,
        "mfg-ppap-18element-level-audit": check_ppap,
        "mfg-press-shrink-fit-stress": check_press,
    }

    _DEV_FLAGS = ["R", "R", "R", "R", "R", "R", "R", "R", "S", "S", "R", "R", "S", "S", "R", "R", "W", "R"]

    _HELD_FLAGS = ["S"] * 18
    return CHECK_FNS


def _init_b2():
    def fn_check_pump(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("q_rated_gpm", "h_rated_ft", "bhp_rated", "rpm_rated", "rpm_new", "npsha_ft", "npshr_ft")
        missing = [k for k in need if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        vals = [
            u.int_in(d["q_rated_gpm"], 1, 1000000),
            u.int_in(d["h_rated_ft"], 1, 1000000),
            u.int_in(d["bhp_rated"], 1, 1000000),
            u.int_in(d["rpm_rated"], 1, 60000),
            u.int_in(d["rpm_new"], 1, 60000),
            u.int_in(d["npsha_ft"], 0, 100000),
            u.int_in(d["npshr_ft"], 0, 100000),
        ]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_input")
        q, h, b, r0, r1, na, nr = vals
        m10 = 10 * na - 11 * nr
        return {
            "task_id": tid, "status": "valid",
            "q_new_gpm": u.div_he(q * r1, r0),
            "h_new_ft": u.div_he(h * r1 * r1, r0 * r0),
            "bhp_new": u.div_he(b * r1 * r1 * r1, r0 * r0 * r0),
            "npsh_ok": m10 >= 0,
            "margin_tenths_ft": m10,
        }

    def fn_check_rbd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("rbd", "blocks", "target_ppm")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        target = u.int_in(d["target_ppm"], 0, 1000000)
        raw = d["blocks"]
        if target is None or not isinstance(raw, dict) or len(raw) == 0 or len(raw) > 40:
            return u.inv(tid, "bad_input")
        blocks = {}
        for key, val in raw.items():
            iv = u.int_in(val, 0, 1000000)
            if not isinstance(key, str) or len(key) == 0 or len(key) > 40 or iv is None:
                return u.inv(tid, "bad_input")
            blocks[key] = iv
        from fractions import Fraction
        def solve(node, level):
            if level > 8:
                return None
            if isinstance(node, str):
                if len(node) == 0 or len(node) > 40 or node not in blocks:
                    return None
                return Fraction(blocks[node], 1000000)
            if not isinstance(node, dict):
                return None
            kind = node.get("type")
            if kind in ("block", "leaf"):
                bid = node.get("id")
                if not isinstance(bid, str) or len(bid) == 0 or len(bid) > 40 or bid not in blocks:
                    return None
                return Fraction(blocks[bid], 1000000)
            if kind in ("series", "parallel"):
                kids = node.get("children")
                if not isinstance(kids, list) or len(kids) == 0 or len(kids) > 16:
                    return None
                acc = []
                for kid in kids:
                    v = solve(kid, level + 1)
                    if v is None:
                        return None
                    acc.append(v)
                if kind == "series":
                    out = Fraction(1, 1)
                    for v in acc:
                        out *= v
                    return out
                bad = Fraction(1, 1)
                for v in acc:
                    bad *= Fraction(1, 1) - v
                return Fraction(1, 1) - bad
            if kind == "koon":
                kids = node.get("children")
                if not isinstance(kids, list) or len(kids) == 0 or len(kids) > 10:
                    return None
                k = u.int_in(node.get("k"), 1, len(kids))
                if k is None:
                    return None
                if "n" in node:
                    nv = u.int_in(node.get("n"), 1, 10)
                    if nv is None or nv != len(kids):
                        return None
                acc = []
                for kid in kids:
                    v = solve(kid, level + 1)
                    if v is None:
                        return None
                    acc.append(v)
                dist = [Fraction(1, 1)] + [Fraction(0, 1)] * len(acc)
                for v in acc:
                    nxt = [Fraction(0, 1)] * (len(acc) + 1)
                    for j in range(len(acc) + 1):
                        if dist[j]:
                            nxt[j] += dist[j] * (Fraction(1, 1) - v)
                            if j + 1 <= len(acc):
                                nxt[j + 1] += dist[j] * v
                    dist = nxt
                total = Fraction(0, 1)
                for j in range(k, len(acc) + 1):
                    total += dist[j]
                return total
            return None
        frac = solve(d["rbd"], 0)
        if frac is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid",
            "availability_ppm": u.div_he(frac.numerator * 1000000, frac.denominator),
            "availability_num": frac.numerator,
            "availability_den": frac.denominator,
            "meets_target": frac.numerator * 1000000 >= target * frac.denominator,
        }

    def fn_check_rcra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("month_kg", "generated_on", "as_of", "waste_code")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        kg = u.int_in(d["month_kg"], 0, 1000000000)
        g = u.parse_date(d["generated_on"])
        a = u.parse_date(d["as_of"])
        code = u.str_id(d["waste_code"], cap=80)
        if kg is None or g is None or a is None or code is None:
            return u.inv(tid, "bad_input")
        ok_code = len(code) == 4 and code[0] in "DFKU" and code[1:].isascii() and code[1:].isdigit()
        if not ok_code:
            return u.inv(tid, "bad_input")
        days = (a - g).days
        if days < 0:
            return u.inv(tid, "bad_input")
        if kg <= 100:
            tier = "VSQG"
        elif kg <= 1000:
            tier = "SQG"
        else:
            tier = "LQG"
        limit = 90 if tier == "LQG" else 180
        left = limit - days
        return {
            "task_id": tid, "status": "valid", "generator_tier": tier,
            "storage_limit_days": limit, "days_in_storage": days,
            "days_remaining": left, "within_limit": left >= 0,
            "nearing_limit": 0 <= left <= 14,
        }

    def fn_check_reflow(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        csv_raw = d.get("samples_csv")
        json_raw = d.get("samples")
        if csv_raw is None and json_raw is None:
            return u.need(tid, ["samples"])
        pts = []
        if csv_raw is not None:
            if type(csv_raw) is not str:
                return u.inv(tid, "bad_input")
            tbl = u.parse_csv(csv_raw, ("t_ms", "temp_c"), max_rows=200)
            if type(tbl) is not list:
                return u.inv(tid, "bad_input")
            for rec in tbl:
                if type(rec) is not list or len(rec) != 2:
                    return u.inv(tid, "bad_input")
                t_val, c_val = u.csv_int(rec[0], 0, 10000000), u.csv_int(rec[1], 0, 400)
                if t_val is None or c_val is None:
                    return u.inv(tid, "bad_input")
                pts.append((t_val, c_val))
        else:
            if type(json_raw) is not list or len(json_raw) > 200:
                return u.inv(tid, "bad_input")
            for rec in json_raw:
                if not isinstance(rec, (list, tuple)) or len(rec) != 2:
                    return u.inv(tid, "bad_input")
                t_val, c_val = u.int_in(rec[0], 0, 10000000), u.int_in(rec[1], 0, 400)
                if t_val is None or c_val is None:
                    return u.inv(tid, "bad_input")
                pts.append((t_val, c_val))
        if len(pts) < 2 or any(b[0] <= a[0] for a, b in zip(pts, pts[1:])):
            return u.inv(tid, "bad_input")
        slopes = [u.div_he((b[1] - a[1]) * 1000000, b[0] - a[0]) for a, b in zip(pts, pts[1:])]
        hi_heat = max([0] + slopes)
        hi_cool = max([0] + [-s for s in slopes])
        peak_temp = max(c for _, c in pts)

        def first_crossing(thresh):
            if pts[0][1] >= thresh:
                return pts[0][0]
            for (t0, c0), (t1, c1) in zip(pts, pts[1:]):
                if c0 < thresh <= c1:
                    return t0 + u.div_he((t1 - t0) * (thresh - c0), c1 - c0)
            return None

        t_lo = first_crossing(150)
        t_hi = first_crossing(200)
        soak_ms = (t_hi - t_lo) if (t_lo is not None and t_hi is not None and t_hi >= t_lo) else 0
        tal_ms = 0
        for (t0, c0), (t1, c1) in zip(pts, pts[1:]):
            dt = t1 - t0
            if c0 >= 217 and c1 >= 217:
                tal_ms += dt
            elif c0 < 217 < c1:
                tal_ms += u.div_he(dt * (c1 - 217), c1 - c0)
            elif c0 > 217 > c1:
                tal_ms += u.div_he(dt * (c0 - 217), c0 - c1)
        return {
            "task_id": tid,
            "status": "valid",
            "max_heat_mc_per_s": hi_heat,
            "max_cool_mc_per_s": hi_cool,
            "soak_ms": soak_ms,
            "soak_s": u.div_he(soak_ms, 1000),
            "tal_217_ms": tal_ms,
            "tal_217_s": u.div_he(tal_ms, 1000),
            "peak_c": peak_temp,
            "peak_ok": 235 <= peak_temp <= 250,
        }

    def fn_check_robot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("eoat_mass_g", "eoat_c_mm", "part_mass_g", "part_c_mm", "rated_mass_g", "rated_j_g_mm2")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        def trip(v):
            if not isinstance(v, (list, tuple)) or len(v) != 3:
                return None
            out = []
            for i in range(3):
                z = u.int_in(v[i], -5000, 5000)
                if z is None:
                    return None
                out.append(z)
            return tuple(out)
        em = u.int_in(d["eoat_mass_g"], 1, 200000)
        pm = u.int_in(d["part_mass_g"], 1, 200000)
        rm = u.int_in(d["rated_mass_g"], 1, 500000)
        rj = u.int_in(d["rated_j_g_mm2"], 1, 1000000000000000000)
        ec = trip(d["eoat_c_mm"])
        pc = trip(d["part_c_mm"])
        if em is None or pm is None or rm is None or rj is None or ec is None or pc is None:
            return u.inv(tid, "bad_input")
        total = em + pm
        jx = em * (ec[1] * ec[1] + ec[2] * ec[2]) + pm * (pc[1] * pc[1] + pc[2] * pc[2])
        jy = em * (ec[0] * ec[0] + ec[2] * ec[2]) + pm * (pc[0] * pc[0] + pc[2] * pc[2])
        jz = em * (ec[0] * ec[0] + ec[1] * ec[1]) + pm * (pc[0] * pc[0] + pc[1] * pc[1])
        mok = total <= rm
        iok = jx <= rj and jy <= rj and jz <= rj
        return {
            "task_id": tid, "status": "valid",
            "combined_mass_g": total,
            "combined_cog_x_mm": u.div_he(em * ec[0] + pm * pc[0], total),
            "combined_cog_y_mm": u.div_he(em * ec[1] + pm * pc[1], total),
            "combined_cog_z_mm": u.div_he(em * ec[2] + pm * pc[2], total),
            "jx_g_mm2": jx, "jy_g_mm2": jy, "jz_g_mm2": jz,
            "mass_ok": mok, "inertia_ok": iok,
            "payload_ok": mok and iok,
        }

    CHECK_FNS = {
        "mfg-pump-affinity-npsh-margin": fn_check_pump,
        "mfg-rbd-series-parallel-avail": fn_check_rbd,
        "mfg-rcra-hazwaste-90day-clock": fn_check_rcra,
        "mfg-reflow-jstd020-profile-qa": fn_check_reflow,
        "mfg-robot-cell-payload-inertia": fn_check_robot,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_sls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("bx", "by", "bz", "clr", "layer_um", "refresh_pct", "parts")
        miss = [f for f in fields if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        bx = u.int_in(d["bx"], 1, 2000)
        by = u.int_in(d["by"], 1, 2000)
        bz = u.int_in(d["bz"], 1, 2000)
        clr = u.int_in(d["clr"], 0, 100)
        layer_um = u.int_in(d["layer_um"], 10, 500)
        ref_pct = u.int_in(d["refresh_pct"], 0, 100)
        if None in (bx, by, bz, clr, layer_um, ref_pct):
            return u.inv(tid, "bad_number")
        raw_parts = d["parts"]
        if type(raw_parts) is not list or not (1 <= len(raw_parts) <= 50):
            return u.inv(tid, "bad_parts")
        parsed = []
        for rec in raw_parts:
            if type(rec) is not dict:
                return u.inv(tid, "bad_part")
            dims = (
                u.int_in(rec.get("dx"), 1, 2000),
                u.int_in(rec.get("dy"), 1, 2000),
                u.int_in(rec.get("dz"), 1, 2000),
                u.int_in(rec.get("qty"), 1, 1000),
            )
            if any(v is None for v in dims):
                return u.inv(tid, "bad_part")
            if dims[0] + clr > bx or dims[1] + clr > by:
                return u.inv(tid, "exceeds_xy")
            parsed.append(dims)
        total_qty = sum(q for _, _, _, q in parsed)
        stack_z = sum(dz * q for _, _, dz, q in parsed) + clr * (total_qty - 1)
        if stack_z + clr > bz:
            return u.inv(tid, "exceeds_z")
        layer_ct = -(-(stack_z * 1000) // layer_um)
        powder_g = u.div_he(bx * by * stack_z * ref_pct, 100000)
        return {
            "task_id": tid,
            "status": "valid",
            "layers": layer_ct,
            "used_z_mm": stack_z,
            "refresh_g": powder_g,
            "parts_total": total_qty,
        }

    def fn_check_smed(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = []
        if d.get("shift_min") is None:
            miss.append("shift_min")
        if d.get("tasks_csv") is None and d.get("tasks") is None:
            miss.append("tasks")
        if miss:
            return u.need(tid, miss)
        shift_m = u.int_in(d["shift_min"], 1, 1440)
        if shift_m is None:
            return u.inv(tid, "bad_number")
        csv_text = d.get("tasks_csv")
        if csv_text is not None:
            if type(csv_text) is not str:
                return u.inv(tid, "bad_csv")
            raw_rows = u.parse_csv(csv_text, ("task", "cls", "after", "min", "pred"), max_rows=50)
            if type(raw_rows) is not list or not (1 <= len(raw_rows) <= 50):
                return u.inv(tid, "bad_tasks")
            mode_csv = True
        else:
            raw_rows = d["tasks"]
            if type(raw_rows) is not list or not (1 <= len(raw_rows) <= 50):
                return u.inv(tid, "bad_tasks")
            mode_csv = False
        steps = []
        for idx, rec in enumerate(raw_rows):
            if mode_csv:
                if not isinstance(rec, (list, tuple)) or len(rec) != 5:
                    return u.inv(tid, "bad_tasks")
                nm = u.str_id(rec[0], 80)
                c0 = rec[1] if type(rec[1]) is str else None
                c1 = rec[2] if type(rec[2]) is str else None
                mins = u.csv_int(rec[3], 0, 10000)
                pred = u.csv_int(rec[4], -1, 49)
            else:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_tasks")
                nm = u.str_id(rec.get("task"), 80)
                c0 = rec.get("cls") if type(rec.get("cls")) is str else None
                c1 = rec.get("after") if type(rec.get("after")) is str else None
                mins = u.int_in(rec.get("min"), 0, 10000)
                pred = u.int_in(rec.get("pred"), -1, 49)
            if nm is None or c0 not in ("in", "ext") or c1 not in ("in", "ext") or mins is None or pred is None:
                return u.inv(tid, "bad_task")
            if pred != -1 and not (0 <= pred < idx):
                return u.inv(tid, "bad_precedence")
            if c0 == "ext" and c1 == "in":
                return u.inv(tid, "bad_transition")
            steps.append((c0, c1, mins))
        dt_before = sum(m for c0, _, m in steps if c0 == "in")
        dt_after = sum(m for _, c1, m in steps if c1 == "in")
        delta = dt_before - dt_after
        if delta < 0:
            return u.inv(tid, "negative_saving")
        return {
            "task_id": tid,
            "status": "valid",
            "downtime_before": dt_before,
            "downtime_after": dt_after,
            "saved_min": delta,
            "oee_lift_bp": u.div_he(delta * 10000, shift_m),
            "count": len(steps),
        }

    def fn_check_cpl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("board_w", "board_h", "min_sep") if d.get(f) is None]
        if d.get("parts_csv") is None and d.get("parts") is None:
            miss.append("parts")
        if miss:
            return u.need(tid, miss)
        bw = u.int_in(d["board_w"], 1, 5000)
        bh = u.int_in(d["board_h"], 1, 5000)
        sep = u.int_in(d["min_sep"], 1, 500)
        if None in (bw, bh, sep):
            return u.inv(tid, "bad_number")
        csv_text = d.get("parts_csv")
        if csv_text is not None:
            if type(csv_text) is not str:
                return u.inv(tid, "bad_csv")
            raw_rows = u.parse_csv(csv_text, ("ref", "x", "y", "side", "rot"), max_rows=50)
            if type(raw_rows) is not list or not (1 <= len(raw_rows) <= 50):
                return u.inv(tid, "bad_parts")
            mode_csv = True
        else:
            raw_rows = d["parts"]
            if type(raw_rows) is not list or not (1 <= len(raw_rows) <= 50):
                return u.inv(tid, "bad_parts")
            mode_csv = False
        coords = []
        seen = set()
        for rec in raw_rows:
            if mode_csv:
                if not isinstance(rec, (list, tuple)) or len(rec) != 5:
                    return u.inv(tid, "bad_parts")
                ref = u.str_id(rec[0], 80)
                px = u.csv_int(rec[1], 0, 4999)
                py = u.csv_int(rec[2], 0, 4999)
                sd = rec[3] if type(rec[3]) is str else None
                rot = u.csv_int(rec[4], 0, 359)
            else:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_parts")
                ref = u.str_id(rec.get("ref"), 80)
                px = u.int_in(rec.get("x"), 0, 4999)
                py = u.int_in(rec.get("y"), 0, 4999)
                sd = rec.get("side") if type(rec.get("side")) is str else None
                rot = u.int_in(rec.get("rot"), 0, 359)
            if ref is None or px is None or py is None or sd not in ("top", "bottom") or rot is None:
                return u.inv(tid, "bad_part")
            if ref in seen:
                return u.inv(tid, "dup_ref")
            seen.add(ref)
            if px >= bw or py >= bh:
                return u.inv(tid, "out_of_board")
            coords.append((px, py))
        sep2 = sep * sep
        pair_d2 = [
            (coords[i][0] - coords[j][0]) ** 2 + (coords[i][1] - coords[j][1]) ** 2
            for i in range(len(coords))
            for j in range(i + 1, len(coords))
        ]
        if any(d2 < sep2 for d2 in pair_d2):
            return u.inv(tid, "xy_collision")
        return {"task_id": tid, "status": "valid", "count": len(coords), "min_dist2": min(pair_d2) if pair_d2 else -1}

    def fn_check_ewma(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("target", "sigma", "k_milli", "h_milli", "lam_milli", "l_milli") if d.get(f) is None]
        if d.get("readings_csv") is None and d.get("readings") is None:
            miss.append("readings")
        if miss:
            return u.need(tid, miss)
        tgt = u.int_in(d["target"], -100000, 100000)
        sig = u.int_in(d["sigma"], 10, 100000)
        km = u.int_in(d["k_milli"], 100, 1000)
        hm = u.int_in(d["h_milli"], 100, 10000)
        lam = u.int_in(d["lam_milli"], 10, 990)
        l_mul = u.int_in(d["l_milli"], 100, 10000)
        if None in (tgt, sig, km, hm, lam, l_mul):
            return u.inv(tid, "bad_number")
        csv_text = d.get("readings_csv")
        series = []
        if csv_text is not None:
            if type(csv_text) is not str:
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(csv_text, ("v",), max_rows=50)
            if type(tbl) is not list or not (1 <= len(tbl) <= 50):
                return u.inv(tid, "bad_readings")
            for rec in tbl:
                if not isinstance(rec, (list, tuple)) or len(rec) != 1:
                    return u.inv(tid, "bad_readings")
                val = u.csv_int(rec[0], -100000, 100000)
                if val is None:
                    return u.inv(tid, "bad_readings")
                series.append(val)
        else:
            raw = d["readings"]
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_readings")
            for item in raw:
                val = u.int_in(item, -100000, 100000)
                if val is None:
                    return u.inv(tid, "bad_readings")
                series.append(val)
        k_val = u.div_he(sig * km, 1000)
        h_val = u.div_he(sig * hm, 1000)
        rhs_ewma = sig * sig * l_mul * l_mul * lam
        lhs_coeff = (2000 - lam) * 1000000
        s_pos = 0
        s_neg = 0
        z_cur = tgt
        first_c = -1
        first_e = -1
        for idx, obs in enumerate(series):
            s_pos = max(0, s_pos + (obs - tgt) - k_val)
            s_neg = max(0, s_neg + (tgt - obs) - k_val)
            if first_c < 0 and (s_pos >= h_val or s_neg >= h_val):
                first_c = idx
            z_cur = u.div_he(lam * obs + (1000 - lam) * z_cur, 1000)
            err = z_cur - tgt
            if first_e < 0 and err * err * lhs_coeff >= rhs_ewma:
                first_e = idx
        return {
            "task_id": tid,
            "status": "valid",
            "cusum_idx": first_c,
            "ewma_idx": first_e,
            "final_s_hi": s_pos,
            "final_s_lo": s_neg,
            "final_ewma": z_cur,
        }

    def fn_check_imr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if d.get("readings_csv") is None and d.get("readings") is None:
            return u.need(tid, ["readings"])
        csv_text = d.get("readings_csv")
        obs = []
        if csv_text is not None:
            if type(csv_text) is not str:
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(csv_text, ("v",), max_rows=50)
            if type(tbl) is not list or not (2 <= len(tbl) <= 50):
                return u.inv(tid, "bad_readings")
            for rec in tbl:
                if not isinstance(rec, (list, tuple)) or len(rec) != 1:
                    return u.inv(tid, "bad_readings")
                val = u.csv_int(rec[0], -100000, 100000)
                if val is None:
                    return u.inv(tid, "bad_readings")
                obs.append(val)
        else:
            raw = d["readings"]
            if type(raw) is not list or not (2 <= len(raw) <= 50):
                return u.inv(tid, "bad_readings")
            for item in raw:
                val = u.int_in(item, -100000, 100000)
                if val is None:
                    return u.inv(tid, "bad_readings")
                obs.append(val)
        n = len(obs)
        step_d = [obs[i] - obs[i - 1] for i in range(1, n)]
        mr_sum = sum(abs(dd) for dd in step_d)
        xbar = u.div_he(sum(obs) * 1000, n)
        mr_bar = u.div_he(mr_sum * 1000, n - 1)
        sigma = u.div_he(mr_sum * 1000000, (n - 1) * 1128)
        ucl = xbar + 3 * sigma
        lcl = xbar - 3 * sigma
        mr_ucl = u.div_he(mr_bar * 3267, 1000)
        devs = [v * 1000 - xbar for v in obs]
        rules = []
        # Nelson Rules 1..8 evaluated independently per rule.
        for i, v in enumerate(obs):
            if v * 1000 > ucl or v * 1000 < lcl:
                rules.append([1, i])
        streak = 0
        last_sign = 0
        for i, dv in enumerate(devs):
            sgn = 1 if dv > 0 else (-1 if dv < 0 else 0)
            streak = (streak + 1) if (sgn != 0 and sgn == last_sign) else (1 if sgn != 0 else 0)
            last_sign = sgn
            if streak >= 9:
                rules.append([2, i])
        for i in range(5, n):
            win = step_d[i - 5:i]
            if all(v > 0 for v in win) or all(v < 0 for v in win):
                rules.append([3, i])
        for i in range(13, n):
            win = step_d[i - 13:i]
            if all(v != 0 for v in win) and all(a * b < 0 for a, b in zip(win, win[1:])):
                rules.append([4, i])
        for i in range(2, n):
            win = devs[i - 2:i + 1]
            if sum(1 for dv in win if dv > 2 * sigma) >= 2 or sum(1 for dv in win if dv < -2 * sigma) >= 2:
                rules.append([5, i])
        for i in range(4, n):
            win = devs[i - 4:i + 1]
            if sum(1 for dv in win if dv > sigma) >= 4 or sum(1 for dv in win if dv < -sigma) >= 4:
                rules.append([6, i])
        for i in range(14, n):
            if all(-sigma < dv < sigma for dv in devs[i - 14:i + 1]):
                rules.append([7, i])
        for i in range(7, n):
            win = devs[i - 7:i + 1]
            if all(abs(dv) > sigma for dv in win) and any(dv > sigma for dv in win) and any(dv < -sigma for dv in win):
                rules.append([8, i])
        return {
            "task_id": tid,
            "status": "valid",
            "mean_milli": xbar,
            "mr_bar_milli": mr_bar,
            "sigma_milli": sigma,
            "i_ucl_milli": ucl,
            "i_lcl_milli": lcl,
            "mr_ucl_milli": mr_ucl,
            "mr_lcl_milli": 0,
            "violations": rules,
        }

    CHECK_FNS = {
        "mfg-sls-dmls-build-tray-pack": fn_check_sls,
        "mfg-smed-changeover-split-calc": fn_check_smed,
        "mfg-smt-cpl-centroid-alignment": fn_check_cpl,
        "mfg-spc-ewma-cusum-drift-qa": fn_check_ewma,
        "mfg-spc-imr-individual-chart": fn_check_imr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Shop-floor manual task geometry & weights to NIOSH RWL & Lifting Index JSON": "mfg-niosh-lifting-rwl-li-calc",
  "Skewed/unilateral measurement CSV to percentile ISO 22514 non-normal Ppk": "mfg-nonnormal-weibull-ppk-calc",
  "Gearbox/hydraulic oil-lab CSV (Fe/Cu/Cr ppm, cSt, Karl-Fischer) to alert log": "mfg-oil-analysis-wear-alarm",
  "Monochromatic optical-flat fringe-band CSV to flatness error (um/in)": "mfg-optical-flatness-fringe-qa",
  "OSHA 300 injury log + payroll hours CSV to TRIR, DART & LTIR incidence rates": "mfg-osha-300a-trir-dart-calc",
  "CMMS monthly PM vs reactive work-orders CSV to 10%-rule compliance & wrench %": "mfg-pm-compliance-wrench-kpi",
  "Automation bore/rod dia, stroke, PSI & cycles/min to force, buckling & SCFM": "mfg-pneumatic-cylinder-scfm-calc",
  "CAD surface area ft2, mil thickness & SG to powder-coat / paint lbs & cost": "mfg-powdercoat-surface-film-calc",
  "Supplier PPAP submission index + Level 1-5 rule to 18-element completeness QA": "mfg-ppap-18element-level-audit",
  "Hub/shaft diameters, E/nu & interference to Lamé contact pressure & temp": "mfg-press-shrink-fit-stress",
  "Centrifugal pump curve + RPM/impeller trim + sump suction to affinity & NPSH": "mfg-pump-affinity-npsh-margin",
  "System Reliability Block Diagram JSON + block availabilities to system A_sys": "mfg-rbd-series-parallel-avail",
  "Plant RCRA hazwaste drum log & manifests to 90/180-day storage & code audit": "mfg-rcra-hazwaste-90day-clock",
  "Reflow oven thermocouple CSV to ramp, soak, TAL & peak-temp J-STD-020 QA": "mfg-reflow-jstd020-profile-qa",
  "End-of-arm tooling + part mass/CoG offset to robot wrist torque & cycle QA": "mfg-robot-cell-payload-inertia",
  "3D print STL bounding boxes + Z-stack rules to SLS/DMLS build-volume pack": "mfg-sls-dmls-build-tray-pack",
  "Press/mold changeover video-study CSV to SMED internal/external savings plan": "mfg-smed-changeover-split-calc",
  "SMT Pick-and-Place centroid CSV to board-bound, grid & rotation sanity lint": "mfg-smt-cpl-centroid-alignment",
  "Time-series measurement CSV to tabular CUSUM & EWMA small-shift detector": "mfg-spc-ewma-cusum-drift-qa",
  "Batch process single-reading CSV to Individual & Moving-Range (I-MR) chart": "mfg-spc-imr-individual-chart"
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
