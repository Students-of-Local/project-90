#!/usr/bin/env python3
"""Deterministic renderer for Suite 25 (7 bounded numerical tasks)."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP, localcontext
import json
import math
from pathlib import Path
from typing import Any

TASKS = (
    "std-polyline-frechet-hausdorff",
    "std-polyline5-polyline6-codec",
    "std-slippy-xyz-tms-mercator",
    "std-pump-affinity-laws-npsh",
    "std-transformer-kva-short-circuit",
    "std-wheatstone-rtd-pt100-table",
    "std-water-hardness-langelier-lsi",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "polyline_dist": "std-polyline-frechet-hausdorff",
    "polyline_codec": "std-polyline5-polyline6-codec",
    "tile_mercator": "std-slippy-xyz-tms-mercator",
    "pump_npsh": "std-pump-affinity-laws-npsh",
    "xfmr_fault": "std-transformer-kva-short-circuit",
    "rtd_pt100": "std-wheatstone-rtd-pt100-table",
    "water_lsi": "std-water-hardness-langelier-lsi",
}

_EARTH_R = 6371008.7714
_MERC_MAX = 20037508.342789244
_CVD_A = 3.9083e-3
_CVD_B = -5.775e-7
_CVD_C = -4.183e-12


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


def _num(v: Any, lo: float | None = None, hi: float | None = None, strict_lo: bool = False) -> float | None:
    if type(v) not in (int, float) or abs(v) > 1e15 or 0 < abs(v) < 1e-12:
        return None
    f = float(v)
    if not math.isfinite(f) or abs(f) > 1e15:
        return None
    if lo is not None and (f <= lo if strict_lo else f < lo):
        return None
    if hi is not None and f > hi:
        return None
    return f


def _pt2(v: Any) -> tuple[float, float] | None:
    if not isinstance(v, list) or len(v) != 2:
        return None
    x, y = _num(v[0]), _num(v[1])
    return (x, y) if x is not None and y is not None else None


# --- Discrete Hausdorff & Frechet Polyline Distances ---
def _great_circle_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    # atan2 stays conditioned near antipodes, where haversine rounds to one.
    dl = lon2 - lon1
    east = math.cos(lat2) * math.sin(dl)
    north = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dl)
    dot = math.sin(lat1) * math.sin(lat2) + math.cos(lat1) * math.cos(lat2) * math.cos(dl)
    return _EARTH_R * math.atan2(math.hypot(east, north), dot)


def _t_polyline_dist(raw: str) -> dict[str, Any]:
    tid = "std-polyline-frechet-hausdorff"
    sp = _sloads(raw).get("polyline_dist")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    mode = sp.get("mode", "planar")
    pa_raw, pb_raw = sp.get("line_a"), sp.get("line_b")
    if isinstance(pa_raw, list) and not pa_raw or isinstance(pb_raw, list) and not pb_raw:
        return _err(tid, "needs_more_data", "EMPTY_POLYLINE")
    if mode not in ("planar", "geodesic") or not isinstance(pa_raw, list) or not isinstance(pb_raw, list) or len(pa_raw) > 128 or len(pb_raw) > 128:
        return _err(tid, "invalid", "BAD_POLYLINE_SPEC")
    pa = [_pt2(p) for p in pa_raw]
    pb = [_pt2(p) for p in pb_raw]
    if any(p is None for p in pa) or any(p is None for p in pb):
        return _err(tid, "invalid", "BAD_POLYLINE_SPEC")
    pa_c: list[tuple[float, float]] = pa  # type: ignore[assignment]
    pb_c: list[tuple[float, float]] = pb  # type: ignore[assignment]
    if mode == "geodesic":
        if any(not (-90.0 <= p[0] <= 90.0 and -180.0 <= p[1] <= 180.0) for p in pa_c + pb_c):
            return _err(tid, "invalid", "BAD_LATLON")
        dist = _great_circle_m
    else:
        dist = lambda u, v: math.hypot(u[0] - v[0], u[1] - v[1])
    m, n = len(pa_c), len(pb_c)
    dmat = [[dist(pa_c[i], pb_c[j]) for j in range(n)] for i in range(m)]
    h_ab = max(min(dmat[i][j] for j in range(n)) for i in range(m))
    h_ba = max(min(dmat[i][j] for i in range(m)) for j in range(n))
    haus = max(h_ab, h_ba)
    dp = [[0.0] * n for _ in range(m)]
    dp[0][0] = dmat[0][0]
    for i in range(1, m):
        dp[i][0] = max(dp[i - 1][0], dmat[i][0])
    for j in range(1, n):
        dp[0][j] = max(dp[0][j - 1], dmat[0][j])
    for i in range(1, m):
        for j in range(1, n):
            dp[i][j] = max(min(dp[i - 1][j], dp[i - 1][j - 1], dp[i][j - 1]), dmat[i][j])
    return {
        "frechet": round(dp[m - 1][n - 1], 4),
        "hausdorff": round(haus, 4),
        "mode": mode,
        "status": "valid",
        "task_id": tid,
    }


# --- Encoded Polyline 1e-5 / 1e-6 Codec ---
def _enc_val(v: int) -> str:
    sv = ~(v << 1) if v < 0 else (v << 1)
    chars: list[str] = []
    while sv >= 0x20:
        chars.append(chr((0x20 | (sv & 0x1F)) + 63))
        sv >>= 5
    chars.append(chr(sv + 63))
    return "".join(chars)


def _dec_poly(s: str, scale: int) -> list[list[float]] | None:
    idx, n = 0, len(s)
    lat = lon = 0
    out: list[list[float]] = []
    while idx < n:
        pair: list[int] = []
        for _ in range(2):
            res = shift = 0
            while True:
                if idx >= n:
                    return None
                b = ord(s[idx]) - 63
                idx += 1
                if b < 0 or b > 63:
                    return None
                res |= (b & 0x1F) << shift
                shift += 5
                if shift > 35:
                    return None
                if b < 0x20:
                    if shift > 5 and b == 0:
                        return None
                    break
            d = ~(res >> 1) if (res & 1) else (res >> 1)
            pair.append(d)
        lat += pair[0]
        lon += pair[1]
        la, lo = lat / scale, lon / scale
        if not (-90.0 <= la <= 90.0 and -180.0 <= lo <= 180.0):
            return None
        prec = 5 if scale == 100000 else 6
        if len(out) >= 256:
            return None
        out.append([round(la, prec), round(lo, prec)])
    return out


def _t_polyline_codec(raw: str) -> dict[str, Any]:
    tid = "std-polyline5-polyline6-codec"
    sp = _sloads(raw).get("polyline_codec")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    op = sp.get("op")
    prec = sp.get("precision", 5)
    if op not in ("encode", "decode") or prec not in (5, 6) or type(prec) is not int:
        return _err(tid, "invalid", "BAD_CODEC_SPEC")
    scale = 10 ** prec
    if op == "encode":
        pts_raw = sp.get("points")
        if isinstance(pts_raw, list) and not pts_raw:
            return _err(tid, "needs_more_data", "EMPTY_POINTS")
        if not isinstance(pts_raw, list) or len(pts_raw) > 256:
            return _err(tid, "invalid", "BAD_POINTS")
        prev_la = prev_lo = 0
        chunks: list[str] = []
        for p in pts_raw:
            pt = _pt2(p)
            if pt is None or not (-90.0 <= pt[0] <= 90.0 and -180.0 <= pt[1] <= 180.0):
                return _err(tid, "invalid", "BAD_LATLON")
            la_i = int((Decimal(str(pt[0])) * scale).to_integral_value(rounding=ROUND_HALF_UP))
            lo_i = int((Decimal(str(pt[1])) * scale).to_integral_value(rounding=ROUND_HALF_UP))
            chunks.append(_enc_val(la_i - prev_la))
            chunks.append(_enc_val(lo_i - prev_lo))
            prev_la, prev_lo = la_i, lo_i
        return {"encoded": "".join(chunks), "op": "encode", "precision": prec, "status": "valid", "task_id": tid}
    enc = sp.get("encoded")
    if enc == "":
        return _err(tid, "needs_more_data", "EMPTY_ENCODED")
    if type(enc) is not str or len(enc) > 4096:
        return _err(tid, "invalid", "BAD_ENCODED")
    pts = _dec_poly(enc, scale)
    if pts is None or not pts:
        return _err(tid, "invalid", "BAD_ENCODED")
    return {"op": "decode", "points": pts, "precision": prec, "status": "valid", "task_id": tid}


# --- Slippy XYZ / TMS Web Mercator Tile Bounds ---
def _t_tile(raw: str) -> dict[str, Any]:
    tid = "std-slippy-xyz-tms-mercator"
    sp = _sloads(raw).get("tile_mercator")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    scheme = sp.get("scheme", "xyz")
    z = sp.get("z")
    x = sp.get("x")
    y = sp.get("y")
    if scheme not in ("xyz", "tms") or type(z) is not int or type(x) is not int or type(y) is not int or not (0 <= z <= 22):
        return _err(tid, "invalid", "BAD_TILE_SPEC")
    n = 1 << z
    if not (0 <= x < n and 0 <= y < n):
        return _err(tid, "invalid", "TILE_OUT_OF_RANGE")
    xyz_y = y if scheme == "xyz" else (n - 1 - y)
    tms_y = (n - 1 - y) if scheme == "xyz" else y
    tile_m = (2.0 * _MERC_MAX) / n
    min_x = -_MERC_MAX + x * tile_m
    max_x = min_x + tile_m
    max_y = _MERC_MAX - xyz_y * tile_m
    min_y = max_y - tile_m
    west = x / n * 360.0 - 180.0
    east = (x + 1) / n * 360.0 - 180.0
    north = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * xyz_y / n))))
    south = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * (xyz_y + 1) / n))))
    return {
        "epsg3857_bbox": [round(min_x, 3), round(min_y, 3), round(max_x, 3), round(max_y, 3)],
        "status": "valid",
        "task_id": tid,
        "tms_y": tms_y,
        "wgs84_bbox": [round(west, 6), round(south, 6), round(east, 6), round(north, 6)],
        "xyz_y": xyz_y,
        "z": z,
    }


# --- Centrifugal Pump Affinity Laws & NPSHa ---
def _t_pump(raw: str) -> dict[str, Any]:
    tid = "std-pump-affinity-laws-npsh"
    sp = _sloads(raw).get("pump_npsh")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    n1 = _num(sp.get("rpm_1"), 0.0, 1e6, strict_lo=True)
    n2 = _num(sp.get("rpm_2"), 0.0, 1e6, strict_lo=True)
    q1 = _num(sp.get("flow_1"), 0.0, 1e9, strict_lo=True)
    h1 = _num(sp.get("head_1_m"), 0.0, 1e6, strict_lo=True)
    p1 = _num(sp.get("power_1_kw"), 0.0, 1e9, strict_lo=True)
    ha = _num(sp.get("ha_m"), 0.0, 1e4)
    hz = _num(sp.get("hz_m"), -1e3, 1e4)
    hf = _num(sp.get("hf_m"), 0.0, 1e4)
    hvp = _num(sp.get("hvp_m"), 0.0, 1e4)
    npshr = _num(sp.get("npshr_m"), 0.0, 1e4)
    if any(x is None for x in (n1, n2, q1, h1, p1, ha, hz, hf, hvp, npshr)):
        return _err(tid, "invalid", "BAD_PUMP_SPEC")
    r = n2 / n1  # type: ignore[operator]
    with localcontext() as ctx:
        ctx.prec = 80
        ctx.rounding = ROUND_HALF_EVEN
        a, z, f, vap, required = (Decimal(str(v)) for v in (ha, hz, hf, hvp, npshr))
        npsha = a + z - f - vap
        margin = npsha - required
        cav = npsha < required
        npsha_q = npsha.quantize(Decimal("0.0001"), rounding=ROUND_HALF_EVEN)
        margin_q = margin.quantize(Decimal("0.0001"), rounding=ROUND_HALF_EVEN)
    npsha_f = 0.0 if npsha_q == 0 else float(npsha_q)
    margin_f = 0.0 if margin_q == 0 else float(margin_q)
    return {
        "cavitation_risk": cav,
        "flow_2": round(q1 * r, 4),  # type: ignore[operator]
        "head_2_m": round(h1 * r * r, 4),  # type: ignore[operator]
        "npsha_m": npsha_f,
        "npsh_margin_m": margin_f,
        "power_2_kw": round(p1 * r * r * r, 4),  # type: ignore[operator]
        "status": "valid",
        "task_id": tid,
    }


# --- Transformer FLA & Bolted Fault Current ---
def _t_xfmr(raw: str) -> dict[str, Any]:
    tid = "std-transformer-kva-short-circuit"
    sp = _sloads(raw).get("xfmr_fault")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    ph = sp.get("phases")
    kva = _num(sp.get("kva"), 0.0, 1e7, strict_lo=True)
    v_sec = _num(sp.get("secondary_volts"), 0.0, 1e6, strict_lo=True)
    z_pct = _num(sp.get("impedance_pct"), 0.0, 100.0, strict_lo=True)
    if type(ph) is not int or ph not in (1, 3) or any(x is None for x in (kva, v_sec, z_pct)):
        return _err(tid, "invalid", "BAD_XFMR_SPEC")
    fla = (kva * 1000.0) / (v_sec * (math.sqrt(3.0) if ph == 3 else 1.0))  # type: ignore[operator]
    isc = fla / (z_pct / 100.0)  # type: ignore[operator]
    return {
        "bolted_fault_a": round(isc, 2),
        "fla_a": round(fla, 2),
        "phases": ph,
        "status": "valid",
        "task_id": tid,
    }


# --- IEC 60751 Pt100 / Pt1000 Callendar-Van Dusen ---
def _cvd_r(t_c: float, r0: float) -> float:
    if t_c >= 0.0:
        return r0 * (1.0 + _CVD_A * t_c + _CVD_B * t_c * t_c)
    return r0 * (1.0 + _CVD_A * t_c + _CVD_B * t_c * t_c + _CVD_C * (t_c - 100.0) * (t_c ** 3))


def _t_rtd(raw: str) -> dict[str, Any]:
    tid = "std-wheatstone-rtd-pt100-table"
    sp = _sloads(raw).get("rtd_pt100")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    op = sp.get("op")
    r0 = sp.get("r0_ohm", 100)
    if type(r0) not in (int, float) or r0 not in (100, 1000):
        return _err(tid, "invalid", "BAD_RTD_SPEC")
    r0f = float(r0)
    if op == "temp_to_ohm":
        tc = _num(sp.get("temp_c"), -200.0, 850.0)
        if tc is None:
            return _err(tid, "invalid", "TEMP_OUT_OF_RANGE")
        return {"ohm": round(_cvd_r(tc, r0f), 4), "op": op, "r0_ohm": int(r0f), "status": "valid", "task_id": tid}
    if op == "ohm_to_temp":
        r_min = _cvd_r(-200.0, r0f)
        r_max = _cvd_r(850.0, r0f)
        ohm = _num(sp.get("ohm"), min(r_min, round(r_min, 4)), max(r_max, round(r_max, 4)))
        if ohm is None:
            return _err(tid, "invalid", "OHM_OUT_OF_RANGE")
        lo, hi = -200.0, 850.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if _cvd_r(mid, r0f) < ohm:
                lo = mid
            else:
                hi = mid
        return {"op": op, "r0_ohm": int(r0f), "status": "valid", "task_id": tid, "temp_c": round(0.5 * (lo + hi), 4)}
    return _err(tid, "invalid", "BAD_RTD_SPEC")


# --- Water Hardness & Langelier Saturation Index (LSI) ---
def _t_lsi(raw: str) -> dict[str, Any]:
    tid = "std-water-hardness-langelier-lsi"
    sp = _sloads(raw).get("water_lsi")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    ph = _num(sp.get("ph"), 0.0, 14.0)
    tc = _num(sp.get("temp_c"), 0.0, 100.0)
    tds = _num(sp.get("tds_mg_l"), 1.0, 1e5)
    ca_mg = _num(sp.get("ca_mg_l"), 0.1, 1e4)
    mg_mg = _num(sp.get("mg_mg_l", 0.0), 0.0, 1e4)
    alk = _num(sp.get("alk_caco3_mg_l"), 0.1, 1e4)
    if any(x is None for x in (ph, tc, tds, ca_mg, mg_mg, alk)):
        return _err(tid, "invalid", "BAD_WATER_SPEC")
    ca_h = ca_mg * 2.497  # type: ignore[operator]
    tot_h = ca_h + mg_mg * 4.118  # type: ignore[operator]
    A = (math.log10(tds) - 1.0) / 10.0  # type: ignore[arg-type]
    B = -13.12 * math.log10(tc + 273.15) + 34.55  # type: ignore[operator]
    C = math.log10(ca_h) - 0.4
    D = math.log10(alk)  # type: ignore[arg-type]
    phs = (9.3 + A + B) - (C + D)
    lsi = ph - phs  # type: ignore[operator]
    tendency = "scaling" if lsi > 0.1 else ("corrosive" if lsi < -0.1 else "balanced")
    return {
        "ca_hardness_caco3_mg_l": round(ca_h, 2),
        "lsi": round(lsi, 4),
        "ph_s": round(phs, 4),
        "status": "valid",
        "task_id": tid,
        "tendency": tendency,
        "total_hardness_caco3_mg_l": round(tot_h, 2),
    }


DISPATCH = {
    "std-polyline-frechet-hausdorff": _t_polyline_dist,
    "std-polyline5-polyline6-codec": _t_polyline_codec,
    "std-slippy-xyz-tms-mercator": _t_tile,
    "std-pump-affinity-laws-npsh": _t_pump,
    "std-transformer-kva-short-circuit": _t_xfmr,
    "std-wheatstone-rtd-pt100-table": _t_rtd,
    "std-water-hardness-langelier-lsi": _t_lsi,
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
