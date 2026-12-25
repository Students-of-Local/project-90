#!/usr/bin/env python3
"""Deterministic renderer for mfg-niosh-lifting-rwl-li-calc."""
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
    def fn_render_niosh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        req = ("load_lb", "hm_micro", "vm_micro", "dm_micro", "am_micro", "fm_micro", "cm_micro")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        rng = {"load_lb": (1, 1000), "hm_micro": (0, 1000000), "vm_micro": (0, 1000000), "dm_micro": (0, 1000000), "am_micro": (0, 1000000), "fm_micro": (0, 1000000), "cm_micro": (0, 1000000)}
        vals = []
        for k in req:
            x = u.int_in(d.get(k), rng[k][0], rng[k][1])
            if x is None:
                return u.inv(tid, "bad")
            vals.append(x)
        load, hm, vm, dm, am, fm, cm = vals
        prod = hm * vm * dm * am * fm * cm
        rwl = u.div_he(51 * prod, 10 ** 30)
        ex = 1 if load * (10 ** 36) > 51 * prod else 0
        return {"task_id": tid, "status": "valid", "rwl_micro_lb": rwl, "li_exceeds_one": ex}

    def fn_render_weibull(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        need = [k for k in ("lower_limit", "upper_limit") if k not in d]
        if need:
            return u.need(tid, sorted(need))
        lo = u.int_in(d.get("lower_limit"), -10 ** 9, 10 ** 9)
        hi = u.int_in(d.get("upper_limit"), -10 ** 9, 10 ** 9)
        if lo is None or hi is None or lo >= hi:
            return u.inv(tid, "bad")
        xs = []
        if "measurements_csv" in d:
            raw = d.get("measurements_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad")
            rows = u.parse_csv(raw, ("value",), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad")
            for row in rows:
                if not isinstance(row, list) or len(row) != 1:
                    return u.inv(tid, "bad")
                x = u.csv_int(row[0], -10 ** 9, 10 ** 9)
                if x is None:
                    return u.inv(tid, "bad")
                xs.append(x)
        else:
            if "values" not in d:
                return u.need(tid, ["values"])
            vv = d.get("values")
            if not isinstance(vv, list):
                return u.inv(tid, "bad")
            for item in vv:
                x = u.int_in(item, -10 ** 9, 10 ** 9)
                if x is None:
                    return u.inv(tid, "bad")
                xs.append(x)
        if len(xs) < 2 or len(xs) > 50:
            return u.inv(tid, "bad")
        xs.sort()
        n = len(xs)
        qs = []
        for num, den in ((135, 100000), (1, 2), (99865, 100000)):
            p = num * (n - 1)
            idx = p // den
            rem = p % den
            if idx >= n - 1:
                q = xs[n - 1]
            else:
                q = xs[idx] + u.div_he((xs[idx + 1] - xs[idx]) * rem, den)
            qs.append(q)
        qlo, qmid, qhi = qs
        spread = qhi - qlo
        if spread <= 0:
            return u.inv(tid, "bad")
        pp = u.div_he((hi - lo) * 1000000, spread)
        side = hi - qmid
        if qmid - lo < side:
            side = qmid - lo
        ppk = u.div_he(2 * side * 1000000, spread)
        bad = 0
        for x in xs:
            if x < lo or x > hi:
                bad += 1
        ppm = u.div_he(bad * 1000000, n)
        return {"task_id": tid, "status": "valid", "pp_micro": pp, "ppk_micro": ppk, "ppm_defect": ppm, "capable": 1 if 3 * side >= 2 * spread else 0}

    def fn_render_oil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        need = [k for k in ("baseline_visc_cst", "baseline_tan_centi") if k not in d]
        if need:
            return u.need(tid, sorted(need))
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
                vals = [u.csv_int(row[0], 0, 100000), u.csv_int(row[1], 0, 100000), u.csv_int(row[2], 0, 100000), u.csv_int(row[3], 1, 100000), u.csv_int(row[4], 0, 100000), u.csv_int(row[5], 0, 100000)]
                for x in vals:
                    if x is None:
                        return u.inv(tid, "bad")
                rows.append(vals)
        else:
            if "readings" not in d:
                return u.need(tid, ["readings"])
            rv = d.get("readings")
            if not isinstance(rv, list):
                return u.inv(tid, "bad")
            lims = ((0, 100000), (0, 100000), (0, 100000), (1, 100000), (0, 100000), (0, 100000))
            for row in rv:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad")
                vals = []
                for i in range(6):
                    x = u.int_in(row[i], lims[i][0], lims[i][1])
                    if x is None:
                        return u.inv(tid, "bad")
                    vals.append(x)
                rows.append(vals)
        if len(rows) > 50:
            return u.inv(tid, "bad")
        mask = 0
        for fe, cu, cr, visc, water, tan in rows:
            if abs(visc - bv) * 100 >= 15 * bv:
                mask |= 1
            if water > 500:
                mask |= 2
            if tan > 2 * bt:
                mask |= 4
            if fe > 150:
                mask |= 8
            if cu > 25:
                mask |= 16
            if cr > 15:
                mask |= 32
        return {"task_id": tid, "status": "valid", "sample_count": len(rows), "alert_mask": mask}

    def fn_render_fringe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad")
        need = [k for k in ("wavelength_nm", "tolerance_nm") if k not in d]
        if need:
            return u.need(tid, sorted(need))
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

    def fn_render_osha(tid, d, u):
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
        for a, b, c, s in rows:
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

    RENDER_FNS = {
        "mfg-niosh-lifting-rwl-li-calc": fn_render_niosh,
        "mfg-nonnormal-weibull-ppk-calc": fn_render_weibull,
        "mfg-oil-analysis-wear-alarm": fn_render_oil,
        "mfg-optical-flatness-fringe-qa": fn_render_fringe,
        "mfg-osha-300a-trir-dart-calc": fn_render_osha,
    }
    return RENDER_FNS


def _init_b1():
    def render_pm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "work_orders" in d and "work_orders_csv" in d:
            return u.inv(tid, "bad_shape")
        recs = []
        if "work_orders_csv" in d:
            rows = u.parse_csv(d.get("work_orders_csv"), ("id", "t", "due", "done", "f", "h", "v"))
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
                recs.append((typ, due, done, f, h))
        elif "work_orders" in d:
            lst = d.get("work_orders")
            if type(lst) is not list or not lst or len(lst) > 50:
                return u.inv(tid, "bad_row")
            for row in lst:
                if type(row) is not dict:
                    return u.inv(tid, "bad_row")
                ks = row.keys()
                for k in ks:
                    if type(k) is not str:
                        return u.inv(tid, "bad_row")
                if set(ks) != {"id", "t", "due", "done", "f", "h", "v"}:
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
                recs.append((typ, due, done, f, h))
        else:
            return u.inv(tid, "bad_shape")
        if not recs:
            return u.inv(tid, "bad_row")
        pm_total = pm_ok = planned_h = emerg_h = 0
        for typ, due, done, f, h in recs:
            if typ == "pm":
                pm_total += 1
                planned_h += h
                diff = (done - due).days
                if diff < 0:
                    diff = -diff
                if diff * 10 <= f:
                    pm_ok += 1
            else:
                emerg_h += h
        total_h = planned_h + emerg_h
        pm_pct = u.div_he(pm_ok * 100, pm_total) if pm_total else 0
        wrench_pct = u.div_he(planned_h * 100, total_h) if total_h else 0
        return {
            "task_id": tid, "status": "valid", "pm_total": pm_total, "pm_ok": pm_ok,
            "pm_pct": pm_pct, "planned_h": planned_h, "emerg_h": emerg_h,
            "total_h": total_h, "wrench_pct": wrench_pct,
        }

    def render_cyl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        bore = u.int_in(d.get("bore"), 1, 12)
        rod = u.int_in(d.get("rod"), 1, 11)
        stroke = u.int_in(d.get("stroke"), 1, 120)
        psi = u.int_in(d.get("psi"), 10, 300)
        cpm = u.int_in(d.get("cpm"), 1, 600)
        if bore is None or rod is None or stroke is None or psi is None or cpm is None or rod >= bore:
            return u.inv(tid, "bad_val")
        ext = u.div_he(psi * bore * bore * 355, 4 * 113)
        ret = u.div_he(psi * (bore * bore - rod * rod) * 355, 4 * 113)
        pcr = u.div_he(355 * 355 * 355 * 30000000 * rod * rod * rod * rod, 113 * 113 * 113 * 64 * stroke * stroke)
        sf_x100 = u.div_he(pcr * 100, ext)
        scfm_x100 = u.div_he(stroke * (2 * bore * bore - rod * rod) * 355 * cpm * (10 * psi + 147) * 100, 4 * 113 * 1728 * 147)
        return {
            "task_id": tid, "status": "valid", "extend_lbf": ext, "retract_lbf": ret,
            "buckling_sf_x100": sf_x100, "buckling_ok": bool(pcr >= 3 * ext), "scfm_x100": scfm_x100,
        }

    def render_coat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        area = u.int_in(d.get("area"), 1, 1000000)
        mils = u.int_in(d.get("mils"), 1, 100)
        sg100 = u.int_in(d.get("sg100"), 50, 300)
        eff = u.int_in(d.get("eff"), 1, 100)
        rack = u.int_in(d.get("rack_density"), 1, 200)
        cost = u.int_in(d.get("cost_cents"), 1, 100000)
        if area is None or mils is None or sg100 is None or eff is None or rack is None or cost is None:
            return u.inv(tid, "bad_val")
        total_area = area * rack
        cov_x100 = u.div_he(1604 * 100 * eff, sg100 * mils)
        lbs_x100 = u.div_he(total_area * sg100 * mils * 100, 1604 * eff)
        total_cost = u.div_he(total_area * sg100 * mils * cost, 1604 * eff)
        return {
            "task_id": tid, "status": "valid", "total_area_ft2": total_area,
            "coverage_x100": cov_x100, "lbs_x100": lbs_x100, "total_cost_cents": total_cost,
        }

    def render_ppap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        level = u.int_in(d.get("level"), 1, 5)
        flags = d.get("flags")
        if level is None:
            return u.inv(tid, "bad_val")
        if type(flags) is not list or len(flags) != 18:
            return u.inv(tid, "bad_flag")
        for x in flags:
            if type(x) is not str:
                return u.inv(tid, "bad_flag")
        if not set(flags).issubset({"S", "R", "W", "N"}):
            return u.inv(tid, "bad_flag")
        req = {17} if level in (1, 4) else ({8, 9, 12, 13, 17} if level == 2 else set(range(18)))
        s = r = w = n = bad = 0
        for i, f in enumerate(flags):
            if f == "S":
                s += 1
            elif f == "R":
                r += 1
            elif f == "W":
                w += 1
            else:
                n += 1
            if i in req:
                if f != "S":
                    bad += 1
            elif f == "N":
                bad += 1
        return {
            "task_id": tid, "status": "valid", "level": level, "complete": bad == 0,
            "submitted": s, "retained": r, "waived": w, "missing": n, "noncompliant": bad,
        }

    def render_press(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        ds = u.int_in(d.get("ds"), 100, 20000)
        dh = u.int_in(d.get("dh"), 101, 50000)
        interf = u.int_in(d.get("interf"), 1, 500)
        e = u.int_in(d.get("e_mpsi"), 1, 100)
        nu = u.int_in(d.get("nu100"), 10, 49)
        sy = u.int_in(d.get("sy_ksi"), 10, 300)
        sf = u.int_in(d.get("sf"), 1, 10)
        mu = u.int_in(d.get("mu100"), 5, 80)
        ln = u.int_in(d.get("len_in"), 1, 100)
        if ds is None or dh is None or interf is None or e is None or nu is None or sy is None or sf is None or mu is None or ln is None:
            return u.inv(tid, "bad_val")
        if dh <= ds:
            return u.inv(tid, "bad_val")
        p_psi = u.div_he(interf * (e * 1000000) * (dh * dh - ds * ds), 2 * ds * dh * dh)
        hoop_psi = u.div_he(p_psi * (dh * dh + ds * ds), dh * dh - ds * ds)
        slip_lbf = u.div_he(p_psi * 355 * ds * ln * mu, 113 * 1000 * 100)
        delta_t = u.div_he(interf * 10000000, 65 * ds)
        return {
            "task_id": tid, "status": "valid", "pressure_psi": p_psi, "hoop_psi": hoop_psi,
            "hoop_ok": bool(hoop_psi * sf <= sy * 1000), "slip_force_lbf": slip_lbf,
            "delta_t_f": delta_t,
        }

    RENDER_FNS = {
        "mfg-pm-compliance-wrench-kpi": render_pm,
        "mfg-pneumatic-cylinder-scfm-calc": render_cyl,
        "mfg-powdercoat-surface-film-calc": render_coat,
        "mfg-ppap-18element-level-audit": render_ppap,
        "mfg-press-shrink-fit-stress": render_press,
    }

    _DEV_FLAGS = ["R", "R", "R", "R", "R", "R", "R", "R", "S", "S", "R", "R", "S", "S", "R", "R", "W", "R"]

    _HELD_FLAGS = ["S"] * 18
    return RENDER_FNS


def _init_b2():
    def fn_render_pump(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("q_rated_gpm", "h_rated_ft", "bhp_rated", "rpm_rated", "rpm_new", "npsha_ft", "npshr_ft")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        q = u.int_in(d["q_rated_gpm"], 1, 1000000)
        h = u.int_in(d["h_rated_ft"], 1, 1000000)
        b = u.int_in(d["bhp_rated"], 1, 1000000)
        r0 = u.int_in(d["rpm_rated"], 1, 60000)
        r1 = u.int_in(d["rpm_new"], 1, 60000)
        na = u.int_in(d["npsha_ft"], 0, 100000)
        nr = u.int_in(d["npshr_ft"], 0, 100000)
        if q is None or h is None or b is None or r0 is None or r1 is None or na is None or nr is None:
            return u.inv(tid, "bad_input")
        margin10 = 10 * na - 11 * nr
        return {
            "task_id": tid, "status": "valid",
            "q_new_gpm": u.div_he(q * r1, r0),
            "h_new_ft": u.div_he(h * r1 * r1, r0 * r0),
            "bhp_new": u.div_he(b * r1 * r1 * r1, r0 * r0 * r0),
            "npsh_ok": margin10 >= 0,
            "margin_tenths_ft": margin10,
        }

    def fn_render_rbd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("rbd", "blocks", "target_ppm")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        target = u.int_in(d["target_ppm"], 0, 1000000)
        if target is None:
            return u.inv(tid, "bad_input")
        br = d["blocks"]
        if not isinstance(br, dict) or len(br) == 0 or len(br) > 40:
            return u.inv(tid, "bad_input")
        blocks = {}
        for key, val in br.items():
            if not isinstance(key, str) or len(key) == 0 or len(key) > 40:
                return u.inv(tid, "bad_input")
            iv = u.int_in(val, 0, 1000000)
            if iv is None:
                return u.inv(tid, "bad_input")
            blocks[key] = iv
        from fractions import Fraction
        def ev(node, depth):
            if depth > 8:
                return None
            if isinstance(node, str):
                if len(node) == 0 or len(node) > 40 or node not in blocks:
                    return None
                return Fraction(blocks[node], 1000000)
            if not isinstance(node, dict):
                return None
            t = node.get("type")
            if t == "block" or t == "leaf":
                bid = node.get("id")
                if not isinstance(bid, str) or len(bid) == 0 or len(bid) > 40 or bid not in blocks:
                    return None
                return Fraction(blocks[bid], 1000000)
            if t == "series" or t == "parallel":
                ch = node.get("children")
                if not isinstance(ch, list) or len(ch) == 0 or len(ch) > 16:
                    return None
                vals = []
                for c in ch:
                    v = ev(c, depth + 1)
                    if v is None:
                        return None
                    vals.append(v)
                if t == "series":
                    res = Fraction(1, 1)
                    for v in vals:
                        res *= v
                    return res
                prod = Fraction(1, 1)
                for v in vals:
                    prod *= (Fraction(1, 1) - v)
                return Fraction(1, 1) - prod
            if t == "koon":
                ch = node.get("children")
                if not isinstance(ch, list) or len(ch) == 0 or len(ch) > 10:
                    return None
                kk = u.int_in(node.get("k"), 1, len(ch))
                if kk is None:
                    return None
                if "n" in node:
                    nn = u.int_in(node.get("n"), 1, 10)
                    if nn is None or nn != len(ch):
                        return None
                vals = []
                for c in ch:
                    v = ev(c, depth + 1)
                    if v is None:
                        return None
                    vals.append(v)
                dp = [Fraction(0, 1)] * (len(vals) + 1)
                dp[0] = Fraction(1, 1)
                for v in vals:
                    ndp = [Fraction(0, 1)] * (len(vals) + 1)
                    for j in range(len(vals) + 1):
                        if dp[j]:
                            ndp[j] += dp[j] * (Fraction(1, 1) - v)
                            if j + 1 <= len(vals):
                                ndp[j + 1] += dp[j] * v
                    dp = ndp
                res = Fraction(0, 1)
                for j in range(kk, len(vals) + 1):
                    res += dp[j]
                return res
            return None
        av = ev(d["rbd"], 0)
        if av is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid",
            "availability_ppm": u.div_he(av.numerator * 1000000, av.denominator),
            "availability_num": av.numerator,
            "availability_den": av.denominator,
            "meets_target": av.numerator * 1000000 >= target * av.denominator,
        }

    def fn_render_rcra(tid, d, u):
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
        if len(code) != 4 or code[0] not in "DFKU" or not (code[1:].isascii() and code[1:].isdigit()):
            return u.inv(tid, "bad_input")
        days = (a - g).days
        if days < 0:
            return u.inv(tid, "bad_input")
        tier = "VSQG" if kg <= 100 else ("SQG" if kg <= 1000 else "LQG")
        limit = 90 if tier == "LQG" else 180
        rem = limit - days
        return {
            "task_id": tid, "status": "valid", "generator_tier": tier,
            "storage_limit_days": limit, "days_in_storage": days,
            "days_remaining": rem, "within_limit": rem >= 0,
            "nearing_limit": 0 <= rem <= 14,
        }

    def fn_render_reflow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_csv = "samples_csv" in d and d["samples_csv"] is not None
        has_json = "samples" in d and d["samples"] is not None
        if not has_csv and not has_json:
            return u.need(tid, ["samples"])
        pairs = []
        if has_csv:
            raw = d["samples_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("t_ms", "temp_c"), max_rows=200)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                t = u.csv_int(row[0], 0, 10000000)
                c = u.csv_int(row[1], 0, 400)
                if t is None or c is None:
                    return u.inv(tid, "bad_input")
                pairs.append((t, c))
        else:
            arr = d["samples"]
            if not isinstance(arr, list) or len(arr) > 200:
                return u.inv(tid, "bad_input")
            for it in arr:
                if not isinstance(it, (list, tuple)) or len(it) != 2:
                    return u.inv(tid, "bad_input")
                t = u.int_in(it[0], 0, 10000000)
                c = u.int_in(it[1], 0, 400)
                if t is None or c is None:
                    return u.inv(tid, "bad_input")
                pairs.append((t, c))
        if len(pairs) < 2:
            return u.inv(tid, "bad_input")
        for i in range(1, len(pairs)):
            if pairs[i][0] <= pairs[i - 1][0]:
                return u.inv(tid, "bad_input")
        max_heat = 0
        max_cool = 0
        for i in range(1, len(pairs)):
            dt = pairs[i][0] - pairs[i - 1][0]
            dc = pairs[i][1] - pairs[i - 1][1]
            s = u.div_he(dc * 1000000, dt)
            if s > max_heat:
                max_heat = s
            if -s > max_cool:
                max_cool = -s
        peak = max(c for _, c in pairs)
        def cross(level):
            if pairs[0][1] >= level:
                return pairs[0][0]
            for i in range(1, len(pairs)):
                c0 = pairs[i - 1][1]
                c1 = pairs[i][1]
                if c0 < level and c1 >= level:
                    t0 = pairs[i - 1][0]
                    t1 = pairs[i][0]
                    return t0 + u.div_he((t1 - t0) * (level - c0), c1 - c0)
            return None
        t150 = cross(150)
        t200 = cross(200)
        soak = (t200 - t150) if (t150 is not None and t200 is not None and t200 >= t150) else 0
        tal = 0
        for i in range(1, len(pairs)):
            t0 = pairs[i - 1][0]
            t1 = pairs[i][0]
            c0 = pairs[i - 1][1]
            c1 = pairs[i][1]
            if c0 >= 217 and c1 >= 217:
                tal += t1 - t0
            elif c0 <= 217 and c1 <= 217:
                pass
            elif c0 < 217 and c1 > 217:
                tal += u.div_he((t1 - t0) * (c1 - 217), c1 - c0)
            elif c0 > 217 and c1 < 217:
                tal += u.div_he((t1 - t0) * (c0 - 217), c0 - c1)
        return {
            "task_id": tid, "status": "valid",
            "max_heat_mc_per_s": max_heat,
            "max_cool_mc_per_s": max_cool,
            "soak_ms": soak,
            "soak_s": u.div_he(soak, 1000),
            "tal_217_ms": tal,
            "tal_217_s": u.div_he(tal, 1000),
            "peak_c": peak,
            "peak_ok": 235 <= peak <= 250,
        }

    def fn_render_robot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("eoat_mass_g", "eoat_c_mm", "part_mass_g", "part_c_mm", "rated_mass_g", "rated_j_g_mm2")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        def pt(v):
            if not isinstance(v, (list, tuple)) or len(v) != 3:
                return None
            a = u.int_in(v[0], -5000, 5000)
            b = u.int_in(v[1], -5000, 5000)
            c = u.int_in(v[2], -5000, 5000)
            if a is None or b is None or c is None:
                return None
            return (a, b, c)
        em = u.int_in(d["eoat_mass_g"], 1, 200000)
        pm = u.int_in(d["part_mass_g"], 1, 200000)
        rm = u.int_in(d["rated_mass_g"], 1, 500000)
        rj = u.int_in(d["rated_j_g_mm2"], 1, 1000000000000000000)
        ec = pt(d["eoat_c_mm"])
        pc = pt(d["part_c_mm"])
        if em is None or pm is None or rm is None or rj is None or ec is None or pc is None:
            return u.inv(tid, "bad_input")
        total = em + pm
        jx = em * (ec[1] * ec[1] + ec[2] * ec[2]) + pm * (pc[1] * pc[1] + pc[2] * pc[2])
        jy = em * (ec[0] * ec[0] + ec[2] * ec[2]) + pm * (pc[0] * pc[0] + pc[2] * pc[2])
        jz = em * (ec[0] * ec[0] + ec[1] * ec[1]) + pm * (pc[0] * pc[0] + pc[1] * pc[1])
        mass_ok = total <= rm
        inertia_ok = jx <= rj and jy <= rj and jz <= rj
        return {
            "task_id": tid, "status": "valid",
            "combined_mass_g": total,
            "combined_cog_x_mm": u.div_he(em * ec[0] + pm * pc[0], total),
            "combined_cog_y_mm": u.div_he(em * ec[1] + pm * pc[1], total),
            "combined_cog_z_mm": u.div_he(em * ec[2] + pm * pc[2], total),
            "jx_g_mm2": jx, "jy_g_mm2": jy, "jz_g_mm2": jz,
            "mass_ok": mass_ok, "inertia_ok": inertia_ok,
            "payload_ok": mass_ok and inertia_ok,
        }

    RENDER_FNS = {
        "mfg-pump-affinity-npsh-margin": fn_render_pump,
        "mfg-rbd-series-parallel-avail": fn_render_rbd,
        "mfg-rcra-hazwaste-90day-clock": fn_render_rcra,
        "mfg-reflow-jstd020-profile-qa": fn_render_reflow,
        "mfg-robot-cell-payload-inertia": fn_render_robot,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_sls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("bx", "by", "bz", "clr", "layer_um", "refresh_pct", "parts")
        miss = [f for f in req if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        bx = u.int_in(d.get("bx"), 1, 2000)
        by = u.int_in(d.get("by"), 1, 2000)
        bz = u.int_in(d.get("bz"), 1, 2000)
        clr = u.int_in(d.get("clr"), 0, 100)
        layer = u.int_in(d.get("layer_um"), 10, 500)
        pct = u.int_in(d.get("refresh_pct"), 0, 100)
        if None in (bx, by, bz, clr, layer, pct):
            return u.inv(tid, "bad_number")
        parts = d.get("parts")
        if not isinstance(parts, list) or len(parts) < 1 or len(parts) > 50:
            return u.inv(tid, "bad_parts")
        tz = 0
        tq = 0
        for p in parts:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_part")
            dx = u.int_in(p.get("dx"), 1, 2000)
            dy = u.int_in(p.get("dy"), 1, 2000)
            dz = u.int_in(p.get("dz"), 1, 2000)
            qty = u.int_in(p.get("qty"), 1, 1000)
            if None in (dx, dy, dz, qty):
                return u.inv(tid, "bad_part")
            if dx + clr > bx or dy + clr > by:
                return u.inv(tid, "exceeds_xy")
            tz += dz * qty
            tq += qty
        tz += clr * (tq - 1)
        if tz + clr > bz:
            return u.inv(tid, "exceeds_z")
        layers = (tz * 1000 + layer - 1) // layer
        refresh_g = u.div_he(bx * by * tz * pct, 100000)
        return {"task_id": tid, "status": "valid", "layers": layers, "used_z_mm": tz, "refresh_g": refresh_g, "parts_total": tq}

    def fn_render_smed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for f in ("shift_min", "tasks"):
            if f == "tasks" and d.get("tasks_csv") is not None:
                continue
            if f not in d or d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        shift = u.int_in(d.get("shift_min"), 1, 1440)
        if shift is None:
            return u.inv(tid, "bad_number")
        src = d.get("tasks_csv")
        is_csv = src is not None
        if is_csv:
            if not isinstance(src, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(src, ("task", "cls", "after", "min", "pred"), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_tasks")
        else:
            rows = d.get("tasks")
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_tasks")
        before = 0
        after = 0
        for i in range(len(rows)):
            r = rows[i]
            if is_csv:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_tasks")
                name = u.str_id(r[0], 80)
                cls = r[1] if isinstance(r[1], str) else None
                af = r[2] if isinstance(r[2], str) else None
                mn = u.csv_int(r[3], 0, 10000)
                pr = u.csv_int(r[4], -1, 49)
            else:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_tasks")
                name = u.str_id(r.get("task"), 80)
                cls = r.get("cls") if isinstance(r.get("cls"), str) else None
                af = r.get("after") if isinstance(r.get("after"), str) else None
                mn = u.int_in(r.get("min"), 0, 10000)
                pr = u.int_in(r.get("pred"), -1, 49)
            if name is None or cls not in ("in", "ext") or af not in ("in", "ext") or mn is None or pr is None:
                return u.inv(tid, "bad_task")
            if pr != -1 and not (0 <= pr < i):
                return u.inv(tid, "bad_precedence")
            if cls == "ext" and af == "in":
                return u.inv(tid, "bad_transition")
            if cls == "in":
                before += mn
            if af == "in":
                after += mn
        saved = before - after
        if saved < 0:
            return u.inv(tid, "negative_saving")
        lift = u.div_he(saved * 10000, shift)
        return {"task_id": tid, "status": "valid", "downtime_before": before, "downtime_after": after, "saved_min": saved, "oee_lift_bp": lift, "count": len(rows)}

    def fn_render_cpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for f in ("board_w", "board_h", "min_sep", "parts"):
            if f == "parts" and d.get("parts_csv") is not None:
                continue
            if f not in d or d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        bw = u.int_in(d.get("board_w"), 1, 5000)
        bh = u.int_in(d.get("board_h"), 1, 5000)
        sep = u.int_in(d.get("min_sep"), 1, 500)
        if None in (bw, bh, sep):
            return u.inv(tid, "bad_number")
        src = d.get("parts_csv")
        is_csv = src is not None
        if is_csv:
            if not isinstance(src, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(src, ("ref", "x", "y", "side", "rot"), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_parts")
        else:
            rows = d.get("parts")
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_parts")
        pts = []
        refs = set()
        for r in rows:
            if is_csv:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_parts")
                ref = u.str_id(r[0], 80)
                x = u.csv_int(r[1], 0, 4999)
                y = u.csv_int(r[2], 0, 4999)
                side = r[3] if isinstance(r[3], str) else None
                rot = u.csv_int(r[4], 0, 359)
            else:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_parts")
                ref = u.str_id(r.get("ref"), 80)
                x = u.int_in(r.get("x"), 0, 4999)
                y = u.int_in(r.get("y"), 0, 4999)
                side = r.get("side") if isinstance(r.get("side"), str) else None
                rot = u.int_in(r.get("rot"), 0, 359)
            if ref is None or x is None or y is None or side not in ("top", "bottom") or rot is None:
                return u.inv(tid, "bad_part")
            if ref in refs:
                return u.inv(tid, "dup_ref")
            refs.add(ref)
            if x >= bw or y >= bh:
                return u.inv(tid, "out_of_board")
            pts.append((x, y))
        mind = -1
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                dx = pts[i][0] - pts[j][0]
                dy = pts[i][1] - pts[j][1]
                d2 = dx * dx + dy * dy
                if d2 < sep * sep:
                    return u.inv(tid, "xy_collision")
                if mind == -1 or d2 < mind:
                    mind = d2
        return {"task_id": tid, "status": "valid", "count": len(pts), "min_dist2": mind}

    def fn_render_ewma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for f in ("target", "sigma", "k_milli", "h_milli", "lam_milli", "l_milli", "readings"):
            if f == "readings" and d.get("readings_csv") is not None:
                continue
            if f not in d or d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        target = u.int_in(d.get("target"), -100000, 100000)
        sigma = u.int_in(d.get("sigma"), 10, 100000)
        km = u.int_in(d.get("k_milli"), 100, 1000)
        hm = u.int_in(d.get("h_milli"), 100, 10000)
        lm = u.int_in(d.get("lam_milli"), 10, 990)
        lmul = u.int_in(d.get("l_milli"), 100, 10000)
        if None in (target, sigma, km, hm, lm, lmul):
            return u.inv(tid, "bad_number")
        src = d.get("readings_csv")
        is_csv = src is not None
        vals = []
        if is_csv:
            if not isinstance(src, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(src, ("v",), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_readings")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 1:
                    return u.inv(tid, "bad_readings")
                x = u.csv_int(r[0], -100000, 100000)
                if x is None:
                    return u.inv(tid, "bad_readings")
                vals.append(x)
        else:
            rows = d.get("readings")
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_readings")
            for r in rows:
                x = u.int_in(r, -100000, 100000)
                if x is None:
                    return u.inv(tid, "bad_readings")
                vals.append(x)
        slack = u.div_he(sigma * km, 1000)
        h = u.div_he(sigma * hm, 1000)
        shi = 0
        slo = 0
        z = target
        ci = -1
        ei = -1
        for i in range(len(vals)):
            x = vals[i]
            shi = shi + (x - target) - slack
            if shi < 0:
                shi = 0
            slo = slo + (target - x) - slack
            if slo < 0:
                slo = 0
            if ci == -1 and (shi >= h or slo >= h):
                ci = i
            z = u.div_he(lm * x + (1000 - lm) * z, 1000)
            dv = z - target
            if ei == -1 and dv * dv * (2000 - lm) * 1000000 >= sigma * sigma * lmul * lmul * lm:
                ei = i
        return {"task_id": tid, "status": "valid", "cusum_idx": ci, "ewma_idx": ei, "final_s_hi": shi, "final_s_lo": slo, "final_ewma": z}

    def fn_render_imr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for f in ("readings",):
            if f == "readings" and d.get("readings_csv") is not None:
                continue
            if f not in d or d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        src = d.get("readings_csv")
        is_csv = src is not None
        vals = []
        if is_csv:
            if not isinstance(src, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(src, ("v",), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 2 or len(rows) > 50:
                return u.inv(tid, "bad_readings")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 1:
                    return u.inv(tid, "bad_readings")
                x = u.csv_int(r[0], -100000, 100000)
                if x is None:
                    return u.inv(tid, "bad_readings")
                vals.append(x)
        else:
            rows = d.get("readings")
            if not isinstance(rows, list) or len(rows) < 2 or len(rows) > 50:
                return u.inv(tid, "bad_readings")
            for r in rows:
                x = u.int_in(r, -100000, 100000)
                if x is None:
                    return u.inv(tid, "bad_readings")
                vals.append(x)
        n = len(vals)
        smr = 0
        diffs = []
        for i in range(1, n):
            dd = vals[i] - vals[i - 1]
            diffs.append(dd)
            smr += dd if dd >= 0 else -dd
        mean = u.div_he(sum(vals) * 1000, n)
        mrbar = u.div_he(smr * 1000, n - 1)
        sig = u.div_he(smr * 1000000, (n - 1) * 1128)
        iucl = mean + 3 * sig
        ilcl = mean - 3 * sig
        mrucl = u.div_he(mrbar * 3267, 1000)
        viol = []
        for i in range(n):
            xm = vals[i] * 1000
            if xm > iucl or xm < ilcl:
                viol.append([1, i])
        run = 0
        prev = 0
        for i in range(n):
            cur = 1 if vals[i] * 1000 > mean else (-1 if vals[i] * 1000 < mean else 0)
            if cur != 0 and cur == prev:
                run += 1
            else:
                run = 1 if cur != 0 else 0
            prev = cur
            if run >= 9:
                viol.append([2, i])
        for i in range(5, n):
            seg = diffs[i - 5:i]
            up = True
            down = True
            for v in seg:
                if v <= 0:
                    up = False
                if v >= 0:
                    down = False
            if up or down:
                viol.append([3, i])
        for i in range(13, n):
            seg = diffs[i - 13:i]
            ok = True
            for j in range(len(seg)):
                if seg[j] == 0:
                    ok = False
                    break
                if j > 0 and seg[j] * seg[j - 1] >= 0:
                    ok = False
                    break
            if ok:
                viol.append([4, i])
        for i in range(2, n):
            ab = 0
            bl = 0
            for j in range(i - 2, i + 1):
                dv = vals[j] * 1000 - mean
                if dv > 2 * sig:
                    ab += 1
                elif dv < -2 * sig:
                    bl += 1
            if ab >= 2 or bl >= 2:
                viol.append([5, i])
        for i in range(4, n):
            ab = 0
            bl = 0
            for j in range(i - 4, i + 1):
                dv = vals[j] * 1000 - mean
                if dv > sig:
                    ab += 1
                elif dv < -sig:
                    bl += 1
            if ab >= 4 or bl >= 4:
                viol.append([6, i])
        for i in range(14, n):
            ok = True
            for j in range(i - 14, i + 1):
                dv = vals[j] * 1000 - mean
                if dv >= sig or dv <= -sig:
                    ok = False
                    break
            if ok:
                viol.append([7, i])
        for i in range(7, n):
            ok = True
            ab = False
            bl = False
            for j in range(i - 7, i + 1):
                dv = vals[j] * 1000 - mean
                if dv > sig:
                    ab = True
                elif dv < -sig:
                    bl = True
                else:
                    ok = False
                    break
            if ok and ab and bl:
                viol.append([8, i])
        return {"task_id": tid, "status": "valid", "mean_milli": mean, "mr_bar_milli": mrbar, "sigma_milli": sig, "i_ucl_milli": iucl, "i_lcl_milli": ilcl, "mr_ucl_milli": mrucl, "mr_lcl_milli": 0, "violations": viol}

    RENDER_FNS = {
        "mfg-sls-dmls-build-tray-pack": fn_render_sls,
        "mfg-smed-changeover-split-calc": fn_render_smed,
        "mfg-smt-cpl-centroid-alignment": fn_render_cpl,
        "mfg-spc-ewma-cusum-drift-qa": fn_render_ewma,
        "mfg-spc-imr-individual-chart": fn_render_imr,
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
