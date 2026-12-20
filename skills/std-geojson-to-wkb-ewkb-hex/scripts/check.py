#!/usr/bin/env python3
"""Clean-room independent verifier for std-geojson-to-wkb-ewkb-hex."""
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

    def fn_check_wkb(tid, d, u):
        def enc_d(x):
            if x == 0.0:
                return "0000000000000000"
            neg = 1 if x < 0.0 else 0
            m, e = math.frexp(abs(x))
            eb = e + 1022
            fb = int(round((m * 2.0 - 1.0) * (1 << 52)))
            if fb == (1 << 52):
                fb = 0
                eb += 1
            word = (neg << 63) | (eb << 52) | fb
            return word.to_bytes(8, "little").hex().upper()

        def u32_le(h8):
            acc = 0
            for b in range(4):
                acc += int(h8[2 * b:2 * b + 2], 16) << (8 * b)
            return acc

        def dec_d(h16):
            w = 0
            for b in range(8):
                w += int(h16[2 * b:2 * b + 2], 16) << (8 * b)
            neg = (w >> 63) & 1
            eb = (w >> 52) & 0x7FF
            fb = w & ((1 << 52) - 1)
            if eb == 0x7FF:
                return None
            mag = (0.0 if fb == 0 else math.ldexp(fb, -1074)) if eb == 0 else math.ldexp(1.0 + fb / float(1 << 52), eb - 1023)
            return -mag if neg else mag

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["geom_spec"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 5 or len(body) > 220:
            return u.inv(tid, "bad_input")
        segs = body.split("|")
        if segs[0] == "enc":
            if len(segs) != 4:
                return u.inv(tid, "bad_input")
            gt = segs[1]
            sr = u.csv_int(segs[2], 0, 99999)
            if sr is None or gt not in {"Point", "LineString"}:
                return u.inv(tid, "bad_input")
            verts = []
            for item in segs[3].split(";"):
                p = item.split(",")
                if len(p) != 2:
                    return u.inv(tid, "bad_input")
                lo = u.csv_int(p[0], -180000, 180000)
                la = u.csv_int(p[1], -90000, 90000)
                if lo is None or la is None:
                    return u.inv(tid, "bad_input")
                verts.append((lo, la))
            if (gt == "Point" and len(verts) != 1) or (gt == "LineString" and len(verts) != 2):
                return u.inv(tid, "bad_input")
            tcode = (1 if gt == "Point" else 2) | (0x20000000 if sr > 0 else 0)
            chunks = ["01", tcode.to_bytes(4, "little").hex().upper()]
            if sr > 0:
                chunks.append(sr.to_bytes(4, "little").hex().upper())
            if gt == "LineString":
                chunks.append(len(verts).to_bytes(4, "little").hex().upper())
            for lo, la in verts:
                chunks.append(enc_d(lo / 1000.0))
                chunks.append(enc_d(la / 1000.0))
            res_h = "".join(chunks)
            return {
                "task_id": tid,
                "status": "valid",
                "mode": "enc",
                "geom_type": gt,
                "is_ewkb": sr > 0,
                "srid": sr,
                "vertex_count": len(verts),
                "byte_len": len(res_h) // 2,
                "wkb_hex": res_h,
                "first_lon_e3": verts[0][0],
                "first_lat_e3": verts[0][1],
            }
        if segs[0] == "dec":
            if len(segs) != 2:
                return u.inv(tid, "bad_input")
            h = segs[1].upper()
            if len(h) < 42 or (len(h) & 1) or not set(h).issubset(set("0123456789ABCDEF")) or h[:2] != "01":
                return u.inv(tid, "bad_input")
            wtype = u32_le(h[2:10])
            ew = (wtype & 0x20000000) != 0
            bt = wtype & 0x1FFFFFFF
            if bt not in {1, 2}:
                return u.inv(tid, "bad_input")
            off = 10
            sr = 0
            if ew:
                if len(h) < off + 8:
                    return u.inv(tid, "bad_input")
                sr = u32_le(h[off:off + 8])
                off += 8
            if bt == 1:
                nv = 1
                gt = "Point"
            else:
                if len(h) < off + 8:
                    return u.inv(tid, "bad_input")
                nv = u32_le(h[off:off + 8])
                off += 8
                if nv != 2:
                    return u.inv(tid, "bad_input")
                gt = "LineString"
            if len(h) != off + nv * 32:
                return u.inv(tid, "bad_input")
            pts = []
            for k in range(nv):
                x = dec_d(h[off + 32 * k:off + 32 * k + 16])
                y = dec_d(h[off + 32 * k + 16:off + 32 * k + 32])
                if x is None or y is None or x < -180.0 or x > 180.0 or y < -90.0 or y > 90.0:
                    return u.inv(tid, "bad_input")
                pts.append((int(round(x * 1000.0)), int(round(y * 1000.0))))
            return {
                "task_id": tid,
                "status": "valid",
                "mode": "dec",
                "geom_type": gt,
                "is_ewkb": ew,
                "srid": sr,
                "vertex_count": nv,
                "byte_len": len(h) // 2,
                "wkb_hex": h,
                "first_lon_e3": pts[0][0],
                "first_lat_e3": pts[0][1],
            }
        return u.inv(tid, "bad_input")

    def fn_check_gpx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["gpx_xml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 11 or len(body) > 2000 or body[:5] != "<gpx>" or body[-6:] != "</gpx>":
            return u.inv(tid, "bad_input")
        inner_all = body[5:-6].strip()
        if not inner_all:
            return u.inv(tid, "bad_input")
        i = 0
        ln = len(inner_all)
        w_n = t_n = r_n = 0
        trk_e = []
        rte_e = []
        lons = []
        lats = []
        while i < ln:
            while i < ln and inner_all[i] == " ":
                i += 1
            if i >= ln:
                break
            if inner_all[i] != "<":
                return u.inv(tid, "bad_input")
            gt = inner_all.find(">", i)
            if gt == -1:
                return u.inv(tid, "bad_input")
            hdr = inner_all[i + 1:gt].strip()
            parts = hdr.split()
            if len(parts) != 3 or parts[0] not in {"wpt", "trkpt", "rtept"}:
                return u.inv(tid, "bad_input")
            tag = parts[0]
            amap = {}
            for at in parts[1:]:
                ep = at.find("=")
                if ep <= 0:
                    return u.inv(tid, "bad_input")
                ak = at[:ep]
                av = at[ep + 1:]
                if len(av) < 3 or av[0] != "'" or av[-1] != "'" or ak in amap:
                    return u.inv(tid, "bad_input")
                amap[ak] = av[1:-1]
            if len(amap) != 2 or "lat" not in amap or "lon" not in amap:
                return u.inv(tid, "bad_input")
            la = u.csv_int(amap["lat"], -90000, 90000)
            lo = u.csv_int(amap["lon"], -180000, 180000)
            if la is None or lo is None:
                return u.inv(tid, "bad_input")
            ctag = "</" + tag + ">"
            ci = inner_all.find(ctag, gt + 1)
            if ci == -1:
                return u.inv(tid, "bad_input")
            mid = inner_all[gt + 1:ci].strip()
            if mid[:5] != "<ele>" or mid[-6:] != "</ele>":
                return u.inv(tid, "bad_input")
            el = u.csv_int(mid[5:-6].strip(), -500, 9000)
            if el is None:
                return u.inv(tid, "bad_input")
            lons.append(lo)
            lats.append(la)
            if tag == "wpt":
                w_n += 1
            elif tag == "trkpt":
                t_n += 1
                trk_e.append(el)
            else:
                r_n += 1
                rte_e.append(el)
            if w_n + t_n + r_n > 30:
                return u.inv(tid, "bad_input")
            i = ci + len(ctag)
        if w_n + t_n + r_n == 0:
            return u.inv(tid, "bad_input")
        els = trk_e if trk_e else rte_e
        eg = 0
        for k in range(1, len(els)):
            if els[k] > els[k - 1]:
                eg += els[k] - els[k - 1]
        gts = set()
        if w_n > 0:
            gts.add("Point")
        if t_n >= 2 or r_n >= 2:
            gts.add("LineString")
        feats = w_n + (1 if t_n >= 2 else 0) + (1 if r_n >= 2 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "wpt_count": w_n,
            "trkpt_count": t_n,
            "rtept_count": r_n,
            "feature_count": feats,
            "elev_gain_m": eg,
            "bbox_e3": [min(lons), min(lats), max(lons), max(lats)],
            "geom_types": sorted(gts),
        }

    def fn_check_ham(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = d["code7"]
        if type(w) is not str or len(w) != 7 or not set(w).issubset({"0", "1"}):
            return u.inv(tid, "bad_input")
        bits = [ord(c) - 48 for c in w]
        pos = 0
        for idx in range(1, 8):
            if bits[idx - 1]:
                pos ^= idx
        if pos:
            bits[pos - 1] = 1 - bits[pos - 1]
        nibble = "".join(str(bits[i]) for i in (2, 4, 5, 6))
        return {
            "task_id": tid,
            "status": "valid",
            "syndrome": pos,
            "repaired": pos > 0,
            "data4": nibble,
        }

    def fn_check_hwe(tid, d, u):
        def rhe(num, den):
            a, b = divmod(num, den)
            return a + 1 if 2 * b > den or (2 * b == den and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x = u.int_in(d["aa_hom"], 1, 100000)
        y = u.int_in(d["ab_het"], 0, 100000)
        z = u.int_in(d["bb_hom"], 1, 100000)
        if any(v is None for v in (x, y, z)):
            return u.inv(tid, "bad_input")
        tot = x + y + z
        pf = (2 * x + y) / float(2 * tot)
        qf = (2 * z + y) / float(2 * tot)
        e1 = tot * pf * pf
        e2 = tot * 2.0 * pf * qf
        e3 = tot * qf * qf
        stat = (x - e1) ** 2 / e1 + (y - e2) ** 2 / e2 + (z - e3) ** 2 / e3
        s100 = int(round(stat * 100.0))
        return {
            "task_id": tid,
            "status": "valid",
            "p_bps": rhe((2 * x + y) * 10000, 2 * tot),
            "chi2_x100": s100,
            "in_hwe": s100 <= 384,
        }

    def fn_check_duct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        q = u.int_in(d["cfm"], 50, 100000)
        ln = u.int_in(d["len_ft"], 1, 2000)
        lim = u.int_in(d["fric_lim_x1000"], 10, 2000)
        spec = d["duct"]
        if any(v is None for v in (q, ln, lim)) or type(spec) is not str:
            return u.inv(tid, "bad_input")
        for ch in spec:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        props = {}
        for seg in spec.strip().split(","):
            ep = seg.find("=")
            if ep <= 0 or ep == len(seg) - 1:
                return u.inv(tid, "bad_input")
            pk, pv = seg[:ep], seg[ep + 1:]
            if pk in props:
                return u.inv(tid, "bad_input")
            props[pk] = pv
        rough = {"galv": 0.0003, "alum": 0.00015, "flex": 0.003, "fiberglass": 0.003}
        m = props.get("mat")
        sh = props.get("shape")
        if m not in rough or sh not in {"rect", "round"}:
            return u.inv(tid, "bad_input")
        if sh == "rect":
            if len(props) != 4 or "w" not in props or "h" not in props:
                return u.inv(tid, "bad_input")
            a = u.csv_int(props["w"], 4, 120)
            b = u.csv_int(props["h"], 4, 120)
            if a is None or b is None:
                return u.inv(tid, "bad_input")
            de = 1.3 * math.pow(a * b, 0.625) / math.pow(a + b, 0.25)
            dh = (2.0 * a * b) / (12.0 * (a + b))
            area = (a * b) / 144.0
        else:
            if len(props) != 3 or "d" not in props:
                return u.inv(tid, "bad_input")
            di = u.csv_int(props["d"], 4, 120)
            if di is None:
                return u.inv(tid, "bad_input")
            de = float(di)
            dh = di / 12.0
            area = math.pi * (di / 24.0) * (di / 24.0)
        vel = q / area
        rey = (vel / 60.0) * dh / 1.63e-4
        fp = 0.11 * math.pow(rough[m] / dh + 68.0 / rey, 0.25)
        ff = fp if fp >= 0.018 else 0.85 * fp + 0.0028
        vpres = math.pow(vel / 4005.0, 2.0)
        fr100 = ff * (100.0 / dh) * vpres
        tot = fr100 * ln / 100.0
        fr_i = int(round(fr100 * 1000.0))
        return {
            "task_id": tid,
            "status": "valid",
            "eq_diam_in_x10": int(round(de * 10.0)),
            "vel_fpm": int(round(vel)),
            "reynolds": int(round(rey)),
            "fric_100ft_x1000": fr_i,
            "total_loss_x1000": int(round(tot * 1000.0)),
            "within_limit": fr_i <= lim,
        }

    CHECK_FNS = {
        "std-geojson-to-wkb-ewkb-hex": fn_check_wkb,
        "std-gpx-to-geojson-linestring": fn_check_gpx,
        "std-hamming-secded-ecc-check": fn_check_ham,
        "std-hardy-weinberg-chi-square": fn_check_hwe,
        "std-hvac-duct-friction-ashrae": fn_check_duct,
    }
    return CHECK_FNS


def _init_b1():
    import math

    ROUTES = {
        "icao_hx": "std-icao-aircraft-hex-decode",
        "gas_z": "std-ideal-real-gas-compressibility",
        "f32_bit": "std-ieee754-float-bit-decode",
        "isa_atm": "std-isa-standard-atmosphere-calc",
        "kml_geo": "std-kml-gxtrack-to-geojson",
    }

    def fn_check_icao(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["icao24"]
        if type(s) is not str or len(s) != 6:
            return u.inv(tid, "bad_input")
        try:
            num = int(s, 16)
        except ValueError:
            return u.inv(tid, "bad_input")
        if num < 0 or any(c not in "0123456789abcdefABCDEF" for c in s):
            return u.inv(tid, "bad_input")
        ranges = (
            (0xA00000, 0xAFFFFF, "US"),
            (0x400000, 0x43FFFF, "GB"),
            (0x3C0000, 0x3FFFFF, "DE"),
            (0xC00000, 0xC3FFFF, "CA"),
        )
        cc = "OTHER"
        for lo, hi, code in ranges:
            if lo <= num <= hi:
                cc = code
                break
        return {
            "task_id": tid,
            "status": "valid",
            "addr_int": num,
            "country": cc,
        }

    def fn_check_gas(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["p_kpa"], 1, 100000)
        v = u.int_in(d["v_l_x100"], 1, 1000000)
        n = u.int_in(d["moles_x100"], 1, 100000)
        t = u.int_in(d["temp_k"], 50, 3000)
        if any(x is None for x in (p, v, n, t)):
            return u.inv(tid, "bad_input")
        zf = (p * v) / (n * 8.31446 * t)
        z1000 = int(round(zf * 1000.0))
        return {
            "task_id": tid,
            "status": "valid",
            "z_x1000": z1000,
            "near_ideal": abs(z1000 - 1000) <= 50,
        }

    def fn_check_f32(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["hex32"]
        if type(s) is not str or len(s) != 8 or any(c not in "0123456789abcdefABCDEF" for c in s):
            return u.inv(tid, "bad_input")
        w = int(s, 16)
        sgn = 1 if (w & 0x80000000) else 0
        ex = (w & 0x7F800000) >> 23
        fr = w & 0x007FFFFF
        if ex == 255:
            fc = "inf" if fr == 0 else "nan"
        elif ex == 0:
            fc = "zero" if fr == 0 else "subnormal"
        else:
            fc = "normal"
        return {
            "task_id": tid,
            "status": "valid",
            "sign": sgn,
            "exp_raw": ex,
            "mantissa": fr,
            "fclass": fc,
        }

    def fn_check_isa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        alt = u.int_in(d["alt_m"], 0, 20000)
        if alt is None:
            return u.inv(tid, "bad_input")
        if alt > 11000:
            tk = 216.65
            pa = 22632.06 * math.exp(-0.000157688 * (alt - 11000))
            lyr = "stratosphere"
        else:
            tk = 288.15 - 0.0065 * alt
            pa = 101325.0 * math.pow(tk / 288.15, 5.25588)
            lyr = "troposphere"
        a_spd = int(round(math.sqrt(401.87 * tk)))
        return {
            "task_id": tid,
            "status": "valid",
            "layer": lyr,
            "temp_k_x10": int(round(tk * 10.0)),
            "press_pa": int(round(pa)),
            "mach1_m_s": a_spd,
        }

    def fn_check_kml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["kml_xml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 11 or len(body) > 2000 or body[:5] != "<kml>" or body[-6:] != "</kml>":
            return u.inv(tid, "bad_input")
        inner = body[5:-6].strip()
        if not inner:
            return u.inv(tid, "bad_input")
        idx = 0
        ln = len(inner)
        pms = 0
        pts = 0
        alt_seen = False
        types = set()
        closed_all = True
        while idx < ln:
            while idx < ln and inner[idx] == " ":
                idx += 1
            if idx >= ln:
                break
            if inner[idx:idx + 11] != "<Placemark>":
                return u.inv(tid, "bad_input")
            e = inner.find("</Placemark>", idx + 11)
            if e == -1:
                return u.inv(tid, "bad_input")
            blk = inner[idx + 11:e].strip()
            if blk[:6] != "<name>":
                return u.inv(tid, "bad_input")
            ne = blk.find("</name>", 6)
            if ne == -1:
                return u.inv(tid, "bad_input")
            nm = blk[6:ne].strip()
            if len(nm) < 1 or len(nm) > 24:
                return u.inv(tid, "bad_input")
            for c in nm:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
            g = blk[ne + 7:].strip()
            if g[:20] == "<Point><coordinates>" and g[-22:] == "</coordinates></Point>":
                toks = g[20:-22].strip().split()
                if len(toks) != 1:
                    return u.inv(tid, "bad_input")
                ps = toks[0].split(",")
                if len(ps) < 2 or len(ps) > 3:
                    return u.inv(tid, "bad_input")
                if u.csv_int(ps[0], -180000, 180000) is None or u.csv_int(ps[1], -90000, 90000) is None:
                    return u.inv(tid, "bad_input")
                if len(ps) == 3:
                    if u.csv_int(ps[2], -500, 9000) is None:
                        return u.inv(tid, "bad_input")
                    alt_seen = True
                pts += 1
                types.add("Point")
            elif g[:22] == "<Polygon><coordinates>" and g[-24:] == "</coordinates></Polygon>":
                toks = g[22:-24].strip().split()
                if len(toks) < 4 or len(toks) > 40:
                    return u.inv(tid, "bad_input")
                first_pt = last_pt = None
                for tk in toks:
                    ps = tk.split(",")
                    if len(ps) < 2 or len(ps) > 3:
                        return u.inv(tid, "bad_input")
                    lo = u.csv_int(ps[0], -180000, 180000)
                    la = u.csv_int(ps[1], -90000, 90000)
                    if lo is None or la is None:
                        return u.inv(tid, "bad_input")
                    if len(ps) == 3:
                        if u.csv_int(ps[2], -500, 9000) is None:
                            return u.inv(tid, "bad_input")
                        alt_seen = True
                    if first_pt is None:
                        first_pt = (lo, la)
                    last_pt = (lo, la)
                if first_pt != last_pt:
                    closed_all = False
                pts += len(toks)
                types.add("Polygon")
            elif g[:10] == "<gx:Track>" and g[-11:] == "</gx:Track>":
                sub = g[10:-11].strip()
                sp = 0
                sn = len(sub)
                cnt = 0
                while sp < sn:
                    while sp < sn and sub[sp] == " ":
                        sp += 1
                    if sp >= sn:
                        break
                    if sub[sp:sp + 10] != "<gx:coord>":
                        return u.inv(tid, "bad_input")
                    ce = sub.find("</gx:coord>", sp + 10)
                    if ce == -1:
                        return u.inv(tid, "bad_input")
                    ps = sub[sp + 10:ce].strip().split()
                    if len(ps) < 2 or len(ps) > 3:
                        return u.inv(tid, "bad_input")
                    if u.csv_int(ps[0], -180000, 180000) is None or u.csv_int(ps[1], -90000, 90000) is None:
                        return u.inv(tid, "bad_input")
                    if len(ps) == 3:
                        if u.csv_int(ps[2], -500, 9000) is None:
                            return u.inv(tid, "bad_input")
                        alt_seen = True
                    cnt += 1
                    sp = ce + 11
                if cnt < 2 or cnt > 40:
                    return u.inv(tid, "bad_input")
                pts += cnt
                types.add("LineString")
            else:
                return u.inv(tid, "bad_input")
            pms += 1
            if pms > 10:
                return u.inv(tid, "bad_input")
            idx = e + 12
        if pms == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "placemark_count": pms,
            "point_count": pts,
            "coord_dims": 3 if alt_seen else 2,
            "geom_types": sorted(types),
            "all_rings_closed": closed_all,
        }

    CHECK_FNS = {
        "std-icao-aircraft-hex-decode": fn_check_icao,
        "std-ideal-real-gas-compressibility": fn_check_gas,
        "std-ieee754-float-bit-decode": fn_check_f32,
        "std-isa-standard-atmosphere-calc": fn_check_isa,
        "std-kml-gxtrack-to-geojson": fn_check_kml,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "mag_dec": "std-magnetic-declination-grid",
        "maiden": "std-maidenhead-grid-locator",
        "mgrs_cv": "std-mgrs-grid-ref-convert",
        "mm_kin": "std-michaelis-menten-kinetics",
        "mmsi_id": "std-mmsi-maritime-decode",
    }

    def fn_check_mag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["true_deg_x10"], 0, 3599)
        dc = u.int_in(d["decl_x10"], -600, 600)
        dr = u.int_in(d["drift_x10"], -50, 50)
        y = u.int_in(d["years"], 0, 50)
        if any(v is None for v in (t, dc, dr, y)):
            return u.inv(tid, "bad_input")
        eff = dc + y * dr
        m = t - eff
        while m < 0:
            m += 3600
        while m >= 3600:
            m -= 3600
        return {
            "task_id": tid,
            "status": "valid",
            "cur_decl_x10": eff,
            "mag_deg_x10": m,
        }

    def fn_check_maid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["grid"]
        if type(s) is not str or len(s) != 6:
            return u.inv(tid, "bad_input")
        u0, u1 = s[0].upper(), s[1].upper()
        l4, l5 = s[4].lower(), s[5].lower()
        if not ("A" <= u0 <= "R" and "A" <= u1 <= "R"):
            return u.inv(tid, "bad_input")
        if not ("0" <= s[2] <= "9" and "0" <= s[3] <= "9"):
            return u.inv(tid, "bad_input")
        if not ("a" <= l4 <= "x" and "a" <= l5 <= "x"):
            return u.inv(tid, "bad_input")
        c_lon = (ord(u0) - 65) * 20.0 - 180.0 + (ord(s[2]) - 48) * 2.0 + ((ord(l4) - 97) * 5.0 + 2.5) / 60.0
        c_lat = (ord(u1) - 65) * 10.0 - 90.0 + (ord(s[3]) - 48) * 1.0 + ((ord(l5) - 97) * 2.5 + 1.25) / 60.0
        return {
            "task_id": tid,
            "status": "valid",
            "lon_e2": int(round(c_lon * 100.0)),
            "lat_e2": int(round(c_lat * 100.0)),
        }

    def fn_check_mgrs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        z = u.int_in(d["zone"], 1, 60)
        b = d["band"]
        e = u.int_in(d["east_m"], 100000, 900000)
        n = u.int_in(d["north_m"], 0, 9999999)
        if any(x is None for x in (z, e, n)) or type(b) is not str or len(b) != 1 or b not in "CDEFGHJKLMNPQRSTUVWX":
            return u.inv(tid, "bad_input")
        merid = z * 6 - 183
        return {
            "task_id": tid,
            "status": "valid",
            "hemi": "S" if b < "N" else "N",
            "central_merid": merid,
            "e_100k": e // 100000,
            "n_100k": (n // 100000) % 20,
        }

    def fn_check_mm(tid, d, u):
        def rhe(num, den):
            a, b = divmod(num, den)
            return a + 1 if 2 * b > den or (2 * b == den and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        vm = u.int_in(d["vmax"], 1, 100000)
        km = u.int_in(d["km"], 1, 100000)
        s = u.int_in(d["conc"], 0, 1000000)
        if any(x is None for x in (vm, km, s)):
            return u.inv(tid, "bad_input")
        denom = km + s
        return {
            "task_id": tid,
            "status": "valid",
            "v0": rhe(vm * s, denom),
            "sat_bps": rhe(s * 10000, denom),
            "half_sat": s >= km,
        }

    def fn_check_mmsi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["mmsi"]
        if type(s) is not str or len(s) != 9 or any(ch < "0" or ch > "9" for ch in s):
            return u.inv(tid, "bad_input")
        if s[:2] == "00":
            kind, code = "coast_station", int(s[2:5])
        elif s[0] == "0":
            kind, code = "group_ship", int(s[1:4])
        elif s[0] in "234567":
            kind, code = "ship", int(s[:3])
        else:
            kind, code = "special", 0
        return {
            "task_id": tid,
            "status": "valid",
            "mmsi_class": kind,
            "mid": code,
            "mid_valid": 201 <= code <= 775,
        }

    CHECK_FNS = {
        "std-magnetic-declination-grid": fn_check_mag,
        "std-maidenhead-grid-locator": fn_check_maid,
        "std-mgrs-grid-ref-convert": fn_check_mgrs,
        "std-michaelis-menten-kinetics": fn_check_mm,
        "std-mmsi-maritime-decode": fn_check_mmsi,
    }
    return CHECK_FNS


def _init_b3():
    import math

    ROUTES = {
        "nuts_eu": "std-nuts-lau-eu-region-parse",
        "nec_vd": "std-ohm-nec-ampacity-voltage-drop",
        "snell": "std-optics-snell-fresnel-thinlens",
        "orifice": "std-orifice-plate-flow-iso5167",
    }

    def fn_check_nuts(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["code"]
        if type(s) is not str or len(s) < 2 or len(s) > 5:
            return u.inv(tid, "bad_input")
        if not (s[0] in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" and s[1] in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            return u.inv(tid, "bad_input")
        for ch in s[2:]:
            if ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
                return u.inv(tid, "bad_input")
        lv = len(s) - 2
        return {
            "task_id": tid,
            "status": "valid",
            "country": s[0:2],
            "level": lv,
            "parent": "" if lv == 0 else s[:len(s) - 1],
        }

    def fn_check_nec(tid, d, u):
        def rhe(num, den):
            a, b = divmod(num, den)
            return a + 1 if 2 * b > den or (2 * b == den and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i_a = u.int_in(d["amps"], 1, 1000)
        l_f = u.int_in(d["len_ft"], 1, 5000)
        r_k = u.int_in(d["ohm_kft_x100"], 1, 5000)
        v_s = u.int_in(d["volts"], 12, 600)
        if any(x is None for x in (i_a, l_f, r_k, v_s)):
            return u.inv(tid, "bad_input")
        vd = rhe(2 * i_a * l_f * r_k, 1000)
        bps = rhe(vd * 100, v_s)
        return {
            "task_id": tid,
            "status": "valid",
            "vdrop_x100": vd,
            "vdrop_bps": bps,
            "nec_ok": bps <= 300,
        }

    def fn_check_snell(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["n1_x100"], 100, 300)
        b = u.int_in(d["n2_x100"], 100, 300)
        th = u.int_in(d["ang_deg"], 0, 89)
        if any(x is None for x in (a, b, th)):
            return u.inv(tid, "bad_input")
        val = (a * math.sin(th * math.pi / 180.0)) / float(b)
        if val >= 1.0:
            return {
                "task_id": tid,
                "status": "valid",
                "tir": True,
                "refr_deg_x10": 900,
            }
        out = math.asin(val) * 180.0 / math.pi
        return {
            "task_id": tid,
            "status": "valid",
            "tir": False,
            "refr_deg_x10": int(round(out * 10.0)),
        }

    def fn_check_orif(tid, d, u):
        def rhe(num, den):
            a, b = divmod(num, den)
            return a + 1 if 2 * b > den or (2 * b == den and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        d0 = u.int_in(d["diam_mm"], 20, 2000)
        b0 = u.int_in(d["bore_mm"], 10, 1500)
        dp = u.int_in(d["dp_pa"], 10, 500000)
        rh = u.int_in(d["rho_x10"], 5, 20000)
        if any(x is None for x in (d0, b0, dp, rh)) or b0 >= d0:
            return u.inv(tid, "bad_input")
        bt = b0 / float(d0)
        bbps = rhe(b0 * 10000, d0)
        rad = b0 / 2000.0
        a_m2 = math.pi * rad * rad
        flow = 0.61 * a_m2 * math.sqrt(2.0 * dp * rh * 0.1 / (1.0 - bt * bt * bt * bt))
        return {
            "task_id": tid,
            "status": "valid",
            "beta_bps": bbps,
            "qm_g_s": int(round(flow * 1000.0)),
            "iso_beta_ok": 1000 <= bbps <= 7500,
        }

    CHECK_FNS = {
        "std-nuts-lau-eu-region-parse": fn_check_nuts,
        "std-ohm-nec-ampacity-voltage-drop": fn_check_nec,
        "std-optics-snell-fresnel-thinlens": fn_check_snell,
        "std-orifice-plate-flow-iso5167": fn_check_orif,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "GeoJSON geometries <-> ISO/OGC Well-Known Binary (WKB/EWKB) hex": "std-geojson-to-wkb-ewkb-hex",
  "GPX 1.1 Track/Route/Waypoint XML to RFC 7946 GeoJSON Features": "std-gpx-to-geojson-linestring",
  "Hamming (7,4), (15,11) & SECDED (72,64) syndrome & 1-bit ECC repair": "std-hamming-secded-ecc-check",
  "Genotype counts (AA, Aa, aa) to allele freq (p, q) & HWE chi-square": "std-hardy-weinberg-chi-square",
  "Airflow CFM & friction limit to ASHRAE equivalent duct size & loss": "std-hvac-duct-friction-ashrae",
  "24-bit ICAO Mode-S ADS-B transponder hex country block decoder": "std-icao-aircraft-hex-decode",
  "Gas P, T, M & critical props to Ideal Gas vs Peng-Robinson Z-factor": "std-ideal-real-gas-compressibility",
  "Hex IEEE 754 binary16/32/64 bitfields decoded to sign, exp & mantissa": "std-ieee754-float-bit-decode",
  "Altitude (0-86 km) to 1976 US Standard Atmosphere T, P, rho & Mach 1": "std-isa-standard-atmosphere-calc",
  "Google Earth KML XML (Placemark/Polygon/gx:Track) to RFC 7946 GeoJSON": "std-kml-gxtrack-to-geojson",
  "True vs magnetic compass bearings with declination & secular drift": "std-magnetic-declination-grid",
  "Amateur radio Maidenhead locator (FN31pr) <-> WGS84 cell & azimuth": "std-maidenhead-grid-locator",
  "Military Grid Reference System (MGRS) <-> UTM & WGS84 bbox codec": "std-mgrs-grid-ref-convert",
  "Substrate [S] vs velocity v0 table to Km, Vmax & R^2 kinetics JSON": "std-michaelis-menten-kinetics",
  "ITU-R M.585 9-digit MMSI maritime ID MID country & class decoder": "std-mmsi-maritime-decode",
  "Eurostat NUTS 0/1/2/3 hierarchical regional codes validator": "std-nuts-lau-eu-region-parse",
  "Conductor AWG/kcmil, temp & length to NEC 310.16 ampacity & % Vdrop": "std-ohm-nec-ampacity-voltage-drop",
  "Refractive indices, angle & focal length to Snell, TIR & Fresnel R": "std-optics-snell-fresnel-thinlens",
  "Orifice/Venturi differential pressure & beta ratio to mass flow rate": "std-orifice-plate-flow-iso5167"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
