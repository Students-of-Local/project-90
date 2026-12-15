#!/usr/bin/env python3
"""Deterministic renderer for Suite 21 (16 closed-form physics, aerospace, geodesy, forecasting & similarity tasks)."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TASKS = (
    "std-codata-2022-constants-calc",
    "std-elevation-pressure-baro-calc",
    "std-geohash-encode-decode-bbox",
    "std-heat-index-wind-chill-calc",
    "std-orbital-kepler-vis-viva-calc",
    "std-pcb-microstrip-impedance-calc",
    "std-ph-henderson-hasselbalch-calc",
    "std-radioactive-decay-activity-calc",
    "std-reliability-mtbf-weibull-calc",
    "std-rocket-tsiolkovsky-isp-calc",
    "std-si-ucum-dimensional-check",
    "std-surveying-traverse-compass-rule",
    "std-crs-epsg-axis-order-audit",
    "std-geofence-buffer-corridor-check",
    "std-exponential-smoothing-holt",
    "std-entity-jaro-winkler-match",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "codata_calc": "std-codata-2022-constants-calc",
    "baro_altitude": "std-elevation-pressure-baro-calc",
    "geohash_op": "std-geohash-encode-decode-bbox",
    "weather_thermal": "std-heat-index-wind-chill-calc",
    "orbital_kepler": "std-orbital-kepler-vis-viva-calc",
    "pcb_impedance": "std-pcb-microstrip-impedance-calc",
    "buffer_ph": "std-ph-henderson-hasselbalch-calc",
    "decay_activity": "std-radioactive-decay-activity-calc",
    "reliability_calc": "std-reliability-mtbf-weibull-calc",
    "rocket_stages": "std-rocket-tsiolkovsky-isp-calc",
    "ucum_dim": "std-si-ucum-dimensional-check",
    "survey_traverse": "std-surveying-traverse-compass-rule",
    "crs_audit": "std-crs-epsg-axis-order-audit",
    "corridor_check": "std-geofence-buffer-corridor-check",
    "holt_smooth": "std-exponential-smoothing-holt",
    "entity_similarity": "std-entity-jaro-winkler-match",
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


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_num(v: Any) -> bool:
    return type(v) in (int, float) and (v == 0 or 1e-50 <= abs(v) <= 1e50)


def _pos_num(v: Any) -> float | None:
    if not _is_num(v):
        return None
    f = float(v)
    return f if f > 0.0 else None


def _nonneg_num(v: Any) -> float | None:
    if not _is_num(v):
        return None
    f = float(v)
    return f if f >= 0.0 else None


def _sig(v: float, digits: int = 8) -> float:
    if v == 0.0:
        return 0.0
    return float(f"{v:.{digits}g}")


# --- 1. CODATA 2022 / 2019 SI constants ---
_C = 299792458.0
_H = 6.62607015e-34
_E = 1.602176634e-19
_KB = 1.380649e-23
_NA = 6.02214076e23
_G = 6.67430e-11
_EPS0 = 8.8541878188e-12
_R_GAS = _NA * _KB  # 8.31446261815324 exact product of 2019 SI definitions


def _t_codata(raw: str) -> dict[str, Any]:
    tid = "std-codata-2022-constants-calc"
    obj = _sloads(raw)
    spec = obj.get("codata_calc")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    mode = spec.get("mode")
    if mode == "photon":
        wl = spec.get("wavelength_m")
        freq = spec.get("frequency_hz")
        if (wl is None) == (freq is None):
            return _err(tid, "invalid", "SPECIFY_ONE_PHOTON_VAR")
        if wl is not None:
            w = _pos_num(wl)
            if w is None:
                return _err(tid, "invalid", "BAD_WAVELENGTH")
            f = _C / w
        else:
            f = _pos_num(freq)
            if f is None:
                return _err(tid, "invalid", "BAD_FREQUENCY")
            w = _C / f
        e_j = _H * f
        e_ev = e_j / _E
        return {
            "energy_ev": _sig(e_ev),
            "energy_j": _sig(e_j),
            "frequency_hz": _sig(f),
            "mode": "photon",
            "status": "valid",
            "task_id": tid,
            "wavelength_m": _sig(w),
        }
    if mode == "de_broglie":
        p_val = spec.get("momentum_kg_m_s")
        mass = spec.get("mass_kg")
        vel = spec.get("velocity_m_s")
        if p_val is not None:
            if mass is not None or vel is not None:
                return _err(tid, "invalid", "CONFLICTING_MOMENTUM")
            p = _pos_num(p_val)
            if p is None:
                return _err(tid, "invalid", "BAD_MOMENTUM")
        else:
            m = _pos_num(mass)
            v = _pos_num(vel)
            if m is None or v is None:
                return _err(tid, "invalid", "BAD_MASS_OR_VEL")
            if v >= _C:
                return _err(tid, "invalid", "SPEED_EXCEEDS_C")
            p = m * v
        wl = _H / p
        return {
            "de_broglie_wavelength_m": _sig(wl),
            "mode": "de_broglie",
            "momentum_kg_m_s": _sig(p),
            "status": "valid",
            "task_id": tid,
        }
    if mode == "ideal_gas":
        # PV = nRT: exactly 3 of (pressure_pa, volume_m3, moles, temperature_k) provided
        keys = ("pressure_pa", "volume_m3", "moles", "temperature_k")
        present = {k: spec.get(k) for k in keys if spec.get(k) is not None}
        if len(present) < 3:
            return _err(tid, "needs_more_data", "MISSING_GAS_VARS")
        if len(present) > 3:
            return _err(tid, "invalid", "OVERCONSTRAINED_GAS")
        vals: dict[str, float] = {}
        for k, v in present.items():
            pv = _pos_num(v)
            if pv is None:
                return _err(tid, "invalid", "NON_POSITIVE_GAS_VAR")
            vals[k] = pv
        if "pressure_pa" not in vals:
            vals["pressure_pa"] = vals["moles"] * _R_GAS * vals["temperature_k"] / vals["volume_m3"]
        elif "volume_m3" not in vals:
            vals["volume_m3"] = vals["moles"] * _R_GAS * vals["temperature_k"] / vals["pressure_pa"]
        elif "moles" not in vals:
            vals["moles"] = vals["pressure_pa"] * vals["volume_m3"] / (_R_GAS * vals["temperature_k"])
        else:
            vals["temperature_k"] = vals["pressure_pa"] * vals["volume_m3"] / (vals["moles"] * _R_GAS)
        return {
            "mode": "ideal_gas",
            "moles": _sig(vals["moles"]),
            "pressure_pa": _sig(vals["pressure_pa"]),
            "r_gas_j_mol_k": round(_R_GAS, 10),
            "status": "valid",
            "task_id": tid,
            "temperature_k": _sig(vals["temperature_k"]),
            "volume_m3": _sig(vals["volume_m3"]),
        }
    return _err(tid, "invalid", "BAD_CODATA_MODE")


def _dec(v: int | float) -> Decimal:
    return Decimal(v) if type(v) is int else Decimal(str(v))


def _dround(v: Decimal, places: int) -> float:
    q = Decimal(10) ** (-places)
    # quantize needs room for all integer digits, the scale and a possible carry.
    with localcontext() as ctx:
        ctx.prec = max(ctx.prec, v.adjusted() + places + 2)
        res = float(v.quantize(q, rounding=ROUND_HALF_EVEN))
    return 0.0 if res == 0.0 else res


def _d_pi() -> Decimal:
    return Decimal("3.14159265358979323846264338327950288419716939937510")


# --- 2. Elevation Pressure & Density Altitude ---
def _t_baro_alt(raw: str) -> dict[str, Any]:
    tid = "std-elevation-pressure-baro-calc"
    obj = _sloads(raw)
    spec = obj.get("baro_altitude")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    elev_ft = spec.get("field_elevation_ft")
    elev_m = spec.get("field_elevation_m")
    alt_inhg = spec.get("altimeter_inhg")
    alt_hpa = spec.get("altimeter_hpa")
    oat_c = spec.get("oat_c")
    if (elev_ft is None and elev_m is None) or (alt_inhg is None and alt_hpa is None) or oat_c is None:
        return _err(tid, "needs_more_data", "MISSING_BARO_FIELDS")
    if elev_ft is not None and elev_m is not None:
        return _err(tid, "invalid", "CONFLICTING_ELEV_UNITS")
    if alt_inhg is not None and alt_hpa is not None:
        return _err(tid, "invalid", "CONFLICTING_PRESSURE_UNITS")
    if not _is_num(oat_c) or float(oat_c) < -90.0 or float(oat_c) > 70.0:
        return _err(tid, "invalid", "BAD_OAT_C")
    with localcontext() as ctx:
        ctx.prec = 50
        oat = _dec(oat_c)
        ft_to_m = Decimal("0.3048")
        if elev_ft is not None:
            if not _is_num(elev_ft):
                return _err(tid, "invalid", "BAD_ELEVATION")
            ef = _dec(elev_ft)
        else:
            if not _is_num(elev_m):
                return _err(tid, "invalid", "BAD_ELEVATION")
            ef = _dec(elev_m) / ft_to_m
        if ef < Decimal("-1500") or ef > Decimal("30000"):
            return _err(tid, "invalid", "ELEVATION_OUT_OF_RANGE")
        if alt_inhg is not None:
            p_in_f = _pos_num(alt_inhg)
            if p_in_f is None or not (25.0 <= p_in_f <= 33.0):
                return _err(tid, "invalid", "BAD_ALTIMETER")
            p_in = _dec(alt_inhg)
        else:
            p_hp_f = _pos_num(alt_hpa)
            if p_hp_f is None or not (850.0 <= p_hp_f <= 1100.0):
                return _err(tid, "invalid", "BAD_ALTIMETER")
            p_in = _dec(alt_hpa) / Decimal("33.863886666667")

        pa_ft = ef + (Decimal("29.92") - p_in) * Decimal("1000")
        isa_c = max(Decimal("-56.5"), Decimal("15") - Decimal("1.98") * (pa_ft / Decimal("1000")))
        isa_dev_c = oat - isa_c
        da_ft = pa_ft + Decimal("118.8") * isa_dev_c
        return {
            "density_altitude_ft": _dround(da_ft, 2),
            "density_altitude_m": _dround(da_ft * ft_to_m, 2),
            "isa_deviation_c": _dround(isa_dev_c, 3),
            "isa_temp_c": _dround(isa_c, 3),
            "pressure_altitude_ft": _dround(pa_ft, 2),
            "pressure_altitude_m": _dround(pa_ft * ft_to_m, 2),
            "status": "valid",
            "task_id": tid,
        }


# --- 3. Geohash Encode/Decode/8 Neighbors ---
_GH_ALPHA = "0123456789bcdefghjkmnpqrstuvwxyz"
_GH_DEC = {c: i for i, c in enumerate(_GH_ALPHA)}


def _gh_encode(lat: float, lon: float, prec: int) -> str:
    lo_lat, hi_lat = -90.0, 90.0
    lo_lon, hi_lon = -180.0, 180.0
    is_lon = True
    bit = 0
    ch_val = 0
    out: list[str] = []
    while len(out) < prec:
        if is_lon:
            mid = 0.5 * (lo_lon + hi_lon)
            if lon >= mid:
                ch_val = (ch_val << 1) | 1
                lo_lon = mid
            else:
                ch_val <<= 1
                hi_lon = mid
        else:
            mid = 0.5 * (lo_lat + hi_lat)
            if lat >= mid:
                ch_val = (ch_val << 1) | 1
                lo_lat = mid
            else:
                ch_val <<= 1
                hi_lat = mid
        is_lon = not is_lon
        bit += 1
        if bit == 5:
            out.append(_GH_ALPHA[ch_val])
            bit = 0
            ch_val = 0
    return "".join(out)


def _gh_decode(gh: str) -> tuple[float, float, float, float]:
    lo_lat, hi_lat = -90.0, 90.0
    lo_lon, hi_lon = -180.0, 180.0
    is_lon = True
    for ch in gh:
        v = _GH_DEC[ch]
        for shift in (4, 3, 2, 1, 0):
            b = (v >> shift) & 1
            if is_lon:
                mid = 0.5 * (lo_lon + hi_lon)
                if b:
                    lo_lon = mid
                else:
                    hi_lon = mid
            else:
                mid = 0.5 * (lo_lat + hi_lat)
                if b:
                    lo_lat = mid
                else:
                    hi_lat = mid
            is_lon = not is_lon
    return lo_lat, hi_lat, lo_lon, hi_lon


def _gh_neighbors(gh: str) -> dict[str, str | None]:
    lo_lat, hi_lat, lo_lon, hi_lon = _gh_decode(gh)
    clat = 0.5 * (lo_lat + hi_lat)
    clon = 0.5 * (lo_lon + hi_lon)
    dlat = hi_lat - lo_lat
    dlon = hi_lon - lo_lon
    prec = len(gh)
    dirs = {
        "n": (1, 0),
        "ne": (1, 1),
        "e": (0, 1),
        "se": (-1, 1),
        "s": (-1, 0),
        "sw": (-1, -1),
        "w": (0, -1),
        "nw": (1, -1),
    }
    res: dict[str, str | None] = {}
    for name, (dy, dx) in dirs.items():
        nlat = clat + dy * dlat
        if nlat > 90.0 or nlat < -90.0:
            res[name] = None
            continue
        nlon = clon + dx * dlon
        if nlon >= 180.0:
            nlon -= 360.0
        elif nlon < -180.0:
            nlon += 360.0
        res[name] = _gh_encode(nlat, nlon, prec)
    return res


def _t_geohash(raw: str) -> dict[str, Any]:
    tid = "std-geohash-encode-decode-bbox"
    obj = _sloads(raw)
    spec = obj.get("geohash_op")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    if spec.get("geohash") is not None:
        if any(spec.get(k) is not None for k in ("lat", "lon", "precision")):
            return _err(tid, "invalid", "CONFLICTING_GEOHASH_FIELDS")
        gh = spec["geohash"]
        if not isinstance(gh, str) or not (1 <= len(gh) <= 12) or any(c not in _GH_DEC for c in gh):
            return _err(tid, "invalid", "BAD_GEOHASH")
    elif "lat" in spec and "lon" in spec:
        lat, lon = spec.get("lat"), spec.get("lon")
        prec = spec.get("precision", 7)
        if not _is_num(lat) or not _is_num(lon) or not _is_int(prec) or not (1 <= prec <= 12):
            return _err(tid, "invalid", "BAD_GEOHASH_INPUT")
        lt, ln = float(lat), float(lon)
        if not (-90.0 <= lt <= 90.0) or not (-180.0 <= ln <= 180.0):
            return _err(tid, "invalid", "COORDS_OUT_OF_RANGE")
        gh = _gh_encode(lt, ln, prec)
    else:
        return _err(tid, "needs_more_data", "MISSING_GEOHASH_OR_COORDS")

    lo_lat, hi_lat, lo_lon, hi_lon = _gh_decode(gh)
    return {
        "bbox": [round(lo_lat, 8), round(lo_lon, 8), round(hi_lat, 8), round(hi_lon, 8)],
        "center_lat": round(0.5 * (lo_lat + hi_lat), 8),
        "center_lon": round(0.5 * (lo_lon + hi_lon), 8),
        "geohash": gh,
        "lat_err": round(0.5 * (hi_lat - lo_lat), 8),
        "lon_err": round(0.5 * (hi_lon - lo_lon), 8),
        "neighbors": _gh_neighbors(gh),
        "precision": len(gh),
        "status": "valid",
        "task_id": tid,
    }


# --- 4. NWS Heat Index & Wind Chill ---
def _t_weather_thermal(raw: str) -> dict[str, Any]:
    tid = "std-heat-index-wind-chill-calc"
    obj = _sloads(raw)
    spec = obj.get("weather_thermal")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    recs = spec.get("records")
    if not isinstance(recs, list):
        return _err(tid, "invalid", "BAD_RECORDS")
    if not recs:
        return _err(tid, "needs_more_data", "EMPTY_RECORDS")

    out_rows: list[dict[str, Any]] = []
    for r in recs:
        if not isinstance(r, dict):
            return _err(tid, "invalid", "BAD_RECORD_OBJ")
        t_f = r.get("temp_f")
        rh = r.get("rh_pct")
        wind = r.get("wind_mph")
        if not _is_num(t_f):
            return _err(tid, "invalid", "BAD_TEMP_F")
        t = float(t_f)
        if not (-120.0 <= t <= 160.0):
            return _err(tid, "invalid", "TEMP_OUT_OF_RANGE")
        hi: float | None = None
        hi_regime = "out_of_regime"
        with localcontext() as ctx:
            ctx.prec = 50
            td = _dec(t_f)
            if rh is not None:
                if not _is_num(rh) or not (0.0 <= float(rh) <= 100.0):
                    return _err(tid, "invalid", "BAD_RH_PCT")
                hd = _dec(rh)
                if td >= Decimal("80"):
                    simple = Decimal("0.5") * (td + Decimal("61") + (td - Decimal("68")) * Decimal("1.2") + hd * Decimal("0.094"))
                    if Decimal("0.5") * (simple + td) < Decimal("80"):
                        hi = _dround((simple + td) / Decimal("2"), 3)
                        hi_regime = "steadman_simple"
                    else:
                        val = (
                            Decimal("-42.379")
                            + Decimal("2.04901523") * td
                            + Decimal("10.14333127") * hd
                            - Decimal("0.22475541") * td * hd
                            - Decimal("0.00683783") * td * td
                            - Decimal("0.05481717") * hd * hd
                            + Decimal("0.00122874") * td * td * hd
                            + Decimal("0.00085282") * td * hd * hd
                            - Decimal("0.00000199") * td * td * hd * hd
                        )
                        if hd < Decimal("13") and Decimal("80") <= td <= Decimal("112"):
                            val -= ((Decimal("13") - hd) / Decimal("4")) * ((Decimal("17") - abs(td - Decimal("95"))) / Decimal("17")).sqrt()
                        elif hd > Decimal("85") and Decimal("80") <= td <= Decimal("87"):
                            val += ((hd - Decimal("85")) / Decimal("10")) * ((Decimal("87") - td) / Decimal("5"))
                        hi = _dround(val, 3)
                        hi_regime = "rothfusz"

            wc: float | None = None
            wc_regime = "out_of_regime"
            if wind is not None:
                w = _nonneg_num(wind)
                if w is None or w > 300.0:
                    return _err(tid, "invalid", "BAD_WIND_MPH")
                if td <= Decimal("50") and w > 3.0:
                    wd = _dec(wind)
                    v16 = (wd.ln() * Decimal("0.16")).exp()
                    wc = _dround(Decimal("35.74") + Decimal("0.6215") * td - Decimal("35.75") * v16 + Decimal("0.4275") * td * v16, 3)
                    wc_regime = "nws_wind_chill"

        out_rows.append(
            {
                "heat_index_f": hi,
                "heat_index_regime": hi_regime,
                "temp_f": t,
                "wind_chill_f": wc,
                "wind_chill_regime": wc_regime,
            }
        )
    return {"record_count": len(out_rows), "records": out_rows, "status": "valid", "task_id": tid}


# --- 5. Orbital Kepler / Vis-Viva / Hohmann ---
def _t_orbital(raw: str) -> dict[str, Any]:
    tid = "std-orbital-kepler-vis-viva-calc"
    obj = _sloads(raw)
    spec = obj.get("orbital_kepler")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    mu = _pos_num(spec.get("mu_km3_s2"))
    if mu is None:
        return _err(tid, "invalid", "BAD_MU")
    mode = spec.get("mode", "ellipse")
    with localcontext() as ctx:
        ctx.prec = 50
        mud = Decimal(float(spec["mu_km3_s2"]))
        pi_d = _d_pi()
        if mode == "ellipse":
            a = _pos_num(spec.get("semi_major_axis_km"))
            e = _nonneg_num(spec.get("eccentricity"))
            if a is None or e is None or e >= 1.0:
                return _err(tid, "invalid", "BAD_ORBIT_PARAMS")
            ad = Decimal(float(a))
            ed = Decimal(float(e))
            one_m = Decimal(1) - ed
            one_p = Decimal(1) + ed
            rp = ad * one_m
            ra = ad * one_p
            period = Decimal(2) * pi_d * ad * (ad / mud).sqrt()
            vp = (mud * one_p / (ad * one_m)).sqrt()
            va = (mud * one_m / (ad * one_p)).sqrt()
            h = (mud * ad * one_m * one_p).sqrt()
            return {
                "apoapsis_km": _dround(ra, 6),
                "mode": "ellipse",
                "periapsis_km": _dround(rp, 6),
                "period_s": _dround(period, 4),
                "specific_angular_momentum_km2_s": _dround(h, 6),
                "status": "valid",
                "task_id": tid,
                "v_apoapsis_km_s": _dround(va, 6),
                "v_periapsis_km_s": _dround(vp, 6),
            }
        if mode == "hohmann":
            r1 = _pos_num(spec.get("r1_km"))
            r2 = _pos_num(spec.get("r2_km"))
            if r1 is None or r2 is None or r1 == r2:
                return _err(tid, "invalid", "BAD_HOHMANN_RADII")
            r1d = Decimal(float(r1))
            r2d = Decimal(float(r2))
            rsum = r1d + r2d
            at = rsum / Decimal(2)
            dv1 = abs((mud / r1d).sqrt() * ((Decimal(2) * r2d / rsum).sqrt() - Decimal(1)))
            dv2 = abs((mud / r2d).sqrt() * (Decimal(1) - (Decimal(2) * r1d / rsum).sqrt()))
            t_trans = pi_d * at * (at / mud).sqrt()
            return {
                "dv1_km_s": _dround(dv1, 6),
                "dv2_km_s": _dround(dv2, 6),
                "dv_total_km_s": _dround(dv1 + dv2, 6),
                "mode": "hohmann",
                "status": "valid",
                "task_id": tid,
                "transfer_semi_major_axis_km": _dround(at, 6),
                "transfer_time_s": _dround(t_trans, 4),
            }
    return _err(tid, "invalid", "BAD_ORBIT_MODE")


# --- 6. PCB Microstrip & Symmetric Stripline Impedance ---
def _t_pcb_impedance(raw: str) -> dict[str, Any]:
    tid = "std-pcb-microstrip-impedance-calc"
    obj = _sloads(raw)
    spec = obj.get("pcb_impedance")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    geom = spec.get("geometry")
    er = _pos_num(spec.get("er"))
    w = _pos_num(spec.get("w_mil"))
    t = _pos_num(spec.get("t_mil"))
    if er is None or er < 1.0 or w is None or t is None:
        return _err(tid, "invalid", "BAD_PCB_PARAMS")
    with localcontext() as ctx:
        ctx.prec = 50
        erd = _dec(spec["er"])
        wd = _dec(spec["w_mil"])
        td = _dec(spec["t_mil"])
        if geom == "microstrip":
            h = _pos_num(spec.get("h_mil"))
            if h is None:
                return _err(tid, "invalid", "BAD_H_MIL")
            hd = _dec(spec["h_mil"])
            ratio = Decimal("5.98") * hd / (Decimal("0.8") * wd + td)
            if ratio <= Decimal(1):
                return _err(tid, "invalid", "GEOMETRY_OUT_OF_MODEL_BOUNDS")
            eeff = Decimal("0.5") * (erd + Decimal(1)) + Decimal("0.5") * (erd - Decimal(1)) / (Decimal(1) + Decimal("12") * hd / wd).sqrt()
            z0 = (Decimal("87") / (erd + Decimal("1.41")).sqrt()) * ratio.ln()
            tpd = Decimal("84.72") * eeff.sqrt()
            return {
                "e_eff": _dround(eeff, 6),
                "geometry": "microstrip",
                "prop_delay_ps_in": _dround(tpd, 4),
                "status": "valid",
                "task_id": tid,
                "z0_ohm": _dround(z0, 4),
            }
        if geom == "stripline":
            b = _pos_num(spec.get("b_mil"))
            if b is None or b <= t:
                return _err(tid, "invalid", "BAD_B_MIL")
            bd = _dec(spec["b_mil"])
            arg = Decimal("4") * bd / (Decimal("0.67") * _d_pi() * (Decimal("0.8") * wd + td))
            if arg <= Decimal(1):
                return _err(tid, "invalid", "GEOMETRY_OUT_OF_MODEL_BOUNDS")
            z0 = (Decimal("60") / erd.sqrt()) * arg.ln()
            tpd = Decimal("84.72") * erd.sqrt()
            return {
                "e_eff": _dround(erd, 6),
                "geometry": "stripline",
                "prop_delay_ps_in": _dround(tpd, 4),
                "status": "valid",
                "task_id": tid,
                "z0_ohm": _dround(z0, 4),
            }
    return _err(tid, "invalid", "BAD_PCB_GEOMETRY")


# --- 7. pH Henderson-Hasselbalch / Exact Weak Acid / Van Slyke ---
_KW = 1.0e-14


def _t_buffer_ph(raw: str) -> dict[str, Any]:
    tid = "std-ph-henderson-hasselbalch-calc"
    obj = _sloads(raw)
    spec = obj.get("buffer_ph")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    mode = spec.get("mode")
    pka = spec.get("pka")
    if not _is_num(pka) or not (-2.0 <= float(pka) <= 16.0):
        return _err(tid, "invalid", "BAD_PKA")
    pka_f = float(pka)
    ka = 10.0 ** (-pka_f)
    if mode == "buffer":
        ca = _pos_num(spec.get("acid_m"))
        cb = _pos_num(spec.get("base_m"))
        if ca is None or cb is None:
            return _err(tid, "invalid", "BAD_CONCENTRATIONS")
        ph = pka_f + math.log10(cb / ca)
        h_plus = 10.0 ** (-ph)
        c_tot = ca + cb
        beta = math.log(10.0) * (_KW / h_plus + h_plus + c_tot * ka * h_plus / ((ka + h_plus) ** 2))
        return {
            "buffer_capacity_beta": round(beta, 6),
            "h_plus_m": _sig(h_plus),
            "mode": "buffer",
            "ph": round(ph, 6),
            "status": "valid",
            "task_id": tid,
        }
    if mode == "weak_acid":
        conc = _pos_num(spec.get("concentration_m"))
        if conc is None:
            return _err(tid, "invalid", "BAD_CONCENTRATION")
        # Exact monoprotic quadratic: [H+]^2 + Ka*[H+] - Ka*C = 0
        h_plus = 2 * conc / (1 + math.sqrt(1 + 4 * conc / ka))
        ph = -math.log10(h_plus)
        dissoc_pct = 100.0 * h_plus / conc
        return {
            "dissociation_pct": round(dissoc_pct, 4),
            "h_plus_m": _sig(h_plus),
            "mode": "weak_acid",
            "ph": round(ph, 6),
            "status": "valid",
            "task_id": tid,
        }
    return _err(tid, "invalid", "BAD_PH_MODE")


# --- 8. Radioactive Decay / Specific Activity / Inverse-Square ---
def _t_decay(raw: str) -> dict[str, Any]:
    tid = "std-radioactive-decay-activity-calc"
    obj = _sloads(raw)
    spec = obj.get("decay_activity")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    half_life = _pos_num(spec.get("half_life_s"))
    a0 = _pos_num(spec.get("initial_activity_bq"))
    elapsed = _nonneg_num(spec.get("elapsed_s"))
    if half_life is None or a0 is None or elapsed is None:
        return _err(tid, "invalid", "BAD_DECAY_PARAMS")
    lam = math.log(2.0) / half_life
    with localcontext() as ctx:
        ctx.prec = 50
        hl_d = _dec(spec["half_life_s"])
        el_d = _dec(spec["elapsed_s"])
        a0_d = _dec(spec["initial_activity_bq"])
        ratio_d = el_d / hl_d
        # Even the largest allowed starting value times 2**-1300 rounds to zero.
        if ratio_d >= 1300:
            frac_d = Decimal(0)
        elif ratio_d == ratio_d.to_integral_value():
            frac_d = Decimal(2) ** -int(ratio_d)
        else:
            frac_d = (-ratio_d * Decimal(2).ln()).exp()
        at_d = a0_d * frac_d
        frac_out = _dround(frac_d, 8)
        at_out = _sig(float(at_d))

    sp_act: float | None = None
    if spec.get("molar_mass_g_mol") is not None:
        mm = _pos_num(spec["molar_mass_g_mol"])
        if mm is None:
            return _err(tid, "invalid", "BAD_MOLAR_MASS")
        sp_act = _sig(lam * _NA / mm)

    ratio: float | None = None
    rate2: float | None = None
    r1_v, r2_v = spec.get("r1_m"), spec.get("r2_m")
    if any(spec.get(k) is not None for k in ("r1_m", "r2_m", "exposure_rate_1")):
        r1 = _pos_num(r1_v)
        r2 = _pos_num(r2_v)
        if r1 is None or r2 is None:
            return _err(tid, "invalid", "BAD_DISTANCES")
        ratio = round((r1 / r2) ** 2, 6)
        if spec.get("exposure_rate_1") is not None:
            er1 = _pos_num(spec["exposure_rate_1"])
            if er1 is None:
                return _err(tid, "invalid", "BAD_EXPOSURE_RATE")
            rate2 = round(er1 * (r1 / r2) ** 2, 6)

    return {
        "decay_constant_s_inv": _sig(lam),
        "exposure_rate_2": rate2,
        "inverse_square_ratio": ratio,
        "remaining_activity_bq": at_out,
        "remaining_fraction": frac_out,
        "specific_activity_bq_g": sp_act,
        "status": "valid",
        "task_id": tid,
    }


# --- 9. Reliability: MTBF / Series & k-of-n / Weibull ---
def _t_reliability(raw: str) -> dict[str, Any]:
    tid = "std-reliability-mtbf-weibull-calc"
    obj = _sloads(raw)
    spec = obj.get("reliability_calc")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    mode = spec.get("mode")
    if mode == "mtbf":
        times = spec.get("unit_hours")
        fails = spec.get("failures")
        if not isinstance(times, list):
            return _err(tid, "invalid", "BAD_UNIT_HOURS")
        if not times:
            return _err(tid, "needs_more_data", "EMPTY_UNIT_HOURS")
        hrs_d: list[Decimal] = []
        for x in times:
            v = _pos_num(x)
            if v is None:
                return _err(tid, "invalid", "BAD_HOUR_VALUE")
            hrs_d.append(_dec(x))
        if not _is_int(fails) or not 1 <= fails <= 2**53 - 1:
            return _err(tid, "invalid", "BAD_FAILURES")
        with localcontext() as ctx:
            ctx.prec = 50
            ttt_d = sum(hrs_d, Decimal(0))
            mtbf_d = ttt_d / Decimal(fails)
            rate_d = Decimal(fails) / ttt_d
            return {
                "failure_rate_per_hr": _sig(float(rate_d)),
                "failures": fails,
                "mode": "mtbf",
                "mtbf_hours": _dround(mtbf_d, 6),
                "status": "valid",
                "task_id": tid,
                "total_time_on_test": _dround(ttt_d, 6),
            }
    if mode == "system":
        series_r = spec.get("series_reliabilities")
        k = spec.get("k")
        n = spec.get("n")
        comp_r = spec.get("component_r")
        if series_r is not None:
            if any(x is not None for x in (k, n, comp_r)):
                return _err(tid, "invalid", "CONFLICTING_SYSTEM_FIELDS")
            if not isinstance(series_r, list) or not series_r:
                return _err(tid, "invalid", "BAD_SERIES_LIST")
            prod = 1.0
            for rv in series_r:
                if not _is_num(rv) or not (0.0 <= float(rv) <= 1.0):
                    return _err(tid, "invalid", "BAD_RELIABILITY_PROB")
                prod *= float(rv)
            return {"mode": "system", "series_reliability": round(prod, 8), "status": "valid", "task_id": tid}
        if k is not None and n is not None and comp_r is not None:
            if not _is_int(k) or not _is_int(n) or not (1 <= k <= n <= 100):
                return _err(tid, "invalid", "BAD_K_OF_N")
            if not _is_num(comp_r) or not (0.0 <= float(comp_r) <= 1.0):
                return _err(tid, "invalid", "BAD_RELIABILITY_PROB")
            p = Fraction(str(comp_r))
            rel = sum(math.comb(n, j) * p**j * (1 - p)**(n - j) for j in range(k, n + 1))
            return {"k": k, "k_of_n_reliability": float(round(rel, 8)), "mode": "system", "n": n, "status": "valid", "task_id": tid}
        return _err(tid, "needs_more_data", "MISSING_SYSTEM_SPEC")
    if mode == "weibull":
        eta = _pos_num(spec.get("eta"))
        beta = _pos_num(spec.get("beta"))
        t = _nonneg_num(spec.get("t"))
        if eta is None or beta is None or t is None:
            return _err(tid, "invalid", "BAD_WEIBULL_PARAMS")
        # The survival probability rounds to zero well before power overflow.
        exponent = beta * math.log(t / eta) if t else -math.inf
        rel = 0.0 if exponent > 7 else math.exp(-math.exp(exponent))
        b10 = eta * ((-math.log(0.9)) ** (1.0 / beta))
        return {
            "b10_life": round(b10, 6),
            "beta": beta,
            "eta": eta,
            "mode": "weibull",
            "reliability_at_t": round(rel, 8),
            "status": "valid",
            "task_id": tid,
        }
    return _err(tid, "invalid", "BAD_RELIABILITY_MODE")


# --- 10. Multi-Stage Rocket Tsiolkovsky ---
_G0 = 9.80665


def _t_rocket(raw: str) -> dict[str, Any]:
    tid = "std-rocket-tsiolkovsky-isp-calc"
    obj = _sloads(raw)
    spec = obj.get("rocket_stages")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    payload = _nonneg_num(spec.get("payload_kg"))
    stages = spec.get("stages")
    if payload is None or not isinstance(stages, list):
        return _err(tid, "invalid", "BAD_ROCKET_SPEC")
    if not stages:
        return _err(tid, "needs_more_data", "EMPTY_STAGES")

    parsed: list[tuple[float, float, float, float]] = []
    for st in stages:
        if not isinstance(st, dict):
            return _err(tid, "invalid", "BAD_STAGE_OBJ")
        dry = _pos_num(st.get("dry_kg"))
        prop = _pos_num(st.get("prop_kg"))
        isp = _pos_num(st.get("isp_s"))
        thrust = _pos_num(st.get("thrust_n"))
        if dry is None or prop is None or isp is None or thrust is None:
            return _err(tid, "invalid", "BAD_STAGE_PARAMS")
        parsed.append((dry, prop, isp, thrust))

    # Stages ordered 0 = bottom (liftoff) to last = upper stage carrying payload
    with localcontext() as ctx:
        ctx.prec = 50
        g0_d = Decimal("9.80665")
        parsed_d = [
            (_dec(st["dry_kg"]), _dec(st["prop_kg"]), _dec(st["isp_s"]), _dec(st["thrust_n"]))
            for st in stages
        ]
        total_dv = Decimal(0)
        stage_out: list[dict[str, Any]] = []
        upper_mass = _dec(spec["payload_kg"])
        for idx in range(len(parsed_d) - 1, -1, -1):
            dry, prop, isp, thrust = parsed_d[idx]
            m0 = upper_mass + dry + prop
            mf = upper_mass + dry
            dv = isp * g0_d * (m0 / mf).ln()
            pmf = prop / (dry + prop)
            burn_s = prop * isp * g0_d / thrust
            twr = thrust / (m0 * g0_d)
            stage_out.append(
                {
                    "burn_time_s": _dround(burn_s, 4),
                    "delta_v_m_s": _dround(dv, 4),
                    "initial_mass_kg": _dround(m0, 4),
                    "prop_mass_fraction": _dround(pmf, 6),
                    "stage": idx + 1,
                    "twr": _dround(twr, 6),
                }
            )
            total_dv += dv
            upper_mass = m0

        stage_out.reverse()
        return {
            "liftoff_mass_kg": _dround(upper_mass, 4),
            "liftoff_twr": stage_out[0]["twr"],
            "stage_count": len(stage_out),
            "stages": stage_out,
            "status": "valid",
            "task_id": tid,
            "total_delta_v_m_s": _dround(total_dv, 4),
        }


# --- 11. UCUM SI Dimensional Analysis [M, L, T, I, Theta, N, J] ---
_UCUM_BASE: dict[str, tuple[int, int, int, int, int, int, int]] = {
    "g": (1, 0, 0, 0, 0, 0, 0),
    "m": (0, 1, 0, 0, 0, 0, 0),
    "s": (0, 0, 1, 0, 0, 0, 0),
    "A": (0, 0, 0, 1, 0, 0, 0),
    "K": (0, 0, 0, 0, 1, 0, 0),
    "mol": (0, 0, 0, 0, 0, 1, 0),
    "cd": (0, 0, 0, 0, 0, 0, 1),
    "1": (0, 0, 0, 0, 0, 0, 0),
    "rad": (0, 0, 0, 0, 0, 0, 0),
    "Hz": (0, 0, -1, 0, 0, 0, 0),
    "N": (1, 1, -2, 0, 0, 0, 0),
    "Pa": (1, -1, -2, 0, 0, 0, 0),
    "J": (1, 2, -2, 0, 0, 0, 0),
    "W": (1, 2, -3, 0, 0, 0, 0),
    "C": (0, 0, 1, 1, 0, 0, 0),
    "V": (1, 2, -3, -1, 0, 0, 0),
    "F": (-1, -2, 4, 2, 0, 0, 0),
    "Ohm": (1, 2, -3, -2, 0, 0, 0),
    "S": (-1, -2, 3, 2, 0, 0, 0),
    "Wb": (1, 2, -2, -1, 0, 0, 0),
    "T": (1, 0, -2, -1, 0, 0, 0),
    "H": (1, 2, -2, -2, 0, 0, 0),
    "L": (0, 3, 0, 0, 0, 0, 0),
}
_UCUM_PREFIXES = ("da", "Y", "Z", "E", "P", "T", "G", "M", "k", "h", "d", "c", "m", "u", "n", "p", "f", "a")


def _ucum_atom_vec(sym: str) -> tuple[int, ...] | None:
    if sym in _UCUM_BASE:
        return _UCUM_BASE[sym]
    for p in _UCUM_PREFIXES:
        if sym.startswith(p) and len(sym) > len(p):
            rest = sym[len(p) :]
            if rest in _UCUM_BASE and rest != "1":
                return _UCUM_BASE[rest]
    return None


def _parse_ucum_dim(expr: str) -> list[int] | None:
    s = expr.strip()
    if not s or " " in s:
        return None
    # Split into operators . / and atoms with optional integer exponent
    if s[0] in "./" or s[-1] in "./":
        return None
    tokens = re.findall(r"[./]|[^./]+", s)
    vec = [0] * 7
    sign = 1
    expect_atom = True
    for tok in tokens:
        if expect_atom:
            if tok in (".", "/"):
                return None
            m = re.fullmatch(r"([A-Za-z]+|1)([+-]?[0-9]{1,4})?", tok)
            if not m:
                return None
            sym, exp_s = m.group(1), m.group(2)
            base_v = _ucum_atom_vec(sym)
            if base_v is None:
                return None
            exp = int(exp_s) if exp_s else 1
            for i in range(7):
                vec[i] += sign * exp * base_v[i]
            expect_atom = False
        else:
            if tok == ".":
                sign = 1
            elif tok == "/":
                sign = -1
            else:
                return None
            expect_atom = True
    return None if expect_atom else vec


def _t_ucum_dim(raw: str) -> dict[str, Any]:
    tid = "std-si-ucum-dimensional-check"
    obj = _sloads(raw)
    spec = obj.get("ucum_dim")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    lhs = spec.get("lhs")
    rhs = spec.get("rhs")
    if lhs is None or rhs is None:
        return _err(tid, "needs_more_data", "MISSING_UCUM_SIDE")
    if not isinstance(lhs, str) or not isinstance(rhs, str):
        return _err(tid, "invalid", "BAD_UCUM_TYPE")
    vl = _parse_ucum_dim(lhs)
    vr = _parse_ucum_dim(rhs)
    if vl is None or vr is None:
        return _err(tid, "invalid", "INVALID_UCUM_UNIT")
    return {
        "consistent": vl == vr,
        "lhs_vector": vl,
        "rhs_vector": vr,
        "status": "valid",
        "task_id": tid,
    }


# --- 12. Surveying Traverse Compass (Bowditch) Rule ---
def _t_traverse(raw: str) -> dict[str, Any]:
    tid = "std-surveying-traverse-compass-rule"
    obj = _sloads(raw)
    spec = obj.get("survey_traverse")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    courses = spec.get("courses")
    if not isinstance(courses, list):
        return _err(tid, "invalid", "BAD_COURSES")
    if len(courses) < 3:
        return _err(tid, "needs_more_data", "INSUFFICIENT_COURSES")
    start_n = spec.get("start_northing", 0.0)
    start_e = spec.get("start_easting", 0.0)
    if not _is_num(start_n) or not _is_num(start_e):
        return _err(tid, "invalid", "BAD_START_COORDS")
    sn, se = float(start_n), float(start_e)

    ang_misclosure: float | None = None
    if spec.get("interior_angles_deg") is not None:
        angs = spec["interior_angles_deg"]
        if not isinstance(angs, list) or len(angs) != len(courses):
            return _err(tid, "invalid", "BAD_INTERIOR_ANGLES")
        avals: list[float] = []
        for a in angs:
            v = _pos_num(a)
            if v is None or v >= 360.0:
                return _err(tid, "invalid", "BAD_ANGLE_VALUE")
            avals.append(v)
        ang_misclosure = round(sum(avals) - (len(courses) - 2) * 180.0, 6)

    parsed_c: list[tuple[Decimal, Decimal]] = []
    for c in courses:
        if not isinstance(c, dict):
            return _err(tid, "invalid", "BAD_COURSE_OBJ")
        dist = _pos_num(c.get("distance"))
        az = c.get("azimuth_deg")
        if dist is None or not _is_num(az) or not (0.0 <= float(az) < 360.0):
            return _err(tid, "invalid", "BAD_COURSE_PARAMS")
        parsed_c.append((_dec(c["distance"]), _dec(az)))

    def _trig_deg_d(az_d: Decimal) -> tuple[Decimal, Decimal]:
        if az_d == Decimal(0):
            return Decimal(1), Decimal(0)
        if az_d == Decimal(90):
            return Decimal(0), Decimal(1)
        if az_d == Decimal(180):
            return Decimal(-1), Decimal(0)
        if az_d == Decimal(270):
            return Decimal(0), Decimal(-1)
        rad = az_d * _d_pi() / Decimal(180)
        # 50-digit Taylor series for cos and sin
        rad2 = rad * rad
        c_sum = Decimal(1)
        s_sum = rad
        c_term = Decimal(1)
        s_term = rad
        k = 1
        while True:
            c_term = -c_term * rad2 / Decimal((2 * k - 1) * (2 * k))
            s_term = -s_term * rad2 / Decimal((2 * k) * (2 * k + 1))
            c_sum += c_term
            s_sum += s_term
            if abs(c_term) < Decimal("1e-45") and abs(s_term) < Decimal("1e-45"):
                break
            k += 1
        return c_sum, s_sum

    with localcontext() as ctx:
        ctx.prec = 50
        perim = sum((d for d, _ in parsed_c), Decimal(0))
        lats: list[Decimal] = []
        deps: list[Decimal] = []
        for d, az_d in parsed_c:
            cd, sd = _trig_deg_d(az_d)
            lats.append(d * cd)
            deps.append(d * sd)
        err_n = sum(lats, Decimal(0))
        err_e = sum(deps, Decimal(0))
        lin_misc = (err_n * err_n + err_e * err_e).sqrt()
        prec_denom = _dround(perim / lin_misc, 2) if lin_misc > Decimal("1e-12") else None

        cur_n, cur_e = _dec(start_n), _dec(start_e)
        stations: list[dict[str, float]] = []
        for (d, _), lat, dep in zip(parsed_c, lats, deps):
            adj_lat = lat - err_n * (d / perim)
            adj_dep = dep - err_e * (d / perim)
            cur_n += adj_lat
            cur_e += adj_dep
            stations.append({"easting": _dround(cur_e, 6), "northing": _dround(cur_n, 6)})

        return {
            "angular_misclosure_deg": ang_misclosure,
            "balanced_stations": stations,
            "course_count": len(parsed_c),
            "linear_misclosure": _dround(lin_misc, 6),
            "perimeter": _dround(perim, 6),
            "precision_denominator": prec_denom,
            "status": "valid",
            "sum_departure": _dround(err_e, 6),
            "sum_latitude": _dround(err_n, 6),
            "task_id": tid,
        }


# --- 13. CRS EPSG Axis Order Audit ---
_WM_MAX = 20037508.342789244


def _t_crs_audit(raw: str) -> dict[str, Any]:
    tid = "std-crs-epsg-axis-order-audit"
    obj = _sloads(raw)
    spec = obj.get("crs_audit")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    crs = spec.get("crs")
    coords = spec.get("coords")
    if crs not in ("EPSG:4326", "OGC:CRS84", "EPSG:3857"):
        return _err(tid, "invalid", "UNSUPPORTED_CRS")
    if not isinstance(coords, list):
        return _err(tid, "invalid", "BAD_COORDS_LIST")
    if not coords:
        return _err(tid, "needs_more_data", "EMPTY_COORDS")

    issues: list[dict[str, Any]] = []
    for idx, pt in enumerate(coords):
        if not isinstance(pt, list) or len(pt) != 2 or not _is_num(pt[0]) or not _is_num(pt[1]):
            return _err(tid, "invalid", "MALFORMED_COORD_PAIR")
        a, b = float(pt[0]), float(pt[1])
        if crs == "EPSG:4326":
            # lat, lon
            if abs(a) > 90.0:
                code = "LIKELY_SWAPPED_AXES" if abs(a) <= 180.0 and abs(b) <= 90.0 else "IMPOSSIBLE_LATITUDE"
                issues.append({"index": idx, "reason": code})
            elif abs(b) > 180.0:
                issues.append({"index": idx, "reason": "IMPOSSIBLE_LONGITUDE"})
        elif crs == "OGC:CRS84":
            # lon, lat
            if abs(b) > 90.0:
                code = "LIKELY_SWAPPED_AXES" if abs(b) <= 180.0 and abs(a) <= 90.0 else "IMPOSSIBLE_LATITUDE"
                issues.append({"index": idx, "reason": code})
            elif abs(a) > 180.0:
                issues.append({"index": idx, "reason": "IMPOSSIBLE_LONGITUDE"})
        else:
            if abs(a) > _WM_MAX or abs(b) > _WM_MAX:
                issues.append({"index": idx, "reason": "OUT_OF_WEBMERCATOR_BOUNDS"})

    axis_order = "lat-lon" if crs == "EPSG:4326" else ("lon-lat" if crs == "OGC:CRS84" else "x-y-meters")
    return {
        "axis_order": axis_order,
        "coord_count": len(coords),
        "crs": crs,
        "issue_count": len(issues),
        "issues": issues,
        "status": "valid",
        "task_id": tid,
        "valid_coords": len(issues) == 0,
    }


# --- 14. Geofence Buffer Corridor Check ---
def _pt_seg_dist_2d(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    seg_len2 = dx * dx + dy * dy
    if seg_len2 == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _t_corridor(raw: str) -> dict[str, Any]:
    tid = "std-geofence-buffer-corridor-check"
    obj = _sloads(raw)
    spec = obj.get("corridor_check")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    mode = spec.get("mode", "planar")
    if mode not in ("planar", "geodesic"):
        return _err(tid, "invalid", "BAD_CORRIDOR_MODE")
    buf = _nonneg_num(spec.get("buffer_m"))
    corr = spec.get("corridor")
    wps = spec.get("waypoints")
    if buf is None or not isinstance(corr, list) or not isinstance(wps, list):
        return _err(tid, "invalid", "BAD_CORRIDOR_SPEC")
    if len(corr) < 2 or not wps:
        return _err(tid, "needs_more_data", "INSUFFICIENT_CORRIDOR_DATA")

    cpts: list[tuple[float, float]] = []
    for p in corr:
        if not isinstance(p, list) or len(p) != 2 or not _is_num(p[0]) or not _is_num(p[1]):
            return _err(tid, "invalid", "BAD_CORRIDOR_POINT")
        x, y = float(p[0]), float(p[1])
        if mode == "geodesic" and (not (-90.0 <= x <= 90.0) or not (-180.0 <= y <= 180.0)):
            return _err(tid, "invalid", "BAD_LATLON")
        cpts.append((x, y))

    # For geodesic mode, local tangent-plane projection in meters around corridor mean lat
    if mode == "geodesic":
        lat0 = sum(p[0] for p in cpts) / len(cpts)
        lon0 = cpts[0][1]
        if any(abs(p[0] - lat0) > 0.5 or abs(math.remainder(p[1] - lon0, 360.0)) > 0.5 for p in cpts) or abs(lat0) > 85:
            return _err(tid, "invalid", "NOT_LOCAL_CORRIDOR")
        r_earth = 6371000.0
        cos_l0 = math.cos(math.radians(lat0))

        def _proj(pt: tuple[float, float]) -> tuple[float, float]:
            return (
                math.radians(math.remainder(pt[1] - lon0, 360.0)) * r_earth * cos_l0,
                math.radians(pt[0] - lat0) * r_earth,
            )

        proj_c = [_proj(p) for p in cpts]
    else:
        proj_c = cpts

    out_ts: list[str] = []
    max_off = 0.0
    for wp in wps:
        if not isinstance(wp, dict):
            return _err(tid, "invalid", "BAD_WAYPOINT_OBJ")
        ts = wp.get("ts")
        pt = wp.get("pt")
        if not isinstance(ts, str) or not ts.strip() or not isinstance(pt, list) or len(pt) != 2 or not _is_num(pt[0]) or not _is_num(pt[1]):
            return _err(tid, "invalid", "BAD_WAYPOINT")
        x, y = float(pt[0]), float(pt[1])
        if mode == "geodesic":
            if not (-90.0 <= x <= 90.0) or not (-180.0 <= y <= 180.0):
                return _err(tid, "invalid", "BAD_LATLON")
            if abs(x - lat0) > 0.5 or abs(math.remainder(y - lon0, 360.0)) > 0.5:
                return _err(tid, "invalid", "NOT_LOCAL_CORRIDOR")
            px, py = _proj((x, y))
        else:
            px, py = x, y
        d = min(_pt_seg_dist_2d(px, py, proj_c[i][0], proj_c[i][1], proj_c[i + 1][0], proj_c[i + 1][1]) for i in range(len(proj_c) - 1))
        if d > max_off:
            max_off = d
        if d > buf + 1e-9:
            out_ts.append(ts)

    return {
        "all_in_corridor": len(out_ts) == 0,
        "buffer_m": buf,
        "max_offset_m": round(max_off, 4),
        "mode": mode,
        "out_of_corridor_timestamps": out_ts,
        "status": "valid",
        "task_id": tid,
        "waypoint_count": len(wps),
    }


# --- 15. Holt Double Exponential Smoothing ---
def _t_holt(raw: str) -> dict[str, Any]:
    tid = "std-exponential-smoothing-holt"
    obj = _sloads(raw)
    spec = obj.get("holt_smooth")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    series = spec.get("series")
    alpha = spec.get("alpha")
    beta = spec.get("beta")
    horizon = spec.get("horizon")
    if not isinstance(series, list) or not _is_num(alpha) or not _is_num(beta) or not _is_int(horizon):
        return _err(tid, "invalid", "BAD_HOLT_PARAMS")
    if len(series) < 2:
        return _err(tid, "needs_more_data", "INSUFFICIENT_SERIES")
    a, b = float(alpha), float(beta)
    if not (0.0 < a <= 1.0) or not (0.0 <= b <= 1.0) or horizon < 1 or horizon > 100:
        return _err(tid, "invalid", "HOLT_PARAMS_OUT_OF_RANGE")
    ys: list[float] = []
    for x in series:
        if not _is_num(x):
            return _err(tid, "invalid", "BAD_SERIES_VALUE")
        ys.append(float(x))

    # Standard Holt initialization: L_0 = y_0, T_0 = y_1 - y_0
    level = ys[0]
    trend = ys[1] - ys[0]
    errs: list[float] = []
    abs_pcts: list[float] = []
    zero_actual = False
    for t in range(1, len(ys)):
        fitted = level + trend
        err = ys[t] - fitted
        errs.append(err)
        if ys[t] == 0.0:
            zero_actual = True
        else:
            abs_pcts.append(abs(err / ys[t]) * 100.0)
        prev_l = level
        level = a * ys[t] + (1.0 - a) * fitted
        trend = b * (level - prev_l) + (1.0 - b) * trend

    forecasts = [round(level + h * trend, 6) for h in range(1, horizon + 1)]
    rmse = math.sqrt(sum(e * e for e in errs) / len(errs))
    mae = sum(abs(e) for e in errs) / len(errs)
    mape = None if zero_actual else round(sum(abs_pcts) / len(abs_pcts), 6)
    return {
        "final_level": round(level, 6),
        "final_trend": round(trend, 6),
        "forecasts": forecasts,
        "mae": round(mae, 6),
        "mape_pct": mape,
        "rmse": round(rmse, 6),
        "status": "valid",
        "task_id": tid,
    }


# --- 16. Entity Jaro-Winkler / Normalized Levenshtein / Token Jaccard ---
def _jaro_winkler(s1: str, s2: str) -> float:
    if s1 == s2:
        return 1.0
    l1, l2 = len(s1), len(s2)
    if l1 == 0 or l2 == 0:
        return 0.0
    match_dist = max(0, max(l1, l2) // 2 - 1)
    m1 = [False] * l1
    m2 = [False] * l2
    matches = 0
    for i in range(l1):
        lo = max(0, i - match_dist)
        hi = min(i + match_dist + 1, l2)
        for j in range(lo, hi):
            if not m2[j] and s1[i] == s2[j]:
                m1[i] = True
                m2[j] = True
                matches += 1
                break
    if matches == 0:
        return 0.0
    trans = 0
    k = 0
    for i in range(l1):
        if m1[i]:
            while not m2[k]:
                k += 1
            if s1[i] != s2[k]:
                trans += 1
            k += 1
    jaro = (matches / l1 + matches / l2 + (matches - trans / 2.0) / matches) / 3.0
    prefix = 0
    for i in range(min(4, l1, l2)):
        if s1[i] == s2[i]:
            prefix += 1
        else:
            break
    return jaro + prefix * 0.1 * (1.0 - jaro)


def _lev_sim(s1: str, s2: str) -> float:
    if s1 == s2:
        return 1.0
    m, n = len(s1), len(s2)
    if m == 0 or n == 0:
        return 0.0
    dp = list(range(n + 1))
    for i, c1 in enumerate(s1, 1):
        prev = dp[0]
        dp[0] = i
        for j, c2 in enumerate(s2, 1):
            cur = dp[j]
            cost = 0 if c1 == c2 else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = cur
    return 1.0 - dp[n] / max(m, n)


def _tok_jaccard(s1: str, s2: str) -> float:
    t1 = set(re.findall(r"[^\W_]+", s1.lower()))
    t2 = set(re.findall(r"[^\W_]+", s2.lower()))
    if not t1 and not t2:
        return float(s1 == s2)
    union = t1 | t2
    return len(t1 & t2) / len(union) if union else 0.0


def _t_entity_sim(raw: str) -> dict[str, Any]:
    tid = "std-entity-jaro-winkler-match"
    obj = _sloads(raw)
    spec = obj.get("entity_similarity")
    if spec is None or spec == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(spec, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    thr = spec.get("threshold")
    pairs = spec.get("pairs")
    if not _is_num(thr) or not (0.0 <= float(thr) <= 1.0) or not isinstance(pairs, list):
        return _err(tid, "invalid", "BAD_SIMILARITY_SPEC")
    if not pairs:
        return _err(tid, "needs_more_data", "EMPTY_PAIRS")
    if len(pairs) > 32:
        return _err(tid, "invalid", "TOO_MANY_PAIRS")
    tf = float(thr)
    out_p: list[dict[str, Any]] = []
    for p in pairs:
        if not isinstance(p, dict) or not isinstance(p.get("a"), str) or not isinstance(p.get("b"), str):
            return _err(tid, "invalid", "BAD_PAIR_OBJ")
        a, b = p["a"], p["b"]
        if not a.strip() or not b.strip() or max(len(a),len(b)) > 256:
            return _err(tid, "invalid", "BAD_NAME_LENGTH")
        jw = _jaro_winkler(a.lower(), b.lower())
        lv = _lev_sim(a.lower(), b.lower())
        jc = _tok_jaccard(a, b)
        out_p.append(
            {
                "a": a,
                "b": b,
                "jaro_winkler": round(jw, 6),
                "match": jw >= tf,
                "norm_levenshtein": round(lv, 6),
                "token_jaccard": round(jc, 6),
            }
        )
    return {
        "match_count": sum(1 for x in out_p if x["match"]),
        "pair_count": len(out_p),
        "pairs": out_p,
        "status": "valid",
        "task_id": tid,
        "threshold": tf,
    }


DISPATCH = {
    "std-codata-2022-constants-calc": _t_codata,
    "std-elevation-pressure-baro-calc": _t_baro_alt,
    "std-geohash-encode-decode-bbox": _t_geohash,
    "std-heat-index-wind-chill-calc": _t_weather_thermal,
    "std-orbital-kepler-vis-viva-calc": _t_orbital,
    "std-pcb-microstrip-impedance-calc": _t_pcb_impedance,
    "std-ph-henderson-hasselbalch-calc": _t_buffer_ph,
    "std-radioactive-decay-activity-calc": _t_decay,
    "std-reliability-mtbf-weibull-calc": _t_reliability,
    "std-rocket-tsiolkovsky-isp-calc": _t_rocket,
    "std-si-ucum-dimensional-check": _t_ucum_dim,
    "std-surveying-traverse-compass-rule": _t_traverse,
    "std-crs-epsg-axis-order-audit": _t_crs_audit,
    "std-geofence-buffer-corridor-check": _t_corridor,
    "std-exponential-smoothing-holt": _t_holt,
    "std-entity-jaro-winkler-match": _t_entity_sim,
}


def _detect(body: str) -> str | None:
    try:
        obj = _sloads(body)
    except ValueError:
        return None
    if not isinstance(obj, dict):
        return None
    hits = [KEY_TO_TASK[k] for k in obj if k in KEY_TO_TASK]
    return hits[0] if len(hits) == 1 else None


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


def _parse_envelope(text: str) -> tuple[str | None, str | None, str | None]:
    if text.lstrip().startswith("{"):
        return _parse_json_request(text)
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = norm.split("\n")
    while lines and not lines[-1]:
        lines.pop()
    if len(lines) < 3 or not lines[0].startswith("TASK: "):
        return None, None, "FIX: return one structured JSON object with task_id and input."
    tid = lines[0][6:].strip()
    if tid not in TASK_SET or lines[1] != "BEGIN_DOC" or lines[-1] != "END_DOC":
        return None, None, "FIX: invalid envelope."
    if any(ln in ("BEGIN_DOC", "END_DOC") or ln.startswith("TASK: ") for ln in lines[2:-1]):
        return None, None, "FIX: emit a single envelope."
    return tid, "\n".join(lines[2:-1]), None


def render(text: str) -> str:
    tid, body, err = _parse_envelope(text)
    if err is not None or tid is None or body is None:
        raise ValueError(err or "FIX: invalid request")
    det = _detect(body)
    if det is None:
        raise ValueError("FIX: expected one JSON object with one unambiguous task key.")
    if det != tid:
        raise ValueError(f"FIX: input matches task {det!r}, not {tid!r}. Set task_id to {det!r}.")
    return json.dumps(DISPATCH[tid](body), sort_keys=True, ensure_ascii=True, allow_nan=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    try:
        print(render(Path(args.input).read_text(encoding="utf-8")))
        return 0
    except (ValueError, RecursionError) as exc:
        print(str(exc))
        return 1
    except Exception as exc:
        print(f"FIX: render error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
