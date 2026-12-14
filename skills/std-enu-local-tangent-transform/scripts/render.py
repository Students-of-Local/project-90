#!/usr/bin/env python3
"""Deterministic renderer for Suite 27 (16 engineering, geodesy, acoustics, optics and biomedical standards)."""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
from typing import Any

TASKS = (
    "std-enu-local-tangent-transform",
    "std-gdt-true-position-bonus",
    "std-hardy-weinberg-chi-square",
    "std-heat-exchanger-lmtd-ntu",
    "std-hvac-duct-friction-ashrae",
    "std-hydrology-manning-open-channel",
    "std-iir-biquad-bilinear-coeffs",
    "std-measurement-uncertainty-gum",
    "std-spc-xbar-r-cpk-process-cap",
    "std-opamp-gain-noise-stability",
    "std-optics-snell-fresnel-thinlens",
    "std-pharmacokinetic-auc-half-life",
    "std-photometry-lux-lumen-candela",
    "std-fda-dietary-supplement-iu-mcg",
    "std-geodesic-vincenty-dist-az",
    "std-geojson-spatial-index-bbox",
)
TASK_SET = frozenset(TASKS)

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

_WGS84_A = 6378137.0
_WGS84_F = 1.0 / 298.257223563
_WGS84_B = _WGS84_A * (1.0 - _WGS84_F)
_WGS84_E2 = 2.0 * _WGS84_F - _WGS84_F * _WGS84_F
_G0 = 9.80665

# ASTM E2587 / AIAG SPC Xbar-R constants (n=2..10): (d2, A2, D3, D4)
_SPC_CONST: dict[int, tuple[float, float, float, float]] = {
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

# Exact FDA 21 CFR 101.9 IU -> metric conversion factors
_FDA_IU_FACTORS: dict[str, tuple[float, str]] = {
    "vitamin_a_retinol": (0.3, "mcg_rae"),
    "vitamin_a_beta_carotene_supp": (0.3, "mcg_rae"),
    "vitamin_a_beta_carotene_food": (0.05, "mcg_rae"),
    "vitamin_d": (0.025, "mcg"),
    "vitamin_e_natural": (0.67, "mg"),
    "vitamin_e_synthetic": (0.45, "mg"),
}


def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _nd(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def _sloads(raw: str) -> Any:
    return json.loads(raw, parse_constant=_deny, object_pairs_hook=_nd)


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


def _num(v: Any, lo: float | None = None, hi: float | None = None, gt: bool = False) -> float | None:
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


def _int(v: Any, lo: int | None = None, hi: int | None = None) -> int | None:
    if type(v) is not int:
        return None
    if lo is not None and v < lo:
        return None
    if hi is not None and v > hi:
        return None
    return v


# --- 1. WGS84 ECEF Delta -> Local ENU Tangent Plane ---
def _t_enu(raw: str) -> dict[str, Any]:
    tid = "std-enu-local-tangent-transform"
    sp = _sloads(raw).get("enu_transform")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    lat0 = _num(sp.get("origin_lat"), -90.0, 90.0)
    lon0 = _num(sp.get("origin_lon"), -180.0, 180.0)
    dx = _num(sp.get("dx_m"), -1e9, 1e9)
    dy = _num(sp.get("dy_m"), -1e9, 1e9)
    dz = _num(sp.get("dz_m"), -1e9, 1e9)
    if any(x is None for x in (lat0, lon0, dx, dy, dz)):
        return _err(tid, "invalid", "BAD_ENU_SPEC")
    phi, lam = math.radians(lat0), math.radians(lon0)  # type: ignore[arg-type]
    sp_, cp_ = math.sin(phi), math.cos(phi)
    sl, cl = math.sin(lam), math.cos(lam)
    e = -sl * dx + cl * dy  # type: ignore[operator]
    n = -sp_ * cl * dx - sp_ * sl * dy + cp_ * dz  # type: ignore[operator]
    u = cp_ * cl * dx + cp_ * sl * dy + sp_ * dz  # type: ignore[operator]
    horiz = math.hypot(e, n)
    rng = math.hypot(horiz, u)
    elev = math.degrees(math.atan2(u, horiz)) if rng > 0.0 else 0.0
    az = (math.degrees(math.atan2(e, n)) % 360.0) if horiz > 1e-12 else 0.0
    return {
        "azimuth_deg": round(az, 4),
        "east_m": round(e, 4),
        "elevation_deg": round(elev, 4),
        "north_m": round(n, 4),
        "slant_range_m": round(rng, 4),
        "status": "valid",
        "task_id": tid,
        "up_m": round(u, 4),
    }


# --- 2. GD&T True Position & MMC/LMC Bonus Tolerance ---
def _t_gdt(raw: str) -> dict[str, Any]:
    tid = "std-gdt-true-position-bonus"
    sp = _sloads(raw).get("gdt_pos")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    dx, dy = _num(sp.get("dx"), -1e6, 1e6), _num(sp.get("dy"), -1e6, 1e6)
    tol = _num(sp.get("stated_tol"), 0.0, 1e6)
    mod = sp.get("modifier", "RFS")
    ftype = sp.get("feature_type", "hole")
    mmc = _num(sp.get("mmc_size"), 0.0, 1e6, True)
    lmc = _num(sp.get("lmc_size"), 0.0, 1e6, True)
    meas = _num(sp.get("measured_size"), 0.0, 1e6, True)
    if any(x is None for x in (dx, dy, tol, mmc, lmc, meas)) or mod not in ("RFS", "MMC", "LMC") or ftype not in ("hole", "shaft"):
        return _err(tid, "invalid", "BAD_GDT_SPEC")
    if ftype == "hole" and not (mmc < lmc):  # type: ignore[operator]
        return _err(tid, "invalid", "BAD_SIZE_LIMITS")
    if ftype == "shaft" and not (mmc > lmc):  # type: ignore[operator]
        return _err(tid, "invalid", "BAD_SIZE_LIMITS")
    lo_s, hi_s = min(mmc, lmc), max(mmc, lmc)  # type: ignore[type-var]
    in_size = lo_s - 1e-12 <= meas <= hi_s + 1e-12  # type: ignore[operator]
    if not in_size:
        return _err(tid, "invalid", "MEASURED_OUT_OF_SIZE_LIMITS")
    tp = 2.0 * math.hypot(dx, dy)  # type: ignore[arg-type]
    if mod == "RFS":
        bonus = 0.0
        vc = None
    elif mod == "MMC":
        bonus = abs(meas - mmc)  # type: ignore[operator]
        vc = round((mmc - tol) if ftype == "hole" else (mmc + tol), 6)  # type: ignore[operator]
    else:
        bonus = abs(meas - lmc)  # type: ignore[operator]
        vc = round((lmc + tol) if ftype == "hole" else (lmc - tol), 6)  # type: ignore[operator]
    allowed = tol + bonus  # type: ignore[operator]
    margin = allowed - tp
    return {
        "allowed_tol": round(allowed, 6),
        "bonus_tol": round(bonus, 6),
        "margin": round(margin, 6),
        "passed": margin >= -1e-9,
        "status": "valid",
        "task_id": tid,
        "true_position": round(tp, 6),
        "virtual_condition": vc,
    }


# --- 3. Hardy-Weinberg Equilibrium & 1-df Chi-Square ---
def _t_hwe(raw: str) -> dict[str, Any]:
    tid = "std-hardy-weinberg-chi-square"
    sp = _sloads(raw).get("hwe_test")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    n_aa = _int(sp.get("n_aa"), 0, 10 ** 9)
    n_ab = _int(sp.get("n_ab"), 0, 10 ** 9)
    n_bb = _int(sp.get("n_bb"), 0, 10 ** 9)
    if any(x is None for x in (n_aa, n_ab, n_bb)):
        return _err(tid, "invalid", "BAD_HWE_COUNTS")
    n = n_aa + n_ab + n_bb  # type: ignore[operator]
    if n == 0:
        return _err(tid, "needs_more_data", "EMPTY_POPULATION")
    p = (2.0 * n_aa + n_ab) / (2.0 * n)  # type: ignore[operator]
    q = 1.0 - p
    if p <= 0.0 or q <= 0.0:
        return _err(tid, "invalid", "MONOMORPHIC_LOCUS")
    e_aa = n * p * p
    e_ab = 2.0 * n * p * q
    e_bb = n * q * q
    chi2 = ((n_aa - e_aa) ** 2) / e_aa + ((n_ab - e_ab) ** 2) / e_ab + ((n_bb - e_bb) ** 2) / e_bb  # type: ignore[operator]
    pval = math.erfc(math.sqrt(chi2 / 2.0))
    fis = 1.0 - (n_ab / e_ab)  # type: ignore[operator]
    return {
        "chi_square": round(chi2, 6),
        "expected_aa": round(e_aa, 4),
        "expected_ab": round(e_ab, 4),
        "expected_bb": round(e_bb, 4),
        "f_is": round(fis, 6),
        "p_allele": round(p, 6),
        "p_value": round(pval, 6),
        "q_allele": round(q, 6),
        "status": "valid",
        "task_id": tid,
    }


# --- 4. Heat Exchanger LMTD, NTU & Effectiveness ---
def _t_hx(raw: str) -> dict[str, Any]:
    tid = "std-heat-exchanger-lmtd-ntu"
    sp = _sloads(raw).get("hx_lmtd")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    flow = sp.get("flow", "counterflow")
    th_in = _num(sp.get("th_in_c"), -200.0, 2000.0)
    th_out = _num(sp.get("th_out_c"), -200.0, 2000.0)
    tc_in = _num(sp.get("tc_in_c"), -200.0, 2000.0)
    tc_out = _num(sp.get("tc_out_c"), -200.0, 2000.0)
    c_hot = _num(sp.get("c_hot_w_k"), 0.0, 1e12, True)
    c_cold = _num(sp.get("c_cold_w_k"), 0.0, 1e12, True)
    if flow not in ("counterflow", "parallel") or any(x is None for x in (th_in, th_out, tc_in, tc_out, c_hot, c_cold)):
        return _err(tid, "invalid", "BAD_HX_SPEC")
    if not (th_in > th_out and tc_out > tc_in):  # type: ignore[operator]
        return _err(tid, "invalid", "TEMP_DIRECTION_INVALID")
    if flow == "counterflow":
        dt1, dt2 = th_in - tc_out, th_out - tc_in  # type: ignore[operator]
    else:
        dt1, dt2 = th_in - tc_in, th_out - tc_out  # type: ignore[operator]
    if dt1 <= 0.0 or dt2 <= 0.0:
        return _err(tid, "invalid", "TEMP_CROSS_VIOLATION")
    q_hot = c_hot * (th_in - th_out)  # type: ignore[operator]
    q_cold = c_cold * (tc_out - tc_in)  # type: ignore[operator]
    if abs(q_hot - q_cold) > 1e-4 * max(q_hot, q_cold):
        return _err(tid, "invalid", "ENERGY_IMBALANCE")
    q_w = 0.5 * (q_hot + q_cold)
    lmtd = dt1 if abs(dt1 - dt2) < 1e-9 else (dt1 - dt2) / math.log(dt1 / dt2)
    c_min = min(c_hot, c_cold)  # type: ignore[type-var]
    c_max = max(c_hot, c_cold)  # type: ignore[type-var]
    eff = q_w / (c_min * (th_in - tc_in))  # type: ignore[operator]
    ua = q_w / lmtd
    ntu = ua / c_min
    return {
        "c_max_w_k": round(c_max, 4),
        "c_min_w_k": round(c_min, 4),
        "duty_w": round(q_w, 4),
        "effectiveness": round(eff, 6),
        "flow": flow,
        "lmtd_k": round(lmtd, 4),
        "ntu": round(ntu, 6),
        "status": "valid",
        "task_id": tid,
        "ua_w_k": round(ua, 4),
    }


# --- 5. HVAC Duct Huebscher Equivalent Diameter & ASHRAE Friction Loss ---
def _t_hvac(raw: str) -> dict[str, Any]:
    tid = "std-hvac-duct-friction-ashrae"
    sp = _sloads(raw).get("hvac_duct")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    w_in = _num(sp.get("width_in"), 1.0, 240.0)
    h_in = _num(sp.get("height_in"), 1.0, 240.0)
    cfm = _num(sp.get("airflow_cfm"), 1.0, 1e7)
    eps_ft = _num(sp.get("roughness_ft", 0.0003), 1e-6, 0.05)
    if any(x is None for x in (w_in, h_in, cfm, eps_ft)):
        return _err(tid, "invalid", "BAD_DUCT_SPEC")
    deq_in = 1.30 * ((w_in * h_in) ** 0.625) / ((w_in + h_in) ** 0.25)  # type: ignore[operator]
    area_ft2 = (w_in * h_in) / 144.0  # type: ignore[operator]
    v_fpm = cfm / area_ft2  # type: ignore[operator]
    vp = (v_fpm / 4005.0) ** 2
    d_ft = deq_in / 12.0
    re_num = (v_fpm / 60.0) * d_ft / 1.62e-4
    if re_num < 2300.0:
        f = 64.0 / re_num
    else:
        f = 0.02
        for _ in range(40):
            inv_sf = -2.0 * math.log10((eps_ft / (3.7 * d_ft)) + (2.51 / (re_num * math.sqrt(f))))  # type: ignore[operator]
            f = 1.0 / (inv_sf * inv_sf)
    dp_100 = f * (100.0 / d_ft) * vp
    return {
        "darcy_f": round(f, 6),
        "d_eq_in": round(deq_in, 4),
        "friction_inwg_per_100ft": round(dp_100, 5),
        "reynolds": round(re_num, 1),
        "status": "valid",
        "task_id": tid,
        "velocity_fpm": round(v_fpm, 2),
        "velocity_pressure_inwg": round(vp, 5),
    }


# --- 6. Manning Open-Channel Flow & Froude Regime ---
def _t_manning(raw: str) -> dict[str, Any]:
    tid = "std-hydrology-manning-open-channel"
    sp = _sloads(raw).get("manning_flow")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    b = _num(sp.get("bottom_width_m"), 0.0, 1e4)
    z = _num(sp.get("side_slope_z", 0.0), 0.0, 100.0)
    y = _num(sp.get("depth_m"), 0.0, 1e3, True)
    S = _num(sp.get("slope_m_per_m"), 0.0, 1.0, True)
    n = _num(sp.get("manning_n"), 0.005, 0.5)
    if any(x is None for x in (b, z, y, S, n)) or (b == 0.0 and z == 0.0):
        return _err(tid, "invalid", "BAD_CHANNEL_SPEC")
    area = (b + z * y) * y  # type: ignore[operator]
    wp = b + 2.0 * y * math.sqrt(1.0 + z * z)  # type: ignore[operator]
    rh = area / wp
    top_w = b + 2.0 * z * y  # type: ignore[operator]
    dh = area / top_w
    vel = (1.0 / n) * (rh ** (2.0 / 3.0)) * math.sqrt(S)  # type: ignore[operator,arg-type]
    q = area * vel
    fr = vel / math.sqrt(_G0 * dh)
    regime = "subcritical" if fr < 1.0 - 1e-9 else ("supercritical" if fr > 1.0 + 1e-9 else "critical")
    return {
        "area_m2": round(area, 6),
        "discharge_m3_s": round(q, 6),
        "froude": round(fr, 6),
        "hydraulic_radius_m": round(rh, 6),
        "regime": regime,
        "status": "valid",
        "task_id": tid,
        "velocity_m_s": round(vel, 6),
        "wetted_perimeter_m": round(wp, 6),
    }


# --- 7. Audio EQ Cookbook Bilinear IIR Biquad Coefficients ---
def _t_biquad(raw: str) -> dict[str, Any]:
    tid = "std-iir-biquad-bilinear-coeffs"
    sp = _sloads(raw).get("iir_biquad")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    ftype = sp.get("filter_type")
    fs = _num(sp.get("fs_hz"), 10.0, 1e8)
    fc = _num(sp.get("fc_hz"), 0.0, 1e8, True)
    q = _num(sp.get("q"), 0.05, 100.0)
    if ftype not in ("lowpass", "highpass", "bandpass", "notch") or any(x is None for x in (fs, fc, q)) or not (fc < 0.5 * fs):  # type: ignore[operator]
        return _err(tid, "invalid", "BAD_BIQUAD_SPEC")
    w0 = 2.0 * math.pi * fc / fs  # type: ignore[operator]
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)  # type: ignore[operator]
    if ftype == "lowpass":
        b0, b1, b2 = (1.0 - cw) / 2.0, 1.0 - cw, (1.0 - cw) / 2.0
    elif ftype == "highpass":
        b0, b1, b2 = (1.0 + cw) / 2.0, -(1.0 + cw), (1.0 + cw) / 2.0
    elif ftype == "bandpass":
        b0, b1, b2 = alpha, 0.0, -alpha
    else:
        b0, b1, b2 = 1.0, -2.0 * cw, 1.0
    a0, a1, a2 = 1.0 + alpha, -2.0 * cw, 1.0 - alpha
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    disc = a1 * a1 - 4.0 * a2
    if disc >= 0.0:
        r1 = abs((-a1 + math.sqrt(disc)) / 2.0)
        r2 = abs((-a1 - math.sqrt(disc)) / 2.0)
        max_r = max(r1, r2)
    else:
        max_r = math.sqrt(a2)
    stable = (abs(a2) < 1.0) and (1.0 + a1 + a2 > 0.0) and (1.0 - a1 + a2 > 0.0)
    dc_gain = (b0 + b1 + b2) / (1.0 + a1 + a2)
    nyq_gain = (b0 - b1 + b2) / (1.0 - a1 + a2)
    return {
        "coeffs": [round(b0, 6), round(b1, 6), round(b2, 6), round(a1, 6), round(a2, 6)],
        "dc_gain": round(dc_gain, 6),
        "filter_type": ftype,
        "max_pole_radius": round(max_r, 6),
        "nyquist_gain": round(nyq_gain, 6),
        "stable": stable,
        "status": "valid",
        "task_id": tid,
    }


# --- 8. ISO GUM Measurement Uncertainty ---
def _t_gum(raw: str) -> dict[str, Any]:
    tid = "std-measurement-uncertainty-gum"
    sp = _sloads(raw).get("gum_uncert")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    samps = sp.get("type_a_samples", [])
    tb_list = sp.get("type_b_components", [])
    sens_a = _num(sp.get("type_a_sensitivity", 1.0), -1e9, 1e9)
    kfac = _num(sp.get("k_factor", 2.0), 0.1, 10.0)
    if not isinstance(samps, list) or not isinstance(tb_list, list) or sens_a is None or kfac is None:
        return _err(tid, "invalid", "BAD_GUM_SPEC")
    if len(samps) == 0 and len(tb_list) == 0:
        return _err(tid, "needs_more_data", "NO_UNCERTAINTY_SOURCES")
    if len(samps) == 1:
        return _err(tid, "needs_more_data", "NEED_2_SAMPLES")
    if len(samps) > 2000 or len(tb_list) > 128:
        return _err(tid, "invalid", "BAD_GUM_SPEC")
    u_a = 0.0
    if samps:
        xs = [_num(v) for v in samps]
        if any(v is None for v in xs):
            return _err(tid, "invalid", "BAD_SAMPLE")
        xf: list[float] = xs  # type: ignore[assignment]
        mean = sum(xf) / len(xf)
        s = math.sqrt(sum((v - mean) ** 2 for v in xf) / (len(xf) - 1))
        u_a = s / math.sqrt(len(xf))
    var_b = 0.0
    for comp in tb_list:
        if not isinstance(comp, dict):
            return _err(tid, "invalid", "BAD_TYPE_B")
        hw = _num(comp.get("half_width"), 0.0, 1e12)
        dist = comp.get("dist")
        c_i = _num(comp.get("sensitivity", 1.0), -1e9, 1e9)
        if hw is None or c_i is None or dist not in ("rectangular", "triangular", "normal"):
            return _err(tid, "invalid", "BAD_TYPE_B")
        if dist == "rectangular":
            div = math.sqrt(3.0)
        elif dist == "triangular":
            div = math.sqrt(6.0)
        else:
            div = _num(comp.get("divisor", 2.0), 0.1, 10.0)
            if div is None:
                return _err(tid, "invalid", "BAD_TYPE_B")
        u_i = hw / div
        var_b += (c_i * u_i) ** 2
    u_c = math.sqrt((sens_a * u_a) ** 2 + var_b)
    return {
        "combined_u_c": round(u_c, 6),
        "expanded_u": round(kfac * u_c, 6),
        "k_factor": kfac,
        "status": "valid",
        "task_id": tid,
        "type_a_u": round(u_a, 6),
        "type_b_u": round(math.sqrt(var_b), 6),
    }


# --- 9. SPC Xbar-R Control Limits, Cp/Cpk/Pp/Ppk & Western Electric Rules 1-4 ---
def _t_spc(raw: str) -> dict[str, Any]:
    tid = "std-spc-xbar-r-cpk-process-cap"
    sp = _sloads(raw).get("spc_xbar_r")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    sgs = sp.get("subgroups")
    lsl = _num(sp.get("lsl"))
    usl = _num(sp.get("usl"))
    if isinstance(sgs, list) and len(sgs) < 2:
        return _err(tid, "needs_more_data", "NEED_2_SUBGROUPS")
    if not isinstance(sgs, list) or len(sgs) > 500 or lsl is None or usl is None or not (lsl < usl):
        return _err(tid, "invalid", "BAD_SPC_SPEC")
    if not isinstance(sgs[0], list):
        return _err(tid, "invalid", "BAD_SPC_SPEC")
    n = len(sgs[0])
    if n not in _SPC_CONST:
        return _err(tid, "invalid", "BAD_SUBGROUP_SIZE")
    means: list[float] = []
    ranges: list[float] = []
    all_vals: list[float] = []
    for g in sgs:
        if not isinstance(g, list) or len(g) != n:
            return _err(tid, "invalid", "UNEQUAL_SUBGROUP_SIZE")
        vals = [_num(v) for v in g]
        if any(v is None for v in vals):
            return _err(tid, "invalid", "BAD_SPC_VALUE")
        vf: list[float] = vals  # type: ignore[assignment]
        means.append(sum(vf) / n)
        ranges.append(max(vf) - min(vf))
        all_vals.extend(vf)
    d2, a2, d3, d4 = _SPC_CONST[n]
    xbar_bar = sum(means) / len(means)
    r_bar = sum(ranges) / len(ranges)
    if r_bar <= 1e-12:
        return _err(tid, "invalid", "ZERO_WITHIN_VARIATION")
    sig_w = r_bar / d2
    sig_o = math.sqrt(sum((v - xbar_bar) ** 2 for v in all_vals) / (len(all_vals) - 1))
    if sig_o <= 1e-12:
        return _err(tid, "invalid", "ZERO_WITHIN_VARIATION")
    cp = (usl - lsl) / (6.0 * sig_w)
    cpk = min((usl - xbar_bar) / (3.0 * sig_w), (xbar_bar - lsl) / (3.0 * sig_w))
    pp = (usl - lsl) / (6.0 * sig_o)
    ppk = min((usl - xbar_bar) / (3.0 * sig_o), (xbar_bar - lsl) / (3.0 * sig_o))
    sx = sig_w / math.sqrt(n)
    we_r1 = [i for i, m in enumerate(means) if abs(m - xbar_bar) > 3.0 * sx]
    we_r2 = [
        i for i in range(2, len(means))
        if sum(1 for m in means[i - 2 : i + 1] if m > xbar_bar + 2.0 * sx) >= 2
        or sum(1 for m in means[i - 2 : i + 1] if m < xbar_bar - 2.0 * sx) >= 2
    ]
    we_r3 = [
        i for i in range(4, len(means))
        if sum(1 for m in means[i - 4 : i + 1] if m > xbar_bar + sx) >= 4
        or sum(1 for m in means[i - 4 : i + 1] if m < xbar_bar - sx) >= 4
    ]
    we_r4 = [
        i for i in range(7, len(means))
        if all(m > xbar_bar for m in means[i - 7 : i + 1])
        or all(m < xbar_bar for m in means[i - 7 : i + 1])
    ]
    return {
        "cp": round(cp, 4),
        "cpk": round(cpk, 4),
        "pp": round(pp, 4),
        "ppk": round(ppk, 4),
        "r_bar": round(r_bar, 6),
        "r_lcl": round(d3 * r_bar, 6),
        "r_ucl": round(d4 * r_bar, 6),
        "sigma_overall": round(sig_o, 6),
        "sigma_within": round(sig_w, 6),
        "status": "valid",
        "task_id": tid,
        "we_violations": {"rule1": we_r1, "rule2": we_r2, "rule3": we_r3, "rule4": we_r4},
        "xbar_bar": round(xbar_bar, 6),
        "xbar_lcl": round(xbar_bar - a2 * r_bar, 6),
        "xbar_ucl": round(xbar_bar + a2 * r_bar, 6),
    }


# --- 10. Op-Amp Ideal Gain, CMRR Error & Resistor Tolerance Interval ---
def _t_opamp(raw: str) -> dict[str, Any]:
    tid = "std-opamp-gain-noise-stability"
    sp = _sloads(raw).get("opamp_calc")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    topo = sp.get("topology")
    r1 = _num(sp.get("r1_ohm"), 0.0, 1e12, True)
    r2 = _num(sp.get("r2_ohm"), 0.0, 1e12, True)
    tol_pct = _num(sp.get("tol_pct"), 0.0, 20.0, True)
    cmrr_db = _num(sp.get("cmrr_db", 80.0), 0.0, 200.0)
    if topo not in ("noninverting", "inverting") or any(x is None for x in (r1, r2, tol_pct, cmrr_db)):
        return _err(tid, "invalid", "BAD_OPAMP_SPEC")
    t = tol_pct / 100.0  # type: ignore[operator]
    r1_lo, r1_hi = r1 * (1.0 - t), r1 * (1.0 + t)  # type: ignore[operator]
    r2_lo, r2_hi = r2 * (1.0 - t), r2 * (1.0 + t)  # type: ignore[operator]
    if topo == "noninverting":
        g_nom = 1.0 + r2 / r1  # type: ignore[operator]
        g_lo = 1.0 + r2_lo / r1_hi
        g_hi = 1.0 + r2_hi / r1_lo
        z_in: float | str = "high_z"
    else:
        g_nom = -r2 / r1  # type: ignore[operator]
        g_lo = -r2_hi / r1_lo
        g_hi = -r2_lo / r1_hi
        z_in = round(r1, 4)  # type: ignore[arg-type]
    cmrr_err = 10.0 ** (-cmrr_db / 20.0)  # type: ignore[operator]
    return {
        "cmrr_diff_error": round(cmrr_err, 8),
        "gain_max": round(g_hi, 6),
        "gain_min": round(g_lo, 6),
        "ideal_gain": round(g_nom, 6),
        "input_impedance_ohm": z_in,
        "status": "valid",
        "task_id": tid,
        "topology": topo,
    }


# --- 11. Snell / Fresnel / Thin-Lens Optics ---
def _t_optics(raw: str) -> dict[str, Any]:
    tid = "std-optics-snell-fresnel-thinlens"
    sp = _sloads(raw).get("optics_calc")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    mode = sp.get("mode")
    if mode == "refraction":
        n1 = _num(sp.get("n1"), 1.0, 5.0)
        n2 = _num(sp.get("n2"), 1.0, 5.0)
        ti_deg = _num(sp.get("theta_i_deg"), 0.0, 89.999)
        if any(x is None for x in (n1, n2, ti_deg)):
            return _err(tid, "invalid", "BAD_OPTICS_SPEC")
        ti = math.radians(ti_deg)  # type: ignore[arg-type]
        sin_t = (n1 / n2) * math.sin(ti)  # type: ignore[operator]
        crit = round(math.degrees(math.asin(n2 / n1)), 4) if n1 > n2 else None  # type: ignore[operator]
        if sin_t >= 1.0:
            return {
                "critical_angle_deg": crit,
                "mode": mode,
                "r_p": 1.0,
                "r_s": 1.0,
                "r_unpol": 1.0,
                "status": "valid",
                "t_unpol": 0.0,
                "task_id": tid,
                "theta_t_deg": None,
                "tir": True,
            }
        tt = math.asin(sin_t)
        ci, ct = math.cos(ti), math.cos(tt)
        rs = ((n1 * ci - n2 * ct) / (n1 * ci + n2 * ct)) ** 2  # type: ignore[operator]
        rp = ((n1 * ct - n2 * ci) / (n1 * ct + n2 * ci)) ** 2  # type: ignore[operator]
        ru = 0.5 * (rs + rp)
        return {
            "critical_angle_deg": crit,
            "mode": mode,
            "r_p": round(rp, 6),
            "r_s": round(rs, 6),
            "r_unpol": round(ru, 6),
            "status": "valid",
            "t_unpol": round(1.0 - ru, 6),
            "task_id": tid,
            "theta_t_deg": round(math.degrees(tt), 4),
            "tir": False,
        }
    if mode == "thin_lens":
        f = _num(sp.get("focal_m"), -1e4, 1e4)
        do = _num(sp.get("object_m"), 0.0, 1e4, True)
        if f is None or do is None or abs(f) < 1e-9 or abs(do - f) < 1e-9:
            return _err(tid, "invalid", "BAD_OPTICS_SPEC")
        di = 1.0 / (1.0 / f - 1.0 / do)
        mag = -di / do
        return {
            "image_m": round(di, 6),
            "image_type": "real" if di > 0.0 else "virtual",
            "magnification": round(mag, 6),
            "mode": mode,
            "status": "valid",
            "task_id": tid,
        }
    return _err(tid, "invalid", "BAD_OPTICS_SPEC")


# --- 12. Pharmacokinetic Linear-Up / Log-Down AUC & Half-Life ---
def _t_pk(raw: str) -> dict[str, Any]:
    tid = "std-pharmacokinetic-auc-half-life"
    sp = _sloads(raw).get("pk_auc")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    pts = sp.get("points")
    n_term = _int(sp.get("terminal_points", 3), 2, 10)
    if isinstance(pts, list) and len(pts) < 4:
        return _err(tid, "needs_more_data", "NEED_4_POINTS")
    if not isinstance(pts, list) or len(pts) > 500 or n_term is None:
        return _err(tid, "invalid", "BAD_PK_SPEC")
    ts: list[float] = []
    cs: list[float] = []
    for p in pts:
        if not isinstance(p, dict):
            return _err(tid, "invalid", "BAD_PK_POINT")
        t = _num(p.get("t_hr"), 0.0, 1e5)
        c = _num(p.get("conc"), 0.0, 1e9)
        if t is None or c is None or (ts and t <= ts[-1]):
            return _err(tid, "invalid", "BAD_PK_POINT")
        ts.append(t)
        cs.append(c)
    cmax = max(cs)
    if cmax <= 0.0:
        return _err(tid, "invalid", "ZERO_CONCENTRATION")
    tmax = ts[cs.index(cmax)]
    auc_t = 0.0
    for i in range(len(ts) - 1):
        dt = ts[i + 1] - ts[i]
        c1, c2 = cs[i], cs[i + 1]
        if c2 < c1 and c2 > 0.0:
            auc_t += (c1 - c2) * dt / math.log(c1 / c2)
        else:
            auc_t += 0.5 * (c1 + c2) * dt
    pos_pts = [(t, c) for t, c in zip(ts, cs) if c > 0.0]
    if len(pos_pts) < n_term:
        return _err(tid, "needs_more_data", "INSUFFICIENT_TERMINAL_POINTS")
    term = pos_pts[-n_term:]
    tx = [t for t, _ in term]
    ly = [math.log(c) for _, c in term]
    mx = sum(tx) / len(tx)
    my = sum(ly) / len(ly)
    sxx = sum((x - mx) ** 2 for x in tx)
    sxy = sum((x - mx) * (y - my) for x, y in zip(tx, ly))
    slope = sxy / sxx
    if slope >= -1e-12:
        return _err(tid, "invalid", "NON_DECAYING_TERMINAL")
    kel = -slope
    thalf = math.log(2.0) / kel
    c_last = term[-1][1]
    auc_inf = auc_t + (c_last / kel)
    return {
        "auc_0_inf": round(auc_inf, 4),
        "auc_0_t": round(auc_t, 4),
        "cmax": round(cmax, 4),
        "half_life_hr": round(thalf, 4),
        "k_el_per_hr": round(kel, 6),
        "status": "valid",
        "task_id": tid,
        "tmax_hr": round(tmax, 4),
    }


# --- 13. Photometry (Lumen, Steradian, Candela, Lux, Foot-Candle, Luminance) ---
def _t_photometry(raw: str) -> dict[str, Any]:
    tid = "std-photometry-lux-lumen-candela"
    sp = _sloads(raw).get("photometry")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    lm = _num(sp.get("lumens"), 0.0, 1e12, True)
    beam = _num(sp.get("beam_angle_deg"), 0.0, 360.0, True)
    dist = _num(sp.get("distance_m"), 0.0, 1e6, True)
    refl = _num(sp.get("reflectance", 0.5), 0.0, 1.0)
    if any(x is None for x in (lm, beam, dist, refl)):
        return _err(tid, "invalid", "BAD_PHOTOMETRY_SPEC")
    sr = 2.0 * math.pi * (1.0 - math.cos(math.radians(beam) / 2.0))  # type: ignore[arg-type]
    cd = lm / sr  # type: ignore[operator]
    lux = cd / (dist * dist)  # type: ignore[operator]
    fc = lux / 10.763910416709722
    lum = (refl * lux) / math.pi  # type: ignore[operator]
    return {
        "candela": round(cd, 4),
        "diffuse_luminance_cd_m2": round(lum, 4),
        "illuminance_fc": round(fc, 4),
        "illuminance_lux": round(lux, 4),
        "solid_angle_sr": round(sr, 6),
        "status": "valid",
        "task_id": tid,
    }


# --- 14. FDA 21 CFR 101.9 Dietary Supplement IU <-> Metric ---
def _t_fda_iu(raw: str) -> dict[str, Any]:
    tid = "std-fda-dietary-supplement-iu-mcg"
    sp = _sloads(raw).get("fda_iu")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    nut = sp.get("nutrient")
    op = sp.get("op")
    val = _num(sp.get("value"), 0.0, 1e9)
    if nut not in _FDA_IU_FACTORS or op not in ("iu_to_metric", "metric_to_iu") or val is None:
        return _err(tid, "invalid", "BAD_FDA_SPEC")
    fac, unit = _FDA_IU_FACTORS[nut]
    if op == "iu_to_metric":
        return {"metric_unit": unit, "metric_value": round(val * fac, 6), "nutrient": nut, "op": op, "status": "valid", "task_id": tid}
    return {"iu_value": round(val / fac, 4), "metric_unit": unit, "nutrient": nut, "op": op, "status": "valid", "task_id": tid}


# --- 15. WGS84 Vincenty Direct & Inverse Geodesic ---
def _vincenty_inverse(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple[float, float, float] | None:
    if abs(lat1 - lat2) < 1e-12 and abs(math.remainder(lon1 - lon2, 360.0)) < 1e-12:
        return 0.0, 0.0, 0.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    L = math.radians(math.remainder(lon2 - lon1, 360.0))
    u1 = math.atan((1.0 - _WGS84_F) * math.tan(phi1))
    u2 = math.atan((1.0 - _WGS84_F) * math.tan(phi2))
    su1, cu1 = math.sin(u1), math.cos(u1)
    su2, cu2 = math.sin(u2), math.cos(u2)
    lam = L
    for _ in range(200):
        sl, cl = math.sin(lam), math.cos(lam)
        sin_sig = math.hypot(cu2 * sl, cu1 * su2 - su1 * cu2 * cl)
        if sin_sig == 0.0:
            return 0.0, 0.0, 0.0
        cos_sig = su1 * su2 + cu1 * cu2 * cl
        sig = math.atan2(sin_sig, cos_sig)
        sin_a = cu1 * cu2 * sl / sin_sig
        cos2_a = 1.0 - sin_a * sin_a
        cos_2sm = (cos_sig - 2.0 * su1 * su2 / cos2_a) if cos2_a > 1e-15 else 0.0
        C = (_WGS84_F / 16.0) * cos2_a * (4.0 + _WGS84_F * (4.0 - 3.0 * cos2_a))
        lam_next = L + (1.0 - C) * _WGS84_F * sin_a * (sig + C * sin_sig * (cos_2sm + C * cos_sig * (-1.0 + 2.0 * cos_2sm * cos_2sm)))
        if abs(lam_next - lam) < 1e-12:
            lam = lam_next
            break
        lam = lam_next
    else:
        return None
    u2_sq = cos2_a * (_WGS84_A * _WGS84_A - _WGS84_B * _WGS84_B) / (_WGS84_B * _WGS84_B)
    A = 1.0 + (u2_sq / 16384.0) * (4096.0 + u2_sq * (-768.0 + u2_sq * (320.0 - 175.0 * u2_sq)))
    B = (u2_sq / 1024.0) * (256.0 + u2_sq * (-128.0 + u2_sq * (74.0 - 47.0 * u2_sq)))
    dsig = B * sin_sig * (cos_2sm + 0.25 * B * (cos_sig * (-1.0 + 2.0 * cos_2sm * cos_2sm) - (B / 6.0) * cos_2sm * (-3.0 + 4.0 * sin_sig * sin_sig) * (-3.0 + 4.0 * cos_2sm * cos_2sm)))
    s = _WGS84_B * A * (sig - dsig)
    az1 = math.degrees(math.atan2(cu2 * math.sin(lam), cu1 * su2 - su1 * cu2 * math.cos(lam))) % 360.0
    az2 = (math.degrees(math.atan2(cu1 * math.sin(lam), -su1 * cu2 + cu1 * su2 * math.cos(lam))) + 180.0) % 360.0
    return s, az1, az2


def _vincenty_direct(lat1: float, lon1: float, az1_deg: float, s: float) -> tuple[float, float, float]:
    phi1, lam1, a1 = math.radians(lat1), math.radians(lon1), math.radians(az1_deg)
    u1 = math.atan((1.0 - _WGS84_F) * math.tan(phi1))
    su1, cu1 = math.sin(u1), math.cos(u1)
    sa1, ca1 = math.sin(a1), math.cos(a1)
    sig1 = math.atan2(math.tan(u1), ca1)
    sin_a = cu1 * sa1
    cos2_a = 1.0 - sin_a * sin_a
    u2_sq = cos2_a * (_WGS84_A * _WGS84_A - _WGS84_B * _WGS84_B) / (_WGS84_B * _WGS84_B)
    A = 1.0 + (u2_sq / 16384.0) * (4096.0 + u2_sq * (-768.0 + u2_sq * (320.0 - 175.0 * u2_sq)))
    B = (u2_sq / 1024.0) * (256.0 + u2_sq * (-128.0 + u2_sq * (74.0 - 47.0 * u2_sq)))
    sig = s / (_WGS84_B * A)
    for _ in range(100):
        cos_2sm = math.cos(2.0 * sig1 + sig)
        ss, cs = math.sin(sig), math.cos(sig)
        dsig = B * ss * (cos_2sm + 0.25 * B * (cs * (-1.0 + 2.0 * cos_2sm * cos_2sm) - (B / 6.0) * cos_2sm * (-3.0 + 4.0 * ss * ss) * (-3.0 + 4.0 * cos_2sm * cos_2sm)))
        sig_next = s / (_WGS84_B * A) + dsig
        if abs(sig_next - sig) < 1e-12:
            sig = sig_next
            break
        sig = sig_next
    ss, cs = math.sin(sig), math.cos(sig)
    cos_2sm = math.cos(2.0 * sig1 + sig)
    lat2 = math.atan2(su1 * cs + cu1 * ss * ca1, (1.0 - _WGS84_F) * math.hypot(sin_a, su1 * ss - cu1 * cs * ca1))
    lam = math.atan2(ss * sa1, cu1 * cs - su1 * ss * ca1)
    C = (_WGS84_F / 16.0) * cos2_a * (4.0 + _WGS84_F * (4.0 - 3.0 * cos2_a))
    L = lam - (1.0 - C) * _WGS84_F * sin_a * (sig + C * ss * (cos_2sm + C * cs * (-1.0 + 2.0 * cos_2sm * cos_2sm)))
    lon2 = math.remainder(math.degrees(lam1 + L), 360.0)
    if lon2 == -180.0:
        lon2 = 180.0
    back_az = (math.degrees(math.atan2(sin_a, -su1 * ss + cu1 * cs * ca1)) + 180.0) % 360.0
    return math.degrees(lat2), lon2, back_az


def _t_vincenty(raw: str) -> dict[str, Any]:
    tid = "std-geodesic-vincenty-dist-az"
    sp = _sloads(raw).get("vincenty_geo")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    op = sp.get("op")
    lat1 = _num(sp.get("lat1"), -90.0, 90.0)
    lon1 = _num(sp.get("lon1"), -180.0, 180.0)
    if op == "inverse":
        lat2 = _num(sp.get("lat2"), -90.0, 90.0)
        lon2 = _num(sp.get("lon2"), -180.0, 180.0)
        if any(x is None for x in (lat1, lon1, lat2, lon2)):
            return _err(tid, "invalid", "BAD_VINCENTY_SPEC")
        res = _vincenty_inverse(lat1, lon1, lat2, lon2)  # type: ignore[arg-type]
        if res is None:
            return _err(tid, "invalid", "ANTIPODAL_NO_CONVERGENCE")
        s, az1, az2 = res
        return {"back_azimuth_deg": round(az2, 4), "distance_m": round(s, 3), "forward_azimuth_deg": round(az1, 4), "op": op, "status": "valid", "task_id": tid}
    if op == "direct":
        az1 = _num(sp.get("azimuth_deg"), -360.0, 360.0)
        dist = _num(sp.get("distance_m"), 0.0, 1.99e7)
        if any(x is None for x in (lat1, lon1, az1, dist)):
            return _err(tid, "invalid", "BAD_VINCENTY_SPEC")
        lat2, lon2, baz = _vincenty_direct(lat1, lon1, az1, dist)  # type: ignore[arg-type]
        return {"back_azimuth_deg": round(baz, 4), "lat2": round(lat2, 6), "lon2": round(lon2, 6), "op": op, "status": "valid", "task_id": tid}
    return _err(tid, "invalid", "BAD_VINCENTY_SPEC")


# --- 16. GeoJSON Spatial Index BBox & Antimeridian Audit ---
def _extract_coords(geom: Any) -> tuple[list[tuple[float, float]], bool] | None:
    if not isinstance(geom, dict):
        return None
    gt = geom.get("type")
    coords = geom.get("coordinates")
    pts: list[tuple[float, float]] = []
    crosses = False

    def _check_pt(p: Any) -> tuple[float, float] | None:
        if not isinstance(p, list) or len(p) < 2:
            return None
        lo, la = _num(p[0], -180.0, 180.0), _num(p[1], -90.0, 90.0)
        return (lo, la) if lo is not None and la is not None else None

    def _scan_seq(seq: Any) -> bool:
        nonlocal crosses
        if not isinstance(seq, list) or not seq:
            return False
        prev = None
        for item in seq:
            pt = _check_pt(item)
            if pt is None:
                return False
            if prev is not None and abs(pt[0] - prev[0]) > 180.0:
                crosses = True
            pts.append(pt)
            prev = pt
        return True

    if gt == "Point":
        pt = _check_pt(coords)
        if pt is None:
            return None
        pts.append(pt)
    elif gt in ("MultiPoint", "LineString"):
        if not _scan_seq(coords):
            return None
    elif gt in ("MultiLineString", "Polygon"):
        if not isinstance(coords, list) or not coords or not all(_scan_seq(r) for r in coords):
            return None
    elif gt == "MultiPolygon":
        if not isinstance(coords, list) or not coords:
            return None
        for poly in coords:
            if not isinstance(poly, list) or not poly or not all(_scan_seq(r) for r in poly):
                return None
    else:
        return None
    return pts, crosses


def _t_geojson_bbox(raw: str) -> dict[str, Any]:
    tid = "std-geojson-spatial-index-bbox"
    sp = _sloads(raw).get("geojson_bbox")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict) or sp.get("type") != "FeatureCollection":
        return _err(tid, "invalid", "BAD_GEOJSON_SPEC")
    feats = sp.get("features")
    if isinstance(feats, list) and not feats:
        return _err(tid, "needs_more_data", "EMPTY_FEATURES")
    if not isinstance(feats, list) or len(feats) > 500:
        return _err(tid, "invalid", "BAD_GEOJSON_SPEC")
    all_pts: list[tuple[float, float]] = []
    out_feats = []
    stale_cnt = 0
    anti_cnt = 0
    for idx, f in enumerate(feats):
        if not isinstance(f, dict) or f.get("type") != "Feature":
            return _err(tid, "invalid", "BAD_FEATURE")
        ext = _extract_coords(f.get("geometry"))
        if ext is None:
            return _err(tid, "invalid", "BAD_GEOMETRY")
        pts, cross = ext
        all_pts.extend(pts)
        bbox = [
            round(min(p[0] for p in pts), 6),
            round(min(p[1] for p in pts), 6),
            round(max(p[0] for p in pts), 6),
            round(max(p[1] for p in pts), 6),
        ]
        decl = f.get("bbox")
        stale = False
        if decl is not None:
            if not isinstance(decl, list) or len(decl) != 4 or any(_num(x) is None for x in decl):
                return _err(tid, "invalid", "BAD_BBOX")
            stale = any(abs(float(a) - b) > 1e-6 for a, b in zip(decl, bbox))
        if stale:
            stale_cnt += 1
        if cross:
            anti_cnt += 1
        out_feats.append({"antimeridian_crossing": cross, "bbox": bbox, "id": f.get("id", idx), "stale_bbox": stale})
    coll_bbox = [
        round(min(p[0] for p in all_pts), 6),
        round(min(p[1] for p in all_pts), 6),
        round(max(p[0] for p in all_pts), 6),
        round(max(p[1] for p in all_pts), 6),
    ]
    return {
        "antimeridian_count": anti_cnt,
        "collection_bbox": coll_bbox,
        "features": out_feats,
        "stale_count": stale_cnt,
        "status": "valid",
        "task_id": tid,
    }


DISPATCH = {
    "std-enu-local-tangent-transform": _t_enu,
    "std-gdt-true-position-bonus": _t_gdt,
    "std-hardy-weinberg-chi-square": _t_hwe,
    "std-heat-exchanger-lmtd-ntu": _t_hx,
    "std-hvac-duct-friction-ashrae": _t_hvac,
    "std-hydrology-manning-open-channel": _t_manning,
    "std-iir-biquad-bilinear-coeffs": _t_biquad,
    "std-measurement-uncertainty-gum": _t_gum,
    "std-spc-xbar-r-cpk-process-cap": _t_spc,
    "std-opamp-gain-noise-stability": _t_opamp,
    "std-optics-snell-fresnel-thinlens": _t_optics,
    "std-pharmacokinetic-auc-half-life": _t_pk,
    "std-photometry-lux-lumen-candela": _t_photometry,
    "std-fda-dietary-supplement-iu-mcg": _t_fda_iu,
    "std-geodesic-vincenty-dist-az": _t_vincenty,
    "std-geojson-spatial-index-bbox": _t_geojson_bbox,
}


def _detect(body: str) -> str | None:
    try:
        obj = _sloads(body)
    except ValueError:
        return None
    if not isinstance(obj, dict) or len(obj) != 1:
        return None
    return KEY_TO_TASK.get(next(iter(obj)))


def _parse_json_request(text: str) -> tuple[str | None, str | None, str | None]:
    invalid = (None, None, "FIX: return only task_id and the complete input object.")
    try:
        obj = _sloads(text)
        if not isinstance(obj, dict) or set(obj) != {"task_id", "input"}:
            return invalid
        task = obj["task_id"]
        if not isinstance(task, str) or task not in TASK_SET or not isinstance(obj["input"], dict):
            return invalid
        decoder = json.JSONDecoder(parse_float=Decimal, parse_constant=_deny, object_pairs_hook=_nd)
        pos = text.index("{") + 1
        for _ in range(2):
            key, end = decoder.raw_decode(text, text.index('"', pos))
            start = text.index(":", end) + 1
            while text[start].isspace():
                start += 1
            _, pos = decoder.raw_decode(text, start)
            if key == "input":
                return task, text[start:pos], None
    except (ValueError, ArithmeticError, RecursionError):
        return invalid
    return invalid


def render(text: str) -> str:
    tid, body, err = _parse_json_request(text)
    if err is not None or tid is None or body is None:
        raise ValueError(err or "FIX: bad request")
    det = _detect(body)
    if det is None:
        raise ValueError("FIX: expected one JSON object with one unambiguous task key.")
    if det != tid:
        raise ValueError(f"FIX: input matches task {det!r}, not {tid!r}. Set task_id to {det!r}.")
    return json.dumps(DISPATCH[tid](body), sort_keys=True, ensure_ascii=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(Path(args.input).read_text(encoding="utf-8")))
        return 0
    except ValueError as exc:
        print(str(exc))
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
