#!/usr/bin/env python3
"""Clean-room independent verifier for ops-hobby-geocache-coord-offset."""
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
  "ops-hobby-geocache-coord-offset": "ops-hobby-geocache-coord-offset",
  "ops-hobby-guitar-capo-voicing": "ops-hobby-guitar-capo-voicing",
  "ops-hobby-guitar-string-tension": "ops-hobby-guitar-string-tension",
  "ops-hobby-ham-wspr-grid-dist": "ops-hobby-ham-wspr-grid-dist",
  "ops-hobby-letterpress-leading-pt": "ops-hobby-letterpress-leading-pt",
  "ops-hobby-mead-staggered-nutrient": "ops-hobby-mead-staggered-nutrient",
  "ops-hobby-midi-tempo-track-map": "ops-hobby-midi-tempo-track-map",
  "ops-hobby-model-railroad-scale": "ops-hobby-model-railroad-scale",
  "ops-hobby-morse-cw-farnsworth": "ops-hobby-morse-cw-farnsworth",
  "ops-hobby-musicxml-measure-beats": "ops-hobby-musicxml-measure-beats",
  "ops-hobby-nashville-number-chart": "ops-hobby-nashville-number-chart",
  "ops-hobby-origami-paper-grid-fit": "ops-hobby-origami-paper-grid-fit",
  "ops-hobby-piano-chord-inversion": "ops-hobby-piano-chord-inversion",
  "ops-hobby-piano-tuning-inharmonic": "ops-hobby-piano-tuning-inharmonic",
  "ops-hobby-pizza-dough-ball-scale": "ops-hobby-pizza-dough-ball-scale",
  "ops-hobby-polyrhythm-subdivide": "ops-hobby-polyrhythm-subdivide",
  "ops-hobby-rc-prop-pitch-speed": "ops-hobby-rc-prop-pitch-speed",
  "ops-hobby-roast-chicken-oven-time": "ops-hobby-roast-chicken-oven-time",
  "ops-hobby-rocket-thrust-to-weight": "ops-hobby-rocket-thrust-to-weight",
  "ops-hobby-scale-mode-intervals": "ops-hobby-scale-mode-intervals"
}
REQ_FIELDS = {
  "ops-hobby-geocache-coord-offset": [
    "base_lat",
    "base_lon",
    "bearing_deg",
    "dist_m"
  ],
  "ops-hobby-guitar-capo-voicing": [
    "concert_pc",
    "capo_fret",
    "chords_n"
  ],
  "ops-hobby-guitar-string-tension": [
    "scale_mm",
    "gauge_mil",
    "freq_hz"
  ],
  "ops-hobby-ham-wspr-grid-dist": [
    "dist_km",
    "tx_mw",
    "snr_db"
  ],
  "ops-hobby-letterpress-leading-pt": [
    "body_pt",
    "lead_pt",
    "lines_n"
  ],
  "ops-hobby-mead-staggered-nutrient": [
    "liters",
    "og_pts",
    "yan_fac"
  ],
  "ops-hobby-midi-tempo-track-map": [
    "ticks",
    "ppq",
    "bpm"
  ],
  "ops-hobby-model-railroad-scale": [
    "proto_mm",
    "scale_den",
    "clr_mm"
  ],
  "ops-hobby-morse-cw-farnsworth": [
    "char_wpm",
    "eff_wpm",
    "words_n"
  ],
  "ops-hobby-musicxml-measure-beats": [
    "score_spec"
  ],
  "ops-hobby-nashville-number-chart": [
    "key_pc",
    "chord_pc",
    "bars_n"
  ],
  "ops-hobby-origami-paper-grid-fit": [
    "grid_divs",
    "final_mm",
    "scale_fac"
  ],
  "ops-hobby-piano-chord-inversion": [
    "root_midi",
    "inv_idx",
    "chord_tones"
  ],
  "ops-hobby-piano-tuning-inharmonic": [
    "key_idx",
    "b_ppm",
    "partial_n"
  ],
  "ops-hobby-pizza-dough-ball-scale": [
    "balls",
    "ball_g",
    "hydr_pct"
  ],
  "ops-hobby-polyrhythm-subdivide": [
    "voice_a",
    "voice_b",
    "bpm"
  ],
  "ops-hobby-rc-prop-pitch-speed": [
    "kv",
    "cells_s",
    "pitch_in"
  ],
  "ops-hobby-roast-chicken-oven-time": [
    "wt_oz",
    "min_per_lb",
    "rest_min"
  ],
  "ops-hobby-rocket-thrust-to-weight": [
    "mass_g",
    "avg_n10",
    "rod_cm"
  ],
  "ops-hobby-scale-mode-intervals": [
    "root_pc",
    "mode_id",
    "octaves"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-hobby-geocache-coord-offset": [
    "base_lat",
    "base_lon",
    "bearing_deg",
    "dist_m"
  ],
  "ops-hobby-guitar-capo-voicing": [
    "capo_fret",
    "chords_n",
    "concert_pc"
  ],
  "ops-hobby-guitar-string-tension": [
    "freq_hz",
    "gauge_mil",
    "scale_mm"
  ],
  "ops-hobby-ham-wspr-grid-dist": [
    "dist_km",
    "snr_db",
    "tx_mw"
  ],
  "ops-hobby-letterpress-leading-pt": [
    "body_pt",
    "lead_pt",
    "lines_n"
  ],
  "ops-hobby-mead-staggered-nutrient": [
    "liters",
    "og_pts",
    "yan_fac"
  ],
  "ops-hobby-midi-tempo-track-map": [
    "bpm",
    "ppq",
    "ticks"
  ],
  "ops-hobby-model-railroad-scale": [
    "clr_mm",
    "proto_mm",
    "scale_den"
  ],
  "ops-hobby-morse-cw-farnsworth": [
    "char_wpm",
    "eff_wpm",
    "words_n"
  ],
  "ops-hobby-musicxml-measure-beats": [
    "score_spec"
  ],
  "ops-hobby-nashville-number-chart": [
    "bars_n",
    "chord_pc",
    "key_pc"
  ],
  "ops-hobby-origami-paper-grid-fit": [
    "final_mm",
    "grid_divs",
    "scale_fac"
  ],
  "ops-hobby-piano-chord-inversion": [
    "chord_tones",
    "inv_idx",
    "root_midi"
  ],
  "ops-hobby-piano-tuning-inharmonic": [
    "b_ppm",
    "key_idx",
    "partial_n"
  ],
  "ops-hobby-pizza-dough-ball-scale": [
    "ball_g",
    "balls",
    "hydr_pct"
  ],
  "ops-hobby-polyrhythm-subdivide": [
    "bpm",
    "voice_a",
    "voice_b"
  ],
  "ops-hobby-rc-prop-pitch-speed": [
    "cells_s",
    "kv",
    "pitch_in"
  ],
  "ops-hobby-roast-chicken-oven-time": [
    "min_per_lb",
    "rest_min",
    "wt_oz"
  ],
  "ops-hobby-rocket-thrust-to-weight": [
    "avg_n10",
    "mass_g",
    "rod_cm"
  ],
  "ops-hobby-scale-mode-intervals": [
    "mode_id",
    "octaves",
    "root_pc"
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
        "geo_off": "ops-hobby-geocache-coord-offset",
        "gtr_capo": "ops-hobby-guitar-capo-voicing",
        "gtr_tens": "ops-hobby-guitar-string-tension",
        "ham_wspr": "ops-hobby-ham-wspr-grid-dist",
        "lpress_pt": "ops-hobby-letterpress-leading-pt",
    }

    def fn_check_geo_off(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ls1 = u.str_id(d["base_lat"], 20)
        ls2 = u.str_id(d["base_lon"], 20)
        az = u.int_in(d["bearing_deg"], 0, 359)
        dist = u.int_in(d["dist_m"], 1, 100000)
        if any(v is None for v in (ls1, ls2, az, dist)):
            return u.inv(tid, "bad_input")
        def parse_deg(txt, bound):
            sign = -1 if txt[0] == "-" else 1
            rest = txt[1:] if sign < 0 else txt
            if not rest or rest.count(".") > 1:
                return None
            sp = rest.split(".")
            if not u.digits(sp[0]):
                return None
            if len(sp) == 2 and (not u.digits(sp[1]) or len(sp[1]) > 6):
                return None
            f6 = (sp[1] + "000000")[:6] if len(sp) == 2 else "000000"
            mic = sign * (int(sp[0]) * 1000000 + int(f6))
            if abs(mic) > bound * 1000000:
                return None
            return mic * 1e-6
        p_lat = parse_deg(ls1, 89)
        p_lon = parse_deg(ls2, 180)
        if p_lat is None or p_lon is None:
            return u.inv(tid, "bad_coord")
        eq_a = 6378137.0
        flat = 1.0 / 298.257223563
        pol_b = eq_a * (1.0 - flat)
        r_lat = math.radians(p_lat)
        r_lon = math.radians(p_lon)
        r_az = math.radians(float(az))
        u1 = math.atan((1.0 - flat) * math.tan(r_lat))
        su1, cu1 = math.sin(u1), math.cos(u1)
        sa1, ca1 = math.sin(r_az), math.cos(r_az)
        s1 = math.atan2(math.tan(u1), ca1)
        sa = cu1 * sa1
        c2a = 1.0 - sa * sa
        usq = c2a * (eq_a * eq_a - pol_b * pol_b) / (pol_b * pol_b)
        ka = 1.0 + (usq / 16384.0) * (4096.0 + usq * (-768.0 + usq * (320.0 - 175.0 * usq)))
        kb = (usq / 1024.0) * (256.0 + usq * (-128.0 + usq * (74.0 - 47.0 * usq)))
        sg = float(dist) / (pol_b * ka)
        for _ in range(25):
            c2m = math.cos(2.0 * s1 + sg)
            ssg, csg = math.sin(sg), math.cos(sg)
            ds = kb * ssg * (
                c2m + 0.25 * kb * (
                    csg * (2.0 * c2m * c2m - 1.0)
                    - (kb / 6.0) * c2m * (4.0 * ssg * ssg - 3.0) * (4.0 * c2m * c2m - 3.0)
                )
            )
            sg_next = float(dist) / (pol_b * ka) + ds
            if abs(sg_next - sg) < 1e-12:
                sg = sg_next
                break
            sg = sg_next
        ssg, csg = math.sin(sg), math.cos(sg)
        c2m = math.cos(2.0 * s1 + sg)
        vy = su1 * csg + cu1 * ssg * ca1
        vz = su1 * ssg - cu1 * csg * ca1
        vx = (1.0 - flat) * math.hypot(sa, vz)
        out_lat = math.degrees(math.atan2(vy, vx))
        dl = math.atan2(ssg * sa1, cu1 * csg - su1 * ssg * ca1)
        kc = (flat / 16.0) * c2a * (4.0 + flat * (4.0 - 3.0 * c2a))
        dlon = dl - (1.0 - kc) * flat * sa * (sg + kc * ssg * (c2m + kc * csg * (2.0 * c2m * c2m - 1.0)))
        out_lon = math.degrees(r_lon + dlon)
        out_lon = ((out_lon + 180.0) % 360.0) - 180.0
        lat_i = int(round(out_lat * 1000000.0))
        lon_i = int(round(out_lon * 1000000.0))
        if lon_i == -180000000:
            lon_i = 180000000
        f_lat = ("-" if lat_i < 0 else "") + f"{abs(lat_i) // 1000000}.{abs(lat_i) % 1000000:06d}"
        f_lon = ("-" if lon_i < 0 else "") + f"{abs(lon_i) // 1000000}.{abs(lon_i) % 1000000:06d}"
        rev_az = int(round(math.degrees(math.atan2(sa, -vz)))) % 360
        qmap = {0: "NE", 1: "SE", 2: "SW", 3: "NW"}
        return {
            "task_id": tid,
            "status": "valid",
            "dest_lat": f_lat,
            "dest_lon": f_lon,
            "final_bearing_deg": rev_az,
            "quadrant": qmap[az // 90],
            "within_mile": dist <= 1609,
        }

    def fn_check_gtr_capo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        key = u.int_in(d["concert_pc"], 0, 11)
        frt = u.int_in(d["capo_fret"], 1, 9)
        cnt = u.int_in(d["chords_n"], 1, 500)
        if any(v is None for v in (key, frt, cnt)):
            return u.inv(tid, "bad_input")
        shp = (key - frt + 12) % 12
        opn = shp in {0, 2, 4, 7, 9}
        return {
            "task_id": tid,
            "status": "valid",
            "shape_pc": shp,
            "is_open_key": opn,
            "chords_mapped": cnt,
        }

    def fn_check_gtr_tens(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        scl = u.int_in(d["scale_mm"], 500, 900)
        gag = u.int_in(d["gauge_mil"], 7, 135)
        frq = u.int_in(d["freq_hz"], 30, 500)
        if any(v is None for v in (scl, gag, frq)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        idx = rhe(scl * gag * frq, 100000)
        return {
            "task_id": tid,
            "status": "valid",
            "tension_index": idx,
            "neck_safe": (idx >= 80) and (idx <= 250),
        }

    def fn_check_ham_wspr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        km = u.int_in(d["dist_km"], 1, 20050)
        pwr = u.int_in(d["tx_mw"], 1, 5000)
        db = u.int_in(d["snr_db"], -34, 20)
        if any(v is None for v in (km, pwr, db)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        eff = rhe(km * 1000, pwr)
        is_dx = (km >= 3000) and (db >= -28)
        return {
            "task_id": tid,
            "status": "valid",
            "km_per_watt": eff,
            "dx_decode": is_dx,
        }

    def fn_check_lpress_pt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bd = u.int_in(d["body_pt"], 6, 72)
        ld = u.int_in(d["lead_pt"], 0, 24)
        ct = u.int_in(d["lines_n"], 1, 200)
        if any(v is None for v in (bd, ld, ct)):
            return u.inv(tid, "bad_input")
        pts = (bd + ld) * ct
        pic = pts // 12
        rem = pts - pic * 12
        return {
            "task_id": tid,
            "status": "valid",
            "total_points": pts,
            "depth_picas": pic,
            "rem_points": rem,
        }

    CHECK_FNS = {
        "ops-hobby-geocache-coord-offset": fn_check_geo_off,
        "ops-hobby-guitar-capo-voicing": fn_check_gtr_capo,
        "ops-hobby-guitar-string-tension": fn_check_gtr_tens,
        "ops-hobby-ham-wspr-grid-dist": fn_check_ham_wspr,
        "ops-hobby-letterpress-leading-pt": fn_check_lpress_pt,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "mead_tosna": "ops-hobby-mead-staggered-nutrient",
        "midi_tempo": "ops-hobby-midi-tempo-track-map",
        "rail_scale": "ops-hobby-model-railroad-scale",
        "morse_cw": "ops-hobby-morse-cw-farnsworth",
        "mxml_beat": "ops-hobby-musicxml-measure-beats",
    }

    def fn_check_mead_tosna(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        vol = u.int_in(d["liters"], 1, 500)
        pts = u.int_in(d["og_pts"], 40, 200)
        fac = u.int_in(d["yan_fac"], 75, 125)
        if any(v is None for v in (vol, pts, fac)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        tdg = rhe(vol * pts * fac, 2500)
        sdg = rhe(tdg, 4)
        return {
            "task_id": tid,
            "status": "valid",
            "total_fermaido_dg": tdg,
            "per_step_dg": sdg,
            "high_gravity": pts >= 110,
        }

    def fn_check_midi_tempo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tks = u.int_in(d["ticks"], 0, 10000000)
        ppq = u.int_in(d["ppq"], 24, 9600)
        bpm = u.int_in(d["bpm"], 20, 300)
        if any(v is None for v in (tks, ppq, bpm)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bar = (tks // (ppq * 4)) + 1
        ems = rhe(tks * 60000, ppq * bpm)
        return {
            "task_id": tid,
            "status": "valid",
            "bar_num": bar,
            "elapsed_ms": ems,
        }

    def fn_check_rail_scale(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = u.int_in(d["proto_mm"], 100, 1000000)
        den = u.int_in(d["scale_den"], 20, 250)
        lim = u.int_in(d["clr_mm"], 1, 500)
        if any(v is None for v in (raw, den, lim)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        mdl = rhe(raw, den)
        mrg = lim - mdl
        return {
            "task_id": tid,
            "status": "valid",
            "model_mm": mdl,
            "margin_mm": mrg,
            "clearance_ok": mrg >= 0,
        }

    def fn_check_morse_cw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ch = u.int_in(d["char_wpm"], 5, 60)
        ef = u.int_in(d["eff_wpm"], 3, 60)
        wd = u.int_in(d["words_n"], 1, 500)
        if any(v is None for v in (ch, ef, wd)) or ef > ch:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        dit = rhe(1200, ch)
        dah = dit * 3
        sec = rhe(wd * 60, ef)
        return {
            "task_id": tid,
            "status": "valid",
            "dit_ms": dit,
            "dah_ms": dah,
            "tx_sec": sec,
        }

    def fn_check_mxml_beat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["score_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        toks = [x.strip() for x in txt.split(";") if x.strip()]
        if len(toks) < 2:
            return u.inv(tid, "bad_input")
        hdr = toks[0]
        if not hdr.startswith("time=") or hdr.count("/") != 1:
            return u.inv(tid, "bad_input")
        a_s, b_s = hdr[5:].split("/", 1)
        top = u.csv_int(a_s.strip(), 1, 12)
        bot = u.csv_int(b_s.strip(), 2, 8)
        if top is None or bot not in (2, 4, 8):
            return u.inv(tid, "bad_input")
        exp_u = top * (8 // bot)
        err_b = []
        no_bar = []
        for m_i, item in enumerate(toks[1:], 1):
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k_part, v_part = item.split("=", 1)
            if k_part.strip() != f"m{m_i}":
                return u.inv(tid, "bad_input")
            sub = [x.strip() for x in v_part.split("|")]
            if len(sub) != 2 or sub[1] not in ("bar", "none"):
                return u.inv(tid, "bad_input")
            nums = [x.strip() for x in sub[0].split(",") if x.strip()]
            if not nums:
                return u.inv(tid, "bad_input")
            acc = 0
            for ns in nums:
                v = u.csv_int(ns, 1, 32)
                if v is None:
                    return u.inv(tid, "bad_input")
                acc += v
            if acc != exp_u:
                err_b.append(m_i)
            if sub[1] == "none":
                no_bar.append(m_i)
        return {
            "task_id": tid,
            "status": "valid",
            "measure_count": len(toks) - 1,
            "target_units": exp_u,
            "bad_beat_measures": err_b,
            "missing_barlines": no_bar,
            "score_valid": (not err_b) and (not no_bar),
        }

    CHECK_FNS = {
        "ops-hobby-mead-staggered-nutrient": fn_check_mead_tosna,
        "ops-hobby-midi-tempo-track-map": fn_check_midi_tempo,
        "ops-hobby-model-railroad-scale": fn_check_rail_scale,
        "ops-hobby-morse-cw-farnsworth": fn_check_morse_cw,
        "ops-hobby-musicxml-measure-beats": fn_check_mxml_beat,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "nash_num": "ops-hobby-nashville-number-chart",
        "orig_grid": "ops-hobby-origami-paper-grid-fit",
        "piano_inv": "ops-hobby-piano-chord-inversion",
        "piano_tun": "ops-hobby-piano-tuning-inharmonic",
        "pizza_dgh": "ops-hobby-pizza-dough-ball-scale",
    }

    def fn_check_nash_num(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        k_p = u.int_in(d["key_pc"], 0, 11)
        c_p = u.int_in(d["chord_pc"], 0, 11)
        bar = u.int_in(d["bars_n"], 1, 500)
        if any(v is None for v in (k_p, c_p, bar)):
            return u.inv(tid, "bad_input")
        off = (c_p - k_p + 12) % 12
        tbl = (1, 0, 2, 0, 3, 4, 0, 5, 0, 6, 0, 7)
        deg = tbl[off]
        return {
            "task_id": tid,
            "status": "valid",
            "semitone_off": off,
            "scale_degree": deg,
            "is_diatonic": deg > 0,
        }

    def fn_check_orig_grid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        div_n = u.int_in(d["grid_divs"], 4, 128)
        fin = u.int_in(d["final_mm"], 20, 1000)
        mul = u.int_in(d["scale_fac"], 2, 10)
        if any(v is None for v in (div_n, fin, mul)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        sq = fin * mul
        u10 = rhe(sq * 10, div_n)
        return {
            "task_id": tid,
            "status": "valid",
            "start_square_mm": sq,
            "grid_unit_mm10": u10,
            "foldable_unit": u10 >= 40,
        }

    def fn_check_piano_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rt = u.int_in(d["root_midi"], 21, 96)
        inv = u.int_in(d["inv_idx"], 0, 3)
        cnt = u.int_in(d["chord_tones"], 3, 4)
        if any(v is None for v in (rt, inv, cnt)) or inv >= cnt:
            return u.inv(tid, "bad_input")
        ivls = [0, 4, 7] if cnt == 3 else [0, 4, 7, 11]
        notes = [rt + x + (12 if i < inv else 0) for i, x in enumerate(ivls)]
        notes.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "bass_midi": notes[0],
            "top_midi": notes[-1],
            "span_semitones": notes[-1] - notes[0],
        }

    def fn_check_piano_tun(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ky = u.int_in(d["key_idx"], 1, 88)
        bc = u.int_in(d["b_ppm"], 1, 5000)
        pt = u.int_in(d["partial_n"], 2, 8)
        if any(v is None for v in (ky, bc, pt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        c10 = rhe(bc * (pt ** 2) * 8686, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "stretch_cents10": c10,
            "treble_zone": ky >= 60,
        }

    def fn_check_pizza_dgh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["balls"], 1, 200)
        wgt = u.int_in(d["ball_g"], 100, 600)
        hyd = u.int_in(d["hydr_pct"], 50, 85)
        if any(v is None for v in (cnt, wgt, hyd)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        tot = cnt * wgt
        flr = rhe(tot * 100, 103 + hyd)
        wat = rhe(flr * hyd, 100)
        slt = rhe(flr * 3, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "total_dough_g": tot,
            "flour_g": flr,
            "water_g": wat,
            "salt_g": slt,
        }

    CHECK_FNS = {
        "ops-hobby-nashville-number-chart": fn_check_nash_num,
        "ops-hobby-origami-paper-grid-fit": fn_check_orig_grid,
        "ops-hobby-piano-chord-inversion": fn_check_piano_inv,
        "ops-hobby-piano-tuning-inharmonic": fn_check_piano_tun,
        "ops-hobby-pizza-dough-ball-scale": fn_check_pizza_dgh,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "poly_sub": "ops-hobby-polyrhythm-subdivide",
        "rc_prop": "ops-hobby-rc-prop-pitch-speed",
        "roast_chk": "ops-hobby-roast-chicken-oven-time",
        "rkt_twr": "ops-hobby-rocket-thrust-to-weight",
        "scale_mod": "ops-hobby-scale-mode-intervals",
    }

    def fn_check_poly_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        p = u.int_in(d["voice_a"], 2, 16)
        q = u.int_in(d["voice_b"], 2, 16)
        t = u.int_in(d["bpm"], 30, 300)
        if any(v is None for v in (p, q, t)):
            return u.inv(tid, "bad_input")
        def rhe(n, d0):
            a, b = divmod(n, d0)
            if b * 2 > d0 or (b * 2 == d0 and a % 2 == 1):
                a += 1
            return a
        g = 1
        for k in range(2, min(p, q) + 1):
            if p % k == 0 and q % k == 0:
                g = k
        m = (p // g) * q
        ms = rhe(60000, t * (m // q))
        return {
            "task_id": tid,
            "status": "valid",
            "grid_lcm": m,
            "subdiv_ms": ms,
            "is_coprime": g == 1,
        }

    def fn_check_rc_prop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        k_v = u.int_in(d["kv"], 100, 10000)
        s_n = u.int_in(d["cells_s"], 1, 12)
        pch = u.int_in(d["pitch_in"], 2, 24)
        if any(v is None for v in (k_v, s_n, pch)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rev = rhe(k_v * s_n * 37, 10)
        spd = rhe(rev * pch, 1056)
        return {
            "task_id": tid,
            "status": "valid",
            "loaded_rpm": rev,
            "pitch_mph": spd,
        }

    def fn_check_roast_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        oz = u.int_in(d["wt_oz"], 32, 320)
        rt = u.int_in(d["min_per_lb"], 12, 30)
        rs = u.int_in(d["rest_min"], 5, 45)
        if any(v is None for v in (oz, rt, rs)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ov = rhe(oz * rt, 16)
        return {
            "task_id": tid,
            "status": "valid",
            "roast_min": ov,
            "total_prep_min": ov + rs,
        }

    def fn_check_rkt_twr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ms = u.int_in(d["mass_g"], 20, 10000)
        th = u.int_in(d["avg_n10"], 10, 5000)
        rd = u.int_in(d["rod_cm"], 60, 300)
        if any(v is None for v in (ms, th, rd)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        twr = rhe(th * 1000, ms * 98)
        return {
            "task_id": tid,
            "status": "valid",
            "twr_x10": twr,
            "flight_safe": (twr >= 50) and (rd >= 90),
        }

    def fn_check_scale_mod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rt = u.int_in(d["root_pc"], 0, 11)
        md = u.int_in(d["mode_id"], 1, 7)
        ov = u.int_in(d["octaves"], 1, 4)
        if any(v is None for v in (rt, md, ov)):
            return u.inv(tid, "bad_input")
        steps = [0, 2, 4, 5, 7, 9, 11]
        par = (rt - steps[md - 1] + 12) % 12
        cnt = ov * 7 + 1
        return {
            "task_id": tid,
            "status": "valid",
            "parent_major_pc": par,
            "total_notes": cnt,
        }

    CHECK_FNS = {
        "ops-hobby-polyrhythm-subdivide": fn_check_poly_sub,
        "ops-hobby-rc-prop-pitch-speed": fn_check_rc_prop,
        "ops-hobby-roast-chicken-oven-time": fn_check_roast_chk,
        "ops-hobby-rocket-thrust-to-weight": fn_check_rkt_twr,
        "ops-hobby-scale-mode-intervals": fn_check_scale_mod,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Base WGS84 lat/lon + true bearing deg + meters to projected waypoint": "ops-hobby-geocache-coord-offset",
  "Concert-key ChordPro sheet + capo fret (1..9) to open-chord shape chart": "ops-hobby-guitar-capo-voicing",
  "Scale length in, string gauges & tuning Hz to per-string lbs tension": "ops-hobby-guitar-string-tension",
  "Maidenhead 4/6-char grid locator pairs to great-circle km & azimuth deg": "ops-hobby-ham-wspr-grid-dist",
  "Metal type body pt, leading pt & line count to pica depth & furniture": "ops-hobby-letterpress-leading-pt",
  "Mead batch liters, OG & yeast N-demand to TOSNA 2.0 Fermaid-O gram log": "ops-hobby-mead-staggered-nutrient",
  "MIDI event dump JSON (ticks/PPQ/SetTempo) to exact bar & second map": "ops-hobby-midi-tempo-track-map",
  "Prototype structure dims + HO/N/O/Z ratio to model mm & curve clearance": "ops-hobby-model-railroad-scale",
  "CW character WPM + effective Farnsworth WPM to exact dit/space ms table": "ops-hobby-morse-cw-farnsworth",
  "MusicXML score XML to measure beat-sum & missing-barline audit JSON": "ops-hobby-musicxml-measure-beats",
  "Key signature + chord progression to Nashville Number System chart": "ops-hobby-nashville-number-chart",
  "Origami crease grid divisions + desired final cm to starting square cm": "ops-hobby-origami-paper-grid-fit",
  "Chord symbol + inversion (root/1st/2nd/3rd) to sorted MIDI pitch list": "ops-hobby-piano-chord-inversion",
  "Piano key MIDI/freq + inharmonicity B coeffs to stretch-tuning cents": "ops-hobby-piano-tuning-inharmonic",
  "Pizza ball count, weight g, hydration % & salt % to baker's weight g": "ops-hobby-pizza-dough-ball-scale",
  "Polyrhythm ratio (3:4/5:4/7:8) + BPM to LCM beat grid & ms offsets JSON": "ops-hobby-polyrhythm-subdivide",
  "RC brushless KV, battery S-count & prop inches to RPM & pitch speed": "ops-hobby-rc-prop-pitch-speed",
  "Dinner serve clock + roast lbs/min-per-lb + side dishes to prep timeline": "ops-hobby-roast-chicken-oven-time",
  "Model rocket dry mass g + Estes/Aerotech motor curve to TWR & rod exit": "ops-hobby-rocket-thrust-to-weight",
  "Root pitch + mode/scale name to enharmonic spelled notes & triads JSON": "ops-hobby-scale-mode-intervals"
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
