#!/usr/bin/env python3
"""Deterministic renderer for std-geojson-to-wkb-ewkb-hex."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "std-geojson-to-wkb-ewkb-hex": "std-geojson-to-wkb-ewkb-hex",
  "std-gpx-to-geojson-linestring": "std-gpx-to-geojson-linestring",
  "std-hamming-secded-ecc-check": "std-hamming-secded-ecc-check",
  "std-hardy-weinberg-chi-square": "std-hardy-weinberg-chi-square",
  "std-hvac-duct-friction-ashrae": "std-hvac-duct-friction-ashrae",
  "std-icao-aircraft-hex-decode": "std-icao-aircraft-hex-decode",
  "std-ideal-real-gas-compressibility": "std-ideal-real-gas-compressibility",
  "std-ieee754-float-bit-decode": "std-ieee754-float-bit-decode",
  "std-isa-standard-atmosphere-calc": "std-isa-standard-atmosphere-calc",
  "std-kml-gxtrack-to-geojson": "std-kml-gxtrack-to-geojson",
  "std-magnetic-declination-grid": "std-magnetic-declination-grid",
  "std-maidenhead-grid-locator": "std-maidenhead-grid-locator",
  "std-mgrs-grid-ref-convert": "std-mgrs-grid-ref-convert",
  "std-michaelis-menten-kinetics": "std-michaelis-menten-kinetics",
  "std-mmsi-maritime-decode": "std-mmsi-maritime-decode",
  "std-nuts-lau-eu-region-parse": "std-nuts-lau-eu-region-parse",
  "std-ohm-nec-ampacity-voltage-drop": "std-ohm-nec-ampacity-voltage-drop",
  "std-optics-snell-fresnel-thinlens": "std-optics-snell-fresnel-thinlens",
  "std-orifice-plate-flow-iso5167": "std-orifice-plate-flow-iso5167"
}
REQ_FIELDS = {
  "std-geojson-to-wkb-ewkb-hex": [
    "geom_spec"
  ],
  "std-gpx-to-geojson-linestring": [
    "gpx_xml"
  ],
  "std-hamming-secded-ecc-check": [
    "code7"
  ],
  "std-hardy-weinberg-chi-square": [
    "aa_hom",
    "ab_het",
    "bb_hom"
  ],
  "std-hvac-duct-friction-ashrae": [
    "duct",
    "cfm",
    "len_ft",
    "fric_lim_x1000"
  ],
  "std-icao-aircraft-hex-decode": [
    "icao24"
  ],
  "std-ideal-real-gas-compressibility": [
    "p_kpa",
    "v_l_x100",
    "moles_x100",
    "temp_k"
  ],
  "std-ieee754-float-bit-decode": [
    "hex32"
  ],
  "std-isa-standard-atmosphere-calc": [
    "alt_m"
  ],
  "std-kml-gxtrack-to-geojson": [
    "kml_xml"
  ],
  "std-magnetic-declination-grid": [
    "true_deg_x10",
    "decl_x10",
    "drift_x10",
    "years"
  ],
  "std-maidenhead-grid-locator": [
    "grid"
  ],
  "std-mgrs-grid-ref-convert": [
    "zone",
    "band",
    "east_m",
    "north_m"
  ],
  "std-michaelis-menten-kinetics": [
    "vmax",
    "km",
    "conc"
  ],
  "std-mmsi-maritime-decode": [
    "mmsi"
  ],
  "std-nuts-lau-eu-region-parse": [
    "code"
  ],
  "std-ohm-nec-ampacity-voltage-drop": [
    "amps",
    "len_ft",
    "ohm_kft_x100",
    "volts"
  ],
  "std-optics-snell-fresnel-thinlens": [
    "n1_x100",
    "n2_x100",
    "ang_deg"
  ],
  "std-orifice-plate-flow-iso5167": [
    "diam_mm",
    "bore_mm",
    "dp_pa",
    "rho_x10"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-geojson-to-wkb-ewkb-hex": [
    "geom_spec"
  ],
  "std-gpx-to-geojson-linestring": [
    "gpx_xml"
  ],
  "std-hamming-secded-ecc-check": [
    "code7"
  ],
  "std-hardy-weinberg-chi-square": [
    "aa_hom",
    "ab_het",
    "bb_hom"
  ],
  "std-hvac-duct-friction-ashrae": [
    "cfm",
    "duct",
    "fric_lim_x1000",
    "len_ft"
  ],
  "std-icao-aircraft-hex-decode": [
    "icao24"
  ],
  "std-ideal-real-gas-compressibility": [
    "moles_x100",
    "p_kpa",
    "temp_k",
    "v_l_x100"
  ],
  "std-ieee754-float-bit-decode": [
    "hex32"
  ],
  "std-isa-standard-atmosphere-calc": [
    "alt_m"
  ],
  "std-kml-gxtrack-to-geojson": [
    "kml_xml"
  ],
  "std-magnetic-declination-grid": [
    "decl_x10",
    "drift_x10",
    "true_deg_x10",
    "years"
  ],
  "std-maidenhead-grid-locator": [
    "grid"
  ],
  "std-mgrs-grid-ref-convert": [
    "band",
    "east_m",
    "north_m",
    "zone"
  ],
  "std-michaelis-menten-kinetics": [
    "conc",
    "km",
    "vmax"
  ],
  "std-mmsi-maritime-decode": [
    "mmsi"
  ],
  "std-nuts-lau-eu-region-parse": [
    "code"
  ],
  "std-ohm-nec-ampacity-voltage-drop": [
    "amps",
    "len_ft",
    "ohm_kft_x100",
    "volts"
  ],
  "std-optics-snell-fresnel-thinlens": [
    "ang_deg",
    "n1_x100",
    "n2_x100"
  ],
  "std-orifice-plate-flow-iso5167": [
    "bore_mm",
    "diam_mm",
    "dp_pa",
    "rho_x10"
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
    import math

    ROUTES = {
        "wkb_hex": "std-geojson-to-wkb-ewkb-hex",
        "gpx_lin": "std-gpx-to-geojson-linestring",
        "hamming": "std-hamming-secded-ecc-check",
        "hwe_chi": "std-hardy-weinberg-chi-square",
        "duct_fr": "std-hvac-duct-friction-ashrae",
    }

    def fn_render_wkb(tid, d, u):
        def f64_le_hex(val):
            if val == 0.0:
                bits = 0
            else:
                sg = 1 if val < 0.0 else 0
                m, e = math.frexp(abs(val))
                exp = e + 1022
                frac = int(round((m * 2.0 - 1.0) * (1 << 52)))
                if frac == (1 << 52):
                    frac = 0
                    exp += 1
                bits = (sg << 63) | (exp << 52) | frac
            return bits.to_bytes(8, "little").hex().upper()

        def le_u32(hx):
            v = 0
            for j in range(4):
                v |= int(hx[j * 2:j * 2 + 2], 16) << (j * 8)
            return v

        def hex_to_f64_le(hx):
            bits = 0
            for j in range(8):
                bits |= int(hx[j * 2:j * 2 + 2], 16) << (j * 8)
            sg = (bits >> 63) & 1
            exp = (bits >> 52) & 0x7FF
            frac = bits & ((1 << 52) - 1)
            if exp == 0x7FF:
                return None
            if exp == 0:
                v = 0.0 if frac == 0 else math.ldexp(frac, -1074)
            else:
                v = math.ldexp(1.0 + frac / float(1 << 52), exp - 1023)
            return -v if sg else v

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["geom_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (5 <= len(s) <= 220):
            return u.inv(tid, "bad_input")
        parts = s.split("|")
        mode = parts[0]
        if mode == "enc":
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            gtype_s, srid_s, coords_s = parts[1], parts[2], parts[3]
            srid = u.csv_int(srid_s, 0, 99999)
            if srid is None or gtype_s not in ("Point", "LineString"):
                return u.inv(tid, "bad_input")
            pts = []
            for pair in coords_s.split(";"):
                xy = pair.split(",")
                if len(xy) != 2:
                    return u.inv(tid, "bad_input")
                lon = u.csv_int(xy[0], -180000, 180000)
                lat = u.csv_int(xy[1], -90000, 90000)
                if lon is None or lat is None:
                    return u.inv(tid, "bad_input")
                pts.append((lon, lat))
            if (gtype_s == "Point" and len(pts) != 1) or (gtype_s == "LineString" and not (2 <= len(pts) <= 2)):
                return u.inv(tid, "bad_input")
            code = 1 if gtype_s == "Point" else 2
            if srid > 0:
                code |= 0x20000000
            out_hex = "01" + code.to_bytes(4, "little").hex().upper()
            if srid > 0:
                out_hex += srid.to_bytes(4, "little").hex().upper()
            if gtype_s == "LineString":
                out_hex += len(pts).to_bytes(4, "little").hex().upper()
            for lon, lat in pts:
                out_hex += f64_le_hex(lon / 1000.0) + f64_le_hex(lat / 1000.0)
            return {
                "task_id": tid,
                "status": "valid",
                "mode": "enc",
                "geom_type": gtype_s,
                "is_ewkb": srid > 0,
                "srid": srid,
                "vertex_count": len(pts),
                "byte_len": len(out_hex) // 2,
                "wkb_hex": out_hex,
                "first_lon_e3": pts[0][0],
                "first_lat_e3": pts[0][1],
            }
        if mode == "dec":
            if len(parts) != 2:
                return u.inv(tid, "bad_input")
            hx = parts[1].upper()
            hset = "0123456789ABCDEF"
            if len(hx) < 42 or len(hx) % 2 != 0 or any(c not in hset for c in hx):
                return u.inv(tid, "bad_input")
            if hx[0:2] != "01":
                return u.inv(tid, "bad_input")
            raw_t = le_u32(hx[2:10])
            is_ew = bool(raw_t & 0x20000000)
            base_t = raw_t & 0x1FFFFFFF
            if base_t not in (1, 2):
                return u.inv(tid, "bad_input")
            pos = 10
            srid = 0
            if is_ew:
                if len(hx) < pos + 8:
                    return u.inv(tid, "bad_input")
                srid = le_u32(hx[pos:pos + 8])
                pos += 8
            if base_t == 1:
                npts = 1
                gname = "Point"
            else:
                if len(hx) < pos + 8:
                    return u.inv(tid, "bad_input")
                npts = le_u32(hx[pos:pos + 8])
                pos += 8
                if not (2 <= npts <= 2):
                    return u.inv(tid, "bad_input")
                gname = "LineString"
            if len(hx) != pos + npts * 32:
                return u.inv(tid, "bad_input")
            coords = []
            for idx in range(npts):
                xv = hex_to_f64_le(hx[pos + idx * 32:pos + idx * 32 + 16])
                yv = hex_to_f64_le(hx[pos + idx * 32 + 16:pos + idx * 32 + 32])
                if xv is None or yv is None or not (-180.0 <= xv <= 180.0) or not (-90.0 <= yv <= 90.0):
                    return u.inv(tid, "bad_input")
                coords.append((int(round(xv * 1000.0)), int(round(yv * 1000.0))))
            return {
                "task_id": tid,
                "status": "valid",
                "mode": "dec",
                "geom_type": gname,
                "is_ewkb": is_ew,
                "srid": srid,
                "vertex_count": npts,
                "byte_len": len(hx) // 2,
                "wkb_hex": hx,
                "first_lon_e3": coords[0][0],
                "first_lat_e3": coords[0][1],
            }
        return u.inv(tid, "bad_input")

    def fn_render_gpx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["gpx_xml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000) or not s.startswith("<gpx>") or not s.endswith("</gpx>"):
            return u.inv(tid, "bad_input")
        body = s[5:-6].strip()
        if not body:
            return u.inv(tid, "bad_input")
        pos = 0
        n = len(body)
        wpts = []
        trks = []
        rtes = []
        min_lon = 180001
        max_lon = -180001
        min_lat = 90001
        max_lat = -90001
        while pos < n:
            while pos < n and body[pos] == " ":
                pos += 1
            if pos >= n:
                break
            if body[pos] != "<":
                return u.inv(tid, "bad_input")
            gt = body.find(">", pos)
            if gt == -1:
                return u.inv(tid, "bad_input")
            open_tag = body[pos + 1:gt].strip()
            sp = open_tag.find(" ")
            if sp == -1:
                return u.inv(tid, "bad_input")
            tname = open_tag[:sp]
            if tname not in ("wpt", "trkpt", "rtept"):
                return u.inv(tid, "bad_input")
            attrs_s = open_tag[sp + 1:].strip()
            kv = {}
            for tok in attrs_s.split():
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if len(av) < 3 or av[0] != "'" or av[-1] != "'" or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av[1:-1]
            if set(kv.keys()) != {"lat", "lon"}:
                return u.inv(tid, "bad_input")
            lat = u.csv_int(kv["lat"], -90000, 90000)
            lon = u.csv_int(kv["lon"], -180000, 180000)
            if lat is None or lon is None:
                return u.inv(tid, "bad_input")
            close_tok = f"</{tname}>"
            end_i = body.find(close_tok, gt + 1)
            if end_i == -1:
                return u.inv(tid, "bad_input")
            inner = body[gt + 1:end_i].strip()
            if not inner.startswith("<ele>") or not inner.endswith("</ele>"):
                return u.inv(tid, "bad_input")
            ele = u.csv_int(inner[5:-6].strip(), -500, 9000)
            if ele is None:
                return u.inv(tid, "bad_input")
            if lon < min_lon:
                min_lon = lon
            if lon > max_lon:
                max_lon = lon
            if lat < min_lat:
                min_lat = lat
            if lat > max_lat:
                max_lat = lat
            if tname == "wpt":
                wpts.append((lon, lat, ele))
            elif tname == "trkpt":
                trks.append((lon, lat, ele))
            else:
                rtes.append((lon, lat, ele))
            if len(wpts) + len(trks) + len(rtes) > 30:
                return u.inv(tid, "bad_input")
            pos = end_i + len(close_tok)
        if not (wpts or trks or rtes):
            return u.inv(tid, "bad_input")
        line_seq = trks if trks else rtes
        gain = 0
        for i in range(1, len(line_seq)):
            diff = line_seq[i][2] - line_seq[i - 1][2]
            if diff > 0:
                gain += diff
        gtypes = []
        if len(trks) >= 2 or len(rtes) >= 2:
            gtypes.append("LineString")
        if wpts:
            gtypes.append("Point")
        gtypes.sort()
        f_cnt = len(wpts) + (1 if len(trks) >= 2 else 0) + (1 if len(rtes) >= 2 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "wpt_count": len(wpts),
            "trkpt_count": len(trks),
            "rtept_count": len(rtes),
            "feature_count": f_cnt,
            "elev_gain_m": gain,
            "bbox_e3": [min_lon, min_lat, max_lon, max_lat],
            "geom_types": gtypes,
        }

    def fn_render_ham(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        s = d["code7"]
        if not isinstance(s, str) or len(s) != 7 or any(ch not in "01" for ch in s):
            return u.inv(tid, "bad_input")
        b = [int(ch) for ch in s]
        s1 = b[0] ^ b[2] ^ b[4] ^ b[6]
        s2 = b[1] ^ b[2] ^ b[5] ^ b[6]
        s4 = b[3] ^ b[4] ^ b[5] ^ b[6]
        syn = s1 | (s2 << 1) | (s4 << 2)
        fixed = list(b)
        if syn > 0:
            fixed[syn - 1] ^= 1
        data_bits = f"{fixed[2]}{fixed[4]}{fixed[5]}{fixed[6]}"
        return {
            "task_id": tid,
            "status": "valid",
            "syndrome": syn,
            "repaired": syn != 0,
            "data4": data_bits,
        }

    def fn_render_hwe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        aa = u.int_in(d["aa_hom"], 1, 100000)
        ab = u.int_in(d["ab_het"], 0, 100000)
        bb = u.int_in(d["bb_hom"], 1, 100000)
        if None in (aa, ab, bb):
            return u.inv(tid, "bad_input")
        n = aa + ab + bb
        p = (2.0 * aa + ab) / (2.0 * n)
        q = 1.0 - p
        eaa = p * p * n
        eab = 2.0 * p * q * n
        ebb = q * q * n
        chi2 = ((aa - eaa) ** 2) / eaa + ((ab - eab) ** 2) / eab + ((bb - ebb) ** 2) / ebb
        c100 = int(round(chi2 * 100.0))
        return {
            "task_id": tid,
            "status": "valid",
            "p_bps": u.div_he((2 * aa + ab) * 10000, 2 * n),
            "chi2_x100": c100,
            "in_hwe": c100 <= 384,
        }

    def fn_render_duct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["duct"]
        cfm = u.int_in(d["cfm"], 50, 100000)
        lft = u.int_in(d["len_ft"], 1, 2000)
        flim = u.int_in(d["fric_lim_x1000"], 10, 2000)
        if None in (cfm, lft, flim) or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for tok in raw.strip().split(","):
            if "=" not in tok:
                return u.inv(tid, "bad_input")
            ak, av = tok.split("=", 1)
            if not ak or not av or ak in kv:
                return u.inv(tid, "bad_input")
            kv[ak] = av
        eps_tbl = {"galv": 0.0003, "alum": 0.00015, "flex": 0.003, "fiberglass": 0.003}
        mat = kv.get("mat")
        shp = kv.get("shape")
        if mat not in eps_tbl or shp not in ("rect", "round"):
            return u.inv(tid, "bad_input")
        if shp == "rect":
            if set(kv.keys()) != {"shape", "w", "h", "mat"}:
                return u.inv(tid, "bad_input")
            w = u.csv_int(kv["w"], 4, 120)
            h = u.csv_int(kv["h"], 4, 120)
            if w is None or h is None:
                return u.inv(tid, "bad_input")
            de_in = 1.30 * ((w * h) ** 0.625) / ((w + h) ** 0.25)
            dh_ft = (2.0 * w * h / (w + h)) / 12.0
            area_ft2 = (w * h) / 144.0
        else:
            if set(kv.keys()) != {"shape", "d", "mat"}:
                return u.inv(tid, "bad_input")
            dia = u.csv_int(kv["d"], 4, 120)
            if dia is None:
                return u.inv(tid, "bad_input")
            de_in = float(dia)
            dh_ft = dia / 12.0
            area_ft2 = math.pi * ((dia / 24.0) ** 2)
        v_fpm = cfm / area_ft2
        v_fps = v_fpm / 60.0
        re_num = (v_fps * dh_ft) / 0.000163
        f_p = 0.11 * ((eps_tbl[mat] / dh_ft + 68.0 / re_num) ** 0.25)
        f_val = f_p if f_p >= 0.018 else (0.85 * f_p + 0.0028)
        pv = (v_fpm / 4005.0) ** 2
        dp100 = f_val * (100.0 / dh_ft) * pv
        dp_tot = dp100 * (lft / 100.0)
        dp100_x = int(round(dp100 * 1000.0))
        return {
            "task_id": tid,
            "status": "valid",
            "eq_diam_in_x10": int(round(de_in * 10.0)),
            "vel_fpm": int(round(v_fpm)),
            "reynolds": int(round(re_num)),
            "fric_100ft_x1000": dp100_x,
            "total_loss_x1000": int(round(dp_tot * 1000.0)),
            "within_limit": dp100_x <= flim,
        }

    RENDER_FNS = {
        "std-geojson-to-wkb-ewkb-hex": fn_render_wkb,
        "std-gpx-to-geojson-linestring": fn_render_gpx,
        "std-hamming-secded-ecc-check": fn_render_ham,
        "std-hardy-weinberg-chi-square": fn_render_hwe,
        "std-hvac-duct-friction-ashrae": fn_render_duct,
    }
    return RENDER_FNS


def _init_b1():
    import math

    ROUTES = {
        "icao_hx": "std-icao-aircraft-hex-decode",
        "gas_z": "std-ideal-real-gas-compressibility",
        "f32_bit": "std-ieee754-float-bit-decode",
        "isa_atm": "std-isa-standard-atmosphere-calc",
        "kml_geo": "std-kml-gxtrack-to-geojson",
    }

    def fn_render_icao(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hx = d["icao24"]
        if not isinstance(hx, str) or len(hx) != 6 or any(c not in "0123456789abcdefABCDEF" for c in hx):
            return u.inv(tid, "bad_input")
        val = int(hx, 16)
        if 0xA00000 <= val <= 0xAFFFFF:
            ctry = "US"
        elif 0x400000 <= val <= 0x43FFFF:
            ctry = "GB"
        elif 0x3C0000 <= val <= 0x3FFFFF:
            ctry = "DE"
        elif 0xC00000 <= val <= 0xC3FFFF:
            ctry = "CA"
        else:
            ctry = "OTHER"
        return {
            "task_id": tid,
            "status": "valid",
            "addr_int": val,
            "country": ctry,
        }

    def fn_render_gas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["p_kpa"], 1, 100000)
        v = u.int_in(d["v_l_x100"], 1, 1000000)
        n = u.int_in(d["moles_x100"], 1, 100000)
        t = u.int_in(d["temp_k"], 50, 3000)
        if None in (p, v, n, t):
            return u.inv(tid, "bad_input")
        # Z = P*V / (n*R*T), R = 8.31446 kPa*L/(mol*K)
        z_x1000 = int(round((p * (v / 100.0)) / ((n / 100.0) * 8.31446 * t) * 1000.0))
        return {
            "task_id": tid,
            "status": "valid",
            "z_x1000": z_x1000,
            "near_ideal": 950 <= z_x1000 <= 1050,
        }

    def fn_render_f32(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hx = d["hex32"]
        if not isinstance(hx, str) or len(hx) != 8 or any(c not in "0123456789abcdefABCDEF" for c in hx):
            return u.inv(tid, "bad_input")
        bits = int(hx, 16)
        sign = (bits >> 31) & 1
        exp = (bits >> 23) & 0xFF
        mant = bits & 0x7FFFFF
        if exp == 0 and mant == 0:
            cls = "zero"
        elif exp == 0:
            cls = "subnormal"
        elif exp == 255 and mant == 0:
            cls = "inf"
        elif exp == 255:
            cls = "nan"
        else:
            cls = "normal"
        return {
            "task_id": tid,
            "status": "valid",
            "sign": sign,
            "exp_raw": exp,
            "mantissa": mant,
            "fclass": cls,
        }

    def fn_render_isa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["alt_m"], 0, 20000)
        if h is None:
            return u.inv(tid, "bad_input")
        if h <= 11000:
            temp_k = 288.15 - 0.0065 * h
            p_pa = 101325.0 * ((temp_k / 288.15) ** 5.25588)
            layer = "troposphere"
        else:
            temp_k = 216.65
            p_pa = 22632.06 * math.exp(-0.000157688 * (h - 11000))
            layer = "stratosphere"
        mach_m_s = int(round(math.sqrt(1.4 * 287.05 * temp_k)))
        return {
            "task_id": tid,
            "status": "valid",
            "layer": layer,
            "temp_k_x10": int(round(temp_k * 10.0)),
            "press_pa": int(round(p_pa)),
            "mach1_m_s": mach_m_s,
        }

    def fn_render_kml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["kml_xml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000) or not s.startswith("<kml>") or not s.endswith("</kml>"):
            return u.inv(tid, "bad_input")
        body = s[5:-6].strip()
        if not body:
            return u.inv(tid, "bad_input")
        pos = 0
        n = len(body)
        pm_cnt = 0
        pt_cnt = 0
        has_alt = False
        gtypes = set()
        rings_ok = True
        while pos < n:
            while pos < n and body[pos] == " ":
                pos += 1
            if pos >= n:
                break
            if not body.startswith("<Placemark>", pos):
                return u.inv(tid, "bad_input")
            end_pm = body.find("</Placemark>", pos + 11)
            if end_pm == -1:
                return u.inv(tid, "bad_input")
            pm = body[pos + 11:end_pm].strip()
            if not pm.startswith("<name>"):
                return u.inv(tid, "bad_input")
            end_nm = pm.find("</name>", 6)
            if end_nm == -1:
                return u.inv(tid, "bad_input")
            nm = pm[6:end_nm].strip()
            if not (1 <= len(nm) <= 24) or any(not (c.isalnum() or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            geom = pm[end_nm + 7:].strip()
            if geom.startswith("<Point><coordinates>") and geom.endswith("</coordinates></Point>"):
                cs = geom[20:-22].strip().split()
                if len(cs) != 1:
                    return u.inv(tid, "bad_input")
                nums = cs[0].split(",")
                if len(nums) not in (2, 3):
                    return u.inv(tid, "bad_input")
                lo = u.csv_int(nums[0], -180000, 180000)
                la = u.csv_int(nums[1], -90000, 90000)
                al = u.csv_int(nums[2], -500, 9000) if len(nums) == 3 else 0
                if None in (lo, la, al):
                    return u.inv(tid, "bad_input")
                if len(nums) == 3:
                    has_alt = True
                pt_cnt += 1
                gtypes.add("Point")
            elif geom.startswith("<Polygon><coordinates>") and geom.endswith("</coordinates></Polygon>"):
                cs = geom[22:-24].strip().split()
                if len(cs) < 4 or len(cs) > 40:
                    return u.inv(tid, "bad_input")
                ring = []
                for tok in cs:
                    nums = tok.split(",")
                    if len(nums) not in (2, 3):
                        return u.inv(tid, "bad_input")
                    lo = u.csv_int(nums[0], -180000, 180000)
                    la = u.csv_int(nums[1], -90000, 90000)
                    al = u.csv_int(nums[2], -500, 9000) if len(nums) == 3 else 0
                    if None in (lo, la, al):
                        return u.inv(tid, "bad_input")
                    if len(nums) == 3:
                        has_alt = True
                    ring.append((lo, la))
                if ring[0] != ring[-1]:
                    rings_ok = False
                pt_cnt += len(ring)
                gtypes.add("Polygon")
            elif geom.startswith("<gx:Track>") and geom.endswith("</gx:Track>"):
                tb = geom[10:-11].strip()
                tp = 0
                tn = len(tb)
                tpts = 0
                while tp < tn:
                    while tp < tn and tb[tp] == " ":
                        tp += 1
                    if tp >= tn:
                        break
                    if not tb.startswith("<gx:coord>", tp):
                        return u.inv(tid, "bad_input")
                    ce = tb.find("</gx:coord>", tp + 10)
                    if ce == -1:
                        return u.inv(tid, "bad_input")
                    nums = tb[tp + 10:ce].strip().split()
                    if len(nums) not in (2, 3):
                        return u.inv(tid, "bad_input")
                    lo = u.csv_int(nums[0], -180000, 180000)
                    la = u.csv_int(nums[1], -90000, 90000)
                    al = u.csv_int(nums[2], -500, 9000) if len(nums) == 3 else 0
                    if None in (lo, la, al):
                        return u.inv(tid, "bad_input")
                    if len(nums) == 3:
                        has_alt = True
                    tpts += 1
                    tp = ce + 11
                if tpts < 2 or tpts > 40:
                    return u.inv(tid, "bad_input")
                pt_cnt += tpts
                gtypes.add("LineString")
            else:
                return u.inv(tid, "bad_input")
            pm_cnt += 1
            if pm_cnt > 10:
                return u.inv(tid, "bad_input")
            pos = end_pm + 12
        if pm_cnt == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "placemark_count": pm_cnt,
            "point_count": pt_cnt,
            "coord_dims": 3 if has_alt else 2,
            "geom_types": sorted(gtypes),
            "all_rings_closed": rings_ok,
        }

    RENDER_FNS = {
        "std-icao-aircraft-hex-decode": fn_render_icao,
        "std-ideal-real-gas-compressibility": fn_render_gas,
        "std-ieee754-float-bit-decode": fn_render_f32,
        "std-isa-standard-atmosphere-calc": fn_render_isa,
        "std-kml-gxtrack-to-geojson": fn_render_kml,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "mag_dec": "std-magnetic-declination-grid",
        "maiden": "std-maidenhead-grid-locator",
        "mgrs_cv": "std-mgrs-grid-ref-convert",
        "mm_kin": "std-michaelis-menten-kinetics",
        "mmsi_id": "std-mmsi-maritime-decode",
    }

    def fn_render_mag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        td = u.int_in(d["true_deg_x10"], 0, 3599)
        dc = u.int_in(d["decl_x10"], -600, 600)
        dr = u.int_in(d["drift_x10"], -50, 50)
        yr = u.int_in(d["years"], 0, 50)
        if None in (td, dc, dr, yr):
            return u.inv(tid, "bad_input")
        cur_decl = dc + dr * yr
        mag = (td - cur_decl) % 3600
        return {
            "task_id": tid,
            "status": "valid",
            "cur_decl_x10": cur_decl,
            "mag_deg_x10": mag,
        }

    def fn_render_maid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        g = d["grid"]
        if not isinstance(g, str) or len(g) != 6:
            return u.inv(tid, "bad_input")
        g0, g1, g2, g3, g4, g5 = g[0].upper(), g[1].upper(), g[2], g[3], g[4].lower(), g[5].lower()
        if not ("A" <= g0 <= "R" and "A" <= g1 <= "R" and "0" <= g2 <= "9" and "0" <= g3 <= "9" and "a" <= g4 <= "x" and "a" <= g5 <= "x"):
            return u.inv(tid, "bad_input")
        lon = -180.0 + (ord(g0) - 65) * 20.0 + int(g2) * 2.0 + (ord(g4) - 97 + 0.5) * (2.0 / 24.0)
        lat = -90.0 + (ord(g1) - 65) * 10.0 + int(g3) * 1.0 + (ord(g5) - 97 + 0.5) * (1.0 / 24.0)
        return {
            "task_id": tid,
            "status": "valid",
            "lon_e2": int(round(lon * 100.0)),
            "lat_e2": int(round(lat * 100.0)),
        }

    def fn_render_mgrs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        zn = u.int_in(d["zone"], 1, 60)
        bd = d["band"]
        em = u.int_in(d["east_m"], 100000, 900000)
        nm = u.int_in(d["north_m"], 0, 9999999)
        bands = "CDEFGHJKLMNPQRSTUVWX"
        if None in (zn, em, nm) or not isinstance(bd, str) or len(bd) != 1 or bd not in bands:
            return u.inv(tid, "bad_input")
        cm_lon = (zn - 1) * 6 - 180 + 3
        return {
            "task_id": tid,
            "status": "valid",
            "hemi": "N" if bd >= "N" else "S",
            "central_merid": cm_lon,
            "e_100k": em // 100000,
            "n_100k": (nm // 100000) % 20,
        }

    def fn_render_mm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vm = u.int_in(d["vmax"], 1, 100000)
        km = u.int_in(d["km"], 1, 100000)
        s = u.int_in(d["conc"], 0, 1000000)
        if None in (vm, km, s):
            return u.inv(tid, "bad_input")
        v0 = u.div_he(vm * s, km + s)
        sat_bps = u.div_he(s * 10000, km + s)
        return {
            "task_id": tid,
            "status": "valid",
            "v0": v0,
            "sat_bps": sat_bps,
            "half_sat": s >= km,
        }

    def fn_render_mmsi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        m = d["mmsi"]
        if not isinstance(m, str) or len(m) != 9 or any(not ("0" <= ch <= "9") for ch in m):
            return u.inv(tid, "bad_input")
        if m.startswith("00"):
            cls, mid = "coast_station", int(m[2:5])
        elif m.startswith("0"):
            cls, mid = "group_ship", int(m[1:4])
        elif "2" <= m[0] <= "7":
            cls, mid = "ship", int(m[0:3])
        else:
            cls, mid = "special", 0
        return {
            "task_id": tid,
            "status": "valid",
            "mmsi_class": cls,
            "mid": mid,
            "mid_valid": 201 <= mid <= 775,
        }

    RENDER_FNS = {
        "std-magnetic-declination-grid": fn_render_mag,
        "std-maidenhead-grid-locator": fn_render_maid,
        "std-mgrs-grid-ref-convert": fn_render_mgrs,
        "std-michaelis-menten-kinetics": fn_render_mm,
        "std-mmsi-maritime-decode": fn_render_mmsi,
    }
    return RENDER_FNS


def _init_b3():
    import math

    ROUTES = {
        "nuts_eu": "std-nuts-lau-eu-region-parse",
        "nec_vd": "std-ohm-nec-ampacity-voltage-drop",
        "snell": "std-optics-snell-fresnel-thinlens",
        "orifice": "std-orifice-plate-flow-iso5167",
    }

    def fn_render_nuts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = d["code"]
        if not isinstance(cd, str) or not (2 <= len(cd) <= 5):
            return u.inv(tid, "bad_input")
        if not ("A" <= cd[0] <= "Z" and "A" <= cd[1] <= "Z"):
            return u.inv(tid, "bad_input")
        if any(not (("A" <= ch <= "Z") or ("0" <= ch <= "9")) for ch in cd[2:]):
            return u.inv(tid, "bad_input")
        lvl = len(cd) - 2
        return {
            "task_id": tid,
            "status": "valid",
            "country": cd[:2],
            "level": lvl,
            "parent": cd[:-1] if lvl > 0 else "",
        }

    def fn_render_nec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        amp = u.int_in(d["amps"], 1, 1000)
        lft = u.int_in(d["len_ft"], 1, 5000)
        ohm = u.int_in(d["ohm_kft_x100"], 1, 5000)
        vlt = u.int_in(d["volts"], 12, 600)
        if None in (amp, lft, ohm, vlt):
            return u.inv(tid, "bad_input")
        # Vdrop = 2 * I * L * R / 1000; R = ohm/100 -> Vdrop_x100 = 2 * amp * lft * ohm / 1000
        vd_x100 = u.div_he(2 * amp * lft * ohm, 1000)
        pct_bps = u.div_he(vd_x100 * 100, vlt)
        return {
            "task_id": tid,
            "status": "valid",
            "vdrop_x100": vd_x100,
            "vdrop_bps": pct_bps,
            "nec_ok": pct_bps <= 300,
        }

    def fn_render_snell(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        n1 = u.int_in(d["n1_x100"], 100, 300)
        n2 = u.int_in(d["n2_x100"], 100, 300)
        ang = u.int_in(d["ang_deg"], 0, 89)
        if None in (n1, n2, ang):
            return u.inv(tid, "bad_input")
        sin2 = (n1 / float(n2)) * math.sin(math.radians(ang))
        if sin2 >= 1.0:
            return {
                "task_id": tid,
                "status": "valid",
                "tir": True,
                "refr_deg_x10": 900,
            }
        deg2 = math.degrees(math.asin(sin2))
        return {
            "task_id": tid,
            "status": "valid",
            "tir": False,
            "refr_deg_x10": int(round(deg2 * 10.0)),
        }

    def fn_render_orif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["diam_mm"], 20, 2000)
        bm = u.int_in(d["bore_mm"], 10, 1500)
        dp = u.int_in(d["dp_pa"], 10, 500000)
        rh = u.int_in(d["rho_x10"], 5, 20000)
        if None in (dm, bm, dp, rh) or bm >= dm:
            return u.inv(tid, "bad_input")
        beta = bm / float(dm)
        beta_bps = u.div_he(bm * 10000, dm)
        # ISO 5167 mass flow with Cd = 0.61: qm = Cd / sqrt(1-beta^4) * (pi/4 * d^2) * sqrt(2 * dp * rho)
        area = 0.25 * math.pi * ((bm / 1000.0) ** 2)
        qm = (0.61 / math.sqrt(1.0 - beta ** 4)) * area * math.sqrt(2.0 * dp * (rh / 10.0))
        return {
            "task_id": tid,
            "status": "valid",
            "beta_bps": beta_bps,
            "qm_g_s": int(round(qm * 1000.0)),
            "iso_beta_ok": 1000 <= beta_bps <= 7500,
        }

    RENDER_FNS = {
        "std-nuts-lau-eu-region-parse": fn_render_nuts,
        "std-ohm-nec-ampacity-voltage-drop": fn_render_nec,
        "std-optics-snell-fresnel-thinlens": fn_render_snell,
        "std-orifice-plate-flow-iso5167": fn_render_orif,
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
