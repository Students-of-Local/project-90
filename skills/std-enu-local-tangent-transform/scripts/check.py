#!/usr/bin/env python3
"""Independent checker for Suite 27 (16 engineering, geodesy, acoustics, optics and biomedical standards)."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

KEY_TO_TASK = {
    "enu_transform": "std-enu-local-tangent-transform",
    "gdt_pos": "std-gdt-true-position-bonus",
    "hwe_test": "std-hardy-weinberg-chi-square",
    "hx_lmtd": "std-heat-exchanger-lmtd-ntu",
    "hvac_duct": "std-hvac-duct-friction-ashrae",
    "manning_flow": "std-hydrology-manning-open-channel",
    "iir_biquad": "std-iir-biquad-bilinear-coeffs",
    "gum_uncert": "std-measurement-uncertainty-gum",
    "spc_xbar_r": "std-spc-xbar-r-cpk-process-cap",
    "opamp_calc": "std-opamp-gain-noise-stability",
    "optics_calc": "std-optics-snell-fresnel-thinlens",
    "pk_auc": "std-pharmacokinetic-auc-half-life",
    "photometry": "std-photometry-lux-lumen-candela",
    "fda_iu": "std-fda-dietary-supplement-iu-mcg",
    "vincenty_geo": "std-geodesic-vincenty-dist-az",
    "geojson_bbox": "std-geojson-spatial-index-bbox",
}

A_W = 6378137.0
F_W = 1.0 / 298.257223563
B_W = A_W * (1.0 - F_W)
G0 = 9.80665
SPC_CONST = {
    2: (1.128, 1.880, 0.0, 3.267),
    3: (1.693, 1.023, 0.0, 2.574),
    4: (2.059, 0.729, 0.0, 2.282),
    5: (2.326, 0.577, 0.0, 2.114),
    6: (2.534, 0.483, 0.0, 2.004),
    7: (2.704, 0.419, 0.076, 1.924),
    8: (2.847, 0.373, 0.136, 1.864),
    9: (2.970, 0.337, 0.184, 1.816),
    10: (3.078, 0.308, 0.223, 1.777),
}
FDA_FAC = {
    "vitamin_a_retinol": (0.3, "mcg_rae"),
    "vitamin_a_beta_carotene_supp": (0.3, "mcg_rae"),
    "vitamin_a_beta_carotene_food": (0.05, "mcg_rae"),
    "vitamin_d": (0.025, "mcg"),
    "vitamin_e_natural": (0.67, "mg"),
    "vitamin_e_synthetic": (0.45, "mg"),
}


def _bad(tok: str) -> Any:
    raise ValueError(tok)


def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(k)
        d[k] = v
    return d


def _loads(s: str) -> Any:
    return json.loads(s, parse_constant=_bad, object_pairs_hook=_nd)


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


def _fnum(v: Any, lo: float | None = None, hi: float | None = None, gt: bool = False) -> float | None:
    if type(v) not in (int, float):
        return None
    f = float(v)
    if not math.isfinite(f) or abs(f) > 1e15:
        return None
    if lo is not None and (f <= lo if gt else f < lo):
        return None
    if hi is not None and f > hi:
        return None
    return f


def _inum(v: Any, lo: int | None = None, hi: int | None = None) -> int | None:
    if type(v) is not int:
        return None
    if lo is not None and v < lo:
        return None
    if hi is not None and v > hi:
        return None
    return v


def _v_inv(la1: float, lo1: float, la2: float, lo2: float) -> tuple[float, float, float] | None:
    if abs(la1 - la2) < 1e-12 and abs(math.remainder(lo1 - lo2, 360.0)) < 1e-12:
        return 0.0, 0.0, 0.0
    L = math.radians(math.remainder(lo2 - lo1, 360.0))
    u1, u2 = math.atan((1.0 - F_W) * math.tan(math.radians(la1))), math.atan((1.0 - F_W) * math.tan(math.radians(la2)))
    su1, cu1, su2, cu2 = math.sin(u1), math.cos(u1), math.sin(u2), math.cos(u2)
    lm = L
    for _ in range(200):
        sl, cl = math.sin(lm), math.cos(lm)
        ss = math.hypot(cu2 * sl, cu1 * su2 - su1 * cu2 * cl)
        if ss == 0.0:
            return 0.0, 0.0, 0.0
        cs = su1 * su2 + cu1 * cu2 * cl
        sg = math.atan2(ss, cs)
        sa = cu1 * cu2 * sl / ss
        c2a = 1.0 - sa * sa
        c2m = (cs - 2.0 * su1 * su2 / c2a) if c2a > 1e-15 else 0.0
        C = (F_W / 16.0) * c2a * (4.0 + F_W * (4.0 - 3.0 * c2a))
        ln = L + (1.0 - C) * F_W * sa * (sg + C * ss * (c2m + C * cs * (-1.0 + 2.0 * c2m * c2m)))
        if abs(ln - lm) < 1e-12:
            lm = ln; break
        lm = ln
    else:
        return None
    u2s = c2a * (A_W * A_W - B_W * B_W) / (B_W * B_W)
    A = 1.0 + (u2s / 16384.0) * (4096.0 + u2s * (-768.0 + u2s * (320.0 - 175.0 * u2s)))
    B = (u2s / 1024.0) * (256.0 + u2s * (-128.0 + u2s * (74.0 - 47.0 * u2s)))
    ds = B * ss * (c2m + 0.25 * B * (cs * (-1.0 + 2.0 * c2m * c2m) - (B / 6.0) * c2m * (-3.0 + 4.0 * ss * ss) * (-3.0 + 4.0 * c2m * c2m)))
    s = B_W * A * (sg - ds)
    az1 = math.degrees(math.atan2(cu2 * math.sin(lm), cu1 * su2 - su1 * cu2 * math.cos(lm))) % 360.0
    az2 = (math.degrees(math.atan2(cu1 * math.sin(lm), -su1 * cu2 + cu1 * su2 * math.cos(lm))) + 180.0) % 360.0
    return s, az1, az2


def _v_dir(la1: float, lo1: float, az1: float, s: float) -> tuple[float, float, float]:
    p1, l1, a1 = math.radians(la1), math.radians(lo1), math.radians(az1)
    u1 = math.atan((1.0 - F_W) * math.tan(p1))
    su1, cu1, sa1, ca1 = math.sin(u1), math.cos(u1), math.sin(a1), math.cos(a1)
    sg1 = math.atan2(math.tan(u1), ca1)
    sa = cu1 * sa1
    c2a = 1.0 - sa * sa
    u2s = c2a * (A_W * A_W - B_W * B_W) / (B_W * B_W)
    A = 1.0 + (u2s / 16384.0) * (4096.0 + u2s * (-768.0 + u2s * (320.0 - 175.0 * u2s)))
    B = (u2s / 1024.0) * (256.0 + u2s * (-128.0 + u2s * (74.0 - 47.0 * u2s)))
    sg = s / (B_W * A)
    for _ in range(100):
        c2m, ss, cs = math.cos(2.0 * sg1 + sg), math.sin(sg), math.cos(sg)
        ds = B * ss * (c2m + 0.25 * B * (cs * (-1.0 + 2.0 * c2m * c2m) - (B / 6.0) * c2m * (-3.0 + 4.0 * ss * ss) * (-3.0 + 4.0 * c2m * c2m)))
        sn = s / (B_W * A) + ds
        if abs(sn - sg) < 1e-12:
            sg = sn; break
        sg = sn
    ss, cs, c2m = math.sin(sg), math.cos(sg), math.cos(2.0 * sg1 + sg)
    la2 = math.atan2(su1 * cs + cu1 * ss * ca1, (1.0 - F_W) * math.hypot(sa, su1 * ss - cu1 * cs * ca1))
    lm = math.atan2(ss * sa1, cu1 * cs - su1 * ss * ca1)
    C = (F_W / 16.0) * c2a * (4.0 + F_W * (4.0 - 3.0 * c2a))
    L = lm - (1.0 - C) * F_W * sa * (sg + C * ss * (c2m + C * cs * (-1.0 + 2.0 * c2m * c2m)))
    lo2 = math.remainder(math.degrees(l1 + L), 360.0)
    if lo2 == -180.0:
        lo2 = 180.0
    baz = (math.degrees(math.atan2(sa, -su1 * ss + cu1 * cs * ca1)) + 180.0) % 360.0
    return math.degrees(la2), lo2, baz


def _ext_coords(geom: Any) -> tuple[list[tuple[float, float]], bool] | None:
    if not isinstance(geom, dict):
        return None
    gt, cs = geom.get("type"), geom.get("coordinates")
    pts: list[tuple[float, float]] = []
    cr = False

    def ck(p: Any) -> tuple[float, float] | None:
        if not isinstance(p, list) or len(p) < 2:
            return None
        lo, la = _fnum(p[0], -180.0, 180.0), _fnum(p[1], -90.0, 90.0)
        return (lo, la) if lo is not None and la is not None else None

    def sc(seq: Any) -> bool:
        nonlocal cr
        if not isinstance(seq, list) or not seq:
            return False
        pr = None
        for it in seq:
            q = ck(it)
            if q is None:
                return False
            if pr is not None and abs(q[0] - pr[0]) > 180.0:
                cr = True
            pts.append(q); pr = q
        return True

    if gt == "Point":
        q = ck(cs)
        if q is None:
            return None
        pts.append(q)
    elif gt in ("MultiPoint", "LineString"):
        if not sc(cs):
            return None
    elif gt in ("MultiLineString", "Polygon"):
        if not isinstance(cs, list) or not cs or not all(sc(r) for r in cs):
            return None
    elif gt == "MultiPolygon":
        if not isinstance(cs, list) or not cs:
            return None
        for pl in cs:
            if not isinstance(pl, list) or not pl or not all(sc(r) for r in pl):
                return None
    else:
        return None
    return pts, cr


def _recompute(raw_input: str) -> dict[str, Any]:
    root = _loads(raw_input)
    if not isinstance(root, dict) or len(root) != 1:
        raise ValueError("one key expected")
    key = next(iter(root))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        raise ValueError("unknown key")
    sp = root[key]
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")

    if key == "enu_transform":
        vs = (_fnum(sp.get("origin_lat"), -90.0, 90.0), _fnum(sp.get("origin_lon"), -180.0, 180.0), _fnum(sp.get("dx_m"), -1e9, 1e9), _fnum(sp.get("dy_m"), -1e9, 1e9), _fnum(sp.get("dz_m"), -1e9, 1e9))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_ENU_SPEC")
        la0, lo0, dx, dy, dz = vs  # type: ignore[misc]
        p, l = math.radians(la0), math.radians(lo0)
        sp_, cp_, sl, cl = math.sin(p), math.cos(p), math.sin(l), math.cos(l)
        e, n, u = -sl * dx + cl * dy, -sp_ * cl * dx - sp_ * sl * dy + cp_ * dz, cp_ * cl * dx + cp_ * sl * dy + sp_ * dz
        h = math.hypot(e, n)
        r = math.hypot(h, u)
        return {"azimuth_deg": round((math.degrees(math.atan2(e, n)) % 360.0) if h > 1e-12 else 0.0, 4), "east_m": round(e, 4), "elevation_deg": round(math.degrees(math.atan2(u, h)) if r > 0.0 else 0.0, 4), "north_m": round(n, 4), "slant_range_m": round(r, 4), "status": "valid", "task_id": tid, "up_m": round(u, 4)}

    if key == "gdt_pos":
        vs = (_fnum(sp.get("dx"), -1e6, 1e6), _fnum(sp.get("dy"), -1e6, 1e6), _fnum(sp.get("stated_tol"), 0.0, 1e6), _fnum(sp.get("mmc_size"), 0.0, 1e6, True), _fnum(sp.get("lmc_size"), 0.0, 1e6, True), _fnum(sp.get("measured_size"), 0.0, 1e6, True))
        mod, ft = sp.get("modifier", "RFS"), sp.get("feature_type", "hole")
        if any(x is None for x in vs) or mod not in ("RFS", "MMC", "LMC") or ft not in ("hole", "shaft"):
            return _fail(tid, "invalid", "BAD_GDT_SPEC")
        dx, dy, tol, mmc, lmc, ms = vs  # type: ignore[misc]
        if (ft == "hole" and not (mmc < lmc)) or (ft == "shaft" and not (mmc > lmc)):
            return _fail(tid, "invalid", "BAD_SIZE_LIMITS")
        if not (min(mmc, lmc) - 1e-12 <= ms <= max(mmc, lmc) + 1e-12):
            return _fail(tid, "invalid", "MEASURED_OUT_OF_SIZE_LIMITS")
        tp = 2.0 * math.hypot(dx, dy)
        if mod == "RFS":
            bn, vc = 0.0, None
        elif mod == "MMC":
            bn, vc = abs(ms - mmc), round((mmc - tol) if ft == "hole" else (mmc + tol), 6)
        else:
            bn, vc = abs(ms - lmc), round((lmc + tol) if ft == "hole" else (lmc - tol), 6)
        al = tol + bn
        mg = al - tp
        return {"allowed_tol": round(al, 6), "bonus_tol": round(bn, 6), "margin": round(mg, 6), "passed": mg >= -1e-9, "status": "valid", "task_id": tid, "true_position": round(tp, 6), "virtual_condition": vc}

    if key == "hwe_test":
        vs = (_inum(sp.get("n_aa"), 0, 10 ** 9), _inum(sp.get("n_ab"), 0, 10 ** 9), _inum(sp.get("n_bb"), 0, 10 ** 9))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_HWE_COUNTS")
        naa, nab, nbb = vs  # type: ignore[misc]
        n = naa + nab + nbb
        if n == 0:
            return _fail(tid, "needs_more_data", "EMPTY_POPULATION")
        p = (2.0 * naa + nab) / (2.0 * n)
        q = 1.0 - p
        if p <= 0.0 or q <= 0.0:
            return _fail(tid, "invalid", "MONOMORPHIC_LOCUS")
        ea, eab, eb = n * p * p, 2.0 * n * p * q, n * q * q
        c2 = ((naa - ea) ** 2) / ea + ((nab - eab) ** 2) / eab + ((nbb - eb) ** 2) / eb
        return {"chi_square": round(c2, 6), "expected_aa": round(ea, 4), "expected_ab": round(eab, 4), "expected_bb": round(eb, 4), "f_is": round(1.0 - nab / eab, 6), "p_allele": round(p, 6), "p_value": round(math.erfc(math.sqrt(c2 / 2.0)), 6), "q_allele": round(q, 6), "status": "valid", "task_id": tid}

    if key == "hx_lmtd":
        fl = sp.get("flow", "counterflow")
        vs = (_fnum(sp.get("th_in_c"), -200.0, 2000.0), _fnum(sp.get("th_out_c"), -200.0, 2000.0), _fnum(sp.get("tc_in_c"), -200.0, 2000.0), _fnum(sp.get("tc_out_c"), -200.0, 2000.0), _fnum(sp.get("c_hot_w_k"), 0.0, 1e12, True), _fnum(sp.get("c_cold_w_k"), 0.0, 1e12, True))
        if fl not in ("counterflow", "parallel") or any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_HX_SPEC")
        thi, tho, tci, tco, ch, cc = vs  # type: ignore[misc]
        if not (thi > tho and tco > tci):
            return _fail(tid, "invalid", "TEMP_DIRECTION_INVALID")
        d1, d2 = (thi - tco, tho - tci) if fl == "counterflow" else (thi - tci, tho - tco)
        if d1 <= 0.0 or d2 <= 0.0:
            return _fail(tid, "invalid", "TEMP_CROSS_VIOLATION")
        qh, qc = ch * (thi - tho), cc * (tco - tci)
        if abs(qh - qc) > 1e-4 * max(qh, qc):
            return _fail(tid, "invalid", "ENERGY_IMBALANCE")
        qw = 0.5 * (qh + qc)
        lm = d1 if abs(d1 - d2) < 1e-9 else (d1 - d2) / math.log(d1 / d2)
        cmn, cmx = min(ch, cc), max(ch, cc)
        ua = qw / lm
        return {"c_max_w_k": round(cmx, 4), "c_min_w_k": round(cmn, 4), "duty_w": round(qw, 4), "effectiveness": round(qw / (cmn * (thi - tci)), 6), "flow": fl, "lmtd_k": round(lm, 4), "ntu": round(ua / cmn, 6), "status": "valid", "task_id": tid, "ua_w_k": round(ua, 4)}

    if key == "hvac_duct":
        vs = (_fnum(sp.get("width_in"), 1.0, 240.0), _fnum(sp.get("height_in"), 1.0, 240.0), _fnum(sp.get("airflow_cfm"), 1.0, 1e7), _fnum(sp.get("roughness_ft", 0.0003), 1e-6, 0.05))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_DUCT_SPEC")
        w, h, cfm, ep = vs  # type: ignore[misc]
        de = 1.30 * ((w * h) ** 0.625) / ((w + h) ** 0.25)
        vf = cfm / ((w * h) / 144.0)
        vp = (vf / 4005.0) ** 2
        df = de / 12.0
        re_n = (vf / 60.0) * df / 1.62e-4
        if re_n < 2300.0:
            f = 64.0 / re_n
        else:
            f = 0.02
            for _ in range(40):
                iv = -2.0 * math.log10((ep / (3.7 * df)) + (2.51 / (re_n * math.sqrt(f))))
                f = 1.0 / (iv * iv)
        return {"darcy_f": round(f, 6), "d_eq_in": round(de, 4), "friction_inwg_per_100ft": round(f * (100.0 / df) * vp, 5), "reynolds": round(re_n, 1), "status": "valid", "task_id": tid, "velocity_fpm": round(vf, 2), "velocity_pressure_inwg": round(vp, 5)}

    if key == "manning_flow":
        vs = (_fnum(sp.get("bottom_width_m"), 0.0, 1e4), _fnum(sp.get("side_slope_z", 0.0), 0.0, 100.0), _fnum(sp.get("depth_m"), 0.0, 1e3, True), _fnum(sp.get("slope_m_per_m"), 0.0, 1.0, True), _fnum(sp.get("manning_n"), 0.005, 0.5))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_CHANNEL_SPEC")
        b, z, y, S, n = vs  # type: ignore[misc]
        if b == 0.0 and z == 0.0:
            return _fail(tid, "invalid", "BAD_CHANNEL_SPEC")
        ar = (b + z * y) * y
        wp = b + 2.0 * y * math.sqrt(1.0 + z * z)
        rh = ar / wp
        vel = (1.0 / n) * (rh ** (2.0 / 3.0)) * math.sqrt(S)
        fr = vel / math.sqrt(G0 * (ar / (b + 2.0 * z * y)))
        reg = "subcritical" if fr < 1.0 - 1e-9 else ("supercritical" if fr > 1.0 + 1e-9 else "critical")
        return {"area_m2": round(ar, 6), "discharge_m3_s": round(ar * vel, 6), "froude": round(fr, 6), "hydraulic_radius_m": round(rh, 6), "regime": reg, "status": "valid", "task_id": tid, "velocity_m_s": round(vel, 6), "wetted_perimeter_m": round(wp, 6)}

    if key == "iir_biquad":
        ft = sp.get("filter_type")
        vs = (_fnum(sp.get("fs_hz"), 10.0, 1e8), _fnum(sp.get("fc_hz"), 0.0, 1e8, True), _fnum(sp.get("q"), 0.05, 100.0))
        if ft not in ("lowpass", "highpass", "bandpass", "notch") or any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_BIQUAD_SPEC")
        fs, fc, q = vs  # type: ignore[misc]
        if not (fc < 0.5 * fs):
            return _fail(tid, "invalid", "BAD_BIQUAD_SPEC")
        w0 = 2.0 * math.pi * fc / fs
        cw, sw = math.cos(w0), math.sin(w0)
        al = sw / (2.0 * q)
        if ft == "lowpass":
            b0, b1, b2 = (1.0 - cw) / 2.0, 1.0 - cw, (1.0 - cw) / 2.0
        elif ft == "highpass":
            b0, b1, b2 = (1.0 + cw) / 2.0, -(1.0 + cw), (1.0 + cw) / 2.0
        elif ft == "bandpass":
            b0, b1, b2 = al, 0.0, -al
        else:
            b0, b1, b2 = 1.0, -2.0 * cw, 1.0
        a0, a1, a2 = 1.0 + al, -2.0 * cw, 1.0 - al
        b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
        ds = a1 * a1 - 4.0 * a2
        mr = max(abs((-a1 + math.sqrt(ds)) / 2.0), abs((-a1 - math.sqrt(ds)) / 2.0)) if ds >= 0.0 else math.sqrt(a2)
        return {"coeffs": [round(b0, 6), round(b1, 6), round(b2, 6), round(a1, 6), round(a2, 6)], "dc_gain": round((b0 + b1 + b2) / (1.0 + a1 + a2), 6), "filter_type": ft, "max_pole_radius": round(mr, 6), "nyquist_gain": round((b0 - b1 + b2) / (1.0 - a1 + a2), 6), "stable": (abs(a2) < 1.0) and (1.0 + a1 + a2 > 0.0) and (1.0 - a1 + a2 > 0.0), "status": "valid", "task_id": tid}

    if key == "gum_uncert":
        sm, tb = sp.get("type_a_samples", []), sp.get("type_b_components", [])
        sa, kf = _fnum(sp.get("type_a_sensitivity", 1.0), -1e9, 1e9), _fnum(sp.get("k_factor", 2.0), 0.1, 10.0)
        if not isinstance(sm, list) or not isinstance(tb, list) or sa is None or kf is None:
            return _fail(tid, "invalid", "BAD_GUM_SPEC")
        if not sm and not tb:
            return _fail(tid, "needs_more_data", "NO_UNCERTAINTY_SOURCES")
        if len(sm) == 1:
            return _fail(tid, "needs_more_data", "NEED_2_SAMPLES")
        if len(sm) > 2000 or len(tb) > 128:
            return _fail(tid, "invalid", "BAD_GUM_SPEC")
        ua = 0.0
        if sm:
            xs = [_fnum(v) for v in sm]
            if any(v is None for v in xs):
                return _fail(tid, "invalid", "BAD_SAMPLE")
            xf: list[float] = xs  # type: ignore[assignment]
            m = sum(xf) / len(xf)
            ua = math.sqrt(sum((v - m) ** 2 for v in xf) / (len(xf) - 1)) / math.sqrt(len(xf))
        vb = 0.0
        for c in tb:
            if not isinstance(c, dict):
                return _fail(tid, "invalid", "BAD_TYPE_B")
            hw, ds, ci = _fnum(c.get("half_width"), 0.0, 1e12), c.get("dist"), _fnum(c.get("sensitivity", 1.0), -1e9, 1e9)
            if hw is None or ci is None or ds not in ("rectangular", "triangular", "normal"):
                return _fail(tid, "invalid", "BAD_TYPE_B")
            dv = math.sqrt(3.0) if ds == "rectangular" else (math.sqrt(6.0) if ds == "triangular" else _fnum(c.get("divisor", 2.0), 0.1, 10.0))
            if dv is None:
                return _fail(tid, "invalid", "BAD_TYPE_B")
            vb += (ci * hw / dv) ** 2
        uc = math.sqrt((sa * ua) ** 2 + vb)
        return {"combined_u_c": round(uc, 6), "expanded_u": round(kf * uc, 6), "k_factor": kf, "status": "valid", "task_id": tid, "type_a_u": round(ua, 6), "type_b_u": round(math.sqrt(vb), 6)}

    if key == "spc_xbar_r":
        sgs, lsl, usl = sp.get("subgroups"), _fnum(sp.get("lsl")), _fnum(sp.get("usl"))
        if isinstance(sgs, list) and len(sgs) < 2:
            return _fail(tid, "needs_more_data", "NEED_2_SUBGROUPS")
        if not isinstance(sgs, list) or len(sgs) > 500 or lsl is None or usl is None or not (lsl < usl) or not isinstance(sgs[0], list):
            return _fail(tid, "invalid", "BAD_SPC_SPEC")
        n = len(sgs[0])
        if n not in SPC_CONST:
            return _fail(tid, "invalid", "BAD_SUBGROUP_SIZE")
        ms, rs, av = [], [], []
        for g in sgs:
            if not isinstance(g, list) or len(g) != n:
                return _fail(tid, "invalid", "UNEQUAL_SUBGROUP_SIZE")
            vs = [_fnum(v) for v in g]
            if any(v is None for v in vs):
                return _fail(tid, "invalid", "BAD_SPC_VALUE")
            vf: list[float] = vs  # type: ignore[assignment]
            ms.append(sum(vf) / n); rs.append(max(vf) - min(vf)); av.extend(vf)
        d2, a2, d3, d4 = SPC_CONST[n]
        xb, rb = sum(ms) / len(ms), sum(rs) / len(rs)
        if rb <= 1e-12:
            return _fail(tid, "invalid", "ZERO_WITHIN_VARIATION")
        sw = rb / d2
        so = math.sqrt(sum((v - xb) ** 2 for v in av) / (len(av) - 1))
        if so <= 1e-12:
            return _fail(tid, "invalid", "ZERO_WITHIN_VARIATION")
        sx = sw / math.sqrt(n)
        r1 = [i for i, m in enumerate(ms) if abs(m - xb) > 3.0 * sx]
        r2 = [i for i in range(2, len(ms)) if sum(1 for m in ms[i - 2 : i + 1] if m > xb + 2.0 * sx) >= 2 or sum(1 for m in ms[i - 2 : i + 1] if m < xb - 2.0 * sx) >= 2]
        r3 = [i for i in range(4, len(ms)) if sum(1 for m in ms[i - 4 : i + 1] if m > xb + sx) >= 4 or sum(1 for m in ms[i - 4 : i + 1] if m < xb - sx) >= 4]
        r4 = [i for i in range(7, len(ms)) if all(m > xb for m in ms[i - 7 : i + 1]) or all(m < xb for m in ms[i - 7 : i + 1])]
        return {
            "cp": round((usl - lsl) / (6.0 * sw), 4),
            "cpk": round(min((usl - xb) / (3.0 * sw), (xb - lsl) / (3.0 * sw)), 4),
            "pp": round((usl - lsl) / (6.0 * so), 4),
            "ppk": round(min((usl - xb) / (3.0 * so), (xb - lsl) / (3.0 * so)), 4),
            "r_bar": round(rb, 6), "r_lcl": round(d3 * rb, 6), "r_ucl": round(d4 * rb, 6),
            "sigma_overall": round(so, 6), "sigma_within": round(sw, 6), "status": "valid", "task_id": tid,
            "we_violations": {"rule1": r1, "rule2": r2, "rule3": r3, "rule4": r4},
            "xbar_bar": round(xb, 6), "xbar_lcl": round(xb - a2 * rb, 6), "xbar_ucl": round(xb + a2 * rb, 6),
        }

    if key == "opamp_calc":
        tp = sp.get("topology")
        vs = (_fnum(sp.get("r1_ohm"), 0.0, 1e12, True), _fnum(sp.get("r2_ohm"), 0.0, 1e12, True), _fnum(sp.get("tol_pct"), 0.0, 20.0, True), _fnum(sp.get("cmrr_db", 80.0), 0.0, 200.0))
        if tp not in ("noninverting", "inverting") or any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_OPAMP_SPEC")
        r1, r2, tol, cm = vs  # type: ignore[misc]
        t = tol / 100.0
        if tp == "noninverting":
            gn, gl, gh, zi = 1.0 + r2 / r1, 1.0 + (r2 * (1.0 - t)) / (r1 * (1.0 + t)), 1.0 + (r2 * (1.0 + t)) / (r1 * (1.0 - t)), "high_z"
        else:
            gn, gl, gh, zi = -r2 / r1, -(r2 * (1.0 + t)) / (r1 * (1.0 - t)), -(r2 * (1.0 - t)) / (r1 * (1.0 + t)), round(r1, 4)
        return {"cmrr_diff_error": round(10.0 ** (-cm / 20.0), 8), "gain_max": round(gh, 6), "gain_min": round(gl, 6), "ideal_gain": round(gn, 6), "input_impedance_ohm": zi, "status": "valid", "task_id": tid, "topology": tp}

    if key == "optics_calc":
        md = sp.get("mode")
        if md == "refraction":
            vs = (_fnum(sp.get("n1"), 1.0, 5.0), _fnum(sp.get("n2"), 1.0, 5.0), _fnum(sp.get("theta_i_deg"), 0.0, 89.999))
            if any(x is None for x in vs):
                return _fail(tid, "invalid", "BAD_OPTICS_SPEC")
            n1, n2, tidg = vs  # type: ignore[misc]
            ti = math.radians(tidg)
            st = (n1 / n2) * math.sin(ti)
            cr = round(math.degrees(math.asin(n2 / n1)), 4) if n1 > n2 else None
            if st >= 1.0:
                return {"critical_angle_deg": cr, "mode": md, "r_p": 1.0, "r_s": 1.0, "r_unpol": 1.0, "status": "valid", "t_unpol": 0.0, "task_id": tid, "theta_t_deg": None, "tir": True}
            tt = math.asin(st)
            ci, ct = math.cos(ti), math.cos(tt)
            rs, rp = ((n1 * ci - n2 * ct) / (n1 * ci + n2 * ct)) ** 2, ((n1 * ct - n2 * ci) / (n1 * ct + n2 * ci)) ** 2
            ru = 0.5 * (rs + rp)
            return {"critical_angle_deg": cr, "mode": md, "r_p": round(rp, 6), "r_s": round(rs, 6), "r_unpol": round(ru, 6), "status": "valid", "t_unpol": round(1.0 - ru, 6), "task_id": tid, "theta_t_deg": round(math.degrees(tt), 4), "tir": False}
        if md == "thin_lens":
            f, do = _fnum(sp.get("focal_m"), -1e4, 1e4), _fnum(sp.get("object_m"), 0.0, 1e4, True)
            if f is None or do is None or abs(f) < 1e-9 or abs(do - f) < 1e-9:
                return _fail(tid, "invalid", "BAD_OPTICS_SPEC")
            di = 1.0 / (1.0 / f - 1.0 / do)
            return {"image_m": round(di, 6), "image_type": "real" if di > 0.0 else "virtual", "magnification": round(-di / do, 6), "mode": md, "status": "valid", "task_id": tid}
        return _fail(tid, "invalid", "BAD_OPTICS_SPEC")

    if key == "pk_auc":
        pts, nt = sp.get("points"), _inum(sp.get("terminal_points", 3), 2, 10)
        if isinstance(pts, list) and len(pts) < 4:
            return _fail(tid, "needs_more_data", "NEED_4_POINTS")
        if not isinstance(pts, list) or len(pts) > 500 or nt is None:
            return _fail(tid, "invalid", "BAD_PK_SPEC")
        ts, cs = [], []
        for p in pts:
            if not isinstance(p, dict):
                return _fail(tid, "invalid", "BAD_PK_POINT")
            t, c = _fnum(p.get("t_hr"), 0.0, 1e5), _fnum(p.get("conc"), 0.0, 1e9)
            if t is None or c is None or (ts and t <= ts[-1]):
                return _fail(tid, "invalid", "BAD_PK_POINT")
            ts.append(t); cs.append(c)
        cm = max(cs)
        if cm <= 0.0:
            return _fail(tid, "invalid", "ZERO_CONCENTRATION")
        tm = ts[cs.index(cm)]
        at = sum(((cs[i] - cs[i + 1]) * (ts[i + 1] - ts[i]) / math.log(cs[i] / cs[i + 1])) if (cs[i + 1] < cs[i] and cs[i + 1] > 0.0) else (0.5 * (cs[i] + cs[i + 1]) * (ts[i + 1] - ts[i])) for i in range(len(ts) - 1))
        pp = [(t, c) for t, c in zip(ts, cs) if c > 0.0]
        if len(pp) < nt:
            return _fail(tid, "needs_more_data", "INSUFFICIENT_TERMINAL_POINTS")
        tr = pp[-nt:]
        tx, ly = [t for t, _ in tr], [math.log(c) for _, c in tr]
        mx, my = sum(tx) / len(tx), sum(ly) / len(ly)
        sl = sum((x - mx) * (y - my) for x, y in zip(tx, ly)) / sum((x - mx) ** 2 for x in tx)
        if sl >= -1e-12:
            return _fail(tid, "invalid", "NON_DECAYING_TERMINAL")
        ke = -sl
        return {"auc_0_inf": round(at + tr[-1][1] / ke, 4), "auc_0_t": round(at, 4), "cmax": round(cm, 4), "half_life_hr": round(math.log(2.0) / ke, 4), "k_el_per_hr": round(ke, 6), "status": "valid", "task_id": tid, "tmax_hr": round(tm, 4)}

    if key == "photometry":
        vs = (_fnum(sp.get("lumens"), 0.0, 1e12, True), _fnum(sp.get("beam_angle_deg"), 0.0, 360.0, True), _fnum(sp.get("distance_m"), 0.0, 1e6, True), _fnum(sp.get("reflectance", 0.5), 0.0, 1.0))
        if any(x is None for x in vs):
            return _fail(tid, "invalid", "BAD_PHOTOMETRY_SPEC")
        lm, bm, ds, rf = vs  # type: ignore[misc]
        sr = 2.0 * math.pi * (1.0 - math.cos(math.radians(bm) / 2.0))
        cd = lm / sr
        lx = cd / (ds * ds)
        return {"candela": round(cd, 4), "diffuse_luminance_cd_m2": round(rf * lx / math.pi, 4), "illuminance_fc": round(lx / 10.763910416709722, 4), "illuminance_lux": round(lx, 4), "solid_angle_sr": round(sr, 6), "status": "valid", "task_id": tid}

    if key == "fda_iu":
        nt, op, vl = sp.get("nutrient"), sp.get("op"), _fnum(sp.get("value"), 0.0, 1e9)
        if nt not in FDA_FAC or op not in ("iu_to_metric", "metric_to_iu") or vl is None:
            return _fail(tid, "invalid", "BAD_FDA_SPEC")
        fc, un = FDA_FAC[nt]
        if op == "iu_to_metric":
            return {"metric_unit": un, "metric_value": round(vl * fc, 6), "nutrient": nt, "op": op, "status": "valid", "task_id": tid}
        return {"iu_value": round(vl / fc, 4), "metric_unit": un, "nutrient": nt, "op": op, "status": "valid", "task_id": tid}

    if key == "vincenty_geo":
        op = sp.get("op")
        la1, lo1 = _fnum(sp.get("lat1"), -90.0, 90.0), _fnum(sp.get("lon1"), -180.0, 180.0)
        if op == "inverse":
            la2, lo2 = _fnum(sp.get("lat2"), -90.0, 90.0), _fnum(sp.get("lon2"), -180.0, 180.0)
            if any(x is None for x in (la1, lo1, la2, lo2)):
                return _fail(tid, "invalid", "BAD_VINCENTY_SPEC")
            rs = _v_inv(la1, lo1, la2, lo2)  # type: ignore[arg-type]
            if rs is None:
                return _fail(tid, "invalid", "ANTIPODAL_NO_CONVERGENCE")
            return {"back_azimuth_deg": round(rs[2], 4), "distance_m": round(rs[0], 3), "forward_azimuth_deg": round(rs[1], 4), "op": op, "status": "valid", "task_id": tid}
        if op == "direct":
            az, ds = _fnum(sp.get("azimuth_deg"), -360.0, 360.0), _fnum(sp.get("distance_m"), 0.0, 1.99e7)
            if any(x is None for x in (la1, lo1, az, ds)):
                return _fail(tid, "invalid", "BAD_VINCENTY_SPEC")
            r = _v_dir(la1, lo1, az, ds)  # type: ignore[arg-type]
            return {"back_azimuth_deg": round(r[2], 4), "lat2": round(r[0], 6), "lon2": round(r[1], 6), "op": op, "status": "valid", "task_id": tid}
        return _fail(tid, "invalid", "BAD_VINCENTY_SPEC")

    if key == "geojson_bbox":
        if sp.get("type") != "FeatureCollection":
            return _fail(tid, "invalid", "BAD_GEOJSON_SPEC")
        fs = sp.get("features")
        if isinstance(fs, list) and not fs:
            return _fail(tid, "needs_more_data", "EMPTY_FEATURES")
        if not isinstance(fs, list) or len(fs) > 500:
            return _fail(tid, "invalid", "BAD_GEOJSON_SPEC")
        ap, of, sc, ac = [], [], 0, 0
        for i, f in enumerate(fs):
            if not isinstance(f, dict) or f.get("type") != "Feature":
                return _fail(tid, "invalid", "BAD_FEATURE")
            ex = _ext_coords(f.get("geometry"))
            if ex is None:
                return _fail(tid, "invalid", "BAD_GEOMETRY")
            ps, cr = ex
            ap.extend(ps)
            bb = [round(min(p[0] for p in ps), 6), round(min(p[1] for p in ps), 6), round(max(p[0] for p in ps), 6), round(max(p[1] for p in ps), 6)]
            dc = f.get("bbox")
            st = False
            if dc is not None:
                if not isinstance(dc, list) or len(dc) != 4 or any(_fnum(x) is None for x in dc):
                    return _fail(tid, "invalid", "BAD_BBOX")
                st = any(abs(float(a) - b) > 1e-6 for a, b in zip(dc, bb))
            sc += int(st); ac += int(cr)
            of.append({"antimeridian_crossing": cr, "bbox": bb, "id": f.get("id", i), "stale_bbox": st})
        return {"antimeridian_count": ac, "collection_bbox": [round(min(p[0] for p in ap), 6), round(min(p[1] for p in ap), 6), round(max(p[0] for p in ap), 6), round(max(p[1] for p in ap), 6)], "features": of, "stale_count": sc, "status": "valid", "task_id": tid}

    raise ValueError("unhandled")


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def check_output(phase: str, case: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        actual = _loads(output_text)
    except ValueError:
        return False, "FIX: output must be a single valid JSON object."
    if not isinstance(actual, dict):
        return False, "FIX: output must be a JSON object."

    if phase == "runtime":
        try:
            ref = _recompute(case["input"])
        except Exception:
            return False, "FIX: unable to verify input payload."
        if not _eq(actual, ref):
            return False, "FIX: rendered result does not match the input payload; verify task_id and copy the input JSON verbatim."
        return True, "PASS"

    if phase == "grade":
        expected = case.get("expected")
        if not isinstance(expected, dict):
            return False, "FIX: missing expected grade reference."
        if not _eq(actual, expected):
            return False, "FIX: graded output does not match expected result."
        try:
            ref = _recompute(case["input"])
        except Exception:
            return False, "FIX: unable to verify input payload."
        if not _eq(actual, ref):
            return False, "FIX: graded output disagrees with deterministic verification."
        return True, "PASS"

    return False, "FIX: unsupported verification phase."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    ok, msg = check_output(args.phase, case, out)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
