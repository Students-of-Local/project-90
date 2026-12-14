#!/usr/bin/env python3
"""Deterministic renderer for Suite 27 (8 engineering and geodesy calculations)."""
from __future__ import annotations

import argparse
from fractions import Fraction
from decimal import Decimal
import json
import math
from pathlib import Path
from typing import Any

TASKS = (
    "std-enu-local-tangent-transform",
    "std-gdt-true-position-bonus",
    "std-heat-exchanger-lmtd-ntu",
    "std-hydrology-manning-open-channel",
    "std-measurement-uncertainty-gum",
    "std-opamp-gain-noise-stability",
    "std-photometry-lux-lumen-candela",
    "std-geodesic-vincenty-dist-az",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "enu_transform": "std-enu-local-tangent-transform",
    "gdt_pos": "std-gdt-true-position-bonus",
    "hx_lmtd": "std-heat-exchanger-lmtd-ntu",
    "manning_flow": "std-hydrology-manning-open-channel",
    "gum_uncert": "std-measurement-uncertainty-gum",
    "opamp_calc": "std-opamp-gain-noise-stability",
    "photometry": "std-photometry-lux-lumen-candela",
    "vincenty_geo": "std-geodesic-vincenty-dist-az",
}

_WGS84_A = 6378137.0
_WGS84_F = 1.0 / 298.257223563
_WGS84_B = _WGS84_A * (1.0 - _WGS84_F)
_WGS84_E2 = 2.0 * _WGS84_F - _WGS84_F * _WGS84_F
_G0 = 9.80665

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
    if type(v) not in (int, float) or abs(v) > 1e15 or 0 < abs(v) < 1e-12:
        return None
    f = float(v)
    if not math.isfinite(f) or abs(f) > 1e15:
        return None
    if lo is not None and (f <= lo if gt else f < lo):
        return None
    if hi is not None and f > hi:
        return None
    return f


# --- WGS84 ECEF Delta -> Local ENU Tangent Plane ---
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
    az = (math.degrees(math.atan2(e, n)) % 360.0) if horiz > max(1e-12, 4 * math.ulp(rng)) else 0.0
    return {
        "azimuth_deg": round(az, 4) % 360.0,
        "east_m": round(e, 4),
        "elevation_deg": round(elev, 4),
        "north_m": round(n, 4),
        "slant_range_m": round(rng, 4),
        "status": "valid",
        "task_id": tid,
        "up_m": round(u, 4),
    }


# --- GD&T True Position & MMC/LMC Bonus Tolerance ---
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
    in_size = lo_s <= meas <= hi_s  # type: ignore[operator]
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
    # Compare squared distances before rounding any displayed measurements.
    material = mmc if mod == "MMC" else lmc
    bonus_q = abs(Fraction(str(meas)) - Fraction(str(material))) if mod != "RFS" else Fraction(0)
    limit = Fraction(str(tol)) + bonus_q
    passed = 4 * (Fraction(str(dx)) ** 2 + Fraction(str(dy)) ** 2) <= limit ** 2
    allowed = float(limit)
    # Rationalize the difference near the boundary to preserve the sign.
    residual = limit ** 2 - 4 * (Fraction(str(dx)) ** 2 + Fraction(str(dy)) ** 2)
    margin = float(residual) / (allowed + tp) if allowed + tp else 0.0
    return {
        "allowed_tol": round(allowed, 6),
        "bonus_tol": round(bonus, 6),
        "margin": round(margin, 6) or margin,
        "passed": passed,
        "status": "valid",
        "task_id": tid,
        "true_position": round(tp, 6),
        "virtual_condition": vc,
    }


# --- Heat Exchanger LMTD, NTU & Effectiveness ---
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
    lmtd = dt1 if dt1 == dt2 else abs(dt1 - dt2) / math.log1p(abs(dt1 - dt2) / min(dt1, dt2))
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


# --- Manning Open-Channel Flow & Froude Regime ---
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


# --- ISO GUM Measurement Uncertainty ---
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
        xf = [v - xf[0] for v in xf]
        mean = math.fsum(xf) / len(xf)
        s = math.sqrt(math.fsum((v - mean) ** 2 for v in xf) / (len(xf) - 1))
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


# --- Op-Amp Ideal Gain, CMRR Error & Resistor Tolerance Interval ---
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


# --- Photometry (Lumen, Steradian, Candela, Lux, Foot-Candle, Luminance) ---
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
    sr = 4.0 * math.pi * math.sin(math.radians(beam) / 4.0) ** 2  # type: ignore[arg-type]
    cd = lm / sr  # type: ignore[operator]
    lux = cd / (dist * dist)  # type: ignore[operator]
    fc = lux / 10.763910416709722
    lum = (refl * lux) / math.pi  # type: ignore[operator]
    return {
        "candela": round(cd, 4),
        "diffuse_luminance_cd_m2": round(lum, 4),
        "illuminance_fc": round(fc, 4),
        "illuminance_lux": round(lux, 4),
        "solid_angle_sr": round(sr, 6) or sr,
        "status": "valid",
        "task_id": tid,
    }


# --- WGS84 Vincenty Direct & Inverse Geodesic ---
def _vincenty_inverse(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple[float, float, float] | None:
    if lat1 == lat2 and abs(lat1) == 90:
        return 0.0, 0.0, 0.0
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
        return {"back_azimuth_deg": round(az2, 4) % 360.0, "distance_m": round(s, 3), "forward_azimuth_deg": round(az1, 4) % 360.0, "op": op, "status": "valid", "task_id": tid}
    if op == "direct":
        az1 = _num(sp.get("azimuth_deg"), -360.0, 360.0)
        dist = _num(sp.get("distance_m"), 0.0, 1.99e7)
        if any(x is None for x in (lat1, lon1, az1, dist)):
            return _err(tid, "invalid", "BAD_VINCENTY_SPEC")
        lat2, lon2, baz = (lat1, lon1, 0.0) if dist == 0 else _vincenty_direct(lat1, lon1, az1, dist)  # type: ignore[arg-type]
        return {"back_azimuth_deg": round(baz, 4) % 360.0, "lat2": round(lat2, 6), "lon2": round(lon2, 6), "op": op, "status": "valid", "task_id": tid}
    return _err(tid, "invalid", "BAD_VINCENTY_SPEC")


DISPATCH = {
    "std-enu-local-tangent-transform": _t_enu,
    "std-gdt-true-position-bonus": _t_gdt,
    "std-heat-exchanger-lmtd-ntu": _t_hx,
    "std-hydrology-manning-open-channel": _t_manning,
    "std-measurement-uncertainty-gum": _t_gum,
    "std-opamp-gain-noise-stability": _t_opamp,
    "std-photometry-lux-lumen-candela": _t_photometry,
    "std-geodesic-vincenty-dist-az": _t_vincenty,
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
        raise ValueError("FIX: task_id must match the original top-level key.")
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
