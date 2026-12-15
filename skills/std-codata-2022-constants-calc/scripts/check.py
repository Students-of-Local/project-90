#!/usr/bin/env python3
"""Independent runtime & grade checker for Suite 21 (16 physics/engineering/geodesy/data calculations)."""
from __future__ import annotations

import argparse
from decimal import Decimal, localcontext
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

KEY_MAP = {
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


def _load_strict(raw: str) -> tuple[Any, str | None]:
    def _pairs(ps: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in ps:
            if k in d:
                raise ValueError("DUP")
            d[k] = v
        return d

    def _bad_c(tok: str) -> Any:
        raise ValueError("NONFIN")

    try:
        return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_bad_c), None
    except (ValueError, RecursionError) as exc:
        return None, str(exc)


def _exact_eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_exact_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_exact_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isfinite(a) and math.isfinite(b) and a == b
    return a == b


def _num(x: Any) -> bool:
    return type(x) in (int, float) and (x == 0 or 1e-50 <= abs(x) <= 1e50)


def _pos(x: Any) -> float | None:
    return float(x) if _num(x) and float(x) > 0.0 else None


def _nneg(x: Any) -> float | None:
    return float(x) if _num(x) and float(x) >= 0.0 else None


def _s8(v: float) -> float:
    return 0.0 if v == 0.0 else float(f"{v:.8g}")


def _fail(tid: str, st: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": st, "task_id": tid}


# --- Independent verifiers ---
C_LIGHT = 299792458.0
H_PLANCK = 6.62607015e-34
Q_ELEM = 1.602176634e-19
K_BOLTZ = 1.380649e-23
N_AVOG = 6.02214076e23
R_MOL = N_AVOG * K_BOLTZ
G0_STD = 9.80665


def _v_codata(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-codata-2022-constants-calc"
    sp = obj.get("codata_calc")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    m = sp.get("mode")
    if m == "photon":
        wl, fr = sp.get("wavelength_m"), sp.get("frequency_hz")
        if (wl is None) == (fr is None):
            return _fail(tid, "invalid", "SPECIFY_ONE_PHOTON_VAR")
        if wl is not None:
            w = _pos(wl)
            if w is None:
                return _fail(tid, "invalid", "BAD_WAVELENGTH")
            f = C_LIGHT / w
        else:
            f = _pos(fr)
            if f is None:
                return _fail(tid, "invalid", "BAD_FREQUENCY")
            w = C_LIGHT / f
        ej = H_PLANCK * f
        return {
            "energy_ev": _s8(ej / Q_ELEM),
            "energy_j": _s8(ej),
            "frequency_hz": _s8(f),
            "mode": "photon",
            "status": "valid",
            "task_id": tid,
            "wavelength_m": _s8(w),
        }
    if m == "de_broglie":
        pv, mv, vv = sp.get("momentum_kg_m_s"), sp.get("mass_kg"), sp.get("velocity_m_s")
        if pv is not None:
            if mv is not None or vv is not None:
                return _fail(tid, "invalid", "CONFLICTING_MOMENTUM")
            p = _pos(pv)
            if p is None:
                return _fail(tid, "invalid", "BAD_MOMENTUM")
        else:
            mm, vm = _pos(mv), _pos(vv)
            if mm is None or vm is None:
                return _fail(tid, "invalid", "BAD_MASS_OR_VEL")
            if vm >= C_LIGHT:
                return _fail(tid, "invalid", "SPEED_EXCEEDS_C")
            p = mm * vm
        return {
            "de_broglie_wavelength_m": _s8(H_PLANCK / p),
            "mode": "de_broglie",
            "momentum_kg_m_s": _s8(p),
            "status": "valid",
            "task_id": tid,
        }
    if m == "ideal_gas":
        ks = ("pressure_pa", "volume_m3", "moles", "temperature_k")
        got = {k: sp[k] for k in ks if sp.get(k) is not None}
        if len(got) < 3:
            return _fail(tid, "needs_more_data", "MISSING_GAS_VARS")
        if len(got) > 3:
            return _fail(tid, "invalid", "OVERCONSTRAINED_GAS")
        vs: dict[str, float] = {}
        for k, v in got.items():
            x = _pos(v)
            if x is None:
                return _fail(tid, "invalid", "NON_POSITIVE_GAS_VAR")
            vs[k] = x
        miss = next(k for k in ks if k not in vs)
        if miss == "pressure_pa":
            vs[miss] = vs["moles"] * R_MOL * vs["temperature_k"] / vs["volume_m3"]
        elif miss == "volume_m3":
            vs[miss] = vs["moles"] * R_MOL * vs["temperature_k"] / vs["pressure_pa"]
        elif miss == "moles":
            vs[miss] = vs["pressure_pa"] * vs["volume_m3"] / (R_MOL * vs["temperature_k"])
        else:
            vs[miss] = vs["pressure_pa"] * vs["volume_m3"] / (vs["moles"] * R_MOL)
        return {
            "mode": "ideal_gas",
            "moles": _s8(vs["moles"]),
            "pressure_pa": _s8(vs["pressure_pa"]),
            "r_gas_j_mol_k": round(R_MOL, 10),
            "status": "valid",
            "task_id": tid,
            "temperature_k": _s8(vs["temperature_k"]),
            "volume_m3": _s8(vs["volume_m3"]),
        }
    return _fail(tid, "invalid", "BAD_CODATA_MODE")


def _fr(v: int | float) -> Fraction:
    return Fraction(v) if type(v) is int else Fraction(str(v))


def _fround(v: Fraction, places: int) -> float:
    r = float(round(v, places))
    return 0.0 if r == 0.0 else r


def _dec(v: int | float) -> Decimal:
    return Decimal(v) if type(v) is int else Decimal(str(v))


def _dround(v: Decimal, places: int) -> float:
    return _fround(Fraction(v), places)


_PI_D = Decimal("3.14159265358979323846264338327950288419716939937510")


def _v_baro(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-elevation-pressure-baro-calc"
    sp = obj.get("baro_altitude")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    ef_v, em_v = sp.get("field_elevation_ft"), sp.get("field_elevation_m")
    ai_v, ah_v = sp.get("altimeter_inhg"), sp.get("altimeter_hpa")
    oat_v = sp.get("oat_c")
    if (ef_v is None and em_v is None) or (ai_v is None and ah_v is None) or oat_v is None:
        return _fail(tid, "needs_more_data", "MISSING_BARO_FIELDS")
    if ef_v is not None and em_v is not None:
        return _fail(tid, "invalid", "CONFLICTING_ELEV_UNITS")
    if ai_v is not None and ah_v is not None:
        return _fail(tid, "invalid", "CONFLICTING_PRESSURE_UNITS")
    if not _num(oat_v) or not (-90.0 <= float(oat_v) <= 70.0):
        return _fail(tid, "invalid", "BAD_OAT_C")
    raw_e = ef_v if ef_v is not None else em_v
    if not _num(raw_e):
        return _fail(tid, "invalid", "BAD_ELEVATION")
    ft_m = Fraction(3048, 10000)
    ef = _fr(ef_v) if ef_v is not None else _fr(em_v) / ft_m
    if not (Fraction(-1500) <= ef <= Fraction(30000)):
        return _fail(tid, "invalid", "ELEVATION_OUT_OF_RANGE")
    if ai_v is not None:
        pin_f = _pos(ai_v)
        if pin_f is None or not (25.0 <= pin_f <= 33.0):
            return _fail(tid, "invalid", "BAD_ALTIMETER")
        pin = _fr(ai_v)
    else:
        php_f = _pos(ah_v)
        if php_f is None or not (850.0 <= php_f <= 1100.0):
            return _fail(tid, "invalid", "BAD_ALTIMETER")
        pin = _fr(ah_v) / Fraction(33863886666667, 1000000000000)
    pa = ef + (Fraction(2992, 100) - pin) * 1000
    isa = max(Fraction(-565, 10), Fraction(15) - Fraction(198, 100000) * pa)
    dev = _fr(oat_v) - isa
    da = pa + Fraction(1188, 10) * dev
    return {
        "density_altitude_ft": _fround(da, 2),
        "density_altitude_m": _fround(da * ft_m, 2),
        "isa_deviation_c": _fround(dev, 3),
        "isa_temp_c": _fround(isa, 3),
        "pressure_altitude_ft": _fround(pa, 2),
        "pressure_altitude_m": _fround(pa * ft_m, 2),
        "status": "valid",
        "task_id": tid,
    }


_B32 = "0123456789bcdefghjkmnpqrstuvwxyz"
_B32_MAP = {c: i for i, c in enumerate(_B32)}


def _gh_bits_to_code(lat_bits: int, lon_bits: int, n_lat: int, n_lon: int) -> str:
    total = n_lat + n_lon
    acc = 0
    for k in range(total):
        if k % 2 == 0:
            shift = n_lon - 1 - (k // 2)
            bit = (lon_bits >> shift) & 1
        else:
            shift = n_lat - 1 - (k // 2)
            bit = (lat_bits >> shift) & 1
        acc = (acc << 1) | bit
    prec = total // 5
    chars = [_B32[(acc >> (5 * (prec - 1 - i))) & 31] for i in range(prec)]
    return "".join(chars)


def _v_geohash(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-geohash-encode-decode-bbox"
    sp = obj.get("geohash_op")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")

    if sp.get("geohash") is not None:
        if any(sp.get(k) is not None for k in ("lat", "lon", "precision")):
            return _fail(tid, "invalid", "CONFLICTING_GEOHASH_FIELDS")
        gh = sp["geohash"]
        if not isinstance(gh, str) or not (1 <= len(gh) <= 12) or any(c not in _B32_MAP for c in gh):
            return _fail(tid, "invalid", "BAD_GEOHASH")
        prec = len(gh)
    elif "lat" in sp and "lon" in sp:
        lt, ln, prec = sp.get("lat"), sp.get("lon"), sp.get("precision", 7)
        if not _num(lt) or not _num(ln) or type(prec) is not int or not (1 <= prec <= 12):
            return _fail(tid, "invalid", "BAD_GEOHASH_INPUT")
        ltf, lnf = float(lt), float(ln)
        if not (-90.0 <= ltf <= 90.0) or not (-180.0 <= lnf <= 180.0):
            return _fail(tid, "invalid", "COORDS_OUT_OF_RANGE")
        # Independent exact-rational integer-grid encoding (avoids float64 +90/+180 rounding loss)
        nbits = prec * 5
        n_lon = (nbits + 1) // 2
        n_lat = nbits // 2
        li = min((1 << n_lat) - 1, int(((Fraction(ltf) + 90) * (1 << n_lat)) // 180))
        lo = min((1 << n_lon) - 1, int(((Fraction(lnf) + 180) * (1 << n_lon)) // 360))
        gh = _gh_bits_to_code(li, lo, n_lat, n_lon)
    else:
        return _fail(tid, "needs_more_data", "MISSING_GEOHASH_OR_COORDS")

    # Independent bit-deinterleave decode + integer neighbor offsets
    nbits = prec * 5
    n_lon = (nbits + 1) // 2
    n_lat = nbits // 2
    full = 0
    for c in gh:
        full = (full << 5) | _B32_MAP[c]
    lat_i = lon_i = 0
    for k in range(nbits):
        b = (full >> (nbits - 1 - k)) & 1
        if k % 2 == 0:
            lon_i = (lon_i << 1) | b
        else:
            lat_i = (lat_i << 1) | b
    lat_step = 180.0 / (1 << n_lat)
    lon_step = 360.0 / (1 << n_lon)
    lo_lat = -90.0 + lat_i * lat_step
    hi_lat = lo_lat + lat_step
    lo_lon = -180.0 + lon_i * lon_step
    hi_lon = lo_lon + lon_step
    max_lat_i = (1 << n_lat) - 1
    mod_lon = 1 << n_lon
    nbrs: dict[str, str | None] = {}
    for nm, (dy, dx) in (("n", (1, 0)), ("ne", (1, 1)), ("e", (0, 1)), ("se", (-1, 1)), ("s", (-1, 0)), ("sw", (-1, -1)), ("w", (0, -1)), ("nw", (1, -1))):
        ny = lat_i + dy
        if ny < 0 or ny > max_lat_i:
            nbrs[nm] = None
        else:
            nx = (lon_i + dx) % mod_lon
            nbrs[nm] = _gh_bits_to_code(ny, nx, n_lat, n_lon)
    return {
        "bbox": [round(lo_lat, 8), round(lo_lon, 8), round(hi_lat, 8), round(hi_lon, 8)],
        "center_lat": round(lo_lat + 0.5 * lat_step, 8),
        "center_lon": round(lo_lon + 0.5 * lon_step, 8),
        "geohash": gh,
        "lat_err": round(0.5 * lat_step, 8),
        "lon_err": round(0.5 * lon_step, 8),
        "neighbors": nbrs,
        "precision": prec,
        "status": "valid",
        "task_id": tid,
    }


def _v_weather(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-heat-index-wind-chill-calc"
    sp = obj.get("weather_thermal")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    recs = sp.get("records")
    if not isinstance(recs, list):
        return _fail(tid, "invalid", "BAD_RECORDS")
    if not recs:
        return _fail(tid, "needs_more_data", "EMPTY_RECORDS")
    out = []
    for r in recs:
        if not isinstance(r, dict) or not _num(r.get("temp_f")):
            return _fail(tid, "invalid", "BAD_RECORD_OBJ" if not isinstance(r, dict) else "BAD_TEMP_F")
        t = float(r["temp_f"])
        if not (-120.0 <= t <= 160.0):
            return _fail(tid, "invalid", "TEMP_OUT_OF_RANGE")
        hi, hir = None, "out_of_regime"
        with localcontext() as ctx:
            ctx.prec = 50
            td = _dec(r["temp_f"])
            if r.get("rh_pct") is not None:
                if not _num(r["rh_pct"]) or not (0.0 <= float(r["rh_pct"]) <= 100.0):
                    return _fail(tid, "invalid", "BAD_RH_PCT")
                hd = _dec(r["rh_pct"])
                if td >= Decimal(80):
                    smp = Decimal("0.5") * (td + Decimal(61) + Decimal("1.2") * (td - Decimal(68)) + Decimal("0.094") * hd)
                    avg = Decimal("0.5") * (smp + td)
                    if avg < Decimal(80):
                        hi, hir = _dround(avg, 3), "steadman_simple"
                    else:
                        # Horner form in hd for independent evaluation
                        c0 = Decimal("-42.379") + td * (Decimal("2.04901523") - Decimal("0.00683783") * td)
                        c1 = Decimal("10.14333127") + td * (Decimal("-0.22475541") + Decimal("0.00122874") * td)
                        c2 = Decimal("-0.05481717") + td * (Decimal("0.00085282") - Decimal("0.00000199") * td)
                        v = c0 + hd * (c1 + hd * c2)
                        if hd < Decimal(13) and Decimal(80) <= td <= Decimal(112):
                            v -= ((Decimal(13) - hd) * Decimal("0.25")) * ((Decimal(17) - abs(td - Decimal(95))) / Decimal(17)).sqrt()
                        elif hd > Decimal(85) and Decimal(80) <= td <= Decimal(87):
                            v += ((hd - Decimal(85)) * Decimal("0.1")) * ((Decimal(87) - td) * Decimal("0.2"))
                        hi, hir = _dround(v, 3), "rothfusz"
            wc, wcr = None, "out_of_regime"
            if r.get("wind_mph") is not None:
                w = _nneg(r["wind_mph"])
                if w is None or w > 300.0:
                    return _fail(tid, "invalid", "BAD_WIND_MPH")
                if td <= Decimal(50) and w > 3.0:
                    wd = _dec(r["wind_mph"])
                    p = (Decimal("0.16") * wd.ln()).exp()
                    wc, wcr = _dround(Decimal("35.74") + Decimal("0.6215") * td + (Decimal("0.4275") * td - Decimal("35.75")) * p, 3), "nws_wind_chill"
        out.append({"heat_index_f": hi, "heat_index_regime": hir, "temp_f": t, "wind_chill_f": wc, "wind_chill_regime": wcr})
    return {"record_count": len(out), "records": out, "status": "valid", "task_id": tid}


def _v_orbital(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-orbital-kepler-vis-viva-calc"
    sp = obj.get("orbital_kepler")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    mu = _pos(sp.get("mu_km3_s2"))
    if mu is None:
        return _fail(tid, "invalid", "BAD_MU")
    m = sp.get("mode", "ellipse")
    with localcontext() as ctx:
        ctx.prec = 50
        mud = Decimal(float(mu))
        if m == "ellipse":
            a, e = _pos(sp.get("semi_major_axis_km")), _nneg(sp.get("eccentricity"))
            if a is None or e is None or e >= 1.0:
                return _fail(tid, "invalid", "BAD_ORBIT_PARAMS")
            ad, ed = Decimal(float(a)), Decimal(float(e))
            rp, ra = ad * (Decimal(1) - ed), ad * (Decimal(1) + ed)
            h = (mud * ad * (Decimal(1) - ed) * (Decimal(1) + ed)).sqrt()
            return {
                "apoapsis_km": _dround(ra, 6),
                "mode": "ellipse",
                "periapsis_km": _dround(rp, 6),
                "period_s": _dround(Decimal(2) * _PI_D * ad * (ad / mud).sqrt(), 4),
                "specific_angular_momentum_km2_s": _dround(h, 6),
                "status": "valid",
                "task_id": tid,
                "v_apoapsis_km_s": _dround(h / ra, 6),
                "v_periapsis_km_s": _dround(h / rp, 6),
            }
        if m == "hohmann":
            r1, r2 = _pos(sp.get("r1_km")), _pos(sp.get("r2_km"))
            if r1 is None or r2 is None or r1 == r2:
                return _fail(tid, "invalid", "BAD_HOHMANN_RADII")
            r1d, r2d = Decimal(float(r1)), Decimal(float(r2))
            at = Decimal("0.5") * (r1d + r2d)
            v1, v2 = (mud / r1d).sqrt(), (mud / r2d).sqrt()
            vt1 = (mud * r2d / (r1d * at)).sqrt()
            vt2 = (mud * r1d / (r2d * at)).sqrt()
            dv1, dv2 = abs(vt1 - v1), abs(v2 - vt2)
            return {
                "dv1_km_s": _dround(dv1, 6),
                "dv2_km_s": _dround(dv2, 6),
                "dv_total_km_s": _dround(dv1 + dv2, 6),
                "mode": "hohmann",
                "status": "valid",
                "task_id": tid,
                "transfer_semi_major_axis_km": _dround(at, 6),
                "transfer_time_s": _dround(_PI_D * at * (at / mud).sqrt(), 4),
            }
    return _fail(tid, "invalid", "BAD_ORBIT_MODE")


def _v_pcb(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-pcb-microstrip-impedance-calc"
    sp = obj.get("pcb_impedance")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    g, er, w, t = sp.get("geometry"), _pos(sp.get("er")), _pos(sp.get("w_mil")), _pos(sp.get("t_mil"))
    if er is None or er < 1.0 or w is None or t is None:
        return _fail(tid, "invalid", "BAD_PCB_PARAMS")
    with localcontext() as ctx:
        ctx.prec = 50
        erd, wd, td = _dec(sp["er"]), _dec(sp["w_mil"]), _dec(sp["t_mil"])
        if g == "microstrip":
            h = _pos(sp.get("h_mil"))
            if h is None:
                return _fail(tid, "invalid", "BAD_H_MIL")
            hd = _dec(sp["h_mil"])
            rat = Decimal("5.98") * hd / (Decimal("0.8") * wd + td)
            if rat <= Decimal(1):
                return _fail(tid, "invalid", "GEOMETRY_OUT_OF_MODEL_BOUNDS")
            eeff = Decimal("0.5") * (erd + Decimal(1) + (erd - Decimal(1)) / (Decimal(1) + Decimal(12) * hd / wd).sqrt())
            return {
                "e_eff": _dround(eeff, 6),
                "geometry": "microstrip",
                "prop_delay_ps_in": _dround(Decimal("84.72") * eeff.sqrt(), 4),
                "status": "valid",
                "task_id": tid,
                "z0_ohm": _dround(Decimal(87) * rat.ln() / (erd + Decimal("1.41")).sqrt(), 4),
            }
        if g == "stripline":
            b = _pos(sp.get("b_mil"))
            if b is None or b <= t:
                return _fail(tid, "invalid", "BAD_B_MIL")
            bd = _dec(sp["b_mil"])
            arg = Decimal(4) * bd / (Decimal("0.67") * _PI_D * (Decimal("0.8") * wd + td))
            if arg <= Decimal(1):
                return _fail(tid, "invalid", "GEOMETRY_OUT_OF_MODEL_BOUNDS")
            return {
                "e_eff": _dround(erd, 6),
                "geometry": "stripline",
                "prop_delay_ps_in": _dround(Decimal("84.72") * erd.sqrt(), 4),
                "status": "valid",
                "task_id": tid,
                "z0_ohm": _dround(Decimal(60) * arg.ln() / erd.sqrt(), 4),
            }
    return _fail(tid, "invalid", "BAD_PCB_GEOMETRY")


def _v_ph(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-ph-henderson-hasselbalch-calc"
    sp = obj.get("buffer_ph")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    m, pka = sp.get("mode"), sp.get("pka")
    if not _num(pka) or not (-2.0 <= float(pka) <= 16.0):
        return _fail(tid, "invalid", "BAD_PKA")
    pf = float(pka)
    ka = math.pow(10.0, -pf)
    if m == "buffer":
        ca, cb = _pos(sp.get("acid_m")), _pos(sp.get("base_m"))
        if ca is None or cb is None:
            return _fail(tid, "invalid", "BAD_CONCENTRATIONS")
        ph = pf + math.log10(cb / ca)
        hp = math.pow(10.0, -ph)
        beta = math.log(10.0) * (1e-14 / hp + hp + (ca + cb) * ka * hp / ((ka + hp) ** 2))
        return {"buffer_capacity_beta": round(beta, 6), "h_plus_m": _s8(hp), "mode": "buffer", "ph": round(ph, 6), "status": "valid", "task_id": tid}
    if m == "weak_acid":
        c = _pos(sp.get("concentration_m"))
        if c is None:
            return _fail(tid, "invalid", "BAD_CONCENTRATION")
        # Independent rationalized quadratic root: 2*Ka*C / (Ka + sqrt(Ka^2 + 4*Ka*C))
        hp = (2.0 * ka * c) / (ka + math.sqrt(ka * ka + 4.0 * ka * c))
        return {"dissociation_pct": round(100.0 * hp / c, 4), "h_plus_m": _s8(hp), "mode": "weak_acid", "ph": round(-math.log10(hp), 6), "status": "valid", "task_id": tid}
    return _fail(tid, "invalid", "BAD_PH_MODE")


def _v_decay(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-radioactive-decay-activity-calc"
    sp = obj.get("decay_activity")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    hl, a0, t = _pos(sp.get("half_life_s")), _pos(sp.get("initial_activity_bq")), _nneg(sp.get("elapsed_s"))
    if hl is None or a0 is None or t is None:
        return _fail(tid, "invalid", "BAD_DECAY_PARAMS")
    lam = math.log(2.0) / hl
    with localcontext() as ctx:
        ctx.prec = 50
        t_fr, hl_fr = _fr(sp["elapsed_s"]), _fr(sp["half_life_s"])
        q, rem = divmod(t_fr, hl_fr)
        if q >= 1300:
            frac_d = Decimal(0)
        else:
            pow2_inv = Decimal(1) / Decimal(1 << int(q))
            rem_f = Decimal(rem.numerator) / Decimal(rem.denominator) / (Decimal(hl_fr.numerator) / Decimal(hl_fr.denominator))
            frac_d = pow2_inv * (-rem_f * Decimal(2).ln()).exp()
        at_d = _dec(sp["initial_activity_bq"]) * frac_d
        frac_out = _dround(frac_d, 8)
        at_out = _s8(float(at_d))
    spa = None
    if sp.get("molar_mass_g_mol") is not None:
        mm = _pos(sp["molar_mass_g_mol"])
        if mm is None:
            return _fail(tid, "invalid", "BAD_MOLAR_MASS")
        spa = _s8(lam * N_AVOG / mm)
    rat = er2 = None
    if any(sp.get(k) is not None for k in ("r1_m", "r2_m", "exposure_rate_1")):
        r1, r2 = _pos(sp.get("r1_m")), _pos(sp.get("r2_m"))
        if r1 is None or r2 is None:
            return _fail(tid, "invalid", "BAD_DISTANCES")
        rat = round((r1 / r2) ** 2, 6)
        if sp.get("exposure_rate_1") is not None:
            e1 = _pos(sp["exposure_rate_1"])
            if e1 is None:
                return _fail(tid, "invalid", "BAD_EXPOSURE_RATE")
            er2 = round(e1 * (r1 / r2) ** 2, 6)
    return {
        "decay_constant_s_inv": _s8(lam),
        "exposure_rate_2": er2,
        "inverse_square_ratio": rat,
        "remaining_activity_bq": at_out,
        "remaining_fraction": frac_out,
        "specific_activity_bq_g": spa,
        "status": "valid",
        "task_id": tid,
    }


def _v_rel(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-reliability-mtbf-weibull-calc"
    sp = obj.get("reliability_calc")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    m = sp.get("mode")
    if m == "mtbf":
        uh, fl = sp.get("unit_hours"), sp.get("failures")
        if not isinstance(uh, list):
            return _fail(tid, "invalid", "BAD_UNIT_HOURS")
        if not uh:
            return _fail(tid, "needs_more_data", "EMPTY_UNIT_HOURS")
        vals = [_pos(x) for x in uh]
        if any(v is None for v in vals):
            return _fail(tid, "invalid", "BAD_HOUR_VALUE")
        if type(fl) is not int or not 1 <= fl <= 2**53 - 1:
            return _fail(tid, "invalid", "BAD_FAILURES")
        ttt_f = sum((_fr(x) for x in uh), Fraction(0))
        mt_f = ttt_f / fl
        return {"failure_rate_per_hr": _s8(float(Fraction(fl) / ttt_f)), "failures": fl, "mode": "mtbf", "mtbf_hours": _fround(mt_f, 6), "status": "valid", "task_id": tid, "total_time_on_test": _fround(ttt_f, 6)}
    if m == "system":
        sr = sp.get("series_reliabilities")
        if sr is not None:
            if any(sp.get(k) is not None for k in ("k", "n", "component_r")):
                return _fail(tid, "invalid", "CONFLICTING_SYSTEM_FIELDS")
            if not isinstance(sr, list) or not sr:
                return _fail(tid, "invalid", "BAD_SERIES_LIST")
            p = 1.0
            for x in sr:
                if not _num(x) or not (0.0 <= float(x) <= 1.0):
                    return _fail(tid, "invalid", "BAD_RELIABILITY_PROB")
                p *= float(x)
            return {"mode": "system", "series_reliability": round(p, 8), "status": "valid", "task_id": tid}
        k, n, cr = sp.get("k"), sp.get("n"), sp.get("component_r")
        if k is not None and n is not None and cr is not None:
            if type(k) is not int or type(n) is not int or not (1 <= k <= n <= 100):
                return _fail(tid, "invalid", "BAD_K_OF_N")
            if not _num(cr) or not (0.0 <= float(cr) <= 1.0):
                return _fail(tid, "invalid", "BAD_RELIABILITY_PROB")
            # Count integer success paths over one common denominator.
            p = _fr(cr)
            yes, no = p.numerator, p.denominator - p.numerator
            paths = [1]
            for _ in range(n):
                paths = [a * no + b * yes for a, b in zip(paths + [0], [0] + paths)]
            tail = Fraction(sum(paths[k:]), p.denominator**n)
            return {"k": k, "k_of_n_reliability": _fround(tail, 8), "mode": "system", "n": n, "status": "valid", "task_id": tid}
        return _fail(tid, "needs_more_data", "MISSING_SYSTEM_SPEC")
    if m == "weibull":
        et, bt, t = _pos(sp.get("eta")), _pos(sp.get("beta")), _nneg(sp.get("t"))
        if et is None or bt is None or t is None:
            return _fail(tid, "invalid", "BAD_WEIBULL_PARAMS")
        return {
            "b10_life": round(et * math.pow(-math.log(0.9), 1.0 / bt), 6),
            "beta": bt,
            "eta": et,
            "mode": "weibull",
            "reliability_at_t": 0.0 if t > et and bt * math.log(t / et) > 7 else round(math.exp(-math.pow(t / et, bt)), 8),
            "status": "valid",
            "task_id": tid,
        }
    return _fail(tid, "invalid", "BAD_RELIABILITY_MODE")


def _v_rocket(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-rocket-tsiolkovsky-isp-calc"
    sp = obj.get("rocket_stages")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    pl, sts = _nneg(sp.get("payload_kg")), sp.get("stages")
    if pl is None or not isinstance(sts, list):
        return _fail(tid, "invalid", "BAD_ROCKET_SPEC")
    if not sts:
        return _fail(tid, "needs_more_data", "EMPTY_STAGES")
    ps = []
    for s in sts:
        if not isinstance(s, dict):
            return _fail(tid, "invalid", "BAD_STAGE_OBJ")
        d, pr, isp, th = _pos(s.get("dry_kg")), _pos(s.get("prop_kg")), _pos(s.get("isp_s")), _pos(s.get("thrust_n"))
        if None in (d, pr, isp, th):
            return _fail(tid, "invalid", "BAD_STAGE_PARAMS")
        ps.append((d, pr, isp, th))
    # Independent forward computation via exact Fraction suffix sums + 50-digit Decimal ln
    with localcontext() as ctx:
        ctx.prec = 50
        g0_d = Decimal("9.80665")
        pl_f = _fr(sp["payload_kg"])
        ps_f = [(_fr(s["dry_kg"]), _fr(s["prop_kg"]), _dec(s["isp_s"]), _dec(s["thrust_n"])) for s in sts]
        sout = []
        tdv = Decimal(0)
        for i, (df, prf, isp_d, th_d) in enumerate(ps_f):
            above = pl_f + sum((x[0] + x[1] for x in ps_f[i + 1 :]), Fraction(0))
            m0_f = above + df + prf
            mf_f = above + df
            m0_d = Decimal(m0_f.numerator) / Decimal(m0_f.denominator)
            mf_d = Decimal(mf_f.numerator) / Decimal(mf_f.denominator)
            pr_d = Decimal(prf.numerator) / Decimal(prf.denominator)
            dv = isp_d * g0_d * (m0_d / mf_d).ln()
            tdv += dv
            sout.append(
                {
                    "burn_time_s": _dround(pr_d * isp_d * g0_d / th_d, 4),
                    "delta_v_m_s": _dround(dv, 4),
                    "initial_mass_kg": _fround(m0_f, 4),
                    "prop_mass_fraction": _fround(prf / (df + prf), 6),
                    "stage": i + 1,
                    "twr": _dround(th_d / (m0_d * g0_d), 6),
                }
            )
        return {
            "liftoff_mass_kg": sout[0]["initial_mass_kg"],
            "liftoff_twr": sout[0]["twr"],
            "stage_count": len(sout),
            "stages": sout,
            "status": "valid",
            "task_id": tid,
            "total_delta_v_m_s": _dround(tdv, 4),
        }


_SI_DIMS = {
    "g": (1, 0, 0, 0, 0, 0, 0), "m": (0, 1, 0, 0, 0, 0, 0), "s": (0, 0, 1, 0, 0, 0, 0),
    "A": (0, 0, 0, 1, 0, 0, 0), "K": (0, 0, 0, 0, 1, 0, 0), "mol": (0, 0, 0, 0, 0, 1, 0),
    "cd": (0, 0, 0, 0, 0, 0, 1), "1": (0, 0, 0, 0, 0, 0, 0), "rad": (0, 0, 0, 0, 0, 0, 0),
    "Hz": (0, 0, -1, 0, 0, 0, 0), "N": (1, 1, -2, 0, 0, 0, 0), "Pa": (1, -1, -2, 0, 0, 0, 0),
    "J": (1, 2, -2, 0, 0, 0, 0), "W": (1, 2, -3, 0, 0, 0, 0), "C": (0, 0, 1, 1, 0, 0, 0),
    "V": (1, 2, -3, -1, 0, 0, 0), "F": (-1, -2, 4, 2, 0, 0, 0), "Ohm": (1, 2, -3, -2, 0, 0, 0),
    "S": (-1, -2, 3, 2, 0, 0, 0), "Wb": (1, 2, -2, -1, 0, 0, 0), "T": (1, 0, -2, -1, 0, 0, 0),
    "H": (1, 2, -2, -2, 0, 0, 0), "L": (0, 3, 0, 0, 0, 0, 0),
}
_PREFS = ("da", "Y", "Z", "E", "P", "T", "G", "M", "k", "h", "d", "c", "m", "u", "n", "p", "f", "a")


def _ucum_vec(expr: str) -> list[int] | None:
    s = expr.strip()
    if not s or " " in s or s[0] in "./" or s[-1] in "./":
        return None
    parts = re.split(r"([./])", s)
    if len(parts) % 2 == 0:
        return None
    vec = [0] * 7
    sign = 1
    for idx, tok in enumerate(parts):
        if idx % 2 == 1:
            sign = 1 if tok == "." else -1
            continue
        m = re.fullmatch(r"([A-Za-z]+|1)([+-]?[0-9]{1,4})?", tok)
        if not m:
            return None
        sym, ex = m.group(1), int(m.group(2)) if m.group(2) else 1
        bv = _SI_DIMS.get(sym)
        if bv is None:
            for p in _PREFS:
                if sym.startswith(p) and sym[len(p) :] in _SI_DIMS and sym[len(p) :] != "1":
                    bv = _SI_DIMS[sym[len(p) :]]
                    break
        if bv is None:
            return None
        for j in range(7):
            vec[j] += sign * ex * bv[j]
    return vec


def _v_ucum(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-si-ucum-dimensional-check"
    sp = obj.get("ucum_dim")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    lhs, rhs = sp.get("lhs"), sp.get("rhs")
    if lhs is None or rhs is None:
        return _fail(tid, "needs_more_data", "MISSING_UCUM_SIDE")
    if not isinstance(lhs, str) or not isinstance(rhs, str):
        return _fail(tid, "invalid", "BAD_UCUM_TYPE")
    vl, vr = _ucum_vec(lhs), _ucum_vec(rhs)
    if vl is None or vr is None:
        return _fail(tid, "invalid", "INVALID_UCUM_UNIT")
    return {"consistent": vl == vr, "lhs_vector": vl, "rhs_vector": vr, "status": "valid", "task_id": tid}


def _v_traverse(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-surveying-traverse-compass-rule"
    sp = obj.get("survey_traverse")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    cs = sp.get("courses")
    if not isinstance(cs, list):
        return _fail(tid, "invalid", "BAD_COURSES")
    if len(cs) < 3:
        return _fail(tid, "needs_more_data", "INSUFFICIENT_COURSES")
    sn, se = sp.get("start_northing", 0.0), sp.get("start_easting", 0.0)
    if not _num(sn) or not _num(se):
        return _fail(tid, "invalid", "BAD_START_COORDS")
    am = None
    if sp.get("interior_angles_deg") is not None:
        angs = sp["interior_angles_deg"]
        if not isinstance(angs, list) or len(angs) != len(cs):
            return _fail(tid, "invalid", "BAD_INTERIOR_ANGLES")
        avs = []
        for a in angs:
            v = _pos(a)
            if v is None or v >= 360.0:
                return _fail(tid, "invalid", "BAD_ANGLE_VALUE")
            avs.append(v)
        am = round(sum(avs) - (len(cs) - 2) * 180.0, 6)
    ds_d, azs_d = [], []
    for c in cs:
        if not isinstance(c, dict):
            return _fail(tid, "invalid", "BAD_COURSE_OBJ")
        d, az = _pos(c.get("distance")), c.get("azimuth_deg")
        if d is None or not _num(az) or not (0.0 <= float(az) < 360.0):
            return _fail(tid, "invalid", "BAD_COURSE_PARAMS")
        ds_d.append(_dec(c["distance"]))
        azs_d.append(_dec(az))

    def _cs_deg(a_deg: Decimal) -> tuple[Decimal, Decimal]:
        # Independent quadrant-reduced 50-digit trig with exact cardinal axes
        if a_deg == Decimal(0):
            return Decimal(1), Decimal(0)
        if a_deg == Decimal(90):
            return Decimal(0), Decimal(1)
        if a_deg == Decimal(180):
            return Decimal(-1), Decimal(0)
        if a_deg == Decimal(270):
            return Decimal(0), Decimal(-1)
        q_idx = int(a_deg // Decimal(90))
        rem = a_deg - Decimal(q_idx * 90)
        rad = rem * _PI_D / Decimal(180)
        r2 = rad * rad
        cs_v, sn_v = Decimal(1), rad
        ct, st = Decimal(1), rad
        k = 1
        while abs(ct) >= Decimal("1e-45") or abs(st) >= Decimal("1e-45"):
            ct = -ct * r2 / Decimal((2 * k - 1) * (2 * k))
            st = -st * r2 / Decimal((2 * k) * (2 * k + 1))
            cs_v += ct
            sn_v += st
            k += 1
        if q_idx == 0:
            return cs_v, sn_v
        if q_idx == 1:
            return -sn_v, cs_v
        if q_idx == 2:
            return -cs_v, -sn_v
        return sn_v, -cs_v

    with localcontext() as ctx:
        ctx.prec = 50
        perim = sum(ds_d, Decimal(0))
        lats, deps = [], []
        for d_v, az_v in zip(ds_d, azs_d):
            cv, sv = _cs_deg(az_v)
            lats.append(d_v * cv)
            deps.append(d_v * sv)
        en, ee = sum(lats, Decimal(0)), sum(deps, Decimal(0))
        lm = (en * en + ee * ee).sqrt()
        cn, ce = _dec(sn), _dec(se)
        stns = []
        for d_v, la, de in zip(ds_d, lats, deps):
            cn += la - en * d_v / perim
            ce += de - ee * d_v / perim
            stns.append({"easting": _dround(ce, 6), "northing": _dround(cn, 6)})
        return {
            "angular_misclosure_deg": am,
            "balanced_stations": stns,
            "course_count": len(ds_d),
            "linear_misclosure": _dround(lm, 6),
            "perimeter": _dround(perim, 6),
            "precision_denominator": _dround(perim / lm, 2) if lm > Decimal("1e-12") else None,
            "status": "valid",
            "sum_departure": _dround(ee, 6),
            "sum_latitude": _dround(en, 6),
            "task_id": tid,
        }


def _v_crs(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-crs-epsg-axis-order-audit"
    sp = obj.get("crs_audit")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    crs, coords = sp.get("crs"), sp.get("coords")
    if crs not in ("EPSG:4326", "OGC:CRS84", "EPSG:3857"):
        return _fail(tid, "invalid", "UNSUPPORTED_CRS")
    if not isinstance(coords, list):
        return _fail(tid, "invalid", "BAD_COORDS_LIST")
    if not coords:
        return _fail(tid, "needs_more_data", "EMPTY_COORDS")
    issues = []
    wm = 20037508.342789244
    for i, pt in enumerate(coords):
        if not isinstance(pt, list) or len(pt) != 2 or not _num(pt[0]) or not _num(pt[1]):
            return _fail(tid, "invalid", "MALFORMED_COORD_PAIR")
        a, b = float(pt[0]), float(pt[1])
        if crs == "EPSG:4326":
            if abs(a) > 90.0:
                issues.append({"index": i, "reason": "LIKELY_SWAPPED_AXES" if abs(a) <= 180.0 and abs(b) <= 90.0 else "IMPOSSIBLE_LATITUDE"})
            elif abs(b) > 180.0:
                issues.append({"index": i, "reason": "IMPOSSIBLE_LONGITUDE"})
        elif crs == "OGC:CRS84":
            if abs(b) > 90.0:
                issues.append({"index": i, "reason": "LIKELY_SWAPPED_AXES" if abs(b) <= 180.0 and abs(a) <= 90.0 else "IMPOSSIBLE_LATITUDE"})
            elif abs(a) > 180.0:
                issues.append({"index": i, "reason": "IMPOSSIBLE_LONGITUDE"})
        else:
            if abs(a) > wm or abs(b) > wm:
                issues.append({"index": i, "reason": "OUT_OF_WEBMERCATOR_BOUNDS"})
    ao = {"EPSG:4326": "lat-lon", "OGC:CRS84": "lon-lat", "EPSG:3857": "x-y-meters"}[crs]
    return {"axis_order": ao, "coord_count": len(coords), "crs": crs, "issue_count": len(issues), "issues": issues, "status": "valid", "task_id": tid, "valid_coords": not issues}


def _v_corridor(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-geofence-buffer-corridor-check"
    sp = obj.get("corridor_check")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    m = sp.get("mode", "planar")
    if m not in ("planar", "geodesic"):
        return _fail(tid, "invalid", "BAD_CORRIDOR_MODE")
    buf, corr, wps = _nneg(sp.get("buffer_m")), sp.get("corridor"), sp.get("waypoints")
    if buf is None or not isinstance(corr, list) or not isinstance(wps, list):
        return _fail(tid, "invalid", "BAD_CORRIDOR_SPEC")
    if len(corr) < 2 or not wps:
        return _fail(tid, "needs_more_data", "INSUFFICIENT_CORRIDOR_DATA")
    cpts = []
    for p in corr:
        if not isinstance(p, list) or len(p) != 2 or not _num(p[0]) or not _num(p[1]):
            return _fail(tid, "invalid", "BAD_CORRIDOR_POINT")
        x, y = float(p[0]), float(p[1])
        if m == "geodesic" and (not (-90.0 <= x <= 90.0) or not (-180.0 <= y <= 180.0)):
            return _fail(tid, "invalid", "BAD_LATLON")
        cpts.append((x, y))
    if m == "geodesic":
        l0 = sum(p[0] for p in cpts) / len(cpts)
        g0 = cpts[0][1]
        def delta(lon):
            d = lon - g0
            return d if abs(d) <= 180 else d - math.copysign(360, d)
        if abs(l0) > 85 or any(max(abs(x - l0), abs(delta(y))) > 0.5 for x, y in cpts):
            return _fail(tid, "invalid", "NOT_LOCAL_CORRIDOR")
        cl = math.cos(math.radians(l0))
        proj = lambda pt: (math.radians(delta(pt[1])) * 6371000.0 * cl, math.radians(pt[0] - l0) * 6371000.0)
        pc = [proj(p) for p in cpts]
    else:
        proj = lambda pt: pt
        pc = cpts
    outs = []
    mo = 0.0
    for w in wps:
        if not isinstance(w, dict):
            return _fail(tid, "invalid", "BAD_WAYPOINT_OBJ")
        ts, pt = w.get("ts"), w.get("pt")
        if not isinstance(ts, str) or not ts.strip() or not isinstance(pt, list) or len(pt) != 2 or not _num(pt[0]) or not _num(pt[1]):
            return _fail(tid, "invalid", "BAD_WAYPOINT")
        x, y = float(pt[0]), float(pt[1])
        if m == "geodesic":
            if not (-90.0 <= x <= 90.0) or not (-180.0 <= y <= 180.0):
                return _fail(tid, "invalid", "BAD_LATLON")
            if max(abs(x - l0), abs(delta(y))) > 0.5:
                return _fail(tid, "invalid", "NOT_LOCAL_CORRIDOR")
        px, py = proj((x, y))
        best = float("inf")
        for (ax, ay), (bx, by) in zip(pc, pc[1:]):
            dx, dy = bx - ax, by - ay
            d2 = dx * dx + dy * dy
            t = 0.0 if d2 == 0.0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / d2))
            best = min(best, math.dist((px, py), (ax + t * dx, ay + t * dy)))
        mo = max(mo, best)
        if best > buf + 1e-9:
            outs.append(ts)
    return {"all_in_corridor": not outs, "buffer_m": buf, "max_offset_m": round(mo, 4), "mode": m, "out_of_corridor_timestamps": outs, "status": "valid", "task_id": tid, "waypoint_count": len(wps)}


def _v_holt(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-exponential-smoothing-holt"
    sp = obj.get("holt_smooth")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    ser, a, b, h = sp.get("series"), sp.get("alpha"), sp.get("beta"), sp.get("horizon")
    if not isinstance(ser, list) or not _num(a) or not _num(b) or type(h) is not int:
        return _fail(tid, "invalid", "BAD_HOLT_PARAMS")
    if len(ser) < 2:
        return _fail(tid, "needs_more_data", "INSUFFICIENT_SERIES")
    af, bf = float(a), float(b)
    if not (0.0 < af <= 1.0) or not (0.0 <= bf <= 1.0) or not (1 <= h <= 100):
        return _fail(tid, "invalid", "HOLT_PARAMS_OUT_OF_RANGE")
    if not all(_num(x) for x in ser):
        return _fail(tid, "invalid", "BAD_SERIES_VALUE")
    ys = [float(x) for x in ser]
    L, T = ys[0], ys[1] - ys[0]
    sq_sum = abs_sum = pct_sum = 0.0
    has_zero = False
    for y in ys[1:]:
        yh = L + T
        e = y - yh
        sq_sum += e * e
        abs_sum += abs(e)
        if y == 0.0:
            has_zero = True
        else:
            pct_sum += abs(e / y) * 100.0
        nl = af * y + (1.0 - af) * yh
        T = bf * (nl - L) + (1.0 - bf) * T
        L = nl
    cnt = len(ys) - 1
    return {
        "final_level": round(L, 6),
        "final_trend": round(T, 6),
        "forecasts": [round(L + k * T, 6) for k in range(1, h + 1)],
        "mae": round(abs_sum / cnt, 6),
        "mape_pct": None if has_zero else round(pct_sum / cnt, 6),
        "rmse": round(math.sqrt(sq_sum / cnt), 6),
        "status": "valid",
        "task_id": tid,
    }


def _v_entity_sim(obj: dict[str, Any]) -> dict[str, Any]:
    tid = "std-entity-jaro-winkler-match"
    sp = obj.get("entity_similarity")
    if sp is None or sp == {}:
        return _fail(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _fail(tid, "invalid", "BAD_SPEC")
    thr, ps = sp.get("threshold"), sp.get("pairs")
    if not _num(thr) or not (0.0 <= float(thr) <= 1.0) or not isinstance(ps, list):
        return _fail(tid, "invalid", "BAD_SIMILARITY_SPEC")
    if not ps:
        return _fail(tid, "needs_more_data", "EMPTY_PAIRS")
    if len(ps) > 32:
        return _fail(tid, "invalid", "TOO_MANY_PAIRS")
    tf = float(thr)

    def jw(s1: str, s2: str) -> float:
        if s1 == s2:
            return 1.0
        n1, n2 = len(s1), len(s2)
        if not n1 or not n2:
            return 0.0
        w = max(0, max(n1, n2) // 2 - 1)
        u2 = [False] * n2
        a_m, b_m = [], []
        for i, c in enumerate(s1):
            for j in range(max(0, i - w), min(n2, i + w + 1)):
                if not u2[j] and s2[j] == c:
                    u2[j] = True
                    a_m.append(c)
                    break
        if not a_m:
            return 0.0
        b_m = [s2[j] for j in range(n2) if u2[j]]
        tr = sum(1 for x, y in zip(a_m, b_m) if x != y)
        m = len(a_m)
        j_sc = (m / n1 + m / n2 + (m - tr / 2.0) / m) / 3.0
        pref = 0
        for x, y in zip(s1[:4], s2[:4]):
            if x == y:
                pref += 1
            else:
                break
        return j_sc + 0.1 * pref * (1.0 - j_sc)

    def lev_s(s1: str, s2: str) -> float:
        if s1 == s2:
            return 1.0
        m, n = len(s1), len(s2)
        if not m or not n:
            return 0.0
        # Full 2D matrix (independent from 1D rolling DP in render.py)
        mat = [[0] * (n + 1) for _ in range(m + 1)]
        for i in range(m + 1):
            mat[i][0] = i
        for j in range(n + 1):
            mat[0][j] = j
        for i in range(1, m + 1):
            for j in range(1, n + 1):
                mat[i][j] = min(mat[i - 1][j] + 1, mat[i][j - 1] + 1, mat[i - 1][j - 1] + (0 if s1[i - 1] == s2[j - 1] else 1))
        return 1.0 - mat[m][n] / max(m, n)

    out = []
    for p in ps:
        if not isinstance(p, dict) or not isinstance(p.get("a"), str) or not isinstance(p.get("b"), str):
            return _fail(tid, "invalid", "BAD_PAIR_OBJ")
        a, b = p["a"], p["b"]
        if not a.strip() or not b.strip() or max(len(a),len(b)) > 256:
            return _fail(tid, "invalid", "BAD_NAME_LENGTH")
        j_val = jw(a.lower(), b.lower())
        l_val = lev_s(a.lower(), b.lower())
        ta, tb = set(re.findall(r"[^\W_]+", a.lower())), set(re.findall(r"[^\W_]+", b.lower()))
        jac = float(a == b) if (not ta and not tb) else len(ta & tb) / len(ta | tb)
        out.append({"a": a, "b": b, "jaro_winkler": round(j_val, 6), "match": j_val >= tf, "norm_levenshtein": round(l_val, 6), "token_jaccard": round(jac, 6)})
    return {"match_count": sum(1 for x in out if x["match"]), "pair_count": len(out), "pairs": out, "status": "valid", "task_id": tid, "threshold": tf}


VERIFIERS = {
    "std-codata-2022-constants-calc": _v_codata,
    "std-elevation-pressure-baro-calc": _v_baro,
    "std-geohash-encode-decode-bbox": _v_geohash,
    "std-heat-index-wind-chill-calc": _v_weather,
    "std-orbital-kepler-vis-viva-calc": _v_orbital,
    "std-pcb-microstrip-impedance-calc": _v_pcb,
    "std-ph-henderson-hasselbalch-calc": _v_ph,
    "std-radioactive-decay-activity-calc": _v_decay,
    "std-reliability-mtbf-weibull-calc": _v_rel,
    "std-rocket-tsiolkovsky-isp-calc": _v_rocket,
    "std-si-ucum-dimensional-check": _v_ucum,
    "std-surveying-traverse-compass-rule": _v_traverse,
    "std-crs-epsg-axis-order-audit": _v_crs,
    "std-geofence-buffer-corridor-check": _v_corridor,
    "std-exponential-smoothing-holt": _v_holt,
    "std-entity-jaro-winkler-match": _v_entity_sim,
}


def check_runtime(input_text: str, output_text: str) -> list[str]:
    out_obj, oerr = _load_strict(output_text.strip())
    if oerr or not isinstance(out_obj, dict):
        return ["FIX: output must be one valid JSON object."]
    tid = out_obj.get("task_id")
    if not isinstance(tid, str) or tid not in TASK_SET:
        return ["FIX: task_id is missing or unsupported."]
    if out_obj.get("status") not in ("valid", "invalid", "needs_more_data"):
        return ["FIX: status is not one of the permitted states."]
    in_obj, ierr = _load_strict(input_text.strip())
    if ierr or not isinstance(in_obj, dict):
        return ["FIX: input must be one valid JSON object."]
    hits = [KEY_MAP[k] for k in in_obj if k in KEY_MAP]
    if len(hits) != 1 or hits[0] != tid:
        return ["FIX: task_id does not match the input payload key."]
    exp = VERIFIERS[tid](in_obj)
    if not _exact_eq(out_obj, exp):
        return ["FIX: computed output disagrees with deterministic verification."]
    return []


def check_grade(input_text: str, output_text: str, expected_obj: Any) -> list[str]:
    errs = check_runtime(input_text, output_text)
    if errs:
        return errs
    out_obj, oerr = _load_strict(output_text.strip())
    if oerr or not isinstance(out_obj, dict):
        return ["FIX: invalid output JSON."]
    if isinstance(expected_obj, str):
        expected_obj, eerr = _load_strict(expected_obj)
        if eerr:
            return ["FIX: invalid expected JSON."]
    if not _exact_eq(out_obj, expected_obj):
        return ["FIX: output does not match expected JSON."]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=["runtime", "grade"], default=None)
    ap.add_argument("--mode", choices=["runtime", "grade"], default=None)
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    ns = ap.parse_args(argv)
    mode = ns.phase or ns.mode
    if mode is None:
        print("FIX: specify runtime or grade mode.")
        return 1
    case_obj = json.loads(Path(ns.case).read_text(encoding="utf-8"))
    inp = case_obj.get("input", "")
    out = Path(ns.output).read_text(encoding="utf-8")
    errs = check_runtime(inp, out) if mode == "runtime" else check_grade(inp, out, case_obj.get("expected"))
    if errs:
        print("\n".join(errs))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
